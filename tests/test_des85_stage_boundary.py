"""DES-85 stage-boundary purification tests: zero post-processing leaks in GEN/Pre."""
from __future__ import annotations

import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

import post_engine_bridge  # noqa: E402
import stage_bridge  # noqa: E402


def _make_board_project(tmp_path: Path, rows: list[dict[str, str]], **header_extra) -> Path:
    board = tmp_path / "04_board"
    board.mkdir(parents=True)
    header = {"fps": 24, "aspect": "16:9", "runtime_s": 8, **header_extra}
    (board / "index-header.json").write_text(json.dumps(header), encoding="utf-8")
    cols = ["cut", "render_mode", "previs_ref"]
    lines = [",".join(cols), *(",".join(r.get(c, "") for c in cols) for r in rows)]
    (board / "index.csv").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return tmp_path


def test_gen_stage_excludes_post_zoom_fix_and_color_grade(tmp_path: Path):
    proj = _make_board_project(
        tmp_path,
        [
            {"cut": "S01-C01", "render_mode": "previs_v2v", "previs_ref": "CAM-01@v1"},
            {"cut": "S01-C02", "render_mode": "still_motion", "previs_ref": ""},
        ],
        production_tier="hybrid_still_i2v",
        format="cf",
    )
    gen = stage_bridge.build_bridge_payload(project=proj, stage="GEN", goal="final", genre=None)
    assert not any("--stage fix" in c for c in gen["mandatory_commands"])
    assert not any("color_grade.py" in g for g in gen["exit_gates"])
    assert any("P7" in s and "--stage fix" in s for s in gen["forbidden_shortcuts"])

    p7 = stage_bridge.build_bridge_payload(project=proj, stage="P7", goal="final", genre=None)
    assert any("camera_zoom_fix" in c for c in p7["mandatory_commands"])
    assert any("hybrid_still_clip" in c for c in p7["mandatory_commands"])


def test_post_engine_bridge_exposes_canonical_post_operations():
    for name in (
        "apply_approved_trims",
        "camera_zoom_fix",
        "check_non_silent",
        "color_balance_grade",
        "color_qa",
        "detect_silences",
        "dialogue_chain",
        "duck_music",
        "encode_delivery",
        "normalize_loudness",
        "overlay_pip",
        "render_contact_sheet",
        "speed_ramp",
        "tonemap_hdr_to_sdr",
        "upscale_video",
    ):
        assert callable(getattr(post_engine_bridge, name)), name


def test_pipeline_table_reflects_canonical_stage_owners():
    doc = (ROOT / "video-preproduction-skills/docs/design/01-pipeline-and-gates.md").read_text(encoding="utf-8")
    assert "| **생성** |" in doc and "`production-supervisor`" in doc
    assert "| **P7 포스트** |" in doc and "`postproduction-supervisor`" in doc
    assert "| **QA-F** |" in doc and "`postproduction-qa`" in doc
