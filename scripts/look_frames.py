#!/usr/bin/env python3
"""Look-frame choice record (DES-73 §3.2): 2-3 style frames of one key scene in the same composition, and the user's pick.

`02_bible/look/look-frames.json` (schema `look-frames-v1`) lists the options (project-relative image path + sha256) and, once chosen, the selection.
The tool validates, records the choice and mirrors it into direction-brief axis 3 (`structured.look_ref`). It never renders images and never
changes the chosen visual aesthetic (the 28 styles): the options differ only in colour temperature, contrast, texture, saturation.

  LF01 schema or required field invalid     LF02 not 2-3 options, an image is missing or its sha256 differs     LF03 the selection is invalid

  validate (--project ROOT | --file F) [--json]
  select   (--project | --file) --option ID --source choice|delegated --raw TEXT [--rule R]
  persist  --file F --project ROOT [--force]
  decide   --project ROOT [--route R]        -> {mode: ask|delegated|skip, reason}
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
import direction_brief as db  # noqa: E402

SCHEMA = "look-frames-v1"
SOURCES = ("choice", "delegated")
NO_IMAGE_ROUTES = {"R-CAPTION-ONLY", "R-REMIX-SHORTS", "R-CODE-MOTION", "R-BRANDED-SHORTS-EDIT", "R-LONG-TO-SHORTS", "R-DUB-LOCALIZE", "R-REVIEW"}


def frames_path(project: Path) -> Path:
    return Path(project) / "02_bible" / "look" / "look-frames.json"


def load(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"LF01: cannot read look frames {path}: {exc}") from exc
    if not isinstance(data, dict):
        raise ValueError("LF01: look frames must be a JSON object")
    return data


def _f(code: str, target: str, message: str) -> dict[str, str]:
    return {"code": code, "severity": "warning", "target": target, "message": message}


def validate(data: Any, base: Path | None) -> list[dict[str, str]]:
    if not isinstance(data, dict) or data.get("schema") != SCHEMA or not isinstance(data.get("options"), list):
        return [_f("LF01", "schema", f"schema must be {SCHEMA} with an options list")]
    out: list[dict[str, str]] = []
    if not str(data.get("beat") or "").strip():
        out.append(_f("LF01", "beat", "beat (the key scene's PLT beat) is required"))
    options = data["options"]
    if not 2 <= len(options) <= 3:
        out.append(_f("LF02", "options", f"{len(options)} options; show 2-3 so the user can compare"))
    for o in options:
        if not isinstance(o, dict):
            out.append(_f("LF01", "options", "option must be an object"))
            continue
        oid = str(o.get("id") or "?")
        for key in ("id", "label", "path", "sha256"):
            if not str(o.get(key) or "").strip():
                out.append(_f("LF01", oid, f"option field {key} is empty"))
        if base is not None and o.get("path"):
            img = Path(base) / str(o["path"])
            if not img.is_file():
                out.append(_f("LF02", oid, f"image missing: {o['path']}"))
            elif o.get("sha256") and hashlib.sha256(img.read_bytes()).hexdigest() != o["sha256"]:
                out.append(_f("LF02", oid, f"sha256 of {o['path']} differs from the record"))
    sel = data.get("selection")
    if sel:
        out.extend(_validate_selection(data, sel))
    return out


def _validate_selection(data: dict, sel: Any) -> list[dict[str, str]]:
    ids = {str(o.get("id")) for o in data.get("options", []) if isinstance(o, dict)}
    if not isinstance(sel, dict) or sel.get("option") not in ids:
        return [_f("LF03", "selection", f"selection.option must be one of {sorted(ids)}")]
    if sel.get("source") not in SOURCES:
        return [_f("LF03", "selection", f"selection.source must be one of {list(SOURCES)}")]
    if sel["source"] == "delegated" and not str(sel.get("rule") or "").strip():
        return [_f("LF03", "selection", "a delegated pick records the rule that chose the option")]
    return []


def select(data: dict, option: str, *, source: str, raw: str, rule: str | None = None) -> dict:
    out = copy.deepcopy(data)
    sel = {"option": option, "source": source, "raw_user_text": raw, "selected_at": db.now_iso()}
    if rule is not None:
        sel["rule"] = str(rule)
    problems = _validate_selection(out, sel)
    if problems:
        raise ValueError("LF03: " + problems[0]["message"])
    out["selection"] = sel
    return out


def apply_to_brief(project: Path, data: dict) -> dict[str, str]:
    sel = data.get("selection")
    path = db.brief_path(Path(project))
    if not sel or not path.is_file():
        return {"brief": "absent" if not path.is_file() else "no-selection"}
    brief = json.loads(path.read_text(encoding="utf-8"))
    axis = (brief.setdefault("axes", {})).setdefault("format_style", db.empty_axis())
    structured = axis.setdefault("structured", {})
    structured["look_ref"] = f"02_bible/look/look-frames.json#{sel['option']}"
    brief.setdefault("history", []).append({"at": db.now_iso(), "axis": "format_style", "from": axis.get("value", ""), "to": axis.get("value", ""),
                                            "source": sel["source"], "note": f"look selection {sel['option']}"})
    brief["updated_at"] = db.now_iso()
    path.write_text(json.dumps(brief, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return {"brief": "updated"}


def _read_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def decide(project: Path, route: str | None = None) -> dict[str, str]:
    """Whether the user is asked to pick a look: ask | delegated | skip, with the reason (DES-73 §3.2)."""
    project = Path(project)
    existing = _read_json(frames_path(project))
    if isinstance(existing, dict) and isinstance(existing.get("selection"), dict) and existing["selection"].get("option"):
        return {"mode": "skip", "reason": f"look {existing['selection']['option']} already selected"}
    index = _read_json(project / "00_brief" / "index.json")
    gpr = _read_json(project / "00_brief" / "GPR.json")
    if route is None:
        route = next((src.get("route") for src in (gpr, index) if isinstance(src, dict) and src.get("route")), None)
    if isinstance(index, dict) and index.get("story_mode") == "none":
        return {"mode": "skip", "reason": "story_mode none: this route has no look to choose"}
    if route in NO_IMAGE_ROUTES:
        return {"mode": "skip", "reason": f"route {route} produces no generated imagery"}
    brief = _read_json(db.brief_path(project))
    if isinstance(brief, dict):
        axes = brief.get("axes") or {}
        if str((axes.get("constraints_endpoint") or {}).get("value") or "").strip().lower() == "script":
            return {"mode": "skip", "reason": "endpoint script: no images are made"}
        if brief.get("skill_mode") == "expert":
            return {"mode": "skip", "reason": "expert mode: the look is edited in the brief file"}
        if (axes.get("format_style") or {}).get("source") == "delegated":
            return {"mode": "delegated", "reason": "axis 3 was delegated: pick the nearest option by the GDP colour notes and say so in one line"}
    return {"mode": "ask", "reason": "show the 2-3 style frames once before panels are generated (a later look change redoes every panel)"}


def _path(args: argparse.Namespace) -> Path:
    return Path(args.file) if getattr(args, "file", None) else frames_path(Path(args.project))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("validate")
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--project")
    g.add_argument("--file")
    p.add_argument("--json", action="store_true")
    p = sub.add_parser("select")
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--project")
    g.add_argument("--file")
    p.add_argument("--option", required=True)
    p.add_argument("--source", required=True)
    p.add_argument("--raw", required=True)
    p.add_argument("--rule")
    p = sub.add_parser("persist")
    p.add_argument("--file", required=True)
    p.add_argument("--project", required=True)
    p.add_argument("--force", action="store_true")
    p = sub.add_parser("decide")
    p.add_argument("--project", required=True)
    p.add_argument("--route")
    a = ap.parse_args(argv)
    if a.cmd == "decide":
        print(json.dumps(decide(Path(a.project), a.route), ensure_ascii=False))
        return 0
    if a.cmd == "persist":
        src, dest = Path(a.file), frames_path(Path(a.project))
        try:
            data = load(src)
        except ValueError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 2
        if dest.is_file() and dest.read_bytes() != src.read_bytes() and not a.force:
            print(f"error: {dest} exists and differs; use --force", file=sys.stderr)
            return 1
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(src.read_bytes())
        print(json.dumps({"ok": True, "path": str(dest), **apply_to_brief(Path(a.project), data)}, ensure_ascii=False))
        return 0
    try:
        data = load(_path(a))
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if a.cmd == "validate":
        findings = validate(data, Path(a.project) if a.project else None)
        if a.json:
            print(json.dumps({"ok": not findings, "findings": findings}, ensure_ascii=False, indent=1))
        else:
            for f in findings:
                print(f"{f['severity']:7} {f['code']} {f['target']}: {f['message']}")
            print("look frames: " + ("OK" if not findings else f"{len(findings)} finding(s)"))
        return 1 if findings else 0
    try:
        updated = select(data, a.option, source=a.source, raw=a.raw, rule=a.rule)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    _path(a).write_text(json.dumps(updated, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    brief = apply_to_brief(Path(a.project), updated) if a.project else {"brief": "deferred (no project yet; persist later)"}
    print(json.dumps({"ok": True, "selection": updated["selection"], **brief}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
