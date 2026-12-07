#!/usr/bin/env python3
"""Tests for SOD upgrades: 3D camera/motion-blur/DOF, 2-4s keyword micro-cut split, and web evidence harvester."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

SCRIPTS_DIR = Path(__file__).resolve().parents[1] / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from motion_kit import (
    apply_3d_perspective_camera,
    apply_directional_motion_blur,
    apply_dof_blur,
    auto_crop_headline_region,
    compile_storyboard,
    draw_3d_document_flyin,
    extract_keyword_anchors,
    find_browser_binary,
    harvest_web_evidence,
    split_cuts_by_keywords,
)


def _sample_doc(w: int = 1200, h: int = 800) -> Image.Image:
    im = Image.new("RGB", (w, h), (242, 244, 248))
    d = ImageDraw.Draw(im)
    d.rectangle([40, 40, w - 40, 140], fill=(24, 48, 86))
    d.rectangle([80, 220, w - 80, 460], fill=(190, 198, 212))
    return im


def test_3d_camera_motion_blur_and_dof():
    doc = _sample_doc()
    cam = apply_3d_perspective_camera(doc, yaw_deg=-12.0, pitch_deg=6.0, zoom=0.9, shadow=True)
    assert cam.size == doc.size
    assert cam.mode == "RGB"
    assert float(np.asarray(cam).std()) > 5.0

    # Zero strength motion blur is a fast no-op returning same object
    noop = apply_directional_motion_blur(cam, strength=0.0)
    assert noop is cam

    blurred = apply_directional_motion_blur(cam, angle_deg=15.0, strength=0.6)
    assert blurred.size == cam.size
    assert not np.array_equal(np.asarray(blurred), np.asarray(cam))

    dof = apply_dof_blur(cam, focus_box=(200, 150, 1000, 650), blur_radius=10.0, feather=80)
    assert dof.size == cam.size

    fly = draw_3d_document_flyin(doc, t_local=0.18, out_size=(1920, 1080), dof_focus_box=(300, 180, 1620, 900))
    assert fly.size == (1920, 1080)
    assert fly.mode == "RGB"


def test_keyword_micro_cut_splitting():
    timeline = [
        {"i": 0, "start": 0.0, "end": 9.6, "text": "2017년 5월 12일 150개국 20만 대 컴퓨터가 WannaCry에 감염됐습니다."},
        {"i": 1, "start": 9.6, "end": 12.6, "text": "단돈 $10.69로 멈췄습니다."},
    ]
    scenes = [
        {
            "scene_id": "S01",
            "title": "Test",
            "cuts": [
                {"units": [0, 0], "beat_type": "proof", "mode": "sod_doc_highlight", "params": {}},
                {"units": [1, 1], "beat_type": "hit", "mode": "sod_kinetic_beat", "params": {}},
            ],
        }
    ]
    sb = compile_storyboard(timeline, scenes, fps=30, micro_split=True, micro_min_s=2.0, micro_max_s=4.0)
    assert sb["micro_split"] is True
    assert sb["total_frames"] == int(round(12.6 * 30))
    c_list = sb["scenes"][0]["cuts"]
    assert len(c_list) >= 4
    assert sum(c["nframes"] for c in c_list) == sb["total_frames"]
    for c in c_list:
        assert 1.9 <= c["dur"] <= 4.1
    kws = extract_keyword_anchors(timeline[0]["text"])
    assert any("2017" in k for k in kws)
    assert any("WannaCry" in k for k in kws)


def test_web_evidence_crop_and_local_capture(tmp_path: Path):
    # Test auto-crop on synthetic full screenshot
    full = tmp_path / "synthetic_full.png"
    crop = tmp_path / "synthetic_crop.png"
    _sample_doc(1440, 900).save(full)
    hl = auto_crop_headline_region(full, crop)
    assert crop.exists()
    assert len(hl) == 4 and hl[2] > hl[0] and hl[3] > hl[1]

    # Live headless Chrome screenshot against a local file:// HTML page if browser exists
    if find_browser_binary():
        html = tmp_path / "sample.html"
        html.write_text(
            "<html><body style='background:#fff;color:#111;font-family:sans-serif;padding:60px'>"
            "<h1>Breaking: MS17-010 Critical SMBv1 Update</h1><p>2017-03-14 Security Bulletin</p>"
            "</body></html>",
            encoding="utf-8",
        )
        res = harvest_web_evidence([{"id": "local_test", "url": html.as_uri(), "label": "Local"}], tmp_path / "out")
        assert len(res) == 1 and res[0]["ok"] is True
        assert Path(res[0]["crop_png"]).exists()
