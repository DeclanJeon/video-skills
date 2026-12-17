"""11회차: 자막·캡션 동기 QA — 패킹 경계, 커버리지 3밴드, ASR 신뢰도, 언어/speaker, forced 정직화."""
from __future__ import annotations

import json
import subprocess
import sys
import wave
from hashlib import sha256
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parent
for path in (ROOT / "caption-direction/assets", ROOT / "caption-direction/scripts", ROOT,
             REPO / "scripts"):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from caption_design.profiles import load_profile  # noqa: E402
from postproduction.caption_only import asr_to_cues, caption_only_qa, render_caption  # noqa: E402
from postproduction.caption_only_models import CaptionOnlyRequest  # noqa: E402
from postproduction.subtitles import (  # noqa: E402
    SubCue, lint_subtitles, parse_sidecar, render_srt, render_vtt, text_width, wrap_text,
)

PROFILE = "shorts-ko-impact-vo"


def profile():
    return load_profile(PROFILE, directory=ROOT / "caption-direction/profiles")


def seg(words, **kw):
    base = {"id": 0, "start": words[0]["start"], "end": words[-1]["end"],
            "text": " ".join(w["word"] for w in words), "words": words}
    base.update(kw)
    return base


def word(text, start, end, **kw):
    return {"word": text, "start": start, "end": end, **kw}


# --- P0 패킹 경계 -----------------------------------------------------------

def test_speaker_change_forces_page_split_and_keeps_speaker():
    source = {"segments": [
        seg([word("안녕", 0.0, 0.5)], speaker="A"),
        seg([word("반가워", 0.6, 1.1)], speaker="B"),
    ]}
    pages = asr_to_cues(source, fps=24, profile=profile())["pages"]
    assert len(pages) == 2
    assert [p["speaker"] for p in pages] == ["A", "B"]
    assert pages[1]["start"] >= 0.58  # 프레임 양자화 허용  # B 대사가 일찍 뜨지 않는다


def test_long_silence_forces_page_split():
    source = {"segments": [seg([word("먼저", 0.0, 0.5), word("나중", 8.0, 8.5)])]}
    pages = asr_to_cues(source, fps=24, profile=profile())["pages"]
    assert len(pages) == 2
    assert pages[0]["end"] <= 1.0
    assert pages[1]["start"] == pytest.approx(8.0)


def test_sentence_end_forces_page_split():
    source = {"segments": [seg([word("끝났다.", 0.0, 0.5), word("다음", 0.55, 1.0)])]}
    pages = asr_to_cues(source, fps=24, profile=profile())["pages"]
    assert len(pages) == 2


def test_seven_second_cap_splits_at_word_boundary_with_warning():
    words = [word("가", i * 0.9, i * 0.9 + 0.8) for i in range(12)]  # 0..10.7s
    doc = asr_to_cues({"segments": [seg(words)]}, fps=24, profile=profile())
    pages = doc["pages"]
    assert len(pages) >= 2
    assert all(p["end"] - p["start"] <= 7.0 + 1e-6 for p in pages)
    flat = [t for p in pages for t in " ".join(p["lines"]).split()]
    assert flat == ["가"] * 12  # 단어 소실 없음
    assert any(w.startswith("split:max_duration") for w in doc["warnings"])


def test_single_long_word_truncation_is_warned_not_silent():
    source = {"segments": [seg([word("길다", 0.0, 20.0)])]}
    doc = asr_to_cues(source, fps=24, profile=profile())
    assert doc["pages"][0]["end"] - doc["pages"][0]["start"] == pytest.approx(7.0)
    assert any(w.startswith("truncated:max_duration") for w in doc["warnings"])


def test_fps_quantizes_page_boundaries():
    source = {"segments": [seg([word("가", 0.03, 0.91)])]}
    pages = asr_to_cues(source, fps=24, profile=profile())["pages"]
    for page in pages:
        for key in ("start", "end"):
            assert abs(page[key] * 24 - round(page[key] * 24)) < 0.03


# --- P1 ASR 신뢰도 ----------------------------------------------------------

def test_low_confidence_asr_goes_to_review_queue_not_deleted():
    source = {"segments": [seg(
        [word("확실", 0.0, 0.4, probability=0.99),
         word("환각", 0.5, 0.9, probability=0.01)],
        avg_logprob=-2.0, no_speech_prob=0.99)]}
    doc = asr_to_cues(source, fps=24, profile=profile(), asr_model="small", vad_used=False)
    flat = " ".join(" ".join(p["lines"]) for p in doc["pages"])
    assert "환각" in flat  # 자동 삭제 금지
    review_texts = {r["text"] for r in doc["review"]}
    assert "환각" in review_texts
    entry = next(r for r in doc["review"] if r["text"] == "환각")
    assert entry["probability"] == pytest.approx(0.01)
    assert entry["no_speech_prob"] == pytest.approx(0.99)
    assert any("low_word_probability" in r for r in entry["reasons"])
    assert doc["asr"] == {"model": "small", "vad_used": False}


# --- P0 QA 커버리지 ---------------------------------------------------------

def cues(*pages):
    return {"pages": [{"start": s, "end": e, "lines": list(lines)} for s, e, lines in pages]}


def test_qa_without_speech_keeps_legacy_contract_and_unverified_sync():
    qa = caption_only_qa(cues((0.1, 0.9, ["가나다라마", "바사아자차"])),
                         profile(), media_duration_s=60.0, mode="vo")
    assert qa.verdict == "PASS"
    assert qa.sync_band == "unverified"
    assert qa.coverage is None


def test_qa_intro_allowance_without_speech():
    late = cues((3.0, 3.8, ["가나다라마", "바사아자차"]))
    assert caption_only_qa(late, profile(), media_duration_s=10.0, mode="vo").verdict == "FAIL"
    qa = caption_only_qa(late, profile(), media_duration_s=10.0, mode="vo", intro_s=3.0)
    assert qa.verdict == "PASS"


def test_qa_speech_coverage_fail_band_is_warning_not_verdict():
    # 60초 영상에 자막 1장: speech 대부분이 자막 없이 지나간다.
    qa = caption_only_qa(cues((0.1, 0.9, ["가나다라마", "바사아자차"])), profile(),
                         media_duration_s=60.0, mode="vo", speech=[(0.1, 59.0)])
    assert qa.sync_band == "fail"
    assert qa.coverage is not None and qa.coverage < 0.1
    assert qa.verdict == "PASS"  # 경고 모드: 기존 PASS/FAIL 계약 유지
    assert any(w.startswith("sync:speech_coverage:fail") for w in qa.warnings)
    assert qa.review and qa.review[0]["reason"] == "speech_without_caption"


def test_qa_intro_speech_relative_offset_passes():
    # 인트로 3초 뒤 나레이션 시작: 절대 기준이면 FAIL 오탐, 상대 기준이면 pass.
    qa = caption_only_qa(cues((3.05, 3.9, ["가나다라마", "바사아자차"])), profile(),
                         media_duration_s=10.0, mode="vo", speech=[(3.0, 3.9)])
    assert qa.verdict == "PASS"
    assert qa.sync_band == "pass"
    assert qa.coverage == pytest.approx(1.0, abs=0.15)


def test_qa_caption_over_silence_flags_silence_ratio():
    qa = caption_only_qa(cues((0.1, 4.0, ["가나다라마", "바사아자차"])), profile(),
                         media_duration_s=10.0, mode="vo", speech=[(0.1, 0.9)])
    assert qa.sync_band in {"review", "fail"}
    assert any("caption_silence_ratio" in w for w in qa.warnings)


# --- P1 render QA 배선 ------------------------------------------------------

def test_render_caption_reports_qa_verdict(tmp_path):
    media = tmp_path / "src.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-xerror", "-y", "-f", "lavfi", "-i",
                    "color=c=0x202028:s=270x480:d=1.4:r=24", "-f", "lavfi", "-i",
                    "sine=frequency=440:duration=1.4", "-shortest", "-c:v", "libx264",
                    "-c:a", "aac", str(media)], check=True)
    transcript = tmp_path / "transcript.json"
    # 미디어 끝을 넘는 자막 -> QA FAIL이지만 경고 모드라 번인은 진행되고 결과가 실린다.
    transcript.write_text(json.dumps(
        {"pages": [{"start": 0.1, "end": 2.4, "lines": ["가나다라마", "바사아자차"]}]},
        ensure_ascii=False), encoding="utf-8")
    request = CaptionOnlyRequest.model_validate({
        "video": {"id": "src.mp4", "version": "1", "path": "src.mp4",
                  "sha256": sha256(media.read_bytes()).hexdigest()},
        "language": "ko", "delivery_platform": "shorts", "style_tone": "impact",
        "transcript_source": "supplied",
        "transcript": {"id": "transcript.json", "version": "1", "path": "transcript.json",
                       "sha256": sha256(transcript.read_bytes()).hexdigest()},
        "fps": 24,
        "absent_context": ("production_provenance", "cut_numbers", "characters",
                           "director_intent"),
    })
    result = render_caption(request, tmp_path, tmp_path / "out.mp4")
    assert result.qa_verdict == "FAIL"
    assert "last_end_s" in result.qa_reasons
    assert any("caption QA FAIL" in w for w in result.qa_warnings)


# --- P2 subtitles 언어/speaker/파싱 ----------------------------------------

def test_subtitles_language_rules_differ():
    assert text_width("hello world", "en") == 11
    assert text_width("こんにちは", "ja") == 5
    long_en = "this is a fairly long english caption line here"
    assert len(wrap_text(long_en, language="en")) <= 2  # en 42자 폭이면 2줄 안에 든다
    with pytest.raises(Exception):
        wrap_text("가" * 40, language="ko")  # 한국어 16자 폭으로는 안 들어간다
    assert len(wrap_text("a" * 40, language="en")) == 1  # en 42자 폭이면 한 줄
    en_cues = (SubCue(start_frame=0, end_frame=48, text="hello world this is english"),)
    assert lint_subtitles(en_cues, fps=24, language="en") == ()


def test_speaker_preserved_in_srt_and_vtt_roundtrip():
    cues_in = (SubCue(start_frame=12, end_frame=60, text="안녕하세요", speaker="서윤"),
               SubCue(start_frame=72, end_frame=120, text="반갑습니다", speaker="민준"))
    for rendered in (render_srt(cues_in, fps=24), render_vtt(cues_in, fps=24)):
        back = parse_sidecar(rendered, fps=24)
        assert [(c.speaker, c.text) for c in back] == [("서윤", "안녕하세요"), ("민준", "반갑습니다")]


def test_parse_sidecar_skips_note_style_and_strips_inline_tags():
    vtt = (
        "WEBVTT - title\nKind: captions\n\n"
        "NOTE this is a comment\nspanning two lines\n\n"
        "STYLE\n::cue { color: lime }\n\n"
        "REGION\nid:fred\n\n"
        "cue-1\n00:00.500 --> 00:01.500 align:start position:0%\n"
        "<v 서윤><i>안녕</i>하세요</v>\n\n"
        "00:00:02.000 --> 00:00:03.000\n<b>반갑</b>습니다 &amp; 환영\n"
    )
    cues_out = parse_sidecar(vtt, fps=24)
    assert len(cues_out) == 2
    assert cues_out[0].speaker == "서윤"
    assert cues_out[0].text == "안녕하세요"
    assert cues_out[0].start_frame == 12
    assert cues_out[1].text == "반갑습니다 & 환영"


# --- P1 forced_captions 정직화 ---------------------------------------------

def _wav(path: Path, bursts=((0.2, 1.8), (2.1, 3.7)), duration=4.0):
    import math
    sr = 16000
    frames = []
    for i in range(int(sr * duration)):
        t = i / sr
        on = any(a <= t <= b for a, b in bursts)
        frames.append(int(0.4 * 32767 * math.sin(2 * math.pi * 220 * t)) if on else 0)
    import struct
    with wave.open(str(path), "wb") as wf:
        wf.setparams((1, 2, sr, len(frames), "NONE", "not compressed"))
        wf.writeframes(struct.pack(f"<{len(frames)}h", *frames))
    return path


def test_forced_captions_report_is_honest_about_proportional_method(tmp_path):
    from motion_kit.forced_captions import align_clauses_with_report
    wav = _wav(tmp_path / "speech.wav")
    pages, report = align_clauses_with_report(
        ["첫 번째 문장입니다.", "두 번째 문장도 정렬됩니다."], wav, max_chars=24)
    assert len(pages) == 2
    assert report["method"] == "speech_activity_proportional"
    assert report["forced_alignment"] is False
    assert 0.0 <= report["coverage"] <= 1.0
    assert len(report["clause_speech_ratio"]) == 2
    assert report["script_chars"] > 0
    assert "warnings" in report


def test_forced_captions_mismatch_warns(tmp_path):
    from motion_kit.forced_captions import align_clauses_with_report
    wav = _wav(tmp_path / "speech.wav")
    # 음성은 3초 넘게 있는데 스크립트는 한 글자: 불일치 경고가 떠야 한다.
    _, report = align_clauses_with_report(["가"], wav)
    assert any("mismatch" in w or "coverage" in w for w in report["warnings"])
