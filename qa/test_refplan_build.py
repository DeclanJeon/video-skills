"""refplan_build: a board row with several panels carries one sheet pin per panel; the planner must register each panel against its own pin."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'video-preproduction-skills' / 'scripts'))

from refplan_build import sheet_pins  # noqa: E402


def test_each_panel_gets_its_own_sheet_cell_pin():
    row = {'cut': 'S01-C01', 'panels': 'S01-C01-P1;S01-C01-P2', 'sheet': 'SHT-01@v2#cell-01;SHT-01@v2#cell-02'}
    assert sheet_pins(row) == {'S01-C01-P1': 'SHT-01@v2#cell-01', 'S01-C01-P2': 'SHT-01@v2#cell-02'}


def test_single_panel_row_keeps_its_single_pin():
    row = {'cut': 'S01-C01', 'panels': 'S01-C01-P1', 'sheet': 'SHT-01@v1#cell-01'}
    assert sheet_pins(row) == {'S01-C01-P1': 'SHT-01@v1#cell-01'}


def test_mismatched_pin_count_yields_no_pin_instead_of_a_joined_string():
    row = {'cut': 'S01-C01', 'panels': 'S01-C01-P1;S01-C01-P2', 'sheet': 'SHT-01@v2#cell-01'}
    assert sheet_pins(row) == {}
    assert sheet_pins({'cut': 'S01-C01', 'panels': 'S01-C01-P1', 'sheet': ''}) == {}


def test_panel_labels_of_one_cut_are_unique():
    """Both panels of a cut share a time window; identical labels made L25 reject the sidecar (found in the Christmas MV rehearsal)."""
    from cp2.refplanner import plan_references
    rows = [{'cut': 'S01-C01', 't_start': '0', 't_end': '5', 'panels': 'S01-C01-P1;S01-C01-P2', 'characters_visible': 'none',
             'location': 'none', 'props': 'none', 'shot_size': 'WS'}]
    panels = {f'S01-C01-P{k}': dict(asset=f'REF-panel-S01-C01-P{k}@v1', path=f'p{k}.png', sheet=None, design='SHT-01@v1#cell-0%d' % k) for k in (1, 2)}
    plan = plan_references('GEN-01', rows, {'assets': [], 'elements': []}, {'images': 7, 'videos': 0, 'audio': 0}, panel_assets=panels, reserve=0)
    labels = [e['element'] for e in plan['elements'] if e.get('role') == 'storyboard_ref']
    assert len(labels) == 2 and len(set(labels)) == 2
    from cp2.prompt_parse import INTERNAL_ID
    assert not any(INTERNAL_ID.search(label) for label in labels)  # labels never look like artifact IDs (L8/L25)
