"""Render evidence recorder: only a fully passing, real render matrix may refresh the receipt."""
from __future__ import annotations
import json
from pathlib import Path
import pytest

import record_render_evidence as rec
from caption_design import motion_catalog
from caption_design.values import NEW_RECIPES

ASS = "tests.test_motion_ass"
NATIVE = "tests.test_motion_native"


def junit(tmp_path: Path, *, fail=(), skip=(), drop=()) -> Path:
    cases = []
    for renderer, mod, fn in (("ass", ASS, "test_actual_ass_motion_matrix"), ("effectcraft", NATIVE, "test_actual_native_motion_matrix")):
        for recipe in NEW_RECIPES:
            if (renderer, recipe) in drop:
                continue
            body = "<failure message='x'/>" if (renderer, recipe) in fail else "<skipped message='s'/>" if (renderer, recipe) in skip else ""
            cases.append(f'<testcase classname="{mod}" name="{fn}[{recipe}]">{body}</testcase>')
    path = tmp_path / "r.xml"
    path.write_text(f"<testsuites><testsuite>{''.join(cases)}</testsuite></testsuites>", encoding="utf-8")
    return path


def test_all_passed_verifies_both_renderers(tmp_path):
    verified = rec.verified_renderers(rec.matrix_results(junit(tmp_path)))
    assert set(verified) == {"ass", "effectcraft"} and all(v == NEW_RECIPES for v in verified.values())


@pytest.mark.parametrize("kw,missing", [
    ({"fail": [("ass", "bounce")]}, "ass"),
    ({"skip": [("effectcraft", "shake")]}, "effectcraft"),
    ({"drop": [("ass", "fade")]}, "ass"),
])
def test_any_failed_skipped_or_missing_recipe_drops_that_renderer(tmp_path, kw, missing):
    verified = rec.verified_renderers(rec.matrix_results(junit(tmp_path, **kw)))
    assert missing not in verified and len(verified) == 1


def test_main_writes_receipt_only_when_everything_passed(tmp_path):
    out = tmp_path / "receipt.json"
    assert rec.main(["--junit", str(junit(tmp_path)), "--out", str(out)]) == 0
    receipt = motion_catalog.RenderReceipt.model_validate_json(out.read_text(encoding="utf-8"))
    assert {r.renderer for r in receipt.renderers} == {"ass", "effectcraft"}
    bad = tmp_path / "bad.json"
    assert rec.main(["--junit", str(junit(tmp_path, fail=[("ass", "bounce")])), "--out", str(bad)]) == 1
    assert not bad.exists()


def test_check_reports_stale_and_fresh(tmp_path, monkeypatch):
    fresh = tmp_path / "fresh.json"
    assert rec.main(["--junit", str(junit(tmp_path)), "--out", str(fresh)]) == 0
    monkeypatch.setattr(motion_catalog, "receipt_path", lambda: fresh)
    assert rec.stale_renderers() == [] and rec.main(["--check"]) == 0
    data = json.loads(fresh.read_text(encoding="utf-8"))
    data["renderers"][0]["fingerprint"] = "0" * 64
    fresh.write_text(json.dumps(data), encoding="utf-8")
    assert rec.stale_renderers() == [data["renderers"][0]["renderer"]] and rec.main(["--check"]) == 1
