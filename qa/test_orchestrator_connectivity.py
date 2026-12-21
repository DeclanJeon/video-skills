"""Permanent QA gate: verify zero disconnected routes, scripts, schemas, references, or department skills."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

import stage_bridge  # noqa: E402


def _all_skill_texts() -> dict[str, str]:
    return {
        p.relative_to(ROOT).as_posix(): p.read_text(encoding="utf-8")
        for p in sorted(ROOT.glob("**/SKILL.md"))
        if ".git" not in p.parts and ".ultragoal" not in p.parts
    }


def test_all_registry_routes_are_linked_in_skill_md_and_genre_profile() -> None:
    reg = json.loads((ROOT / "references" / "route-registry.json").read_text(encoding="utf-8"))
    skill_md = (ROOT / "SKILL.md").read_text(encoding="utf-8")
    genre_profile = (ROOT / "video-preproduction-skills" / "scripts" / "genre_profile.py").read_text(encoding="utf-8")

    for route, info in reg["routes"].items():
        assert route in skill_md, f"{route} missing from root SKILL.md"
        assert route in genre_profile, f"{route} missing from genre_profile.py"
        cdoc = info.get("contract_doc")
        if cdoc:
            assert (ROOT / "video-preproduction-skills" / cdoc).is_file(), f"missing contract_doc for {route}: {cdoc}"


@pytest.mark.parametrize(
    "route",
    [
        "R-BRANDED-SHORTS-EDIT",
        "R-LONG-TO-SHORTS",
        "R-DUB-LOCALIZE",
        "R-REVIEW",
        "R-CAPTION-ONLY",
        "R-CODE-MOTION",
        "R-REMIX-SHORTS",
    ],
)
def test_all_direct_execution_routes_bridge_in_stage_bridge(route: str) -> None:
    payload = stage_bridge.build_bridge_payload(
        project=None,
        stage="S0",
        goal="final",
        genre=None,
        route_override=route,
    )
    assert payload["route"] == route
    assert payload["mandatory_read_skills"], f"{route} must emit mandatory_read_skills"
    assert payload["mandatory_commands"], f"{route} must emit mandatory_commands"
    for rel in payload["mandatory_read_skills"]:
        assert (ROOT / rel).is_file(), f"{route} references missing file: {rel}"


def test_no_orphan_root_scripts() -> None:
    skills_combined = "\n".join(_all_skill_texts().values())
    sb_text = (ROOT / "scripts" / "stage_bridge.py").read_text(encoding="utf-8")
    gates_text = (ROOT / "qa" / "gates.toml").read_text(encoding="utf-8")
    corpus = f"{skills_combined}\n{sb_text}\n{gates_text}"

    missing = [
        py.name
        for py in sorted((ROOT / "scripts").glob("*.py"))
        if py.name not in corpus
    ]
    assert not missing, f"Orphan root scripts not wired into any SKILL.md/stage_bridge/gates: {missing}"


def test_no_orphan_root_references_and_schemas() -> None:
    skills_combined = "\n".join(_all_skill_texts().values())
    sb_text = (ROOT / "scripts" / "stage_bridge.py").read_text(encoding="utf-8")
    corpus = f"{skills_combined}\n{sb_text}"

    missing: list[str] = []
    for f in sorted((ROOT / "references").glob("*")):
        if f.is_file() and f.suffix in (".md", ".yaml", ".json") and f.name not in corpus:
            missing.append(f"references/{f.name}")
    for f in sorted((ROOT / "references" / "schemas").glob("*.json")):
        if f.name not in corpus:
            missing.append(f"references/schemas/{f.name}")
    assert not missing, f"Orphan references/schemas not wired into any SKILL.md/stage_bridge: {missing}"


def test_all_pre_and_prod_department_skills_are_reachable() -> None:
    all_skills = _all_skill_texts()
    sb_text = (ROOT / "scripts" / "stage_bridge.py").read_text(encoding="utf-8")

    unreachable: list[str] = []
    for phase in ("video-preproduction-skills", "video-production-skills", "video-postproduction-skills"):
        for sk in sorted((ROOT / phase).glob("*/SKILL.md")):
            rel = sk.relative_to(ROOT).as_posix()
            short = f"{sk.parent.name}/SKILL.md"
            in_sb = rel in sb_text or short in sb_text
            in_parent = any(
                (rel in txt or short in txt)
                for pk, txt in all_skills.items()
                if pk != rel
            )
            if not (in_sb or in_parent):
                unreachable.append(rel)
    assert not unreachable, f"Unreachable department SKILL.md files: {unreachable}"
