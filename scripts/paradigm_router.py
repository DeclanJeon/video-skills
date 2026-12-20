#!/usr/bin/env python3
"""Universal Conditioning Paradigm Router CLI (DES-47).

  detect  resolve execution topology & supported paradigms for a model/host/probe
  plan    analyze a project's board + panels and emit keyframe-plan-v1.json
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [
    str(ROOT / 'scripts'),
    str(ROOT / 'video-preproduction-skills' / 'scripts'),
]

import provider_doc_sync as doc_sync  # noqa: E402
from cp2 import model_facts as mf_mod  # noqa: E402
from cp2.paradigm_router import discover_cut_panels, resolve_surface, route_board_paradigms  # noqa: E402


def _read_json(path: Path | None) -> dict[str, Any] | None:
    if path is None or not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
        return data if isinstance(data, dict) else None
    except (OSError, json.JSONDecodeError):
        return None


def _load_profile(model_id: str) -> dict[str, Any] | None:
    try:
        _, profile = doc_sync.resolve_provider(model_id)
        return profile
    except KeyError:
        return None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest='cmd', required=True)

    p_det = sub.add_parser('detect')
    p_det.add_argument('--model', default='generic')
    p_det.add_argument('--host', default='auto')
    p_det.add_argument('--probe-json', type=Path, default=None)
    p_det.add_argument('--json', action='store_true')

    p_plan = sub.add_parser('plan')
    p_plan.add_argument('--project', type=Path, required=True)
    p_plan.add_argument('--model', default=None)
    p_plan.add_argument('--host', default='auto')
    p_plan.add_argument('--paradigm', default='auto')
    p_plan.add_argument('--probe-json', type=Path, default=None)
    p_plan.add_argument('--preprod', action='store_true')
    p_plan.add_argument('--write', action='store_true')
    p_plan.add_argument('--out', type=Path, default=None)
    p_plan.add_argument('--json', action='store_true')

    args = parser.parse_args(argv)
    probe = _read_json(args.probe_json)

    if args.cmd == 'detect':
        profile = _load_profile(args.model)
        surf = resolve_surface(args.model, host=args.host, model_profile=profile, live_probe=probe, repo_root=ROOT)
        print(json.dumps(surf, ensure_ascii=False, indent=2))
        return 0

    project = args.project.resolve()
    header = _read_json(project / '04_board' / 'index-header.json') or {}
    model_id = args.model or str(header.get('target_model') or 'generic')
    profile = _load_profile(model_id)
    facts_ref = header.get('model_facts_ref')
    facts = None
    if isinstance(facts_ref, str) and (project / facts_ref).is_file():
        facts = mf_mod.load(project / facts_ref)

    surf = resolve_surface(model_id, host=args.host, model_profile=profile, model_facts=facts, live_probe=probe, header=header, repo_root=ROOT)
    board_path = project / '04_board' / 'index.csv'
    board_rows: list[dict[str, Any]] = []
    if board_path.is_file():
        with board_path.open(newline='', encoding='utf-8-sig') as f:
            board_rows = [r for r in csv.DictReader(f) if (r.get('cut') or '').strip()]

    ledger_doc = _read_json(project / 'ledger.json') or {}
    ledger_refs: dict[str, dict[str, Any]] = {}
    for aid, versions in (ledger_doc.get('artifacts') or {}).items():
        if isinstance(versions, list) and versions:
            cur = [v for v in versions if isinstance(v, dict) and v.get('status') == 'current']
            if cur and cur[-1].get('path'):
                ledger_refs[str(aid)] = {'asset': f"{aid}@v{cur[-1]['version']}", 'path': str(cur[-1]['path'])}

    panels = discover_cut_panels(project, board_rows, ledger_refs)
    has_refs = any(k.startswith(('REF-CHR-', 'REF-LOC-')) for k in ledger_refs)
    plan = route_board_paradigms(
        board_rows,
        surf,
        panels_by_cut=panels,
        has_identity_or_loc_refs=has_refs,
        preprod_plan=args.preprod,
        requested_paradigm=args.paradigm,
    )
    if args.write:
        dest = args.out or (project / '06_prompt' / 'keyframe-plan-v1.json')
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(json.dumps(plan, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        plan['written_to'] = str(dest)

    if args.json:
        print(json.dumps(plan, ensure_ascii=False, indent=2))
    else:
        print(f"Host={plan['host']} ({plan['topology']}) Model={plan['target_model']} Modes={plan['effective_paradigms']}")
        print(f"Counts: {plan['paradigm_counts']} | Shared boundaries: {len(plan['shared_boundaries'])} | P5 extra panels: {len(plan['p5_additional_panels_needed'])}")
        for d in plan['cut_decisions']:
            print(f"  {d['cut']}: {d['paradigm']} ({d['prompt_style']}) [{d['reason']}]")
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
