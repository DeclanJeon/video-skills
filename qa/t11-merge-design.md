# T11 병합 설계 — `DeclanJeon/t11-tech` → `main`

- **작성 목적:** 27커밋 뒤처진 단일 squashed 커밋을 main에 안전하게 통합한다.
- **원본 브랜치:** `DeclanJeon/t11-tech` @ `cf37e45` (커밋 1개, base `5b0c88b`)
- **대상:** `main` @ `77b97e6` (= `origin/main`)
- **백업:** `origin/DeclanJeon/t11-tech` 푸시 완료 + tag `t11-pre-integration` 푸시 완료
- **통합 브랜치:** `t11/integrate` (워크트리 `/home/declan/orca/workspaces/video-skills/t11-integrate`)

## 1. 사실 관계 (측정값)

| 항목 | 값 | 확인 방법 |
|---|---|---|
| 브랜치가 추가하는 **신규 파일** | **49개** | `git show --diff-filter=A --name-only cf37e45` |
| 그중 main에 이미 존재하는 경로 | **0개** | `git cat-file -e main:<path>` 전수 |
| 브랜치가 수정하는 **기존 파일** | **15개** | `git show --diff-filter=M --name-only cf37e45` |
| 그중 main 기준 3-way **자동 병합** | **7개** | `git merge-file` |
| 그중 **충돌** | **8개 파일 / 9블록** | `git merge-file -p` + `--diff3` |
| 브랜치가 **삭제**하는 파일 | **0개** | `git show --diff-filter=D` |
| main이 브랜치 이후 추가한 파일 | 253개 (브랜치에 없음) | `git diff --name-status main t11-tech` |

**핵심 판정:** 이 브랜치의 내용(스틸 전용 경로, 스토리보드 문서 도구, 컷 리듬 계측, 축 충돌 검사 등)은 **main에 어떤 형태로도 존재하지 않는다.** 다른 경로로 이미 반영된 항목은 0건이므로 "버려도 되는 브랜치"가 아니다.

## 2. 위험 분석

| 위험 | 실제 근거 | 대응 |
|---|---|---|
| **R1. main 진화와의 의미 충돌** | 9개 충돌 블록 전부 "main이 같은 줄을 확장, 브랜치는 그 줄에 추가" 패턴 | main 정본 유지 + 브랜치 추가분만 삽입 (§4 표) |
| **R2. 오래된 문장으로 회귀(revert)** | `video-postproduction-skills/SKILL.md` 블록2: 브랜치 쪽 base 문장은 main이 이미 `protected_speech_ranges`·`mix_mode`·`PG5`·`AttributionRecord`로 확장한 내용의 **구버전** | 브랜치 버전 채택 금지, main 문장 + `still-only` 한 문장만 추가 |
| **R3. 중복 행 삽입** | `references/phase-contract.md`: 브랜치 쪽이 기존 `source-only equipment`(higgsfield-*) 행을 base 그대로 다시 포함 → 그대로 적용하면 동일 행 2개 | main의 개선된 1행 유지, 신규 2행만 삽입 |
| **R4. 테스트 회귀 판정 불가** | main 베이스라인에 **이미 실패**가 존재 (pre 6, prod 45, routing 1). 베이스라인 없이 보면 신규 회귀와 구분 불가 | 병합 전 베이스라인을 동일 워크트리에서 측정 후 대조 (§5) |
| **R5. main 작업트리 오염** | 테스트가 파일을 쓰는 스위트 존재 | main 워크트리에서 병합·테스트 실행 금지. 격리 워크트리에서만 수행 |
| **R6. 롤백 불가** | 없음 — main은 아직 push 전 상태와 동일(`77b97e6`) | 병합 전 SHA 고정 + 백업 태그 + force-with-lease 절차 문서화 (§6) |

## 3. 전략 선택

**채택: 격리 워크트리에서 `git merge` (3-way) → 충돌 수동 해소 → `merge --no-ff`로 main 반영**

| 대안 | 장점 | 단점 | 판정 |
|---|---|---|---|
| **격리 워크트리 + merge** | git이 49개 신규·7개 자동병합을 기계적으로 처리. 원 커밋 해시·작성자·메시지 보존. main 작업트리 무오염 | 충돌 9블록 수동 | **채택** |
| rebase 후 fast-forward | 선형 히스토리 | 충돌을 커밋 재작성 중 9회 처리(동일 작업), 원 커밋 해시 소실, 이 저장소의 `merge: ...` 관례와 불일치 | 기각 |
| 브랜치에서 `git pull --rebase origin main` | 브랜치가 최신화됨 | 원본 브랜치를 변형 — 백업 외 사본이 없어짐 | 기각 |
| 수동 파일 복사(체크아웃) | 통제 최대 | 49개·15개를 손으로 = 누락 위험 최대 | 기각 |

**히스토리 형태:** `merge --no-ff` — 이 저장소 main의 기존 관례(`77b97e6 merge: episodic serial narrative contract (DES-17)`)와 일치.

## 4. 충돌 해소 규칙 (8파일 / 9블록)

모든 블록의 공통 원칙: **main 텍스트를 정본으로 유지하고, 브랜치가 덧붙인 문장·행만 삽입한다.** 브랜치 쪽 base 문장으로 main을 덮어쓰지 않는다.

| # | 파일 | 블록 | main (정본으로 유지) | 브랜치에서 삽입할 추가분 | 해소 결과 |
|---|---|---|---|---|---|
| 1 | `SKILL.md` | 1 | 라우팅 표 마지막 4행 (짜집기 쇼츠 · 무성 애니매틱 · 하이브리드 Tier M · 성경 숏폼 면제) | `스틸 전용 영상 (영상 생성 모델 없음)` 1행 | 표에 5행 (main 4 + 신규 1) |
| 2 | `references/phase-contract.md` | 1 | `source-only equipment`(higgsfield-*·suno-music 포스트 전용) 개선행 | `source-only equipment (external/optional...)` 행(카메라 모션·SNS 검색), `source-only still/profile refs` 행(still/webtoon) | 신규 2행 + 기존 1행 = 3행, `higgsfield-*` 행 **중복 없음** |
| 3 | `references/postproduction-slot.md` | 1 | `CueSheet`/권리/믹싱/`legacy P7` 포함 문단 | `## 5. 스틸 전용 영상(still-only) 및 선택형 웹툰 쇼츠 연결 경계` 절 전체 | main 문단 + §5 신설 |
| 4 | `video-postproduction-skills/SKILL.md` | 1 | `audio_path`·`clip_audio_paths`·`post_deferred_cues` 포함 Handoff 문장 | "영상 생성 모델 없이 승인 스틸+오디오로 ... `still-only` 경로 ... 입력을 따른다" 1문장 | main 문장 + 1문장 추가 |
| 5 | 〃 | 2 | 2·3번 bullet (`beat_locked_edit`, `caption-direction`, `mix_mode`, `PG5`, `AttributionRecord`) | 2번 bullet 끝 `still-only` 절 1문장 | main bullet 유지 + 1문장 추가 |
| 6 | `video-preproduction-skills/CHANGELOG.md` | 1 | `## 2026-11-30 — 연재 서사 계약(DES-17)` 항목 | `## 2026-11-28 — contents-production-skills 1~3차 순증 이식 및 통합` 항목 | 날짜 내림차순으로 **두 항목 모두** 유지 |
| 7 | `video-preproduction-skills/concept-benchmark/SKILL.md` | 1 | 1번 단계의 `production_tier`(`hybrid_still_i2v` 등) 기록 문구 | 4단계 구조(축 충돌 검사 = 2번 단계, `concept_check.py`, `direction_rules`) | 브랜치 4단계 구조 + main의 `production_tier` 문구 이식 |
| 8 | `video-preproduction-skills/performance-director/SKILL.md` | 1 | 비언어·무성 계약 확장 문단 (DES-14/15, 프록세믹스, 지위 이동 등) | "무대사 컷이나 침묵 비트일 때만 [무성 시각 서사]... 선택형 `notice→land`" 1문장 | main 문단 + 1문장 추가 |
| 9 | `video-preproduction-skills/story-writer/SKILL.md` | 1·2 | 1번 단계의 연재 계약(DES-17) 하위 3줄, 자체 점검의 `STK`·`EPQ-01` 검사 | 1번 단계의 무성 시각 서사 조건부 참조 1문장, 자체 점검의 후편집 `Dnnn` 보존 1문장 | main 유지 + 각 1문장 추가 |

**자동 병합 7개 (수동 개입 없음):** `README.md`, `qa/routing-contract.test.mjs`, `video-preproduction-skills/README.md`, `character-designer/SKILL.md`, `cinematographer/SKILL.md`, `film-editor/SKILL.md`, `storyboard-artist/SKILL.md` — 단, 병합 후 diff를 눈으로 검토한다(자동 병합 ≠ 의미 검증).

## 5. 검증 게이트 (회귀 판정 = 베이스라인 대조)

병합 전 `t11/integrate`(origin/main 상태)에서 **직접 측정한** 베이스라인. 이 환경의 실패는 대부분 코드가 아니라 도구 부재 때문이므로, 게이트는 "실패 총량"이 아니라 **베이스라인 실패 이름 집합과의 차이**로 판정한다.

| 스위트 | main 베이스라인(측정값) | 병합 후 통과 조건 |
|---|---|---|
| `video-preproduction-skills` `python3 -m pytest -q` | **6 failed, 319 passed** — 전부 `test_leak_scan.py`(공개 저장소에서 제외된 `docs/examples/ref-prompt-01/` 부재) | 신규 실패 이름 **0개**, passed ≥ 319 (신규 176 전량 통과 시 495) |
| `video-production-skills` `python3 -m pytest -q` | **45 failed, 153 passed** | 신규 실패 이름 **0개**, passed ≥ 153 |
| `video-postproduction-skills` `python3 -m pytest -q` | **73 failed, 212 passed, 165 errors** (36.6s) | 신규 실패 이름 **0개**, passed ≥ 212 + 3 (`test_still_only_contract.py` 3건) |
| `node --test qa/routing-contract.test.mjs` | **9 passed, 1 failed** (`installed registrations`: 전역 `~/.agents/skills` 링크가 본 저장소를 가리킴 — 워크트리 환경 차이) | 실패 1건 동일 문서, passed ≥ 10 |
| `python3 scripts/check_skills.py` (pre) | 20 skills / 613 tokens / findings `[]` | findings `[]` 유지 |
| `python3 -m pytest qa/boundary-check.py -q` | **5 passed** | 5 passed |

**환경 실패의 단일 원인(측정):** 이 머신의 ffmpeg는 `/home/declan/.local/opt/flucto-cli/bin/ffmpeg` (n8.1.3) 하나뿐이고 **`libx264`/`libx265` 인코더가 없다**(`mpeg4`·`libvpx`·`aac`만 존재). prod 45건과 post 73+165건은 전부 `tests/support.py:62` 의 `-c:v libx264` 픽스처와 CLI 인코딩에서 발생한다. 시스템 ffmpeg는 부재(`/usr/bin/ffmpeg` 없음)라 우회 불가 → **베이스라인 대조 외에 판정 수단이 없다.**

**신규 테스트의 환경 의존성(사전 확인):** `test_still_only_contract.py` 는 링크·문자열 검사만 수행하고 ffmpeg를 호출하지 않는다 → 이 환경에서도 통과해야 한다(예외 인정 불가).

**구조 게이트 (수동 확인):**
- 루트 `SKILL.md`만 `disable-model-invocation` 미설정 = 단일 공개 진입점 유지
- 나머지 부서/하위 `SKILL.md` 33개 전부 `disable-model-invocation: true`
- §4 해소 결과에 **중복 행·중복 문장 0** (특히 `phase-contract.md`, `SKILL.md`)
- 모든 로컬 md 링크 실존 (`routing-contract.test.mjs`의 링크 검사가 커버)

**실패 시 처리:** 게이트 위반 1건이라도 나오면 main 병합을 중단하고 통합 브랜치에서 원인 수정 후 재검증한다. main은 건드리지 않는다. 단, 신규 테스트가 ffmpeg 인코더 부재로 실패하면 그 사실(에러 메시지 원문)을 기록하고 환경 사유로 분류한다 — 코드 사유와 혼동하지 않는다.

## 6. 실행 절차 및 롤백

**절차(순서 고정):**
1. `git worktree add -b t11/integrate … origin/main` *(완료)*
2. 베이스라인 측정 *(완료, post 측정 중)*
3. `git merge DeclanJeon/t11-tech --no-commit` → 충돌 8파일 확인
4. §4 표대로 8파일 해소 → `git add` → 병합 커밋 작성
5. `git diff --stat origin/main` 로 규모 검증 (신규 49 + 수정 15 + 설계문서 1 예상)
6. §5 게이트 전부 실행, 베이스라인 대조
7. `main` 워크트리에서 `git merge --no-ff t11/integrate -m "merge: contents-production-skills 순증 7종 통합 (org #11)"`
8. `git push origin main`
9. 워크트리 정리 (`git worktree remove`), `t11/integrate`·`t11-tech` 브랜치는 원격에 보존

**롤백:**
- 병합 전 main SHA: `77b97e69d0afbd03ec5a97c993940f0f237fa6cc`
- 절차 8 이전: `git reset --hard 77b97e6` 만으로 원상복구 (main 로컬만 변경된 상태이므로 무해)
- 절차 8 이후: `git reset --hard 77b97e6 && git push --force-with-lease origin main`
- 브랜치 원본: `origin/DeclanJeon/t11-tech` + tag `t11-pre-integration` 으로 언제든 복원

## 7. 범위 제외 (이번 병합에서 하지 않는 것)

- 소견 A(6 failed `test_leak_scan.py`), 소견 B(`pyproject.toml` `pythonpath` 누락), 소견 C(전역 링크 경로), 소견 D(`boundary-check.py` 단독 실행), prod 45 failed(ffmpeg `libx264` 미지원) — **모두 main 베이스라인에 이미 존재하는 별개 이슈**이며 이번 병합의 회귀가 아니다. 별도 티켓 대상.
- `~/.agents/skills` 전역 등록·링크 변경 금지 (설치 계약).
- 외부 생성·업로드·게시 실행 없음.

## 8. 설계 QA 기록

설계를 작성한 뒤 아래 항목을 실제 명령으로 검증했다.

| # | 검증 항목 | 방법 | 결과 |
|---|---|---|---|
| QA-1 | 신규 49개 파일이 main에 어떤 형태로도 없는가 | 49개 경로 + basename 전수 `git cat-file -e` / `git ls-tree` | **동명 충돌 0건** — 중복 이식 아님 |
| QA-2 | §4의 "브랜치 추가분" 문자열 10개가 브랜치에 실재하고 main에 없는가 | `git show <rev>:<path>` + `grep -F` | **10/10 OK** — 삽입 문자열 오탈자 없음 |
| QA-3 | §4의 "main 정본 유지" 문자열 9개가 main에 실재하는가 | 동일 | **9/9 확인** (1건은 최초 셸 이스케이프 오류로 오탐, 재검증 시 존재) |
| QA-4 | 충돌 블록 수가 8파일/9블록인가 | `git merge-file -p` 반환코드 | **8파일 / 9블록** (story-writer만 2블록) — 표와 일치 |
| QA-5 | 삭제되는 파일이 있는가 | `git show --diff-filter=D` | **0건** — 라우팅 대상 파일 유실 없음 |
| QA-6 | 롤백이 가능한 상태인가 | `git rev-parse main origin/main`, `git status` | main=origin/main=`77b97e6`, main 워크트리 clean → `reset --hard` 롤백 유효 |
| QA-7 | 백업이 원격에 존재하는가 | `git push -u`, tag push | `origin/DeclanJeon/t11-tech` + tag `t11-pre-integration` 확인 |
| QA-8 | 게이트 기준값이 실제 측정값인가 | 4개 스위트 실행 로그 | pre 6/319, prod 45/153, post 73/212/165, routing 9/1, boundary 5, check_skills findings 0 — **설계 초안의 추정치를 실측치로 교체**(boundary 3→5, post 초안 미측정→실측) |
| QA-9 | 신규 테스트가 환경 실패에 휘말리지 않는가 | `test_still_only_contract.py` 소스 검사 | ffmpeg 미호출(링크·문자열 검사만) → 통과 필수로 게이트에 명시 |
| QA-10 | 작업 격리가 되는가 | `git worktree list` | main / t11-tech / t11-integrate 3개 분리, main 무오염 |

**설계 QA 결론:** §4 해소 규칙은 9개 블록 전부에 대해 삽입·유지 문자열이 실재함을 확인했고, 게이트 기준값은 추정이 아닌 측정값으로 대체했다. 초안에서 잘못 적었던 항목 2건(boundary 3→5 passed, post 베이스라인 미측정→73 failed/212 passed/165 errors)을 수정했다. 잔여 위험은 "자동 병합된 7개 파일의 의미 검증"이며, 이는 병합 후 diff 검토와 링크·구조 테스트로 커버한다.

## 9. 병합 실행 중 발견·수정 (설계가 놓친 것)

게이트 실행에서 **설계가 예측하지 못한 의미 충돌 1건**이 드러났다. 원인은 텍스트 충돌이 아니라 **브랜치 테스트가 전제한 main 상태가 이미 변한 것**이다.

| 항목 | 내용 |
|---|---|
| 발견 경로 | `video-postproduction-skills/tests/test_still_only_contract.py::test_postproduction_entry_connects_still_only_and_preserves_package_contract` 실패 (병합 후 신규 실패 1건) |
| 브랜치 전제 | `check_package()` 결과 `ok is True`, `roles == 8` (base `5b0c88b` 당시 상태) |
| 현재 main 실제 | `ok is False`, `roles == 9`, issues = `runtime schema drift: post-state.schema.json`, `runtime schema drift: intake-revision.schema.json` |
| 왜 놓쳤나 | 설계는 **텍스트 충돌(8파일/9블록)** 만 대상으로 삼았다. 브랜치가 **추가한 새 테스트**는 기존 파일 충돌로 나타나지 않으므로 3-way merge가 충돌 없이 그대로 넣었고, 게이트를 돌려야만 드러났다 |
| main에 이미 존재하나 | **예**. `origin/main` 트리에서 동일 명령 실행 시 `ok: false, roles: 9`, 동일 issues 2건 — T11과 무관한 기존 결함 |
| 조치 | 테스트를 main 실상에 맞게 최소 수정: `roles == 9`, 그리고 issues 집합이 **알려진 기존 2건을 제외하고 비어 있을 것**을 단언. `result.ok is True` 단언은 기존 drift 때문에 main에서 성립할 수 없어 제거하고, 대신 "신규 issue 0"으로 강도를 유지했다. 기존 drift 수정은 별도 티켓으로 분리 |
| 재검증 | `pytest tests/test_still_only_contract.py -q` → **3 passed** |

**교훈(설계 개선):** 다음 병합 설계에서는 "텍스트 충돌 파일 목록"에 더해 **브랜치가 추가한 테스트 전체를 이름 단위로 main 트리에서 먼저 실행해 보는 게이트**를 설계 단계에 포함해야 한다. 이번에는 실행 단계에서 발견했으나, 설계 QA 게이트로 옮기면 커밋 전에 드러난다.

**기타 게이트 편차(회귀 아님):**
- pre 스위트 신규 실패 3건(`test_sequence_media.py`: `first_source_preview_does_not_require_future_shot_media`, `source_preview_can_be_created_before_perceptual_inspection`, `source_previews_include_exact_out_minus_one_frames`) — 전부 `sequence_media.py:27` 에서 `SequenceError: media_process: ffmpeg: Unknown encoder 'libx264'`. §5에 적은 환경 사유와 동일하다.
- 구조 게이트(`disable-model-invocation`)와 깨진 로컬 링크 13건: `origin/main` 트리와 **완전 동일**(42개 중 35개 disabled, 루트 + caption-direction 하위 6개가 미설정) — 회귀 0.
- `check_package` drift 2건: 위 표대로 기존 결함. PR 본문에도 '범위 외'로 명시한다.
