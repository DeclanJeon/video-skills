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
