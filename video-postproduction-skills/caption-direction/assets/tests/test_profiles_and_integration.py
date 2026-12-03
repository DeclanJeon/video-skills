"""End-to-end tests for measured Shorts/Longform profiles, 16:9 planner scaling, ASS/PNG renderers, and post_bridge."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from _font_helper import TEST_FONT
from caption_design.models import AnalysisReport, DesignRequest, FPS, InputError, TextEvent
from caption_design.planner import design
from caption_design.post_bridge import cues_to_design_request, cues_to_quick_pages
from caption_design.profiles import list_profiles, load_profile, validate_pages
from caption_design.typography import FontRequest, resolve_font

SKILL_ROOT = Path(__file__).resolve().parents[2]
BUILD_ASS = SKILL_ROOT / "scripts" / "build_ass.py"
RENDER_PNGS = SKILL_ROOT / "scripts" / "render_caption_pngs.py"


def test_all_29_measured_profiles_load_are_verified_and_distinct():
    profiles = list_profiles()
    assert len(profiles) == 33
    shorts = [p for p in profiles if p.format_kind == "shorts"]
    longform = [p for p in profiles if p.format_kind == "longform"]
    assert len(shorts) == 17 and len(longform) == 16
    assert all(p.verified for p in profiles)
    assert len({p.archetype for p in profiles}) == 33
    assert {p.region for p in profiles} == {"kr", "us_global", "jp", "cn_tw", "eu_broadcast"}
    # All native 9:16 profiles protect the 78-100% bottom UI dead zone.
    assert all(p.band_range[1] <= 0.77 for p in shorts)
    # Insider-dry & historical-storybook profiles load cleanly.
    assert load_profile("longform-ko-insider-dry").backing_mode == "none"
    assert load_profile("shorts-ko-insider-dry").backing_mode == "none"
    assert load_profile("shorts-ko-storybook-singleline").max_lines == 1
    assert load_profile("longform-ko-storybook-singleline").max_lines == 1
    # Backward-compatible aliases resolve cleanly.
    assert load_profile("shorts-ko-1080x1920").name == "shorts-ko-impact-vo"
    assert load_profile("longform-ko-1920x1080").name == "longform-ko-tech-scrim"


def test_planner_scales_16x9_longform_profile_without_portrait_distortion():
    font = resolve_font(FontRequest(path=TEST_FONT, license_ref="OFL system font"))
    prof = load_profile("longform-ko-tech-scrim").to_channel_profile()
    assert (prof.reference_width, prof.reference_height) == (1920, 1080)

    ev = TextEvent(id="e1", text="아이폰 신기능 핵심 정리", start_frame=0, end_frame=60, recipe="fade")
    # 1080p native: 1:1 scale
    plan_1080 = design(
        DesignRequest(
            analysis=AnalysisReport(width=1920, height=1080, duration_frames=60, events=(ev,)),
            font=font,
            profile=prof,
        )
    )
    assert plan_1080.profile.font_px == 44
    assert plan_1080.profile.safe.y >= 850

    # 720p landscape: scales proportionally (2/3)
    plan_720 = design(
        DesignRequest(
            analysis=AnalysisReport(width=1280, height=720, duration_frames=60, events=(ev,)),
            font=font,
            profile=prof,
        )
    )
    assert plan_720.profile.font_px == 29
    assert plan_720.profile.safe.y + plan_720.profile.safe.height <= 720


def test_validate_pages_mode_vo_vs_silent_and_forbidden_emphasis():
    prof = load_profile("shorts-ko-impact-vo")
    # 12 chars in 0.5s = 24 CPS -> legal in VO mode (20-28), illegal in silent mode (3-6)
    vo_pages = [{"start": 0.0, "end": 0.5, "lines": ["지금바로확인", "핵심정리삼초"], "emph": ["핵심", "삼초"]}]
    err_vo, _ = validate_pages(vo_pages, prof, mode="vo", check_ass_syntax=True)
    assert err_vo == []
    err_silent, _ = validate_pages(vo_pages, prof, mode="silent", check_ass_syntax=True)
    assert any("CPS" in e for e in err_silent)

    # Particle / filler standalone emphasis is rejected
    bad_emph = [{"start": 0.0, "end": 1.0, "lines": ["그냥은핵심"], "emph": "은"}]
    errs, _ = validate_pages(bad_emph, prof, mode="silent")
    assert any("조사·어미·필러" in e for e in errs)

    # ASS syntax braces rejected
    bad_ass = [{"start": 0.0, "end": 1.0, "lines": ["{금지}텍스트"], "emph": None}]
    errs_ass, _ = validate_pages(bad_ass, prof, mode="silent", check_ass_syntax=True)
    assert any("ASS 예약 문자" in e for e in errs_ass)


def test_build_ass_renders_real_pixels_and_accent_in_libass_shorts_and_longform(tmp_path: Path):
    # 1) Shorts VO with 2 emphasis spans and valid closing '&' ASS color tags
    cues_shorts = {
        "pages": [
            {"start": 0.0, "end": 1.0, "lines": ["핵심 세가지", "지금 확인"], "emph": ["핵심", "지금"]},
        ],
        "style": {"font": "NanumSquare Neo", "fill": "#FFFFFF", "outline": "#000000", "accent": "#FFD400"},
    }
    cj = tmp_path / "shorts.json"
    ass_out = tmp_path / "shorts.ass"
    cj.write_text(json.dumps(cues_shorts, ensure_ascii=False), encoding="utf-8")
    r = subprocess.run([sys.executable, str(BUILD_ASS), str(cj), str(ass_out), "--profile", "shorts-ko-impact-vo", "--mode", "vo"], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr + r.stdout
    ass_text = ass_out.read_text(encoding="utf-8")
    assert "{\\c&H0000D4FF&}핵심{\\c&H00FFFFFF&}" in ass_text
    assert "{\\c&H0000D4FF&}지금{\\c&H00FFFFFF&}" in ass_text

    # Real ffmpeg libass render at t=0.5 (after 150ms fade-in)
    frame_png = tmp_path / "shorts_frame.png"
    rf = subprocess.run(
        ["ffmpeg", "-y", "-f", "lavfi", "-i", "color=black:s=1080x1920:r=24:d=1.2",
         "-vf", f"ass={ass_out}", "-ss", "0.5", "-frames:v", "1", str(frame_png)],
        capture_output=True, text=True,
    )
    assert rf.returncode == 0, rf.stderr
    arr = np.array(Image.open(frame_png).convert("RGB"))
    yellow_mask = (arr[:, :, 0] > 200) & (arr[:, :, 1] > 170) & (arr[:, :, 2] < 60)
    white_mask = (arr[:, :, 0] > 200) & (arr[:, :, 1] > 200) & (arr[:, :, 2] > 200)
    assert int(yellow_mask.sum()) > 1000, "accent color #FFD400 did not render"
    assert int(white_mask.sum()) > 1000, "base white text did not render"

    # 2) Longform News Ticker (full opaque white bar + left-aligned dark navy text)
    cues_long = {
        "pages": [
            {"start": 0.0, "end": 2.0, "lines": ["국내 AI 자막 엔진, 16:9 롱폼 실측 통합 완료."], "emph": None},
        ],
        "style": {"font": "NanumSquare Neo"},
    }
    lj = tmp_path / "long.json"
    lass = tmp_path / "long.ass"
    lj.write_text(json.dumps(cues_long, ensure_ascii=False), encoding="utf-8")
    rl = subprocess.run([sys.executable, str(BUILD_ASS), str(lj), str(lass), "--profile", "longform-ko-news-ticker"], capture_output=True, text=True)
    assert rl.returncode == 0, rl.stderr + rl.stdout
    lpng = tmp_path / "long_frame.png"
    rf2 = subprocess.run(
        ["ffmpeg", "-y", "-f", "lavfi", "-i", "color=black:s=1920x1080:r=24:d=2.2",
         "-vf", f"ass={lass}", "-ss", "1.0", "-frames:v", "1", str(lpng)],
        capture_output=True, text=True,
    )
    assert rf2.returncode == 0, rf2.stderr
    larr = np.array(Image.open(lpng).convert("RGB"))
    # Band 83-91% (y=896..982) must contain white opaque bar + dark navy glyphs
    band = larr[900:975, :, :]
    assert int(((band[:, :, 0] > 220) & (band[:, :, 1] > 220) & (band[:, :, 2] > 220)).sum()) > 50000
    assert int(((band[:, :, 0] < 60) & (band[:, :, 1] < 60) & (band[:, :, 2] < 80)).sum()) > 1000


def test_render_caption_pngs_validates_and_runs_ffmpeg_command(tmp_path: Path):
    # Invalid cues must fail (previously render_caption_pngs.py skipped validate!)
    bad_cues = {"pages": [{"start": 0.0, "end": 1.0, "lines": ["a", "b", "c"], "emph": None}]}
    bj = tmp_path / "bad.json"
    bj.write_text(json.dumps(bad_cues), encoding="utf-8")
    r_bad = subprocess.run([sys.executable, str(RENDER_PNGS), str(bj), str(tmp_path / "bad_out"), "--profile", "longform-ko-tech-scrim"], capture_output=True, text=True)
    assert r_bad.returncode != 0

    # Valid cues produce PNGs + runnable ffmpeg-command.sh
    good_cues = {
        "pages": [{"start": 0.2, "end": 1.8, "lines": ["반투명 스크림 테스트 문장입니다"], "emph": "스크림"}],
        "style": {"font": "NanumSquare Neo"},
    }
    gj = tmp_path / "good.json"
    gj.write_text(json.dumps(good_cues, ensure_ascii=False), encoding="utf-8")
    outdir = tmp_path / "png_out"
    r_ok = subprocess.run([sys.executable, str(RENDER_PNGS), str(gj), str(outdir), "--profile", "longform-ko-tech-scrim"], capture_output=True, text=True)
    assert r_ok.returncode == 0, r_ok.stderr + r_ok.stdout
    assert (outdir / "p01.png").is_file() and (outdir / "ffmpeg-command.sh").is_file()

    # Execute generated ffmpeg-command.sh on a real 2s synthetic 1080p clip
    src_mp4 = tmp_path / "src.mp4"
    dst_mp4 = tmp_path / "dst.mp4"
    subprocess.run(["ffmpeg", "-y", "-f", "lavfi", "-i", "color=black:s=1920x1080:r=24:d=2.0", "-c:v", "libx264", "-pix_fmt", "yuv420p", str(src_mp4)], check=True, capture_output=True)
    rb = subprocess.run(["bash", str(outdir / "ffmpeg-command.sh"), str(src_mp4), str(dst_mp4)], capture_output=True, text=True)
    assert rb.returncode == 0, rb.stderr
    chk_png = tmp_path / "chk.png"
    subprocess.run(["ffmpeg", "-y", "-ss", "1.0", "-i", str(dst_mp4), "-frames:v", "1", str(chk_png)], check=True, capture_output=True)
    arr = np.array(Image.open(chk_png).convert("RGB"))
    assert int((arr[880:1030, :, :].sum(axis=2) > 60).sum()) > 2000


def test_post_bridge_preserves_literal_text_and_blocks_fabricated_word_timings():
    font = resolve_font(FontRequest(path=TEST_FONT, license_ref="OFL system font"))
    prof = load_profile("longform-ko-explainer-bar")
    cues = [
        {
            "id": "CAP-1",
            "text": "승인된 원문 그대로 유지",
            "speaker": "Host",
            "kind": "dialogue",
            "master_range": {"start": 0, "end": 48},
            "word_highlight": False,
            "words": [],
        }
    ]
    req = cues_to_design_request(cues, profile=prof, font=font, fps=FPS(num=24, den=1), duration_frames=72)
    plan = design(req)
    assert plan.events[0].event.text == "승인된 원문 그대로 유지"
    assert plan.profile.reference_width == 1920

    quick = cues_to_quick_pages(cues, fps=FPS(num=24, den=1), profile=prof)
    assert quick["pages"][0]["lines"] == ["승인된 원문 그대로 유지"]

    # word_highlight=True without words MUST fail
    bad = [{**cues[0], "word_highlight": True, "words": []}]
    with pytest.raises(InputError, match="word_timestamps_required"):
        cues_to_design_request(bad, profile=prof, font=font, fps=FPS(num=24, den=1), duration_frames=72)

    from caption_design.post_bridge import audio_mode_for_speech
    assert audio_mode_for_speech(True) == "vo"
    assert audio_mode_for_speech(False) == "silent"
    q_silent = cues_to_quick_pages(cues, fps=FPS(num=24, den=1), profile=prof, has_speech=False)
    assert q_silent["audio_mode"] == "silent" and q_silent["has_speech"] is False
