"""CLI contract for single decision-payload classification."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import decision_classify as C  # noqa: E402


def payload_file(tmp_path):
    path = tmp_path / "payload.json"
    path.write_text(json.dumps({
        "state": {"request": "영상 만들어줘"},
        "questions": {
            "content": {
                "type": "choice",
                "instructions": "적합한 콘텐츠를 골라라.",
                "criteria": {"urban_legend": "괴담", "none": "해당 없음"},
            }
        },
    }, ensure_ascii=False), encoding="utf-8")
    return path


def test_cli_success_json(tmp_path, monkeypatch, capsys):
    def fake_classifier(payload, **kwargs):
        return {
            "status": "ok",
            "provider": "gemini-decision-2",
            "model": "gemini-decision-2",
            "answers": {"content": {"type": "choice", "choice": "urban_legend", "probabilities": {"urban_legend": 0.9, "none": 0.1}, "confidence": 0.9}},
            "usage": {"total_input_tokens": 20},
            "attempts": [],
        }

    monkeypatch.setattr(C.decision_backends, "classify_with_fallback", fake_classifier)
    rc = C.main(["--payload-file", str(payload_file(tmp_path))])
    out = json.loads(capsys.readouterr().out)
    assert rc == 0
    assert out["status"] == "ok"
    assert out["provider"] == "gemini-decision-2"
    assert out["answers"]["content"]["choice"] == "urban_legend"


def test_cli_provider_fallback_is_zero(tmp_path, monkeypatch, capsys):
    def fake_classifier(payload, **kwargs):
        return {"status": "fallback", "fallback": "rules", "reason": "all_providers_unavailable", "attempts": []}

    monkeypatch.setattr(C.decision_backends, "classify_with_fallback", fake_classifier)
    rc = C.main(["--payload-file", str(payload_file(tmp_path))])
    out = json.loads(capsys.readouterr().out)
    assert rc == 0
    assert out["status"] == "fallback" and out["fallback"] == "rules"


def test_cli_malformed_payload_is_two(tmp_path, monkeypatch, capsys):
    bad = tmp_path / "bad.json"
    bad.write_text("{not json", encoding="utf-8")

    def classifier_must_not_run(payload, **kwargs):
        raise AssertionError("classifier must not run for malformed payload")

    monkeypatch.setattr(C.decision_backends, "classify_with_fallback", classifier_must_not_run)
    rc = C.main(["--payload-file", str(bad)])
    captured = capsys.readouterr()
    assert rc == 2
    assert captured.out == ""
    assert "invalid payload" in captured.err
