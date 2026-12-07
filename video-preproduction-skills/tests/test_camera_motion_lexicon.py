"""카메라 무빙 어휘 카드: 의도·모델 방언·실패모드·검증을 함께 고정한다."""
from __future__ import annotations

import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import camera_motion_lexicon as cml  # noqa: E402

LEXICON = ROOT / "cinematographer" / "references" / "camera-motion-lexicon.yaml"


def test_shipped_lexicon_validates():
    data = yaml.safe_load(LEXICON.read_text(encoding="utf-8"))
    assert cml.validate(data) == []
    assert len(data["moves"]) >= 6


def test_each_move_has_model_variants_and_validation_matrix():
    data = yaml.safe_load(LEXICON.read_text(encoding="utf-8"))
    for move in data["moves"]:
        assert {"veo", "kling", "seedance"} <= set(move["prompt_variants"])
        assert move["validation"]["required_tests"]
        assert move["failure_modes"]
        assert move["genre_fit"]


def test_lookup_returns_single_move_or_none():
    data = yaml.safe_load(LEXICON.read_text(encoding="utf-8"))
    hit = cml.find_move(data, "CAM-dolly-in-reveal")
    assert hit and hit["intent"] == "reveal_hidden_truth"
    assert cml.find_move(data, "CAM-no-such-move") is None


def test_validator_rejects_prompt_variant_without_motion_language():
    data = yaml.safe_load(LEXICON.read_text(encoding="utf-8"))
    data["moves"][0]["prompt_variants"]["veo"] = "beautiful cinematic shot"
    errors = cml.validate(data)
    assert any("motion language" in e for e in errors)
