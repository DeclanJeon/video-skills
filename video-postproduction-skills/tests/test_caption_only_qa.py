"""자막 전용 QA: 공유 검사기를 재사용하고, 측정 못 한 것은 PASS로 세지 않는다."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
CAPTION_ASSETS = ROOT / "caption-direction/assets"
for path in (CAPTION_ASSETS, ROOT):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from caption_design.profiles import load_profile  # noqa: E402
from postproduction.caption_only import caption_only_qa  # noqa: E402

PROFILE = "shorts-ko-impact-vo"


def profile():
    return load_profile(PROFILE, directory=ROOT / "caption-direction/profiles")


def cues(*pages):
    return {"pages": [{"start": start, "end": end, "lines": list(lines)} for start, end, lines in pages]}


GOOD = cues((0.1, 0.9, ["가나다라마", "바사아자차"]))


def codes(qa):
    return set(qa.reasons)


def test_clean_captions_pass():
    qa = caption_only_qa(GOOD, profile(), media_duration_s=1.4, mode="vo")
    assert qa.verdict == "PASS"
    assert qa.reasons == ()
    assert all(metric.passed for metric in qa.metrics)


def test_caption_past_the_media_end_fails():
    qa = caption_only_qa(cues((0.1, 0.9, ["가나다라마", "바사아자차"]),
                              (1.2, 2.0, ["카타파하거", "너더러머버"])), profile(),
                         media_duration_s=1.4, mode="vo")
    assert qa.verdict == "FAIL"
    assert "last_end_s" in codes(qa)


def test_late_first_caption_fails():
    qa = caption_only_qa(cues((0.9, 1.2, ["가나다라마바"])), profile(),
                         media_duration_s=1.4, mode="vo")
    assert "first_start_s" in codes(qa)


def test_profile_rule_violation_fails_through_the_shared_validator():
    qa = caption_only_qa(cues((0.0, 0.2, ["가나다라마바사아자차카타파하거너더러"])), profile(),
                         media_duration_s=1.4, mode="vo")
    assert "pages_validate_errors" in codes(qa)


def test_leftover_punctuation_fails_under_strip_policy():
    qa = caption_only_qa(cues((0.1, 0.9, ["가나다라마,", "바사아자차."])), profile(),
                         media_duration_s=1.4, mode="vo")
    assert "punctuation" in codes(qa)


def test_unmeasured_dimensions_are_named_not_passed():
    qa = caption_only_qa(GOOD, profile(), media_duration_s=1.4, mode="vo")
    assert set(qa.unverified) == {"asr_accuracy", "visual_quality", "safe_area_pixels"}
