"""DES-63 unit & regression tests for previs standin_mode, BN11 motion check, and prompt_lint L31-L33."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

PRE_SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
sys.path.insert(0, str(PRE_SCRIPTS))

import prompt_lint  # noqa: E402
from previs_v2v import bundle as bundle_mod  # noqa: E402
from previs_v2v import frame_script  # noqa: E402
from previs_v2v import planner  # noqa: E402


def _mini_spec() -> dict:
    return {
        "schema": "camera-spatial-1.0",
        "fps": 24,
        "resolution": [640, 360],
        "subjects": [{"id": "CHR-01", "position": [0.0, 0.0, 0.0], "size_m": [0.5, 0.4, 1.75], "color_rgba": [0.7, 0.7, 0.7, 1.0]}],
        "obstacles": [],
        "shots": [
            {
                "id": "S01-C01",
                "duration_frames": 12,
                "camera": {
                    "sensor_width_mm": 36.0,
                    "clip_start_m": 0.1,
                    "clip_end_m": 100.0,
                    "interpolation": "linear",
                    "lens_mm": 35.0,
                    "keyframes": [
                        {"frame": 0, "position": [0.0, -4.0, 1.5], "target": [0.0, 0.0, 1.2], "lens_mm": 35.0},
                        {"frame": 11, "position": [2.0, -3.5, 1.5], "target": [0.0, 0.0, 1.2], "lens_mm": 35.0},
                    ],
                },
                "subjects": {
                    "CHR-01": [{"frame": 0, "position": [0.0, 0.0, 0.0]}, {"frame": 11, "position": [0.0, 0.0, 0.0]}]
                },
            }
        ],
    }


def test_frame_script_supports_all_four_standin_modes():
    spec = _mini_spec()
    extras = {"mannequins": {"CHR-01": {"facing_deg": 0}}}
    # Default remains mannequin for backward compatibility
    sc_default = frame_script.build_frame_script(spec, "S01-C01", extras)
    assert sc_default["standin_mode"] == "mannequin"

    for mode in ("pin", "pill", "empty_set"):
        sc = frame_script.build_frame_script(spec, "S01-C01", extras, standin_mode=mode)
        assert sc["standin_mode"] == mode
        if mode in ("pin", "pill"):
            assert len(sc["mannequins"]["CHR-01"]["color_pair"]) == 2


def test_planner_standin_recommendation_and_m2_hand_prop_exception(tmp_path: Path):
    row = {"cut": "S01-C01", "characters_visible": "CHR-01", "previs_ref": ""}
    # M1 camera orbit -> pin
    mode_m1, _ = planner.recommend_standin_mode(tmp_path, row, {"class": "M1", "moving_subjects": 0}, None)
    assert mode_m1 == "pin"
    # M1 product -> pill
    mode_prod, _ = planner.recommend_standin_mode(tmp_path, row, {"class": "M1", "moving_subjects": 0}, {"subject_kind": "product"})
    assert mode_prod == "pill"
    # M2 with hand_prop -> keeps mannequin (DES-63 exception guard)
    mode_prop, _ = planner.recommend_standin_mode(
        tmp_path, row, {"class": "M2", "moving_subjects": 1}, {"subjects": [{"id": "CHR-01", "hand_prop": "cup"}]}
    )
    assert mode_prop == "mannequin"
    # M4 -> mannequin
    mode_m4, _ = planner.recommend_standin_mode(tmp_path, row, {"class": "M4", "moving_subjects": 1}, None)
    assert mode_m4 == "mannequin"


def test_bn11_plate_motion_blocks_static_and_passes_moving(tmp_path: Path):
    static_mp4 = tmp_path / "static.mp4"
    moving_mp4 = tmp_path / "moving.mp4"
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "color=c=gray:s=160x90:d=1.5:r=10",
         "-c:v", "libx264", "-pix_fmt", "yuv420p", str(static_mp4)],
        check=True,
    )
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=160x90:d=1.5:r=10",
         "-c:v", "libx264", "-pix_fmt", "yuv420p", str(moving_mp4)],
        check=True,
    )
    res_static = bundle_mod.check_plate_motion_bn11(static_mp4, camera_move="orbit")
    assert res_static["checked"] is True
    assert res_static["passed"] is False

    res_moving = bundle_mod.check_plate_motion_bn11(moving_mp4, camera_move="orbit")
    assert res_moving["checked"] is True
    assert res_moving["passed"] is True

    # Static camera skips BN11
    res_skip = bundle_mod.check_plate_motion_bn11(static_mp4, camera_move="static")
    assert res_skip["passed"] is True
    assert res_skip["checked"] is False

    # Realism guard block non-empty only for pin/pill
    assert "Rebuild every striped pin/pill" in bundle_mod.build_realism_guard_block("pin")
    assert bundle_mod.build_realism_guard_block("mannequin") == ""


def test_prompt_lint_l31_l32_l33_with_false_positive_guards(tmp_path: Path):
    # Prepare minimal CHR file for L33 same-language check
    chr_dir = tmp_path / "02_assets" / "characters"
    chr_dir.mkdir(parents=True)
    (chr_dir / "CHR-01.md").write_text(
        "# CHR-01\n\n## anchor\nA lean 40-year-old man with a 3cm pale scar through the left eyebrow.\n\nLOCKED: face, scar\n",
        encoding="utf-8",
    )
    side = {
        "prompt_profile": "multishot_compact",
        "audio_path": "separate",
        "duration_s": 8,
        "aspect": "16:9",
        "characters": ["CHR-01"],
        "block_markers": {
            "B1": "[B1]", "B2": "[B2]", "B3": "[B3]", "B4": "[B4]",
            "B5": "[B5]", "B6": "[B6]", "B7": "[B7]", "B8": "[B8]",
        },
        "shot_markers": {"1": "Shot 1", "2": "Shot 2"},
        "shots": [
            {"id": 1, "t": [0, 4], "shot_size": "CU"},
            {"id": 2, "t": [4, 8], "shot_size": "WS"},
        ],
    }
    bad_prompt = """[B1]
Format: 16:9 24fps
[B2]
Visual: realistic cinema
[B3]
A young man with smooth skin in a dark coat.
[B4]
rainy alley
[B5]
Shot 1
Subject: Man stands completely still while his feet take two steps forward.
Action: He remains motionless.
Shot 2
Subject: Background pedestrians walk past as he walks across the wet street.
Action: He shifts his weight naturally and inhales.
[B6]
Audio: separate
[B7]
no subtitles, no text, no watermark
[B8]
Output: 8s
"""
    findings = prompt_lint.lint("video", bad_prompt, side, tmp_path)
    codes = {f["code"] for f in findings}
    assert "L31" in codes
    assert "L32" in codes
    assert "L33" in codes
    for f in findings:
        if f["code"] in ("L31", "L32", "L33"):
            assert f["severity"] == "warning"

    # Clean prompt with verbatim anchor, living posture, and background-only steps in CU -> 0 L31/L32/L33
    clean_prompt = """[B1]
Format: 16:9 24fps
[B2]
Visual: realistic cinema
[B3]
A lean 40-year-old man with a 3cm pale scar through the left eyebrow.
[B4]
rainy alley
[B5]
Shot 1
Subject: Man breathes steadily as background pedestrians walk past behind him.
Action: His eyes narrow and his jaw tightens slightly.
Shot 2
Subject: Man steps forward across the wet asphalt.
Action: He lifts his umbrella calmly.
[B6]
Audio: separate
[B7]
no subtitles, no text, no watermark
[B8]
Output: 8s
"""
    clean_findings = prompt_lint.lint("video", clean_prompt, side, tmp_path)
    clean_codes = {f["code"] for f in clean_findings}
    assert "L31" not in clean_codes
    assert "L32" not in clean_codes
    assert "L33" not in clean_codes
