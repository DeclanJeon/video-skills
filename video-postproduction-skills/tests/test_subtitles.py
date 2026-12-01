"""E1: Korean subtitle width, wrapping, lint (Netflix Korean TTSG / general requirements), SRT/VTT."""
import pytest

from conftest import require


def cue(start, end, text, **kw):
    return require("subtitles", "SubCue")(start_frame=start, end_frame=end, text=text, **kw)


def test_korean_width_counts_latin_space_punct_as_half():
    width = require("subtitles", "korean_width")
    assert width("안녕하세요") == 5
    assert width("OK 좋아!") == 0.5 * 2 + 0.5 + 2 + 0.5


def test_wrap_keeps_one_line_when_it_fits_and_splits_on_spaces_into_two():
    wrap = require("subtitles", "wrap_korean")
    assert wrap("짧은 자막입니다") == ("짧은 자막입니다",)
    lines = wrap("오늘은 정말 오랫동안 기다렸던 그 날이 드디어 왔어요")
    assert len(lines) == 2 and all(require("subtitles", "korean_width")(l) <= 16 for l in lines)
    assert " ".join(lines) == "오늘은 정말 오랫동안 기다렸던 그 날이 드디어 왔어요"


def test_wrap_rejects_text_that_cannot_fit_two_lines():
    with pytest.raises(require("errors", "ContractError")):
        require("subtitles", "wrap_korean")("가나다라마바사아자차카타파하 " * 3)


def test_lint_reports_each_rule():
    lint = require("subtitles", "lint_subtitles")
    issues = lint((cue(0, 10, "너무 짧아요"),                       # < 20 frames @24
                   cue(5, 40, "겹치는 자막"),                       # overlaps previous
                   cue(48, 48 + 24 * 8, "칠 초를 넘김"),            # > 7 s
                   cue(300, 330, "읽기 속도가 너무 빠른 아주 긴 자막 문장입니다요")), fps=24)
    kinds = {i.kind for i in issues}
    assert {"min_duration", "overlap", "max_duration", "reading_speed"} <= kinds


def test_lint_clean_set_has_no_issues():
    lint = require("subtitles", "lint_subtitles")
    assert lint((cue(0, 48, "안녕하세요"), cue(60, 120, "반갑습니다")), fps=24) == ()


def test_render_srt_and_vtt_are_frame_exact():
    srt, vtt = require("subtitles", "render_srt"), require("subtitles", "render_vtt")
    cues = (cue(12, 36, "첫 번째"), cue(43, 67, "오늘은 정말 오랫동안 기다렸던 그 날이 드디어 왔어요"))
    s = srt(cues, fps=24)
    assert s.startswith("1\n00:00:00,500 --> 00:00:01,500\n첫 번째\n\n2\n00:00:01,792 --> 00:00:02,792\n")
    assert s.count("\n", s.index("00:00:01,792")) >= 3  # wrapped into two lines
    v = vtt(cues, fps=24)
    assert v.startswith("WEBVTT\n\n00:00:00.500 --> 00:00:01.500\n첫 번째\n")


def test_parse_srt_roundtrip():
    srt, parse = require("subtitles", "render_srt"), require("subtitles", "parse_srt")
    cues = (cue(12, 36, "첫 번째"), cue(43, 67, "두 번째 자막"))
    back = parse(srt(cues, fps=24), fps=24)
    assert [(c.start_frame, c.end_frame, c.text) for c in back] == [(12, 36, "첫 번째"), (43, 67, "두 번째 자막")]
