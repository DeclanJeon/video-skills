"""분류·규칙 YAML(정본)과 concept_check.py 내장 기본값의 동치를 고정한다 (M0)."""
import json
import subprocess
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import concept_check as cc  # noqa: E402

REF = ROOT / "concept-benchmark" / "references"
TAX = REF / "concept-taxonomy.yaml"
RUL = REF / "concept-rules.yaml"

SELECTIONS = [
    {"format": "short_drama", "genre": ["romance"], "narrative": "twist", "emotion_arc": ["tension"],
     "production_method": "live_action_ai", "duration": "s60", "aspect": "r9_16"},
    {"format": "short_drama", "culture_style": "k_drama", "era": "y1990s", "genre": ["melodrama"], "narrative": "ending_first",
     "emotion_arc": ["moved"], "production_method": "live_action_ai", "duration": "s30", "aspect": "r9_16",
     "direction": {"sound": "silent"}},
    {"format": "interview", "genre": ["drama"], "narrative": "twist", "emotion_arc": ["shock"],
     "production_method": "live_action_ai", "duration": "s60", "aspect": "r16_9", "direction": {"sound": "silent"}},
    {"format": "music_video", "genre": ["horror"], "narrative": "escalation", "emotion_arc": ["fear", "laughter"],
     "production_method": "live_action_ai", "duration_custom_s": 240, "aspect": "r16_9"},
    {"format": "unknown_format", "genre": ["romance"]},      # 미등록 값·필수 누락 경로
]


def test_yaml_files_equal_builtin_defaults():
    assert yaml.safe_load(TAX.read_text(encoding="utf-8")) == cc.DEFAULT_TAXONOMY
    assert yaml.safe_load(RUL.read_text(encoding="utf-8")) == cc.DEFAULT_RULES


def test_check_report_identical_with_yaml_overrides():
    tax = cc.load_yaml(TAX)
    rul = cc.load_yaml(RUL)
    for sel in SELECTIONS:
        assert cc.check(sel, tax, rul) == cc.check(sel), sel


def test_cli_with_yaml_flags_matches_default(tmp_path):
    for i, sel in enumerate(SELECTIONS):
        f = tmp_path / f"s{i}.json"
        f.write_text(json.dumps(sel), encoding="utf-8")
        base = subprocess.run([sys.executable, str(ROOT / "scripts" / "concept_check.py"), str(f)], capture_output=True, text=True)
        over = subprocess.run([sys.executable, str(ROOT / "scripts" / "concept_check.py"), str(f), "--taxonomy", str(TAX), "--rules", str(RUL)],
                              capture_output=True, text=True)
        assert (base.returncode, base.stdout) == (over.returncode, over.stdout)
