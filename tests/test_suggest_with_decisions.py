"""End-to-end optional classifier composition around offline suggest_cards."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "video-preproduction-skills" / "scripts"))
import suggest_cards as S  # noqa: E402
import suggest_with_decisions as W  # noqa: E402


def ok_answer(qid, choice, probabilities):
    return {
        "status": "ok",
        "provider": "gemini-decision-2",
        "model": "gemini-decision-2",
        "answers": {qid: {"type": "choice", "choice": choice, "probabilities": probabilities, "confidence": probabilities[choice]}},
        "usage": {"total_input_tokens": 10},
        "attempts": [],
    }


def test_specific_content_bypasses_classifier():
    def classifier_must_not_run(payload):
        raise AssertionError("classifier must not run when deterministic mode is device")

    result = W.suggest_with_decisions("복수극 쇼츠 만들어줘", classifier=classifier_must_not_run)
    assert result["mode"] == "device"
    assert {c["content"] for c in result["cards"]} == {"revenge_cider"}
    assert result["decision_pipeline"]["action"] == "bypassed"


def test_family_then_content_classifier_selects_cards():
    calls = []

    def fake_classifier(payload):
        calls.append(payload)
        if "family" in payload["questions"]:
            return ok_answer("family", "drama", {"drama": 0.88, "ad": 0.05, "mv": 0.03, "doc": 0.02, "long": 0.01, "none": 0.01})
        return ok_answer("content", "urban_legend", {"urban_legend": 0.84, "romcom": 0.08, "none": 0.08})

    result = W.suggest_with_decisions("영상 만들어줘", classifier=fake_classifier)
    assert result["mode"] == "device"
    assert result["content"] == "urban_legend"
    assert len(calls) == 2
    meta = result["decision_pipeline"]
    assert meta["provider_order"] == ["openrouter-jev", "gemini-decision-2"]
    assert [stage["stage"] for stage in meta["stages"]] == ["family", "content"]
    assert all(stage["provider"] == "gemini-decision-2" for stage in meta["stages"])
    assert meta["action"] == "proceed"


def test_medium_confidence_records_alternatives():
    def fake_classifier(payload):
        return ok_answer("content", "romcom", {"romcom": 0.4, "crush": 0.3, "first_love": 0.2, "none": 0.1})

    result = W.suggest_with_decisions("드라마 만들어줘", classifier=fake_classifier)
    assert result["mode"] == "device" and result["content"] == "romcom"
    meta = result["decision_pipeline"]
    assert meta["action"] == "proceed_with_alternatives"
    assert meta["alternatives"] == ["crush", "first_love"]


def test_classifier_fallback_keeps_rules_result():
    def fake_classifier(payload):
        return {"status": "fallback", "fallback": "rules", "reason": "all_providers_unavailable", "attempts": []}

    expected = S.suggest("드라마 만들어줘")
    result = W.suggest_with_decisions("드라마 만들어줘", classifier=fake_classifier)
    assert result["mode"] == "suggest"
    assert result["fallback"] == expected["fallback"]
    assert result["decision_pipeline"]["action"] == "fallback"


def test_classifier_exception_is_nonblocking():
    def broken_classifier(payload):
        raise RuntimeError("network exploded")

    result = W.suggest_with_decisions("드라마 만들어줘", classifier=broken_classifier)
    assert result["mode"] == "suggest"
    assert result["fallback"]
    assert result["decision_pipeline"]["action"] == "fallback"
    assert result["decision_pipeline"]["errors"] == [{"stage": "content", "error": "classifier_exception"}]


def test_cli_json_outputs_result(monkeypatch, capsys):
    def fake_classifier(payload, **kwargs):
        return ok_answer("content", "urban_legend", {"urban_legend": 0.9, "none": 0.1})

    monkeypatch.setattr(W.decision_backends, "classify_with_fallback", fake_classifier)
    rc = W.main(["드라마 만들어줘", "--json"])
    out = json.loads(capsys.readouterr().out)
    assert rc == 0
    assert out["mode"] == "device"
    assert out["content"] == "urban_legend"
    assert out["decision_pipeline"]["provider"] == "gemini-decision-2"
