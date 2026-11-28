# T11 통합 검증·보고 요약 (`contents-production-skills` 1~3차 순증 이식)

- **대상 저장소:** `/home/declan/orca/workspaces/video-skills/t11-tech` (branch `DeclanJeon/t11-tech`, base `5b0c88b`)
- **원본 저장소 (읽기 전용):** `/home/declan/Documents/Projects/Products/04_Skills/Skills-and-Automation/contents-production-skills` (`HEAD` = `fcb657ed602d1c2687640d6e9c2e77369219d4da`)
- **검증 로그 파일:**
  - [t11-preproduction-tests.txt](t11-preproduction-tests.txt)
  - [t11-production-tests.txt](t11-production-tests.txt)
  - [t11-postproduction-tests.txt](t11-postproduction-tests.txt)
  - [t11-routing-boundary.txt](t11-routing-boundary.txt)
  - [t11-source-integrity.txt](t11-source-integrity.txt)

---

## 1. 티켓 완료 기준별 산출물·테스트 매핑

### 기준 1 — 1차 통합 완료
> 보드 HTML/PDF·분할기 승격·연결, `references/phase-contract.md` 누락 장비 연결 복원, `story-writer` 한국어 대사 후편집 선택 게이트 통합

| 영역 (담당 큐) | 변경/추가 파일 | 테스트 파일·명령 | 결과 |
|---|---|---|---|
| **스토리보드 문서·PDF·분할기** (item 48) | `video-preproduction-skills/scripts/{render_storyboard_document,storyboard_document,storyboard_document_inputs,storyboard_pdf,split_storyboard}.py`<br>`video-preproduction-skills/storyboard-artist/SKILL.md`<br>`video-preproduction-skills/storyboard-artist/references/storyboard-document-tools.md` | `test_storyboard_document.py`<br>`test_storyboard_pdf.py`<br>`test_split_storyboard.py` | **6 passed**<br>**9 passed**<br>**26 passed, 23 subtests passed** |
| **누락 장비 연결 복원** (item 53) | `references/phase-contract.md` (`camera-motion-reference-analysis`, `searching-social-media` — 부서가 아닌 선택적 외부 장비 명시) | `qa/routing-contract.test.mjs` (`phase contract restores optional external equipment links...`) | **1 passed** (라우팅 테스트 중 해당 케이스 통과) |
| **한국어 발화 후편집 선택 게이트** (item 49) | `video-preproduction-skills/scripts/{korean_script_postediting,korean_script_packet}.py`<br>`video-preproduction-skills/story-writer/SKILL.md`<br>`video-preproduction-skills/story-writer/references/{korean-script-postediting,korean-script-postediting-patterns}.md` | `test_korean_script_postediting.py`<br>`test_korean_script_gates.py`<br>`test_korean_script_cli.py` | **22 passed**<br>**31 passed**<br>**14 passed** |

### 기준 2 — 2차 통합 완료
> `film-editor` 애니매틱·컷 리듬 계측, `story-writer`·`performance-director` 무성 시각 서사 조건부 참조(`notice→land`), `cinematographer` 2D 평면도 투영, `concept-benchmark` 축 충돌 검사 및 `character-designer` MBTI/에니어그램 행동 렌즈

| 영역 (담당 큐) | 변경/추가 파일 | 테스트 파일·명령 | 결과 |
|---|---|---|---|
| **애니매틱·컷 리듬 계측** (item 50) | `video-preproduction-skills/film-editor/SKILL.md`<br>`video-preproduction-skills/film-editor/references/{animatic-direction,cut-rhythm-measurement}.md`<br>`video-preproduction-skills/scripts/{measure_cut_rhythm,render_sequence,sequence_contract,sequence_media,validate_sequence,validate_project}.py`<br>`video-preproduction-skills/tests/fixtures/sequence/` | `test_measure_cut_rhythm.py`<br>`test_rhythm_review_regressions.py`<br>`test_sequence_media.py`<br>`test_sequence_contract.py`<br>`test_validate_sequence.py` | **15 passed**<br>**9 passed**<br>**22 passed**<br>**17 passed**<br>**20 passed** |
| **무성 시각 서사 조건부 참조** (item 49) | `video-preproduction-skills/story-writer/SKILL.md`<br>`video-preproduction-skills/story-writer/references/silent-visual-storytelling.md`<br>`video-preproduction-skills/performance-director/SKILL.md`<br>`video-preproduction-skills/performance-director/references/silent-visual-storytelling.md` | `python3 scripts/check_skills.py` (링크·구조·예산 검사) | **20 skills, 613 est. tokens, findings: `[]`** |
| **2D 평면도·핀홀 투영** (item 51) | `video-preproduction-skills/cinematographer/SKILL.md`<br>`video-preproduction-skills/cinematographer/references/spatial-projection.md`<br>`video-preproduction-skills/scripts/{spatial_spec,render_projection}.py` | `test_spatial_projection.py` | **23 passed** |
| **브리프 축 충돌 검사** (item 52) | `video-preproduction-skills/concept-benchmark/SKILL.md`<br>`video-preproduction-skills/concept-benchmark/references/brief-axis-check.md`<br>`video-preproduction-skills/scripts/concept_check.py` | `test_concept_check.py` | **14 passed** |
| **MBTI/에니어그램 행동 렌즈** (item 52) | `video-preproduction-skills/character-designer/SKILL.md`<br>`video-preproduction-skills/character-designer/references/{mbti-lens,enneagram-lens}.md` | `python3 scripts/check_skills.py` (링크·구조·예산 검사) | **20 skills, 613 est. tokens, findings: `[]`** |

### 기준 3 — 3차 통합 완료
> 스틸 전용 영상(`still-only`) 라우팅 분기 및 선택형 웹툰 쇼츠(`webtoon-shorts`) 프로필 경계 연결

| 영역 (담당 큐) | 변경/추가 파일 | 테스트 파일·명령 | 결과 |
|---|---|---|---|
| **스틸 전용 분기 + 웹툰 쇼츠 경계** (item 53) | `SKILL.md` (루트)<br>`references/phase-contract.md`<br>`references/postproduction-slot.md`<br>`video-postproduction-skills/SKILL.md`<br>`video-postproduction-skills/references/still-only-assembly.md` | `video-postproduction-skills/tests/test_still_only_contract.py`<br>`qa/routing-contract.test.mjs` (`still-only route and optional webtoon-shorts boundary...`, `every local markdown reference...`) | **3 passed**<br>**해당 라우팅·링크·경계 테스트 모두 PASS** |

### 기준 4 — 원본 안전·계약 준수

| 점검 항목 | 확인 방법 | 관측 결과 |
|---|---|---|
| **원본 저장소(`SRC`) 무결성** | `git -C "$SRC" rev-parse HEAD` / `git -C "$SRC" status --porcelain` / `find "$SRC" -newermt "2026-11-28 00:00:00"` | `HEAD` = `fcb657ed602d1c2687640d6e9c2e77369219d4da` (`fcb657e`), **2026-11-28 변경 0건** (아래 소견 E 참고). |
| **단일 공개 오케스트레이터** | 루트 `SKILL.md` frontmatter 및 `qa/routing-contract.test.mjs` | 루트 `SKILL.md`만 `disable-model-invocation` 미설정(`False`)으로 단일 공개 진입점 유지. |
| **부서 `disable-model-invocation: true`** | 전체 34개 `SKILL.md` 전수 검사 | 루트 `SKILL.md` 제외 **33개** 부서/하위 패키지 `SKILL.md` (pre 20 + prod 5 + post 패키지/역할 9 − 중복 없음 = 33) 모두 `disable-model-invocation: true` 유지. |
| **`production-ledger` 무변경** | `git diff --stat $(git merge-base HEAD origin/main) -- video-preproduction-skills/production-ledger` | merge-base(`5b0c88b`) 대비 변경 **0건**, untracked **0건**. |
| **패키지 구조 무결성** | `check_skills.py`, `video-production-skills/scripts/check_package.py --json`, `video-postproduction-skills/scripts/check_package.py --json` | Pre: 20 skills / findings `[]`; Prod: 5 skills / findings `[]`; Post: `ok: true` / 8 roles / issues `[]`. |
| **비설치·비생성·비푸시** | `git log origin/main..HEAD` 및 도구 실행 기록 | 커밋 푸시·배포·패키지 설치·외부 유료 생성 실행 없음. |

### 기준 5 — 전체 테스트 실행 결과 및 소견 (Findings)

| 실행 명령 | 결과 | 비고 / 소유 항목 |
|---|---|---|
| `cd video-preproduction-skills && pytest -q` | **495 passed, 6 failed, 23 subtests passed** (Exit 1) | 아래 **소견 A** (`tests/test_leak_scan.py` 6건: 공개 저장소 제외 경로 미존재). `--ignore=tests/test_leak_scan.py` 실행 시 **492 passed, 23 subtests passed** (Exit 0). 이식 신규 13개 테스트 파일 **228 passed (+ 23 subtests)** 전원 통과. |
| `cd video-preproduction-skills && python3 scripts/check_skills.py` | **20 skills, 613 tokens, findings `[]`** (Exit 0) | 전체 통과. |
| `cd video-production-skills && pytest -q` | **Exit 4 (`ModuleNotFoundError: No module named 'production'`)** | 아래 **소견 B** (기존 `pyproject.toml` 실행 경로). |
| `cd video-production-skills && python3 -m pytest -q` | **154 passed in 39.55s** (Exit 0) | `video-production-skills/README.md` 공식 실행법으로 전원 통과. |
| `cd video-postproduction-skills && pytest -q` | **441 passed in 724.88s** (Exit 0) | 기존 438 + 신규 `test_still_only_contract.py` 3개 전원 통과. |
| `node --test qa/routing-contract.test.mjs` | **9 passed, 1 failed** (Exit 1) | 아래 **소견 C** (격리 worktree와 전역 `~/.agents/skills` 경로 불일치). |
| `python3 qa/boundary-check.py` / `python3 -m pytest qa/boundary-check.py -q` | **Exit 0** / **3 passed in 0.34s** (Exit 0) | 아래 **소견 D** 참고. |

---

## 2. 검증 소견 (Findings — 범위 외 코드 미수정)

1. **소견 A — `video-preproduction-skills/tests/test_leak_scan.py` 6건 실패 (기존 공개 저장소 범위 문제, T11 항목 외):**
   - 실패 6건(`test_term_layer_A`, `test_translated_concept_layer_B_korean`, `test_translated_concept_layer_B_other_language`, `test_paraphrase_shingle_layer_C`, `test_planted_leak_in_tree_detected`, `test_masked_skeleton_has_no_leak`)은 모두 `video-preproduction-skills/docs/examples/ref-prompt-01/` 부재로 발생했다.
   - `docs/publication-scope.md` 12행에 따라 원문 레퍼런스 자료(`ref-prompt-01/`)는 공개 저장소에서 의도적으로 제외되어 있으며, `test_leak_scan.py` 자체는 `origin/main` 대비 무변경이다. 같은 파일의 `test_real_tree_is_clean`은 **PASSED**하여 이번 T11 이식 파일에서 레퍼런스 내용 누출이 없음을 확인했다.
2. **소견 B — `video-production-skills` 베어 `pytest -q` 임포트 오류 (기존 패키지 설정 문제, T11 항목 외):**
   - `video-production-skills/pyproject.toml`에 `pythonpath = ["."]`가 없어 `pytest -q` 단독 실행 시 `ModuleNotFoundError: No module named 'production'`(Exit 4)가 발생한다. `video-production-skills/README.md`에 안내된 `python3 -m pytest -q`로 실행하면 **154 passed**로 전원 통과한다.
3. **소견 C — `qa/routing-contract.test.mjs`의 `installed registrations...` 1건 실패 (워크트리 환경 차이, item 53 계약 테스트는 전원 통과):**
   - `qa/routing-contract.test.mjs:111` 테스트는 전역 등록 경로(`~/.agents/skills/video-skills` 등)의 `realpath`가 현재 테스트 루트(`t11-tech` worktree)와 같기를 기대하지만, 전역 링크가 원본 저장소(`/home/declan/Documents/Projects/Products/04_Skills/Skills-and-Automation/video-skills`)를 가리키고 있어 실패했다. 설치·전역 링크 변경 금지 계약상 의도된 환경 차이이며, item 53에서 추가한 라우팅·참조·경계 테스트를 포함한 나머지 **9개 테스트는 모두 통과**했다.
4. **소견 D — `python3 qa/boundary-check.py` 단독 실행 특성 (기존 테스트 파일 형식, T11 항목 외):**
   - `qa/boundary-check.py`는 pytest 테스트 함수만 정의되어 있어 `python3 qa/boundary-check.py` 직접 실행 시 테스트를 수행하지 않고 Exit 0으로 종료된다. 파일 상단 주석(`python3 -m pytest qa/boundary-check.py -q`)으로 실행 시 **3 passed**로 통과한다.
5. **소견 E — `SRC`(`contents-production-skills`) 작업 트리 상태 관찰:**
   - `HEAD`는 `fcb657ed602d1c2687640d6e9c2e77369219d4da`이며, `creative-production/references/{explicit-video-execution.md,skill-map.md}` 2건(11-25/11-26) 외에 기존 사용자 수정 1건(`docs/superpowers/plans/2026-11-21-audio-caption-resume.md`, 11-21)과 기존 미추적 파일들(`.ultragoal/`, `.worktrees/`, `ai-delegation-loop/`, `docs/superpowers/specs/2026-11-21-*`, `qa/2026-11-23-motion-pipeline/`)이 함께 존재한다. 타임스탬프 검사 결과 **2026-11-28에 수정·생성된 파일은 0건**으로 T11 작업 중 `SRC` 변경이 없음을 확인했다.

---

## 3. 문서 갱신 내역 (item 54)
- [video-preproduction-skills/CHANGELOG.md](../video-preproduction-skills/CHANGELOG.md): 1~3차 통합 내역·신규 도구/참조·검증 요약 추가.
- [video-preproduction-skills/README.md](../video-preproduction-skills/README.md): 승격된 공식 도구 CLI 및 조건부 참조 목록 추가.
- [README.md](../README.md): `still-only` 조립 분기·`webtoon-shorts` 경계·프리프로덕션 추가 도구 및 본 요약 문서 링크 추가.
