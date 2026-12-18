# 59 — 음악 스코어 맵과 native/post 실행 감사 (Music Score Map)

- 문서 ID: `DES-59` · 상태: `active` (2026-12-13 v1 구현·로컬 검증, 실제 작품 적용 전) · 작성일: 2026-12-13
- 상위/연계: [DES-11](11-sound-sourcing-integration.md) · [DES-38](38-music-prompt-and-gemflow-routing.md) · [DES-58](58-direction-matching-layer.md) · [DES-13](13-execution-safety-contract.md) · [DES-44](44-production-journal-and-makingof-contract.md)

## 1. 문제

`video-skills`에는 음악 설계(`music-design.md`), gemflow 입력 브리프(`MPR`), 포스트 믹싱 계약이 각각 있다. 그러나 씬/컷/타임라인에 걸쳐 음악이 언제 들어오고, 어디서 비워지며, 어떤 사건에 맞춰 고조되고, 다음 씬이나 회차로 어떻게 넘어가는지를 기록하는 중간 정본이 없다.

DES-58의 `sound-emotion-matrix`는 감정별 음악 밀도·BPM 범위·덕킹·침묵의 기본값을 주지만, 실제 프로젝트의 컷 순서와 사건 타이밍에 배정하지는 않는다. 반대로 `MPR`은 gemflow 프롬프트를 만들지만 개별 음악 큐의 프롬프트일 뿐 전체 스코어 지도가 아니다.

AI 영상 생성 모델의 native audio는 극중 음원·공간음·효과음에는 유용할 수 있지만, 여러 컷에 걸친 비다이제틱 BGM/OST의 정확한 템포·조성·편곡·컷 싱크를 보장하지 못한다. 따라서 음악의 의미와 타이밍은 프리프로덕션에서 설계하되, 정확한 음악 실현은 포스트프로덕션이 담당해야 한다.

## 2. 결정

수동적 “모니터링 스킬”은 새로 만들지 않는다. 대신 다음 세 가지를 추가한다.

1. `sound-designer`가 소유하는 프로젝트 산출물 `MSC-nn`(music score map)
2. 스코어 맵을 검증하고 native/post 실행 입력으로 컴파일하는 결정적 도구 `scripts/score_map.py`
3. 오케스트레이터가 읽는 machine-readable `score_audit` 요약을 `stage_bridge` 검사 결과에 연결

관찰과 보고는 기존 `stage_bridge`/`stage_hook`/`production_journal`이 담당한다. 새 계층은 “지켜보는 사람”이 아니라 PASS/WARN/BLOCK을 내는 검증 규칙과 컴파일 산출물이다.

## 3. 책임 경계

| 단계/부서 | 책임 |
|---|---|
| P2–P3 `sound-designer` | `MSC-nn` 작성: 모티프, 씬/컷 범위, 진입/퇴장, 싱크 포인트, 강도/밀도/템포 의도, 침묵, 덕킹, native/post 실행 모드 |
| P4 `storyboard-artist` | 보드 컷에 선택 참조 `score_ref`, `native_music_mode`, `post_music_mode`를 남긴다. 긴 음악 문장을 반복하지 않는다 |
| P6 `video-prompt-engineer` | 컴파일된 native clause 중 `diegetic`만 사이드카/프롬프트 계약에 맞게 소비한다. 비다이제틱 BGM/OST 생성 지시는 계속 금지한다(`L21`) |
| P7 `sound-editor-mixer` | 컴파일된 post cue intent를 picture lock 기준 실제 큐 배치·스톡/gemflow 음악 생성·CueSheet·믹스로 실현한다 |
| 오케스트레이터 | `stage_bridge`의 `score_audit`을 읽고 누락·충돌·재작업 범위를 배정한다. 음악 품질 판정은 사람 청취와 포스트 QA가 한다 |

테이크는 음악 창작 설계의 기본 단위가 아니다. 프리에서는 씬/컷/타임라인에 설계를 붙이고, 채택 테이크와 picture lock이 정해진 뒤 포스트가 정확한 시간으로 conform한다.

## 4. `MSC-nn` 스코어 맵

양식은 `sound-designer/assets/score-map-template.json`이다. 프로젝트에서는 `02_bible/MSC-01.map.json` 같은 파일로 둔다. 형식은 `pre-music-score-map/1`이다.

핵심 필드:

```text
format, score_ref, score_mode, native_music_policy, cues, no_music_zones
```

각 `cues[]` 항목은 하나의 `MUS-nn@vN`에 대응한다. `intensity_curve`는 보드 컷 기준의 서사 강도이고, `density_curve`의 `t`는 포스트 conform 전의 음악 로컬 초 의도다. 정확한 절대 타임라인 초는 채택 테이크와 picture lock이 정해진 뒤 포스트가 계산한다.

```text
mus_id, motif_id, role, narrative_function,
scope.scene/cuts, entry, exit, sync_points,
intensity_curve, density_curve, tempo_bpm, key_mode_hint,
genre, instruments, dynamics, ending,
silence_policy, ducking_intent, loop_or_bridge_behavior,
native_music_mode, post_music_mode,
diegetic_source, approval_ref, edit_plan,
exclusions, mood_refs, evidence_refs
```

### 4.1 실행 모드

`native_music_mode`:

| 값 | 의미 |
|---|---|
| `none` | native 음악 지시 없음. 비다이제틱 음악은 생성하지 않는다 |
| `diegetic` | 화면 안 음원(라디오·스피커·악기 연주 등)만 native로 허용 |
| `texture_experiment` | 비다이제틱 native 텍스처 실험. v1에서는 명시적 `approval_ref`가 없으면 오류, 있어도 정식 경로가 아니라 `unverified`로 보고 |

`post_music_mode`:

| 값 | 의미 |
|---|---|
| `none` | 포스트 음악 없음. `native_music_mode`도 `none`인 큐는 무의미하므로 오류 |
| `stock` | 스톡 음악 후보/선택으로 해결 |
| `gemflow` | DES-38 gemflow 생성으로 해결 |
| `existing` | 이미 확보/승인된 음악 자산으로 해결 |
| `stock_or_gemflow` | 스톡 우선 또는 gemflow 생성을 포스트가 선택 |

비다이제틱 BGM/OST의 기본값은 계속 `post_only`다. DES-59는 DES-11의 `MUS` 격리 불변식을 완화하지 않는다. 극중 음원만 기존 `diegetic_music` 예외 규칙 안에서 native로 표현할 수 있다.

## 5. 검증 규칙

`scripts/score_map.py validate`는 다음을 검사한다.

| 코드 | 검사 | 심각도 |
|---|---|---|
| S0 | 형식, 필수 필드, enum, 템포/편성/커브 구조 | error |
| S1 | `MSC/MUS/RUL/PRP` ID와 컷 ID 파싱, 보드 존재 컷 참조 | error |
| S2 | 큐 범위와 entry/exit 컷 순서, no-music zone과의 충돌 | error |
| S3 | native/post 실행 모드 모순, `texture_experiment` 승인 누락, diegetic source 누락, 대사 아래 덕킹 의도 누락 | error |
| S4 | 여러 큐의 범위 겹침, 음악이 없는 첫/마지막 컷, 역할과 실제 대사 부재 같은 연속성 위험 | warning |
| S5 | native 비다이제틱 텍스처 실험은 정식 검증 경로가 아님 | unverified |

검사는 실제 음악 품질을 판정하지 않는다. 권리·Content ID·실청취·라우드니스·컷 편집은 기존 DES-11/DES-38/포스트 계약이 담당한다.

## 6. 컴파일 산출물

`scripts/score_map.py compile`은 스코어 맵과 보드를 읽어 `music-score-compile/1` JSON을 만든다.

| 출력 | 소비자 | 내용 |
|---|---|---|
| `native_clauses` | video-prompt-engineer | `diegetic` 큐의 사이드카/프롬프트용 절. 예: `diegetic small radio music only, no background score/BGM` |
| `post_deferred_cues` | production/post handoff | 컷 범위, entry/exit, 침묵, 덕킹, 브리지 의도를 담은 `post_only` 큐 인계 |
| `mpr_briefs` | sound-designer → 포스트 gemflow | `post_music_mode`가 `gemflow`/`stock_or_gemflow`인 큐의 DES-38 MPR 초안. `target_duration_s`는 비워 두고 포스트가 picture lock에서 채운다 |

컴파일은 결정적이어야 한다. 생성 시각이나 랜덤 값을 넣지 않는다. 손으로 고친 gemflow 프롬프트를 새 정본으로 만들지 않으며, 기존 `music_prompt.py fill/lint`와 M10 규칙을 유지한다. 검증 error가 하나라도 있으면 `native_clauses`·`post_deferred_cues`·`mpr_briefs`를 만들지 않고 `validation_findings`만 남겨, 깨진 입력이 실행 가능한 음악 지시처럼 보이는 것을 막는다.

## 7. 보드 연결

`index-template.csv`에 다음 선택 컬럼을 추가한다.

```text
score_ref,native_music_mode,post_music_mode
```

`music` 컬럼은 계속 `MUS-nn` 큐 핀을 가리킨다. 보드 컬럼은 빠른 조회와 수동 오버라이드용이며, 상세 타이밍과 팔레트는 `MSC`가 소유한다. 보드 컷의 실행 모드가 스코어 맵과 다르면 컴파일 경고로 남긴다. 오케스트레이터는 어느 쪽이 정본인지 추론하지 않고 sound-designer에게 재확인을 배정한다.

## 8. 오케스트레이터 연결

`stage_bridge`는 프로젝트에 `MSC-*.map.json`이 있을 때 `score_map.audit_project()`를 실행해 `inspection.score_audit`에 요약을 포함한다.

- `status=absent`: 스코어 맵 없음. 기존 프로젝트를 깨지 않고 보고만 한다.
- `status=pass`: error·warning·unverified가 없다.
- `status=warn`: error는 없지만 warning 또는 unverified가 있다.
- `status=blocked`: error가 있다.

v1에서는 score audit의 error가 `stage_bridge --strict`를 직접 실패시키지 않는다. 대신 `bridge_warnings`에 표시해 오케스트레이터가 sound-designer 재배정 여부를 판단한다. 게이트 강제는 실제 프로젝트 적용 후 별도 개정으로 결정한다.

## 9. 음악 주도 작품

`score_mode`는 `picture_led`, `music_led`, `hybrid`다. 뮤직비디오·비트 몽타주처럼 음악이 리듬을 주도하는 작품은 `music_led`로 표시한다. 이 경우 스코어 맵은 temp score/beat grid를 먼저 확정해야 한다는 의도를 기록하지만, v1은 temp score 파일 생성이나 권리 승인을 자동화하지 않는다. 실제 비트 그리드 검증은 기존 DES-51과 포스트 실측을 따른다.

## 10. 범위 밖

- 음악·영상·음성의 실제 생성 또는 외부 전송
- stock/gemflow 결과의 음악적 품질 자동 판정
- `MUS`의 `post_only` 불변식 완화
- 비다이제틱 BGM native 생성의 정식 지원
- 새로운 수동 모니터링 부서/스킬
- SMPTE 타임코드 또는 DAW 세션 작성

## 11. 수용 기준

1. `MSC-nn` ID가 기존 아티팩트 파서에서 유효하다.
2. `score_map.py validate`가 구조·ID·컷 범위·실행 모드·침묵/덕킹 충돌을 검사한다.
3. `score_map.py compile`이 diegetic native clause, post deferred cue, gemflow용 MPR 초안을 결정적으로 산출한다.
4. `stage_bridge`가 `score_audit`을 machine-readable JSON으로 노출한다.
5. `sound-designer`, `storyboard-artist`, `video-prompt-engineer`, `sound-editor-mixer` 문서가 자신의 소비/경계를 명시한다.
6. 기존 `MUS`/`MPR`/L21/DES-38 회귀가 깨지지 않는다.

## 승인 기록

| 날짜 | 전이 | 승인자 | 근거 | 비고 |
|---|---|---|---|---|
| 2026-12-13 | (신규) → `draft` | legacy(소급) | 최초 작성 커밋 008c326 | DES-75 §2.4 소급 기록 |
| 2026-12-13 | `draft` → `review` | legacy(소급) | 설계·구현 정합 확인 | DES-75 §2.4 소급 기록 |
| 2026-12-19 | `review` → `approved` | user | 사용자 지시 "남은 작업들을 전부 진행하자"(2026-12-19, 기존 구현 문서 상태·승인 기록 소급 정비) | DES-75 §2.4 소급 |
| 2026-12-13 | `approved` → `active` | legacy(근거 커밋) | 구현 커밋 008c326 및 회귀 테스트 확인 | DES-75 §2.4 소급 기록 |
