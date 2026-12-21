# Gemini Decision Fallback Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a non-blocking OpenRouter Jev → Gemini Decision 2 → rules fallback adapter and wire it into the card-suggestion judgment flow without making deterministic core scripts network-dependent.

**Architecture:** A root-level `scripts/decision_backends.py` owns provider conversion, credential lookup, HTTP transport, and normalized errors. `scripts/decision_classify.py` is the single-payload CLI. `scripts/suggest_with_decisions.py` optionally composes the existing offline `suggest_cards` two-stage family/content flow with that adapter. `suggest_cards.py` remains unchanged and network-free.

**Tech Stack:** Python 3 standard library (`urllib`, `json`, `pathlib`, `argparse`), pytest. No new third-party dependency.

**Spec:** `docs/superpowers/specs/2026-12-22-gemini-decision-fallback-design.md`

## Global Constraints

- Never print or persist API keys; tests must assert redaction/no-secret behavior.
- `suggest_cards.py` remains deterministic and network-free.
- Provider order is `openrouter-jev`, then `gemini-decision-2`; provider absence/failure falls through.
- CLI provider fallback exits 0 with structured JSON; malformed payload exits 2.
- Gemini key lookup: `GEMINI_API_KEY`, then `~/.config/video-skills/gemini-api-key`.
- OpenRouter key lookup: `OPENROUTER_API_KEY` only.

## Review Focus

1. Payload contains nested Korean user text — expected: JSON is serialized with `ensure_ascii=False` and sent as Gemini text input without mangling.
2. HTTP 402/429/500 or malformed provider JSON — expected: attempt is recorded and the next provider/rules fallback is used.
3. `choice` answer confidence appears both as `confidence` and per-option probabilities — expected: existing `suggest_cards.decide()` receives the answer shape unchanged enough to decide correctly.
4. Boolean-style host questions using `bool` — expected: adapter translates them to Gemini `noul` rather than crashing.
5. Secret-bearing environment or key file — expected: exceptions, result JSON, and CLI stderr never include the key.

---

### Task 1: Decision backend contract and provider conversion

**Files:**
- Create: `scripts/decision_backends.py`
- Test: `tests/test_decision_backends.py`

**Interfaces:**
- Consumes: payload shaped like `{state: dict, questions: dict}` from `suggest_cards.py`.
- Produces:
  - `build_gemini_request(payload, model="gemini-decision-2") -> dict`
  - `build_openrouter_request(payload, model="~typesafe/jev-latest") -> dict`
  - `classify_with_fallback(payload, providers=("openrouter-jev", "gemini-decision-2"), timeout_s=12, opener=None, env=None) -> dict`

- [ ] **Step 1: Write failing tests**

Test names and assertions:
- `test_gemini_request_serializes_state_as_korean_json_text`: input is a string containing the Korean request; model and question map are preserved.
- `test_openrouter_request_keeps_state_and_questions`: body uses `state`, not Gemini `input`.
- `test_bool_question_maps_to_gemini_noul`: `{type:"bool", criteria:{true:..., false:...}}` becomes `{type:"noul", criteria:{true_description:..., false_description:...}}`.
- `test_missing_credentials_falls_back_to_rules_without_network`: result `status == "fallback"`, `fallback == "rules"`, attempts mention `missing_credential`.
- `test_gemini_success_after_openrouter_failure`: fake opener fails OpenRouter then returns valid Gemini JSON; result `provider == "gemini-decision-2"` and answer is exposed.
- `test_http_error_attempts_do_not_leak_authorization_header`: attempt error text does not contain the fake key.

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/test_decision_backends.py -q`
Expected: FAIL because `scripts/decision_backends.py` does not exist.

- [ ] **Step 3: Implement `scripts/decision_backends.py`**

Use injected `opener` for tests; production opener uses `urllib.request.urlopen`. Keep response parsing strict: all requested question IDs must exist and answer type must match the request type after bool→noul translation. Treat credential absence as an attempt record, not an exception.

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/test_decision_backends.py -q`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add scripts/decision_backends.py tests/test_decision_backends.py docs/superpowers/specs/2026-12-22-gemini-decision-fallback-design.md docs/superpowers/plans/2026-12-22-gemini-decision-fallback.md
git commit -m "feat: add decision backend fallback adapter"
```

### Task 2: Single-payload CLI

**Files:**
- Create: `scripts/decision_classify.py`
- Test: `tests/test_decision_classify.py`

**Interfaces:**
- Consumes: `decision_backends.classify_with_fallback`.
- Produces: CLI `main(argv=None) -> int`; JSON stdout contract described in the spec.

- [ ] **Step 1: Write failing tests**

Test names and assertions:
- `test_cli_success_json`: monkeypatched classifier success is printed as JSON and exit code is 0.
- `test_cli_provider_fallback_is_zero`: classifier fallback result exits 0 and includes `fallback: rules`.
- `test_cli_malformed_payload_is_two`: invalid JSON file exits 2 and does not call the classifier.

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/test_decision_classify.py -q`
Expected: FAIL because the CLI module does not exist.

- [ ] **Step 3: Implement `scripts/decision_classify.py`**

Arguments: `--payload-file PATH` or positional JSON string, `--timeout-s`, `--gemini-model`, `--openrouter-model`. Print compact UTF-8 JSON. Never print raw provider bodies.

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/test_decision_classify.py -q`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add scripts/decision_classify.py tests/test_decision_classify.py
git commit -m "feat: add decision classifier cli"
```

### Task 3: End-to-end card judgment wrapper

**Files:**
- Create: `scripts/suggest_with_decisions.py`
- Test: `tests/test_suggest_with_decisions.py`

**Interfaces:**
- Consumes: `suggest_cards.suggest`, `suggest_cards.decide`, `decision_backends.classify_with_fallback`.
- Produces: `suggest_with_decisions(request, classifier=None) -> dict`; CLI `main(argv=None) -> int`.

- [ ] **Step 1: Write failing tests**

Use a fake classifier; no network. Test names and assertions:
- `test_specific_content_bypasses_classifier`: mode `device` input returns unchanged and classifier is not called.
- `test_family_then_content_classifier_selects_cards`: for `영상 만들어줘`, fake answers family `drama` then content `urban_legend`; final mode `device`, content `urban_legend`, metadata provider/order present.
- `test_medium_confidence_records_alternatives`: content decision between 0.3 and 0.6 final metadata action is `proceed_with_alternatives` and alternatives list is preserved.
- `test_classifier_fallback_keeps_rules_result`: classifier returns fallback; final mode remains `suggest`, deterministic fallback card remains, metadata action `fallback`.
- `test_classifier_exception_is_nonblocking`: fake classifier raises; final result still exists with rules fallback metadata.

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/test_suggest_with_decisions.py -q`
Expected: FAIL because the wrapper module does not exist.

- [ ] **Step 3: Implement `scripts/suggest_with_decisions.py`**

Flow: initial `suggest`; if `jev_family_payload` exists classify+decide family; rerun `suggest(..., family=chosen)` when proceeding; classify `jev_payload`; use `suggest_cards.decide`; on proceed/proceed-with-alternatives rerun `suggest(..., family=..., content=...)`; attach `decision_pipeline` metadata with provider, attempts summary, action, confidence, and stage errors. Never block on exceptions.

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/test_suggest_with_decisions.py -q`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add scripts/suggest_with_decisions.py tests/test_suggest_with_decisions.py
git commit -m "feat: wire card suggestions through decision fallback"
```

### Task 4: Documentation, regression, and live-readiness verification

**Files:**
- Modify: `video-preproduction-skills/docs/design/18-genre-profile-and-routing.md` (§5.2 classifier note only)
- Modify: `README.md` or existing operator docs if a natural local section already exists
- Test: existing root/preproduction suites plus new tests

**Interfaces:**
- Consumes: Tasks 1–3 public CLI/module contracts.
- Produces: operator command examples using `--json`; no secrets.

- [ ] **Step 1: Write failing documentation-contract test or extend an existing skill-doc test**

Assert DES-18 §5.2 records Gemini Decision 2 as fallback while preserving the rule that `suggest_cards.py` itself makes no external call.

- [ ] **Step 2: Run test to verify it fails**

Run the selected test file.
Expected: FAIL because the documentation note is absent.

- [ ] **Step 3: Update documentation minimally**

Document provider order, key file location, nonblocking rules fallback, and the wrapper command. Do not paste the key or payment details.

- [ ] **Step 4: Run targeted and broader tests**

Run: `pytest tests/test_decision_backends.py tests/test_decision_classify.py tests/test_suggest_with_decisions.py video-preproduction-skills/tests/test_suggest_cards.py -q`
Then run: `pytest -q` from repo root and report unrelated existing failures by name if any.

- [ ] **Step 5: Run offline CLI smoke checks**

Run a payload through `scripts/decision_classify.py` with credentials temporarily unset; expected: structured fallback JSON, exit 0. Run `scripts/suggest_with_decisions.py` with classifier unavailable; expected: rules fallback card, exit 0.

- [ ] **Step 6: Commit**

```bash
git add video-preproduction-skills/docs/design/18-genre-profile-and-routing.md README.md tests/
git commit -m "docs: record gemini decision fallback contract"
```
