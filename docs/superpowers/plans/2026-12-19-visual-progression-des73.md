# Visual Progression, Transition Grammar & Directing Preview (DES-73) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 작품 시각 진행 지도(DNT 블록)와 검사기, 룩 락·스타일 프레임 선택 기록, 컷 전환 카탈로그와 검사기, 연출 미리보기 요약을 구현하고 단계 브릿지·연출 컴파일러에 연결한다.

**Architecture:** 데이터는 `film-editor/references/transition-catalog.yaml` 하나이고, 세 도구가 읽는다: `transition_grammar_check.py`(TR01–TR06), `visual_progression_check.py`(VP01–VP07), `directing_summary.py`(미리보기). 룩 선택은 `look_frames.py`(validate/select/persist)가 `02_bible/look/look-frames.json`에 기록하고 direction-brief ③에 반영한다. 모든 새 검사는 경고 모드이며 `visual_contract: 1`이 DNT에 선언된 프로젝트에서만 VP 검사를 한다. 보드 선택 열(`cut_motive`, `match_on`, `flash_plan`)은 템플릿 헤더를 바꾸지 않고 열이 있을 때만 읽는다.

**Tech Stack:** Python 3.12+, PyYAML, pytest.

**Spec:** `video-preproduction-skills/docs/design/73-visual-progression-transition-grammar-and-directing-preview.md` (DES-73).

## Global Constraints

- 보드 CSV 템플릿(`storyboard-artist/assets/index-template.csv`)의 헤더는 바꾸지 않는다(여러 테스트가 의존). 선택 열 `cut_motive`·`match_on`·`flash_plan`은 있을 때만 읽는다.
- 전환 값 정규화: 괄호 앞 부분을 소문자·공백 제거 후 `+`·`;`로 나눠 각각 카탈로그 id·별칭(`aliases.ad`, `aliases.legacy`)에 있어야 한다. 빈 값은 허용.
- 효과성 전환 밀도 가드(`density_guard.max_effect_share`): 0.30, `confidence: I`, `story_mode`가 `drama`일 때만(index.json, 없으면 drama).
- `cut_motive` ∈ {emotion, story, rhythm, eye_trace, action, graphic, sound}. TR05는 보드에 `cut_motive` 열이 있거나 DNT에 `visual_contract: 1`이 있을 때만 검사한다.
- VP 코드는 `visual_contract: 1`이 있을 때만. 축 어휘와 값 사다리는 DES-73 §3.1 표 그대로, 축은 최대 4개(micro는 2개).
- 룩 선택 정지는 프로젝트당 1회, 위임·expert·텍스트 전용·종료점 script에서는 `mode`가 `delegated`/`skip`이며 정지하지 않는다.
- 미리보기는 `credit-estimate-v1.json`의 `approval_basis` 해시에 영향을 주지 않는다(`credit_estimate.py`를 수정하지 않는다).
- 새 린트 코드는 구현 전 등록: `TR01`–`TR06`, `VP01`–`VP07`.
- 마지막 작업에서 `video-preproduction-skills` pytest, `pytest qa tests`(베이스라인 실패 5건 외 신규 0), `check_skills.py`, `design_doc_status_check.py check`, `check_md_links`, `lint_code_registry.py check`(RP10·SD16 외 없음), `prompt-guides/verify.py -q`.

## Review Focus

1. **레거시 전환 표기**(`hardcut`, `L-cut`, `cut`, `디졸브`, `fade out`) — 모두 별칭으로 인식되어 TR01이 나지 않는다 → Task 1 `test_legacy_aliases_are_recognised`.
2. **전환 열이 여러 값**(`dissolve+j_cut`, `cut_on_action; l_cut`) — 각각 검사 → `test_compound_values_are_checked_per_part`.
3. **시각 진행 지도 없는 기존 프로젝트** — VP 검사 침묵, DPLAN 해시 불변 → Task 2 `test_no_contract_means_silence`, Task 5 `test_plan_without_visual_progression_keeps_hash`.
4. **룩 프레임 선택 전 파일 이동** — `look_frames.py persist`가 선택 기록을 잃지 않는다 → Task 3 `test_select_before_project_then_persist`.
5. **미리보기 대상 파일 없음**(애니매틱 미빌드·보드 없음) — 크래시 없이 해당 줄만 생략하고 "남은 경고"에 사유 → Task 4 `test_summary_survives_missing_inputs`.

---

### Task 1: 전환 카탈로그와 `transition_grammar_check.py`

**Files:**
- Create: `video-preproduction-skills/film-editor/references/transition-catalog.yaml`, `video-preproduction-skills/scripts/transition_grammar_check.py`
- Modify: `references/lint-code-registry.csv` (TR01–TR06)
- Test: `video-preproduction-skills/tests/test_transition_grammar.py`

**Interfaces:**
- Catalog: `schema: transition-catalog-v1`; `density_guard: {max_effect_share: 0.30, confidence: I}`; `join_warn: {<join_relation>: [ids]}`; `cut_motives: [...]`; `transitions: [{id, definition, purpose, story_hooks: {function: [...], link: [...]}, avoid, rhythm_effect, sound_pairing, generation_note, aliases: {ad: [...], legacy: [...]}, effect: bool, flash_risk: bool, ad_only: bool, needs_match_on: bool, confidence: I, evidence: [SRC-…]}]` with the 16 ids of DES-73 §3.3 plus the ad-only transitions of `ad-shot-dictionary.md` (T10–T19: `eye_match_ad`, `object_relay`, `space_transform`, `color_wipe`, `glitch_bars`, `frame_in_frame_pullback`, `scale_reversal_crane`, `particle_mask`; `whip_pan`/`morph` carry the ad aliases).
- `load_catalog() -> dict`; `normalise(value: str) -> list[str]` (parts, lowercased, trimmed, parenthetical stripped); `resolve(part: str, catalog) -> str | None` (canonical id or None); `check_board(project: Path) -> list[dict]` → findings `{code, severity: "warning", target, message}`.
- Codes: TR01 unknown `transition_in/out` part; TR02 `join_relation` in `join_warn` for the cut's transition; TR03 effect share above the guard (drama only, reported once on target `board`); TR04 `needs_match_on` transition without `match_on`; TR05 key-beat cut (PLT function ∈ turn, reveal, climax, button, via the board `beats` column and `story_doc.load_story`) or any non-`cut` transition without a valid `cut_motive` (only when the column or `visual_contract: 1` exists); TR06 `ad_only` transition outside `story_mode: ad`.
- CLI: `transition_grammar_check.py --project ROOT [--json]` (exit 0 always, 2 unreadable project).

- [x] **Step 1: Failing tests** — `test_catalog_ids_unique_and_aliases_do_not_collide`; `test_all_sixteen_ids_and_ad_aliases_present`; `test_legacy_aliases_are_recognised`; `test_compound_values_are_checked_per_part`; `test_unknown_value_is_tr01`; `test_join_relation_incompatibility_is_tr02` (continuous_action + dissolve; time_elision + cut_on_action); `test_effect_density_over_guard_is_tr03_only_for_drama`; `test_match_cut_needs_match_on_is_tr04`; `test_key_beat_without_cut_motive_is_tr05` (with `visual_contract: 1` DNT and a PLT whose B03 is `turn`); `test_tr05_is_silent_without_column_or_contract`; `test_invalid_cut_motive_is_tr05`; `test_ad_only_outside_ad_is_tr06`; `test_clean_board_has_no_findings`; `test_cli_exit_codes`.
- [x] **Step 2–4:** FAIL → write catalog/code → PASS. **Step 5: Commit** — `feat(edit): transition catalog and transition_grammar_check TR01-TR06 (DES-73 §3.3)`.

### Task 2: 시각 진행 지도 `visual_progression_check.py`와 양식

**Files:**
- Create: `video-preproduction-skills/scripts/visual_progression_check.py`
- Modify: `video-preproduction-skills/production-director/assets/DNT-template.md` (`## visual_progression` block), `video-preproduction-skills/world-designer/assets/WLD-template.md` (`## look`), `references/lint-code-registry.csv` (VP01–VP07)
- Test: `video-preproduction-skills/tests/test_visual_progression.py`

**Interfaces:**
- `AXES = {shot_scale: [EWS, WS, MS, MCU, CU, ECU], lens: [wide, normal, long], camera_height: [high, eye, low], camera_motion: [locked, slow, active, handheld], color_temp: [cool, neutral, warm], saturation: [low, mid, high], contrast: [low, mid, high], space: [open, partial, closed], rhythm: [slow, standard, fast]}`; `CURVES = {rise, fall, arc, hold, break}`.
- `load_progression(project) -> tuple[dict | None, str | None]` (DNT `## visual_progression` JSON; second item = parse error); `check(project, stage="dnt") -> list[dict]`; stages `dnt|p3|board|anim`.
- Codes (warning unless noted): VP01 `visual_contract: 1` but block missing/unparsable, 0 or >4 axes (>2 when story length tier is micro); VP02 axis/value/curve unknown, `break` without `break_at`; VP03 `follows` refers to a PLT beat/value that does not exist (`story.intensity` always valid; `value:<axis>` must name a value axis used in a PLT beat); VP04 (stage board) measured trend of `shot_scale` (board `shot_size` column via `drama_rhythm_lint`'s size reading when available, else column `shot_size`/CNT) or `rhythm` (per-beat ASL from `t_start/t_end`) has the opposite Spearman sign of the declared `rise`/`fall`; VP05 (board) a `key_beats` target `shot_scale` is met by no cut of that beat; VP06 (p3) `color_script` scene without `look` or whose `temp` contradicts the `palette_lock` in WLD (`warm` vs hue range cool); VP07 (anim) info: measured `mean_warmth`/`mean_sat` trend from an analysis JSON (`--analysis PATH`) opposite to the declared curve.
- CLI: `visual_progression_check.py --project ROOT [--stage dnt|p3|board|anim] [--analysis PATH] [--json]` (exit 0).

- [x] **Step 1: Failing tests** — `test_no_contract_means_silence`; `test_contract_without_block_is_vp01`; `test_axis_count_limits_and_micro_limit`; `test_unknown_axis_value_or_curve_is_vp02`; `test_break_needs_break_at`; `test_follows_unknown_beat_or_value_is_vp03`; `test_board_trend_opposite_to_rise_is_vp04` (sizes WS→CU declared `fall`); `test_matching_trend_is_clean`; `test_key_beat_target_unmet_is_vp05`; `test_color_script_without_look_is_vp06`; `test_measured_warmth_trend_is_vp07_info_only`; `test_dnt_template_block_parses_and_wld_has_look`; `test_vp04_skips_when_sizes_unreadable`.
- [x] **Step 2–4:** FAIL → implement → PASS. **Step 5: Commit** — `feat(visual): visual progression map check VP01-VP07 and DNT/WLD forms (DES-73 §3.1)`.

### Task 3: 룩 프레임 선택 `look_frames.py`

**Files:**
- Create: `scripts/look_frames.py`
- Test: `qa/test_look_frames.py`

**Interfaces:**
- Schema `look-frames-v1` per DES-73 §3.2 (`beat`, `composition_ref`, `options[] {id, label, delta, path, sha256}`, `selection {option, source: choice|delegated, raw_user_text, selected_at, rule?}`).
- `validate(data, base: Path | None) -> list[dict]` (codes `LF01` schema, `LF02` option count not 2–3 or file missing/sha mismatch when `base` is given, `LF03` selection invalid). `select(data, option, *, source, raw, rule=None) -> dict` (ValueError "LF03: …"); `apply_to_brief(project, data) -> dict` writes direction-brief axis ③ `structured.look_ref` and a history entry (`brief: "absent"` when there is no brief).
- CLI: `validate (--project|--file)`, `select (--project|--file) --option ID --source … --raw …`, `persist --file F --project ROOT [--force]`, `decide --project ROOT` printing `{mode: ask|delegated|skip, reason}` from skill_mode/endpoint/route (expert, delegated axis ③, endpoint `script`, `story_mode none`, no-image routes → not `ask`).
- Register `LF01`–`LF03`.

- [x] **Step 1: Failing tests** — `test_valid_frames_pass`; `test_option_count_and_missing_file_are_lf02`; `test_sha_mismatch_is_lf02`; `test_select_records_and_rejects_unknown_option`; `test_delegated_requires_rule`; `test_select_before_project_then_persist` (brief ③ gets `look_ref`, history entry, file moved); `test_decide_modes` (guided+image route → ask; expert → skip; delegated ③ → delegated; endpoint script → skip; `R-CAPTION-ONLY` → skip).
- [x] **Step 2–4:** FAIL → implement → PASS. **Step 5: Commit** — `feat(visual): look frame selection record and decision rule (DES-73 §3.2)`.

### Task 4: `directing_summary.py`

**Files:**
- Create: `scripts/directing_summary.py`
- Test: `qa/test_directing_summary.py`

**Interfaces:** `build(project: Path) -> dict` `{title, duration_s, emotion_flow: [str], visual_change: [str], key_transitions: [{cut, t, transition, motive}], look: str | None, animatic: str | None, remaining: {structure, visual, transition, flash}, notes: [str], lines: [str]}`; sources: story summary (`story_pitch.build_summary`), DNT progression (`visual_progression_check.load_progression`), board transition columns, `look-frames.json` selection, latest `06_animatic/vNN/animatic.mp4`, counts from `story_lint`, `visual_progression_check`, `transition_grammar_check`, `flash_safety_check --design`. `key_transitions` = up to 3 non-`cut` transitions on key-beat cuts (by function priority reveal > turn > climax > button). CLI: `directing_summary.py --project ROOT [--json] [--write]` (`--write` stores `06_animatic/vNN/directing-summary.md`, vNN = latest; exit 0).
- Lines in order (each omitted when empty): `연출 미리보기 — <title> (<n>초)`, ` 애니매틱  :`, ` 감정 흐름 :`, ` 화면 변화 :`, ` 핵심 전환 :`, ` 룩        :`, ` 남은 경고 :` (counts `구조 n · 시각 진행 n · 전환 n · 점멸 n`). Missing inputs append a note to `남은 경고` such as `애니매틱 미빌드`.

- [x] **Step 1: Failing tests** — `test_summary_survives_missing_inputs` (empty project → one note line, exit 0); `test_summary_lines_for_a_complete_fixture` (reuse the story-lint fixture + DNT block + board + look-frames); `test_key_transitions_limited_to_three_and_prioritised`; `test_visual_change_lines_follow_declared_axes`; `test_write_goes_into_latest_animatic_dir`; `test_credit_estimate_hash_untouched` (run `credit_estimate.py report` before and after `directing_summary --write`; `approval_basis` identical).
- [x] **Step 2–4:** FAIL → implement → PASS. **Step 5: Commit** — `feat(visual): directing_summary preview (DES-73 §3.4)`.

### Task 5: 컴파일러·브리지·문서 연결

**Files:**
- Modify: `video-preproduction-skills/scripts/directing_compiler.py` (`plan --project/--plt` → `visual_progression`, `beats[].visual_targets`), `scripts/stage_bridge.py`, `SKILL.md`(루트), `video-preproduction-skills/{film-editor,cinematographer,lighting-director,production-director,world-designer,storyboard-artist}/SKILL.md` (one-line pointers), `video-preproduction-skills/CHANGELOG.md`
- Test: `video-preproduction-skills/tests/test_directing_compiler_plt.py` (append), `qa/test_stage_bridge.py` (append)

**Interfaces:**
- Compiler: when the project's DNT carries a valid `visual_progression`, the plan gets top-level `visual_progression` (the block) and each beat in `key_beats` gets `visual_targets` (the `targets` object). No block → plan identical (hash unchanged).
- Bridge: P2 payload `look_pick = look_frames.decide(...)` plus `stop: bool` (true only for `ask` with `look-frames.json` present and no selection); DNT `mandatory_commands` += `visual_progression_check.py --project P --stage dnt --json`; P3 += `--stage p3`; P4 += `--stage board` and `transition_grammar_check.py --project P --json`; ANIM += `visual_progression_check.py --stage anim --analysis <ANIMATIC_ANALYSIS_JSON>` is NOT added (placeholder commands are skipped); QA-A and QA4 payload key `directing_preview = {command, path_hint}`; `strict_gate_commands` of DNT: `visual_progression_check.py … --strict`? **not** added (no strict mode exists; VP01/TR01 promotion is out of scope and noted in DES-73 §4 as deferred).
- Root `SKILL.md`: one sentence listing `look_frames.py`, `directing_summary.py`, `visual_progression_check.py`, `transition_grammar_check.py` (satisfies the orphan-script gate) and the new `references`-level data lives under the department folder.

- [ ] **Step 1: Failing tests** — compiler: `test_plan_carries_visual_progression_and_targets`, `test_plan_without_visual_progression_keeps_hash`; bridge: `test_dnt_p3_p4_commands_for_visual_checks`, `test_look_pick_modes_in_p2_payload`, `test_directing_preview_key_at_qaa_and_qa4`, `test_root_skill_lists_the_visual_tools`, existing `test_all_stage_mandatory_command_flags_exist_in_help` still passes.
- [ ] **Step 2–4:** FAIL → implement → PASS. **Step 5: Commit** — `feat(visual): compiler passthrough, bridge wiring and docs (DES-73 §4)`.

### Task 6: 검증과 상태

- [ ] **Step 1:** `cd video-preproduction-skills && python3 -m pytest -q -p no:cacheprovider` → all pass.
- [ ] **Step 2:** `python3 -m pytest -q --no-header -p no:cacheprovider qa tests` → only the 5 baseline failures.
- [ ] **Step 3:** gates listed in Global Constraints.
- [ ] **Step 4: Surface check** in a temp project: fill DNT visual block + board with a legacy `hardcut` and a `dissolve`, run all four tools, run `stage_bridge.py --project … --stage P2 --json` and read `look_pick`; render `directing_summary.py --project … --write`.
- [ ] **Step 5:** DES-73 → `active` with the approval-record row, `design_doc_status_check.py index`, commit.
