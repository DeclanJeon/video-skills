"""W6: every route id used in consumer scripts must exist in references/route-registry.json."""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONSUMERS = [
    "video-preproduction-skills/scripts/genre_profile.py",
    "video-preproduction-skills/scripts/cp2/stage_gate.py",
    "video-preproduction-skills/scripts/suggest_cards.py",
    "video-preproduction-skills/scripts/genre_dir.py",
]


def registry_ids() -> set[str]:
    data = json.loads((ROOT / "references/route-registry.json").read_text(encoding="utf-8"))
    return set(data["routes"])


def test_all_consumer_routes_registered():
    ids = registry_ids()
    missing: dict[str, set[str]] = {}
    for rel in CONSUMERS:
        text = (ROOT / rel).read_text(encoding="utf-8")
        found = set(re.findall(r'"?(R-[A-Z0-9-]{2,})"?', text))
        unknown = found - ids
        if unknown:
            missing[rel] = unknown
    assert not missing, f"routes used but not in registry: {missing}"


def test_registry_shape():
    data = json.loads((ROOT / "references/route-registry.json").read_text(encoding="utf-8"))
    for rid, entry in data["routes"].items():
        assert rid.startswith("R-") and entry.get("label"), rid
        doc = entry.get("contract_doc")
        if doc:
            assert (ROOT / "video-preproduction-skills" / doc).is_file(), f"{rid}: missing {doc}"


def test_core_routes_present():
    for rid in ("R-LIVE", "R-CODE-MOTION", "R-REMIX-SHORTS", "R-WEBTOON-SHORTS"):
        assert rid in registry_ids()


def test_route_contract_is_derived_from_registry():
    # Single canon: genre_profile.ROUTE_CONTRACT must be exactly the registry's contract entries.
    import sys
    sys.path.insert(0, str(ROOT / "video-preproduction-skills/scripts"))
    import genre_profile  # noqa: PLC0415

    data = json.loads((ROOT / "references/route-registry.json").read_text(encoding="utf-8"))["routes"]
    expected = {rid: (e["contract_doc"], e["status"]) for rid, e in data.items() if e.get("contract_doc")}
    assert genre_profile.ROUTE_CONTRACT == expected


def test_contract_routes_declare_a_valid_status():
    data = json.loads((ROOT / "references/route-registry.json").read_text(encoding="utf-8"))["routes"]
    for rid, entry in data.items():
        if entry.get("contract_doc"):
            assert entry.get("status") in ("implemented", "draft"), f"{rid}: contract without valid status"
        else:
            assert "status" not in entry, f"{rid}: status without contract_doc"
