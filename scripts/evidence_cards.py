"""W5: evidence-card registry validation.

Cards live in references/evidence-cards/*.json (DES-28 D6). Every rule grounded in
collected corpus must cite cards via used_by_rules; cards with empty used_by_rules
are admitted-but-unused and reported as warnings, never errors (corpus arrives
before rules do).
"""
import argparse
import json
import sys
from pathlib import Path

REQUIRED = ["evidence_id", "source", "collected_at", "claim", "applies_to", "confidence", "rights", "used_by_rules"]
CONFIDENCE = {"primary", "secondary", "anecdotal"}
RIGHTS = {"analysis_only", "ideas_only", "quotable"}


def card_dir(root: Path) -> Path:
    return root / "references" / "evidence-cards"


def load_cards(root: Path) -> list[dict]:
    out = []
    for path in sorted(card_dir(root).glob("*.json")):
        out.append(json.loads(path.read_text(encoding="utf-8")))
    return out


def validate(root: Path) -> dict:
    errors, warnings = [], []
    seen: set[str] = set()
    if not card_dir(root).is_dir():
        return {"errors": ["references/evidence-cards/ missing"], "warnings": [], "cards": 0}
    for card in load_cards(root):
        cid = card.get("evidence_id", "?")
        for key in REQUIRED:
            if key not in card:
                errors.append(f"{cid}: missing '{key}'")
        if cid in seen:
            errors.append(f"{cid}: duplicate id")
        seen.add(cid)
        if card.get("confidence") not in CONFIDENCE:
            errors.append(f"{cid}: confidence must be one of {sorted(CONFIDENCE)}")
        if card.get("rights") not in RIGHTS:
            errors.append(f"{cid}: rights must be one of {sorted(RIGHTS)}")
        if not isinstance(card.get("applies_to"), list) or not card.get("applies_to"):
            errors.append(f"{cid}: applies_to must be a non-empty list")
        observation = card.get("observation")
        if observation is not None:
            if not isinstance(observation, dict):
                errors.append(f"{cid}: observation must be an object")
            else:
                metrics = observation.get("metrics", {})
                if not isinstance(metrics, dict):
                    errors.append(f"{cid}: observation.metrics must be an object")
                else:
                    for key, value in metrics.items():
                        if not isinstance(value, (int, float)) or isinstance(value, bool):
                            errors.append(f"{cid}: observation.metrics.{key} must be numeric")
                for list_key in ("observed_structure", "limitations"):
                    values = observation.get(list_key, [])
                    if not isinstance(values, list) or any(not isinstance(v, str) or not v.strip() for v in values):
                        errors.append(f"{cid}: observation.{list_key} must be a list of non-empty strings")
        if not card.get("used_by_rules"):
            warnings.append(f"{cid}: admitted but unused by any rule")
    return {"errors": errors, "warnings": warnings, "cards": len(seen)}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args(argv)
    report = validate(args.root.resolve())
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 1 if report["errors"] else 0


if __name__ == "__main__":
    sys.exit(main())
