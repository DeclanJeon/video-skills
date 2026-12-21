#!/usr/bin/env python3
"""Optional host-side classifier composition for suggest_cards.

This wrapper may call network-backed decision providers. The underlying
`suggest_cards.py` remains offline and deterministic; every classifier failure
returns the rules fallback instead of blocking production.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Callable, Mapping

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "video-preproduction-skills" / "scripts"))

import decision_backends  # noqa: E402
import suggest_cards as S  # noqa: E402

Classifier = Callable[[Mapping[str, Any]], Mapping[str, Any]]


def _new_meta() -> dict[str, Any]:
    return {
        "provider_order": list(decision_backends.DEFAULT_PROVIDERS),
        "provider": None,
        "model": None,
        "action": "fallback",
        "stages": [],
        "errors": [],
    }


def _attempt_summary(attempts: Any) -> list[dict[str, str]]:
    if not isinstance(attempts, list):
        return []
    return [
        {"provider": str(a.get("provider", "unknown")), "error": str(a.get("error", "unknown"))}
        for a in attempts if isinstance(a, Mapping)
    ]


def _attach(result: dict[str, Any], meta: dict[str, Any], action: str) -> dict[str, Any]:
    meta["action"] = action
    result["decision_pipeline"] = meta
    return result


def _classify_stage(
    payload: Mapping[str, Any],
    qid: str,
    stage: str,
    classifier: Classifier,
    meta: dict[str, Any],
) -> dict[str, Any]:
    try:
        result = classifier(payload)
        if not isinstance(result, Mapping):
            raise TypeError("classifier returned non-object result")
    except Exception:
        meta["errors"].append({"stage": stage, "error": "classifier_exception"})
        meta["stages"].append({"stage": stage, "status": "error", "decision": {"action": "fallback"}})
        return {"action": "fallback", "why": "classifier_exception"}

    entry: dict[str, Any] = {
        "stage": stage,
        "status": result.get("status", "invalid"),
        "provider": result.get("provider"),
        "model": result.get("model"),
        "attempts": _attempt_summary(result.get("attempts")),
    }
    if result.get("status") != "ok":
        entry["decision"] = {"action": "fallback", "why": "classifier_unavailable"}
        meta["stages"].append(entry)
        return dict(entry["decision"])

    answers = result.get("answers")
    answer = answers.get(qid) if isinstance(answers, Mapping) else None
    decision = S.decide(answer if isinstance(answer, Mapping) else {})
    entry["decision"] = decision
    meta["stages"].append(entry)
    meta["provider"] = result.get("provider")
    meta["model"] = result.get("model")
    return decision


def suggest_with_decisions(request: str, classifier: Classifier | None = None) -> dict[str, Any]:
    """Run suggest → optional family/content decisions → deterministic card selection.

    The return shape is the normal `suggest_cards.suggest()` result plus
    `decision_pipeline` metadata. It never raises for classifier failure.
    """
    classifier = decision_backends.classify_with_fallback if classifier is None else classifier
    current = S.suggest(request)
    meta = _new_meta()

    if current.get("mode") != "suggest":
        return _attach(current, meta, "bypassed")

    family = (current.get("family") or {}).get("value")
    if current.get("jev_family_payload"):
        decision = _classify_stage(current["jev_family_payload"], "family", "family", classifier, meta)
        if decision.get("action") not in ("proceed", "proceed_with_alternatives"):
            return _attach(current, meta, "fallback")
        family = decision["content"]
        current = S.suggest(request, family=family)

    if current.get("jev_payload"):
        decision = _classify_stage(current["jev_payload"], "content", "content", classifier, meta)
        if decision.get("action") in ("proceed", "proceed_with_alternatives"):
            final = S.suggest(request, content=decision["content"], family=family)
            if decision.get("alternatives"):
                meta["alternatives"] = decision["alternatives"]
            return _attach(final, meta, decision["action"])
        return _attach(current, meta, "fallback")

    return _attach(current, meta, "fallback")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("request")
    parser.add_argument("--json", action="store_true", help="print full JSON result")
    parser.add_argument("--timeout-s", type=float, default=12.0)
    parser.add_argument("--gemini-model")
    parser.add_argument("--openrouter-model")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    def classifier(payload: Mapping[str, Any]) -> Mapping[str, Any]:
        return decision_backends.classify_with_fallback(
            payload,
            timeout_s=args.timeout_s,
            gemini_model=args.gemini_model,
            openrouter_model=args.openrouter_model,
        )

    result = suggest_with_decisions(args.request, classifier=classifier)
    if args.json:
        print(json.dumps(result, ensure_ascii=False, separators=(",", ":")))
    else:
        print(f"mode={result.get('mode')} route={result.get('route')} action={result['decision_pipeline']['action']}")
        if result.get("content"):
            print(f"content={result['content']}")
        if result.get("fallback"):
            print(f"fallback={result['fallback']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
