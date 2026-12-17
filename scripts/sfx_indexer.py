"""Sonniss/local SFX indexer: scan a licensed local sound directory into sfx-source-registry.json.

License guards (Sonniss #GameAudioGDC terms, W8-A):
1. indexing a directory INSIDE this repository is refused — the wav files themselves must
   never be committed or redistributed; per-project local downloads only
2. records without a license attestation are marked `unlicensed` and cannot be `cleared`;
   a bare `--license-ref "trust me"` string is only `attested` (round 15) —
   `cleared` requires `--license-evidence <pin/path/url/hash>`
3. every record carries `no_ml_training: true` — these sounds may be synced into finished
   videos only, never fed into AI/ML training
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
AUDIO_SUFFIXES = {".wav", ".mp3", ".aiff", ".aif", ".flac", ".ogg"}
CATEGORY_HINTS = {
    "whoosh": ("whoosh", "swish", "swoosh"),
    "impact": ("impact", "hit", "thud", "slam", "punch"),
    "ambience": ("ambience", "ambient", "atmos", "roomtone", "room_tone"),
    "footsteps": ("footstep", "steps", "walk"),
    "ui": ("ui_", "click", "beep", "notif", "interface"),
    "nature": ("rain", "wind", "thunder", "bird", "forest", "water"),
    "horror": ("horror", "drone", "creepy", "tension", "dark"),
    "mechanical": ("mech", "gear", "servo", "machine", "engine"),
    "paper": ("paper", "page", "book"),
}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _probe(path: Path) -> dict:
    done = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                           "format=duration:stream=sample_rate,channels", "-of", "json", str(path)],
                          capture_output=True, text=True, timeout=120)
    try:
        data = json.loads(done.stdout)
        stream = data["streams"][0]
        return {"duration_s": round(float(data["format"]["duration"]), 2),
                "sample_rate": int(stream["sample_rate"]), "channels": int(stream["channels"])}
    except (ValueError, KeyError, IndexError, json.JSONDecodeError):
        return {"duration_s": None, "probe_error": True}


def _categorize(name: str) -> list[str]:
    lowered = name.lower()
    return [category for category, hints in CATEGORY_HINTS.items() if any(h in lowered for h in hints)]


def guard_paths(scan_dir: Path) -> None:
    resolved = scan_dir.resolve()
    repo = ROOT.resolve()
    if resolved == repo or repo in resolved.parents:
        raise SystemExit("refused: the scan directory is inside this repository — "
                         "SFX wav files must never be committed or redistributed (Sonniss license guard 1)")


def scan(scan_dir: Path, out_path: Path, *, license_ref: str | None, source: str,
         license_evidence: str | None = None) -> dict:
    guard_paths(scan_dir)
    if not scan_dir.is_dir():
        raise SystemExit(f"scan directory not found: {scan_dir}")
    records: list[dict] = []
    for path in sorted(scan_dir.rglob("*")):
        if path.suffix.lower() not in AUDIO_SUFFIXES or not path.is_file():
            continue
        probe = _probe(path)
        relative = path.relative_to(scan_dir)
        categories = _categorize(path.stem) or _categorize(str(relative.parent))
        records.append({
            "sfx_id": "SFX-" + re.sub(r"[^A-Za-z0-9]+", "-", path.stem).strip("-")[:60],
            "file": str(path), "relative": str(relative), "bytes": path.stat().st_size,
            "categories": categories, "measured": probe,
            "license": {"status": ("cleared" if license_evidence else
                                   "attested" if license_ref else "unlicensed"),
                        "attestation": license_ref, "evidence": license_evidence,
                        "source": source},
            "no_ml_training": True,
            "usage": "sync-in-finished-video-only",
        })
    registry = {"format": "sfx-source-registry/1", "created_at": _now(), "scan_dir": str(scan_dir),
                "source": source, "license_attestation": license_ref,
                "guards": ["no-repo-redistribution", "license-attestation-required", "no-ml-training"],
                "count": len(records), "records": records}
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(registry, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {"ok": True, "registry": str(out_path), "count": len(records),
            "unlicensed": sum(1 for r in records if r["license"]["status"] == "unlicensed"),
            "attested": sum(1 for r in records if r["license"]["status"] == "attested")}


def search(registry_path: Path, *, keyword: str | None = None, category: str | None = None,
           max_duration: float | None = None, licensed_only: bool = True) -> list[dict]:
    """Round 15: licensed_only is the default — unlicensed records never show
    up unless explicitly requested. attested counts as licensed-with-warning
    (status stays visible in the record); cleared needs evidence."""
    registry = json.loads(registry_path.read_text(encoding="utf-8"))
    out: list[dict] = []
    for record in registry["records"]:
        if licensed_only and record["license"]["status"] not in ("cleared", "attested"):
            continue
        if keyword and keyword.lower() not in (record["relative"] + " " + " ".join(record["categories"])).lower():
            continue
        if category and category not in record["categories"]:
            continue
        duration = (record.get("measured") or {}).get("duration_s")
        if max_duration is not None and (duration is None or duration > max_duration):
            continue
        out.append(record)
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Sonniss/local SFX indexer with license guards")
    sub = parser.add_subparsers(dest="command", required=True)

    s = sub.add_parser("scan")
    s.add_argument("scan_dir", type=Path)
    s.add_argument("--out", type=Path, required=True)
    s.add_argument("--license-ref", default=None,
                   help="license attestation reference, e.g. REF-SONNISS-001 — alone it only marks records attested")
    s.add_argument("--license-evidence", default=None,
                   help="license evidence pin/path/URL/hash — required for cleared status")
    s.add_argument("--source", default="sonniss-gamedevbundle")

    q = sub.add_parser("search")
    q.add_argument("registry", type=Path)
    q.add_argument("--keyword", default=None)
    q.add_argument("--category", default=None)
    q.add_argument("--max-duration", type=float, default=None)
    q.add_argument("--licensed-only", action=argparse.BooleanOptionalAction, default=True,
                   help="default on (round 15); --no-licensed-only shows unlicensed records too")

    args = parser.parse_args(argv)
    if args.command == "scan":
        result = scan(args.scan_dir, args.out, license_ref=args.license_ref, source=args.source,
                      license_evidence=args.license_evidence)
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        found = search(args.registry, keyword=args.keyword, category=args.category,
                       max_duration=args.max_duration, licensed_only=args.licensed_only)
        print(json.dumps({"count": len(found),
                          "records": [{**{k: r[k] for k in ("sfx_id", "relative", "categories")},
                                   "license_status": r["license"]["status"]} for r in found]},
                         ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
