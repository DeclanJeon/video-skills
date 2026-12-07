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
    candidates = lfs.propose_highlight_clips(transcript, scenes, silences, target_duration_s=2.0, max_candidates=2)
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
