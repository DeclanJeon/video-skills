# Gemini Decision fallback for card-judgment pipeline — short design

## Intent and why

`video-skills` already has a Jev-shaped judgment seam in `suggest_cards.py`: deterministic offline code emits `jev_family_payload` / `jev_payload`, a host classifier may answer them, and `decide()` converts the answer into a non-blocking action. The user wants the Google AI Ultra Gemini API benefit configured as a fallback judgment model so ambiguous video requests can still be classified when OpenRouter Jev is missing or fails.

Gemini now provides a native equivalent, `gemini-decision-2` through the Decisions API. It supports `noul`, `choice`, and `score` answers with calibrated probabilities and zero output tokens. This is a better fit than emulating classification with a generative Gemini model.

## Goals

- Store the existing Gemini API key locally outside the repository, never in git or logs.
- Add a small host-side Python adapter that calls OpenRouter Jev first when configured, then Gemini Decision 2, then reports `rules` fallback without blocking production.
- Add an optional wrapper that executes the existing two-stage card-judgment flow end to end: family classification, content classification, then deterministic card selection.
- Preserve `suggest_cards.py` as deterministic and network-free.
- Fail closed on malformed answers, missing credentials, HTTP errors, and provider unavailability by falling back to rules.

## Non-goals and anti-goals

- No automatic card adoption without the existing confirmation/assumption contract.
- No network call inside `suggest_cards.py` itself.
- No dependency on the `google-genai` SDK; use Python standard-library HTTP so installation remains lightweight.
- No payment or credential data in repository files, tests, fixtures, logs, or error output.
- No generative-text parsing for judgment when the Decisions API is available.

## Constraints

- Gemini key lookup order: `GEMINI_API_KEY`, then `~/.config/video-skills/gemini-api-key` mode `600`.
- OpenRouter key lookup: `OPENROUTER_API_KEY` only; absence is a normal skipped-provider condition.
- Gemini endpoint: `POST https://generativelanguage.googleapis.com/v1beta/decisions`, model default `gemini-decision-2`.
- OpenRouter endpoint: `POST https://openrouter.ai/api/v1/decisions`, model default `~typesafe/jev-latest`.
- Payloads may contain user request text. They are sent only when the corresponding provider is configured; failure must not stop the video flow.
- The Google account currently returns HTTP 402 until the prepaid balance is positive; adapter must surface that as provider failure and continue fallback.

## Approaches considered

1. **Host-side adapter + optional end-to-end wrapper (chosen).** Keeps deterministic core scripts clean, makes provider fallback explicit, and still gives the host a single command for the judgment pipeline.
2. **Direct network calls inside `suggest_cards.py`.** Simpler invocation but violates DES-18's offline/deterministic boundary and makes existing tests depend on network behavior.
3. **Generative Gemini structured output.** Possible, but slower, output-token billed, less calibrated, and conceptually weaker than the native Decisions API.

## Interfaces

- `decision_backends.classify_with_fallback(payload, providers=(...), timeout_s=12, opener=None, env=None) -> dict`
  - success: `{status: "ok", provider, model, answers, usage, attempts}`
  - failure: `{status: "fallback", fallback: "rules", reason: "all_providers_unavailable", attempts}`
- CLI: `python3 scripts/decision_classify.py --payload-file payload.json` prints the same JSON; exit 0 even for provider fallback, exit 2 for malformed input.
- Optional wrapper: `python3 scripts/suggest_with_decisions.py "영상 만들어줘" --json` runs the existing suggest → classify → decide → suggest flow and annotates result metadata.

## Builder latitude

The builder may choose internal helper names and exact error-text wording, but not provider order, key lookup policy, non-blocking fallback semantics, or the no-network boundary in `suggest_cards.py`.
