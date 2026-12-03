# 작업지시서: caption-only 입구 반영 · `main` 병합 · push · 시스템 최신화

- 작성일: 2026-12-03
- 대상 저장소: `/home/declan/Documents/Projects/Products/04_Skills/Skills-and-Automation/video-skills`
- 설계 정본: [REL-01 릴리스·시스템 배포 안전 설계](../release/release-and-system-update-design.md)
- 요구: 작업된 것들을 커밋 → `main` 병합 → push → 시스템(스킬·CLI) 최신버전 갱신까지 **안전하게**. 설계문서·작업지시서를 먼저 남기고 진행한다.

## 불변 조건 (설계 §3)

`git add -A` 금지(R1) · force push 금지(I2) · 이력 재작성 금지(I3) · 보호 자료 스테이징 금지(I4) · 새 설치 금지(I5) · 되돌리기 경로 없는 변경 금지(I6).

---

## Phase 0: 사전 점검 (읽기 전용)

- [x] 브랜치·원격 확인: `main` 단일 worktree, `origin` = `DeclanJeon/video-skills`
- [x] 지역/원격 차이 확인: `main`이 `origin/main`보다 1 커밋 앞(`8b9017b`), 원격 추가분 0
- [x] 작업 트리 전수 확인: 수정 11 · 미추적 11 (21 경로) — 전부 caption-only 입구 작업
- [x] 설치 구조 확인: 6개 런타임 × 스킬 5종 = 심볼릭 링크, `second-brain`만 복사 배포(9 런타임)
- [x] CLI 확인: `free-pi-cli@0.6.29` 설치 / 최신 `0.6.30`
- [x] 게이트 1회: `python3 qa/run_gates.py --quick` → 9/12 PASS, 실패 3건 원인 분류(설계 §8)

## Phase 1: 설계문서 · 작업지시서

- [x] `docs/release/release-and-system-update-design.md` (REL-01) 작성
- [x] 이 작업지시서 작성

## Phase 2: 커밋 (경로 단위)

- [x] `md-links` 오탐 해소 확인: 신규 2개 `.md`를 추적 대상에 포함
- [x] 경로 명시 `git add` — 미추적 11 + 수정 11 + 신규 문서 2 (23 경로). `-A`/`-a` 미사용
- [x] `git diff --cached --stat`로 스테이징 목록이 승인 집합과 일치함을 확인
- [x] 커밋 1건 작성: caption-only 입구(입구 모델·CLI·라우팅·스키마·테스트·문서) + 릴리스 설계·작업지시서

## Phase 3: 검증 (커밋 트리 기준)

- [x] `md-links` 재실행 → PASS 확인
- [x] `root-pytest` 재실행 → PASS 확인
- [x] `prod-pytest` 재분류: 실패 1건이 외부 upstream 모듈 부재(환경 공백)임을 근거와 함께 기록. 이번 커밋 경로와 교집합 0
- [x] 커밋 후 `python3 qa/run_gates.py --quick` 전체 재실행 결과를 결과 표로 남김

## Phase 4: 병합 · push

- [x] `git fetch origin` → 원격 추가분 0 확인
- [x] `git push origin main` (fast-forward, force 없음)
- [x] `git rev-list --left-right --count origin/main...main` == `0 0` 확인

## Phase 5: 시스템 최신화 (스킬)

- [x] 6개 런타임(pi/free-pi·pi agent·claude·codex·gemini·opencode)의 스킬 5종 링크 존재·해석 확인
- [x] 끊긴 링크 재생성(없으면 무변경)
- [x] `second-brain` 복사본 재동기화: `python3 scripts/install.py` (+ 내용 동일 시 무변경 확인)
- [x] 지침 규칙 갱신: `python3 scripts/install.py --refresh-rules`
- [x] 원본↔복사본 파일 해시 일치 확인

## Phase 6: 시스템 최신화 (CLI) + 기록

- [x] `npm install -g free-pi-cli@latest` → `free-pi --version`이 `0.6.30`인지 확인
- [x] 재시작 필요성 안내(`npx -y free-pi-cli@latest`, `--continue`로 세션 재개)
- [x] 두 번째 뇌 기록: `log_agent_run.py --build` (원장 1행 + 세션 노트 1건)
- [x] 마지막 상태 보고: 통과/미실행을 구분해 서술

---

## 완료 조건 (DoD)

1. `origin/main` == 로컬 `main` 이고, 그 커밋의 트리가 게이트를 통과한다(환경 공백 1건은 근거와 함께 분리 표기).
2. 시스템 6개 런타임에서 이번 작업 내용이 그대로 보인다(링크 해석 경로 확인).
3. `free-pi --version` = 최신(0.6.30).
4. 설계문서·작업지시서가 저장소에 남아 다음 릴리스에서 재사용된다.
5. 원장 CSV 1행 + 세션 노트 1건 기록.

## 하지 않는 것

- 원본 레퍼런스·비공개 아카이브·자격증명 게시
- 새 도구 설치나 전역 스킬 등록 변경(이미 있는 CLI·링크 재사용만)
- force push, 이력 재작성, 자동 충돌 해소

## Phase 7: 후속 — `prod-pytest` 원인 제거 (12/12)

- [x] 원인 확정: `compat/video-production-assets/scripts` → `_archive/contents-production-skills/…`로 옮겨진 대상 = dangling. `project_index.py`가 시스템 어디에도 없음
- [x] `tests/conftest.py`에 `upstream_scripts()` 추가 — 디렉터리가 아니라 `project_index.py` 파일 존재로 판정, 없으면 `pytest.skip(사유)`
- [x] 하드코딩 경로 2곳(`test_review_regressions`·`test_adapters`)을 공용 리졸버로 교체
- [x] 기본 실행: 24 passed · 2 skipped(사유 표기)
- [x] 음성 대조: 틀린 `build_index`를 가진 `/tmp/upstream-ctl` 지정 → **FAILED**(가드가 회귀를 숨기지 않음)
- [x] 양성 대조: 실제 upstream(`_archive/…/scripts`) 지정 → **26 passed**(skip 0)
- [x] 게이트: `run_gates.py --quick --only prod-pytest` → **PASS** 200 passed · 2 skipped
- [x] 설계문서 §11에 원인·조치·검증 기록
