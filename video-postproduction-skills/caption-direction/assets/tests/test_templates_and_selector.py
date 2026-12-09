"""Tests for the 3-axis library: 9 parametric frame templates, 8 motion presets, selector compatibility, and live ffmpeg composition."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from caption_design.motion_presets import list_motion_presets
from caption_design.selector import select_kit
from caption_design.templates import (
    inspect_external_frame,
    list_templates,
    load_template,
    render_frame_rgba,
    render_safezone_overlay,
)
from caption_design.values import InputError

SKILL_ROOT = Path(__file__).resolve().parents[2]
COMPOSE_KIT = SKILL_ROOT / "scripts" / "compose_kit.py"


def test_all_12_templates_and_17_motions_are_distinct_and_render_valid_alpha_windows(tmp_path: Path):
    templates = list_templates()
    assert len(templates) == 12
    assert len({t.archetype for t in templates}) == 12

    motions = list_motion_presets()
    assert len(motions) == 17
    assert len({m.archetype for m in motions}) == 17

    for tpl in templates:
        out_png = tmp_path / f"{tpl.id}.png"
        render_frame_rgba(tpl, out_png)
        with Image.open(out_png) as raw_img:
            img = raw_img.convert("RGBA")
            assert img.size == tpl.canvas
            alpha = np.array(img)[:, :, 3]
        # Verify every declared content window actually has transparent (alpha == 0) interior pixels
        for win in tpl.content_windows:
            cx = win.x + win.width // 2
            cy = win.y + win.height // 2
            assert int(alpha[cy, cx]) == 0, f"{tpl.id} content window center is not transparent"

    sz = render_safezone_overlay((1080, 1920), tmp_path / "sz.png")
    with Image.open(sz) as sz_img:
        assert sz_img.size == (1080, 1920)


def test_inspect_external_frame_measures_transparent_window(tmp_path: Path):
    # Create a synthetic local transparent PNG frame with a 800x600 window at (140, 500)
    frame = Image.new("RGBA", (1080, 1920), (15, 20, 30, 255))
    arr = np.array(frame)
    arr[500:1100, 140:940, 3] = 0
    ext_png = tmp_path / "my_custom_frame.png"
    Image.fromarray(arr, mode="RGBA").save(ext_png)

    inspected = inspect_external_frame(ext_png)
    assert inspected.format_kind == "shorts"
    assert inspected.content_windows[0].x == 140
    assert inspected.content_windows[0].y == 500
    assert inspected.content_windows[0].width == 800
    assert inspected.content_windows[0].height == 600


def test_selector_routes_diverse_genres_and_rejects_conflicts():
    k_tech = select_kit(format_kind="shorts", genre="tech_review", source_aspect="16:9", audio_mode="vo")
    assert k_tech.template.id == "shorts-browser-window"
    assert k_tech.profile.name == "shorts-ko-impact-vo"
    assert k_tech.motion.id == "motion-editorial-slide"

    # 16:9 -> 9:16 repurpose upgrades clean-fullbleed to top-hook-bar
    k_repurpose = select_kit(format_kind="shorts", genre="drama", source_aspect="16:9", audio_mode="vo")
    assert k_repurpose.template.id == "shorts-top-hook-bar"
    assert k_repurpose.profile.name == "shorts-ko-drama-split"

    # Silent shorts upgrades impact-vo -> silent-story
    k_silent = select_kit(format_kind="shorts", genre="info", audio_mode="silent")
    assert k_silent.profile.name == "shorts-ko-silent-story"

    # Explicit has_speech=False maps audio_mode -> silent automatically
    k_no_speech = select_kit(format_kind="shorts", genre="info", has_speech=False)
    assert k_no_speech.profile.name == "shorts-ko-silent-story"

    # EffectCraft + explainer picks data-explainer
    k_data = select_kit(format_kind="longform", genre="explainer", renderer="effectcraft")
    assert k_data.template.id == "longform-clean-16x9"
    assert k_data.profile.name == "longform-ko-explainer-bar"
    assert k_data.motion.id == "motion-data-explainer"

    # Conflict checks fail loudly
    with pytest.raises(InputError, match="format_mismatch"):
        select_kit(format_kind="shorts", genre="info", template_id="longform-clean-16x9")

    with pytest.raises(InputError, match="motion_renderer_unsupported"):
        select_kit(format_kind="longform", genre="explainer", renderer="ass", motion_id="motion-data-explainer")

    with pytest.raises(InputError, match="motion_genre_conflict"):
        select_kit(format_kind="longform", genre="news", motion_id="motion-variety-burst")

    with pytest.raises(InputError, match="template_profile_band_conflict"):
        select_kit(
            format_kind="shorts",
            genre="food_review",
            template_id="shorts-top-hook-bar",
            profile_id="shorts-ko-horizon-review",
        )


def test_compose_kit_end_to_end_single_and_dual_split_ffmpeg_renders(tmp_path: Path):
    cues = {
        "pages": [
            {"start": 0.0, "end": 1.2, "lines": ["핵심 기능", "지금 확인"], "emph": "핵심"},
        ],
        "style": {"font": "NanumSquare Neo", "fill": "#FFFFFF", "outline": "#000000", "accent": "#FFD400"},
    }
    cues_path = tmp_path / "cues.json"
    cues_path.write_text(json.dumps(cues, ensure_ascii=False), encoding="utf-8")

    # 1) Single-window 16:9 -> 9:16 browser-window Shorts composition
    kit_dir = tmp_path / "kit_browser"
    r = subprocess.run(
        [
            sys.executable, str(COMPOSE_KIT),
            "--format", "shorts", "--genre", "tech_review", "--source-aspect", "16:9",
            "--audio-mode", "vo", "--title", "실측 브라우저 프레임", "--badge", "search://ai-demo",
            "--cues", str(cues_path), "--out", str(kit_dir),
        ],
        capture_output=True, text=True,
    )
    assert r.returncode == 0, r.stderr + r.stdout
    src16 = tmp_path / "src_green.mp4"
    out_single = tmp_path / "out_browser.mp4"
    subprocess.run(
        ["ffmpeg", "-y", "-f", "lavfi", "-i", "color=c=0x22AA44:s=1280x720:r=24:d=1.4",
         "-c:v", "libx264", "-pix_fmt", "yuv420p", str(src16)],
        check=True, capture_output=True,
    )
    rb = subprocess.run(["bash", str(kit_dir / "compose.sh"), str(src16), str(out_single)], capture_output=True, text=True)
    assert rb.returncode == 0, rb.stderr
    snap = tmp_path / "snap_browser.png"
    subprocess.run(["ffmpeg", "-y", "-ss", "0.6", "-i", str(out_single), "-frames:v", "1", str(snap)], check=True, capture_output=True)
    arr = np.array(Image.open(snap).convert("RGB"))
    assert arr.shape == (1920, 1080, 3)
    # Green source video must shine through browser window center (y=800, x=540)
    px = arr[800, 540]
    assert int(px[1]) > 120 and int(px[1]) > int(px[0]) + 40
    # Yellow accent caption must appear in lower caption band (y=1200..1460)
    band = arr[1200:1460, :, :]
    yellow = (band[:, :, 0] > 200) & (band[:, :, 1] > 170) & (band[:, :, 2] < 60)
    assert int(yellow.sum()) > 500

    # 2) Dual-window Before/After split-compare composition
    split_dir = tmp_path / "kit_split"
    r2 = subprocess.run(
        [
            sys.executable, str(COMPOSE_KIT),
            "--format", "shorts", "--genre", "compare", "--source-aspect", "dual",
            "--audio-mode", "vo", "--title", "전후 비교", "--cues", str(cues_path), "--out", str(split_dir),
        ],
        capture_output=True, text=True,
    )
    assert r2.returncode == 0, r2.stderr + r2.stdout
    src_red = tmp_path / "red.mp4"
    src_blue = tmp_path / "blue.mp4"
    out_split = tmp_path / "out_split.mp4"
    subprocess.run(["ffmpeg", "-y", "-f", "lavfi", "-i", "color=c=0xDD2222:s=640x480:r=24:d=1.4", "-c:v", "libx264", "-pix_fmt", "yuv420p", str(src_red)], check=True, capture_output=True)
    subprocess.run(["ffmpeg", "-y", "-f", "lavfi", "-i", "color=c=0x2244DD:s=640x480:r=24:d=1.4", "-c:v", "libx264", "-pix_fmt", "yuv420p", str(src_blue)], check=True, capture_output=True)
    rb2 = subprocess.run(["bash", str(split_dir / "compose.sh"), str(src_red), str(src_blue), str(out_split)], capture_output=True, text=True)
    assert rb2.returncode == 0, rb2.stderr
    snap2 = tmp_path / "snap_split.png"
    subprocess.run(["ffmpeg", "-y", "-ss", "0.6", "-i", str(out_split), "-frames:v", "1", str(snap2)], check=True, capture_output=True)
    arr2 = np.array(Image.open(snap2).convert("RGB"))
    # Top window (y=540, x=540) is red; bottom window (y=1160, x=540) is blue
    assert int(arr2[540, 540, 0]) > 160 and int(arr2[540, 540, 2]) < 80
    assert int(arr2[1160, 540, 2]) > 160 and int(arr2[1160, 540, 0]) < 80


@pytest.mark.parametrize(
    "motion_id,expected_tag",
    [
        ("motion-punch-pop", "\\fscx106.0\\fscy106.0"),
        ("motion-editorial-slide", "\\move("),
        ("motion-news-cut", "\\clip("),
        ("motion-variety-burst", "\\fscx112.0\\fscy112.0"),
        ("motion-cinema-blur", "\\blur8"),
        ("motion-whip-blur", "\\fscx155\\blur6"),
        ("motion-3d-flip", "\\fry-85"),
        ("motion-gravity-drop", "\\frz-8\\fscy92"),
        ("motion-squash-snap", "\\fscy15\\fscx118"),
        ("motion-glitch-jitter", "\\frz1"),
        ("motion-highlighter-wipe", "\\clip("),
        ("motion-tsukkomi-slam", "\\frz-6"),
        ("motion-huazi-pop-sticker", "\\fscx114\\fscy114"),
        ("motion-typewriter-docu", "\\fad("),
    ],
)
def test_build_ass_applies_motion_preset_tags_and_renders_in_libass(tmp_path: Path, motion_id: str, expected_tag: str):
    build_ass = SKILL_ROOT / "scripts" / "build_ass.py"
    cues = {
        "pages": [{"start": 0.0, "end": 1.2, "lines": ["모션 테스트 자막"], "emph": "모션"}],
        "style": {"font": "NanumSquare Neo", "fill": "#FFFFFF", "outline": "#000000", "accent": "#FFD400"},
    }
    cj = tmp_path / "cues.json"
    ass_out = tmp_path / f"{motion_id}.ass"
    cj.write_text(json.dumps(cues, ensure_ascii=False), encoding="utf-8")
    r = subprocess.run(
        [sys.executable, str(build_ass), str(cj), str(ass_out), "--profile", "shorts-ko-impact-vo", "--motion", motion_id, "--mode", "vo"],
        capture_output=True, text=True,
    )
    assert r.returncode == 0, r.stderr + r.stdout
    ass_text = ass_out.read_text(encoding="utf-8")
    assert expected_tag in ass_text

    # Render at t=0.6s (after entrance settles) and confirm actual non-black pixels
    png = tmp_path / f"{motion_id}.png"
    rf = subprocess.run(
        ["ffmpeg", "-y", "-f", "lavfi", "-i", "color=black:s=1080x1920:r=24:d=1.2",
         "-vf", f"ass={ass_out}", "-ss", "0.6", "-frames:v", "1", str(png)],
        capture_output=True, text=True,
    )
    assert rf.returncode == 0, rf.stderr
    with Image.open(png) as raw_img:
        arr = np.array(raw_img.convert("RGB"))
    assert int((arr[1150:1480, :, :].sum(axis=2) > 80).sum()) > 1500


def test_framed_templates_keep_caption_band_outside_video_windows():
    for t in list_templates():
        w, h = t.canvas
        is_fullbleed = len(t.content_windows) == 1 and (
            t.content_windows[0].x,
            t.content_windows[0].y,
            t.content_windows[0].width,
            t.content_windows[0].height,
        ) == (0, 0, w, h)
        if is_fullbleed:
            continue
        max_win_bottom = max(win.y + win.height for win in t.content_windows)
        cap_top = t.caption_band_range[0] * h
        assert cap_top >= max_win_bottom, f"{t.id}: caption_band_range[0]*h ({cap_top}) overlaps video bottom ({max_win_bottom})"


def test_select_kit_aligns_caption_band_and_routes_speech_by_audience():
    # Framed template overrides profile's mid-screen band into dedicated template margin
    kit_biz = select_kit(
        format_kind="shorts",
        genre="info",
        template_id="shorts-top-hook-bar",
        profile_id="shorts-en-hormozi-pop",
    )
    assert kit_biz.profile.band_range == kit_biz.template.caption_band_range
    assert kit_biz.profile.band_range[0] * 1920 >= 1180

    # Spoken speech for Korean audience -> Korean + English bilingual 2-line captions
    kit_kr_speech = select_kit(format_kind="shorts", genre="info", has_speech=True, audience="kr")
    assert kit_kr_speech.caption_language_mode == "ko+en"
    assert kit_kr_speech.profile.name == "shorts-ko-clean-bilingual"

    # Spoken speech for global audience -> English-only captions
    kit_global_speech = select_kit(format_kind="shorts", genre="info", has_speech=True, audience="global")
    assert kit_global_speech.caption_language_mode == "en_only"
    assert kit_global_speech.profile.name.startswith("shorts-en-")


def test_unavoidable_video_overlap_exception_for_tight_margin_frame(tmp_path: Path):
    from caption_design.profiles import load_profile, resolve_caption_placement
    from caption_design.templates import inspect_external_frame

    # Tight-margin external frame: video window runs down to y=1450 (only 38px above Shorts bottom UI 1488)
    tight_png = tmp_path / "tight_frame.png"
    img = Image.new("RGBA", (1080, 1920), (15, 18, 28, 255))
    arr = np.array(img)
    arr[120:1450, 40:1040, 3] = 0
    Image.fromarray(arr, mode="RGBA").save(tight_png)

    tpl = inspect_external_frame(tight_png)
    placement = resolve_caption_placement(load_profile("shorts-ko-clean-bilingual"), tpl)
    assert placement.mode == "unavoidable_video_overlap"
    assert placement.warning is not None
    assert placement.profile.band_range == (0.66, 0.76)
    assert placement.profile.backing_mode == "tight_scrim"

    # Generous-margin external frame: video window ends at y=1140 (348px safe margin) -> no video overlap
    roomy_png = tmp_path / "roomy_frame.png"
    arr2 = np.array(Image.new("RGBA", (1080, 1920), (15, 18, 28, 255)))
    arr2[420:1140, 40:1040, 3] = 0
    Image.fromarray(arr2, mode="RGBA").save(roomy_png)

    tpl2 = inspect_external_frame(roomy_png)
    placement2 = resolve_caption_placement(load_profile("shorts-ko-clean-bilingual"), tpl2)
    assert placement2.mode == "template_margin"
    assert placement2.warning is None
    assert placement2.profile.band_range[0] * 1920 >= 1140


def test_bilingual_visual_width_and_no_crop_framed_compose(tmp_path: Path):
    from caption_design.profiles import load_profile, validate_pages

    prof = load_profile("shorts-ko-clean-bilingual")
    pages = [
        {
            "start": 0.0,
            "end": 1.8,
            "lines": ["오늘 스스로 생각하는 법을", "I'm here today to talk about"],
            "emph": None,
        }
    ]
    errors, _ = validate_pages(pages, prof, mode="vo")
    assert errors == []

    # Framed template compose.sh defaults to contain (decrease + pad), never cropping the video
    cues_path = tmp_path / "cues.json"
    cues_path.write_text(json.dumps({"pages": pages}, ensure_ascii=False), encoding="utf-8")
    kit_dir = tmp_path / "kit_nocrop"
    r = subprocess.run(
        [
            sys.executable, str(COMPOSE_KIT),
            "--format", "shorts", "--genre", "info", "--source-aspect", "16:9",
            "--has-speech", "--audience", "kr", "--cues", str(cues_path), "--out", str(kit_dir),
        ],
        capture_output=True, text=True,
    )
    assert r.returncode == 0, r.stderr + r.stdout
    ass_text = (kit_dir / "captions.ass").read_text(encoding="utf-8")
    assert "{\\fs38\\c&H00E8E8E8&}" in ass_text
    sh_text = (kit_dir / "compose.sh").read_text(encoding="utf-8")
    assert "force_original_aspect_ratio=decrease" in sh_text
    assert "pad=" in sh_text
    assert "crop=" not in sh_text


def test_vertical_mode_maps_to_source_aspect_and_kit():
    from caption_design.selector import select_kit, source_aspect_for_vertical_mode
    assert source_aspect_for_vertical_mode("letterbox_16x9") == "16:9"
    assert source_aspect_for_vertical_mode("native_9x16") == "9:16"
    assert source_aspect_for_vertical_mode("dual") == "dual"
    assert source_aspect_for_vertical_mode(None) is None
    kit = select_kit(format_kind="shorts", genre="info", source_aspect=source_aspect_for_vertical_mode("letterbox_16x9"))
    assert kit.template.id == "shorts-top-hook-bar"
    import pytest as _pt
    with _pt.raises(ValueError):
        source_aspect_for_vertical_mode("crop")


def test_selector_routes_pov_mastery_and_anti_ad_to_insider_dry():
    from caption_design.selector import select_kit
    k_short = select_kit(format_kind="shorts", genre="pov_mastery", audio_mode="silent")
    assert k_short.profile.name == "shorts-ko-insider-dry"
    k_long = select_kit(format_kind="longform", genre="anti_ad", audio_mode="silent")
    assert k_long.profile.name == "longform-ko-insider-dry"


def test_selector_routes_historical_storybook_to_singleline():
    from caption_design.selector import select_kit
    k_short = select_kit(format_kind="shorts", genre="historical_storybook", audio_mode="vo")
    assert k_short.profile.name == "shorts-ko-storybook-singleline"
    k_long = select_kit(format_kind="longform", genre="historical_storybook", audio_mode="vo")
    assert k_long.profile.name == "longform-ko-storybook-singleline"


@pytest.mark.parametrize("genre", ["food_review", "tech_review", "rapid_tip"])
def test_compose_kit_cli_accepts_selector_canonical_genres(genre: str) -> None:
    r = subprocess.run(
        [sys.executable, str(COMPOSE_KIT), "--format", "shorts", "--genre", genre],
        capture_output=True, text=True,
    )
    assert r.returncode == 0, r.stderr + r.stdout
    assert '"template"' in r.stdout
