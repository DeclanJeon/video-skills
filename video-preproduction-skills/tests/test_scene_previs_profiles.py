"""DES-94 W06/W07: family data for previs routing and edit prompt writing."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import model_cards as mc  # noqa: E402


GUIDED_POLICIES = {
    "seedance25": "concise",
    "magi": "omit_when_video_ref",
    "muse": "omit_when_video_ref",
    "happy_wan": "concise",
    "wan3": "concise",
    "kling3": "concise",
    "kling4x": "concise",
}
REQUIRED_PREVIS_KEYS = {
    "video_tag",
    "image_tag_style",
    "camera_text_policy",
    "needs_colour_key",
    "forbidden_words",
    "blockout_negative_required",
    "video_reference_semantics",
    "verified",
}


def test_guided_families_declare_previs_profiles_without_claiming_verification():
    families = mc.load_families()

    for family, policy in GUIDED_POLICIES.items():
        profile = families[family].get("previs_profile")
        assert profile, family
        assert REQUIRED_PREVIS_KEYS <= set(profile), family
        assert profile["camera_text_policy"] == policy
        assert profile["video_reference_semantics"] == "guided_reference"
        assert profile["verified"] is False
        assert profile["video_tag"].strip()
        assert "{n}" in profile["image_tag_style"]
        assert profile["needs_colour_key"] is True
        assert profile["blockout_negative_required"] is True
        assert profile["forbidden_words"] == ["Blender", "render", "mannequin", "placeholder"]


def test_edit_family_declares_motion_transfer_prompt_profile_without_scene_compile_promotion():
    families = mc.load_families()
    edit = families["edit"]

    assert edit["compilable"] is False
    profile = edit.get("edit_prompt_profile")
    assert profile
    assert profile["video_tag"] == "<<<video_1>>>"
    assert "{n}" in profile["image_tag_style"]
    assert profile["source_semantics"] == "edit_source"
    assert profile["short_form"] is False
    assert profile["verified"] is False


def test_unknown_camera_text_policy_is_rejected(tmp_path):
    path = tmp_path / "families.yaml"
    path.write_text(
        "families:\n"
        "  x:\n"
        "    match: ['^x']\n"
        "    writer: {tag: null, dialogue: '\"{line}\"', sfx: '{text}', header: timed}\n"
        "    previs_profile:\n"
        "      video_tag: '@Video1'\n"
        "      image_tag_style: '@Image{n}'\n"
        "      camera_text_policy: guess_for_me\n"
        "      needs_colour_key: true\n"
        "      forbidden_words: []\n"
        "      blockout_negative_required: true\n"
        "      video_reference_semantics: guided_reference\n"
        "      verified: false\n",
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="camera_text_policy"):
        mc.load_families(path)


def test_verified_true_previs_profile_is_rejected_until_host_evidence_exists(tmp_path):
    path = tmp_path / "families.yaml"
    path.write_text(
        "families:\n"
        "  x:\n"
        "    match: ['^x']\n"
        "    writer: {tag: null, dialogue: '\"{line}\"', sfx: '{text}', header: timed}\n"
        "    previs_profile:\n"
        "      video_tag: '@Video1'\n"
        "      image_tag_style: '@Image{n}'\n"
        "      camera_text_policy: concise\n"
        "      needs_colour_key: true\n"
        "      forbidden_words: []\n"
        "      blockout_negative_required: true\n"
        "      video_reference_semantics: guided_reference\n"
        "      verified: true\n",
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="verified"):
        mc.load_families(path)
