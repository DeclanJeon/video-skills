import csv, datetime, hashlib, pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from check_source_registry import check, COLS

def test_registry_valid():
    errs, _ = check(ROOT / "media-source-registry.csv")
    assert errs == []

def test_registry_covers_legacy_and_categories():
    rows = list(csv.DictReader(open(ROOT / "media-source-registry.csv", encoding="utf-8")))
    legacy = {r["catalog_no_legacy"] for r in rows if r["catalog_no_legacy"]}
    assert legacy == {str(i) for i in range(1, 51)}
    cats = {c for r in rows for c in r["category"].split(";")}
    assert {"BGM", "OST", "SFX", "AMB", "VOC", "VFX"} <= cats

def test_checker_rejects_unread_verified(tmp_path):
    p = tmp_path / "r.csv"
    row = {c: "" for c in COLS}
    row.update(source_id="SRC-001", name="x", url="https://x.test", category="SFX", origin_type="community_cc", license_model="unknown", commercial_use="unverified", attribution="unverified", monetization_contentid_risk="unknown", redistribution_in_project="unknown", access_method="manual", login_required="n", terms_status="verified")
    with open(p, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLS); w.writeheader(); w.writerow(row)
    errs, _ = check(p)
    assert any("verified" in e for e in errs)

def test_stale_detected(tmp_path):
    rows = list(csv.DictReader(open(ROOT / "media-source-registry.csv", encoding="utf-8")))
    _, stale = check(ROOT / "media-source-registry.csv", today=datetime.date(2027, 6, 1))
    assert stale and all(r["terms_status"] in ("verified","partial") for r in rows if r["source_id"] in stale)
