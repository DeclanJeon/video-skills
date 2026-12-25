"""Unit tests for ref_archive collector and analyzer improvements:
- orientation classification (vertical/horizontal/square/unknown)
- per-channel cap, off-genre keyword exclusion, vertical-first short selection
- letterbox/pillarbox bar cropping before brightness/color statistics
"""
from __future__ import annotations

from pathlib import Path
import sys

from PIL import Image, ImageDraw
import pytest

ROOT = Path(__file__).resolve().parents[1]
REF_ARCHIVE = ROOT / "scripts" / "ref_archive"
if str(REF_ARCHIVE) not in sys.path:
    sys.path.insert(0, str(REF_ARCHIVE))

import analyze  # noqa: E402
import collect  # noqa: E402


def test_classify_orientation_and_channel_cap_and_filters() -> None:
    assert collect.classify_orientation(113, 200) == "vertical"
    assert collect.classify_orientation(200, 113) == "horizontal"
    assert collect.classify_orientation(200, 200) == "square"
    assert collect.classify_orientation(None, None) == "unknown"

    candidates = [
        # 5 videos from the same dominant channel (should be capped at max_per_channel_long=2)
        {"id": f"dom{i}", "title": f"사연 드라마 {i}", "uploader": "DominantCh", "view_count": 500000 - i * 1000, "duration": 600, "orientation": "horizontal"}
        for i in range(5)
    ] + [
        # Off-genre tutorial that must be excluded even with huge views
        {"id": "tut1", "title": "쇼츠 광고 만드는 법 강의 수익화", "uploader": "CoachCh", "view_count": 900000, "duration": 700, "orientation": "horizontal"},
        # Clean long video from another channel
        {"id": "ok1", "title": "진짜 사연 복수 결말", "uploader": "OtherCh", "view_count": 300000, "duration": 620, "orientation": "horizontal"},
        # Horizontal short clip (high views) vs vertical short clips (should prioritize vertical!)
        {"id": "sh_h1", "title": "가로 짧은 클립", "uploader": "HorizCh", "view_count": 800000, "duration": 45, "orientation": "horizontal"},
        {"id": "sh_v1", "title": "세로 쇼츠 1", "uploader": "VertCh1", "view_count": 200000, "duration": 40, "orientation": "vertical"},
        {"id": "sh_v2", "title": "세로 쇼츠 2", "uploader": "VertCh2", "view_count": 150000, "duration": 55, "orientation": "vertical"},
    ]

    picked = collect.select_candidates(
        candidates,
        min_views_long=50000,
        min_views_short=100000,
        target_long=5,
        target_short=2,
        max_per_channel_long=2,
        max_per_channel_short=2,
        exclude_keywords=["만드는 법", "수익화", "강의"],
    )
    long_ids = [r["id"] for r in picked if r["format"] == "long"]
    short_ids = [r["id"] for r in picked if r["format"] == "short"]

    assert "tut1" not in long_ids
    assert sum(1 for r in picked if r["format"] == "long" and r["uploader"] == "DominantCh") == 2
    assert "ok1" in long_ids
    # Vertical shorts must be preferred over horizontal short clip for target_short=2
    assert short_ids == ["sh_v1", "sh_v2"]


def test_analyze_crops_letterbox_and_pillarbox_bars(tmp_path: Path) -> None:
    # Simulate 480x360 hqdefault thumbnail of a 9:16 vertical Short:
    # black top/bottom letterbox (45px) + black left/right pillarbox (164px each) + bright 152x270 center
    im = Image.new("RGB", (480, 360), (0, 0, 0))
    dr = ImageDraw.Draw(im)
    dr.rectangle([164, 45, 315, 314], fill=(200, 195, 190))
    p = tmp_path / "vert_thumb.jpg"
    im.save(p, quality=95)

    feats = analyze.img_feats(p)
    assert feats is not None
    assert feats["cropped_bars"] is True
    assert feats["bright"] > 0.70, f"pillarbox black bars contaminated bright={feats['bright']}"
    assert feats["dark"] < 0.05, f"pillarbox black bars contaminated dark={feats['dark']}"

    # Blurred/dark-grey YouTube Shorts pillarbox (RGB ~40) must be center-cropped when orientation='vertical'
    blur_bar = Image.new("RGB", (640, 360), (38, 38, 42))
    ImageDraw.Draw(blur_bar).rectangle([219, 0, 421, 359], fill=(210, 200, 190))
    bp = tmp_path / "vert_blur_bars.jpg"
    blur_bar.save(bp, quality=95)
    b_feats = analyze.img_feats(bp, orientation="vertical")
    assert b_feats is not None
    assert b_feats["cropped_bars"] is True
    assert b_feats["bright"] > 0.70, f"blurred pillarbox contaminated bright={b_feats['bright']}"
    assert b_feats["aspect"] < 0.65

    # All-black frame must not crash or yield empty crop
    blk = tmp_path / "all_black.jpg"
    Image.new("RGB", (320, 180), (0, 0, 0)).save(blk)
    blk_feats = analyze.img_feats(blk)
    assert blk_feats is not None
    assert blk_feats["bright"] < 0.05
