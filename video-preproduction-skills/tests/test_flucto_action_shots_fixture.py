"""A flucto `analyze merge --export action-shots` sample must stay valid input for action_lint (DES-12)."""
from pathlib import Path
import csv
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'scripts/action_lint.py'
SAMPLE = ROOT / 'tests/fixtures/flucto/action_shots_sample.csv'
TEMPLATE = ROOT / 'assistant-director/assets/action-shots-template.csv'


def read_header(path: Path) -> list[str]:
    with path.open(encoding='utf-8-sig', newline='') as stream:
        return next(csv.reader(stream))


def test_flucto_sample_uses_the_action_shots_columns_verbatim() -> None:
    assert read_header(SAMPLE) == read_header(TEMPLATE)


def test_flucto_sample_passes_action_lint_without_vocabulary_errors() -> None:
    # Given: the BOM-prefixed UTF-8 CSV exactly as flucto writes it.
    # When: the DES-12 linter runs on it unchanged.
    result = subprocess.run([sys.executable, str(SCRIPT), '--shots', str(SAMPLE)], capture_output=True, text=True, check=False)
    # Then: vocabulary (AL00) and continuity (AL10) hold; the sample is a valid draft.
    assert result.returncode == 0, result.stdout + result.stderr
    assert 'AL00' not in result.stdout
