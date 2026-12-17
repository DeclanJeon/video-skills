#!/usr/bin/env python3
"""Validate media-source-registry.csv and select sources from it.

Round 15: `stale` is a DERIVED state (terms_checked_at + 180 days), never a
stored terms_status — storing it is an error, and verified rows older than
180 days surface as stale warnings instead of staying silent forever.
Future check dates and empty names are errors.

Selection API (so hosts stop eyeballing the list):
  check_source_registry.py --category SFX --monetized [--json]
Monetized selection excludes NC / commercial_use=no|unverified|per_item /
terms_status!=verified (unverified, partial, closed, conflict) / stale rows,
and marks attribution_required per row. Exit 1 on registry errors; stale
alone is a warning (exit 0), `--stale` lists the stale rows.
"""
import argparse, csv, re, sys, datetime, json, pathlib
ROOT = pathlib.Path(__file__).resolve().parent.parent
COLS = "source_id catalog_no_legacy name url terms_url category origin_type license_model commercial_use attribution monetization_contentid_risk redistribution_in_project access_method login_required genre_mood_tags strengths watchouts terms_checked_at terms_status notes".split()
STALE_DAYS = 180
V = dict(
 category={"BGM","OST","SFX","AMB","VOC","VFX","PLATE","3D","TEXTURE","FONT","IMAGE","VIDEO"},
 origin_type={"commercial_free","public_domain_archive","research_lab","gov_institution","open_source_project","community_cc","game_asset_pack"},
 license_model={"CC0","PD","CC-BY","CC-BY-SA","CC-BY-NC","CC-other","GPL","site_license","per_item","unknown"},
 commercial_use={"yes","conditional","no","per_item","n/a","unverified"},
 attribution={"none","required","conditional","per_item","unverified"},
 monetization_contentid_risk={"low","medium","high","unknown"},
 redistribution_in_project={"ok","restricted","unknown"},
 access_method={"manual","api","bulk_archive","git"},
 login_required={"y","n"},
 # "stale" deliberately absent: it is derived from terms_checked_at + 180d.
 terms_status={"verified","partial","closed","unverified","conflict"},
)

def derived_status(row, today=None):
    """terms_status with staleness derived: verified/partial checked >180d ago -> 'stale'."""
    today = today or datetime.date.today()
    status = row.get("terms_status", "")
    if status in ("verified", "partial") and row.get("terms_checked_at"):
        try:
            d = datetime.date.fromisoformat(row["terms_checked_at"])
        except ValueError:
            return status
        if (today - d).days > STALE_DAYS:
            return "stale"
    return status

def check(path, today=None):
    today = today or datetime.date.today()
    errs, stale = [], []
    rd = csv.DictReader(open(path, encoding="utf-8"))
    if rd.fieldnames != COLS: return [f"header mismatch: {rd.fieldnames}"], []
    seen = set()
    for i, r in enumerate(rd, 2):
        p = f"row {i} {r['source_id']}"
        if not re.fullmatch(r"SRC-\d{3}", r["source_id"]) or r["source_id"] in seen: errs.append(f"{p}: bad/duplicate source_id")
        seen.add(r["source_id"])
        if not (r["name"] or "").strip(): errs.append(f"{p}: empty name")
        if r["terms_status"] == "stale":
            errs.append(f"{p}: terms_status=stale must not be stored; stale is derived from terms_checked_at+{STALE_DAYS}d (record verified/partial/unverified)")
        for c in ("url",) + (("terms_url",) if r["terms_status"] in ("verified", "partial") else ()):
            if not re.match(r"https?://\S+$", r[c]): errs.append(f"{p}: bad {c}")
        if r["terms_url"] and not re.match(r"https?://\S+$", r["terms_url"]): errs.append(f"{p}: bad terms_url")
        for c, allowed in V.items():
            if c == "terms_status" and r[c] == "stale": continue  # reported above, once
            vals = r[c].split(";") if c == "category" else [r[c]]
            for v in vals:
                if v not in allowed: errs.append(f"{p}: {c}={v!r} not in vocab")
        if r["terms_status"] in ("verified", "partial"):
            if not r["terms_checked_at"]: errs.append(f"{p}: {r['terms_status']} without terms_checked_at")
            need = ("license_model", "commercial_use", "attribution") if r["terms_status"] == "verified" else ("license_model", "commercial_use")
            for c in need:
                if r[c] in ("unknown", "unverified"): errs.append(f"{p}: {r['terms_status']} but {c}={r[c]}")
        elif r["terms_status"] == "closed":
            if "CLOSED" not in r["watchouts"]: errs.append(f"{p}: closed without CLOSED watchout")
        elif r["terms_status"] in ("unverified", "conflict"):
            for c, bad in (("commercial_use", "unverified"), ("attribution", "unverified"), ("license_model", "unknown")):
                if r[c] != bad: errs.append(f"{p}: {r['terms_status']} row asserts {c}={r[c]}")
        if r["terms_checked_at"]:
            try:
                d = datetime.date.fromisoformat(r["terms_checked_at"])
                if d > today: errs.append(f"{p}: terms_checked_at {r['terms_checked_at']} is in the future (today {today})")
                elif derived_status(r, today) == "stale": stale.append(r["source_id"])
            except ValueError: errs.append(f"{p}: bad date")
        if "CC-BY-NC" == r["license_model"] and "NC" not in r["watchouts"]: errs.append(f"{p}: NC without watchout")
    return errs, stale

def load_rows(path=None):
    with open(path or ROOT / "media-source-registry.csv", encoding="utf-8") as f:
        return list(csv.DictReader(f))

def select_sources(rows, *, category=None, monetized=False, today=None):
    """Candidate sources for a use profile. Each row gains derived_status +
    attribution_required. Monetized excludes NC/no/unverified/closed/stale."""
    today = today or datetime.date.today()
    out = []
    for r in rows:
        if category and category not in r["category"].split(";"):
            continue
        derived = derived_status(r, today)
        if monetized:
            if derived != "verified": continue  # unverified/partial/closed/conflict/stale
            if r["license_model"] in ("CC-BY-NC", "unknown"): continue
            if r["commercial_use"] not in ("yes", "conditional"): continue  # no/unverified/per_item/n/a
            if r["attribution"] == "unverified": continue
        out.append({**r, "derived_status": derived,
                    "attribution_required": r["attribution"] in ("required", "conditional", "per_item")})
    return out

def main(argv=None):
    ap = argparse.ArgumentParser(description="Validate / select from media-source-registry.csv")
    ap.add_argument("--stale", action="store_true", help="list derived-stale rows (warning, exit 0)")
    ap.add_argument("--category", help="selection: only this category (e.g. SFX, BGM, FONT)")
    ap.add_argument("--monetized", action="store_true",
                    help="selection: monetized-safe only (excludes NC/no/unverified/closed/stale)")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--today", help="ISO date override (tests/re-checks)")
    args = ap.parse_args(argv)
    today = datetime.date.fromisoformat(args.today) if args.today else None
    errs, stale = check(ROOT / "media-source-registry.csv", today=today)
    for e in errs: print("ERROR", e)
    if args.category or args.monetized:
        picked = select_sources(load_rows(), category=args.category,
                                monetized=args.monetized, today=today)
        if args.json:
            print(json.dumps([{k: r[k] for k in ("source_id", "name", "url", "category",
                                "license_model", "commercial_use", "attribution",
                                "attribution_required", "derived_status", "terms_checked_at")}
                              for r in picked], ensure_ascii=False, indent=1))
        else:
            for r in picked:
                print(f"{r['source_id']} {r['name']} [{r['category']}] license={r['license_model']} "
                      f"commercial={r['commercial_use']} attribution={'REQUIRED' if r['attribution_required'] else 'none'} "
                      f"status={r['derived_status']}")
            print(f"{len(picked)} candidate(s)")
    if stale:
        print(f"WARNING stale (derived, checked >{STALE_DAYS}d ago; re-check before use): {stale}")
    if args.stale and not stale: print("stale: []")
    print(f"{len(errs)} error(s)")
    return 1 if errs else 0

if __name__ == "__main__":
    sys.exit(main())
