"""롱폼→쇼츠 proposal primitive: 자동 삭제가 아니라 승인 가능한 후보를 만든다."""
from __future__ import annotations

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import pytest

from postproduction import longform_shorts as lfs  # noqa: E402


def word(start, end, text):
    return {"start": start, "end": end, "word": text}


def test_word_gap_silence_proposals_are_bounded_and_sorted():
    words = [word(1.0, 1.4, "안녕"), word(4.1, 4.5, "반갑"), word(4.7, 5.0, "습니다")]
    proposals = lfs.propose_word_gap_silences(words, min_gap_s=1.0, padding_s=0.1)
    assert proposals == [{"start": 1.5, "end": 4.0, "kind": "word_gap", "reason": "speech_gap", "score": 1.0}]


def test_short_gap_is_not_proposed():
    words = [word(0.0, 0.4, "a"), word(0.8, 1.0, "b")]
    assert lfs.propose_word_gap_silences(words, min_gap_s=1.0, padding_s=0.1) == []


def test_highlight_candidates_use_scene_boundaries_and_exclude_silence():
    transcript = [word(0.0, 0.3, "오늘"), word(0.4, 0.9, "핵심"), word(1.0, 1.4, "공개"),
                  word(3.0, 3.5, "결론"), word(3.6, 4.0, "정리")]
    scenes = [{"start": 0.0, "end": 2.0}, {"start": 2.0, "end": 5.0}]
    silences = [{"start": 1.5, "end": 2.9}]
    candidates = lfs.propose_highlight_clips(transcript, scenes, silences, target_duration_s=2.0, max_candidates=2,
                                             min_duration_s=1.0, min_words=1)  # micro-scale fixture: duration policy is exercised separately
    assert len(candidates) == 1
    assert candidates[0]["start"] == 0.0
    assert candidates[0]["end"] == 2.0
    assert candidates[0]["approval_state"] == "proposal"
    assert candidates[0]["reasons"]


def test_clip_plan_requires_explicit_human_approval():
    plan = {"version": 1, "source": "in.mp4", "clips": [{"clip_id": "c1", "start": 0, "end": 30, "approval_state": "proposal"}]}
    errors = lfs.validate_clip_plan(plan)
    assert any("approved" in e for e in errors)


def test_valid_clip_plan_passes():
    plan = {"version": 1, "source": "in.mp4", "approved_by": "human", "approved_at": "2026-12-07T23:30:00+09:00",
            "clips": [{"clip_id": "c1", "start": 0, "end": 30, "approval_state": "approved"}]}
    assert lfs.validate_clip_plan(plan) == []


def test_tiny_scenes_never_produce_tiny_clips():
    """Real-data regression 2026-12-08: a 1s edited scene yielded a useless 1s 'highlight'."""
    words = [word(float(i), float(i) + 0.4, f"w{i}") for i in range(0, 40, 2)]
    scenes = [{"start": 0.0, "end": 1.0}, {"start": 1.0, "end": 2.0}, {"start": 2.0, "end": 40.0}]
    candidates = lfs.propose_highlight_clips(words, scenes, [], target_duration_s=30.0, max_candidates=5)
    for candidate in candidates:
        assert candidate["end"] - candidate["start"] >= 15.0, "no clip shorter than min_duration_s"
        assert len([w for w in words if candidate["start"] <= w["start"] and w["end"] <= candidate["end"]]) >= 5


def test_window_extends_across_later_scene_boundaries():
    words = [word(float(i), float(i) + 0.4, f"w{i}") for i in range(0, 30, 1)]
    scenes = [{"start": 0.0, "end": 1.0}, {"start": 1.0, "end": 2.0}, {"start": 2.0, "end": 30.0}]
    candidates = lfs.propose_highlight_clips(words, scenes, [], target_duration_s=20.0, max_candidates=5)
    assert candidates and candidates[0]["end"] == 20.0, "windows reach target duration across internal cuts"
