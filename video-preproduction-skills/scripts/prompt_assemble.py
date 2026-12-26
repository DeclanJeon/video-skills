#!/usr/bin/env python3
"""Universal Preproduction-to-VPR Prompt Assembler CLI (DES-07 / DES-47).

  plan   dry-run harvest and GEN grouping summary
  build  write VPR-nn.md + VPR-nn.map.json + batch.json (+ compiled model outputs)
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from cp2.prompt_assemble import assemble_project_prompts


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    for name in ('plan', 'build'):
        p = sub.add_parser(name)
        p.add_argument('--project', type=Path, required=True)
        p.add_argument('--model', default=None, help='Target video model ID (defaults to index-header target_model, else generic)')
        p.add_argument('--lang', choices=('ko', 'en'), default='en', help='Video generation prompts are always compiled in English (en)')
        p.add_argument('--audio-path', choices=('native', 'separate', 'hybrid', 'silent'), default=None)
        p.add_argument('--out-dir', type=Path, default=None)
        p.add_argument('--max-duration', type=float, default=15.0)
        p.add_argument('--max-images', type=int, default=6)
        p.add_argument('--max-audio', type=int, default=2)
        p.add_argument('--host', default='auto', help='Host surface recipe (auto|dreamina_canvas|newtake_canvas|gemflow_flow|elevenlabs_flow|comfyui_graph|standard_api)')
        p.add_argument('--paradigm', default='auto', help='Conditioning paradigm override (auto|t2v|i2v|flf2v|keyframe_multi|r2v)')
        p.add_argument('--emit-canvas-graph', action='store_true', help='Always emit canvas-graph-v1.json even for flat_call hosts')
        p.add_argument('--json', action='store_true', dest='as_json')
    args = ap.parse_args(argv)
    res = assemble_project_prompts(
        args.project,
        target_model=args.model,
        out_dir=args.out_dir,
        prompt_language=args.lang,
        audio_path=args.audio_path,
        max_duration_s=args.max_duration,
        max_images=args.max_images,
        max_audio=args.max_audio,
        host=args.host,
        requested_paradigm=args.paradigm,
        emit_canvas_graph=args.emit_canvas_graph,
        write_files=(args.cmd == 'build'),
    )
    if args.as_json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        print(f"{args.cmd}: {res['gen_count']} GEN packet(s) for model={res['target_model']}")
        for p in res['packets']:
            print(f"  {p['gen']}: {len(p['cuts'])} cut(s), {p['duration_s']}s -> {p['vpr_path']}")
        for w in res.get('warnings') or []:
            print(f'WARN {w}', file=sys.stderr)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
