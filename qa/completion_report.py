#!/usr/bin/env python3
"""Compute video-skills completion progress from the tracked weighted task ledger."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_FILE = ROOT / "qa" / "completion-progress.json"
STATUSES = {"pending", "in_progress", "done", "blocked_external", "obsolete"}


def fail(message: str) -> int:
    print(f"completion-progress error: {message}", file=sys.stderr)
    return 2


def load(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"cannot read ledger: {exc}") from exc
    if not isinstance(data, dict):
        raise ValueError("ledger root must be an object")
    if data.get("format") != "completion-progress/1":
        raise ValueError("format must be completion-progress/1")
    if not isinstance(data.get("tasks"), list) or not data["tasks"]:
        raise ValueError("tasks must be a non-empty list")
    if not isinstance(data.get("streams"), dict) or not data["streams"]:
        raise ValueError("streams must be a non-empty object")
    return data


def validate(data: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    tasks = data["tasks"]
    streams = data["streams"]
    ids: set[str] = set()
    total = 0.0
    by_stream: dict[str, float] = {}
    for index, task in enumerate(tasks):
        where = task.get("id", f"task[{index}]") if isinstance(task, dict) else f"task[{index}]"
        if not isinstance(task, dict):
            errors.append(f"{where}: task must be an object")
            continue
        tid = task.get("id")
        if not isinstance(tid, str) or not tid:
            errors.append(f"{where}: id is required")
        elif tid in ids:
            errors.append(f"{tid}: duplicate id")
        else:
            ids.add(tid)
        stream = task.get("stream")
        if stream not in streams:
            errors.append(f"{tid}: unknown stream {stream!r}")
        status = task.get("status")
        if status not in STATUSES:
            errors.append(f"{tid}: unknown status {status!r}")
        weight = task.get("weight")
        if not isinstance(weight, (int, float)) or isinstance(weight, bool) or weight <= 0:
            errors.append(f"{tid}: weight must be a positive number")
        else:
            total += float(weight)
            if isinstance(stream, str):
                by_stream[stream] = by_stream.get(stream, 0.0) + float(weight)
        if not isinstance(task.get("title"), str) or not task["title"]:
            errors.append(f"{tid}: title is required")
        if not isinstance(task.get("done_when"), str) or not task["done_when"]:
            errors.append(f"{tid}: done_when is required")
        if not isinstance(task.get("evidence"), list):
            errors.append(f"{tid}: evidence must be a list")
    if round(total, 6) != 100.0:
        errors.append(f"total weight must be 100, got {total:g}")
    for stream, info in streams.items():
        if not isinstance(info, dict):
            errors.append(f"stream {stream}: must be an object")
            continue
        declared = info.get("weight")
        if not isinstance(declared, (int, float)) or isinstance(declared, bool):
            errors.append(f"stream {stream}: numeric weight is required")
        elif round(by_stream.get(stream, 0.0), 6) != round(float(declared), 6):
            errors.append(
                f"stream {stream}: declared weight {declared:g} does not match task sum {by_stream.get(stream, 0.0):g}"
            )
    return errors


def summarize(data: dict[str, Any]) -> dict[str, Any]:
    tasks = data["tasks"]
    total = sum(float(t["weight"]) for t in tasks)
    done = sum(float(t["weight"]) for t in tasks if t["status"] == "done")
    in_progress = sum(float(t["weight"]) for t in tasks if t["status"] == "in_progress")
    pending = sum(float(t["weight"]) for t in tasks if t["status"] == "pending")
    blocked = sum(float(t["weight"]) for t in tasks if t["status"] == "blocked_external")
    obsolete = sum(float(t["weight"]) for t in tasks if t["status"] == "obsolete")
    next_tasks = [t for t in tasks if t["status"] in {"in_progress", "pending"}]
    by_stream: dict[str, dict[str, float]] = {}
    for stream in data["streams"]:
        rows = [t for t in tasks if t["stream"] == stream]
        by_stream[stream] = {
            "weight": sum(float(t["weight"]) for t in rows),
            "done": sum(float(t["weight"]) for t in rows if t["status"] == "done"),
        }
    return {
        "percent": round(done / total * 100.0, 1) if total else 0.0,
        "total_weight": int(total) if total.is_integer() else total,
        "done_weight": int(done) if done.is_integer() else done,
        "in_progress_weight": int(in_progress) if in_progress.is_integer() else in_progress,
        "pending_weight": int(pending) if pending.is_integer() else pending,
        "blocked_external_weight": int(blocked) if blocked.is_integer() else blocked,
        "obsolete_weight": int(obsolete) if obsolete.is_integer() else obsolete,
        "task_counts": {status: sum(1 for t in tasks if t["status"] == status) for status in sorted(STATUSES)},
        "streams": by_stream,
        "next_tasks": [
            {"id": t["id"], "stream": t["stream"], "title": t["title"], "weight": t["weight"], "status": t["status"]}
            for t in next_tasks[:8]
        ],
    }


def text_report(data: dict[str, Any], summary: dict[str, Any]) -> str:
    lines = [
        f"completion: {summary['percent']:.1f}% ({summary['done_weight']}/{summary['total_weight']} weighted points)",
        f"updated: {data.get('updated', '(missing)')}",
        "streams:",
    ]
    for stream, info in data["streams"].items():
        agg = summary["streams"][stream]
        pct = agg["done"] / agg["weight"] * 100.0 if agg["weight"] else 0.0
        lines.append(f"  {stream} {agg['done']:g}/{agg['weight']:g} ({pct:.1f}%) — {info.get('title', '')}")
    done_tasks = [t for t in data["tasks"] if t["status"] == "done"]
    lines.append("completed tasks:")
    if not done_tasks:
        lines.append("  none")
    for task in done_tasks[:8]:
        lines.append(f"  {task['id']} (+{task['weight']:g}) {task['title']}")
    lines.append("next tasks:")
    if not summary["next_tasks"]:
        lines.append("  none — scoring scope complete")
    for task in summary["next_tasks"]:
        lines.append(f"  {task['id']} [{task['status']}] (+{task['weight']:g}) {task['title']}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--file", type=Path, default=DEFAULT_FILE)
    parser.add_argument("--format", choices=("text", "json"), default="text")
    args = parser.parse_args(argv)
    try:
        data = load(args.file)
        errors = validate(data)
    except ValueError as exc:
        return fail(str(exc))
    if errors:
        return fail("; ".join(errors))
    summary = summarize(data)
    if args.format == "json":
        print(json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True))
    else:
        print(text_report(data, summary))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
