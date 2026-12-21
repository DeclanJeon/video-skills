"""Provider conversion and non-blocking fallback contract for decision backends."""
import io
import json
import sys
from pathlib import Path
from urllib.error import HTTPError, URLError

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import decision_backends as D  # noqa: E402


def payload():
    return {
        "state": {
            "request": "무서운 드라마 만들어줘",
            "family": {"value": "drama", "assumed": True},
        },
        "questions": {
            "content": {
                "type": "choice",
                "instructions": "이 요청에 가장 맞는 콘텐츠 유형을 골라라.",
                "criteria": {
                    "urban_legend": "무서운 괴담이나 도시전설",
                    "revenge_cider": "복수와 사이다",
                    "none": "어느 쪽도 맞지 않음",
                },
            }
        },
    }


class FakeResponse:
    def __init__(self, data):
        self.data = json.dumps(data).encode("utf-8")

    def read(self):
        return self.data

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def test_gemini_request_serializes_state_as_korean_json_text():
    body = D.build_gemini_request(payload())
    assert body["model"] == "gemini-decision-2"
    assert isinstance(body["input"], str)
    assert "무서운 드라마 만들어줘" in body["input"]
    assert json.loads(body["input"])["family"]["value"] == "drama"
    assert body["questions"] == payload()["questions"]


def test_openrouter_request_keeps_state_and_questions():
    body = D.build_openrouter_request(payload())
    assert body["model"] == "~typesafe/jev-latest"
    assert body["state"] == payload()["state"]
    assert body["questions"] == payload()["questions"]
    assert "input" not in body


def test_bool_question_maps_to_gemini_noul():
    p = {
        "state": {"request": "무서운 이야기"},
        "questions": {
            "is_scary": {
                "type": "bool",
                "instructions": "이 요청은 무서운 이야기인가?",
                "criteria": {"true": "공포·괴담·불안을 원한다", "false": "공포가 아니다"},
            }
        },
    }
    q = D.build_gemini_request(p)["questions"]["is_scary"]
    assert q["type"] == "noul"
    assert q["instructions"] == "이 요청은 무서운 이야기인가?"
    assert q["criteria"] == {
        "true_description": "공포·괴담·불안을 원한다",
        "false_description": "공포가 아니다",
    }


def test_missing_credentials_falls_back_to_rules_without_network(tmp_path, monkeypatch):
    monkeypatch.setattr(D, "GEMINI_KEY_PATH", tmp_path / "missing-key")

    def opener_must_not_run(req, timeout=0):
        raise AssertionError("network must not be attempted without credentials")

    result = D.classify_with_fallback(payload(), opener=opener_must_not_run, env={})
    assert result["status"] == "fallback"
    assert result["fallback"] == "rules"
    assert result["reason"] == "all_providers_unavailable"
    assert [a["provider"] for a in result["attempts"]] == ["openrouter-jev", "gemini-decision-2"]
    assert all("missing_credential" in a["error"] for a in result["attempts"])


def test_gemini_success_after_openrouter_failure():
    gemini_response = {
        "answers": {
            "content": {
                "type": "choice",
                "choice": "urban_legend",
                "probabilities": {"urban_legend": 0.82, "revenge_cider": 0.12, "none": 0.06},
                "confidence": 0.82,
            }
        },
        "usage": {"total_input_tokens": 123, "total_output_tokens": 0, "total_tokens": 123},
    }

    def fake_opener(req, timeout=0):
        if "openrouter.ai" in req.full_url:
            raise URLError("simulated OpenRouter outage")
        return FakeResponse(gemini_response)

    result = D.classify_with_fallback(
        payload(), opener=fake_opener, env={"OPENROUTER_API_KEY": "or-test", "GEMINI_API_KEY": "gem-test"}
    )
    assert result["status"] == "ok"
    assert result["provider"] == "gemini-decision-2"
    assert result["model"] == "gemini-decision-2"
    assert result["answers"]["content"]["choice"] == "urban_legend"
    assert result["answers"]["content"]["probabilities"]["urban_legend"] == 0.82
    assert result["usage"]["total_input_tokens"] == 123
    assert result["attempts"][0]["provider"] == "openrouter-jev"


def test_http_error_attempts_do_not_leak_key_or_provider_body():
    secret = "gemini-secret-should-not-appear"

    def fake_opener(req, timeout=0):
        body = json.dumps({"error": f"bad key {secret}"}).encode("utf-8")
        raise HTTPError(req.full_url, 500, "server error", {}, io.BytesIO(body))

    result = D.classify_with_fallback(
        payload(), providers=("gemini-decision-2",), opener=fake_opener, env={"GEMINI_API_KEY": secret}
    )
    assert result["status"] == "fallback"
    assert result["attempts"][0]["provider"] == "gemini-decision-2"
    assert "http_500" in result["attempts"][0]["error"]
    assert secret not in json.dumps(result, ensure_ascii=False)


def test_gemini_model_override_reaches_request_body():
    seen = []

    def fake_opener(req, timeout=0):
        seen.append(json.loads(req.data.decode("utf-8")))
        return FakeResponse({"answers": {"content": {"type": "choice", "choice": "none", "probabilities": {"none": 1.0}, "confidence": 1.0}}})

    result = D.classify_with_fallback(
        payload(), providers=("gemini-decision-2",), opener=fake_opener, env={"GEMINI_API_KEY": "gem-test"}, gemini_model="gemini-decision-1"
    )
    assert result["status"] == "ok"
    assert seen[0]["model"] == "gemini-decision-1"


def test_openrouter_model_override_reaches_request_body():
    seen = []

    def fake_opener(req, timeout=0):
        seen.append(json.loads(req.data.decode("utf-8")))
        return FakeResponse({"answers": {"content": {"type": "choice", "choice": "none", "probabilities": {"none": 1.0}, "confidence": 1.0}}})

    result = D.classify_with_fallback(
        payload(), providers=("openrouter-jev",), opener=fake_opener, env={"OPENROUTER_API_KEY": "or-test"}, openrouter_model="typesafe/jev-1.14"
    )
    assert result["status"] == "ok"
    assert seen[0]["model"] == "typesafe/jev-1.14"


def test_gemini_string_state_is_sent_as_text_not_json_literal():
    p = {"state": "무서운 이야기를 만들어줘", "questions": payload()["questions"]}
    body = D.build_gemini_request(p)
    assert body["input"] == "무서운 이야기를 만들어줘"


def test_gemini_unsupported_question_type_falls_back_without_network_or_raise():
    p = {
        "state": {"request": "인물을 찾아줘"},
        "questions": {"person": {"type": "box", "instructions": "인물 위치를 골라라.", "criteria": {}}},
    }

    def opener_must_not_run(req, timeout=0):
        raise AssertionError("network must not run for unsupported Gemini question type")

    result = D.classify_with_fallback(
        p, providers=("gemini-decision-2",), opener=opener_must_not_run, env={"GEMINI_API_KEY": "gem-test"}
    )
    assert result["status"] == "fallback"
    assert result["attempts"][0]["error"] == "unsupported_question_type"


def test_unexpected_provider_exception_is_nonblocking_and_normalized():
    def broken_opener(req, timeout=0):
        raise RuntimeError("raw provider internals with x-goog-api-key: should-not-propagate")

    result = D.classify_with_fallback(
        payload(), providers=("gemini-decision-2",), opener=broken_opener, env={"GEMINI_API_KEY": "should-not-propagate"}
    )
    assert result["status"] == "fallback"
    assert result["attempts"][0]["error"] == "provider_error"
    assert "should-not-propagate" not in json.dumps(result, ensure_ascii=False)
