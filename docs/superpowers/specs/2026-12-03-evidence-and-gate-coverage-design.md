# 렌더 증거 영수증 · 게이트 범위 · 미커밋 변경 정리 설계 — 2026-12-03

- 기준: `main` `8bab986` (origin 반영)
- 상태: **초안 — 사용자 승인 대기**
- 대상: 2026-12-03 후속 QA에서 남은 항목 3개 + 선택 항목 1개

## 1. 배경과 조사 결과

### 1.1 `test_catalogs` 실패의 실제 원인

`caption-direction/assets/tests/test_catalogs.py::test_catalog_recipe_support_and_evidence`는 정적 카탈로그 `catalogs/motion-recipes-v1.json`이 런타임 `recipes()`와 같은지 본다. 신규 모션 레시피 8개(`fade`·`slide`·`wipe_reveal`·`bounce`·`shake`·`karaoke_highlight`·`underline_sweep`·`blur_focus`)는 카탈로그에 `render_verified`, 런타임에 `implemented`로 나와 어긋난다.

런타임 상태는 고정값이 아니라 **영수증으로 계산**된다(`caption_design/motion_catalog.py`).

- 영수증 `caption_design/render-evidence.json`에 렌더러별 `fingerprint`·`runtime_signature`·검증된 레시피가 기록돼 있다.
- `fingerprint`는 `caption_design/` 아래 모든 `.py`(cli.py 제외)의 바이트 해시다(`implementation.renderer_fingerprint`).
- 현재 지문과 영수증이 같아야 `render_verified`, 다르면 `implemented`로 **자동 만료**된다. 설계 의도는 "소스가 바뀌면 증거가 초록불로 남지 않는다"이다.

커밋별 `ass` 지문:

| 커밋 | 지문 | 영수증과 일치 |
|---|---|---|
| `dced116`(영수증 기록), `a192f9b` | `102ba1e8…` | ✅ |
| `52ef9de` DES-31 (`profiles.py` +27줄) | `779d5058…` | ❌ 여기서 만료 |
| `8bab986` 현재 (`selector.py` 후속 연결 포함) | `e7093d23…` | ❌ |

`runtime_signature`(ffmpeg·폰트 등 환경)는 지금도 영수증과 같다. 즉 **환경은 그대로이고 소스 해시만 바뀌었다.**

실제 렌더 매트릭스는 지금 환경에서 통과한다: `test_actual_ass_motion_matrix` 8 + `test_actual_native_motion_matrix` 8 = **16 passed (38초)**.

결론: 카탈로그 주장은 "거짓"이 아니라 **영수증이 낡은 것**이다. 고칠 방법은 렌더 매트릭스를 다시 돌려 통과를 확인하고 영수증을 현재 지문으로 다시 기록하는 것이다. 그런데 이 영수증을 만들던 `assets/run_motion_acceptance.py`는 `dced116` 정리 때 삭제돼 **지금은 재기록 도구가 없다.**

### 1.2 이 실패가 숨어 있던 이유

- 포스트 `pyproject.toml`의 `testpaths = ["tests"]`라 `caption-direction/assets/tests`(282개, 약 6.5분)는 포스트 pytest에 포함되지 않는다.
- 저장소에 CI가 없다(`.github` 없음). 게이트는 QA 기록에 적힌 명령을 사람이 돌리는 방식이라, 기록에 없는 테스트 폴더는 아무도 돌리지 않는다.
- 같은 구조의 숨은 테스트 폴더가 더 있는지 아직 전수 확인하지 않았다(§4.2 B3에서 확인).

### 1.3 다른 세션의 미커밋 변경

`main` 작업 트리에 다른 세션이 2026-12-03 01:12에 남긴 수정이 있다(내 작업 아님).

- `references/remix-shorts-flucto.md` (+2/−1): 쇼츠 "고리텐션" 규칙(0~3초 실화면 B-roll 훅, 0~1.5초 단문 충격 훅, 2.5~3.5초 7~9컷, 엔딩 댓글 유도).
- `DES-30` (+4/−2): 쇼츠 서사 구조·리듬 파형 갱신, 한국 AI·비즈니스 롱폼 8~12분·분산 발행 원칙.

내용은 채널 운영 규칙이며 완성 여부를 내가 판단할 근거가 없다.

## 2. 목표 / 비목표 / 안티골

**목표**
- G1 `test_catalogs`가 실제 렌더 근거 위에서 통과한다.
- G2 영수증을 다시 기록하는 도구가 있고, 렌더 매트릭스가 모두 통과할 때만 기록한다.
- G3 저장소의 모든 테스트 폴더가 어떤 게이트에 포함되는지 기계적으로 확인된다.
- G4 다른 세션 변경의 처리가 사용자 결정으로 정리된다.

**비목표**
- 모션 레시피 동작·렌더러 변경
- CI(GitHub Actions) 도입
- 포스트 pytest 속도 개선(선택 항목 D로 분리)

**안티골**
- 카탈로그 JSON만 `implemented`로 고쳐 테스트를 초록으로 만드는 것(검증된 기능의 증거를 지우는 것)
- 렌더를 돌리지 않고 영수증 해시만 갱신하는 것
- 다른 세션의 변경을 내 커밋에 섞거나 되돌리는 것

## 3. 접근 방식

### A. 영수증 재기록 방식

| 안 | 내용 | 득실 |
|---|---|---|
| **A1 (권장)** | 재기록 도구 `assets/record_render_evidence.py` 추가: 렌더 매트릭스 16건을 실제로 실행하고 모두 통과하면 현재 지문·환경 서명으로 영수증 작성. 하나라도 실패·skip이면 기록하지 않고 종료 코드 1 | 근거가 남고 반복 가능. 도구 1개와 테스트가 늘어난다 |
| A2 | 렌더를 수동으로 돌린 뒤 영수증 JSON의 해시를 손으로 갱신 | 가장 빠르지만 안티골 2에 해당. 다음 만료 때 같은 문제 반복 |
| A3 | 카탈로그를 `implemented`로 낮춤 | 안티골 1. 검증 상태를 근거 없이 낮춘다 |

### B. 지문 범위

| 안 | 내용 | 득실 |
|---|---|---|
| **B1 (권장)** | 현재대로 `caption_design/` 전체 해시 유지 | 보수적. 렌더와 무관한 `selector.py`·`profiles.py` 수정에도 만료되지만, A1 도구로 40초면 재기록 |
| B2 | 렌더 경로 모듈만 해시 | 만료 빈도는 줄지만 "어떤 모듈이 렌더에 영향을 주는가"를 잘못 정하면 낡은 증거가 초록으로 남는다. 설계 의도(자동 만료)를 약화 |

### C. 게이트 범위

| 안 | 내용 | 득실 |
|---|---|---|
| **C1 (권장)** | 루트 게이트 실행기 `qa/run_gates.py` 추가(`--quick` / `--full`). 패키지별 pytest·caption-direction·검사 명령·링크·수락 검사(읽기 전용)를 한 번에 돌리고 결과 표를 출력. 함께 "게이트 범위 테스트"로 저장소의 모든 `test_*.py` 폴더가 실행기 목록에 있는지 단언 | 숨은 테스트가 다시 생기지 않는다. QA 기록의 명령 목록이 코드가 된다 |
| C2 | 포스트 `testpaths`에 caption-direction 추가 | 간단하지만 포스트가 25~43분에서 더 길어지고, 다른 숨은 폴더 문제는 남는다 |
| C3 | QA 문서 체크리스트에만 추가 | 비용 0이나 이번과 같은 누락이 반복된다 |

### D. 다른 세션 변경 — **사용자 결정 필요**

| 안 | 내용 |
|---|---|
| D1 | 그대로 둔다(작성 세션이 마무리) |
| D2 | 내용을 확인한 뒤 별도 커밋(`docs: shorts high-tension rules (from session 2026-12-03 01:12)`)으로 반영. 링크·`check_skills` 검사만 통과시키고 내용은 수정하지 않음 |
| D3 | 되돌림 — 권장하지 않음(작업 손실) |

권장은 D1이며, 작성 세션이 끝났다고 확인해 주시면 D2.

## 4. 설계

### 4.1 A1 — 영수증 재기록 도구

- 파일: `video-postproduction-skills/caption-direction/assets/record_render_evidence.py`
- 동작:
  1. `pytest tests/test_motion_ass.py::test_actual_ass_motion_matrix tests/test_motion_native.py::test_actual_native_motion_matrix --junitxml=<임시>` 실행.
  2. JUnit에서 렌더러별로 `NEW_RECIPES` 8개가 모두 `passed`인지 확인(실패·skip·누락이 있으면 그 렌더러는 기록하지 않음).
  3. 통과한 렌더러만 `RendererReceipt(renderer, renderer_fingerprint(r), runtime_signature(r), recipes, evidence_refs)`로 `render-evidence.json`을 다시 쓴다. 한 렌더러라도 빠지면 종료 코드 1.
  4. `--check`: 쓰지 않고 현재 영수증이 지문·환경과 맞는지만 보고(만료 렌더러 목록 출력).
- 테스트(실패 먼저): 렌더 결과를 모킹한 JUnit으로 ①전부 통과 → 기록, ②한 건 실패 → 미기록·코드 1, ③skip → 미기록, ④`--check`가 만료를 보고.
- 실행: 도구 실행 → `test_catalogs` 통과 확인. 카탈로그 JSON은 바꾸지 않는다(이미 `render_verified`가 맞는 주장이 된다).
- 문서: `caption-direction/references/caption-motion-v2.1.md`에 "`caption_design/` 수정 후 `record_render_evidence.py` 실행" 한 줄.

### 4.2 C1 — 게이트 실행기와 범위 검사

- 파일: `qa/run_gates.py`, `qa/gates.toml`(게이트 목록 데이터), `qa/test_gate_coverage.py`
- `gates.toml`의 각 항목: `name`, `cwd`, `cmd`, `tier`(`quick` | `full`), `covers`(포함하는 테스트 폴더 경로 목록).
- 초기 목록:

| name | tier | 비고 |
|---|---|---|
| pre-pytest | quick | 약 1~3분 |
| prod-pytest | quick | 약 1.5~4분 |
| root-pytest (`qa tests`) | quick | 약 0.5분 |
| caption-direction-pytest | full | 약 6.5분, **신규 편입** |
| post-pytest | full | 약 25~43분 |
| check-skills / check-package×2 / md-links / source-registry / routing-contract | quick | |
| post-acceptance (읽기 전용 검사) | full | 쓰는 `--snapshot`은 포함하지 않음 |
| render-evidence `--check` | quick | A1 도구 |

- `run_gates.py --quick|--full [--only NAME]`: 순서대로 실행해 로그를 `qa/.gate-logs/`(gitignore)에 남기고 이름·결과·시간 표를 출력. 하나라도 실패하면 종료 코드 1. 추적 파일을 바꾸는 명령은 넣지 않는다.
- `test_gate_coverage.py`: 저장소의 추적된 `test_*.py`가 있는 모든 폴더가 어떤 게이트의 `covers` 안에 있음을 단언. 의도적으로 제외할 폴더는 `gates.toml`의 `excluded`에 사유와 함께 적는다(사유 없는 제외는 실패).
- B3 전수 확인: 이 테스트를 처음 돌려 나오는 미포함 폴더를 목록화하고, 각각 게이트에 넣거나 사유를 적어 제외한다. 미포함 폴더에서 실패가 나오면 이번처럼 원인을 조사해 별도로 보고한다(임의로 고치지 않음).
- 문서: 루트 README "검증" 절과 `qa/full-qa-*` 기록 형식에 `python3 qa/run_gates.py --full`을 정본 명령으로 적는다.

### 4.3 D — 다른 세션 변경

사용자 결정에 따른다. D2를 고르면 이 작업의 마지막에 별도 커밋으로 반영하고, 그 전에는 건드리지 않는다. 이 설계의 브랜치·worktree 작업은 해당 파일을 포함하지 않는다.

### 4.4 선택 항목 E — 포스트 pytest 속도 (승인 시에만)

- 1단계(조사만): `--durations=30`으로 느린 테스트 상위 목록과 원인 분류(실제 ffmpeg 인코딩·Craft 네이티브·반복 픽스처 생성).
- 2단계는 조사 결과를 보고 별도 설계. 이 설계에서는 구현하지 않는다.

## 5. 작업 순서와 게이트

1. 격리 worktree(`--detach` 후 브랜치).
2. A1: 도구 테스트(실패 먼저) → 도구 구현 → 실제 렌더 실행으로 영수증 재기록 → `test_catalogs` 통과.
3. C1: 범위 테스트(실패 먼저: caption-direction 미포함) → `gates.toml`·실행기 → B3 전수 확인.
4. `python3 qa/run_gates.py --full` 전체 통과. 포스트 수락 스냅숏 범위(264개 파일)에는 caption-direction 중 `SKILL.md`만 들어 있으므로, 이 작업이 그 파일이나 포스트 `tests/`·`postproduction/`을 건드리지 않으면 수락 증거 재기록은 필요 없다. 건드리게 되면 기존 절차(`--snapshot` → JUnit pytest)로 재기록한다.
5. QA 기록 추가 → `main` 병합 → 정본 경로 `--quick` 재확인 → push(이번 요청 범위에 포함되면).
6. D2가 선택됐다면 마지막에 별도 커밋.

완료 판정: G1~G3 충족, `run_gates.py --full` 0 실패, G4는 사용자 결정대로 처리.

## 6. 결정이 필요한 것

1. **A: 영수증 재기록 방식** — 권장 A1.
2. **B: 지문 범위** — 권장 B1(현행 유지).
3. **C: 게이트 범위** — 권장 C1.
4. **D: 다른 세션 변경** — 권장 D1, 작성 세션이 끝났다면 D2.
5. **E: 포스트 속도 조사** — 포함 여부.

## 7. 구현자에게 맡기는 것

- `gates.toml` 형식 세부와 표 출력 서식.
- 렌더 매트릭스 JUnit 파싱 방식(포스트 `acceptance.junit_nodes`를 재사용할 수 있으면 재사용).
