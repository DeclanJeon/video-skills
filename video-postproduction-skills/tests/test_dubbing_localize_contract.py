"""더빙/로컬라이제이션 계획은 권리·화자 동의·optional backend 게이트를 요구한다."""
from __future__ import annotations

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from postproduction import dubbing_localize as dl  # noqa: E402


def valid_plan():
    return {"version": 1, "source": "input.mp4", "target_language": "en", "rights_confirmed": True,
            "voice_consent_confirmed": True, "speakers": [{"speaker_id": "s1", "source_name": "host", "voice_backend": "mimvox", "consent": "explicit"}],
            "backend": {"name": "mimvox", "selection": "optional_adapter", "status": "not_evaluated", "omission_reason": None},
            "qa": {"loudness": True, "timing_alignment": True, "translation_review": True}}


def test_valid_plan_passes():
    assert dl.validate_localization_plan(valid_plan()) == []


def test_voice_consent_is_required():
    plan = valid_plan(); plan["voice_consent_confirmed"] = False
    assert any("voice consent" in e for e in dl.validate_localization_plan(plan))


def test_unqualified_required_backend_is_rejected():
    plan = valid_plan(); plan["backend"] = {"name": "mimvox", "selection": "required", "status": "assumed_ready"}
    errors = dl.validate_localization_plan(plan)
    assert any("optional_adapter" in e or "not_evaluated" in e for e in errors)


def test_optional_backend_can_be_omitted_only_with_reason():
    plan = valid_plan(); plan["backend"] = {"name": "mimvox", "selection": "optional_adapter", "status": "omitted"}
    assert any("omission" in e for e in dl.validate_localization_plan(plan))
    plan["backend"]["omission_reason"] = "Korean quality and license benchmark incomplete"
    assert dl.validate_localization_plan(plan) == []
