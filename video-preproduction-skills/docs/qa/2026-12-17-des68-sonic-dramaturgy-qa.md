# DES-68 sonic dramaturgy 설계 QA 보고 (2026-12-17)

- 대상: [`68-sonic-dramaturgy-and-listening-qa-contract.md`](../design/68-sonic-dramaturgy-and-listening-qa-contract.md) `draft-r1` → `draft-r2`
- 검수자: 설계 작성자와 같은 세션의 self-QA. 독립 서브에이전트 리뷰는 수행하지 않았다.
- 방법: ① 사용자 요구 축 대조 ② 기존 DES-58/59/61/30/51과 소유권 충돌 검사 ③ 파일 경로·lint registry·EP09 사실 대조 ④ JSON 예시 파싱 ⑤ 설계 문서 기계 검사 ⑥ 구현 가능성 관점의 2차 판단 QA

## 1. 사용자 요구 축 커버리지

| 요구 축 | 반영 위치 | 판정 |
|---|---|---|
| 소리·사운드의 연출 기능 | `sonic_focus`, `layers`, `must_hear`, `must_remove`, `post_acceptance` | 충족 |
| 호흡·톤·대사 연기 | `voice_moments`, `breath_voice`, separate/native별 compile 소비 규칙 | 충족 |
| 공간음·환경음·배경음 | `LOC ## acoustic` 연계, `space`, foreground/midground/background, `acoustic_perspective` | 충족 |
| 씬/컷/테이크 연출 | `scene_arcs`, `cut_sound_cards`, take-reviewer `sound_performance` | 충족 |
| 묘사점·강조 포인트 | 우선 컷 규칙, `priority_reasons`, `sonic_focus`, `must_hear` | 충족 |
| 강약 조절 | `dynamics_curve`, 컷별 `dynamics`, 청취 report의 dynamics verdict | 충족 |
| 영상 리듬 | `relation_to_cut`, `lead_ms`, sync tolerance, J/L role, DES-30/31/51 경계 | 충족 |
| 감정적 impact·“영혼” | `sonic_thesis`, `audience_experience`, `sonic_motifs`, sound-only review | 충족(효과는 실제 프로젝트 검증 필요) |
| listening QA | `listening-report-v1`, scene/cut entries, sound-only, resolution, blocking failures | 충족 |

## 2. 1차 판단 QA 발견과 보완

| ID | 심각도 | 발견 | 보완 |
|---|---|---|---|
| Q-01 | blocking | 초안은 “SND 블록 추가”만 있고 필수/선택 필드, 상속, 보간, 시간 기준이 없어 구현자마다 다르게 해석할 수 있었다 | §2.4 스키마 계약, 필수/선택 표, 선형/계단 보간, 타임라인 기준, 상속 규칙 추가 |
| Q-02 | blocking | 청취 POV 예시가 “다나 기준 + 객관적 홀”을 한 문장으로 섞어 주 POV가 모호했다 | `auditory_pov.secondary[]` 추가 |
| Q-03 | blocking | take 조건과 최종 믹스 조건이 섞여 `post_only` 큐를 네이티브 테이크에 요구하는 모순이 생길 수 있었다 | `take_acceptance`와 `post_acceptance` 분리, 조건부 native 표현 추가 |
| Q-04 | blocking | MSC와의 충돌 검사를 요구하면서도 MSC 입력이 CLI에 없었다 | `--project`, `--msc`, `not_evaluated` 규칙, `SD13` 추가 |
| Q-05 | blocking | compile/report가 stale인지 검사할 입력 hash 규칙이 없었다 | `tool_version`, `inputs_sha256`, `SD14` 추가 |
| Q-06 | major | EP09에서 실제 문제였던 5열 SND ↔ 10열 SND 템플릿 불일치가 해결되지 않았다 | canonical/legacy cue normalizer, `audio_cue_coverage.py` 수정 계획, `SD15` 추가 |
| Q-07 | major | 대사 드라마 외 정보형·뮤직비디오·모션그래픽에 과적용될 위험이 있었다 | 적용 범위 표와 `--route` 추가, DES-30/51 우선권 명시 |
| Q-08 | major | sound-emotion-matrix와의 우선순위가 없었다 | 매트릭스는 기본 후보, 카드는 override, compile에 `matrix_override` 근거를 남기는 규칙 추가 |
| Q-09 | major | `voice_moments`가 있어도 separate/native 어느 경로에서 어떻게 소비되는지 없었다 | APR/보이스 지시, native prosody 통제 가능성, 불명확 시 take/post 인계 규칙 추가 |
| Q-10 | major | 최종 편집에서 타이밍이 바뀌면 preproduction 초 단위 비교가 깨진다 | picture lock 후 최종 타임라인/cue placement 우선, 컷 ID·사건 순서·상대 위치 비교 원칙 추가 |
| Q-11 | major | 음악 `role` 자유문은 기계가 MSC와 비교할 수 없었다 | `dropout_ranges_s`와 `must_remove.music`만 기계 비교, 자유문은 인간용으로 분리 |
| Q-12 | major | listening report가 컷 단위만 있고 “씬 전체 아크”와 “소리만 들었을 때 읽히는가”가 없었다 | `scene_entries`, `sound_only`, `prior_context` 추가 |
| Q-13 | major | listening report의 verdict, resolution, summary, blocking failure 형식이 모호했다 | §2.11.1 최소 계약, verdict 정의, `resolution`, `blocking_failures` 구조 추가 |
| Q-14 | minor | sonic motif가 없어 지팡이 소리처럼 서사적 반복음을 설계하기 어려웠다 | `sonic_motifs`, `SOM-nn` 내부 ID 추가 |
| Q-15 | minor | 스테레오 패닝/공간 폭이 완전히 빠져 있었다 | v1에서는 수치 스키마로 강제하지 않고, 내러티브적으로 중요한 경우 POV/quality/post_notes에 적는 경계를 명시. craft reference에는 공간 폭·거리·오프스크린 방향을 포함 |
| Q-16 | minor | 초기 작성 부담이 커서 빈 블록만 만들 위험이 있었다 | `draft` 하위 커맨드와 `consumable:false` 초안 규칙 추가 |
| Q-17 | minor | self-agent가 이미 영상을 알고 sound-only를 들으면 독립 관객 테스트가 아니다 | `prior_context` 필수화, self 판정과 독립 판정 구분 |
| Q-18 | minor | `SD01–SD15` 중 어느 커맨드가 무엇을 내는지 불명확했다 | validate/compile/report의 코드 소유 규칙 추가 |

## 3. 2차 사실·통합 QA 발견과 보완

| ID | 발견 | 보완 |
|---|---|---|
| F-01 | 파일 계획의 `tests/test_lint_code_registry.py`가 실제 경로가 아니었다 | 실제 경로 `qa/test_lint_code_registry.py`로 수정 |
| F-02 | 루트 `docs/design/STATUS.md`가 아니라 `video-preproduction-skills/docs/design/STATUS.md`가 생성 대상이었다 | B13 경로 수정 및 index 재생성 |
| F-03 | `references/lint-code-registry.csv`에 기존 `SD` 코드가 없어 충돌은 없지만 등록 계획이 필요했다 | B12에 `SD01–SD15` 등록을 명시 |
| F-04 | EP09에서 Evelyn은 `CHR-08`인데 예시가 `CHR-05`를 가리켰다 | 예시를 `CHR-08`로 수정 |
| F-05 | 기존 DES-03의 음악 핀은 `MUS-01@v1(post_only)` 형식인데 초안 문법이 달랐다 | `MUS-nn@vN(post_only)` 허용 형식으로 수정 |
| F-06 | 음악 핀의 선택적 버전 표기를 대괄호로 감싼 초안 표기가 Markdown 링크로 오인돼 `doc_check.py`가 DES-68 링크 오류 1건을 냈다 | 대괄호 없는 표기로 바꿔 DES-68 관련 기계 오류 제거 |
| F-07 | LOC acoustic은 이미 `LOC-template.md`에 있으나 “선택”이라 우선 컷에서 실사용되지 않을 수 있었다 | B5에 LOC-template과 production-designer 수정을 포함 |
| F-08 | voice/연기·전환·DPLAN과 연결되는데 performance-director, film-editor, production-director 파일 계획이 없었다 | B5에 세 SKILL 추가 |
| F-09 | `video-postproduction-skills/sound-editor-mixer/assets`는 현재 없다 | 구현 시 새 디렉터리 생성이 필요한 planned path로 남김 |

## 4. 기계 검사 결과

| 검사 | 결과 | 비고 |
|---|---|---|
| JSON 예시 파싱 | 통과 | `sonic-dramaturgy-v1`, `sonic-dramaturgy-compile/1`, `listening-report-v1` 3개 모두 `json.loads` 통과 |
| `python3 scripts/design_doc_status_check.py check` | 통과 | `OK: 0 error(s); legacy_unrecorded=18`. 경고는 기존 legacy 문서 상태이며 DES-68 오류 아님 |
| `python3 qa/check_md_links.py` | 통과 | `0 broken link(s)` |
| `python3 docs/qa/tools/doc_check.py` | 저장소 기준 실패 유지, DES-68 신규 오류 없음 | 최종 `errors: 94`; 대부분 `node_modules` README 링크와 기존 문서의 SKILLNAME/ID/BARE_TOKEN 누적 오류. 최초 95건 중 DES-68 링크 오인 1건(F-06)은 수정 후 사라짐 |
| lint registry 충돌 조회 | 통과 | 기존 `SD` prefix row 없음 |
| 파일 경로 조회 | 통과(계획 신규 파일 제외) | 기존 수정 대상은 존재. `sound-editor-mixer/assets/listening-report-template.json`과 새 스크립트/참조는 planned new file |

## 5. 남은 위험과 범위 밖

| ID | 위험/미해결 | 처리 시점 |
|---|---|---|
| RR-1 | 본 QA는 작성자와 같은 세션의 self-QA다. 독립 리뷰는 아니다 | 구현 착수 전 사용자 승인 또는 별도 리뷰 |
| RR-2 | sonic dramaturgy가 실제로 “영혼 있는” 결과를 만든다는 효과는 아직 검증되지 않았다 | 최소 1개 실제 프로젝트 파일럿과 EP09식 회귀 fixture |
| RR-3 | `SD01–SD15`는 설계상 코드이며 registry와 validator 구현 전까지 실행되지 않는다 | B4/B12 구현 |
| RR-4 | 스테레오 패닝·공간 폭은 v1에서 정밀 수치화하지 않는다. 실제 믹스에서는 중요할 수 있다 | 1개 프로젝트 운용 후 반복 실패가 보이면 v2 필드 검토 |
| RR-5 | self-agent의 sound-only 판정은 prior context를 완전히 제거하지 못한다 | 가능하면 human_user 또는 independent_agent 리뷰 병행 |
| RR-6 | 현재 저장소 `doc_check.py`는 기존 누적 오류로 exit 1이다. DES-68 통과와 별개로 baseline 정리가 필요하다 | 별도 문서 정리 작업 |

## 6. 결론

`draft-r1`의 핵심 누락은 단순한 사운드 항목 부족이 아니라 **구현 가능한 계약으로 닫히지 않은 점**이었다. `draft-r2`는 소유권, 스키마, 상속, 시간 기준, MSC 충돌, legacy SND 호환, take/post 분리, listening report, sound-only review, 적용 경로를 보완했다.

현재 DES-68은 설계 문서로는 다음 단계 승인 검토가 가능하다. 다만 이 문서만으로 파이프라인 동작은 바뀌지 않으며, 실제 효과는 `SND-template`, `sonic_dramaturgy.py`, take-reviewer, sound-editor-mixer, lint registry까지 구현한 뒤 1개 프로젝트에서 검증해야 한다.
