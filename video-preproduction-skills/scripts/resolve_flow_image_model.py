#!/usr/bin/env python3
"""Resolve the latest Nano Banana image model from Google Flow's live catalog.

Used as the image fallback when `codex-imagen` is unavailable (usage limit etc).
Nothing about the version is hardcoded: the catalog is read via
`gflow models --refresh --json` (no browser, no spend) on every call.

Rule: among image models whose label starts with "Nano Banana", drop Lite and
Pro tiers, take the highest numeric version in the label. If none parse, use
the catalog's `default: true` entry. Prints JSON; read-only.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys

_VER = re.compile(r"nano\s*banana\s*(\d+(?:\.\d+)*)", re.I)


def pick(catalog: dict) -> dict:
    models = catalog["image"]["models"]
    cands = []
    for m in models:
        label = m.get("label", "")
        if re.search(r"\b(lite|pro)\b", label, re.I) or not _VER.search(label):
            continue
        ver = tuple(int(x) for x in _VER.search(label).group(1).split("."))
        # "Nano Banana 2.1 (labs last showed Nano Banana 2)" -> use the first match only
        cands.append((ver, m))
    if cands:
        ver, m = max(cands, key=lambda c: c[0])
        how = "highest-version"
    else:
        m = next((x for x in models if x.get("default")), None)
        if m is None:
            raise SystemExit("no usable Nano Banana image model in Flow catalog")
        how, ver = "catalog-default", ()
    nano = [a for a in m.get("aliases", []) if a.lower().startswith("nano")]
    alias = max(nano, key=len) if nano else (m["aliases"][0] if m.get("aliases") else m["name"])
    return {"model": m["name"], "label": m.get("label"), "alias": alias,
            "version": ".".join(map(str, ver)) or None, "selected_by": how,
            "ref_cap": m.get("ref_cap"),
            "all_image_models": [x.get("label") for x in models]}


def main() -> int:
    if len(sys.argv) > 1 and sys.argv[1] == "--from-file":
        catalog = json.load(open(sys.argv[2], encoding="utf-8"))
    else:
        r = subprocess.run(["gflow", "models", "--refresh", "--json"],
                           capture_output=True, text=True, timeout=60)
        if r.returncode:
            print(r.stderr.strip() or "gflow models failed", file=sys.stderr)
            return 2
        catalog = json.loads(r.stdout)
    print(json.dumps(pick(catalog), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
