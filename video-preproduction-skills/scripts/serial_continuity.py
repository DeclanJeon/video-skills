#!/usr/bin/env python3
"""Series continuity core (DES-17 extension, review round 12).

One place that answers, in warning mode (never blocks creation):

1. Is this project serial?  Derived from genre_profile's
   ``episode_structure`` (``serial_episode`` | ``compilation``) in
   ``00_brief/GPR.json`` / ``00_brief/index.json`` and pinned back into
   ``00_brief/index.json`` with its basis.  A manual override is honoured
   only with a recorded reason; an override without a reason warns and the
   derived verdict stands (fail-safe: serial checks stay on).
2. Does ``series-bible.json`` hold together across episodes?  Entities are
   CHR/LOC/PRP/WLD id references; per-episode ``state_delta`` is structured
   on five axes (knowledge / possession / location_state / appearance /
   relationship, plus free ``memo``); ``forbidden_changes`` are
   ``{entity, forbidden_state[, axis]}`` declarations matched mechanically
   against state deltas.  Legacy free-form entries are read as warnings,
   never force-migrated.
3. EPQ / foreshadow ledgers (``open_questions`` / ``foreshadow``): an
   episode that answers an EPQ must open a new one, declared final episodes
   must not leave unanswered EPQs or unpaid foreshadowing (unless a season
   carry-over is declared), and a payoff without a plant warns.
4. Episode-boundary comparison: cumulative axis state vs the next
   episode's declared ``state_start``; an unexplained reversal warns, an
   ``event`` basis on the entry passes (the machine surfaces reversals, it
   does not forbid twists).
5. Knowledge asymmetry review queue: a character asserting an
   ``audience_only`` fact is a *candidate* for human review, never an
   automatic block.
6. Compilation / season / recap badges: duplicate hooks/cliffhangers and
   recap insertion points for compilations, season-boundary carry-over,
   and ``recap_required`` computed from unanswered EPQs + episode gap.

All findings carry ``severity`` (``error`` only for malformed structure,
``warning`` for continuity problems) and a ``kind``; lint codes stay with
the owning tools (serial_lint EP01-EP05, stage_gate SC07).
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

SERIAL_STRUCTURES = ("serial_episode", "compilation")
AXES = ("knowledge", "possession", "location_state", "appearance", "relationship")
ENTITY_ID = re.compile(r"^(CHR|LOC|PRP|WLD)-\d+$")
RECAP_GAP_DAYS = 7


# ---------------------------------------------------------------- helpers
def _read_json(path: Path) -> Any:
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _norm(value: Any) -> str:
    if isinstance(value, bool):
        return "known" if value else "unknown"
    return re.sub(r"\s+", " ", str(value).strip().lower())


def _ep_key(ref: Any) -> Any:
    """Episode reference -> comparable key (int when numbered, else text)."""
    if ref is None:
        return None
    if isinstance(ref, int):
        return ref
    text = str(ref).strip()
    m = re.search(r"(\d+)\s*$", text)
    if m and re.fullmatch(r"(?i)(ep|e|episode|화)?[-_ ]?\d+", text):
        return int(m.group(1))
    return text.lower()


def _axis_values(slot: Any) -> list[str]:
    if isinstance(slot, dict):
        raw = slot.get("values") if "values" in slot else slot.get("value")
    else:
        raw = slot
    if isinstance(raw, str):
        return [raw] if raw.strip() else []
    if isinstance(raw, list):
        return [str(v) for v in raw if str(v).strip()]
    return []


def episode_structure_of(doc: dict | None) -> str | None:
    """episode_structure from a GPR/index shaped dict (axes or flat)."""
    if not isinstance(doc, dict):
        return None
    axes = doc.get("axes") if isinstance(doc.get("axes"), dict) else {}
    for slot in (axes.get("episode_structure"), doc.get("episode_structure")):
        for value in _axis_values(slot):
            if value.strip().lower() in SERIAL_STRUCTURES + ("single", "anthology", "standalone"):
                return value.strip().lower()
    if "O-SERIAL" in (doc.get("overlays") or []):
        return "serial_episode"
    return None


# ---------------------------------------------------------------- serial verdict
def derive_serial(brief_idx: dict | None = None, gpr: dict | None = None) -> dict:
    """Single serial verdict from brief index + GPR. Pure; no file writes.

    Priority: manual override (with reason) > pinned ``serial`` in the
    brief index > episode_structure derived from GPR/index axes.
    """
    idx = brief_idx if isinstance(brief_idx, dict) else {}
    warnings: list[dict] = []
    structure = episode_structure_of(gpr) or episode_structure_of(idx)
    derived = structure in SERIAL_STRUCTURES if structure else None

    override = idx.get("serial_override")
    override_serial: bool | None = None
    override_reason = ""
    if isinstance(override, dict):
        if isinstance(override.get("serial"), bool):
            override_serial = override["serial"]
        override_reason = str(override.get("reason") or "").strip()
    elif isinstance(override, bool):
        override_serial = override
        override_reason = str(idx.get("serial_override_reason") or "").strip()

    if override_serial is not None:
        if override_reason:
            return {"serial": override_serial, "episode_structure": structure,
                    "compilation": structure == "compilation" and override_serial,
                    "source": "manual_override", "basis": override_reason,
                    "derived_serial": derived, "warnings": warnings}
        warnings.append({"kind": "serial_override_no_reason", "severity": "warning",
                         "entity": "00_brief/index.json",
                         "message": "serial_override without a reason is not honoured; "
                                    "record serial_override.reason (derived verdict stands)"})

    pinned = idx.get("serial")
    if isinstance(pinned, bool):
        basis = idx.get("serial_basis")
        basis_text = basis.get("basis") if isinstance(basis, dict) else basis
        if derived is not None and pinned != derived and not basis_text:
            warnings.append({"kind": "serial_pin_conflicts_derived", "severity": "warning",
                             "entity": "00_brief/index.json",
                             "message": f"pinned serial={pinned} conflicts with episode_structure="
                                        f"{structure} and records no basis; use serial_override with a reason"})
        return {"serial": pinned, "episode_structure": structure,
                "compilation": structure == "compilation" and pinned,
                "source": "pinned", "basis": basis_text or "00_brief/index.json serial",
                "derived_serial": derived, "warnings": warnings}

    if derived is not None:
        return {"serial": derived, "episode_structure": structure,
                "compilation": structure == "compilation",
                "source": "episode_structure",
                "basis": f"episode_structure={structure} (genre_profile/O-SERIAL)",
                "derived_serial": derived, "warnings": warnings}
    return {"serial": False, "episode_structure": structure, "compilation": False,
            "source": "none", "basis": "no episode_structure/serial signal; treated as single/anthology",
            "derived_serial": None, "warnings": warnings}


def derive_serial_project(project: Path) -> dict:
    project = Path(project)
    return derive_serial(_read_json(project / "00_brief/index.json"),
                         _read_json(project / "00_brief/GPR.json"))


def is_serial_project(project: Path | None) -> bool:
    return bool(project is not None and derive_serial_project(Path(project))["serial"])


def pin_serial(project: Path, *, override: bool | None = None, reason: str | None = None) -> dict:
    """Pin the serial verdict (with basis) into 00_brief/index.json.

    Existing index fields are preserved.  ``override`` requires ``reason``.
    Returns the verdict dict plus the index path written.
    """
    project = Path(project)
    brief = project / "00_brief"
    brief.mkdir(parents=True, exist_ok=True)
    index_path = brief / "index.json"
    idx = _read_json(index_path)
    idx = dict(idx) if isinstance(idx, dict) else {}
    if override is not None:
        if not (reason or "").strip():
            raise ValueError("serial override requires a reason (--reason)")
        idx["serial_override"] = {"serial": bool(override), "reason": reason.strip()}
    verdict = derive_serial(idx, _read_json(brief / "GPR.json"))
    idx["serial"] = verdict["serial"]
    if verdict["episode_structure"]:
        idx["episode_structure"] = verdict["episode_structure"]
    idx["serial_basis"] = {"source": verdict["source"], "basis": verdict["basis"],
                           "episode_structure": verdict["episode_structure"],
                           "derived_serial": verdict["derived_serial"]}
    index_path.write_text(json.dumps(idx, ensure_ascii=False, indent=1, sort_keys=True) + "\n",
                          encoding="utf-8")
    return {**verdict, "index": str(index_path)}


# ---------------------------------------------------------------- bible schema
def _entities(data: dict) -> dict[str, dict]:
    raw = data.get("entities")
    out: dict[str, dict] = {}
    if isinstance(raw, dict):
        for eid, meta in raw.items():
            out[str(eid)] = dict(meta) if isinstance(meta, dict) else {"name": meta}
    elif isinstance(raw, list):
        for item in raw:
            if isinstance(item, dict) and item.get("id"):
                out[str(item["id"])] = item
            elif isinstance(item, str):
                out[item] = {}
    return out


def _entry_key_value(axis: str, entry: dict) -> tuple[Any, Any] | None:
    """Normalise one state entry to (state key, value); None if unusable."""
    entity = entry.get("entity") or entry.get("id") or entry.get("item")
    if axis == "knowledge":
        fact = entry.get("fact") or entry.get("state") or entry.get("value")
        if not entity or not fact:
            return None
        known = entry.get("known", True)
        return (str(entity), str(fact)), ("known" if known else "unknown")
    if axis == "possession":
        holder = entry.get("holder", entry.get("owner", entry.get("state", entry.get("value"))))
        if not entity:
            return None
        return str(entity), (None if holder is None else str(holder))
    if axis == "relationship":
        pair = entry.get("entities") or entry.get("pair")
        other = entry.get("with") or entry.get("other")
        if isinstance(pair, list) and len(pair) == 2:
            key = tuple(sorted(str(p) for p in pair))
        elif entity and other:
            key = tuple(sorted((str(entity), str(other))))
        else:
            return None
        return key, entry.get("state", entry.get("value"))
    # location_state / appearance
    value = entry.get("state", entry.get("value", entry.get("version", entry.get("ref"))))
    if not entity or value is None:
        return None
    return str(entity), value


def _axis_entries(axis: str, raw: Any) -> list[dict]:
    """Axis payload (list of entries, or {entity: value} shorthand) -> entries."""
    if isinstance(raw, dict):
        return [{"entity": k, "state": v} for k, v in raw.items()]
    if isinstance(raw, list):
        return [e for e in raw if isinstance(e, dict)]
    return []


def _referenced_ids(axis: str, entry: dict) -> list[str]:
    ids: list[str] = []
    for field in ("entity", "id", "item", "holder", "owner", "with", "other"):
        value = entry.get(field)
        if isinstance(value, str) and value and value != "audience":
            ids.append(value)
    pair = entry.get("entities") or entry.get("pair")
    if isinstance(pair, list):
        ids += [str(p) for p in pair]
    if axis == "appearance":
        ref = entry.get("ref") or entry.get("version")
        if isinstance(ref, str) and re.match(r"^(WRD|CHR|LOC|PRP|WLD)-", ref):
            ids.append(ref)
    return ids


def _carryover_ids(data: dict) -> set[str]:
    raw = data.get("season_carryover") or data.get("carryover") or []
    ids: set[str] = set()
    if isinstance(raw, list):
        ids |= {str(x) for x in raw if isinstance(x, str)}
        for item in raw:
            if isinstance(item, dict) and item.get("id"):
                ids.add(str(item["id"]))
    elif isinstance(raw, dict):
        for value in raw.values():
            if isinstance(value, list):
                ids |= {str(x) for x in value}
    return ids


def analyze_bible(data: Any, *, serial: bool | None = None, compilation: bool = False,
                  utterances: list[dict] | None = None,
                  board_episodes: list[dict] | None = None) -> dict:
    """Cross-episode continuity analysis of a parsed series-bible dict.

    ``utterances``: [{episode, speaker, text, source}] for the knowledge
    review queue and fixed-term candidates.  ``board_episodes``:
    [{id, hook_type, cliffhanger, open_question}] for ledger cross-checks
    and compilation badges.  Warning mode: continuity problems are
    warnings; only malformed structure is an error.
    """
    findings: list[dict] = []
    review_queue: list[dict] = []

    def add(kind: str, entity: Any, message: str, severity: str = "warning") -> None:
        findings.append({"kind": kind, "severity": severity,
                         "entity": str(entity), "message": message})

    if not isinstance(data, dict):
        add("bible_malformed", "series-bible", "series-bible.json is not a JSON object", "error")
        return {"findings": findings, "review_queue": review_queue, "badges": {}}
    if not data.get("series"):
        add("bible_missing_series", "series-bible", "series-bible: missing series name", "error")
    episodes = data.get("episodes")
    if not isinstance(episodes, list) or not episodes:
        add("bible_missing_episodes", "series-bible",
            "series-bible: episodes must be a non-empty list", "error")
        episodes = episodes if isinstance(episodes, list) else []
    episodes = [e if isinstance(e, dict) else {} for e in episodes]
    ep_ids = [str(e.get("id")) if e.get("id") else None for e in episodes]
    if any(i is None for i in ep_ids):
        add("bible_episode_missing_id", "series-bible", "series-bible: episode missing id", "error")
    seen = [i for i in ep_ids if i]
    if len(seen) != len(set(seen)):
        add("bible_duplicate_episode", "series-bible", "series-bible: duplicate episode ids", "error")
    ep_index = {_ep_key(i): n for n, i in enumerate(ep_ids) if i}
    compilation = bool(compilation or data.get("compilation")
                       or data.get("episode_structure") == "compilation")

    entities = _entities(data)
    for eid in entities:
        if not ENTITY_ID.match(eid):
            add("entity_id_malformed", eid,
                f"entities entry {eid!r} is not a CHR/LOC/PRP/WLD id reference")

    # forbidden declarations: structured {entity, forbidden_state[, axis]}
    forbidden: list[dict] = []
    for item in data.get("forbidden_changes") or []:
        if isinstance(item, dict) and item.get("entity") and item.get("forbidden_state") is not None:
            forbidden.append(item)
            if entities and str(item["entity"]) not in entities:
                add("entity_unregistered", item["entity"],
                    f"forbidden_changes references unregistered entity {item['entity']}")
        else:
            add("forbidden_legacy_freeform", "forbidden_changes",
                f"legacy free-form forbidden_change {item!r} cannot be matched mechanically; "
                "rewrite as {entity, forbidden_state} (read as warning, not migrated)")

    # ---- per-episode state: boundary comparison + cumulative axes
    cumulative: dict[str, dict[Any, Any]] = {axis: {} for axis in AXES}
    history: dict[str, dict[Any, list[Any]]] = {axis: {} for axis in AXES}
    audience_facts: dict[str, dict] = {}   # fact -> {episode_idx, keywords}
    known_by: dict[str, dict[str, int]] = {}  # fact -> {character id: first episode idx}

    def check_forbidden(axis: str, ep_id: Any, key: Any, value: Any) -> None:
        entity = key[0] if isinstance(key, tuple) else key
        for rule in forbidden:
            if str(rule["entity"]) != str(entity):
                continue
            if rule.get("axis") and rule["axis"] != axis:
                continue
            if _norm(value) == _norm(rule["forbidden_state"]):
                add("forbidden_state_reached", ep_id,
                    f"{ep_id}: {entity} reaches forbidden state {rule['forbidden_state']!r} "
                    f"on axis {axis}")

    def apply(axis: str, ep_id: Any, ep_idx: int, entry: dict, *, is_start: bool) -> None:
        kv = _entry_key_value(axis, entry)
        if kv is None:
            add("state_entry_unusable", ep_id,
                f"{ep_id}: {axis} entry {entry!r} needs entity + state/fact/holder")
            return
        key, value = kv
        for ref in _referenced_ids(axis, entry):
            if ENTITY_ID.match(ref):
                if entities and ref not in entities:
                    add("entity_unregistered", ep_id,
                        f"{ep_id}: {axis} references unregistered entity {ref} "
                        "(declare it under entities)")
            elif axis != "knowledge" or ref != "audience":
                add("entity_id_malformed", ep_id,
                    f"{ep_id}: {axis} reference {ref!r} is not a CHR/LOC/PRP/WLD id")
        check_forbidden(axis, ep_id, key, value)
        event = str(entry.get("event") or "").strip()
        current = cumulative[axis].get(key, _MISSING)
        if is_start:
            if current is not _MISSING and _norm(current) != _norm(value) and not event:
                add("boundary_reversal", ep_id,
                    f"{ep_id} starts with {axis} {key}={value!r} but the previous episode "
                    f"ended with {current!r}; add an event basis if this reversal is intended")
        else:
            past = history[axis].get(key, [])
            if (current is not _MISSING and _norm(current) != _norm(value)
                    and any(_norm(p) == _norm(value) for p in past[:-1]) and not event):
                add("boundary_reversal", ep_id,
                    f"{ep_id}: {axis} {key} flips back {current!r} -> {value!r} with no event "
                    "basis; add event if this reversal is intended")
        cumulative[axis][key] = value
        history[axis].setdefault(key, []).append(value)
        if axis == "knowledge":
            entity, fact = key
            if entry.get("audience_only") or entity == "audience":
                audience_facts.setdefault(str(fact), {
                    "episode_idx": ep_idx,
                    "keywords": [str(k) for k in entry.get("keywords") or [fact]]})
            if value == "known" and entity != "audience":
                slot = known_by.setdefault(str(fact), {})
                slot[str(entity)] = min(slot.get(str(entity), ep_idx), ep_idx)

    for n, ep in enumerate(episodes):
        ep_id = ep_ids[n] or f"episode[{n}]"
        if ep.get("state_changes") and not ep.get("state_delta"):
            add("state_legacy_freeform", ep_id,
                f"{ep_id}: legacy free-form state_changes cannot be compared across episodes; "
                "move it to state_delta axes (read as warning, not migrated)")
        if n > 0 and ep.get("state_changes") and not episodes[n - 1].get("events") and not ep.get("events"):
            add("state_no_causal_events", ep_id,
                f"series-bible: {ep_id} changes state with no causal events")
        for field, is_start in (("state_start", True), ("state_delta", False)):
            block = ep.get(field)
            if block is None:
                continue
            if not isinstance(block, dict):
                add("state_block_malformed", ep_id, f"{ep_id}: {field} must be an object keyed by axis")
                continue
            for axis, raw in block.items():
                if axis in ("memo", "notes"):
                    continue
                if axis not in AXES:
                    add("state_axis_unknown", ep_id,
                        f"{ep_id}: unknown state axis {axis!r} (axes: {', '.join(AXES)}; "
                        "free notes belong under memo)")
                    continue
                for entry in _axis_entries(axis, raw):
                    apply(axis, ep_id, n, entry, is_start=is_start)

    # ---- EPQ / foreshadow ledgers
    final_ref = data.get("final_episode")
    if final_ref is None:
        for ep, ep_id in zip(episodes, ep_ids):
            if ep.get("is_final") or ep.get("final"):
                final_ref = ep_id
    final_idx = ep_index.get(_ep_key(final_ref)) if final_ref is not None else None
    carryover = _carryover_ids(data)

    questions = [q for q in data.get("open_questions") or [] if isinstance(q, dict)]
    foreshadow = [f for f in data.get("foreshadow") or [] if isinstance(f, dict)]
    for ledger, name in ((questions, "open_questions"), (foreshadow, "foreshadow")):
        ids = [str(x.get("id")) for x in ledger if x.get("id")]
        if len(ids) != len(set(ids)):
            add("ledger_duplicate_id", name, f"{name}: duplicate ids")
        for item in ledger:
            for field in ("opened_ep", "answered_ep", "planted_ep", "payoff_ep"):
                ref = item.get(field)
                if ref is not None and ep_index and _ep_key(ref) not in ep_index:
                    add("ledger_unknown_episode", item.get("id", name),
                        f"{name} {item.get('id')}: {field}={ref!r} is not a declared episode")

    opened_at = {ep_index.get(_ep_key(q.get("opened_ep"))) for q in questions}
    unanswered: list[str] = []
    for q in questions:
        qid = str(q.get("id") or "?")
        answered_idx = ep_index.get(_ep_key(q.get("answered_ep"))) if q.get("answered_ep") is not None else None
        if q.get("answered_ep") is None:
            unanswered.append(qid)
        elif answered_idx is not None and answered_idx != final_idx and answered_idx not in opened_at:
            add("epq_answered_without_new", qid,
                f"{qid} is answered in {q.get('answered_ep')} but no new EPQ opens in that "
                "episode (DES-17: answering an EPQ requires opening the next one)")
        if final_idx is not None and qid not in carryover:
            if q.get("answered_ep") is None or (answered_idx is not None and answered_idx > final_idx):
                add("epq_unanswered_at_final", qid,
                    f"{qid} is still unanswered at the declared final episode {final_ref}; "
                    "answer it or declare season_carryover")
    unpaid: list[str] = []
    for f in foreshadow:
        fid = str(f.get("id") or "?")
        planted_idx = ep_index.get(_ep_key(f.get("planted_ep"))) if f.get("planted_ep") is not None else None
        payoff_idx = ep_index.get(_ep_key(f.get("payoff_ep"))) if f.get("payoff_ep") is not None else None
        status = str(f.get("status") or ("paid" if f.get("payoff_ep") is not None else "planted")).lower()
        if f.get("payoff_ep") is not None and (f.get("planted_ep") is None
                                              or (planted_idx is not None and payoff_idx is not None
                                                  and payoff_idx < planted_idx)):
            add("foreshadow_payoff_without_plant", fid,
                f"{fid} pays off in {f.get('payoff_ep')} but was never planted before it")
        if status == "paid" and f.get("payoff_ep") is None:
            add("foreshadow_status_mismatch", fid, f"{fid} status=paid but payoff_ep is empty")
        if status not in ("paid", "dropped"):
            unpaid.append(fid)
            if final_idx is not None and fid not in carryover:
                add("foreshadow_unpaid_at_final", fid,
                    f"{fid} is still unpaid at the declared final episode {final_ref}; "
                    "pay it off, drop it, or declare season_carryover")

    # board cross-check: open_question field present but nothing in the ledger
    if board_episodes is not None:
        for bep in board_episodes:
            if not str(bep.get("open_question") or "").strip():
                continue
            b_idx = ep_index.get(_ep_key(bep.get("id")))
            ledger_open = any(ep_index.get(_ep_key(q.get("opened_ep"))) == b_idx for q in questions) \
                if b_idx is not None else bool(questions)
            mentioned = set(re.findall(r"EPQ-\d+", str(bep["open_question"])))
            known_ids = {str(q.get("id")) for q in questions}
            if mentioned and not mentioned <= known_ids:
                add("epq_board_not_in_ledger", bep.get("id"),
                    f"board {bep.get('id')} open_question names {sorted(mentioned - known_ids)} "
                    "which is not in the open_questions ledger")
            elif not ledger_open:
                add("epq_board_not_in_ledger", bep.get("id"),
                    f"board {bep.get('id')} leaves an open_question but the bible ledger "
                    "opens no EPQ in that episode")

    # ---- recap / season / compilation badges
    recap_points: list[str] = []
    for n, ep in enumerate(episodes):
        if n == 0:
            continue
        ep_id = ep_ids[n] or f"episode[{n}]"
        open_before = any(
            (ep_index.get(_ep_key(q.get("opened_ep"))) is not None
             and ep_index[_ep_key(q.get("opened_ep"))] < n
             and (q.get("answered_ep") is None
                  or (ep_index.get(_ep_key(q.get("answered_ep"))) is not None
                      and ep_index[_ep_key(q.get("answered_ep"))] >= n)))
            for q in questions)
        gap = ep.get("gap_days", ep.get("days_since_prev"))
        season_boundary = ep.get("season") is not None and episodes[n - 1].get("season") is not None \
            and ep.get("season") != episodes[n - 1].get("season")
        computed: bool | None
        if not open_before:
            computed = False
        elif compilation or season_boundary:
            computed = True
        elif isinstance(gap, (int, float)):
            computed = gap >= RECAP_GAP_DAYS
        else:
            computed = None
        if computed:
            recap_points.append(ep_id)
        declared = ep.get("recap_required")
        if isinstance(declared, bool) and computed is not None and declared != computed:
            add("recap_required_mismatch", ep_id,
                f"{ep_id}: recap_required={declared} but computed {computed} "
                f"(unanswered EPQ before it: {open_before}, gap_days={gap}, "
                f"compilation={compilation}, season_boundary={season_boundary})")

    season_boundaries: list[str] = []
    for n in range(1, len(episodes)):
        prev, cur = episodes[n - 1].get("season"), episodes[n].get("season")
        if prev is not None and cur is not None and prev != cur:
            season_boundaries.append(str(ep_ids[n]))
            crossing = [str(q.get("id")) for q in questions
                        if q.get("answered_ep") is None and str(q.get("id")) not in carryover
                        and (ep_index.get(_ep_key(q.get("opened_ep"))) is not None
                             and ep_index[_ep_key(q.get("opened_ep"))] < n)]
            if crossing:
                add("season_carryover_undeclared", ep_ids[n],
                    f"season boundary at {ep_ids[n]} carries unanswered EPQs {crossing} "
                    "with no season_carryover declaration")

    dup_hooks: list[str] = []
    dup_cliffs: list[str] = []
    if compilation:
        hook_src = board_episodes if board_episodes else episodes
        hooks = [str(e.get("hook_type") or "").strip() for e in hook_src]
        cliffs = [_norm(e.get("cliffhanger")) for e in episodes if e.get("cliffhanger")]
        dup_hooks = sorted({h for h in hooks if h and hooks.count(h) > 1})
        dup_cliffs = sorted({c for c in cliffs if cliffs.count(c) > 1})
        if dup_hooks:
            add("compilation_duplicate_hook", "compilation",
                f"compilation reuses hook_type {dup_hooks} across episodes; "
                "check the merged cut does not repeat the same hook")
        if dup_cliffs:
            add("compilation_duplicate_cliffhanger", "compilation",
                f"compilation repeats cliffhanger text {dup_cliffs}; "
                "check the merged cut does not cliffhang twice on the same beat")

    # ---- knowledge asymmetry review queue + fixed-term candidates
    alias_to_id: dict[str, str] = {}
    for eid, meta in entities.items():
        for name in [meta.get("name"), *(meta.get("aliases") or [])]:
            if name:
                alias_to_id[_norm(name)] = eid
    fixed_terms: list[tuple[str, list[str]]] = []
    raw_terms = data.get("fixed_terms")
    if isinstance(raw_terms, dict):
        for canonical, aliases in raw_terms.items():
            fixed_terms.append((str(canonical),
                                [str(a) for a in aliases] if isinstance(aliases, list) else [str(aliases)]))
    elif isinstance(raw_terms, list):
        for item in raw_terms:
            if isinstance(item, dict) and item.get("term"):
                fixed_terms.append((str(item["term"]),
                                    [str(a) for a in item.get("forbidden") or item.get("aliases") or []]))

    all_utterances = list(utterances or [])
    for n, ep in enumerate(episodes):
        for field in ("dialogue", "captions", "lines"):
            for line in ep.get(field) or []:
                if isinstance(line, dict) and line.get("text"):
                    all_utterances.append({"episode": ep_ids[n], "speaker": line.get("speaker"),
                                           "text": line["text"], "source": f"bible.{field}"})
                elif isinstance(line, str):
                    all_utterances.append({"episode": ep_ids[n], "speaker": None,
                                           "text": line, "source": f"bible.{field}"})
    for utt in all_utterances:
        text = str(utt.get("text") or "")
        if not text:
            continue
        speaker = utt.get("speaker")
        speaker_id = speaker if isinstance(speaker, str) and ENTITY_ID.match(speaker) \
            else alias_to_id.get(_norm(speaker)) if speaker else None
        utt_idx = ep_index.get(_ep_key(utt.get("episode")))
        if speaker_id:
            for fact, info in audience_facts.items():
                if utt_idx is not None and utt_idx < info["episode_idx"]:
                    continue
                learned_at = known_by.get(fact, {}).get(speaker_id)
                if learned_at is not None and (utt_idx is None or learned_at <= utt_idx):
                    continue
                hit = next((k for k in info["keywords"] if k and _norm(k) in _norm(text)), None)
                if hit:
                    review_queue.append({
                        "kind": "knowledge_asymmetry_candidate", "severity": "review",
                        "episode": utt.get("episode"), "speaker": speaker_id, "fact": fact,
                        "keyword": hit, "text": text, "source": utt.get("source"),
                        "message": f"{speaker_id} asserts audience-only fact {fact!r} "
                                   f"(keyword {hit!r}); human review only, never auto-blocked"})
        for canonical, aliases in fixed_terms:
            for alias in aliases:
                if alias and alias != canonical and _norm(alias) in _norm(text):
                    add("fixed_term_candidate", utt.get("episode") or "text",
                        f"text uses {alias!r} where fixed term is {canonical!r} "
                        f"({utt.get('source') or 'utterance'}: {text[:60]!r})")

    badges = {
        "serial": serial, "compilation": compilation,
        "episodes": len(episodes), "final_episode": final_ref,
        "open_epq": len(unanswered), "unanswered_epq": unanswered,
        "unpaid_foreshadow": unpaid,
        "recap_points": recap_points,
        "season_boundaries": season_boundaries,
        "season_carryover": sorted(carryover),
        "duplicate_hooks": dup_hooks, "duplicate_cliffhangers": dup_cliffs,
        "knowledge_review_queue": len(review_queue),
        "audience_only_facts": sorted(audience_facts),
    }
    return {"findings": findings, "review_queue": review_queue, "badges": badges,
            "state": {axis: {str(k): v for k, v in cumulative[axis].items()} for axis in AXES}}


class _Missing:
    pass


_MISSING = _Missing()


ENGINE_FIELDS = ("recurring_conflict", "why_it_renews", "pilot_type", "pilot_promise")
ENGINE_PILOT_TYPES = ("premise", "non_premise")


def check_engine(bible: Any) -> list[dict]:
    """DES-72 §2.3 (warning mode): the series engine is the conflict that renews the story every episode."""
    entity = "series-bible.json:engine"
    engine = bible.get("engine") if isinstance(bible, dict) else None
    if engine is None:
        return [{"kind": "series_engine_missing", "severity": "warning", "entity": entity,
                 "message": "serial series-bible has no `engine` (recurring_conflict, why_it_renews, pilot_type, pilot_promise); "
                            "name the conflict that creates a new story each episode (DES-72 §2.3)"}]
    if not isinstance(engine, dict):
        return [{"kind": "series_engine_incomplete", "severity": "warning", "entity": entity,
                 "message": f"`engine` must be an object with {', '.join(ENGINE_FIELDS)}"}]
    out = []
    empty = [f for f in ENGINE_FIELDS if not str(engine.get(f) or "").strip()]
    if empty:
        out.append({"kind": "series_engine_incomplete", "severity": "warning", "entity": entity,
                    "message": "engine fields missing or empty: " + ", ".join(empty)})
    pilot = str(engine.get("pilot_type") or "").strip()
    if pilot and pilot not in ENGINE_PILOT_TYPES:
        out.append({"kind": "series_engine_pilot_type", "severity": "warning", "entity": entity,
                    "message": f"engine.pilot_type {pilot!r} must be one of {list(ENGINE_PILOT_TYPES)}"})
    return out


def check_project_bible(project: Path, *, utterances=None, board_episodes=None) -> dict:
    """Full project report: serial verdict + bible presence + analysis.

    Serial with no series-bible.json is a warning (with the draft route),
    not an error; single/anthology projects are not checked at all.
    """
    project = Path(project)
    verdict = derive_serial_project(project)
    findings: list[dict] = list(verdict["warnings"])
    bible_path = project / "series-bible.json"
    report: dict[str, Any] = {"serial": verdict, "bible": str(bible_path),
                              "bible_present": bible_path.is_file(),
                              "findings": findings, "review_queue": [], "badges": {}}
    if not verdict["serial"] and not bible_path.is_file():
        return report
    if not bible_path.is_file():
        findings.append({"kind": "series_bible_missing", "severity": "warning",
                         "entity": "series-bible.json",
                         "message": "serial project has no series-bible.json; episode continuity "
                                    "is unchecked (warning mode). Draft one from the board: "
                                    "scripts/series_bible.py draft --board 04_board/index.csv"})
        report["badges"] = {"serial": True, "compilation": verdict["compilation"],
                            "bible_present": False}
        return report
    data = _read_json(bible_path)
    if data is None:
        findings.append({"kind": "bible_unreadable", "severity": "error",
                         "entity": "series-bible.json",
                         "message": "series-bible.json unreadable (invalid JSON)"})
        return report
    analysis = analyze_bible(data, serial=verdict["serial"],
                             compilation=verdict["compilation"],
                             utterances=utterances, board_episodes=board_episodes)
    findings.extend(analysis["findings"])
    if verdict["serial"] and not verdict["compilation"]:
        findings.extend(check_engine(data))
    report["review_queue"] = analysis["review_queue"]
    report["badges"] = {**analysis["badges"], "bible_present": True}
    report["state"] = analysis["state"]
    return report


def draft_bible_from_board(rows: list[dict], series: str = "") -> dict:
    """Episode skeleton from board rows (episode column); human fills state."""
    episodes: dict[str, dict] = {}
    order: list[str] = []
    for row in rows:
        ep = str(row.get("episode") or "").strip()
        if not ep:
            continue
        if ep not in episodes:
            episodes[ep] = {"id": ep, "events": [], "state_delta": {}, "cliffhanger": ""}
            order.append(ep)
        entry = episodes[ep]
        if str(row.get("hook_type") or "").strip() and "hook_type" not in entry:
            entry["hook_type"] = str(row["hook_type"]).strip()
        if str(row.get("open_question") or "").strip():
            entry["open_question"] = str(row["open_question"]).strip()
        if str(row.get("state_out") or "").strip():
            entry["_end_state_candidate"] = str(row["state_out"]).strip()
    return {"series": series or "TODO series name", "entities": [],
            "episodes": [episodes[ep] for ep in order],
            "open_questions": [], "foreshadow": [], "forbidden_changes": [],
            "fixed_terms": {}}


# ---------------------------------------------------------------- SYN/PLT fields
def strip_non_content(text: str) -> str:
    """Drop HTML comments and fenced code blocks (mentions there are not fields)."""
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    return re.sub(r"```.*?```", "", text, flags=re.S)


def has_field(text: str, field: str) -> bool:
    """A DES-17 field counts only in field form: heading, or `FIELD:`/`FIELD =`
    label line (optionally bulleted/bold), outside comments and code fences."""
    body = strip_non_content(text)
    pattern = re.compile(
        rf"(?im)^\s*(?:#{{1,6}}\s*|[-*]\s*)?\**{re.escape(field)}(?:-\d+)?\**\s*(?:[:=|]|$)")
    return bool(pattern.search(body))
