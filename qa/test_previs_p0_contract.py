"""DES-60 P0: pin the previs handoff gap (strict xfail). P1 removes the markers when the gap is closed."""
from __future__ import annotations

import csv
import json
from pathlib import Path

import pytest

from test_w16_pipeline_fixes import gm_project  # noqa: F401  (fixture + sys.path setup)


def _set_modes(project: Path, first: str) -> list[dict]:
    idx = project / "04_board" / "index.csv"
    with idx.open(newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
        fields = list(rows[0].keys())
    if "render_mode" not in fields:
        fields.append("render_mode")
    rows[0]["render_mode"] = first
    for r in rows[1:]:
        r["render_mode"] = "i2v"
    with idx.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    return rows


def _project(project: Path, monkeypatch, first: str):
    import project_pre_to_pro
    monkeypatch.setattr(project_pre_to_pro, "lint_project", lambda *a, **kw: [])
    rows = _set_modes(project, first)
    code, payload = project_pre_to_pro.project_pre_to_pro(project, force=True)
    assert code == 0, payload
    smap = json.loads((project / "production-source-map-v1.json").read_text(encoding="utf-8"))
    coverage = json.loads((project / "production-coverage-v1.json").read_text(encoding="utf-8"))
    return rows[0]["cut"], smap, coverage


@pytest.mark.xfail(strict=True, reason="DES-60 D2: previs cuts get no coverage requirement, so no clip can ever cover them")
def test_previs_cut_has_coverage_requirement(gm_project, monkeypatch):
    cut, _, coverage = _project(gm_project, monkeypatch, "previs_v2v")
    assert cut in {r["shot"] for r in coverage["requirements"]}


@pytest.mark.xfail(strict=True, reason="DES-60 D2: previs cut records drop the cut's dialogue")
def test_previs_cut_keeps_dialogue_in_cut_record(gm_project, monkeypatch):
    cut, ref_map, _ = _project(gm_project, monkeypatch, "i2v")
    expected = next(c for c in ref_map["cuts"] if c["cut"] == cut)["dialogue"]
    assert expected, "fixture first cut must carry dialogue for this pin to mean anything"
    _, smap, _ = _project(gm_project, monkeypatch, "previs_v2v")
    assert next(c for c in smap["cuts"] if c["cut"] == cut)["dialogue"] == expected
