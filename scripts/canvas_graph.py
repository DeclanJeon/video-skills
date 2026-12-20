#!/usr/bin/env python3
"""Universal Canvas Graph CLI (DES-47): build, validate, and transpile node-graph workflows."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [
    str(ROOT / "video-production-skills"),
    str(ROOT / "video-preproduction-skills" / "scripts"),
]

from production.canvas_graph import (  # noqa: E402
    CanvasGraph,
    build_canvas_graph,
    transpile_canvas_graph,
    validate_canvas_graph,
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_b = sub.add_parser("build")
    p_b.add_argument("--project", type=Path, required=True)
    p_b.add_argument("--host", required=True)
    p_b.add_argument("--model", default=None)
    p_b.add_argument("--manifest", type=Path, default=None)
    p_b.add_argument("--out", type=Path, default=None)
    p_b.add_argument("--json", action="store_true")

    p_v = sub.add_parser("validate")
    p_v.add_argument("--graph", type=Path, required=True)
    p_v.add_argument("--json", action="store_true")

    p_t = sub.add_parser("transpile")
    p_t.add_argument("--graph", type=Path, required=True)
    p_t.add_argument("--canvas-project-id", default="<CANVAS_PROJECT_ID>")
    p_t.add_argument("--out", type=Path, default=None)
    p_t.add_argument("--json", action="store_true")

    args = parser.parse_args(argv)
    if args.cmd == "build":
        graph = build_canvas_graph(
            args.project,
            host=args.host,
            target_model=args.model,
            manifest_path=args.manifest,
        )
        validate_canvas_graph(graph)
        text = graph.model_dump_json(indent=2) + "\n"
        if args.out:
            args.out.parent.mkdir(parents=True, exist_ok=True)
            args.out.write_text(text, encoding="utf-8")
        print(text if args.json or not args.out else json.dumps({"ok": True, "out": str(args.out), "nodes": len(graph.nodes), "edges": len(graph.edges), "waves": len(graph.execution_waves)}, ensure_ascii=False))
        return 0

    if args.cmd == "validate":
        graph = CanvasGraph.model_validate_json(args.graph.read_bytes())
        validate_canvas_graph(graph)
        print(json.dumps({"ok": True, "host": graph.host, "nodes": len(graph.nodes), "edges": len(graph.edges), "waves": len(graph.execution_waves)}, ensure_ascii=False))
        return 0

    graph = CanvasGraph.model_validate_json(args.graph.read_bytes())
    plan = transpile_canvas_graph(graph, canvas_project_id=args.canvas_project_id)
    text = json.dumps(plan, ensure_ascii=False, indent=2) + "\n"
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text, encoding="utf-8")
    print(text if args.json or not args.out else json.dumps({"ok": True, "out": str(args.out), "format": plan.get("format")}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
