"""Cut-to-cut state continuity lint (enhancement W4).

Reads optional per-cut state declarations from `<project>/04_board/cut-state.json`:

```json
{
  "S01-C01": {
    "cast_count_expected": 4,
    "characters_visible": ["hero", "bandit_a", "bandit_b", "bandit_c"],
    "props": {"bow": "held_left_hand", "bag": "worn"},
    "landmarks": ["giant_oak"],
    "actions": ["hero drops bag"],
    "scene": "forest_path"
  }
}
```

All fields optional — the lint only checks what is declared, so adoption is
incremental and no new required CSV columns appear (DES-10 constraint). Findings
use the rlm_* QA codes registered in qa/gates.toml.
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

CODES = {
    "actor_count": "rlm_actor_count_mismatch",
    "prop": "rlm_prop_state_break",
    "wardrobe": "rlm_wardrobe_drift",
    "landmark": "rlm_landmark_miss",
    "position": "rlm_position_jump",
}

_DROP_WORDS = ("drop", "discard", "throw", "leave", "lose", "hands over", "gives")
_PICKUP_WORDS = ("pick", "grab", "take", "retrieve", "recover")
_EXIT_WORDS = ("exit", "leave", "fall", "down", "collapse", "flee", "run off", "die", "killed")
_WARDROBE_WORDS = ("change", "wear", "put on", "take off", "dress", "undress", "coat", "jacket", "costume", "outfit", "swap")
_MOVE_WORDS = ("move", "walk", "run", "step", "sit", "stand", "cross", "turn", "enter", "exit", "approach", "retreat")


def load_state(project: Path | str) -> dict:
    path = Path(project) / "04_board" / "cut-state.json"
    if not path.is_file():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def cut_order(project: Path | str) -> list[str]:
    path = Path(project) / "04_board" / "index.csv"
    if not path.is_file():
        return []
    with path.open(encoding="utf-8-sig") as handle:
        rows = list(csv.DictReader(handle))
    key = next((cand for cand in ("cut", "cut_id", "id") if rows and cand in rows[0]), None)
    if key is None:
        return []
    return [r[key] for r in rows if r.get(key)]


def _actions_text(entry: dict) -> str:
    return " ".join(str(a).lower() for a in entry.get("actions") or [])


def lint(project: Path | str) -> list[dict]:
    """Compare each declared cut against its predecessor in storyboard order."""
    state = load_state(project)
    if not state:
        return []
    order = cut_order(project) or sorted(state)
    findings: list[dict] = []
    prev_id, prev = None, None
    for cid in order:
        cur = state.get(cid)
        if cur is None:
            continue
        if prev is not None:
            findings.extend(_compare(prev_id, prev, cid, cur))
        prev_id, prev = cid, cur
    return findings


def _compare(prev_id: str, prev: dict, cid: str, cur: dict) -> list[dict]:
    out: list[dict] = []
    actions = _actions_text(cur)
    same_scene = cur.get("scene") is None or prev.get("scene") is None or cur.get("scene") == prev.get("scene")

    # cast count continuity: a drop needs an exit/fall action in this cut
    pc, cc = prev.get("cast_count_expected"), cur.get("cast_count_expected")
    if isinstance(pc, int) and isinstance(cc, int) and cc < pc and same_scene:
        if not any(w in actions for w in _EXIT_WORDS):
            out.append({"code": CODES["actor_count"], "cut": cid,
                        "msg": f"cast drops {pc}->{cc} from {prev_id} with no exit/fall action"})

    # prop state continuity: disappearance needs a drop action, reappearance a pickup
    pprops, cprops = prev.get("props") or {}, cur.get("props") or {}
    for prop, pstate in pprops.items():
        if prop not in cprops and same_scene:
            if not any(w in actions for w in _DROP_WORDS) or prop.lower() not in actions:
                out.append({"code": CODES["prop"], "cut": cid,
                            "msg": f"prop '{prop}' ({pstate}) vanishes after {prev_id} with no causal action"})
    for prop in cprops:
        if prop not in pprops and prev.get("props") is not None and same_scene:
            if not any(w in actions for w in _PICKUP_WORDS) or prop.lower() not in actions:
                out.append({"code": CODES["prop"], "cut": cid,
                            "msg": f"prop '{prop}' appears at {cid} without pickup/carry-over from {prev_id}"})

    # landmark persistence inside the same scene
    for lm in prev.get("landmarks") or []:
        if same_scene and cur.get("landmarks") is not None and lm not in (cur.get("landmarks") or []):
            out.append({"code": CODES["landmark"], "cut": cid,
                        "msg": f"landmark '{lm}' required since {prev_id} missing in same scene"})

    # wardrobe drift inside the same scene
    pw, cw = prev.get("wardrobe"), cur.get("wardrobe")
    if same_scene and pw is not None and cw is not None and pw != cw:
        if not any(w in actions for w in _WARDROBE_WORDS):
            out.append({"code": CODES["wardrobe"], "cut": cid,
                        "msg": f"wardrobe changed {pw!r}->{cw!r} from {prev_id} in same scene with no causal action"})

    # spatial position jump inside the same scene
    ppos, cpos = prev.get("position"), cur.get("position")
    if same_scene and ppos is not None and cpos is not None and ppos != cpos:
        if not any(w in actions for w in _MOVE_WORDS):
            out.append({"code": CODES["position"], "cut": cid,
                        "msg": f"position jumped {ppos!r}->{cpos!r} from {prev_id} in same scene with no movement action"})
    return out


def main(argv: list[str] | None = None) -> int:
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path)
    args = parser.parse_args(argv)
    findings = lint(args.project)
    print(json.dumps({"findings": findings, "count": len(findings)}, indent=2, ensure_ascii=False))
    return 1 if findings else 0


if __name__ == "__main__":
    raise SystemExit(main())
