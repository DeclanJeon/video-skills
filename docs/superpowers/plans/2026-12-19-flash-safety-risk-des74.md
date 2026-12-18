# Flash Safety & Early Risk Register (DES-74) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 기획 단계 리스크 원장(`BRF#risk`, `brief_risk_check.py` RK01–RK05)과 광과민 점멸 안전 검사(`flash_safety_check.py` FS01–FS05)를 구현하고 단계 브릿지에 연결한다. 점멸 기준값은 원문을 열람하기 전까지 `unverified` 후보로만 쓴다.

**Architecture:** 데이터 3개(`flash-safety-thresholds.yaml`, `flash-risk-lexicon.yaml`, `risk-signals.yaml`)를 루트 `references/`에 두고, 두 검사기는 이를 읽는 결정적·오프라인 도구다. 영상 측정은 `ffmpeg`로 원래 프레임레이트를 유지한 축소 프레임을 디코드해 격자 셀별 상대 휘도·적색도의 반대 방향 전환 쌍을 센다. 기본은 경고 모드(`--strict`에서만 종료 코드 1).

**Tech Stack:** Python 3.12+, numpy, ffmpeg/ffprobe(기존 의존), pytest.

**Spec:** `video-preproduction-skills/docs/design/74-flash-safety-and-early-risk-register.md` (DES-74).

## Global Constraints

- 모든 기준값은 `{value, source, verified_at, confidence, status}`이며 이 구현에서 원문을 열람하지 않으므로 전부 `status: unverified`, `verified_at: null`이다. `unverified` 기준으로 만든 FS01·FS02는 `--strict`에서도 `error`로 올리지 않는다(경고만, 종료 코드 0). `status: verified`로 바뀐 기준값만 `--strict` 차단 근거가 된다.
- 결과 JSON은 항상 `disclaimer: "의학적 안전을 보장하지 않는다"`, `thresholds_status`, 구간(초), 최대 초당 횟수, 최대 면적, `measured` 여부를 포함한다.
- 측정 불가(디코드 실패·프레임 0개·fps 미상)는 FS05이며 통과로 취급하지 않는다: 기본 종료 코드 0이지만 `measured: false`, `--strict`에서는 종료 코드 3.
- `risk_contract`가 없는 BRF는 RK 검사를 하지 않는다. FS01–03은 계약과 무관하게 측정 가능하나 `risk_contract` 없는 프로젝트에서는 `info`로만 낸다.
- 새 린트 코드는 구현 전 등록: `FS01`–`FS05`, `RK01`–`RK05`(owner DES-74).
- 후반 저장소(`video-postproduction-skills`)·프로덕션 저장소 파일은 수정하지 않는다(QA-F 연결은 루트 `stage_bridge.py`의 QAF 명령과 `references/postproduction-slot.md`).
- 마지막 작업에서 `video-preproduction-skills` pytest, `pytest qa tests`(베이스라인 실패 5건 외 신규 0), `check_skills.py`, `design_doc_status_check.py check`, `check_md_links`, `lint_code_registry.py check`(RP10·SD16 외 없음).

## Review Focus

1. **컷 전환 하나를 점멸로 오인** — 흑→백 단일 전환(컷 한 번)은 반대 방향 쌍이 아니므로 FS01이 아니다 → Task 2 `test_single_hard_cut_is_not_a_flash`.
2. **작은 영역의 고빈도 점멸** — 면적 기준 미달이면 FS01이 아니다 → `test_small_area_high_rate_is_not_flagged`.
3. **fps 미상·가변 프레임레이트·손상 파일** — FS05, 통과로 취급하지 않음 → `test_unreadable_video_is_fs05_unmeasured`.
4. **점멸어가 일반 서술에 우연히 들어감**(예: "플래시백") — 어휘는 단어 경계·제외어를 두어 `플래시백`에 반응하지 않는다 → Task 3 `test_flashback_is_not_a_flash_risk`.
5. **리스크 원장을 채우느라 질문이 폭증** — S0b 질문은 최대 2개, `present: no`는 한 줄로 충분 → Task 1 `test_risk_prefill_asks_at_most_two_questions`.

---

### Task 1: 데이터·리스크 원장·BRF 양식

**Files:**
- Create: `references/flash-safety-thresholds.yaml`, `references/flash-risk-lexicon.yaml`, `references/risk-signals.yaml`, `video-preproduction-skills/scripts/brief_risk_check.py`
- Modify: `video-preproduction-skills/concept-benchmark/assets/BRF-template.md` (`## risk`), `docs/design/04-qa1-audience-reaction.md` (R8 절차에 "BRF#risk 대조"), `references/lint-code-registry.csv` (RK01–RK05)
- Test: `video-preproduction-skills/tests/test_brief_risk_check.py`

**Interfaces:**
- `risk-signals.yaml`: `categories: {<id>: {ko, ask_ko, check_at}}` (13 categories of DES-74 §3.2) and `signals: [{axis, value, categories: [...]}]` (e.g. `subgenre: faith_bible_shorts → [religion]`, `subgenre: historical_biography → [culture_history, real_person]`, `content_kind: medical_legal_case → [medical_health, legal_real_case]`, `subgenre: anti_ad_pov → [ai_disclosure, privacy_location]`, `device: found_cctv`·`subgenre: analog_horror` → `[flash_safety]`, `subgenre: revenge_betrayal → [violence_self_harm]` only as `unknown`).
- `load_risk(project) -> tuple[dict | None, str | None]` (parsed `## risk` JSON of `00_brief/BRF*.md`; second item = parse error); `check(project, stage="p0") -> list[dict]` findings `{code, severity, target, message}`; `prefill(project) -> dict` = `{categories: [{category, present, source, question_ko}], max_questions: 2}`.
- Codes (all warning): RK01 `risk_contract: 1` but `## risk` absent/unparsable or a category missing; RK02 unknown category or `present` ∉ {yes,no,unknown}; RK03 `present: yes` without `mitigation`; RK04 a signal implies a category but `present: no`; RK05 (only `stage="qa2"`) `real_person` or `music_audio` is `yes` and the ledger has no `REF-*-rights` artifact.
- CLI: `brief_risk_check.py --project ROOT [--stage p0|qa1|qa2] [--json]` (exit 0 always except unreadable project → 2); `--prefill` prints the prefill JSON.

- [x] **Step 1: Failing tests** — `test_no_contract_means_no_findings`; `test_missing_or_partial_risk_block_is_rk01` (absent block, bad JSON, one of the 13 categories missing); `test_unknown_category_or_present_value_is_rk02`; `test_yes_without_mitigation_is_rk03`; `test_signal_implies_category_but_no_is_rk04` (faith_bible_shorts GPR + `religion: no`); `test_rk05_only_at_qa2_and_reads_ledger_rights`; `test_risk_prefill_asks_at_most_two_questions` (a GPR with 5 implied categories still returns ≤ 2 `question_ko` entries, ordered by category priority real_person > minor > religion > medical_health > legal_real_case > others); `test_every_category_has_ko_and_question`; `test_brf_template_has_risk_block_that_parses`; `test_des04_r8_mentions_brf_risk`.
- [x] **Step 2–4:** FAIL → write the YAMLs, register codes, implement, edit BRF template and DES-04 R8 → PASS. **Step 5: Commit** — `feat(risk): early risk register data, brief_risk_check RK01-RK05, BRF risk block (DES-74 §3.2)`.

### Task 2: 영상 점멸 측정

**Files:**
- Create: `scripts/flash_safety_check.py` (shared root tool; wired in Task 4)
- Test: `qa/test_flash_safety_check.py` (synthetic clips made with ffmpeg `lavfi`)

**Interfaces:**
- `measure_video(path: Path, thresholds: dict, grid: tuple[int, int] = (8, 8)) -> dict` → `{measured: bool, fps, frames, duration_s, flashes: [{kind: "general"|"red", start_s, end_s, max_per_s, max_area}], patterns: [{start_s, end_s}], reason?}`.
- `findings_from(result: dict, thresholds: dict, strict_enforceable: bool) -> list[dict]` (FS01 general flash > `max_flashes_per_s` over ≥ `area_threshold` of cells; FS02 same on the red series; FS03 info for regular-stripe candidates; FS05 unmeasured).
- Constants from `flash-safety-thresholds.yaml`: `max_flashes_per_s` 3, `luminance_delta` 0.10, `dark_limit` 0.80, `area_threshold` 0.25, `red_delta` 0.20 (approximation), stripe settings `min_alternations` 8, `min_row_share` 0.4, `min_duration_s` 0.5.
- CLI: `flash_safety_check.py --video FILE [--json] [--strict] [--grid 8x8]`; exit 0 normally; `--strict`: exit 1 when FS01/FS02 exist **and** `thresholds_status == verified`; exit 3 when FS05.

- [x] **Step 1: Failing tests** (helper `make_clip(tmp, expr, fps=25, seconds=3)` using `ffmpeg -f lavfi -i "color=…"`/`geq` alternating full-frame black/white at N Hz via `select`-free `geq=lum='255*(floor(T*2*N)%2)'`): `test_full_screen_5hz_flicker_is_fs01` (max_per_s ≥ 4, max_area 1.0); `test_2hz_flicker_is_clean`; `test_single_hard_cut_is_not_a_flash` (1 s black then 2 s white); `test_small_area_high_rate_is_not_flagged` (only a 10% corner flickers at 6 Hz); `test_red_flicker_is_fs02` (alternating saturated red / black); `test_gradual_fade_is_clean`; `test_stripes_candidate_is_fs03_info`; `test_unreadable_video_is_fs05_unmeasured` (garbage file; also a 0-byte file); `test_result_contains_disclaimer_and_threshold_status`; `test_unverified_thresholds_never_fail_strict` (5 Hz clip with `--strict` exits 0 while thresholds are unverified, and exits 1 when the test passes a thresholds file marked `status: verified`; add `--thresholds PATH` option for this); `test_strict_unmeasured_exits_3`.
- [x] **Step 2–4:** FAIL → implement (ffmpeg `-vf scale=64:36:flags=area,format=rgb24 -f rawvideo -`, numpy luminance, zig-zag transition detection, 1 s sliding window) → PASS. **Step 5: Commit** — `feat(safety): flash_safety_check video measurement FS01-FS03, FS05 (DES-74 §3.1)`.

### Task 3: 설계 단계 점멸 신호 (FS04)

**Files:**
- Modify: `scripts/flash_safety_check.py` (`--design --project`), create `video-preproduction-skills/`-independent lexicon use
- Test: `qa/test_flash_safety_check.py` (append)

**Interfaces:**
- `flash-risk-lexicon.yaml`: `terms: {ko: [...], en: [...]}`, `exclude: [플래시백, flashback, …]`, `columns: [vfx, lighting, look, scene_note, transition_in, transition_out]`.
- `check_design(project: Path) -> list[dict]`: reads `04_board/index.csv` (and `06_prompt/VPR*.md|json` text when present); a row with a lexicon hit in a listed column and `flash_plan` ∉ {none, reduced, accepted} (or the column absent) → FS04 warning with `fix_hint` listing the mitigations (빈도 낮추기, 명암 차 줄이기, 면적 줄이기, 적색 피하기, 지속 단축). If `film-editor/references/transition-catalog.yaml` exists, entries with `flash_risk: true` (id or alias in the transition columns) also hit; absent file is fine.
- CLI: `--design --project ROOT [--json]`; exit 0.

- [x] **Step 1: Failing tests** — `test_strobe_in_vfx_without_flash_plan_is_fs04`; `test_flash_plan_none_reduced_accepted_silences_fs04`; `test_flashback_is_not_a_flash_risk`; `test_korean_and_english_terms_hit` (번개, 경광등, lightning, muzzle flash); `test_prompt_files_are_scanned`; `test_missing_board_is_clean_with_note`; `test_transition_catalog_flash_risk_is_optional`.
- [x] **Step 2–4:** FAIL → implement → PASS. **Step 5: Commit** — `feat(safety): design-time flash signals FS04 (DES-74 §3.1)`.

### Task 4: 브리지·문서 연결

**Files:**
- Modify: `scripts/stage_bridge.py` (S0/P0 `risk_prefill`, P0·QA1 `brief_risk_check`, P4·QA4 `flash_safety_check --design`, QAF `--video <MASTER_MP4>`), `references/postproduction-slot.md` (QA-F list line), `video-preproduction-skills/CHANGELOG.md`, root `SKILL.md` (one sentence in the S0b paragraph)
- Test: `qa/test_stage_bridge.py` (append)

**Interfaces:** `risk_prefill` payload key (S0·P0 with a project) = `brief_risk_check.prefill(project)`; commands: P0 `python3 {pre}/scripts/brief_risk_check.py --project {p} --json`, QA1 `… --stage qa1 --json`, QA2 `… --stage qa2 --json`, P4 and QA4 `python3 scripts/flash_safety_check.py --design --project {p} --json`, QAF `python3 scripts/flash_safety_check.py --video <MASTER_MP4> --json`.

- [x] **Step 1: Failing tests** — `test_p0_and_qa1_run_brief_risk_check`; `test_p4_and_qa4_run_flash_design_check`; `test_qaf_runs_flash_video_check`; `test_risk_prefill_key_on_s0_and_p0_only`; `test_all_stage_mandatory_command_flags_exist_in_help` still passes (the existing test); `test_root_skill_mentions_risk_register_and_flash_check` (root `SKILL.md` contains `brief_risk_check.py` and `flash_safety_check.py`, which also satisfies the orphan-script gate).
- [x] **Step 2–4:** FAIL → implement → PASS. **Step 5: Commit** — `feat(safety): wire risk register and flash checks into the bridge (DES-74 §4)`.

### Task 5: 검증

- [ ] **Step 1:** `cd video-preproduction-skills && python3 -m pytest -q -p no:cacheprovider` → all pass.
- [ ] **Step 2:** `python3 -m pytest -q --no-header -p no:cacheprovider qa tests` → only the 5 baseline failures.
- [ ] **Step 3:** `check_skills.py` findings `[]`; `design_doc_status_check.py check` 0 error; `check_md_links` 0 broken; `lint_code_registry.py check` only RP10·SD16; `prompt-guides/verify.py -q` 0.
- [ ] **Step 4: Surface check** with a real clip: render a 5 Hz black/white clip and a calm clip with ffmpeg, run `flash_safety_check.py --video … --json` and read the intervals; run `brief_risk_check.py --prefill` on a faith-shorts GPR.
