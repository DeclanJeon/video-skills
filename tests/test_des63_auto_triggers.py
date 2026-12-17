"""DES-63 auto-trigger, catalog schema, genre_crosswalk, and stage_bridge regression tests."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import genre_crosswalk  # noqa: E402
import stage_bridge  # noqa: E402


def test_camera_move_catalog_schema_and_unique_ids():
    path = ROOT / "references" / "camera-move-catalog.yaml"
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    assert data["contract"] == "DES-63"
    moves = data["moves"]
    assert len(moves) >= 36
    ids = [m["id"] for m in moves]
    assert len(ids) == len(set(ids))
    allowed_families = set(data["families"])
    for m in moves:
        assert m["family"] in allowed_families
        assert m["default_standin_mode"] in ("pin", "pill", "mannequin", "empty_set")
        assert m["motion_class"] in ("M1", "M2", "M3", "M4")
        assert isinstance(m["camera_spatial_preset"], dict) and m["camera_spatial_preset"].get("move")


def test_vertical_layout_vocabulary_schema_and_drama_exclusion():
    path = ROOT / "references" / "vertical-layout-vocabulary.yaml"
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    assert data["contract"] == "DES-63"
    layouts = data["layouts"]
    assert len(layouts) == 16
    ids = [x["id"] for x in layouts]
    assert len(ids) == len(set(ids))
    assert "R-LIVE" in data["excluded_routes"]
    assert "R-HYBRID" in data["excluded_routes"]


def test_genre_crosswalk_vertical_layout_enabled_for_remix_9x16_only():
    gpr_remix = {
        "route": "R-REMIX-SHORTS",
        "delivery": {"delivery_aspect": "9:16"},
        "overlays": [],
        "axes": {},
    }
    ctx_remix = genre_crosswalk.resolve_genre_context(gpr_remix)
    assert ctx_remix.get("vertical_layout_vocab", {}).get("enabled") is True

    # Drama 9:16 (R-LIVE / R-HYBRID) MUST NOT receive vertical layout vocabulary
    for drama_route in ("R-LIVE", "R-HYBRID"):
        gpr_drama = {
            "route": drama_route,
            "delivery": {"delivery_aspect": "9:16"},
            "overlays": ["O-AD"],  # even with overlay, excluded_routes wins
            "axes": {},
        }
        ctx_drama = genre_crosswalk.resolve_genre_context(gpr_drama)
        assert "vertical_layout_vocab" not in ctx_drama

    # 16:9 remix MUST NOT receive vertical layout vocabulary
    gpr_wide = {
        "route": "R-REMIX-SHORTS",
        "delivery": {"delivery_aspect": "16:9"},
        "overlays": [],
        "axes": {},
    }
    assert "vertical_layout_vocab" not in genre_crosswalk.resolve_genre_context(gpr_wide)


def test_stage_bridge_s0_has_direction_brief_lock_and_p0_has_contact_sheet(tmp_path: Path):
    proc_s0 = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "stage_bridge.py"), "--stage", "S0", "--json"],
        capture_output=True, text=True, check=True,
    )
    data_s0 = json.loads(proc_s0.stdout)
    assert any("Direction Brief Lock" in g for g in data_s0["exit_gates"])
    # 문자열 게이트만이 아니라 실행 가능한 검증기가 편입돼 있어야 한다 (DES-63 §2.1)
    assert any("direction_brief.py check" in c for c in data_s0["mandatory_commands"])
    assert any("direction-brief.json" in g for g in data_s0["exit_gates"])
    assert any("fallback" in f and "direction-brief" in f
               for f in data_s0["forbidden_shortcuts"])

    proc_p0 = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "stage_bridge.py"), "--project", str(tmp_path), "--stage", "P0", "--json"],
        capture_output=True, text=True, check=True,
    )
    data_p0 = json.loads(proc_p0.stdout)
    assert any("video_contact_sheet.py" in c for c in data_p0.get("conditional_commands", []))


def test_backend_registry_documents_voicestudio_omission():
    data = yaml.safe_load((ROOT / "references" / "backend-registry.yaml").read_text(encoding="utf-8"))
    vs = next((b for b in data["backends"] if b["name"] == "voicestudio"), None)
    assert vs is not None
    assert vs["status"] == "omitted"
    assert "AGPL-3.0" in vs["omission_reason"]
