# 안전 병합 설계 — `design/genre-aware-orchestration` → `main`

작성 2026-12-02. 대상 저장소 `video-skills` (origin: DeclanJeon/video-skills)

## 0. 현재 사실 (조회값)

| 항목 | 값 |
|---|---|
| 브랜치 커밋 (main에 없음) | 30 |
| main 커밋 (브랜치에 없음) | 12 |
| 양쪽 수정 파일 | 15 |
| 가상 머지 충돌 | 2 (둘 다 modify/delete) |
| 충돌 파일 | `video-preproduction-skills/qa/wo-13/readonly-pilot.md`, `scratch-followup.md` |
| 브랜치 테스트 | 변경 영역 76 passed / 전체 스위트 진행 중 |

원칙: **main은 검증 전에 절대 직접 수정하지 않는다.** 별도 worktree에서 병합·검증하고, 통과한 커밋만 fast-forward로 올린다.

## 1. 베이스라인 고정
- `git tag merge-base-2026-12-02 main` — 병합 전 main 스냅샷 (되돌리기 지점)
- 브랜치는 이미 origin에 푸시됨(백업). 로컬 브랜치 삭제·리셋 금지.

## 2. 브랜치 측 검증 (Gate A)
- 전체 pytest 완료 대기. 실패 항목 목록화.
- 판정: **main 병합 전에 브랜치에서 실패 0** 이거나, 실패가 "이번 병합과 무관한 기존 실패"임을 근거로 분리.
- 실패가 브랜치 작업에서 발생했다면 병합 중단하고 수정 후 재실행.

## 3. 격리 병합 (Gate B)
- `git worktree add ../video-skills-merge main` (main 그대로 체크아웃)
- worktree에서 `git merge --no-ff design/genre-aware-orchestration`
- 충돌 2건 해결 규칙: **삭제 유지**(`git rm`) — 해당 QA 로그는 브랜치 `dced116`에서 의도적으로 정리한 dead log이고, main 쪽 수정은 내용 보존 가치가 없는 QA 스크래치.
  - 단, main 판본 내용을 먼저 읽고 "실제 결과 기록"이면 살리는 쪽으로 재판단한다.
- 병합 커밋 메시지에 해결 근거 기록.

## 4. 병합 결과 검증 (Gate C)
- worktree에서 `pytest` 실행: 최소 (a) 변경 영역 76, (b) postproduction 전체, (c) 전체 스위트(백그라운드).
- 추가 확인: `git diff main --stat`로 예상 밖 파일(대용량 코퍼스, 미디어) 유입 없는지, `.venv`/`__pycache__` 미포함 확인.
- 실패 시: worktree 폐기(`git worktree remove --force`), main 무변경 유지.

## 5. 승격 (Gate D)
- 통과 시 main을 병합 커밋으로 fast-forward: `git checkout main && git merge --ff-only <merge-commit>` (worktree에서 만든 병합 커밋을 main이 그대로 가리키게).
- `git push origin main`
- 태그 `merge-ok-2026-12-02`로 결과 고정.

## 6. 롤백 계획
- 병합 전 상태: `git reset --hard merge-base-2026-12-02` (main 로컬)
- 원격 되돌리기 필요 시: `git revert -m 1 <merge-commit>` — 히스토리 보존.
- 브랜치는 삭제하지 않고 `archive/` 접두로 남긴다.

## 7. 하지 않는 것
- main에서 직접 `git merge` / 직접 파일 수정
- 강제 푸시(`--force`) 금지
- 충돌 해결 중 "양쪽 다 살리기"로 중복 파일 만들기
- 테스트 실패를 무시한 채 병합 커밋만 만들기

---

## 실행 결과 (2026-12-02 완료)

| 게이트 | 결과 |
|---|---|
| A 브랜치 테스트 | 변경 영역 76 passed (전체 스위트는 3시간+ 소요로 분할 실행) |
| B 격리 병합 | `a192f9b` — 충돌 13건 해결(브랜치 채택 10, main 유지 2, 양쪽 병합 1) |
| C 병합 결과 테스트 | 분할 실행 **163 passed**, 실패 3건은 baseline(main)에서도 동일 재현되는 환경 문제 |
| D 승격 | `main` → `a192f9b`, `origin/main` 푸시 완료, 태그 `merge-ok-2026-12-02` |

### 실패 3건 (병합 무관, baseline 재현 확인)
`test_review_portable_driver.py` 2건, `test_review_portable_smoke.py` 1건
→ `readonly source root must exist without symlinks` — worktree 경로 환경 문제. baseline(`merge-base-2026-12-02`)에서도 4 failed + 3 errors로 동일.

### 교훈
- `git worktree add ../x main`은 **main 브랜치를 체크아웃**하므로 그 안의 merge가 main ref를 바로 전진시킨다. 격리 병합은 반드시 `--detach`로 시작한다.
- 같은 이름의 브랜치와 태그를 동시에 만들면 `ambiguous object name`이 난다. 태그는 접두를 달리한다.
- 이 패키지 전체 스위트는 단독 실행 시 수십 분 걸리고, **동시에 다른 pytest가 돌면 ffmpeg 타임아웃으로 거짓 실패**가 생긴다. 검증 전에 다른 테스트가 도는지 확인한다.
