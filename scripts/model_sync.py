#!/usr/bin/env python3
"""Higgsfield 영상 모델 목록·제원 → 모델 카드 (DES-93). 매일 09:00 systemd timer가 실행한다.

  model_sync.py                 조회 후 반영
  model_sync.py --from-file F   저장된 목록(JSON 배열)으로 반영
  model_sync.py --dry-run       바뀔 내용만 출력

종료 코드: 0 정상 · 1 조회 실패 · 2 차단/보류 있음
LLM을 호출하지 않고 크레딧을 쓰지 않는다. 커밋·푸시하지 않는다.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import model_cards as mc  # noqa: E402

URL = "https://mcp.higgsfield.ai/mcp"
CHANGELOG = mc.ROOT / "CHANGELOG.jsonl"
STATE = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state") / "video-skills/model-sync"
MIN_RATIO, MAX_REMOVED, MIN_FIRST = 0.8, 5, 20


def _token() -> str:
    pi = os.environ.get("PI_BIN") or shutil.which("pi")
    if pi:  # pi가 접속하면서 만료된 토큰을 갱신한다
        env = {**os.environ, "PATH": f"{Path(pi).parent}:{os.environ.get('PATH', '')}"}
        subprocess.run([pi, "mcp", "list", "--json"], capture_output=True, timeout=180, env=env, cwd=str(Path.home()), check=False)
    auth = json.loads((Path.home() / ".pi/agent/mcp-auth.json").read_text(encoding="utf-8"))
    entry = next(v for k, v in auth.items() if k.startswith("mcp__higgsfield|"))
    if entry.get("tokensExpireAt", 0) / 1000 < time.time():
        raise RuntimeError("Higgsfield 토큰 만료: `pi mcp login higgsfield` 필요")
    return entry["tokens"]["access_token"]


def fetch() -> list[dict]:
    headers = {"Authorization": f"Bearer {_token()}", "Content-Type": "application/json",
               "Accept": "application/json, text/event-stream", "User-Agent": "video-skills-model-sync/1"}

    def rpc(body: dict) -> dict:
        req = urllib.request.Request(URL, json.dumps(body).encode(), headers)
        with urllib.request.urlopen(req, timeout=90) as res:
            if res.headers.get("Mcp-Session-Id"):
                headers["Mcp-Session-Id"] = res.headers["Mcp-Session-Id"]
            text = res.read().decode()
        if text.startswith(("event:", "data:")):
            text = [ln[5:] for ln in text.splitlines() if ln.startswith("data:")][-1]
        return json.loads(text) if text.strip() else {}

    rpc({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
        "protocolVersion": "2025-03-26", "capabilities": {}, "clientInfo": {"name": "video-skills-model-sync", "version": "1"}}})
    rpc({"jsonrpc": "2.0", "method": "notifications/initialized"})
    items, after = [], None
    for _ in range(20):
        args = {"action": "list", "type": "video", "limit": 100, **({"after": after} if after else {})}
        result = rpc({"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "models_explore", "arguments": args}})["result"]
        if result.get("isError"):
            raise RuntimeError(str(result.get("content"))[:300])
        data = result.get("structuredContent") or json.loads(result["content"][0]["text"])
        items += data["items"]
        if not data.get("has_more"):
            return items
        after = data["next_page_token"]
    raise RuntimeError("models_explore pagination did not finish")


def _flat(value, prefix="") -> dict:
    if isinstance(value, dict):
        out = {}
        for k, v in value.items():
            out.update(_flat(v, f"{prefix}{k}."))
        return out or {prefix[:-1]: {}}
    return {prefix[:-1]: value}


def diff(old: dict, new: dict) -> dict:
    a, b = _flat(old), _flat(new)
    return {k: [a.get(k), b.get(k)] for k in sorted(set(a) | set(b)) if a.get(k) != b.get(k)}


def risk(old: dict, new: dict, family: dict) -> list[str]:
    """자동 반영하면 안 되는 이유."""
    reasons = [f"방식이 요구하는 {c} 없음" for c in mc.conflicts(new, family)]
    if old.get("duration") and not new.get("duration"):
        reasons.append("duration 제원을 읽을 수 없음")
    for role, limits in (old.get("roles") or {}).items():
        if "max" in limits and role in new.get("roles", {}) and "max" not in new["roles"][role]:
            reasons.append(f"{role} 최대 장수를 읽을 수 없음")
    return reasons


def _write(path: Path, data: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", dir=path.parent, delete=False, encoding="utf-8") as tmp:
        tmp.write(data)
    os.chmod(tmp.name, 0o644)
    os.replace(tmp.name, path)


def apply(items: list[dict], *, cards_dir: Path = mc.CARDS, changelog: Path = CHANGELOG, state_dir: Path = STATE,
          now: str | None = None, dry_run: bool = False) -> dict:
    now = now or datetime.now().astimezone().isoformat(timespec="seconds")
    run = now[:19].replace("-", "").replace(":", "")
    families = mc.load_families()
    old = mc.load_cards(cards_dir)
    fresh = {i["id"]: i for i in items if i.get("output_type", "video") == "video"}
    active = [m for m, c in old.items() if c["status"] == "active"]
    entries, writes, held = [], {}, {}

    def entry(model, change, status="applied", fields=None, reason=""):
        entries.append({"v": 1, "ts": now, "run": run, "model": model, "change": change, "status": status,
                        "fields": fields or {}, "reason": reason})

    removed = [m for m in active if m not in fresh]
    blocked = None
    if not active and len(fresh) < MIN_FIRST:
        blocked = f"모델 {len(fresh)}개만 조회됨(최초 최소 {MIN_FIRST})"
    elif active and (len(fresh) < MIN_RATIO * len(active) or len(removed) > max(MAX_REMOVED, len(active) // 10)):
        blocked = f"목록 급감: 조회 {len(fresh)} / 기존 {len(active)}, 사라짐 {len(removed)}"
    last_path = state_dir / "last-run.json"
    last = json.loads(last_path.read_text(encoding="utf-8")) if last_path.is_file() else {}

    if blocked:
        if last.get("blocked_run") != blocked:
            entry("*", "blocked_run", "blocked", reason=blocked)
    else:
        for mid, item in fresh.items():
            family = mc.family_for(mid, families)
            spec = mc.parse_spec(item)
            card = {"id": mid, "name": item.get("name", mid), "provider": item.get("provider_name", ""),
                    "family": family, "status": "active", "spec": spec, "updated": now}
            prev = old.get(mid)
            if prev is None:
                reasons = [f"방식이 요구하는 {c} 없음" for c in mc.conflicts(spec, families[family])]
                if reasons:
                    card["family"] = "generic"
                writes[mid] = card
                note = "; ".join(reasons) or ("방식 미지정: generic, 검토 필요" if family == "generic" else "")
                entry(mid, "added", reason=note)
                continue
            changes = diff(prev["spec"], spec)
            if prev["status"] == "removed":
                writes[mid] = card
                entry(mid, "restored", fields=changes)
                continue
            if family != prev["family"] and not mc.conflicts(spec, families[family]):
                changes["family"] = [prev["family"], family]
            else:
                card["family"] = family = prev["family"]
            reasons = risk(prev["spec"], spec, families[family])
            if reasons:
                held[mid] = "; ".join(reasons)
                if prev.get("held") != held[mid]:
                    writes[mid] = {**prev, "held": held[mid], "pending_spec": spec}
                    entry(mid, "held", "blocked", changes, held[mid])
                continue
            if changes or prev.get("held") or (prev["name"], prev["provider"]) != (card["name"], card["provider"]):
                writes[mid] = card
                if changes:
                    entry(mid, "changed", fields=changes)
        for mid in removed:
            writes[mid] = {**old[mid], "status": "removed", "updated": now}
            entry(mid, "removed")

    summary = {"ts": now, "fetched": len(fresh), "cards": len(set(old) | set(writes)), "blocked_run": blocked,
               "held": held, "changes": entries, "exit": 2 if blocked or held else 0}
    if dry_run:
        return summary
    for mid, card in writes.items():
        _write(cards_dir / f"{mid}.json", json.dumps(card, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    if entries:
        changelog.parent.mkdir(parents=True, exist_ok=True)
        with changelog.open("a", encoding="utf-8") as f:
            f.writelines(json.dumps(e, ensure_ascii=False) + "\n" for e in entries)
    _write(last_path, json.dumps(summary, ensure_ascii=False, indent=2) + "\n")
    return summary


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--from-file", type=Path, default=None)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)
    try:
        if args.from_file:
            data = json.loads(args.from_file.read_text(encoding="utf-8"))
            items = data["items"] if isinstance(data, dict) else data
        else:
            for attempt in range(3):
                try:
                    items = fetch()
                    break
                except Exception:
                    if attempt == 2:
                        raise
                    time.sleep(60)
    except Exception as exc:  # 조회 실패는 카드를 바꾸지 않는다
        print(f"FETCH FAILED: {type(exc).__name__}: {exc}", file=sys.stderr)
        _write(STATE / "last-error.json", json.dumps({"ts": datetime.now().astimezone().isoformat(timespec="seconds"),
                                                      "error": f"{type(exc).__name__}: {exc}"}, ensure_ascii=False) + "\n")
        return 1
    res = apply(items, dry_run=args.dry_run)
    print(f"{res['ts']} fetched={res['fetched']} cards={res['cards']} changes={len(res['changes'])} "
          f"held={len(res['held'])} blocked_run={res['blocked_run'] or '-'}")
    for e in res["changes"]:
        print(f"  {e['status']:8} {e['change']:11} {e['model']} {e['reason']} {json.dumps(e['fields'], ensure_ascii=False) if e['fields'] else ''}")
    return res["exit"]


if __name__ == "__main__":
    raise SystemExit(main())
