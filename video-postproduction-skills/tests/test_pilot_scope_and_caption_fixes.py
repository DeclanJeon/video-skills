"""Regression tests for real-pilot findings:
1. render_color_scopes on 9:16 portrait video: no black pillarbox contamination,
   3-channel RGB parade (components=7), and RGB tone histogram (not YUV chroma spike).
2. caption-direction 'emphasis' alias handling in validate_pages, build_ass, and render_caption_pngs.
"""
from __future__ import annotations

from pathlib import Path
import shutil
import subprocess
import sys

from PIL import Image
import pytest

ROOT = Path(__file__).resolve().parents[1]
CAPTION_ASSETS = ROOT / "caption-direction/assets"
CAPTION_SCRIPTS = ROOT / "caption-direction/scripts"
for p in (ROOT, CAPTION_ASSETS, CAPTION_SCRIPTS):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from caption_design.profiles import load_profile, validate_pages  # noqa: E402
import build_ass  # noqa: E402
import render_caption_pngs  # noqa: E402
from postproduction.color_ops import render_color_scopes  # noqa: E402

needs_ffmpeg = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg not installed")


def _rgb_pixels(img: Image.Image) -> list[tuple[int, int, int]]:
    raw = img.convert("RGB").tobytes()
    return [(raw[i], raw[i + 1], raw[i + 2]) for i in range(0, len(raw), 3)]


def _rgba_pixels(img: Image.Image) -> list[tuple[int, int, int, int]]:
    raw = img.convert("RGBA").tobytes()
    return [(raw[i], raw[i + 1], raw[i + 2], raw[i + 3]) for i in range(0, len(raw), 4)]


@needs_ffmpeg
def test_render_color_scopes_portrait_rgb_parade_and_no_pillarbox_black_spike(tmp_path: Path) -> None:
    """9:16 uniform warm midtone (R=204, G=153, B=102, zero black pixels) must produce:
    - All 3 horizontal parade columns populated (R/G/B distinct channel traces, not 1-channel),
    - No pillarbox black spike at the left edge of the histogram,
    - RGB tone histogram (no false center U/V chroma needle at x=50%).
    """
    portrait = tmp_path / "portrait_9x16.mp4"
    subprocess.run(
        [
            "ffmpeg", "-v", "error", "-y",
            "-f", "lavfi", "-i", "color=c=0xCC9966:s=180x320:r=24:d=1.0",
            "-c:v", "libx264", "-pix_fmt", "yuv420p",
            "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
            str(portrait),
        ],
        check=True,
    )
    out_png = tmp_path / "scopes_portrait.png"
    res = render_color_scopes(portrait, out_png, sample_time_s=0.5)
    assert out_png.is_file()
    assert res.measurements["width"] == 1280.0
    assert res.measurements["height"] == 720.0

    img = Image.open(out_png).convert("RGB")

    # 1. Top-right quadrant (x=640..1280, y=0..360): RGB Parade must populate all 3 channel thirds
    # Sample y=40..290 (strictly above TV-black Y=16 baseline) so pillarbox black traces cannot fool it.
    parade = img.crop((640, 0, 1280, 360))
    pw, ph = parade.size
    third_w = pw // 3
    non_black_counts = []
    for t in range(3):
        sub = parade.crop((t * third_w + 15, 40, (t + 1) * third_w - 15, 290))
        px = _rgb_pixels(sub)
        # Count trace pixels excluding pure green graticule lines (R<15, B<15, G>100)
        active = sum(
            1 for r, g, b in px
            if (r > 35 or b > 35 or (g > 35 and not (r < 15 and b < 15 and g > 100)))
        )
        non_black_counts.append(active)
    assert all(c > 150 for c in non_black_counts), (
        f"RGB Parade must populate all 3 channel thirds above black baseline (got counts={non_black_counts}; "
        "missing components=7 or pillarbox clipping?)"
    )

    # 2. Bottom-right quadrant (x=640..1280, y=360..720): RGB Histogram must have NO pillarbox black spike
    # Source color 0xCC9966 has minimum channel B=102 (~40% X); bins 0..30 (x=0..75) must have zero spike.
    hist = img.crop((640, 360, 1280, 720))
    hw, hh = hist.size
    left_strip = hist.crop((0, 20, 75, hh - 45))
    left_bright_rows = 0
    for y in range(left_strip.height):
        row = [left_strip.getpixel((x, y)) for x in range(left_strip.width)]
        if any(max(r, g, b) > 150 for r, g, b in row):
            left_bright_rows += 1
    assert left_bright_rows < left_strip.height * 0.10, (
        f"Histogram low-tone region x=0..75 has pillarbox black spike ({left_bright_rows}/{left_strip.height} bright rows)"
    )

    # 3. RGB histogram should show red peak near R=204 (~80% X)
    right_zone = hist.crop((int(hw * 0.68), 20, int(hw * 0.92), hh - 45))
    red_pixels = sum(1 for r, g, b in _rgb_pixels(right_zone) if r > 120 and r > b + 40)
    assert red_pixels > 50, (
        f"RGB histogram should show red peak near R=204 (~80% X), got only {red_pixels} red pixels"
    )


def test_caption_emphasis_alias_validated_and_rendered(tmp_path: Path) -> None:
    prof = load_profile("shorts-ko-drama-split")

    # 1. 'emphasis' alias works in validate_pages + emits recommendation warning
    pages_alias = [
        {"start": 0.0, "end": 1.2, "lines": ["그러니까 번호 주세요!"], "emphasis": ["번호"]},
    ]
    errors, warns = validate_pages(pages_alias, prof, mode="vo")
    assert not errors
    assert any("emphasis" in w and "emph" in w for w in warns), f"expected alias warning, got {warns}"

    # 2. Forbidden particle in 'emphasis' alias is still caught as error
    pages_bad_particle = [
        {"start": 0.0, "end": 1.2, "lines": ["번호는 여기 있어요"], "emphasis": ["는"]},
    ]
    errors_p, _ = validate_pages(pages_bad_particle, prof, mode="vo")
    assert any("단독 강조 금지" in e for e in errors_p), f"expected forbidden emphasis error, got {errors_p}"

    # 3. Conflicting 'emph' and 'emphasis' keys on the same page are rejected
    pages_conflict = [
        {"start": 0.0, "end": 1.2, "lines": ["그러니까 번호 주세요!"], "emph": ["번호"], "emphasis": ["주세요"]},
    ]
    errors_c, _ = validate_pages(pages_conflict, prof, mode="vo")
    assert any("충돌" in e or "emph" in e for e in errors_c), f"expected conflict error, got {errors_c}"

    # 4. build_ass renders accent tag when 'emphasis' alias is supplied (does not silently drop)
    ass_text, ass_warns = build_ass.build_ass_text({"pages": pages_alias}, prof, mode="vo")
    assert r"{\c&H0000E6FF&}번호{\c&H00FFFFFF&}" in ass_text
    assert any("emphasis" in w for w in ass_warns)

    # 5. render_caption_pngs also renders yellow accent pixels when 'emphasis' alias is supplied
    out_dir = tmp_path / "png_alias"
    render_caption_pngs.render_pngs({"pages": pages_alias}, out_dir, prof, mode="vo")
    png = Image.open(out_dir / "p01.png")
    yellow_px = sum(1 for r, g, b, a in _rgba_pixels(png) if a > 200 and r > 220 and g > 200 and b < 60)
    assert yellow_px > 100, f"expected yellow accent pixels from 'emphasis' alias, got {yellow_px}"
