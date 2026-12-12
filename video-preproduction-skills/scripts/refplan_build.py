#!/usr/bin/env python3
"""Build the reference plan of one GEN from the preproduction material (DES-49).

  refplan_build.py --project P --gen GEN-01 --model happywan --mode r2v --out P/06_prompt/VPR-01.refplan.json

Reads the board rows of the GEN (04_board/index.csv), the storyboard sheet cells (05_sheet/SHT-*.cells.json),
the project's reference catalog (06_prompt/reference-catalog.json) and the verified reference caps of the
model (06_prompt/model-facts/<model>.json). Writes a DES-37 reference plan with the chosen slots, a decision for
every storyboard panel and the frozen upload order. Never calls a provider and never spends credits.

Exit codes: 0 planned, 1 the GEN does not fit the caps (split it), 2 input error, 3 caps unverified.
"""
import argparse
import csv
import json
import sys
from pathlib import Path

from cp2.ledger import Ledger
from cp2.model_facts import effective_status
from cp2.refplanner import PlanError, base, panel_ids, plan_references, upload_order


def load_rows(project: Path, gen: str) -> list[dict]:
    with (project / '04_board' / 'index.csv').open(newline='', encoding='utf-8-sig') as stream:
        return [r for r in csv.DictReader(stream) if base(r.get('gen')) == gen]


def load_caps(project: Path, model: str, mode: str) -> dict | None:
    file = project / '06_prompt' / 'model-facts' / f'{model}.json'
    if not file.is_file():
        return None
    fact = (json.loads(file.read_text(encoding='utf-8')).get('facts') or {}).get('mode_reference_caps')
    if not isinstance(fact, dict) or effective_status(fact, 30) != 'verified':
        return None
    caps = (fact.get('value') or {}).get(mode)
    return caps if isinstance(caps, dict) else None


def sheet_cells(project: Path) -> dict[str, dict]:
    cells: dict[str, dict] = {}
    for file in sorted((project / '05_sheet').glob('SHT-*.cells.json')):
        data = json.loads(file.read_text(encoding='utf-8'))
        for cell in data.get('cells', []):
            panel = cell.get('panel')
            if not panel:
                continue
            image = Path(cell.get('image') or '')
            relative = image.relative_to(project) if image.is_absolute() and image.is_relative_to(project) \
                else Path('05_sheet/panels') / f'{panel}.png'
            cells[panel] = dict(sheet=file.name.split('.')[0], path=str(relative))
    return cells


def sheet_pins(row: dict) -> dict[str, str]:
    """panel id -> its own sheet cell pin. A board row lists one pin per panel in the `sheet` column (`SHT-01@v2#cell-01;SHT-01@v2#cell-02`),
    in the same order as `panels`; a single pin for a one-panel row is also valid. Anything else yields no pin (never a joined string)."""
    ids = panel_ids(row)
    pins = [p.strip() for p in (row.get('sheet') or '').split(';') if p.strip()]
    return dict(zip(ids, pins)) if len(pins) == len(ids) else {}


def panel_assets(project: Path, rows: list[dict], book: Ledger) -> dict[str, dict]:
    """Uploadable panels: asset pin = current registration, else the next free version (registered on request)."""
    cells = sheet_cells(project)
    result = {}
    for row in rows:
        pins = sheet_pins(row)
        for panel in panel_ids(row):
            cell = cells.get(panel)
            if not cell or not (project / cell['path']).is_file():
                continue
            artifact = f'REF-panel-{panel}'
            history = book.artifacts.get(artifact, [])
            current = [h for h in history if h.get('status') == 'current']
            version = current[-1]['version'] if current else (history[-1]['version'] + 1 if history else 1)
            result[panel] = dict(asset=f'{artifact}@v{version}', path=cell['path'], design=pins.get(panel) or cell['sheet'],
                                 sheet=pins.get(panel), registered=bool(current), artifact=artifact, version=version)
    return result


def register_chosen(book: Ledger, plan: dict, assets: dict[str, dict]) -> list[str]:
    done = []
    for el in plan['elements']:
        if el.get('role') != 'storyboard_ref':
            continue
        meta = assets[el['panel']]
        if meta['registered']:
            continue
        consumes = [meta['sheet']] if meta.get('sheet') and book.resolve(meta['sheet']) else []
        book.register(meta['artifact'], meta['path'], meta['version'], consumes)
        done.append(meta['asset'])
    return done


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--project', type=Path, required=True)
    parser.add_argument('--gen', required=True, help='GEN id without version, e.g. GEN-01')
    parser.add_argument('--model', required=True)
    parser.add_argument('--mode', default='r2v')
    parser.add_argument('--vpr', help='pinned VPR the plan belongs to, e.g. VPR-01@v9')
    parser.add_argument('--catalog', type=Path, help='defaults to <project>/06_prompt/reference-catalog.json')
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--reserve', type=int, default=1, help='image slots left free (default 1)')
    parser.add_argument('--max-panels', type=int)
    parser.add_argument('--slot-chars-budget', type=int, help='prompt characters the slot lines may use')
    parser.add_argument('--register', action='store_true', help='register the chosen panels as REF assets in the ledger')
    parser.add_argument('--print-uploads', action='store_true')
    args = parser.parse_args(argv)
    project = args.project.resolve()
    try:
        rows = load_rows(project, args.gen)
        catalog = json.loads((args.catalog or project / '06_prompt' / 'reference-catalog.json').read_text(encoding='utf-8'))
        caps = load_caps(project, args.model, args.mode)
    except (OSError, ValueError, KeyError) as error:
        parser.error(str(error))
    if caps is None:
        print(f'error: verified mode_reference_caps for {args.model}/{args.mode} not found; '
              'record them in 06_prompt/model-facts first (never guess a cap)', file=sys.stderr)
        return 3
    book = Ledger.load(project)
    assets = panel_assets(project, rows, book)
    try:
        plan = plan_references(args.gen, rows, catalog, caps, vpr=args.vpr, model=args.model, mode=args.mode,
                               reserve=args.reserve, max_panels=args.max_panels,
                               slot_chars_budget=args.slot_chars_budget, panel_assets=assets)
    except PlanError as error:
        print(f'error: {error}', file=sys.stderr)
        return 1
    registered = register_chosen(book, plan, assets) if args.register else []
    for item in plan['uploads']:
        if item.get('role') == 'storyboard_ref':
            item['path'] = assets[next(e['panel'] for e in plan['elements'] if e['asset'] == item['asset'])]['path']
    args.out.write_text(json.dumps(plan, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    planner = plan['planner']
    print(f'{args.gen}: {plan["slot_budget"]["images"]} images ({planner["required_images"]} required + '
          f'{planner["panel_slots"]} panels), {plan["slot_budget"]["audio"]} audio; cap {caps}; wrote {args.out}')
    for note in planner['notes']:
        print(f'note: {note}')
    if registered:
        print('registered: ' + ', '.join(registered))
    if args.print_uploads:
        print(json.dumps(upload_order(plan, project), ensure_ascii=False, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
