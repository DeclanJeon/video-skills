"""Boundary guard tests separating preproduction animatic (ANIM/QA-A) from final video (studio_full) and still storytelling."""
from __future__ import annotations

import json
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

import project_pre_to_pro  # noqa: E402


def test_route_registry_distinguishes_animatic_from_still_storytelling():
    data = json.loads((ROOT / "references" / "route-registry.json").read_text(encoding="utf-8"))
    routes = data["routes"]
    assert "프리 가편집" in routes["R-ANIMATIC"]["label"]
    assert "스토리텔링" in routes["R-STILLS"]["label"]
    assert "스토리텔링" in routes["R-WEBTOON-SHORTS"]["label"]


def test_studio_full_rejects_still_motion_cut_in_pre_to_pro(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("CP2_STAGE_LOCK", "off")
    proj = tmp_path / "proj"
    (proj / "04_board").mkdir(parents=True)
    (proj / "ledger.json").write_text(json.dumps({"schema_version": 1, "artifacts": {}}), encoding="utf-8")
    (proj / "04_board" / "index-header.json").write_text(
        json.dumps({"project_id": "p1", "fps": 24, "aspect": "16:9", "runtime_s": 4, "production_tier": "studio_full"}),
        encoding="utf-8",
    )
    (proj / "04_board" / "index.csv").write_text(
        "cut,t_start,t_end,scene,location,shot_size,render_mode,dialogue\n"
        "S01-C01,0,4,S01,LOC-01,MS,still_motion,none\n",
        encoding="utf-8",
    )
    rc, payload = project_pre_to_pro.project_pre_to_pro(proj)
    assert rc == 2
    assert any(
        b.get("code") == "IX12" and b.get("target") == "S01-C01.render_mode"
        for b in payload.get("blockers", [])
    ), payload


@pytest.mark.parametrize("tier", ["studio_full", "STUDIO_FULL", "unknown_tier"])
def test_pre_to_pro_defensive_guard_rejects_still_motion_outside_allowlist(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, tier: str
):
    monkeypatch.setenv("CP2_STAGE_LOCK", "off")
    monkeypatch.setattr(project_pre_to_pro, "lint_project", lambda root, stage="board": [])
    proj = tmp_path / f"proj_{tier}"
    (proj / "04_board").mkdir(parents=True)
    (proj / "ledger.json").write_text(json.dumps({"schema_version": 1, "artifacts": {}}), encoding="utf-8")
    (proj / "04_board" / "index-header.json").write_text(
        json.dumps({"project_id": "p1", "fps": 24, "aspect": "16:9", "runtime_s": 4, "production_tier": tier}),
        encoding="utf-8",
    )
    (proj / "04_board" / "index.csv").write_text(
        "cut,t_start,t_end,scene,location,shot_size,render_mode,dialogue\n"
        "S01-C01,0,4,S01,LOC-01,MS,still_motion,none\n",
        encoding="utf-8",
    )
    rc, payload = project_pre_to_pro.project_pre_to_pro(proj)
    assert rc == 2
    assert payload.get("ok") is False
    assert any(
        b.get("code") == "IX12"
        and b.get("target") == "S01-C01.render_mode"
        and "hybrid_still_i2v/silent_animatic" in b.get("message", "")
        for b in payload.get("blockers", [])
    ), payload


@pytest.mark.parametrize("tier", ["hybrid_still_i2v", "silent_animatic"])
def test_pre_to_pro_defensive_guard_allows_permitted_tiers(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, tier: str
):
    monkeypatch.setenv("CP2_STAGE_LOCK", "off")
    monkeypatch.setattr(project_pre_to_pro, "lint_project", lambda root, stage="board": [])
    proj = tmp_path / f"proj_{tier}"
    (proj / "04_board").mkdir(parents=True)
    (proj / "ledger.json").write_text(json.dumps({"schema_version": 1, "artifacts": {}}), encoding="utf-8")
    (proj / "04_board" / "index-header.json").write_text(
        json.dumps({"project_id": "p1", "fps": 24, "aspect": "16:9", "runtime_s": 4, "production_tier": tier}),
        encoding="utf-8",
    )
    (proj / "04_board" / "index.csv").write_text(
        "cut,t_start,t_end,scene,location,shot_size,render_mode,dialogue\n"
        "S01-C01,0,4,S01,LOC-01,MS,still_motion,none\n",
        encoding="utf-8",
    )
    rc, payload = project_pre_to_pro.project_pre_to_pro(proj)
    blockers = payload.get("blockers", [])
    assert not any(b.get("code") == "IX12" for b in blockers), payload
    assert rc == 0 or any(b.get("code") == "coverage" for b in blockers), payload
