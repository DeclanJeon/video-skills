# REL-01. 릴리스 · 시스템 배포 안전 설계

작성: 2026-12-03. 대상: 이 저장소의 커밋 → `main` 병합 → `origin` push → 설치 시스템(에이전트 런타임 스킬 + CLI) 갱신.

이 문서는 "무엇을 하면 되는가"가 아니라 **무엇을 해도 깨지지 않는가**를 정한다. 절차 체크리스트는 [작업지시서](../plans/2026-12-03-release-and-system-update-work-order.md)에 있다.

## 1. 범위

| 포함 | 제외 |
|---|---|
| 작업 트리 → 커밋 → `main` → `origin/main` 반영 | 새 스킬 계약·엔진 설계 |
| 설치된 스킬(심볼릭 링크·복사본) 최신화 검증 | 외부 생성·업로드·게시·유료 실행 |
| CLI(free-pi) 버전 갱신과 재시작 안내 | 원본 레퍼런스 자료·비공개 아카이브 게시 |

## 2. 현재 구조 (2026-12-03 실측)

| 사실 | 값 | 확인 방법 |
|---|---|---|
| 정본 저장소 | `/home/declan/Documents/Projects/Products/04_Skills/Skills-and-Automation/video-skills` | `git remote -v` |
| 원격 | `https://github.com/DeclanJeon/video-skills.git` (public, `main`) | 같은 명령 |
| 작업 트리 | 수정 11 · 미추적 11 = 21 경로 | `git status --porcelain -uall` |
| 지역/원격 차이 | `main`이 `origin/main`보다 **1 커밋 앞** (`8b9017b`) | `git rev-list --left-right --count origin/main...main` |
| 스킬 설치 방식 | 6개 런타임의 스킬 5종이 모두 **절대경로 심볼릭 링크** → 이 저장소 | `ls -la ~/.agents/skills` 등 |
| 복사 배포 스킬 | `second-brain`만 9개 런타임에 **실제 복사본**(`scripts/install.py`) | `install.py` `build_runtimes()` |
| CLI | `free-pi-cli@0.6.29` (npm prefix `~/.local/opt/flucto-cli`), 최신 0.6.30 | `npm view free-pi-cli version` |
| 게이트 | `python3 qa/run_gates.py --quick`(12개) / `--full` | `qa/gates.toml` |

핵심 성질 두 가지. 첫째, 스킬은 링크라서 **push만으로 시스템이 최신이 된다**(복사 단계 불필요, stale 사본이 생길 수 없음). 둘째, 커밋되지 않은 파일은 `qa/check_md_links.py`가 **git-tracked 파일만** 대상으로 삼기 때문에 "링크 깨짐"으로 보고된다 — 즉 `md-links` 실패는 작업 내용의 결함이 아니라 **커밋 전 상태의 정상 신호**일 수 있다.

## 3. 불변 조건 (깨지면 중단)

| ID | 조건 | 깨졌을 때 |
|---|---|---|
| I1 | `origin/main`에 들어가는 커밋은 게이트를 통과한 트리다 | 커밋 전 `run_gates --quick` 재실행 |
| I2 | push는 **fast-forward**만. `--force`, `--force-with-lease` 금지 | 거부되면 병합 방식 재검토(§6) |
| I3 | 기존 커밋·이력 재작성 금지(`rebase -i`, `commit --amend`로 원격 커밋 수정 금지) | 되돌리기는 `git revert`(§7) |
| I4 | 보호 대상(원본 레퍼런스, 비공개 아카이브, 자격증명, 로컬 agent state)은 스테이징·게시하지 않는다 | `git status`로 경로 확인 후 해제 |
| I5 | 설치는 **이미 있는 도구를 재사용**한다. 새 설치·전역 등록 변경은 이 릴리스 범위가 아니다 | 범위를 벗어나면 사용자 승인 |
| I6 | 시스템 갱신은 되돌릴 수 있어야 한다(링크 재지정·CLI 버전 핀) | 되돌리기 경로 없는 변경은 하지 않는다 |
| I7 | **새 기능·수정이 `main`에 들어가면 릴리스 기록을 반드시 남긴다**: ① `video-preproduction-skills/CHANGELOG.md` 최상단에 날짜·버전 항목, ② 세 패키지 `manifest.json`·`pyproject.toml`·README 버전 배지 동기(`qa/test_package_versions.py`), ③ 후반 소스가 바뀌었으면 인수 스냅샷·JUnit 재기록, ④ `docs/release/notes-<버전>.md` 전체 노트, ⑤ 태그 `v<버전>`과 GitHub Release(같은 노트). 노트에는 추가·수정·검증 수치·**알려진 한계(미검증 사항 포함)** 를 쓴다. 날짜는 `date`로 확인하고 추정하지 않는다 | 기록 없이 푸시했다면 다음 작업 전에 보충 릴리스 노트를 남긴다 |

## 4. 위험과 방어

| # | 위험 | 발생 조건 | 방어 |
|---|---|---|---|
| R1 | 남의 미커밋 변경을 내 작업으로 오인 | 병렬 세션이 같은 트리를 씀 | `git status -uall`로 **경로 단위** 확인 후 `git add <경로>`만. `git add -A`/`-a` 금지 |
| R2 | 미추적 신규 파일 누락 | `git add`에 디렉터리만 지정 | 신규 파일은 경로를 명시해 개별 추가, `git diff --cached --stat`로 개수 대조 |
| R3 | 링크 검사 오탐 | 신규 `.md`가 추적 전 | 커밋 후 `md-links` 재실행으로 확인(추적 전 실패는 정상) |
| R4 | 게이트 실패를 새 결함으로 오진 | 환경 의존 테스트(외부 설치 패키지) | 실패 테스트가 바꾼 파일을 참조하는지 확인. 아니면 **기존 환경 공백**으로 분리 기록 |
| R5 | 원격 거부(비-fast-forward) | 원격이 앞서 있음 | `git fetch` → 로컬 `main`에 `merge --ff-only` 또는 원격 작업을 먼저 병합. force 금지 |
| R6 | 배포 후에도 낡은 스킬 사용 | 링크가 아닌 복사본·캐시 | 링크 해석 경로(`readlink -f`)와 mtime 확인, 세션 재시작 |
| R7 | CLI 갱신이 진행 중 작업을 끊음 | 세션 중 바이너리 교체 | CLI 갱신은 **커밋·push 뒤 마지막 단계**에서만. 재시작 필요성을 먼저 알린다 |
| R8 | 증거 없는 "완료" 주장 | 실행하지 않은 테스트를 통과로 서술 | 결과 표·로그 경로를 그대로 인용. 미실행은 미실행으로 쓴다 |

## 5. 단계 설계

각 단계는 **선행 조건 → 실행 → 사후 조건**을 갖는다. 사후 조건이 거짓이면 다음 단계로 넘어가지 않는다.

### S0. 사전 점검 (읽기 전용)

- 선행: 없음.
- 실행: `git status -uall`, `git rev-list --left-right --count origin/main...main`, `git fetch --dry-run`, 브랜치·worktree 목록, 게이트 1회.
- 사후: 변경 경로가 **전부 이번 작업의 것**이고, 원격이 앞서 있지 않으며, 실패 게이트의 원인이 분류돼 있다.

### S1. 커밋 (경로 단위)

- 선행: S0 통과.
- 실행: 경로 명시 `git add` → `git diff --cached --stat`로 스테이징 목록 검토 → 한 주제 한 커밋으로 커밋 메시지 작성(무엇·왜, 검증 근거 포함).
- 사후: 스테이징된 경로 집합 == S0에서 승인한 집합. 커밋 후 `git show --stat HEAD`가 그 집합과 일치.

### S2. 검증 (커밋 트리 기준)

- 선행: S1 완료(추적 상태가 확정됨).
- 실행: `python3 qa/run_gates.py --quick`, 필요 시 `--full`.
- 사후: 모든 실패가 **(a) 해결됨 · (b) 환경 공백으로 분류됨** 중 하나. (b)는 실패 테스트 경로와 이번 커밋 경로의 교집합이 0임을 근거로 적는다.

### S3. 병합·push (`main`)

- 선행: S2 통과.
- 실행: 현재 브랜치가 `main`이 아니면 `main`으로 병합(fast-forward 가능하면 ff-only) → `git fetch` → `git push origin main`.
- 사후: `git rev-list --left-right --count origin/main...main` == `0 0`.

### S4. 시스템 배포 (스킬)

- 선행: S3 완료(원격이 정본).
- 실행: 6개 런타임의 5개 스킬 링크가 존재·해석 가능한지 확인, 끊긴 링크만 재생성. 복사 배포 스킬(`second-brain`)은 `python3 scripts/install.py`로 재동기화(내용 동일하면 아무것도 하지 않음), 지침 규칙은 `--refresh-rules`.
- 사후: 모든 링크가 같은 정본을 가리키고, 복사본과 원본의 파일 해시가 일치한다.

### S5. 시스템 배포 (CLI) + 기록

- 선행: S4 완료.
- 실행: `npm install -g free-pi-cli@latest`(prefix `~/.local/opt/flucto-cli`) → `free-pi --version` 확인 → 재시작 필요 안내. 이어서 두 번째 뇌에 원장·세션 노트 기록(`log_agent_run.py --build`).
- 사후: 버전 출력이 최신과 일치하고, 원장 1행 + 세션 노트 1건이 생성됐다.

## 6. 원격이 앞서 있을 때

1. `git fetch origin` → `git log --oneline HEAD..origin/main`으로 원격 추가분 확인.
2. 로컬 `main`에서 `git merge --ff-only origin/main`이 되면 그대로 진행.
3. ff-only가 불가능하면 `git merge origin/main`으로 병합 커밋을 만든 뒤 S2를 **다시** 돌린다.
4. 충돌 해소는 사람이 판단한다. 자동 해소·force push·이력 재작성 금지.

## 7. 되돌리기

| 대상 | 방법 | 금지 |
|---|---|---|
| 원격 커밋 | `git revert <sha>` → S2 → push | `push --force` |
| 스킬 링크 | 끊긴 링크 삭제 후 정본 경로로 재생성 | 디렉터리 재귀 삭제 |
| 복사 배포 스킬 | `scripts/install.py` 재실행(원본 기준 동기화) | 대상 폴더 수동 편집 |
| CLI | `npm install -g free-pi-cli@<이전 버전>` | 세션 중 강제 재시작 |

## 8. 이번 릴리스의 실패 분류 (S0 결과)

| 게이트 | 결과 | 분류 | 근거 |
|---|---|---|---|
| pre-pytest | PASS (649 passed) | — | `qa/.gate-logs/pre-pytest.log` |
| genre-kb-pytest | PASS (29) | — | `genre-kb-pytest.log` |
| routing-contract | PASS | — | `routing-contract.log` |
| caption-standalone | PASS (10/10) | — | `caption-standalone.log` |
| check-skills / check-package ×2 / source-registry / render-evidence | PASS | — | 각 로그 |
| md-links | FAIL (4) | **R3 오탐** | 신규 `.md` 2개가 추적 전. 검사기는 tracked-only |
| prod-pytest | FAIL (1) | **R4 환경 공백** | `ModuleNotFoundError: project_index` — 저장소에 해당 모듈 없음(grep 0), upstream 설치 경로 `~/.pi/agent/skills/video-production-assets`에 부재. 이번 커밋 경로(video-postproduction·video-preproduction)와 교집합 0 |
| root-pytest | FAIL (1) | **R3 오탐** | 실패 항목이 `qa/test_check_md_links.py`로 md-links와 동일 원인 |

## 8-1. 커밋 후 재검증 결과 (S2)

커밋 트리에서 `python3 qa/run_gates.py --quick`을 다시 돌린 결과 **11/12 PASS**. 예측이 그대로 확인됐다.

| 게이트 | 커밋 전 | 커밋 후 | 판정 |
|---|---|---|---|
| md-links | FAIL (4) | **PASS** (0 broken) | R3 오탐 확정 — 추적 전 신규 `.md` 때문이었다 |
| root-pytest | FAIL (1) | **PASS** (73 passed) | md-links와 동일 원인 |
| prod-pytest | FAIL (1) | FAIL (1, 200 passed·1 skipped) | R4 환경 공백 확정 — 동일 `project_index` 누락 |
| 나머지 9개 | PASS | PASS | 회귀 0 |

prod-pytest 단일 실패는 `video-production-skills/tests/test_review_regressions.py::test_scope_projection_when_existing_upstream_closure_agrees`이며, 외부 upstream 설치(`~/.pi/agent/skills/video-production-assets`)에 `project_index.py`가 없어서 난다. 이번 커밋은 `video-production-skills/` 아래 파일을 하나도 바꾸지 않았으므로 교집합 0이다. 별도 작업으로 upstream 부재 시 skip하도록 다루는 것이 맞고, 이번 릴리스에서 손대지 않는다.

## 9. 결정 기록

| 결정 | 대안 | 이유 |
|---|---|---|
| `main` 직접 커밋(임시 브랜치 미사용) | feature 브랜치 + PR | 작업 트리가 `main`이고 미푸시 커밋 1개가 이미 `main`에 있다. 브랜치를 새로 파면 이력을 재작성하거나 두 갈래를 만든다(I3) |
| push 전 `--quick` 게이트 | CI 대기 | 원격 CI는 이 환경에서 강제 장치가 아니다. 로컬 게이트가 유일한 실측 근거 |
| 스킬은 심볼릭 링크 유지 | 런타임별 복사본 | 복사본은 갱신 누락(stale)을 만든다. 링크는 push 즉시 반영 |
| `second-brain`만 복사 배포 | 링크로 통일 | 지침 파일(`AGENTS.md`·`CLAUDE.md`)에 규칙을 써야 해서 각 런타임이 실체 파일을 요구한다 |
| CLI 갱신을 마지막에 | 먼저 갱신 | 세션 중 바이너리 교체는 진행 중 검증을 흔든다(R7) |

## 10. 이번 릴리스 실행 결과 (2026-12-03)

| 단계 | 결과 | 증거 |
|---|---|---|
| S1 커밋 | `7776e49` 기능 · `45264d6` 문서 | `git log --oneline` |
| S2 재검증 | 11/12 PASS (위 §8-1) | `qa/.gate-logs/*.log` |
| S3 push | `8cff5bb..45264d6`, `origin/main...main` = `0 0` | `git rev-list --left-right --count` |
| S4 스킬 | 30/30 링크 해석 정상, `second-brain` 9개 런타임 "설치 정상(원본과 동일)" | `readlink -f`, `scripts/install.py` |
| S5 CLI | `free-pi-cli 0.6.30` (직전 0.6.29) | `free-pi-cli --version` |
| 기록 | 원장 1행 + 세션 노트 1건 | `06_Agents/00_Ledger/agent-worklog.csv` |

한 번도 실행하지 않은 `--full` 게이트와 실제 영상 렌더는 이 결과에 포함되지 않는다. CLI 0.6.30은 **다음 재시작**부터 적용된다(진행 중 세션은 0.6.29 프로세스).

## 11. 후속: `prod-pytest` skip 가드 (2026-12-03, 12/12 달성)

### 원인

`compat/video-production-assets/scripts`는 `Skills-and-Automation/contents-production-skills/video-production-assets/scripts`를 가리키는 심볼릭 링크인데, 그 대상이 `_archive/contents-production-skills/`로 이동해 링크가 dangling이다. `~/.pi/agent/skills/video-production-assets`도 같은 링크를 타므로 두 테스트의 upstream이 **실제로 없었다**. 테스트는 디렉터리 존재 대신 모듈을 그대로 import했고(`ModuleNotFoundError: project_index`), 게이트가 "내 결함처럼" 실패했다.

### 조치

`tests/conftest.py`에 `upstream_scripts()`를 두고 **디렉터리가 아니라 `project_index.py`의 존재**로 판정한다. 탐색 순서는 `VIDEO_PRODUCTION_ASSETS_SCRIPTS` > pi 설치 경로 > 저장소 compat이며, 어디에도 없으면 `pytest.skip(사유)`이다. 적용 대상은 하드코딩 경로를 쓰던 두 곳(`test_review_regressions`·`test_adapters`)이다.

### 검증 (http 근거 아닌 실제 실행)

| 확인 | 명령 | 결과 |
|---|---|---|
| 기본(upstream 없음) | `pytest tests/test_review_regressions.py tests/test_adapters.py -q -rs` | **24 passed · 2 skipped**, skip 사유 명시 |
| 음성 대조(가드가 회귀를 숨기지 않는가) | `VIDEO_PRODUCTION_ASSETS_SCRIPTS=/tmp/upstream-ctl`(틀린 `build_index`) | **FAILED** — `'AMB' != 'WRONG-ID'` |
| 양성 대조(실제 upstream이 있으면 비교가 실제로 도는가) | `VIDEO_PRODUCTION_ASSETS_SCRIPTS=_archive/contents-production-skills/…/scripts` | **26 passed** (skip 0) |
| 게이트 | `run_gates.py --quick --only prod-pytest` | **PASS** 200 passed · 2 skipped |

### 남긴 것

skip은 "이 환경에 원본 패키지가 없다"는 사실만 기록하며, 비교 자체를 대체하지 않는다. 실제 upstream이 있는 환경에서는 26건이 그대로 실행된다. dangling 링크를 `_archive/`로 재지정하면 로컬 시스템도 실제 대조를 돌릴 수 있지만, `compat`는 저장소 밖(gitignore) 상태이고 `_archive`는 은퇴 사본이라 이번 릴리스에서는 건드리지 않았다.

## 12. 후속: compat 링크 재지정 (2026-12-03)

- `compat/video-production-assets/scripts`(gitignore, 저장소 밖 링크)를 `_archive/contents-production-skills/video-production-assets/scripts`로 재지정했다. `~/.pi/agent/skills/video-production-assets`도 이 링크를 거치므로 함께 복구된다.
- 결과: `video-production-skills` 테스트 **202 passed · skip 0** (이전 200 passed · 2 skipped). upstream 비교가 실제로 돈다.
- 주의: 대상이 `_archive`(은퇴 사본)이므로 원본이 다시 살아나면 링크를 그쪽으로 옮긴다. skip 가드(§11)는 그대로 둔다.
- 되돌리기: `ln -sfn <옛 대상> compat/video-production-assets/scripts` (옛 대상은 존재하지 않던 `contents-production-skills/...`).
- 미실행: `--full` 게이트, 실제 영상 렌더.

## 13. 후속: `--full` 게이트 실행과 acceptance 스냅샷 갱신 (2026-12-04)

| 단계 | 결과 |
|---|---|
| `--full` 최초 실행 | 14/15 PASS. `post-acceptance`만 FAIL (`source/spec/schema scope missing or changed since execution snapshot`) |
| 원인 | caption-only 커밋(`8b9017b`·`7776e49`)이 소스·스키마·manifest를 바꿔 `current-test-scope.json`이 낡음. 코드 결함 아님 |
| 조치 | `docs/operations.md` 절차 그대로: `check_package` → `--snapshot` 재생성 → 현재 소스에서 전체 pytest + JUnit (598 passed) → `check_acceptance` |
| 결과 | `post-acceptance` PASS, md-links PASS. `--full` 15/15 |

- 스냅샷은 pytest 전에 만들고 JUnit은 그 소스 상태에서 새로 돌렸다. 예전 결과를 새 실행으로 가장하지 않았다.
- 여전히 미실행: 실제 영상 렌더(`docs/operations.md`가 명시한 52개 완전한 실영상 시나리오 아님), CLI 0.6.30 재시작 후 확인.

## 14. 후속: caption-only 실제 렌더 스모크 (2026-12-04)

`scripts/preflight.py --mode caption` ok(ffmpeg·libass·한글 폰트) 후, 합성 영상(1080×1920·24fps·4초·AAC)과 공급 원고(단어 타이밍 5개)로 `caption-check` → `caption-render` 를 실제 실행했다.

| 항목 | 결과 |
|---|---|
| `caption-check` | PASS (pages_validate_errors 0, 구두점 0, 마지막 큐 3.5s ≤ 4.05s) |
| `caption-render` | 프로필 `shorts-ko-impact-vo`, 2 페이지, 출력 H.264 1080×1920 |
| 프레임 수 | 96 (=24×4, 보존) · 오디오 AAC 유지 |
| 시각 확인 | 1.2s 프레임에서 한글 자막이 외곽선과 함께 하단 2/3 지점에 표시됨 |

한계: 합성 입력·공급 원고 1건이라 **ASR(whisper) 경로, 실제 음성, 긴 영상, 폰트 대체/안전영역 정밀 검수는 미측정**이다. DES-34 §3의 "첫 실제 실행 기록"은 이 스모크로 최소 1건 채웠을 뿐 실사용 품질 근거가 아니다.

문서 불일치(미수정, 후속 후보):
- `video-postproduction-skills/references/caption-only.md` 의 `preflight.py` 는 저장소 루트 `scripts/preflight.py` 이다(후처리 패키지 안에는 없음).
- 같은 문서는 "`absent_context`가 비면 거부"라고 쓰지만 실제로는 `production_provenance`·`cut_numbers`·`characters`·`director_intent` **네 항목을 모두** 선언해야 통과한다.

## 15. 후속: ASR 경로 실측과 결함 수정 (2026-12-04)

실제 한국어 내레이션(`gospel-channel/audio/b1.mp3`, 18초, 로컬 처리만)을 단색 9:16 영상에 얹어 `transcript_source=asr` 로 `caption-render` 를 돌렸다.

| 항목 | 결과 |
|---|---|
| 수정 전 | **실패** — `segment '인류 역사상 가장 유명한 배신'… is too long and has no word-level timings` |
| 원인 | `cues_for` 의 whisper 호출에 `--word_timestamps True` 가 없어 세그먼트 단위 타이밍만 받음. 단위 테스트는 가짜 인식기로 이 경로를 통과하지 않았다 |
| 수정 | `postproduction/caption_only.py` argv 에 `--word_timestamps True` 추가 |
| 회귀 테스트 | `test_asr_requests_word_timestamps_from_whisper` — 수정 전 FAIL, 후 PASS 확인 |
| 수정 후 | 10 페이지, `caption-check` PASS(first_start 0.0s, last_end 17.82s ≤ 18.126s), 433 프레임, 자막 표시 확인 |
| 재검증 | post 전체 599 passed(JUnit), `post-acceptance` PASS, `check-package-post` PASS |

문서 수정: `references/caption-only.md` 의 `preflight.py` 위치(루트)와 `absent_context` 4항목 필수를 실제 동작에 맞췄다.

한계: 인식 정확도(오인식)·타이밍 정밀도는 측정하지 않았다(단일 클립, 사람 청취 대조 없음). `--model small` 고정이다.

메모: 이 커밋 시점에 작업 트리에 다른 세션의 미커밋 변경(`SKILL.md`, `prompt-guides/`)이 있었고, 그 링크 때문에 `md-links` 가 일시적으로 1건 실패한다. 이 릴리스와 무관해 커밋에 넣지 않았다.

## 16. 후속: main 통합과 acceptance 스냅샷 재갱신 (2026-12-05)

| 단계 | 결과 |
|---|---|
| 통합 | DES-36(프리 완결 게이트), 이미지 폴백, `origin/main`(previs_v2v 수정 2건), `feat/pro-asset-closure-gemflow-music`(6커밋)을 main에 병합. 충돌은 `01-pipeline-and-gates.md`·`02-crew-roster.md` 두 곳으로, 양쪽 문구를 합쳐 해결 |
| `--full` | 15/16 PASS. `post-acceptance`만 FAIL (`source/spec/schema scope missing or changed since execution snapshot`) |
| 원인 | feat 브랜치가 후반 패키지 문서(`postproduction-supervisor`·`sound-editor-mixer` SKILL, `references/execution-contract.md`, `docs/design/00-overview.md`)를 바꿔 `current-test-scope.json`이 낡음. 코드 결함 아님. `origin/main`에서는 통과, 병합 전 feat 브랜치 단독으로도 실패하던 상태였음 |
| 조치 | `docs/operations.md` 절차 그대로: `check_package` → `--snapshot` 재생성 → 현재 소스에서 전체 pytest + JUnit(599 passed, 실패 0) → `check_acceptance` |
| 결과 | `post-acceptance` PASS, md-links PASS. `--full` 16/16 |

같은 통합에서 함께 고친 것: 병합된 테스트 픽스처의 비공개 레퍼런스 금지어(`porch`)를 중립 단어로 교체(`check-skills`·`test_leak_scan`), `test_narration_pipeline`의 cwd 의존 경로를 파일 기준 경로로 변경.
