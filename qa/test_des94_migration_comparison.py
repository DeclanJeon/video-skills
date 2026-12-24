"""DES-94 migration comparison: scene emitter versus legacy prompt assembly.

This test does not make the scene compiler the default writer. It records why the
migration gate remains opt-in: the new emitter is QA4/freeze-clean on the accepted
scene fixture, while the legacy assembler still owns payload/provider compilation and
broader paradigm coverage.
"""
from __future__ import annotations

import csv
import json
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [
    str(ROOT / "scripts"),
    str(ROOT / "video-preproduction-skills" / "scripts"),
    str(ROOT / "video-production-skills"),
]

import prompt_batch_check  # noqa: E402
import refplan_check  # noqa: E402
import scene_prompt_compile as spc  # noqa: E402
from cp2 import prompt_assemble  # noqa: E402
from generation_manifest import GmfError, freeze_gmf  # noqa: E402
from test_des94_scene_emitter_freeze import make_fixture, register_file, write_coverage, write_ledger, write_previs_bundle  # noqa: E402


def _flat_findings(result: dict) -> list[dict]:
    return result["batch"] + [finding for rows in result["packets"].values() for finding in rows]


def _refplan_errors(root: Path) -> list[dict]:
    with (root / "04_board/index.csv").open(newline="", encoding="utf-8-sig") as stream:
        rows = list(csv.DictReader(stream))
    return [
        finding for finding in refplan_check.check_refplan(
            json.loads((root / "06_prompt/VPR-01.refplan.json").read_text(encoding="utf-8")),
            json.loads((root / "06_prompt/VPR-01.map.json").read_text(encoding="utf-8")),
            rows,
            project=root,
            prompt=(root / "06_prompt/VPR-01.md").read_text(encoding="utf-8"),
        )
        if finding["severity"] == "error"
    ]


def test_scene_emitter_and_legacy_prompt_assemble_migration_facts(tmp_path):
    scene_root = tmp_path / "scene"
    artifacts = make_fixture(scene_root)
    spc.compile_project(scene_root)
    register_file(artifacts, scene_root, "GEN-01", "06_prompt/GEN-01.json")
    write_ledger(scene_root, artifacts)
    scene_result = spc.compile_project(scene_root)
    write_previs_bundle(scene_root, artifacts)
    write_coverage(scene_root, artifacts)
    scene_batch = prompt_batch_check.check(scene_root, scene_root / "06_prompt/batch.json")
    scene_findings = _flat_findings(scene_batch)
    scene_sidecar = json.loads((scene_root / "06_prompt/VPR-01.map.json").read_text(encoding="utf-8"))

    assert scene_result["ok"]
    assert [f for f in scene_findings if f["severity"] in ("error", "unverified")] == []
    assert _refplan_errors(scene_root) == []
    assert freeze_gmf(scene_root, scene_root / "06_prompt/batch.json")["ok"]
    assert [ref["role"] for ref in scene_sidecar["references"]] == [
        "identity_ref", "location_ref", "storyboard_ref", "storyboard_ref",
    ]
    assert (scene_root / "06_prompt/VPR-01.seedance_2_6_flash.compiled.txt").is_file()
    assert not list((scene_root / "06_prompt").glob("VPR-01*.payload.json"))

    legacy_root = tmp_path / "legacy"
    artifacts = make_fixture(legacy_root)
    # prompt_assemble resolves provider-doc model names, so give it the same facts under that spelling.
    shutil.copyfile(
        legacy_root / "model-facts/seedance_2_6_flash.json",
        legacy_root / "model-facts/seedance-2.6-flash.json",
    )
    prompt_assemble.assemble_project_prompts(
        legacy_root,
        target_model="seedance-2.6-flash",
        host="newtake",
        prompt_language="ko",
    )
    register_file(artifacts, legacy_root, "GEN-01", "06_prompt/GEN-01.json")
    write_ledger(legacy_root, artifacts)
    legacy_result = prompt_assemble.assemble_project_prompts(
        legacy_root,
        target_model="seedance-2.6-flash",
        host="newtake",
        prompt_language="ko",
    )
    write_previs_bundle(legacy_root, artifacts)
    write_coverage(legacy_root, artifacts)
    legacy_batch = prompt_batch_check.check(legacy_root, legacy_root / "06_prompt/batch.json")
    legacy_findings = _flat_findings(legacy_batch)
    legacy_sidecar = json.loads((legacy_root / "06_prompt/VPR-01.map.json").read_text(encoding="utf-8"))

    assert legacy_result["ok"]
    assert _refplan_errors(legacy_root) == []
    assert [ref["role"] for ref in legacy_sidecar["references"]] == ["identity_ref", "location_ref"]
    assert list((legacy_root / "06_prompt").glob("VPR-01*.compiled.txt"))
    assert list((legacy_root / "06_prompt").glob("VPR-01*.payload.json"))
    assert {f["code"] for f in legacy_findings if f["severity"] == "unverified"} == {"L6", "L17"}
    with pytest.raises(GmfError, match="QA4 checks are not clean"):
        freeze_gmf(legacy_root, legacy_root / "06_prompt/batch.json")
