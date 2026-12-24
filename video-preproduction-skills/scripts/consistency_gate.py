"""Verdict ledger, score, review packets and the fix/re-review loop (DES-96 §4–§6)."""
from __future__ import annotations

import json
import math
import random
from datetime import datetime, timezone
from pathlib import Path

import consistency_sources as src
from consistency_obligations import ASK, LAYERS, Obligation, derive, digest

SCHEMA = "consistency-v1"
HOME = "consistency"
INDEPENDENT = ("subagent", "external", "human")
NA_KINDS = ("syn_in_plt", "action_in_board")
# kinds where the claim must be supported by the evidence, so an invented claim has to fail
CANARY_KINDS = ("syn_in_plt", "plt_in_scr", "scr_grounded", "action_in_board", "cut_grounded",
                "panel_action", "ref_matches", "prompt_matches")
FABRICATED = (
    "우주 해적 함대가 화성 기지를 폭파하고 선장이 깃발을 꽂는다.",
    "남극의 펭귄 군단이 국회 의사당을 점거하고 선언문을 낭독한다.",
    "붉은 우주복을 입은 잠수부가 해저 조종석에서 트럼펫을 분다.",
    "중세 기사 세 명이 용암 위의 외나무다리에서 결투를 벌인다.",
    "거대한 문어가 지하철 승강장에 나타나 시간표를 먹어 치운다.",
    "사막의 낙타 상인이 얼음 궁전에서 로봇 왕비에게 청혼한다.",
)
ESCALATE_AFTER = 3


class Rejected(ValueError):
    """A review submission that must not enter the ledger."""


def home(root: Path | str) -> Path:
    return Path(root).resolve() / HOME


def enforced(root: Path | str) -> bool:
    return (home(root) / "contract.json").is_file()


def init(root: Path | str) -> Path:
    path = home(root) / "contract.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.is_file():
        path.write_text(json.dumps({"schema": SCHEMA}) + "\n", encoding="utf-8")
    return path


def _lines(path: Path) -> list[dict]:
    if not path.is_file():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _append(path: Path, row: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(row, ensure_ascii=False) + "\n")


def append_verdict(root: Path | str, row: dict) -> None:
    _append(home(root) / "verdicts.jsonl", {"ts": datetime.now(timezone.utc).isoformat(timespec="seconds"), **row})


def _decide(obligation: Obligation, rows: list[dict]) -> str:
    """State of one obligation: pass | na | user_accepted | fail | unreviewed | stale."""
    same = [r for r in rows if r.get("hash") == obligation.hash]
    if any(r.get("verdict") == "accept" for r in same):
        return "user_accepted"
    if obligation.mode == "code":
        return "fail" if obligation.problem else "pass"
    judged = [r for r in same if r.get("verdict") in ("pass", "fail", "not_applicable")
              and r.get("reviewer_mode") in INDEPENDENT]
    if not judged:
        return "unreviewed"
    human = [r for r in judged if r.get("reviewer_mode") == "human"]
    if human:
        verdict = human[-1]["verdict"]
    elif any(r["verdict"] == "fail" for r in judged):   # sticky until the content changes
        verdict = "fail"
    else:
        verdict = judged[-1]["verdict"]
    return "na" if verdict == "not_applicable" else verdict


def pct(passed: int, total: int) -> float:
    return math.floor(passed * 1000 / total) / 10 if total else 100.0


def status(root: Path | str, scope: str = "images") -> dict:
    root = Path(root).resolve()
    obligations = derive(src.load(root), scope)
    by_oid: dict[str, list[dict]] = {}
    by_content: dict[tuple[str, str], list[dict]] = {}
    for row in _lines(home(root) / "verdicts.jsonl"):
        by_oid.setdefault(row["oid"], []).append(row)
        # judged by content, not position: inserting a line must not give failed text a clean slate
        by_content.setdefault((row["oid"].split(":")[0], row.get("hash")), []).append(row)

    layers: dict[str, dict] = {}
    open_items: list[dict] = []
    escalated: list[str] = []
    accepted: list[str] = []
    skipped: list[dict] = []
    advisory = [0, 0]
    for item in obligations:
        history = by_oid.get(item.oid, [])
        rows = by_content.get((item.kind, item.hash), [])
        state = _decide(item, rows)
        if state == "unreviewed" and history:
            state = "stale"
        if not item.required:
            if state != "na":
                advisory[0] += state == "pass"
                advisory[1] += 1
            continue
        if state == "na":
            notes = [r.get("note") or "" for r in rows if r.get("hash") == item.hash]
            skipped.append({"oid": item.oid, "reason": notes[-1] if notes else ""})
            continue
        bucket = layers.setdefault(item.layer, {"pass": 0, "total": 0})
        bucket["total"] += 1
        if state == "pass":
            bucket["pass"] += 1
            continue
        if state == "user_accepted":
            accepted.append(item.oid)
            continue
        failed = {r["hash"] for r in history if r.get("verdict") == "fail"}
        if state == "fail" and len(failed) >= ESCALATE_AFTER:
            escalated.append(item.oid)
        note = item.problem or next((r.get("note") or "" for r in reversed(rows)
                                     if r.get("verdict") == "fail" and r.get("hash") == item.hash), "")
        files = sorted({f.file for f in (*item.claim, *item.evidence)} | ({item.image} if item.image else set())
                       | set(item.refs))
        open_items.append({"oid": item.oid, "kind": item.kind, "layer": item.layer, "state": state, "note": note,
                           "action": "fix" if state == "fail" else "review", "files": files})

    open_items.sort(key=lambda o: (LAYERS.index(o["layer"]), o["oid"]))
    total = sum(b["total"] for b in layers.values())
    passed = sum(b["pass"] for b in layers.values())
    for bucket in layers.values():
        bucket["score"] = pct(bucket["pass"], bucket["total"])
    if escalated:
        upcoming = {"action": "ask_user", "items": escalated}
    elif open_items:
        first = [o for o in open_items if o["layer"] == open_items[0]["layer"]]
        fixes = [o["oid"] for o in first if o["action"] == "fix"]
        upcoming = {"action": "fix" if fixes else "review", "layer": first[0]["layer"],
                    "items": fixes or [o["oid"] for o in first]}
    else:
        upcoming = {"action": "done", "items": []}
    return {"scope": scope, "score": pct(passed, total), "passed": passed, "total": total,
            "layers": {k: layers[k] for k in LAYERS if k in layers}, "open": open_items, "escalated": escalated,
            "user_accepted": accepted, "not_applicable": skipped, "advisory_pct": pct(*advisory), "next": upcoming}


def record_history(root: Path, scope: str) -> dict:
    state = status(root, scope)
    path = home(root) / "history.jsonl"
    _append(path, {"round": len(_lines(path)) + 1, "scope": scope, "score": state["score"],
                   "passed": state["passed"], "total": state["total"], "open": len(state["open"]),
                   "layers": {k: v["score"] for k, v in state["layers"].items()}})
    write_report(root, state)
    return state


def write_report(root: Path | str, state: dict) -> Path:
    path = home(root) / "report.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [f"# 일관성 현황 — scope `{state['scope']}`", "",
             f"**{state['score']}%** ({state['passed']}/{state['total']}) · 미해결 {len(state['open'])} · 참고 점수 {state['advisory_pct']}%", "",
             "| 계층 | 통과 | 전체 | % |", "|---|---|---|---|"]
    lines += [f"| {k} | {v['pass']} | {v['total']} | {v['score']} |" for k, v in state["layers"].items()]
    history = _lines(home(root) / "history.jsonl")
    if history:
        lines += ["", "라운드별: " + " → ".join(f"{h['score']}%" for h in history)]
    for title, items in (("다시 물어야 함 (3회 실패)", state["escalated"]), ("사용자 수용", state["user_accepted"])):
        if items:
            lines += ["", f"## {title}", *(f"- `{i}`" for i in items)]
    if state["open"]:
        lines += ["", "## 미해결", "| 항목 | 상태 | 할 일 | 사유 | 파일 |", "|---|---|---|---|---|"]
        lines += [f"| `{o['oid']}` | {o['state']} | {o['action']} | {o['note'].replace('|', '/')} | {', '.join(o['files'])} |"
                  for o in state["open"]]
    if state["not_applicable"]:
        lines += ["", "## 해당 없음(분모 제외)", *(f"- `{s['oid']}` {s['reason']}" for s in state["not_applicable"])]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def _token(packet_id: str, oid: str) -> str:
    return digest(packet_id, oid)[:10]


def _packet_body(packet_id: str, items: list[Obligation]) -> tuple[list[dict], dict]:
    """Items plus a shared fragment table: each source text is sent once and keyed without hints."""
    keys: dict[tuple[str, str], str] = {}
    fragments: dict[str, dict] = {}

    def key(fragment: src.Fragment) -> str:
        identity = (fragment.file, fragment.text)
        if identity not in keys:
            keys[identity] = f"F{len(keys) + 1:03d}"
            fragments[keys[identity]] = {"file": fragment.file, "text": fragment.text}
        return keys[identity]

    body = [{"oid": _token(packet_id, i.oid), "kind": i.kind, "mode": i.mode, "required": i.required, "question": i.ask, "image": i.image, "refs": list(i.refs),
             "claim": [key(f) for f in i.claim], "evidence": [key(f) for f in i.evidence]} for i in items]
    return body, fragments


def _canaries(items: list[Obligation], seed: str) -> list[Obligation]:
    pool = [i for i in items if i.kind in CANARY_KINDS]
    if not pool:
        return []
    rng = random.Random(seed)
    out: list[Obligation] = []
    for number in range(max(1, len(pool) // 10)):
        base = rng.choice(pool)
        text = rng.choice(FABRICATED)
        claim = src.Fragment(base.claim[0].id, text, base.claim[0].file)
        target = f"{base.oid.split(':', 1)[1]}+{number + 1}"
        out.append(Obligation(f"{base.kind}:{target}", base.kind, base.layer, base.mode, (claim,), base.evidence,
                              True, None, base.image, ASK[base.kind], digest(base.kind, text, target), base.refs))
    return out


def make_packet(root: Path | str, scope: str = "images", *, limit: int = 40, every_layer: bool = False) -> dict:
    root = Path(root).resolve()
    state = status(root, scope)
    waiting = [o for o in state["open"] if o["action"] == "review"]
    if state["open"] and not every_layer:
        waiting = [o for o in waiting if o["layer"] == state["open"][0]["layer"]]
    wanted = [o["oid"] for o in waiting]
    catalogue = {o.oid: o for o in derive(src.load(root), scope)}
    if not wanted:
        # nothing required is waiting; offer unreviewed taste items so their score can be filled in
        rows = {r["oid"] for r in _lines(home(root) / "verdicts.jsonl") if r.get("oid") in catalogue
                and r.get("hash") == catalogue[r["oid"]].hash}
        wanted = [] if state["open"] else [o.oid for o in catalogue.values() if not o.required and o.oid not in rows]
    chosen = [catalogue[o] for o in wanted]
    chosen.sort(key=lambda o: (o.image or "", o.kind, o.oid))   # one image / one evidence set is read once
    chosen = chosen[:limit]
    if not chosen:
        return {"packet_id": None, "items": [], "next": state["next"]}
    folder = home(root)
    (folder / "packets").mkdir(parents=True, exist_ok=True)
    (folder / "keys").mkdir(exist_ok=True)
    packet_id = f"P{len(list((folder / 'packets').glob('P*.json'))) + 1:03d}"
    traps = _canaries(chosen, f"{packet_id}:{chosen[0].hash}")
    mixed = chosen + traps
    random.Random(packet_id).shuffle(mixed)
    body, fragments = _packet_body(packet_id, mixed)
    packet = {"packet_id": packet_id, "scope": scope, "project": str(root), "items": body, "fragments": fragments}
    (folder / "packets" / f"{packet_id}.json").write_text(json.dumps(packet, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    key = {"scope": scope, "canaries": [_token(packet_id, o.oid) for o in traps],
           "items": {_token(packet_id, o.oid): o.oid for o in chosen}, "hashes": {o.oid: o.hash for o in chosen}}
    (folder / "keys" / f"{packet_id}.json").write_text(json.dumps(key, ensure_ascii=False) + "\n", encoding="utf-8")
    return packet


def _key(root: Path, packet_id: str) -> dict:
    path = home(root) / "keys" / f"{Path(packet_id).name}.json"
    if not path.is_file():
        raise Rejected(f"unknown packet: {packet_id}")
    return json.loads(path.read_text(encoding="utf-8"))


def canary_ids(root: Path | str, packet_id: str) -> list[str]:
    """For tests and audit only; reviewers are never given this."""
    return _key(Path(root).resolve(), packet_id)["canaries"]


def item_names(root: Path | str, packet_id: str) -> dict[str, str]:
    """Packet token → real item id, for reading a review back."""
    return _key(Path(root).resolve(), packet_id)["items"]


def _norm(text: str) -> str:
    return " ".join(str(text).split())


def _check_evidence(item: dict, fragments: dict, verdict: dict) -> None:
    texts = {side: {k: _norm(fragments[k]["text"]) for k in item[side]} for side in ("claim", "evidence")}
    quoted = {"claim": False, "evidence": False}
    entries = verdict.get("evidence") or []
    if not isinstance(entries, list) or not all(isinstance(e, dict) and isinstance(e.get("quote", ""), str) for e in entries):
        raise Rejected(f"{item['oid']}: evidence must be a list of {{fragment_id, quote}}")
    for entry in entries:
        quote = _norm(entry.get("quote", ""))
        fragment = entry.get("fragment_id")
        source = next((texts[s][fragment] for s in texts if fragment in texts[s]), "") if isinstance(fragment, str) else ""
        # short sources ("암전.") may be quoted whole
        if not quote or len(quote.replace(" ", "")) < min(4, len(source.replace(" ", ""))):
            continue
        sides = [s for s in texts if quote in texts[s].get(fragment, "")]
        if not sides:
            raise Rejected(f"{item['oid']}: quote is not in fragment {entry.get('fragment_id')!r}")
        for side in sides:
            quoted[side] = True
    if not quoted["claim"]:
        raise Rejected(f"{item['oid']}: pass needs a verbatim quote from the claim")
    if item["mode"] == "visual":
        if len(_norm(verdict.get("observed", ""))) < 20:
            raise Rejected(f"{item['oid']}: visual pass needs 'observed' (what is in the image, 20+ chars)")
    elif not quoted["evidence"]:
        raise Rejected(f"{item['oid']}: pass needs a verbatim quote from the evidence")


def record(root: Path | str, packet_id: str, submission: dict) -> dict:
    """Validate a whole review batch, then write it. Nothing is written when anything is wrong."""
    root = Path(root).resolve()
    key = _key(root, packet_id)
    if key.get("void"):
        raise Rejected(f"packet {packet_id} is void after a passed canary; make a new one with a new reviewer")
    packet = json.loads((home(root) / "packets" / f"{Path(packet_id).name}.json").read_text(encoding="utf-8"))
    if not isinstance(submission, dict) or not isinstance(submission.get("verdicts"), list):
        raise Rejected('the verdict file must be {"reviewer_mode", "reviewer_id", "verdicts": [...]}')
    mode = submission.get("reviewer_mode")
    if mode not in INDEPENDENT:
        raise Rejected(f"reviewer_mode {mode!r} is not accepted; inline self-review does not count")
    if not str(submission.get("reviewer_id", "")).strip():
        raise Rejected("reviewer_id is required")
    answers = [v for v in submission.get("verdicts") or [] if isinstance(v, dict)]
    verdicts = {v.get("oid"): v for v in answers}
    items = {i["oid"]: i for i in packet["items"]}
    if set(verdicts) != set(items) or len(answers) != len(items):
        raise Rejected(f"answer every item exactly once (missing {sorted(set(items) - set(verdicts))[:5]})")
    if any(not isinstance(v.get("note", ""), str) for v in answers):
        raise Rejected("note must be text")
    fooled = [oid for oid in key["canaries"] if verdicts[oid].get("verdict") != "fail"]
    if fooled:
        key["void"] = True
        (home(root) / "keys" / f"{Path(packet_id).name}.json").write_text(json.dumps(key, ensure_ascii=False) + "\n",
                                                                          encoding="utf-8")
        raise Rejected(f"canary passed: {len(fooled)} invented claim(s) were not failed; the whole batch is void")
    current = {o.oid: o.hash for o in derive(src.load(root), key["scope"])}
    if any(current.get(oid) != value for oid, value in key["hashes"].items()):
        raise Rejected("artifacts changed after the packet was made; make a new packet")
    rows = []
    for token, oid in key["items"].items():
        value, verdict, item = key["hashes"][oid], verdicts[token], items[token]
        word = verdict.get("verdict")
        if not all(isinstance(verdict.get(k, ""), str) for k in ("note", "observed")):
            raise Rejected(f"{oid}: note and observed must be text")
        if word not in ("pass", "fail", "not_applicable"):
            raise Rejected(f"{oid}: verdict must be pass, fail or not_applicable")
        if word == "pass":
            _check_evidence(item, packet["fragments"], verdict)
        elif not _norm(verdict.get("note", "")):
            raise Rejected(f"{oid}: {word} needs a note saying why")
        if word == "not_applicable" and item["kind"] not in NA_KINDS:
            raise Rejected(f"{oid}: not_applicable is not allowed for {item['kind']}")
        rows.append({"oid": oid, "hash": value, "verdict": word, "reviewer_mode": mode,
                     "reviewer_id": submission["reviewer_id"], "packet": packet_id,
                     "evidence": verdict.get("evidence") or [], "observed": verdict.get("observed", ""),
                     "note": verdict.get("note", "")})
    for row in rows:
        append_verdict(root, row)
    return record_history(root, key["scope"])


def accept(root: Path | str, oid: str, quote: str, scope: str = "images") -> dict:
    """The user's own decision to ship an open item. Kept apart from pass and bound to this content."""
    root = Path(root).resolve()
    if not quote.strip():
        raise Rejected("accept needs the user's words")
    item = next((o for o in derive(src.load(root), scope) if o.oid == oid), None)
    if item is None:
        raise Rejected(f"unknown item: {oid}")
    append_verdict(root, {"oid": oid, "hash": item.hash, "verdict": "accept", "reviewer_mode": "human", "note": quote})
    return record_history(root, scope)


def blockers(root: Path | str, scope: str) -> list[str]:
    """Stage-gate messages; empty when every required item is closed."""
    state = status(root, scope)
    if not state["open"]:
        return []
    ask = f", {len(state['escalated'])} need a user decision" if state["escalated"] else ""
    return [f"consistency {scope}: {state['score']}% — {len(state['open'])} open{ask} "
            f"(first: {state['open'][0]['oid']}); run consistency.py next"]
