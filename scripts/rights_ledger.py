#!/usr/bin/env python3
"""Project rights ledger validator (round 15: reference intake & rights ledger).

One ledger for every asset kind (audio/video/image/font/3d/generated/reference/
identity/voice), superseding the audio-only source manifest as the rights canon.
The media-source registry stays a site-level survey; a ledger row pins the
per-asset facts and links back with ``source_id`` (registry FK) or a free
``origin`` (own recording, client supply, generated output, ...).

Warning mode by default (rounds 1-2 precedent): findings are printed and the
exit code stays 0, so legacy projects without a ledger are never retro-blocked.
Only ``--delivery-gate`` (right before delivery/publish) turns
unverified/blocked/expired/NC-on-monetized/consent-missing rows into a
non-zero exit; ``--strict`` additionally fails on structural errors.

Ledger format: CSV (see rights-ledger-template.csv) or JSON
(``{"entries": [...]}`` or a bare list). Consent originals stay project-local
and out of git; the ledger records only status + evidence pin/hash.
"""
from __future__ import annotations

import argparse
import csv
import datetime
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REGISTRY = ROOT / "media-source-registry.csv"

COLS = ("asset_id asset_kind source_id origin intended_use license license_evidence "
        "attribution_text attribution_placement consent_status consent_evidence "
        "expiry territory status notes").split()
ASSET_KINDS = {"audio", "video", "image", "font", "3d", "generated", "reference",
               "identity", "voice", "other"}
INTENDED_USES = {"personal", "monetized", "ad", "client_delivery", "internal"}
COMMERCIAL_USES = {"monetized", "ad", "client_delivery"}
LICENSES = {"CC0", "PD", "CC-BY", "CC-BY-SA", "CC-BY-NC", "CC-BY-NC-SA", "CC-other",
            "GPL", "site_license", "per_item", "own_work", "client_supplied",
            "generated_output", "unknown"}
NC_LICENSES = {"CC-BY-NC", "CC-BY-NC-SA"}
STATUSES = {"cleared", "conditional", "unverified", "blocked"}
CONSENT_STATUSES = {"n/a", "granted", "unverified", "denied"}
CONSENT_KINDS = {"identity", "voice"}
ATTRIBUTION_PLACEMENTS = {"description", "on_screen", "credits", "metadata", "none", ""}


def registry_ids(path: Path = REGISTRY) -> set[str]:
    try:
        with open(path, encoding="utf-8") as f:
            return {r["source_id"] for r in csv.DictReader(f)}
    except OSError:
        return set()


def load_entries(path: Path) -> list[dict]:
    if path.suffix.lower() == ".json":
        data = json.loads(path.read_text(encoding="utf-8"))
        entries = data.get("entries") if isinstance(data, dict) else data
        if not isinstance(entries, list):
            raise ValueError("JSON ledger needs an 'entries' list")
        return [{k: ("" if v is None else str(v)) for k, v in e.items()} for e in entries]
    with open(path, newline="", encoding="utf-8") as f:
        rd = csv.DictReader(f)
        missing = [c for c in COLS if c not in (rd.fieldnames or [])]
        if missing:
            raise ValueError(f"ledger header missing columns: {missing}")
        return [{c: (r.get(c) or "").strip() for c in COLS} for r in rd]


def validate(entries: list[dict], *, today: datetime.date | None = None,
             known_source_ids: set[str] | None = None) -> list[dict]:
    """Findings: {severity: error|warning|delivery_block, asset_id, message}.

    error = structural (bad vocab/date/duplicate/unknown FK).
    warning = honest-but-incomplete record (unverified, missing evidence...).
    delivery_block = must surface right before delivery/publish.
    """
    today = today or datetime.date.today()
    known = registry_ids() if known_source_ids is None else known_source_ids
    out: list[dict] = []

    def add(sev: str, asset: str, msg: str) -> None:
        out.append({"severity": sev, "asset_id": asset, "message": msg})

    seen: set[str] = set()
    for i, e in enumerate(entries):
        asset = e.get("asset_id", "").strip() or f"row{i + 1}"
        if not e.get("asset_id", "").strip():
            add("error", asset, "asset_id is empty")
        elif asset in seen:
            add("error", asset, "duplicate asset_id")
        seen.add(asset)

        kind = e.get("asset_kind", "")
        if kind not in ASSET_KINDS:
            add("error", asset, f"asset_kind={kind!r} not in {sorted(ASSET_KINDS)}")
        status = e.get("status", "")
        if status not in STATUSES:
            add("error", asset, f"status={status!r} not in {sorted(STATUSES)}")
        license_ = e.get("license", "")
        if license_ not in LICENSES:
            add("error", asset, f"license={license_!r} not in vocabulary (keep the raw terms in license_evidence)")
        uses = {u.strip() for u in e.get("intended_use", "").split(";") if u.strip()}
        if not uses:
            add("warning", asset, "intended_use empty: rights cannot be judged against a use profile")
        for u in uses - INTENDED_USES:
            add("error", asset, f"intended_use {u!r} not in {sorted(INTENDED_USES)}")
        consent = e.get("consent_status", "") or "n/a"
        if consent not in CONSENT_STATUSES:
            add("error", asset, f"consent_status={consent!r} not in {sorted(CONSENT_STATUSES)}")
        placement = e.get("attribution_placement", "")
        if placement not in ATTRIBUTION_PLACEMENTS:
            add("error", asset, f"attribution_placement={placement!r} not in {sorted(ATTRIBUTION_PLACEMENTS - {''})}")

        source_id = e.get("source_id", "").strip()
        if source_id:
            if not re.fullmatch(r"SRC-\d{3}", source_id):
                add("error", asset, f"source_id={source_id!r} is not SRC-NNN")
            elif known and source_id not in known:
                add("error", asset, f"source_id {source_id} not in media-source-registry (FK)")
        elif not e.get("origin", "").strip():
            add("warning", asset, "neither source_id (registry FK) nor origin recorded: provenance untraceable")

        commercial = bool(uses & COMMERCIAL_USES)
        if status == "blocked":
            add("delivery_block", asset, "status=blocked: do not deliver/publish with this asset")
        elif status == "unverified":
            add("delivery_block", asset, "status=unverified: terms not confirmed (honest label; confirm before delivery/publish)")
        if license_ in NC_LICENSES and commercial:
            add("delivery_block", asset, f"{license_} (non-commercial) with intended_use {sorted(uses & COMMERCIAL_USES)}")
        if license_ == "unknown" and status == "cleared":
            add("error", asset, "status=cleared but license=unknown: unverified terms must not be recorded as cleared")
        if status in ("cleared", "conditional") and not e.get("license_evidence", "").strip():
            add("warning", asset, f"status={status} without license_evidence pin (terms text/URL/hash)")
        if license_.startswith("CC-BY") and license_ != "CC0" and not e.get("attribution_text", "").strip():
            add("warning", asset, f"{license_} needs attribution_text (exact credit wording)")
        if e.get("attribution_text", "").strip() and placement in ("", "none"):
            add("warning", asset, "attribution_text present but attribution_placement unset/none")

        if kind in CONSENT_KINDS and consent != "granted":
            add("delivery_block", asset,
                f"{kind} asset without granted consent (consent_status={consent}): confirm consent before use")
        if consent == "denied":
            add("delivery_block", asset, "consent denied")
        if consent == "granted" and not e.get("consent_evidence", "").strip():
            add("warning", asset, "consent granted but no consent_evidence pin/hash (original stays project-local, out of git)")

        expiry = e.get("expiry", "").strip()
        if expiry:
            try:
                d = datetime.date.fromisoformat(expiry)
            except ValueError:
                add("error", asset, f"expiry {expiry!r} is not an ISO date")
            else:
                if d < today:
                    add("delivery_block", asset, f"license expired {expiry} (today {today})")
                elif (d - today).days <= 30:
                    add("warning", asset, f"license expiry {expiry} within 30 days")
    return out


def summarize(findings: list[dict], entries: list[dict]) -> dict:
    return {
        "entries": len(entries),
        "errors": sum(1 for f in findings if f["severity"] == "error"),
        "warnings": sum(1 for f in findings if f["severity"] == "warning"),
        "delivery_blocks": sum(1 for f in findings if f["severity"] == "delivery_block"),
        "unverified": sum(1 for e in entries if e.get("status") == "unverified"),
        "attribution_required": [e["asset_id"] for e in entries
                                 if e.get("attribution_text", "").strip()],
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Validate a project rights ledger (warning mode by default)")
    ap.add_argument("ledger", type=Path)
    ap.add_argument("--strict", action="store_true", help="exit 1 on structural errors too")
    ap.add_argument("--delivery-gate", action="store_true",
                    help="exit 1 when unverified/blocked/expired/NC-commercial/consent-missing rows exist")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--today", help="ISO date override (tests/re-checks)")
    args = ap.parse_args(argv)
    if not args.ledger.is_file():
        # Legacy project without a ledger: warning only, never retro-forced.
        print(f"warning: rights ledger not found: {args.ledger} (legacy project: not retro-forced; "
              "create one from rights-ledger-template.csv before delivery)")
        return 1 if args.delivery_gate else 0
    try:
        entries = load_entries(args.ledger)
    except (OSError, ValueError) as exc:
        print(f"error: cannot read ledger: {exc}", file=sys.stderr)
        return 2
    today = datetime.date.fromisoformat(args.today) if args.today else None
    findings = validate(entries, today=today)
    summary = summarize(findings, entries)
    if args.json:
        print(json.dumps({"summary": summary, "findings": findings}, ensure_ascii=False, indent=1))
    else:
        for f in findings:
            print(f"{f['severity']} {f['asset_id']}: {f['message']}")
        print(f"rights-ledger: {summary['entries']} entries, {summary['errors']} error(s), "
              f"{summary['warnings']} warning(s), {summary['delivery_blocks']} delivery-block candidate(s)"
              + ("" if (args.strict or args.delivery_gate) else " (warning mode: exit 0)"))
    if args.delivery_gate and (summary["delivery_blocks"] or summary["errors"]):
        return 1
    if args.strict and summary["errors"]:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
