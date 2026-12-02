"""Unit tests for drama caption orphan_word_guard and style_variant (ASS + PNG)."""
from __future__ import annotations

from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
CAPTION_ASSETS = ROOT / "caption-direction/assets"
CAPTION_SCRIPTS = ROOT / "caption-direction/scripts"
for p in (CAPTION_ASSETS, CAPTION_SCRIPTS):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from caption_design.profiles import load_profile, validate_pages  # noqa: E402
import build_ass  # noqa: E402
import render_caption_pngs  # noqa: E402


def test_orphan_word_guard_catches_ch01_examples() -> None:
    prof = load_profile("longform-ko-tech-scrim")
    pages = [
        {"start": 0.0, "end": 1.8, "lines": ["어린애야. 애한테 소리 지르지", "마."]},
        {"start": 1.8, "end": 3.5, "lines": ["쇳소리가 났는데… 왜 안", "와요?"]},
        {"start": 3.5, "end": 5.3, "lines": ["누군가 신호로 부르고 있다는", "거예요?"]},
    ]
    errors_soft, warns_soft = validate_pages(pages, prof, strict_orphan_guard=False)
    assert not errors_soft
    orphan_warns = [w for w in warns_soft if "고아 단어" in w]
    assert len(orphan_warns) == 3

    errors_strict, _ = validate_pages(pages, prof, strict_orphan_guard=True)
    assert len(errors_strict) == 3


def test_balanced_lines_and_style_variants_pass() -> None:
    prof = load_profile("longform-ko-tech-scrim")
    cues = {
        "pages": [
            {"start": 0.0, "end": 1.8, "lines": ["어린애야.", "애한테 소리 지르지 마."]},
            {
                "start": 1.8,
                "end": 3.6,
                "lines": ["표적 에스 공일칠,", "달빛마트 내부 확인."],
                "style_variant": "radio",
            },
            {
                "start": 3.6,
                "end": 5.2,
                "lines": ["설마 지금 여기로 오는 건가."],
                "style_variant": "monologue",
            },
        ]
    }
    ass_text, warns = build_ass.build_ass_text(cues, prof, strict_orphan_guard=True)
    assert not warns
    assert "\\i1\\c&H0080D5FF&" in ass_text
    assert "\\i1\\c&H00F2E6E6&" in ass_text


def test_render_caption_pngs_strict_orphan_and_style_variant(tmp_path: Path) -> None:
    prof = load_profile("longform-ko-tech-scrim")
    bad_cues = {"pages": [{"start": 0.0, "end": 1.8, "lines": ["어린애야. 애한테 소리 지르지", "마."]}]}
    with pytest.raises(SystemExit):
        render_caption_pngs.render_pngs(bad_cues, tmp_path / "bad", prof, strict_orphan_guard=True)

    good_cues = {
        "pages": [
            {"start": 0.0, "end": 1.8, "lines": ["표적 에스 공일칠,", "달빛마트 내부 확인."], "style_variant": "radio"},
        ]
    }
    out_dir = tmp_path / "good"
    render_caption_pngs.render_pngs(good_cues, out_dir, prof, strict_orphan_guard=True)
    assert (out_dir / "p01.png").is_file()
