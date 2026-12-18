"""DES-74 §3.2: the early risk register in the BRF (RK01-RK05) and the S0b pre-fill."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

PRE = Path(__file__).resolve().parents[1]
ROOT = PRE.parent
sys.path.insert(0, str(PRE / "scripts"))

import brief_risk_check as br  # noqa: E402

SIGNALS = yaml.safe_load((ROOT / "references/risk-signals.yaml").read_text(encoding="utf-8"))
CATS = list(SIGNALS["categories"])


def risk_json(**present) -> dict:
    items = []
    for c in CATS:
        item = {"category": c, "present": present.get(c, "no")}
        if item["present"] == "yes":
            item["mitigation"] = "완화책"
        items.append(item)
    return {"risk_contract": 1, "items": items}


def project(tmp: Path, risk: dict | str | None = None, gpr: dict | None = None, ledger: dict | None = None, request: str = "") -> Path:
    (tmp / "00_brief").mkdir(parents=True, exist_ok=True)
    body = "# BRF\n\n## 범위\n목적\n"
    if risk is not None:
        raw = risk if isinstance(risk, str) else json.dumps(risk, ensure_ascii=False)
        body += f"\n## risk\n\n```json\n{raw}\n```\n"
    (tmp / "00_brief/BRF.md").write_text(body, encoding="utf-8")
    g = gpr if gpr is not None else {}
    g.setdefault("request", request)
    (tmp / "00_brief/GPR.json").write_text(json.dumps(g, ensure_ascii=False), encoding="utf-8")
    if ledger is not None:
        (tmp / "ledger.json").write_text(json.dumps(ledger), encoding="utf-8")
    return tmp


def codes(findings: list[dict]) -> list[str]:
    return [f["code"] for f in findings]


def test_no_contract_means_no_findings(tmp_path):
    assert br.check(project(tmp_path, risk=None)) == []
    assert br.check(project(tmp_path / "b", risk={"items": []})) == []            # a block without risk_contract is legacy


def test_clean_register_has_no_findings(tmp_path):
    assert br.check(project(tmp_path, risk=risk_json())) == []


@pytest.mark.parametrize("risk", [None, "{bad json", {"risk_contract": 1}])
def test_missing_or_unparsable_risk_block_is_rk01(tmp_path, risk):
    root = project(tmp_path, risk=risk)
    brf = root / "00_brief/BRF.md"
    if risk is None:                                   # contract declared elsewhere: a header line `risk_contract: 1`
        brf.write_text(brf.read_text(encoding="utf-8") + "\nrisk_contract: 1\n", encoding="utf-8")
    elif risk == {"risk_contract": 1}:
        pass
    assert "RK01" in codes(br.check(root))


def test_missing_category_is_rk01_and_names_it(tmp_path):
    data = risk_json()
    data["items"] = [i for i in data["items"] if i["category"] != "minor"]
    got = [f for f in br.check(project(tmp_path, risk=data)) if f["code"] == "RK01"]
    assert got and "minor" in got[0]["message"]


def test_unknown_category_or_present_value_is_rk02(tmp_path):
    data = risk_json()
    data["items"].append({"category": "weather", "present": "no"})
    data["items"][0]["present"] = "maybe"
    assert codes(br.check(project(tmp_path, risk=data))).count("RK02") == 2


def test_yes_without_mitigation_is_rk03(tmp_path):
    data = risk_json(religion="yes")
    del next(i for i in data["items"] if i["category"] == "religion")["mitigation"]
    assert [f["target"] for f in br.check(project(tmp_path, risk=data)) if f["code"] == "RK03"] == ["religion"]


def test_signal_implies_category_but_no_is_rk04(tmp_path):
    gpr = {"axes": {"subgenre": {"values": ["faith_bible_shorts"]}}}
    got = [f for f in br.check(project(tmp_path, risk=risk_json(), gpr=gpr)) if f["code"] == "RK04"]
    assert [f["target"] for f in got] == ["religion"]
    assert br.check(project(tmp_path / "b", risk=risk_json(religion="unknown"), gpr=gpr)) == []


def test_keyword_signal_in_the_request_is_rk04(tmp_path):
    got = br.check(project(tmp_path, risk=risk_json(), request="성경 이야기 쇼츠에 번개 효과"))
    assert {f["target"] for f in got if f["code"] == "RK04"} == {"religion", "flash_safety"}


def test_rk05_only_at_qa2_and_reads_ledger_rights(tmp_path):
    data = risk_json(real_person="yes", music_audio="yes")
    root = project(tmp_path, risk=data, ledger={"schema_version": 1, "artifacts": {}})
    assert "RK05" not in codes(br.check(root, stage="p0"))
    got = [f for f in br.check(root, stage="qa2") if f["code"] == "RK05"]
    assert {f["target"] for f in got} == {"real_person", "music_audio"}
    ok = project(tmp_path / "b", risk=data, ledger={"schema_version": 1, "artifacts": {"REF-CHR-01-rights": [{"version": 1, "status": "current"}]}})
    assert "RK05" not in codes(br.check(ok, stage="qa2"))


def test_risk_prefill_asks_at_most_two_questions(tmp_path):
    root = project(tmp_path, risk=None, request="성경 이야기에 아이가 나오고 의학 정보와 실제 사건, 번개 연출")
    out = br.prefill(root)
    asked = [c for c in out["categories"] if c.get("question_ko")]
    assert len(asked) <= 2 and out["max_questions"] == 2
    assert [c["category"] for c in asked] == ["minor", "religion"]                # priority order
    assert {c["category"] for c in out["categories"]} >= {"minor", "religion", "medical_health", "legal_real_case", "flash_safety"}
    assert all(c["present"] == "unknown" for c in out["categories"])


def test_prefill_with_no_signal_is_empty(tmp_path):
    assert br.prefill(project(tmp_path, risk=None, request="회사 이야기"))["categories"] == []


def test_every_category_has_ko_and_question():
    for cat, meta in SIGNALS["categories"].items():
        assert meta["ko"] and meta["ask_ko"] and meta["check_at"], cat
    assert set(SIGNALS["priority"]) == set(SIGNALS["categories"]) and len(CATS) == 13


def test_brf_template_has_risk_block_that_parses():
    text = (PRE / "concept-benchmark/assets/BRF-template.md").read_text(encoding="utf-8")
    assert "## risk" in text and "risk_contract" in text
    data, err = br.parse_risk(text)
    assert err is None and data and data["risk_contract"] == 1


def test_des04_r8_mentions_brf_risk():
    t = (PRE / "docs/design/04-qa1-audience-reaction.md").read_text(encoding="utf-8")
    assert "BRF#risk" in t and "brief_risk_check.py" in t


def test_cli_is_warning_mode_and_json(tmp_path):
    root = project(tmp_path, risk=risk_json(), request="성경 이야기")
    proc = subprocess.run([sys.executable, str(PRE / "scripts/brief_risk_check.py"), "--project", str(root), "--json"], capture_output=True, text=True)
    assert proc.returncode == 0 and "RK04" in proc.stdout
    proc = subprocess.run([sys.executable, str(PRE / "scripts/brief_risk_check.py"), "--project", str(tmp_path / "nope")], capture_output=True, text=True)
    assert proc.returncode == 2
    pre = subprocess.run([sys.executable, str(PRE / "scripts/brief_risk_check.py"), "--project", str(root), "--prefill"], capture_output=True, text=True)
    assert json.loads(pre.stdout)["max_questions"] == 2
