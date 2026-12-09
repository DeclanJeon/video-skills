#!/usr/bin/env python3
"""Model-facts registry CLI (enhancement W2).

  init    write an empty template facts file (facts are filled at verification time)
  check   report per-field effective status, expiry and submission-blocking gaps
  quanta  validate clip durations against verified duration_quanta
          (--project reads 04_board/index-header.json model_facts_ref + index.csv durations)

Never contacts a provider; verification itself (doc read / experiment) is a human+agent task.
"""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "video-preproduction-skills" / "scripts"))

from cp2 import model_facts  # noqa: E402


def _project_facts(project: Path) -> tuple[dict, Path]:
    header = json.loads((project / "04_board/index-header.json").read_text(encoding="utf-8"))
    ref = header.get("model_facts_ref")
    if not isinstance(ref, str) or not ref:
        raise ValueError("04_board/index-header.json has no model_facts_ref")
    path = project / ref
    return model_facts.load(path), path


def _board_durations(project: Path) -> list[float]:
    index = project / "04_board/index.csv"
    durations = []
    with index.open(newline="", encoding="utf-8-sig") as handle:
        for row in csv.DictReader(handle):
            found = False
            for key in ("duration_s", "dur_s", "seconds"):
                value = row.get(key)
                if value:
                    try:
                        durations.append(float(value))
                        found = True
                    except ValueError:
                        pass
                    break
            if not found and row.get("t_start") and row.get("t_end"):
                try:
                    dur = float(row["t_end"]) - float(row["t_start"])
                    if dur > 0:
                        durations.append(dur)
                except ValueError:
                    pass
    return durations


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)
    init = sub.add_parser("init")
    init.add_argument("--out", type=Path, required=True)
    init.add_argument("--model")
    chk = sub.add_parser("check")
    chk.add_argument("--file", type=Path)
    chk.add_argument("--project", type=Path)
    qua = sub.add_parser("quanta")
    qua.add_argument("--file", type=Path)
    qua.add_argument("--project", type=Path)
    qua.add_argument("--durations", help="comma-separated seconds; omit with --project to read the board")
    args = parser.parse_args(argv)
    try:
        if args.cmd == "init":
            if args.out.exists():
                raise ValueError(f"{args.out} already exists; refusing to overwrite facts")
            template = json.loads(json.dumps(model_facts.TEMPLATE))
            if args.model:
                template["model"] = args.model
            args.out.parent.mkdir(parents=True, exist_ok=True)
            args.out.write_text(json.dumps(template, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            print(json.dumps({"ok": True, "path": str(args.out)}, ensure_ascii=False))
            return 0
        if args.cmd == "check":
            if args.project:
                facts_file, path = _project_facts(args.project.resolve(strict=True))
                out = model_facts.check_file(path)
            elif args.file:
                out = model_facts.check_file(args.file)
            else:
                raise ValueError("check needs --file or --project")
            print(json.dumps(out, ensure_ascii=False, indent=2))
            return 0 if out["ok"] else 1
        if args.project:
            project = args.project.resolve(strict=True)
            facts_file, _ = _project_facts(project)
            durations = ([float(x) for x in args.durations.split(",") if x.strip()]
                         if args.durations else _board_durations(project))
        elif args.file:
            facts_file = model_facts.load(args.file)
            if not args.durations:
                raise ValueError("quanta with --file needs --durations")
            durations = [float(x) for x in args.durations.split(",") if x.strip()]
        else:
            raise ValueError("quanta needs --file or --project")
        problems = model_facts.quanta_violations(facts_file, durations)
        print(json.dumps({"ok": not problems, "violations": problems,
                          "checked": len(durations)}, ensure_ascii=False, indent=2))
        return 0 if not problems else 1
    except (OSError, ValueError) as error:
        print(json.dumps({"ok": False, "error": str(error)}, ensure_ascii=False), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
