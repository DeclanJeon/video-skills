#!/usr/bin/env python3
"""Validate media-source-registry.csv. Exit 1 on errors. --stale lists stale rows."""
import csv, re, sys, datetime, pathlib
ROOT = pathlib.Path(__file__).resolve().parent.parent
COLS = "source_id catalog_no_legacy name url terms_url category origin_type license_model commercial_use attribution monetization_contentid_risk redistribution_in_project access_method login_required genre_mood_tags strengths watchouts terms_checked_at terms_status notes".split()
V = dict(
 category={"BGM","OST","SFX","AMB","VOC","VFX","PLATE","3D","TEXTURE"},
 origin_type={"commercial_free","public_domain_archive","research_lab","gov_institution","open_source_project","community_cc","game_asset_pack"},
 license_model={"CC0","PD","CC-BY","CC-BY-SA","CC-BY-NC","CC-other","GPL","site_license","per_item","unknown"},
 commercial_use={"yes","conditional","no","per_item","n/a","unverified"},
 attribution={"none","required","conditional","per_item","unverified"},
 monetization_contentid_risk={"low","medium","high","unknown"},
 redistribution_in_project={"ok","restricted","unknown"},
 access_method={"manual","api","bulk_archive","git"},
 login_required={"y","n"},
 terms_status={"verified","partial","closed","stale","unverified","conflict"},
)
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
        for c in ("url",) + (("terms_url",) if r["terms_status"] in ("verified", "partial") else ()):
            if not re.match(r"https?://\S+$", r[c]): errs.append(f"{p}: bad {c}")
        if r["terms_url"] and not re.match(r"https?://\S+$", r["terms_url"]): errs.append(f"{p}: bad terms_url")
        for c, allowed in V.items():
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
        else:
            for c, bad in (("commercial_use", "unverified"), ("attribution", "unverified"), ("license_model", "unknown")):
                if r[c] != bad: errs.append(f"{p}: {r['terms_status']} row asserts {c}={r[c]}")
        if r["terms_checked_at"]:
            try:
                d = datetime.date.fromisoformat(r["terms_checked_at"])
                if (today - d).days > 180 and r["terms_status"] in ("verified", "partial"): stale.append(r["source_id"])
            except ValueError: errs.append(f"{p}: bad date")
        if "CC-BY-NC" == r["license_model"] and "NC" not in r["watchouts"]: errs.append(f"{p}: NC without watchout")
    return errs, stale
if __name__ == "__main__":
    errs, stale = check(ROOT / "media-source-registry.csv")
    for e in errs: print("ERROR", e)
    if "--stale" in sys.argv: print("stale:", stale)
    print(f"{len(errs)} error(s)")
    sys.exit(1 if errs else 0)
