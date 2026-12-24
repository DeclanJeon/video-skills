#!/usr/bin/env python3
"""DES-92: turn action technique cards into video prompts plus an edit trim list, and record results."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import yaml

CARDS = Path(__file__).resolve().parents[1] / "video-prompt-engineer/references/action-technique-cards.yaml"
ROLES = ("approach", "windup", "contact", "reaction", "clash", "aftermath")
STATUSES = ("untested", "works", "partial", "fails")
# Naming a move without the body change tends to render as a held pose.
VAGUE = re.compile(r"full[- ]power|epic|god[- ]tier|amazing|powerful (punch|kick|blow)|전력|신연출|神演出|임팩트 있게", re.I)


class CardError(ValueError):
    def __init__(self, code: str, message: str):
        super().__init__(f"{code}: {message}")
        self.code = code


def load_cards(path: Path = CARDS) -> dict[str, dict]:
    return {c["id"]: c for c in yaml.safe_load(path.read_text(encoding="utf-8"))["cards"]}


def load_results(path: Path | None) -> dict:
    return json.loads(path.read_text(encoding="utf-8")) if path and path.is_file() else {}


def record(path: Path, card: str, model: str, status: str, evidence: str) -> None:
    if card not in load_cards():
        raise CardError("AC01", f"unknown card {card}")
    if status not in STATUSES or not evidence.strip():
        raise CardError("AC05", "status must be one of %s and evidence is required" % (STATUSES,))
    data = load_results(path)
    data.setdefault(card, {})[model] = {"status": status, "evidence": evidence}
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")


def _fill(text: str, chars: dict[str, str]) -> str:
    def sub(m):
        if m.group(1) not in chars:
            raise CardError("AC02", f"no character for placeholder {{{m.group(1)}}}")
        return chars[m.group(1)]
    return re.sub(r"\{(\w+)\}", sub, text)


def _render(group: list[tuple[dict, str]], spec: dict) -> dict:
    chars, lines, edit, t = spec["characters"], [], [], 0.0
    for card, note in group:
        for shot in card["shots"]:
            steps = ", then ".join(_fill(s, chars) for s in shot["steps"])
            lines.append(f"{t:.1f}-{t + shot['gen_s']:.1f}s: {shot['size']} shot. Camera: {_fill(shot['camera'], chars)}. {steps}.")
            edit.append({"card": card["id"], "in_s": round(t, 2), "keep_s": shot["edit_s"]})
            t += shot["gen_s"]
        if note:
            lines.append(_fill(note, chars))
    head = [f"{chars['A']} stays on the left and moves toward the right; {chars['B']} stays on the right. Keep this screen direction in every shot."]
    head += [_fill(s, chars) for s in spec.get("state", [])]
    tail = "Every body keeps moving through each time block, no frozen poses. Sound effects only, no music, no speech, no on-screen text, no blood."
    return {"cards": [c["id"] for c, _ in group], "seconds": round(t, 2), "prompt": "\n".join(head + lines + [tail]), "edit": edit}


def compile_spec(spec: dict, results: dict, cards: dict[str, dict] | None = None) -> dict:
    cards = cards or load_cards()
    chars = spec.get("characters", {})
    if not {"A", "B"} <= set(chars):
        raise CardError("AC02", "characters A and B are required")
    model, limit = spec.get("model", ""), float(spec.get("max_clip_s", 10))
    groups: list[list[tuple[dict, str]]] = []
    used, open_group = 0.0, False
    for beat in spec["beats"]:
        card = cards.get(beat["card"])
        if card is None:
            raise CardError("AC01", f"unknown card {beat['card']}")
        if results.get(card["id"], {}).get(model, {}).get("status") == "fails":
            raise CardError("AC04", f"{card['id']} is recorded as failing on {model}")
        note = beat.get("note", "")
        if note and VAGUE.search(note):
            raise CardError("AC03", f"note names the effect, not the body change: {note}")
        length = sum(s["gen_s"] for s in card["shots"])
        if length > limit:
            raise CardError("AC06", f"{card['id']} needs {length}s, over the {limit}s clip limit")
        alone = card["mode"] == "cut_edit"
        if alone or not open_group or used + length > limit:
            groups.append([])
            used = 0.0
        groups[-1].append((card, note))
        used += length
        open_group = not alone
    return {"model": model, "generations": len(groups), "clips": [_render(g, spec) for g in groups]}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list")
    c = sub.add_parser("compile")
    c.add_argument("spec", type=Path)
    c.add_argument("--results", type=Path)
    c.add_argument("--out", type=Path)
    r = sub.add_parser("record")
    for name in ("results", "card", "model", "status", "evidence"):
        r.add_argument(f"--{name}", required=True)
    a = ap.parse_args(argv)
    try:
        if a.cmd == "list":
            for card in load_cards().values():
                print(f"{card['id']:20} {card['role']:9} {card['mode']}")
        elif a.cmd == "record":
            record(Path(a.results), a.card, a.model, a.status, a.evidence)
        else:
            out = compile_spec(yaml.safe_load(a.spec.read_text(encoding="utf-8")), load_results(a.results))
            text = json.dumps(out, ensure_ascii=False, indent=1)
            a.out.write_text(text, encoding="utf-8") if a.out else print(text)
    except CardError as e:
        print(e, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
