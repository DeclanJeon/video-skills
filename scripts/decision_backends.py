"""Network adapters for typed judgment backends.

This module is deliberately separate from deterministic preproduction scripts:
callers may use it as a host-side optional classifier, but production flow must
continue with rules when no provider is configured or every provider fails.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Callable, Mapping
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

OPENROUTER_ENDPOINT = "https://openrouter.ai/api/v1/decisions"
GEMINI_ENDPOINT = "https://generativelanguage.googleapis.com/v1beta/decisions"
OPENROUTER_MODEL = "~typesafe/jev-latest"
GEMINI_MODEL = "gemini-decision-2"
GEMINI_KEY_PATH = Path.home() / ".config" / "video-skills" / "gemini-api-key"
DEFAULT_PROVIDERS = ("openrouter-jev", "gemini-decision-2")

Opener = Callable[..., Any]


def _validate_payload(payload: Mapping[str, Any]) -> None:
    if not isinstance(payload, Mapping):
        raise ValueError("decision payload must be an object")
    if not isinstance(payload.get("state"), (Mapping, list, str)):
        raise ValueError("decision payload requires object/list/string state")
    questions = payload.get("questions")
    if not isinstance(questions, Mapping) or not questions:
        raise ValueError("decision payload requires non-empty questions object")
    for qid, question in questions.items():
        if not isinstance(qid, str) or not qid:
            raise ValueError("decision question ids must be non-empty strings")
        if not isinstance(question, Mapping):
            raise ValueError(f"decision question {qid} must be an object")
        if not isinstance(question.get("instructions"), str) or not question["instructions"]:
            raise ValueError(f"decision question {qid} requires instructions")
        if not isinstance(question.get("type"), str) or not question["type"]:
            raise ValueError(f"decision question {qid} requires type")


def _question_wire_format(question: Mapping[str, Any], provider: str) -> dict[str, Any]:
    qtype = question["type"]
    out: dict[str, Any] = {"type": qtype, "instructions": question["instructions"]}
    criteria = question.get("criteria")
    if criteria is not None:
        out["criteria"] = criteria

    if qtype != "bool":
        if provider == "gemini" and qtype not in ("noul", "choice", "score"):
            raise ValueError(f"Gemini Decisions does not support question type {qtype}")
        return out

    out["type"] = "noul"
    if isinstance(criteria, Mapping):
        true_desc = criteria.get("true_description", criteria.get("true", ""))
        false_desc = criteria.get("false_description", criteria.get("false", ""))
        if provider == "gemini":
            out["criteria"] = {"true_description": true_desc, "false_description": false_desc}
        else:
            out["criteria"] = {"true": true_desc, "false": false_desc}
    return out


def build_gemini_request(payload: Mapping[str, Any], model: str = GEMINI_MODEL) -> dict[str, Any]:
    """Convert a Jev-shaped payload to the Gemini Decisions API wire format."""
    _validate_payload(payload)
    state = payload["state"]
    return {
        "model": model,
        "input": state if isinstance(state, str) else json.dumps(state, ensure_ascii=False),
        "questions": {
            qid: _question_wire_format(question, "gemini")
            for qid, question in payload["questions"].items()
        },
    }


def build_openrouter_request(payload: Mapping[str, Any], model: str = OPENROUTER_MODEL) -> dict[str, Any]:
    """Build an OpenRouter Decisions API request while preserving Jev state semantics."""
    _validate_payload(payload)
    return {
        "model": model,
        "state": payload["state"],
        "questions": {
            qid: _question_wire_format(question, "openrouter")
            for qid, question in payload["questions"].items()
        },
    }


def resolve_gemini_api_key(env: Mapping[str, str] | None = None, key_path: Path | None = None) -> str:
    env = os.environ if env is None else env
    key_path = GEMINI_KEY_PATH if key_path is None else key_path
    key = (env.get("GEMINI_API_KEY") or "").strip()
    if key:
        return key
    try:
        return key_path.read_text(encoding="utf-8").strip()
    except OSError:
        return ""


def _finite_probability(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and 0 <= value <= 1


def _validate_answers(response: Any, questions: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    if not isinstance(response, Mapping) or not isinstance(response.get("answers"), Mapping):
        raise ValueError("provider response missing answers object")
    raw_answers = response["answers"]
    parsed: dict[str, dict[str, Any]] = {}

    for qid, question in questions.items():
        answer = raw_answers.get(qid)
        if not isinstance(answer, Mapping):
            raise ValueError(f"provider response missing answer for {qid}")
        expected_type = "noul" if question["type"] == "bool" else question["type"]
        answer_type = answer.get("type", expected_type)
        if answer_type != expected_type:
            raise ValueError(f"provider returned {answer_type} for {qid}, expected {expected_type}")

        normalized = dict(answer)
        normalized["type"] = expected_type
        if expected_type == "choice":
            if not isinstance(normalized.get("choice"), str) or not normalized["choice"]:
                raise ValueError(f"invalid choice answer for {qid}")
            probabilities = normalized.get("probabilities")
            if not isinstance(probabilities, Mapping) or not probabilities:
                raise ValueError(f"invalid choice probabilities for {qid}")
            if any(not _finite_probability(prob) for prob in probabilities.values()):
                raise ValueError(f"choice probability out of range for {qid}")
            if "confidence" in normalized and not _finite_probability(normalized["confidence"]):
                raise ValueError(f"choice confidence out of range for {qid}")
        elif expected_type == "noul":
            if not _finite_probability(normalized.get("noul")):
                raise ValueError(f"invalid noul probability for {qid}")
        elif expected_type == "score":
            score = normalized.get("score")
            if not isinstance(score, (int, float)) or isinstance(score, bool):
                raise ValueError(f"invalid score answer for {qid}")
        parsed[qid] = normalized
    return parsed


def _read_response(response: Any) -> bytes:
    try:
        raw = response.read()
    finally:
        close = getattr(response, "close", None)
        if callable(close):
            close()
    if isinstance(raw, str):
        return raw.encode("utf-8")
    if not isinstance(raw, (bytes, bytearray)):
        raise ValueError("provider response body is not bytes")
    return bytes(raw)


def _error_attempt(provider: str, error: str) -> dict[str, str]:
    return {"provider": provider, "error": error}


def _call_provider(
    provider: str,
    payload: Mapping[str, Any],
    api_key: str,
    timeout_s: float,
    opener: Opener,
    openrouter_model: str | None = None,
    gemini_model: str | None = None,
) -> dict[str, Any]:
    try:
        if provider == "openrouter-jev":
            body = build_openrouter_request(payload, model=openrouter_model or OPENROUTER_MODEL)
            endpoint = OPENROUTER_ENDPOINT
            headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
        elif provider == "gemini-decision-2":
            body = build_gemini_request(payload, model=gemini_model or GEMINI_MODEL)
            endpoint = GEMINI_ENDPOINT
            headers = {"x-goog-api-key": api_key, "Content-Type": "application/json"}
        else:
            raise ValueError(f"unsupported decision provider: {provider}")
    except ValueError:
        raise RuntimeError("unsupported_question_type") from None

    data = json.dumps(body, ensure_ascii=False).encode("utf-8")
    request = Request(endpoint, data=data, headers=headers, method="POST")
    try:
        response = opener(request, timeout=timeout_s)
        raw = _read_response(response)
        decoded = json.loads(raw.decode("utf-8"))
        answers = _validate_answers(decoded, payload["questions"])
    except HTTPError as error:
        raise RuntimeError(f"http_{error.code}") from None
    except URLError:
        raise RuntimeError("network_error") from None
    except TimeoutError:
        raise RuntimeError("timeout") from None
    except (json.JSONDecodeError, UnicodeDecodeError):
        raise RuntimeError("invalid_json") from None
    except (ValueError, TypeError, KeyError) as error:
        message = str(error)
        if message.startswith("http_") or message in {"network_error", "timeout", "invalid_json"}:
            raise
        raise RuntimeError("invalid_response") from None
    except Exception:
        raise RuntimeError("provider_error") from None

    return {
        "status": "ok",
        "provider": provider,
        "model": body["model"],
        "answers": answers,
        "usage": decoded.get("usage", {}) if isinstance(decoded, Mapping) else {},
    }


def classify_with_fallback(
    payload: Mapping[str, Any],
    providers: tuple[str, ...] = DEFAULT_PROVIDERS,
    timeout_s: float = 12,
    opener: Opener | None = None,
    env: Mapping[str, str] | None = None,
    openrouter_model: str | None = None,
    gemini_model: str | None = None,
) -> dict[str, Any]:
    """Try typed decision providers in order, returning rules fallback metadata on failure.

    Provider errors are normalized and deliberately omit response bodies and credentials.
    """
    _validate_payload(payload)
    env = os.environ if env is None else env
    opener = urlopen if opener is None else opener
    attempts: list[dict[str, str]] = []

    for provider in providers:
        if provider == "openrouter-jev":
            api_key = (env.get("OPENROUTER_API_KEY") or "").strip()
        elif provider == "gemini-decision-2":
            api_key = resolve_gemini_api_key(env)
        else:
            attempts.append(_error_attempt(provider, "unsupported_provider"))
            continue

        if not api_key:
            attempts.append(_error_attempt(provider, "missing_credential"))
            continue

        try:
            result = _call_provider(provider, payload, api_key, timeout_s, opener, openrouter_model, gemini_model)
        except RuntimeError as error:
            attempts.append(_error_attempt(provider, str(error)))
            continue
        result["attempts"] = attempts
        return result

    return {
        "status": "fallback",
        "fallback": "rules",
        "reason": "all_providers_unavailable",
        "attempts": attempts,
    }
