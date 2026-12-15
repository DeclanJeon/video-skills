#!/usr/bin/env python3
"""DES-66 §2.5 cross-check: board (04_board) vs DIRECTING_PLAN.json.

Codes: DC-10 board_plan_mismatch (exit 1). Input/parse errors exit 2.
Projects without DPLAN ledger registration or header pin are skipped (exit 0).
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
from pathlib import Path
from typing import Any


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def normalize_ref(ref: str) -> str:
    return re.sub(r"@v\d+", "", ref.strip())


def version_of(ref: str) -> int | None:
    m = re.search(r"@v(\d+)", ref)
    return int(m.group(1)) if m else None


def anchor_of(ref: str) -> str:
    base = normalize_ref(ref)
    m = re.search(r"(B\d+)\b", base)
    return m.group(1) if m else base.split(".")[-1]


def evaluate(project: Path, plan_arg: str) -> dict[str, Any]:
    project = Path(project)
    if not project.is_dir():
        raise ValueError(f"project root is not a directory: {project}")
    plan_path = Path(plan_arg)
    if not plan_path.is_absolute():
        plan_path = project / plan_path

    ledger_path = project / "ledger.json"
    ledger = None
    if ledger_path.is_file():
        try:
            ledger = json.loads(ledger_path.read_text(encoding="utf-8"))
        except Exception as exc:
            raise ValueError(f"cannot parse ledger.json: {exc}")
        if not isinstance(ledger, dict):
            raise ValueError("ledger.json must be an object")
    header_path = project / "04_board" / "index-header.json"
    header: dict[str, Any] = {}
    if header_path.is_file():
        try:
            loaded = json.loads(header_path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                header = loaded
        except Exception as exc:
            raise ValueError(f"cannot parse index-header.json: {exc}")

    artifacts = (ledger or {}).get("artifacts") if isinstance(ledger, dict) else None
    entries = artifacts.get("DPLAN") if isinstance(artifacts, dict) else None
    current_entry = None
    if isinstance(entries, list):
        for item in entries:
            if isinstance(item, dict) and item.get("status") == "current":
                current_entry = item
    pin = header.get("DPLAN")
    if pin is None and isinstance(header.get("pins"), dict):
        pin = header["pins"].get("DPLAN")

    codes: list[dict[str, Any]] = []
    warnings: list[str] = []

    def mismatch(message: str) -> None:
        codes.append({"code": "DC-10", "severity": "error", "message": message})

    if current_entry is None and not pin:
        return {"ok": True, "skipped": True, "codes": [], "warnings": []}

    if not plan_path.is_file():
        raise ValueError(f"plan file not found: {plan_path}")
    try:
        plan = json.loads(plan_path.read_text(encoding="utf-8"))
    except Exception as exc:
        raise ValueError(f"cannot parse plan JSON: {exc}")
    if not isinstance(plan, dict):
        raise ValueError("plan JSON must be an object")

    # 1. ledger pin / sha256 / header pin
    if current_entry is None:
        mismatch("header pins DPLAN but ledger has no current DPLAN registration")
    if not pin:
        mismatch("ledger registers DPLAN but index-header.json has no DPLAN pin")
    if current_entry is not None and pin:
        m = re.match(r"^DPLAN@v(\d+)$", str(pin))
        if not m:
            mismatch(f"invalid DPLAN pin format: {pin}")
        elif int(m.group(1)) != int(current_entry.get("version", -1)):
            mismatch(f"header pin {pin} does not match ledger DPLAN version {current_entry.get('version')}")
        entry_sha = current_entry.get("sha256")
        entry_path = current_entry.get("path")
        if not entry_sha or not entry_path:
            mismatch("ledger DPLAN entry missing path or sha256")
        else:
            ledger_file = project / str(entry_path)
            if not ledger_file.is_file():
                mismatch(f"ledger DPLAN path missing: {entry_path}")
            else:
                actual_ledger_sha = sha256_file(ledger_file)
                if actual_ledger_sha != entry_sha:
                    mismatch(f"ledger DPLAN sha256 mismatch: {entry_sha} != actual {actual_ledger_sha}")
            if ledger_file.resolve() != plan_path.resolve():
                mismatch(f"--plan file {plan_path.name} does not match ledger DPLAN path {entry_path}")
            actual_plan_sha = sha256_file(plan_path)
            if actual_plan_sha != entry_sha:
                mismatch(f"plan file sha256 mismatch: ledger {entry_sha} != file {actual_plan_sha}")

    # 2. board index.csv cuts_target
    board_path = project / "04_board" / "index.csv"
    if not board_path.is_file():
        mismatch("04_board/index.csv is missing")
        return {"ok": False, "skipped": False, "codes": codes, "warnings": warnings}
    try:
        with board_path.open(newline="", encoding="utf-8-sig") as f:
            raw_rows = list(csv.DictReader(f))
    except Exception as exc:
        raise ValueError(f"cannot parse board index.csv: {exc}")
    rows = [r for r in raw_rows if (r.get("cut") or "").strip()]
    rhythm = plan.get("rhythm_plan") if isinstance(plan.get("rhythm_plan"), dict) else {}
    cuts_target = rhythm.get("cuts_target")
    if cuts_target is None:
        mismatch("plan rhythm_plan.cuts_target is missing")
    elif len(rows) != cuts_target:
        mismatch(f"board cut count {len(rows)} != rhythm_plan.cuts_target {cuts_target}")

    # 3. beats references (version-insensitive)
    beats = plan.get("beats") if isinstance(plan.get("beats"), list) else []
    plan_refs: dict[str, int | None] = {}
    plan_anchors = set()
    for b in beats:
        if not isinstance(b, dict):
            continue
        ref = str(b.get("beat_ref") or "")
        bid = str(b.get("beat_id") or "")
        if ref:
            plan_refs[normalize_ref(ref)] = version_of(ref)
        anchor = anchor_of(ref) if ref else ""
        if bid:
            plan_anchors.add(bid)
        if anchor:
            plan_anchors.add(anchor)
    has_beats_col = rows and any("beats" in (r.keys() or []) for r in rows)
    if has_beats_col:
        for row in rows:
            value = (row.get("beats") or "").strip()
            if not value:
                continue
            tokens = [t for t in re.split(r"[;,\s]+", value) if t]
            for token in tokens:
                norm = normalize_ref(token)
                anchor = anchor_of(token)
                matched = norm in plan_refs or anchor in plan_anchors
                if not matched:
                    mismatch(f"board cut {row.get('cut','?')} beat reference {token} not found in plan")
                else:
                    # version difference is a warning, not an error
                    pver = plan_refs.get(norm)
                    bver = version_of(token)
                    if pver is not None and bver is not None and pver != bver:
                        warnings.append(f"board cut {row.get('cut','?')} beat reference {token} differs in version from plan @v{pver}")

    # 4. runtime +/-5%
    fmt = plan.get("format") if isinstance(plan.get("format"), dict) else {}
    duration = fmt.get("duration_s")
    runtime = header.get("runtime_s")
    if runtime is None:
        ends = []
        for r in rows:
            try:
                ends.append(float(r.get("t_end")))
            except (TypeError, ValueError):
                pass
        if ends:
            runtime = max(ends)
    if not isinstance(duration, (int, float)) or duration <= 0:
        mismatch("plan format.duration_s is missing or invalid")
    elif runtime is None:
        mismatch("board runtime_s is missing")
    else:
        try:
            rv = float(runtime)
        except (TypeError, ValueError):
            mismatch(f"board runtime_s is invalid: {runtime}")
        else:
            if abs(rv - float(duration)) / float(duration) > 0.05:
                mismatch(f"board runtime_s {rv:g} differs from format.duration_s {float(duration):g} by >5%")

    return {"ok": not codes, "skipped": False, "codes": codes, "warnings": warnings}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--project", required=True)
    ap.add_argument("--plan", default="02_bible/DIRECTING_PLAN.json")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    try:
        result = evaluate(Path(args.project), args.plan)
    except ValueError as exc:
        payload = {"ok": False, "codes": [{"code": "INPUT_ERROR", "severity": "error", "message": str(exc)}]}
        print(json.dumps(payload, ensure_ascii=False))
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=2 if not args.json else None))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
