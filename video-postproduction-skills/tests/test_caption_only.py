"""자막 단독 경로(C4): ASR→cues→프로필 선택→libass 번인. PostState를 만들지 않는다."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
CAPTION_ASSETS = ROOT / "caption-direction/assets"
CAPTION_SCRIPTS = ROOT / "caption-direction/scripts"
for path in (CAPTION_ASSETS, CAPTION_SCRIPTS, ROOT):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

import build_ass  # noqa: E402
from caption_design.profiles import load_profile, validate_pages  # noqa: E402
from postproduction.caption_only import (  # noqa: E402
    asr_to_cues, burn_captions, caption_burn_capability, select_caption_profile,
)
from postproduction.errors import ContractError  # noqa: E402

PROFILE = "shorts-ko-impact-vo"
FPS = 24


def profile():
    return load_profile(PROFILE, directory=ROOT / "caption-direction/profiles")


def transcript(token="가나다", count=12, step=0.115, gap=0.0):
    words, t = [], 0.0
    for _ in range(count):
        words.append({"word": token, "start": round(t, 3), "end": round(t + step, 3)})
        t += step + gap
    return {"segments": [{"id": 0, "start": 0.0, "end": round(t, 3),
                          "text": " ".join(word["word"] for word in words), "words": words}]}


def pages_of(transcript_source, **changes):
    return asr_to_cues(transcript_source, fps=FPS, profile=profile(), **changes)["pages"]


def test_words_are_preserved_in_order_without_overlap():
    words = ["가나다"] * 12
    pages = pages_of(transcript())
    flat = [token for page in pages for token in " ".join(page["lines"]).split()]
    assert flat == words
    # 공백도 폭에 포함된다(korean_width): 4토큰=13.5단위, 5토큰=17단위이지만 CPS가 상한을 넘는다.
    assert [len(" ".join(page["lines"]).split()) for page in pages] == [4, 4, 4]
    assert all(page["start"] < page["end"] for page in pages)
    assert all(left["end"] <= right["start"] for left, right in zip(pages, pages[1:]))


def test_pages_respect_profile_line_and_char_limits():
    prof = profile()
    for page in pages_of(transcript()):
        assert len(page["lines"]) <= prof.max_lines
        assert sum(len(line.replace(" ", "")) for line in page["lines"]) <= prof.max_chars_per_page
        assert all(len(line.replace(" ", "")) <= prof.max_chars_per_line for line in page["lines"])


def test_pages_pass_the_shared_validator_without_errors():
    errors, _ = validate_pages(pages_of(transcript()), profile(), mode="vo")
    assert errors == []


def test_segment_without_word_timings_becomes_one_page_when_it_fits():
    source = {"segments": [{"id": 0, "start": 0.0, "end": 1.0, "text": "기다려"}]}
    pages = pages_of(source)
    assert len(pages) == 1
    assert pages[0]["start"] == pytest.approx(0.0)
    assert pages[0]["end"] == pytest.approx(1.0)
    assert pages[0]["lines"] == ["기다려"]


def test_segment_without_word_timings_is_rejected_when_it_cannot_be_split():
    source = {"segments": [{"id": 0, "start": 0.0, "end": 3.0, "text": "가" * 40}]}
    with pytest.raises(ContractError) as error:
        pages_of(source)
    assert error.value.stage == "caption_only"
    assert "word" in error.value.detail.lower()


def test_short_page_is_extended_to_min_duration_without_overlap():
    source = {"segments": [{"id": 0, "start": 0.0, "end": 0.1, "text": "네",
                            "words": [{"word": "네", "start": 0.0, "end": 0.1}]}]}
    pages = asr_to_cues(source, fps=FPS, profile=profile(), min_dur_s=0.8)["pages"]
    assert pages[0]["end"] - pages[0]["start"] == pytest.approx(0.8)


def test_punctuation_is_stripped_when_the_profile_asks_for_it():
    source = {"segments": [{"id": 0, "start": 0.0, "end": 0.5, "text": "기다려, 서",
                            "words": [{"word": "기다려,", "start": 0.0, "end": 0.3},
                                      {"word": "서", "start": 0.3, "end": 0.5}]}]}
    pages = pages_of(source)
    assert "," not in " ".join(" ".join(page["lines"]) for page in pages)


@pytest.mark.parametrize("platform, language, tone", [
    ("shorts", "ko", "clean"),
    ("shorts", "en", "impact"),
    ("youtube_longform", "ko", "insider"),
])
def test_selected_profile_exists_as_a_file(platform, language, tone):
    name = select_caption_profile(platform, language, tone)
    path = ROOT / "caption-direction/profiles" / f"{name}.json"
    assert path.is_file(), name
    assert json.loads(path.read_text(encoding="utf-8"))["name"] == name


def test_selection_is_deterministic_and_tone_changes_the_profile():
    assert select_caption_profile("shorts", "ko", "clean") == select_caption_profile("shorts", "ko", "clean")
    assert select_caption_profile("shorts", "ko", "clean") != select_caption_profile("shorts", "ko", "impact")


@pytest.mark.parametrize("platform, language, tone", [
    ("netflix", "ko", "clean"),
    ("shorts", "xx", "impact"),
    ("shorts", "ko", "dramatic"),
])
def test_unknown_selection_input_is_rejected(platform, language, tone):
    with pytest.raises(ContractError) as error:
        select_caption_profile(platform, language, tone)
    assert error.value.stage == "caption_only"


def test_burn_writes_a_new_file_and_refuses_to_overwrite(tmp_path):
    media = _media(tmp_path / "src.mp4")
    ass = _ass(tmp_path / "captions.ass")
    out = burn_captions(media, ass, tmp_path / "out.mp4")
    assert out.exists() and out.stat().st_size > 0
    with pytest.raises(ContractError) as error:
        burn_captions(media, ass, out)
    assert error.value.stage == "caption_burn"


def test_burn_reports_a_missing_ass_filter_instead_of_guessing(tmp_path):
    fake = tmp_path / "ffmpeg"
    fake.write_text("#!/bin/sh\nfor a in \"$@\"; do if [ \"$a\" = \"-filters\" ]; then exit 0; fi; done\n"
                    "exit 1\n", encoding="utf-8")
    fake.chmod(0o755)
    assert caption_burn_capability(str(fake)) == {"libass": False}
    media = _media(tmp_path / "src.mp4")
    ass = _ass(tmp_path / "captions.ass")
    with pytest.raises(ContractError) as error:
        burn_captions(media, ass, tmp_path / "out.mp4", binary=str(fake))
    assert error.value.stage == "caption_burn"
    assert "libass" in error.value.detail


def test_full_chain_keeps_the_frame_count(tmp_path):
    media = _media(tmp_path / "src.mp4")
    cues = asr_to_cues(transcript(count=6), fps=FPS, profile=profile())
    text, warns = build_ass.build_ass_text(cues, profile(), mode="vo")
    ass = tmp_path / "captions.ass"
    ass.write_text(text, encoding="utf-8")
    out = burn_captions(media, ass, tmp_path / "out.mp4")
    assert _frames(out) == _frames(media)
    assert not [w for w in warns if "상한" in w]


def _media(path):
    subprocess.run(["ffmpeg", "-v", "error", "-xerror", "-y", "-f", "lavfi", "-i",
                    "color=c=0x202028:s=270x480:d=1.4:r=24", "-f", "lavfi", "-i",
                    "sine=frequency=440:duration=1.4", "-shortest", "-c:v", "libx264", "-c:a", "aac",
                    str(path)], check=True)
    return path


def _ass(path):
    text, _ = build_ass.build_ass_text({"pages": [{"start": 0.0, "end": 1.0, "lines": ["기다려"]}]},
                                       profile(), mode="vo")
    path.write_text(text, encoding="utf-8")
    return path


def _frames(path):
    return subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_frames",
                           "-show_entries", "stream=nb_read_frames", "-of", "csv=p=0", str(path)],
                          check=True, capture_output=True, text=True).stdout.strip()
