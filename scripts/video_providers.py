#!/usr/bin/env python3
"""Detect installed video providers and record which one the USER chose.

detect            list providers found on this machine (CLI on PATH or MCP registered) + other
select            record the user's choice with their own words
check             exit 1 until a choice exists
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
import tomllib
from datetime import datetime, timezone
from pathlib import Path

REGISTRY = Path(__file__).resolve().parents[1] / "references" / "video-provider-registry.json"
SELECTION = "00_brief/video-provider.json"
MCP_CONFIGS = (
    ("claude", ".claude.json"),
    ("pi", ".pi/agent/mcp.json"),
    ("gemini", ".gemini/settings.json"),
    ("antigravity", ".gemini/config/mcp_config.json"),
    ("opencode", ".config/opencode/opencode.json"),
    ("cursor", ".cursor/mcp.json"),
    ("codex", ".codex/config.toml"),
)


class ProviderNotSelected(Exception):
    pass


def registry() -> list[dict]:
    return json.loads(REGISTRY.read_text(encoding="utf-8"))["providers"]


def mcp_servers(home: Path) -> dict[str, tuple[str, list[str]]]:
    """lowercase server name -> (original name, hosts that register it)"""
    found: dict[str, tuple[str, list[str]]] = {}
    for host, relative in MCP_CONFIGS:
        path = home / relative
        if not path.is_file():
            continue
        try:
            text = path.read_text(encoding="utf-8")
            data = tomllib.loads(text) if path.suffix == ".toml" else json.loads(text)
        except (OSError, ValueError) as error:
            print(f"warning: cannot read {path}: {error}", file=sys.stderr)
            continue
        for name in data.get("mcpServers") or data.get("mcp_servers") or data.get("mcp") or {}:
            found.setdefault(name.lower(), (name, []))[1].append(host)
    return found


def detect(home: Path | None = None, which=shutil.which) -> list[dict]:
    servers = mcp_servers(home or Path.home())
    result = []
    for provider in registry():
        via = [f"cli:{c}" for c in provider["cli"] if which(c)]
        via += [f"mcp:{servers[m][0]} ({', '.join(servers[m][1])})" for m in provider["mcp"] if m in servers]
        if via:
            result.append({"id": provider["id"], "label": provider["label"], "via": via})
    result.append({"id": "other", "label": "Other (직접 입력: 웹 서비스·다른 도구)", "via": []})
    return result


def select(project: Path, provider: str, quote: str, name: str = "") -> dict:
    if not quote.strip():
        raise ValueError("--quote에 사용자가 고른 말을 그대로 적어야 합니다")
    if provider != "other" and provider not in {p["id"] for p in registry()}:
        raise ValueError(f"목록에 없는 프로바이더: {provider} (other + --name 사용)")
    if provider == "other" and not name.strip():
        raise ValueError("other는 --name이 필요합니다")
    record = {"provider": provider, "name": name.strip(), "user_quote": quote.strip(),
              "selected_at": datetime.now(timezone.utc).isoformat()}
    path = Path(project) / SELECTION
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
    return record


def require_selection(project: Path) -> dict:
    path = Path(project) / SELECTION
    try:
        record = json.loads(path.read_text(encoding="utf-8"))
        if record["provider"] and record["user_quote"]:
            return record
    except (OSError, ValueError, KeyError, TypeError):
        pass
    raise ProviderNotSelected(
        "영상 프로바이더가 선택되지 않았습니다. `python3 scripts/video_providers.py detect`의 목록을 "
        "사용자에게 보여 주고, 고른 값을 `select`로 기록하세요. 에이전트가 대신 고르지 않습니다.")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("detect").add_argument("--json", action="store_true")
    chosen = sub.add_parser("select")
    chosen.add_argument("--project", type=Path, required=True)
    chosen.add_argument("--provider", required=True)
    chosen.add_argument("--quote", required=True)
    chosen.add_argument("--name", default="")
    sub.add_parser("check").add_argument("--project", type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.command == "detect":
            found = detect()
            if args.json:
                print(json.dumps(found, ensure_ascii=False, indent=2))
            else:
                print("어느 영상 프로바이더를 쓸까요? (설치·등록 감지 결과이며 로그인·잔액은 미확인)")
                for number, p in enumerate(found, 1):
                    print(f"{number}. {p['label']}" + (f"  — {'; '.join(p['via'])}" if p["via"] else ""))
        elif args.command == "select":
            print(json.dumps(select(args.project, args.provider, args.quote, args.name), ensure_ascii=False))
        else:
            print(json.dumps(require_selection(args.project), ensure_ascii=False))
    except (ProviderNotSelected, ValueError) as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
