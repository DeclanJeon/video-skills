"""Regression tests for DES-79:
- Unified cue-sheet schema & linter (post-cuesheet/1, cue-sheet-draft/1, legacy W8-1)
- Wave 2 stem edit-authority.stems-patch.json generation (no self-approval)
- SoundCraft multi-fps formatting & bus_groups() helper
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (
    ROOT / "scripts",
    ROOT / "video-preproduction-skills" / "scripts",
    ROOT / "video-production-skills",
    ROOT / "video-postproduction-skills",
):
    _sp = str(_p)
    if _sp not in sys.path:
        sys.path.insert(0, _sp)

import cue_sheet as cs_lint  # noqa: E402
import production_audio_assets as paa  # noqa: E402
import project_pro_to_post as p2post  # noqa: E402
from postproduction.backends.sound_models import NativeAudioImport, SoundCue, SoundPlan, SoundRecipe  # noqa: E402
from postproduction.backends.sound_native import SUPPORTED_FPS, bus_groups, format_frame_rate  # noqa: E402
from postproduction.common import ClockRate, Pin  # noqa: E402
from postproduction.cue_sheet_models import CueSheet, MusicCueEntry  # noqa: E402


def _sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _make_wav(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        ["ffmpeg", "-hide_banner", "-v", "error", "-y", "-f", "lavfi", "-i", "sine=frequency=440:duration=1.0:sample_rate=48000", "-ac", "2", "-c:a", "pcm_s16le", str(path)],
        check=True,
    )
    return path


def test_unified_cue_sheet_model_and_linter(tmp_path: Path) -> None:
    p = tmp_path / "mx.wav"
    p.write_bytes(b"RIFF")
    pin = Pin(id="MX", version="1", path="mx.wav", sha256=_sha256(p))

    # Valid unified entry with W8-1 creative metadata
    cue = MusicCueEntry(
        cue_id="C1", title="Noir", credit_text="ACE Music", source=pin,
        license_type="generated_output", license_evidence=pin,
        timeline_in_s=0.0, timeline_out_s=5.0, source_in_s=0.0,
        reference_profile={"tempo_groove": "92 bpm slow pulse", "instrumentation": "bass, piano", "emotional_arc": "build"},
        under_dialogue=True, duck_dialogue=True,
    )
    sheet = CueSheet(project_id="P1", timeline_id="T1", timeline_digest="a" * 64, cues=(cue,))
    cs_path = tmp_path / "09_delivery/cue-sheet.json"
    cs_path.parent.mkdir(parents=True)
    cs_path.write_text(sheet.model_dump_json(indent=2), encoding="utf-8")
    assert cs_lint.resolve_cue_sheet(tmp_path) == cs_path
    assert cs_lint.lint(cs_path) == []

    # Rejects sampled_reference=True
    with pytest.raises(ValueError, match="sampling the reference soundtrack is forbidden"):
        MusicCueEntry(
            cue_id="C2", title="Bad", credit_text="X", source=pin,
            license_type="generated_output", license_evidence=pin,
            timeline_in_s=0.0, timeline_out_s=5.0, source_in_s=0.0,
            sampled_reference=True,
        )

    # Rejects under_dialogue=True with duck_dialogue=False
    with pytest.raises(ValueError, match="duck_dialogue"):
        MusicCueEntry(
            cue_id="C3", title="Bad", credit_text="X", source=pin,
            license_type="generated_output", license_evidence=pin,
            timeline_in_s=0.0, timeline_out_s=5.0, source_in_s=0.0,
            under_dialogue=True, duck_dialogue=False,
        )

    # Draft cue sheet lints cleanly
    draft = tmp_path / "09_delivery/cue-sheet.draft.json"
    draft.write_text(json.dumps({
        "format": "cue-sheet-draft/1",
        "status": "draft_unapproved",
        "cues": [{"stem_id": "MX-1", "cue_id": "C1", "path": "07_takes/audio_stems/MX-1.wav"}],
    }), encoding="utf-8")
    assert cs_lint.lint(draft) == []


def test_wave2_stem_authority_patch_generated_without_self_approval(tmp_path: Path) -> None:
    proj = tmp_path / "proj"
    (proj / "09_delivery").mkdir(parents=True)
    (proj / "production-ledger.json").write_text(
        json.dumps({"production": {"batch": {"id": "PATCH-79", "clips": []}, "selections": []}}),
        encoding="utf-8",
    )
    paa.record_audio_stem(proj, stem_id="MX-01", role="MX", src_file=_make_wav(tmp_path / "mx.wav"), cue_id="C1", provider="ace-music")

    code, res = p2post.project_pro_to_post(proj, allow_draft=True)
    assert code in (0, 1)
    patch = res["stem_authority_patch"]
    assert patch is not None
    assert patch["status"] == "draft_unapproved"
    assert patch["suggested_audio_grants"][0]["content_id_status"] == "unknown"
    assert (proj / "09_delivery/edit-authority.stems-patch.json").is_file()
    assert any("edit-authority.stems-patch.json" in w for w in res["warnings"])


def test_soundcraft_multifps_and_bus_groups() -> None:
    assert format_frame_rate(ClockRate(num=24, den=1)) == "24"
    assert format_frame_rate(ClockRate(num=24000, den=1001)) == "23.976"
    assert format_frame_rate(ClockRate(num=25, den=1)) == "25"
    assert format_frame_rate(ClockRate(num=30000, den=1001)) == "29.97"
    assert format_frame_rate(ClockRate(num=30, den=1)) == "30"
    assert (60, 1) in SUPPORTED_FPS
    with pytest.raises(Exception):
        format_frame_rate(ClockRate(num=12, den=1))

    # bus_groups maps cues deterministically by DX/MX/FX/AMB
    dummy_pin = Pin(id="P", version="1", path="a.wav", sha256="a" * 64)
    recipe = SoundRecipe(
        format="post-sound/1", sample_rate=48000, channels=2, sample_count=48000,
        picture=dummy_pin, picture_fps=ClockRate(num=30, den=1),
        cues=(
            SoundCue(id="C1", stem_id="S1", at_sample=0, gain_db=0.0, bus="DX"),
            SoundCue(id="C2", stem_id="S2", at_sample=0, gain_db=-6.0, bus="MX"),
            SoundCue(id="C3", stem_id="S3", at_sample=0, gain_db=-3.0, bus="DX"),
        ),
    )
    from postproduction.backends.base import CapabilitySnapshot
    from postproduction.environment.models import Tool
    plan = SoundPlan(
        workspace=Path("/tmp/sc"), owner="o",
        capability=CapabilitySnapshot(tool=Tool.SOUNDCRAFT, binary_path="/bin/true", binary_sha256="b" * 64, version="1", command_ids=()),
        recipe=recipe, recipe_pin=dummy_pin, stems=(), sources=(),
    )
    imports = (
        NativeAudioImport(channels=2, clip=1, frames=48000, source=1, track=10),
        NativeAudioImport(channels=2, clip=2, frames=48000, source=2, track=11),
        NativeAudioImport(channels=2, clip=3, frames=48000, source=3, track=12),
    )
    assert bus_groups(plan, imports) == {"DX": (10, 12), "MX": (11,)}
