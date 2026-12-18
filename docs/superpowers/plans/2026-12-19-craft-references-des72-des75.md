# Craft References, Series Engine & Design Governance (DES-72 / DES-75) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 작법·구도·애니메이션 참조 문서 8종과 시리즈 엔진 검사, 시각 작법서 근거 등록, 설계 문서 관리 정비를 구현하고, 장르 카드 근거 재부착은 사람이 승인할 **검토 목록**까지만 만든다.

**Architecture:** 참조 문서는 "무엇 / 언제 / 언제 쓰지 않나 / 연결 필드" 4줄 형식의 개념 요약과 출처 ID만 담고, 각 부서 `SKILL.md`가 조건부로 읽도록 연결한다. 시리즈 엔진은 `serial_continuity.check_project_bible`의 경고 하나로 추가한다. 문서 관리는 `design_doc_status_check.py`에 중복 번호 경고(`DD08`)를 더하고 상태 표기를 문서 자체 선언에 근거해서만 정규화한다.

**Tech Stack:** Python 3.12+, pytest, Markdown.

**Spec:** `video-preproduction-skills/docs/design/72-story-structure-profiles-and-craft-references.md` §2.3·2.5·2.7, `75-composition-animation-references-and-design-governance.md` §2.1–2.4.

## Global Constraints

- 참조 문서에는 책 문장·장 구성·도판을 옮기지 않는다. 항목은 4줄(`무엇`/`언제`/`쓰지 않을 때`/`연결`)이고 출처는 레지스트리의 `SRC-…` ID로만 적는다. 연속 30자 이상의 원서 인용 금지.
- 모든 수치·원칙은 `confidence: I`(작법 관행)임을 문서 머리에 밝히고 실측 근거로 인용하지 않는다.
- 새 검사는 경고 모드. `series_bible`의 엔진 경고는 `serial=true`이고 합본(compilation)이 아닐 때만.
- 사본이 비어 있는 책(2026-12-18 확인: 프레임드 잉크 md 508B, 영화 조명 md 406B, 피라미드 원리 md 비어 있음)은 근거로 인용하지 않는다.
- 설계 문서 상태는 문서 본문이 스스로 밝힌 구현·검증 상태가 있을 때만 `상태: \`…\`` 표준 줄로 바꾼다. 근거가 없으면 건드리지 않고 보고서에 남긴다.
- 장르 카드 파일(`genre-cards/*.yaml`)은 이 계획에서 수정하지 않는다.
- 마지막 작업에서 `video-preproduction-skills` pytest, `pytest qa tests`(베이스라인 실패 5건 외 신규 0), `check_skills.py`, `design_doc_status_check.py check`, `check_md_links`, `lint_code_registry.py check`(RP10·SD16 외 없음).

## Review Focus

1. **참조 문서가 길어져 에이전트가 매번 다 읽음** — 각 문서 상단 요약 5줄 이내, 각 SKILL은 조건부 로드만 → Task 2 `test_reference_docs_are_short_and_four_line_items`.
2. **책 문장을 그대로 옮김** — 아카이브 본문과 30자 이상 연속 일치가 없다 → Task 2 `test_no_long_verbatim_overlap_with_archive_texts`(아카이브가 마운트된 경우만 실행, 없으면 skip 사유 기록).
3. **시리즈 엔진 경고 오탐** — 단편·합본·엔진이 있는 연재는 경고 없음 → Task 1 `test_engine_warning_only_for_serial_non_compilation_without_engine`.
4. **사본이 빈 책을 근거로 등록** — 레지스트리 행에 `사본 불완전` 표기가 있고 참조 문서가 그 ID를 인용하지 않는다 → Task 3 `test_empty_copies_are_not_cited`.
5. **상태 소급 표기가 사실과 다름** — 바꾼 문서는 전부 본문 자체 선언이 있고 보고서에 근거 줄이 있다 → Task 4 `test_status_changes_are_backed_by_own_declaration`.

---

### Task 1: 시리즈 엔진 경고

**Files:**
- Modify: `video-preproduction-skills/scripts/serial_continuity.py` (`check_project_bible`), `video-preproduction-skills/docs/design/17-episodic-serial-contract.md` (QA-EP1 권장 항목 + §9 `engine`)
- Test: `qa/test_series_engine.py`

**Interfaces:** `series-bible.json` optional `engine {recurring_conflict, why_it_renews, pilot_type ∈ {premise, non_premise}, pilot_promise}`. New finding kinds (severity warning, entity `series-bible.json:engine`): `series_engine_missing`, `series_engine_incomplete` (missing/empty field), `series_engine_pilot_type` (invalid value).

- [x] **Step 1: Failing tests** — `test_engine_warning_only_for_serial_non_compilation_without_engine` (serial project without engine → `series_engine_missing`; with full engine → none; compilation → none; non-serial with bible → none); `test_incomplete_engine_lists_missing_fields`; `test_invalid_pilot_type`; `test_engine_does_not_change_existing_findings` (a bible that produced N findings before still produces the same N plus the engine one).
- [x] **Step 2: Run** `python3 -m pytest qa/test_series_engine.py -q` → FAIL.
- [x] **Step 3: Implement** in `check_project_bible` after `analyze_bible`; add one QA-EP1 bullet ("엔진 한 문장, 권장") and a §9 paragraph to DES-17.
- [x] **Step 4: Run** the new tests plus the existing serial tests (`python3 -m pytest qa -q -k "serial or series"`) → PASS.
- [x] **Step 5: Commit** — `feat(story): series engine field and warning (DES-72 §2.3)`.

### Task 2: 작법 참조 문서 4종 (DES-72 §2.5)

**Files:**
- Create: `video-preproduction-skills/story-writer/references/story-craft-core.md`, `dialogue-craft.md`, `adaptation.md`, `argument-structure.md`
- Modify: `video-preproduction-skills/story-writer/SKILL.md` (조건부 로드 한 단락)
- Test: `video-preproduction-skills/tests/test_craft_references.py`

**Interfaces:** each file begins with `# <제목>` and a 3–5 line "쓰는 법" paragraph stating `confidence: I`; items are `### <개념>` headings followed by exactly four bullet lines starting `- 무엇:`, `- 언제:`, `- 쓰지 않을 때:`, `- 연결:`; every `SRC-…` id used exists in `references/knowledge-source-registry.csv`; `argument-structure.md` does not cite `SRC-MINTO-PYRAMID` as evidence (copy incomplete) — it may name it in a "사본 확인 전" note only.
Conditional loads in `story-writer/SKILL.md`: core always (short), dialogue when SCR has dialogue, adaptation when a source work is supplied, argument when `story_mode=argument`.

- [x] **Step 1: Failing tests** — `test_reference_docs_exist_and_use_four_line_items`; `test_reference_docs_are_short_and_four_line_items` (≤ 140 lines each; every `###` item has the four bullets in order); `test_source_ids_resolve_to_registry`; `test_story_writer_skill_conditionally_loads_all_four`; `test_argument_doc_marks_minto_copy_unchecked`; `test_adaptation_doc_has_rights_gate_first` (first numbered step mentions 권리); `test_no_long_verbatim_overlap_with_archive_texts` (skips with reason if the archive path is missing).
- [x] **Step 2: Run** → FAIL. **Step 3: Write the four documents** from DES-72 §2.5 a–d tables and rules (concepts, connection fields to DES-70, SRC ids). **Step 4: Run** → PASS; `check_skills.py` findings `[]`.
- [x] **Step 5: Commit** — `docs(story): craft reference documents and conditional loads (DES-72 §2.5)`.

### Task 3: 구도·애니메이션 참조와 시각 근거 (DES-75 §2.1–2.3)

**Files:**
- Create: `cinematographer/references/composition-craft.md`, `storyboard-artist/references/panel-readability.md`, `performance-director/references/animation-acting.md`, `film-editor/references/animation-timing.md` (all under `video-preproduction-skills/`)
- Modify: the four departments' `SKILL.md` (conditional load), `production-qa/references/qa3-sheet.md` (+2 human-check items), `docs/design/25-motion-comic-contract.md`, `26-anim-2d-contract.md`, `27-anim-3d-contract.md` (link in 열린 항목), `references/knowledge-source-registry.csv` (+13 rows: SRC-KENWORTHY-MASTERSHOTS, SRC-MATEU-FRAMEDINK, SRC-PEARLMAN-RHYTHM, SRC-REISZ-EDITING, SRC-ALTON-PAINTING, SRC-MALKIEWICZ-LIGHTING, SRC-LUMET-MAKING, SRC-WILLIAMS-SURVIVAL, SRC-STANCHFIELD-DRAWN, SRC-CRISTIANO-STORYBOARD, SRC-HU-STORYBOARD, SRC-PAEZ-STORYBOARD, SRC-MURCH-CONVERSATIONS; SRC-HOOKS-ACTING and SRC-CULHANE-ANIM already exist)
- Test: `video-preproduction-skills/tests/test_craft_references.py` (append), `qa/test_knowledge_source_registry.py` (append)

**Interfaces:** same four-line item format and registry rules as Task 2. Registry rows: `type=book`, `access=print_or_library`, `license_boundary="원문 복사 금지. 개념과 위치 메모만. 로컬 사본 재배포 금지"`, `last_checked=2026-12-19`, `notes` = archive path if the file exists and is ≥ 2000 bytes, else `사본 불완전(내용 없음): <path>` or `사본 미확인`. Documents cite only ids whose `notes` do not start with `사본 불완전`/`사본 미확인`.

- [x] **Step 1: Failing tests** — `test_visual_reference_docs_follow_the_format`; `test_empty_copies_are_not_cited` (parse registry notes; no document in the four new references nor the Task 2 ones cites an unverified id); `test_registry_has_visual_craft_rows`; `test_qa3_sheet_has_value_grouping_and_eye_trace_checks`; `test_medium_contracts_link_animation_references`; `test_departments_load_their_reference_conditionally`.
- [x] **Step 2–4:** FAIL → write documents/rows/edits → PASS. **Step 5: Commit** — `docs(craft): composition and animation references, visual sources, QA3 checks (DES-75 §2.1-2.3)`.

### Task 4: 설계 문서 관리 (DES-75 §2.4)

**Files:**
- Modify: `scripts/design_doc_status_check.py` (add `DD08` duplicate number), `references/lint-code-registry.csv` (register DD08), `SKILL.md` (DES-47 link label), `docs/design/62-shortform-planning-structure-and-delivery-gaps.md` §4.18 (suffix rule line), six design documents' status lines (see below)
- Create: `docs/qa/2026-12-19-design-doc-governance.md`
- Test: `qa/test_design_doc_status_check.py` (create or append to the existing file `qa/test_design_doc_status_check.py`)

**Interfaces:** `DD08` (warning): two design documents share a numeric prefix and one of them has no `-SUFFIX` while the other has one is fine; two with no suffix, or the same suffix, is a warning. The report lists each of the 13 documents with: raw status text, proposed standard status, evidence (the document's own quoted declaration), and "applied"/"left" (left when the document declares nothing). Status lines are normalized only for DES-10, 11, 22, 41, 46, 63-style documents that declare implementation themselves: DES-10 → `active`, DES-11 → `active`, DES-41 → `active`, DES-46 → `active`, DES-22 → `review` (declares "실제 작품 적용 검증 없음"), DES-63 already `active`; the other documents (DES-13, 14a, 34, 42, 43, 48, 49) are left and listed.

- [x] **Step 1: Failing tests** — `test_duplicate_number_without_suffix_warns_dd08`; `test_suffixed_variants_do_not_warn`; `test_real_repository_has_no_dd08`; `test_root_skill_links_provider_doc_sync_as_des47`; `test_status_changes_are_backed_by_own_declaration` (for each normalized document the original text before the change is quoted in the report file); `test_governance_report_lists_all_remaining_documents`.
- [x] **Step 2–4:** FAIL → implement → PASS (`python3 scripts/design_doc_status_check.py check` 0 error, DD01 count drops by the number normalized). **Step 5: Commit** — `docs(governance): DD08, status normalisation from own declarations, DES-47 label (DES-75 §2.4)`.

### Task 5: 장르 카드 근거 검토 목록 (DES-72 §2.7, 적용 금지)

**Files:**
- Create: `video-preproduction-skills/scripts/story_card_evidence_review.py`, `docs/research/2026-12-19-story-card-evidence-review.md` (generated)
- Test: `video-preproduction-skills/tests/test_story_card_evidence_review.py`

**Interfaces:** `build_review(cards_dir: Path) -> list[dict]` returns one row per `dept: story-writer` directive: `{id, card, key, rule, confidence, current_evidence, suggested: [ids], basis}` where `suggested` comes from a fixed key→sources table (`story.reveal_timing` → `POS-*` by card name + `SRC-SNYDER-STC`/`SRC-MCKEE-STORY` only when the rule text mentions 반전/전환/공개; `structure.act_structure` → `SRC-YORK-WOODS`, `SRC-SNYDER-STC`; `story.trope_beat` → none unless keywords match; `hook.first_second` → `SRC-DES17`; etc., table in the module) and `basis` names the matched keyword. CLI: `--write <md>` writes the review table; it never modifies a card.

- [x] **Step 1: Failing tests** — `test_one_row_per_story_writer_directive` (count equals a direct YAML scan); `test_review_never_touches_cards` (card file hashes unchanged after `--write`); `test_suggestions_are_registered_ids` (each suggested id exists in the registry or `POS-*` in the structure profiles); `test_rows_without_a_match_are_listed_with_none`; `test_markdown_has_approval_columns` (`승인` column present, empty).
- [x] **Step 2–4:** FAIL → implement → PASS → generate the review file. **Step 5: Commit** — `docs(story): story-card evidence review list for approval (DES-72 §2.7)`.

### Task 6: 검증

- [ ] **Step 1:** `cd video-preproduction-skills && python3 -m pytest -q -p no:cacheprovider` → all pass.
- [ ] **Step 2:** `python3 -m pytest -q --no-header -p no:cacheprovider qa tests` → only the 5 baseline failures.
- [ ] **Step 3:** `check_skills.py` findings `[]`; `design_doc_status_check.py check` 0 error; `check_md_links` 0 broken; `lint_code_registry.py check` only RP10·SD16; `prompt-guides/verify.py -q` 0.
