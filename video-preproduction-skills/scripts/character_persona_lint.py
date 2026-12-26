#!/usr/bin/env python3
"""DES-104 W1: Layered Character Persona & Chemistry Linter (`CP01`-`CP04`).

Inspects `02_bible/CHR-*.md` (and optional `00_season_bible/CHR-*.md`) for structured
`## persona-architecture` JSON blocks (`surface_mask`, `true_core`, `internal_paradox`,
`lineage_secrets`, `state_variants`, `chemistry_tracks`).

Backward compatible: legacy CHR files without `## persona-architecture` emit non-blocking
warnings only when checked on projects declaring `DES-104` / `persona_architecture`.

Lint codes:
  CP01  warning  lead CHR missing surface_mask / true_core / internal_paradox
  CP02  warning  declared state_variants ref_image missing or file not found
  CP03  warning  lineage_secrets not linked to any foreshadow_id in series-narrative-graph.json
  CP04  warning  2+ lead CHRs lack chemistry_tracks asymmetry_hook or >=2-stage temperature evolution

Usage:
  python3 video-preproduction-skills/scripts/character_persona_lint.py check --project <ROOT> [--json]
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

_JSON_FENCE_RE = re.compile(r"```json\s*\n(.*?)```", re.S | re.I)
_SECTION_RE = re.compile(
    r"^##[ \t]+persona-architecture[ \t]*\r?\n(.*?)(?=^#{1,2}[ \t]|\Z)",
    re.M | re.S | re.I,
)


def _extract_persona_arch(chr_text: str) -> dict[str, Any] | None:
    m = _SECTION_RE.search(chr_text)
    if not m:
        return None
    body = m.group(1)
    fm = _JSON_FENCE_RE.search(body)
    raw = fm.group(1).strip() if fm else body.strip()
    try:
        data = json.loads(raw)
        return data if isinstance(data, dict) else None
    except json.JSONDecodeError:
        return {"_parse_error": True}


def _collect_chr_files(project: Path) -> list[Path]:
    files: list[Path] = []
    seen_stems: set[str] = set()
    for base in (project / "02_bible", project.parent / "00_season_bible", project / "00_season_bible"):
        if not base.is_dir():
            continue
        for p in sorted(base.glob("CHR-*.md")):
            if p.stem not in seen_stems:
                seen_stems.add(p.stem)
                files.append(p)
    return files


def _load_narrative_foreshadow_ids(project: Path) -> set[str] | None:
    for cand in (
        project / "series-narrative-graph.json",
        project / "00_season_bible/series-narrative-graph.json",
        project.parent / "00_season_bible/series-narrative-graph.json",
    ):
        if cand.is_file():
            try:
                doc = json.loads(cand.read_text(encoding="utf-8"))
                if isinstance(doc, dict):
                    return {
                        str(f.get("id")).strip()
                        for f in (doc.get("foreshadows") or [])
                        if isinstance(f, dict) and f.get("id")
                    }
            except (OSError, json.JSONDecodeError):
                return set()
    return None


def _is_nonempty_dict(obj: Any, required_keys: tuple[str, ...]) -> bool:
    if not isinstance(obj, dict):
        return False
    return all(bool(obj.get(k)) for k in required_keys)


def lint_project(project: Path) -> dict[str, Any]:
    root = project.resolve()
    chr_files = _collect_chr_files(root)
    findings: list[dict[str, str]] = []
    parsed_archs: dict[str, dict[str, Any]] = {}
    graph_fs_ids = _load_narrative_foreshadow_ids(root)

    def add(code: str, target: str, message: str, severity: str = "warning") -> None:
        findings.append({"code": code, "severity": severity, "target": target, "message": message})

    for p in chr_files:
        cid = p.stem
        text = p.read_text(encoding="utf-8", errors="ignore")
        arch = _extract_persona_arch(text)
        if arch is None:
            # First two characters (CHR-01, CHR-02) are treated as leads for CP01
            if cid in ("CHR-01", "CHR-02"):
                add("CP01", cid, f"{cid} missing ## persona-architecture block (surface_mask/true_core/internal_paradox)")
            continue
        if arch.get("_parse_error"):
            add("CP01", cid, f"{cid} ## persona-architecture contains invalid JSON")
            continue
        parsed_archs[cid] = arch

        # CP01: lead depth check
        is_lead = arch.get("role", "lead") in ("lead", "protagonist", "deuteragonist") or cid in ("CHR-01", "CHR-02")
        if is_lead:
            missing_parts = []
            if not _is_nonempty_dict(arch.get("surface_mask"), ("public_role", "survival_goal")):
                missing_parts.append("surface_mask(public_role,survival_goal)")
            if not _is_nonempty_dict(arch.get("true_core"), ("hidden_capabilities", "irresistible_obsession")):
                missing_parts.append("true_core(hidden_capabilities,irresistible_obsession)")
            if not _is_nonempty_dict(arch.get("internal_paradox"), ("pole_a", "pole_b")):
                missing_parts.append("internal_paradox(pole_a,pole_b)")
            if missing_parts:
                add("CP01", cid, f"{cid} incomplete persona depth: missing {', '.join(missing_parts)}")

        # CP02: state_variants ref_image existence
        for idx, var in enumerate(arch.get("state_variants") or []):
            if not isinstance(var, dict):
                continue
            vid = str(var.get("variant_id") or f"variant_{idx}")
            ref_rel = str(var.get("ref_image") or "").strip()
            if not ref_rel:
                add("CP02", f"{cid}.{vid}", f"{cid} state_variant '{vid}' has empty ref_image")
            else:
                exists = (root / ref_rel).is_file() or (root.parent / ref_rel).is_file()
                if not exists:
                    add("CP02", f"{cid}.{vid}", f"{cid} state_variant '{vid}' ref_image not found: {ref_rel}")

        # CP03: lineage_secrets linked to series-narrative-graph.json foreshadows
        for idx, sec in enumerate(arch.get("lineage_secrets") or []):
            if not isinstance(sec, dict):
                continue
            sid = str(sec.get("id") or f"LIN-{idx + 1:02d}")
            fs_id = str(sec.get("foreshadow_id") or "").strip()
            if not fs_id:
                add("CP03", f"{cid}.{sid}", f"{cid} lineage_secret '{sid}' has no foreshadow_id link")
            elif graph_fs_ids is not None and fs_id not in graph_fs_ids:
                add(
                    "CP03",
                    f"{cid}.{sid}",
                    f"{cid} lineage_secret '{sid}' points to unknown foreshadow_id '{fs_id}' in series-narrative-graph.json",
                )

    # CP04: 2+ lead characters should define chemistry_tracks with asymmetry_hook & >=2-stage temperature evolution
    if len(chr_files) >= 2 and parsed_archs:
        valid_tracks = 0
        for cid, arch in parsed_archs.items():
            for tr in arch.get("chemistry_tracks") or []:
                if not isinstance(tr, dict):
                    continue
                asym = str(tr.get("asymmetry_hook") or "").strip()
                stages = [s for s in (tr.get("stages") or []) if isinstance(s, dict)]
                temps = [s.get("temperature") for s in stages if isinstance(s.get("temperature"), (int, float))]
                if asym and len(stages) >= 2 and len(set(temps)) >= 2:
                    valid_tracks += 1
        if valid_tracks == 0:
            add(
                "CP04",
                "chemistry_tracks",
                "2+ lead characters exist but no valid chemistry_tracks (asymmetry_hook + >=2 distinct temperature stages) found",
            )

    return {
        "ok": not any(f["severity"] == "error" for f in findings),
        "doc": "DES-104",
        "checked_characters": [p.stem for p in chr_files],
        "structured_characters": sorted(parsed_archs.keys()),
        "finding_count": len(findings),
        "findings": findings,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("check", help="Check CHR-*.md persona-architecture blocks (CP01-CP04)")
    p.add_argument("--project", type=Path, required=True)
    p.add_argument("--json", action="store_true", dest="as_json")
    args = ap.parse_args(argv)

    res = lint_project(args.project)
    if args.as_json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        print(
            f"character-persona-lint: checked={len(res['checked_characters'])} "
            f"structured={len(res['structured_characters'])} findings={res['finding_count']}"
        )
        for f in res["findings"]:
            print(f"  [{f['severity'].upper()}] {f['code']} {f['target']}: {f['message']}")
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
