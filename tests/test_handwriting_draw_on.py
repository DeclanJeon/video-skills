"""Handwriting/draw-on primitive: 설명형 영상의 선·밑줄·손글씨형 경로를 시간 기반으로 그린다."""
from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from motion_kit.motion_fx import draw_handwriting_path  # noqa: E402


def alpha_count(im):
    return sum(1 for px in im.getdata() if px[3])


def test_draw_handwriting_path_progresses_over_time():
    points = [(100, 100), (180, 130), (260, 110), (340, 150)]
    early = Image.new("RGBA", (500, 300), (0, 0, 0, 0))
    mid = Image.new("RGBA", (500, 300), (0, 0, 0, 0))
    final = Image.new("RGBA", (500, 300), (0, 0, 0, 0))
    draw_handwriting_path(early, [points], t_local=0.1, start_t=0.5, duration_s=1.0)
    draw_handwriting_path(mid, [points], t_local=0.9, start_t=0.5, duration_s=1.0)
    progress = draw_handwriting_path(final, [points], t_local=1.5, start_t=0.5, duration_s=1.0)
    assert alpha_count(early) == 0
    assert 0 < alpha_count(mid) < alpha_count(final)
    assert progress == 1.0


def test_multiple_strokes_are_staggered_but_deterministic():
    strokes = [[(10, 10), (90, 10)], [(10, 30), (90, 50)]]
    a = Image.new("RGBA", (120, 80), (0, 0, 0, 0))
    b = Image.new("RGBA", (120, 80), (0, 0, 0, 0))
    pa = draw_handwriting_path(a, strokes, t_local=0.5, start_t=0.0, duration_s=1.0, color=(255, 255, 0))
    pb = draw_handwriting_path(b, strokes, t_local=0.5, start_t=0.0, duration_s=1.0, color=(255, 255, 0))
    assert pa == pb
    assert list(a.getdata()) == list(b.getdata())


def test_empty_or_single_point_stroke_is_safe():
    im = Image.new("RGBA", (100, 100), (0, 0, 0, 0))
    assert draw_handwriting_path(im, [], t_local=1.0, start_t=0.0, duration_s=1.0) == 1.0
    assert draw_handwriting_path(im, [[(10, 10)]], t_local=1.0, start_t=0.0, duration_s=1.0) == 1.0


def test_underline_strike_wrapper_draws_both_marks():
    from motion_kit.motion_fx import draw_underline_strike_through
    im = Image.new("RGBA", (400, 160), (0, 0, 0, 0))
    progress = draw_underline_strike_through(im, (40, 40, 340, 100), t_local=1.0, start_t=0.0, duration_s=1.0)
    assert progress == 1.0
    assert alpha_count(im) > 0


def test_taxonomy_marks_draw_on_family_implemented():
    import csv
    rows = {r["id"]: r for r in csv.DictReader(open(ROOT / "references/motion-infographic-taxonomy.csv", encoding="utf-8"))}
    assert rows["MG-37"]["implementation_status"] == "implemented_motion_kit"
    assert rows["MG-37"]["callable_ref"] == "motion_fx.draw_handwriting_path"
    assert rows["MG-12"]["implementation_status"] == "implemented_motion_kit"
    assert rows["MG-12"]["callable_ref"] == "motion_fx.draw_underline_strike_through"
