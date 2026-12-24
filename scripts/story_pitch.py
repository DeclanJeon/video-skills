#!/usr/bin/env python3
"""Story pitch cards (DES-71): validate, show, record the user's choice, and summarise the confirmed story.

The agent writes 2-3 pitch cards (JSON, schema `story-pitches-v1`); this tool only validates, renders and records. Nothing here judges
quality or calls a network. A choice is `choice` (picked from the cards), `explicit` (the user wrote their own) or `delegated`
(the user said "알아서" and a default rule picked the card); `assumed` is never recorded.

  validate (--project ROOT | --file F) [--json]     PC01-PC05 findings, exit 1 on an error
  render   (--project ROOT | --file F) [--mode beginner|guided]
  select   (--project | --file) --card ID [--mix "A:first_3s,C:ending"] --source choice|delegated|explicit --raw TEXT [--rule N]
  persist  --file F --project ROOT [--force]        move the S0b file into 00_brief/ and fill direction-brief axis 4
  summary  --project ROOT [--json]                  the story card reported once the script is confirmed
"""
from __future__ import annotations

import argparse
import copy
import json
import re
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
import direction_brief as db  # noqa: E402

SCHEMA = "story-pitches-v1"
ENDING_TYPES = ("up", "down", "ironic", "open")
SOURCES = ("choice", "delegated", "explicit")
MIX_FIELDS = ("first_3s", "emotion_flow", "ending", "key_scene", "message", "central_conflict", "logline")
CARD_TEXT_FIELDS = ("id", "title", "logline", "first_3s", "key_scene", "message", "central_conflict")


def pitches_path(project: Path) -> Path:
    return Path(project) / "00_brief" / "story-pitches.json"


def load_pitches(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"cannot read story pitches {path}: {exc}") from exc
    if not isinstance(data, dict):
        raise ValueError("story pitches must be a JSON object")
    return data


def _finding(code: str, target: str, message: str, severity: str = "error") -> dict[str, str]:
    return {"code": code, "severity": severity, "target": target, "message": message}


def _norm(text: str) -> str:
    return re.sub(r"[\W_]+", "", str(text or "").lower())


def validate(data: Any) -> list[dict[str, str]]:
    if not isinstance(data, dict) or data.get("schema") != SCHEMA or not isinstance(data.get("cards"), list):
        return [_finding("PC01", "schema", f"schema must be {SCHEMA} with a cards list")]
    out: list[dict[str, str]] = []
    cards = data["cards"]
    if not 2 <= len(cards) <= 3:
        out.append(_finding("PC02", "cards", f"{len(cards)} cards; show 2-3 so the user can compare"))
    seen: dict[str, str] = {}
    for i, c in enumerate(cards):
        if not isinstance(c, dict):
            out.append(_finding("PC04", f"cards[{i}]", "card must be an object"))
            continue
        cid = str(c.get("id") or f"cards[{i}]")
        for f in CARD_TEXT_FIELDS:
            if not str(c.get(f) or "").strip():
                out.append(_finding("PC04", cid, f"required field {f} is empty"))
        flow = c.get("emotion_flow")
        if not (isinstance(flow, list) and len([x for x in flow if str(x).strip()]) >= 2):
            out.append(_finding("PC04", cid, "emotion_flow needs at least 2 steps"))
        # DES-95 carry contract: absent is advisory (warning), present-but-empty or
        # wrongly shaped is an error. Cards written before this contract pass clean
        # except for the warning — warnings never fail validation.
        if "carry" not in c:
            out.append(_finding("PC06", cid, "no carry: name what survives and moves across cut boundaries (DES-95)", severity="warning"))
        elif not str(c.get("carry") or "").strip():
            out.append(_finding("PC06", cid, "carry is present but empty"))
        if "exclusions" not in c:
            out.append(_finding("PC06", cid, "no exclusions: declare what this concept forbids (DES-95)", severity="warning"))
        if "exclusions" in c:
            exc = c.get("exclusions")
            if not (isinstance(exc, list) and all(isinstance(x, str) and x.strip() for x in exc) and exc):
                out.append(_finding("PC06", cid, "exclusions must be a non-empty list of strings when present"))
        ending = c.get("ending") if isinstance(c.get("ending"), dict) else {}
        if ending.get("type") not in ENDING_TYPES:
            out.append(_finding("PC04", cid, f"ending.type must be one of {list(ENDING_TYPES)}"))
        if not str(ending.get("cost") or "").strip():
            out.append(_finding("PC04", cid, "ending.cost is empty"))
        key = _norm(c.get("central_conflict"))
        if key:
            if key in seen:
                out.append(_finding("PC03", cid, f"central_conflict repeats {seen[key]}; cards must differ in their central conflict"))
            else:
                seen[key] = cid
    sel = data.get("selection")
    if sel:
        out.extend(_validate_selection(data, sel))
    return out


def _validate_selection(data: dict, sel: Any) -> list[dict[str, str]]:
    ids = {str(c.get("id")) for c in data.get("cards", []) if isinstance(c, dict)}
    if not isinstance(sel, dict) or sel.get("card") not in ids:
        return [_finding("PC05", "selection", f"selection.card must be one of {sorted(ids)}")]
    if sel.get("source") not in SOURCES:
        return [_finding("PC05", "selection", f"selection.source must be one of {list(SOURCES)}")]
    if sel["source"] == "delegated" and not str(sel.get("rule") or "").strip():
        return [_finding("PC05", "selection", "a delegated choice records the default rule that picked the card")]
    return []


def _short(card: dict) -> str:
    return f"{card.get('title', '')}: {card.get('logline', '')}".strip(": ")


def render(data: dict, mode: str = "guided") -> str:
    blocks = []
    for c in data.get("cards", []):
        if not isinstance(c, dict):
            continue
        ending = c.get("ending") if isinstance(c.get("ending"), dict) else {}
        label = str(c.get("id", "")).replace("PITCH-", "")
        lines = [
            f"[{label}] {c.get('title', '')}",
            f"  한 줄 이야기 : {c.get('logline', '')}",
            f"  첫 3초        : {c.get('first_3s', '')}",
            f"  감정 흐름     : {' → '.join(str(x) for x in c.get('emotion_flow') or [])}",
            f"  결말 느낌     : {ending.get('type', '')} (대가: {ending.get('cost', '')})",
        ]
        if mode != "beginner":
            lines += [f"  핵심 장면     : {c.get('key_scene', '')}", f"  하고 싶은 말  : {c.get('message', '')}"]
        blocks.append("\n".join(lines))
    text = "\n\n".join(blocks)
    if mode == "beginner":
        text += "\n\n모르겠음 = 추천으로 (골라 주시지 않아도 됩니다)"
    return text


# ---------------------------------------------------------------- selection

def _label(card_id: str) -> str:
    cid = str(card_id or "").strip()
    return cid if cid.startswith("PITCH-") else f"PITCH-{cid}"


def _card(data: dict, card_id: str) -> dict | None:
    return next((c for c in data.get("cards", []) if isinstance(c, dict) and c.get("id") == card_id), None)


def _parse_mix(mix: str | None, ids: set[str]) -> dict[str, str] | None:
    if mix is None or not str(mix).strip():
        return None
    out: dict[str, str] = {}
    for part in str(mix).split(","):
        card, sep, field = part.strip().partition(":")
        card = _label(card)
        if not sep or field not in MIX_FIELDS or card not in ids:
            raise ValueError(f"PC05: mix entry {part!r} must be CARD:field with a known card and field in {list(MIX_FIELDS)}")
        out[field] = card
    return out


def select(data: dict, card: str, *, mix: str | None, source: str, raw: str, rule: str | None = None) -> dict:
    """Return a copy of ``data`` with the user's choice recorded. Raises ValueError("PC05: ...") and changes nothing on a bad choice."""
    out = copy.deepcopy(data)
    ids = {str(c.get("id")) for c in out.get("cards", []) if isinstance(c, dict)}
    card = _label(card)
    mixed = _parse_mix(mix, ids)
    sel = {"card": card, "mix": mixed, "source": source, "raw_user_text": raw,
           "selected_at": db.now_iso()}
    if rule is not None:
        sel["rule"] = str(rule)
    problems = _validate_selection(out, sel)
    if problems:
        raise ValueError("PC05: " + problems[0]["message"])
    out["selection"] = sel
    return out


def card_summary(data: dict) -> str:
    """One line for direction-brief axis 4: the chosen card (fields taken from other cards when mixed)."""
    sel = data.get("selection") or {}
    base = _card(data, sel.get("card", "")) or {}
    mix = sel.get("mix") or {}

    def field(name: str, key: str | None = None):
        src = _card(data, mix.get(name, "")) if mix.get(name) else base
        return (src or base).get(key or name)

    ending = field("ending") or {}
    line = (f"{base.get('title', '')}: {field('logline')} · 첫 3초 {field('first_3s')} · "
            f"결말 {ending.get('type', '')}(대가: {ending.get('cost', '')})").strip()
    # DES-95: carry/exclusions are part of the concept and must travel with it
    # downstream — a pitch whose carry never reaches the brief is a dead field.
    carry = str(base.get("carry") or "").strip()
    if carry:
        line += f" · 캐리 {carry}"
    exclusions = base.get("exclusions")
    if isinstance(exclusions, list) and exclusions:
        line += f" · 제외: {'·'.join(str(x) for x in exclusions)}"
    return line


def apply_to_brief(project: Path, data: dict) -> dict[str, str]:
    """Write the selection into direction-brief axis 4 (subject_message); `absent` when the project has no brief yet."""
    sel = data.get("selection")
    path = db.brief_path(Path(project))
    if not sel or not path.is_file():
        return {"brief": "absent" if not path.is_file() else "no-selection"}
    brief = json.loads(path.read_text(encoding="utf-8"))
    axes = brief.setdefault("axes", {})
    old = axes.get("subject_message") or db.empty_axis()
    value = card_summary(data)
    axes["subject_message"] = {
        "value": value, "source": sel["source"], "confidence": 1.0 if sel["source"] != "delegated" else 0.6,
        "evidence": [sel.get("raw_user_text", "")],
        "structured": {"pitch_ref": f"00_brief/story-pitches.json#{sel['card']}", **({"rule": sel["rule"]} if sel.get("rule") else {})},
    }
    brief.setdefault("history", []).append({
        "at": db.now_iso(), "axis": "subject_message", "from": old.get("value", ""), "to": value,
        "source": sel["source"], "note": "story_pitch select",
    })
    brief["updated_at"] = db.now_iso()
    brief["open_axes"] = db.open_axes_of(brief)
    path.write_text(json.dumps(brief, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return {"brief": "updated"}


# ---------------------------------------------------------------- summary card (DES-71 §2.4)

PRE_SCRIPTS = Path(__file__).resolve().parents[1] / "video-preproduction-skills" / "scripts"
TURN_FUNCTIONS = ("turn", "reveal", "crisis")


def _fmt_t(value: float | None) -> str:
    return "" if value is None else f"{value:g}"


def build_summary(project: Path) -> dict[str, Any]:
    """Story card reported once the script is confirmed. Reads SYN/PLT/SCR through story_doc; never judges quality."""
    sys.path.insert(0, str(PRE_SCRIPTS))
    import story_doc as sd  # noqa: PLC0415
    import story_lint as sl  # noqa: PLC0415

    project = Path(project)
    docs = sd.load_story(project)
    out: dict[str, Any] = {"title": "", "duration_s": None, "scene_count": len(docs.scenes), "flow": [], "turning_point": None,
                           "ending": None, "structure_line": "", "lines": []}
    if docs.syn_path is None and docs.plt_path is None and docs.scr_path is None:
        out["lines"] = [f"이야기 요약: 대본(SYN·PLT·SCR)을 찾지 못했다 ({project})"]
        return out
    lint = sl.lint(project)
    out["structure_line"] = lint["summary_line"]
    core = docs.story_core
    if not core or core.get("story_contract") != 2:
        out["lines"] = [out["structure_line"]]            # legacy project: no story_core to summarise
        return out

    registry = sd.load_beat_registry()
    sel_title = ""
    pitches = pitches_path(project)
    if pitches.is_file():
        try:
            data = load_pitches(pitches)
            card = _card(data, (data.get("selection") or {}).get("card", ""))
            sel_title = str((card or {}).get("title") or "")
        except ValueError:
            pass
    out["title"] = sel_title or str(core.get("logline") or "")[:40]
    duration = sl._duration(project, core)
    ends = [b.t[1] for b in docs.beats if b.t]
    out["duration_s"] = duration if duration is not None else (max(ends) if ends else None)
    for b in docs.beats:
        alias = (registry.get(b.function or "", {}).get("aliases", {}).get("ko") or [b.function or ""])[0]
        out["flow"].append({"beat": b.id, "label": b.fields.get("emotion") or alias,
                            "start": b.t[0] if b.t else None, "end": b.t[1] if b.t else None})
    turn = next((b for b in docs.beats if b.function in TURN_FUNCTIONS), None)
    if turn:
        out["turning_point"] = {"beat": turn.id, "t": turn.t[0] if turn.t else None,
                                "text": turn.fields.get("turn") or turn.fields.get("summary") or turn.function}
    ending = core.get("ending") if isinstance(core.get("ending"), dict) else {}
    bookends = core.get("bookends") if isinstance(core.get("bookends"), dict) else {}
    if ending or bookends:
        out["ending"] = {"type": ending.get("type", ""), "value_shift": ending.get("value_shift", ""),
                         "final_image": bookends.get("final_image", "")}

    head = f"이야기 확정 — {out['title']}"
    meta = [x for x in (f"{_fmt_t(out['duration_s'])}초" if out["duration_s"] is not None else "",
                        f"{out['scene_count']}장면" if out["scene_count"] else "") if x]
    lines = [head + (f" ({', '.join(meta)})" if meta else "")]
    if out["flow"]:
        parts = [f"{f['label']}({_fmt_t(f['start'])}–{_fmt_t(f['end'])}초)" if f["start"] is not None else str(f["label"]) for f in out["flow"]]
        lines.append(" 흐름 : " + " → ".join(parts))
    if out["turning_point"]:
        tp = out["turning_point"]
        lines.append(f" 전환점: {_fmt_t(tp['t'])}초 — {tp['text']}" if tp["t"] is not None else f" 전환점: {tp['text']}")
    if out["ending"]:
        e = out["ending"]
        lines.append(" 결말 : " + " / ".join(x for x in (e["type"], e["value_shift"], f"마지막 이미지 = {e['final_image']}" if e["final_image"] else "") if x))
    lines.append(" " + out["structure_line"])
    out["lines"] = lines
    return out


def _resolve_path(args: argparse.Namespace) -> Path:
    if getattr(args, "file", None):
        return Path(args.file)
    return pitches_path(Path(args.project))


def _print_findings(findings: list[dict], as_json: bool) -> None:
    if as_json:
        print(json.dumps({"ok": not any(f.get("severity") == "error" for f in findings), "findings": findings}, ensure_ascii=False, indent=1))
    else:
        for f in findings:
            print(f"{f['severity']:5} {f['code']} {f['target']}: {f['message']}")
        if not findings:
            print("story pitches: OK")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("validate", "render"):
        p = sub.add_parser(name)
        g = p.add_mutually_exclusive_group(required=True)
        g.add_argument("--project")
        g.add_argument("--file")
        if name == "validate":
            p.add_argument("--json", action="store_true")
        else:
            p.add_argument("--mode", choices=("beginner", "guided"), default="guided")
    p = sub.add_parser("select")
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--project")
    g.add_argument("--file")
    p.add_argument("--card", required=True)
    p.add_argument("--mix")
    p.add_argument("--source", required=True)
    p.add_argument("--raw", required=True)
    p.add_argument("--rule")
    p = sub.add_parser("summary")
    p.add_argument("--project", required=True)
    p.add_argument("--json", action="store_true")
    p = sub.add_parser("persist")
    p.add_argument("--file", required=True)
    p.add_argument("--project", required=True)
    p.add_argument("--force", action="store_true")
    args = ap.parse_args(argv)
    if args.cmd == "summary":
        result = build_summary(Path(args.project))
        print(json.dumps(result, ensure_ascii=False, indent=1) if args.json else "\n".join(result["lines"]))
        return 0
    if args.cmd == "persist":
        return _persist(Path(args.file), Path(args.project), args.force)
    try:
        data = load_pitches(_resolve_path(args))
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if args.cmd == "validate":
        findings = validate(data)
        _print_findings(findings, args.json)
        return 1 if any(f.get("severity") == "error" for f in findings) else 0
    if args.cmd == "select":
        try:
            updated = select(data, args.card, mix=args.mix, source=args.source, raw=args.raw, rule=args.rule)
        except ValueError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 1
        path = _resolve_path(args)
        path.write_text(json.dumps(updated, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        brief = apply_to_brief(Path(args.project), updated) if args.project else {"brief": "deferred (no project yet; persist later)"}
        print(json.dumps({"ok": True, "selection": updated["selection"], **brief}, ensure_ascii=False))
        return 0
    print(render(data, args.mode))
    return 0


def _persist(src: Path, project: Path, force: bool) -> int:
    try:
        data = load_pitches(src)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    dest = pitches_path(project)
    if dest.is_file() and dest.read_bytes() != src.read_bytes() and not force:
        print(f"error: {dest} already exists and differs; use --force to replace it", file=sys.stderr)
        return 1
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(src.read_bytes())
    print(json.dumps({"ok": True, "path": str(dest), **apply_to_brief(project, data)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
