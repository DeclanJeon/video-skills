# 컷 연속성 집행과 네이티브 오디오 우선 정책 보완 설계

**Date:** 2026-11-30
**Status:** 설계 확정(사용자 승인) → 구현 착수
**Scope:** `video-preproduction-skills`(index_lint, prompt_lint, 템플릿, 문서), `video-production-skills`(models, contracts, quality, 스키마, 문서, 스킬 지침)
**근거 사례:** 한서윤 드라마 Part 1(챕터 20, 컷 120) 제작 중 실측된 실패 — 각 GEN이 독립 생성되어 컷 간 이어짐이 없었고, 대사 없는 GEN 18개를 에이전트가 단독 판단으로 무음 처리했다.

## 1. 문제 정의

### 1.1 컷 연속성
- `02-reference-continuity.md §3`는 "이전 프레임을 first_frame으로 **무조건 쓰지 않는다**"만 말하고, 같은 장면 안의 이어지는 컷에서 무엇이 기본인지 정하지 않는다. 에이전트는 가장 쉬운 경로(컷마다 보드 패널로 독립 생성, 병렬 제출)를 택한다.
- 프리프로덕션 CTY의 "전환 유형"은 자유 서술이고 "끝 상태"는 지문 복사로 채워져도 통과한다. 접합 관계 8종(`02 §4`)은 production에만 있고 프리에는 없다.
- production의 `JoinPlan.relation`은 자유 문자열이며, 체이닝이 필요한 관계(연속 동작 등)가 생성 의존 그래프(`Reference`)와 연결되지 않는다. 접합 리뷰는 `G5` 직전에 한 번만 일어난다.
- 생성 중간에 이어 붙여 보는 단계가 없어, 이어지지 않는 결과를 다량 만든 뒤에야 발견된다.

### 1.2 오디오
- 사용자 원칙: **사용자가 요구하지 않았고 모델이 native 오디오를 지원하면 오디오는 영상 안에서 생성한다.** 무음은 사용자가 요구했거나 각본이 의도한 침묵일 때만 허용한다.
- 현행 지침은 `cut_audio_path: silent`를 에이전트 판단으로 허용하고, T3/T4 폴백 시 "발화 native 테이크 폐기 후 무음 재생성"을 명시한다(`production-supervisor` 4단계, `02 §5`).
- 이 폐기 규칙은 **국소 결함 수리를 먼저 시도한 뒤의 잔여 경로**다. 한 단어 발음·누락·립싱크는 [테이크 수리](../../../video-postproduction-skills/references/take-repair.md)로 구간만 교체하고, QA-R(`outside_window_unchanged`·길이·레벨) 실패 시에만 폐기한다.
- 대사 없는 컷에 모델이 웅얼거림(허위 발화)을 생성하는 실패가 관측됐으나, QA5 결함 분류에는 `unwanted_bgm`만 있고 `unwanted_speech`가 없다. "아무도 말하지 않는다" 같은 부정 지시는 오히려 악화시켰다(관측 1건).

## 2. 설계 원칙
1. 규칙은 문서에만 두지 않고 **게이트 코드**로 집행한다. 선언이 없는 클립은 제출·인계가 막힌다.
2. 하위 호환: 신규 규칙은 필드 기본값 또는 헤더 플래그(`continuity_contract: 2`)로 **옵트인**한다. 기존 테스트·프로젝트가 깨지지 않는다.
3. 에이전트가 사용자 원칙을 뒤집는 결정(무음화, 길이 변경)은 승인 근거 필드 없이는 통과할 수 없다.
4. 기계 검사는 의미 판단을 대체하지 않는다. 의미 판단은 리뷰어 지침에 남긴다.

## 3. 연속성 설계

### 3.1 접합 관계 enum (프리·프로 공통)
`continuous_action`, `angle_change`, `reaction`, `spatial_move`, `time_elision`, `cross_cut`, `flashback`, `intentional_discontinuity`.
- **체이닝 관계**: 앞 4종. 같은 장소·같은 서사 시간에서 이어지는 컷이다.
- **비체이닝 관계**: 뒤 4종. 시간 점프·교차편집·회상·의도적 단절은 이전 끝 프레임을 강제하지 않는다.

### 3.2 시작 소스(`start_source`)
`panel`(보드 패널) / `prev_tail`(직전 채택 테이크의 끝 프레임) / `prev_ref`(직전 채택 테이크를 상태 참조로 첨부).
- **기본 규칙:** 체이닝 관계의 후행 컷은 `prev_tail` 또는 `prev_ref`여야 한다. `panel`로 시작하려면 사유(`join_exception`/`exception`)가 필요하다(예: 공급자가 끝 프레임 입력을 지원하지 않음, 의도적으로 새 구도).
- 이는 `02 §3`의 "무조건 쓰지 않는다"를 "관계가 체이닝이면 **기본으로 쓰고, 안 쓸 때 사유를 남긴다**"로 바꾼다. 비체이닝 관계에는 강제하지 않는다.

### 3.3 끝 상태(`end_state`) 구조화
프리 인덱스의 `end_state`는 JSON 객체로 `position`, `posture`, `gaze`, `hands`, `props` 키를 모두 비어 있지 않게 채운다. 이것이 후행 컷 프롬프트의 시작 상태 문장과 접합 리뷰의 체크 항목이 된다. 지문 문장을 그대로 복사한 값은 QA2 판단 검사에서 반려한다(자동 검사는 빈칸·누락 키만 본다).

### 3.4 프리프로덕션 집행 (`index_lint`)
헤더 `continuity_contract: 2`이면 다음을 검사한다.
- `IX12` 첫 컷 외 모든 컷에 `join_relation`이 enum 값이어야 한다.
- `IX13` 체이닝 관계인데 `start_source == panel`이고 `join_exception`이 비어 있으면 차단. `start_source`가 enum 밖이면 차단.
- `IX14` `end_state`가 JSON 객체가 아니거나 필수 5키가 비어 있으면 차단.
- 선행 컷과 다른 장면(`Snn`)을 가로지르는 컷에 체이닝 관계를 쓰면 경고가 아니라 차단한다(장면이 다르면 `time_elision`/`cross_cut` 등을 써야 한다).

### 3.5 프로덕션 집행 (`validate_batch`)
- `JoinPlan.relation`은 enum으로 검증한다. `start_source`(기본 `panel`)와 `exception`(기본 없음) 필드를 추가한다.
- 체이닝 관계인 접합의 후행 클립은 선행 클립을 `source_clip`으로 하는 `Reference`를 가져야 한다. 없으면 `join.exception`이 있어야 하며, 둘 다 없으면 `ContractError("join", …)`.
- `start_source`가 `prev_tail`/`prev_ref`인데 해당 `Reference`가 없으면 차단한다.
- 효과: 후행 클립은 선행 클립이 **채택**된 뒤에만 `ready`가 된다(기존 의존 그래프 규칙). 체이닝 구간은 순차, 서로 다른 장면은 병렬이 된다.

### 3.6 장면 러프 연결본 게이트 (지침)
- 챕터(씬 묶음)의 모든 클립이 채택되면 **러프 연결본을 만들어 접합 QA**를 마친 뒤에 다음 챕터 대량 제출을 허용한다.
- 대량 제출 전에는 3컷 체이닝 **연결 파일럿**이 통과해야 한다.
- 이 게이트는 `production-supervisor`/`continuity-reviewer` 지침과 `operations.md`에 기록한다(코드 집행은 후속 과제로 남기고, 현재는 `Handoff` 직전 `join_reviews` 전수 요구가 이미 있다).

## 4. 오디오 설계

### 4.1 정책
- 기본: native 지원 모델이면 오디오는 영상 안에서 생성한다(대사·환경음·효과음).
- `silent`는 `silent_basis`가 있을 때만 허용한다: `user_request`(사용자 요청), `scripted_silence`(각본이 의도한 침묵, 근거 위치 필수), `user_approved_fallback`(폴백 사슬을 소진한 뒤 사용자 승인).
- T3/T4 폴백으로 발화 native 테이크를 "무음 재생성"하는 문구는 삭제하고 "사용자 승인 시에만"으로 바꾼다.

### 4.2 허위 발화 대응 사슬 (무음으로 가기 전)
1. **긍정 서술로 바꾼다.** "아무도 말하지 않는다" 대신 소리의 원인을 구체적으로 적는다(빗소리, 식기 부딪히는 소리, 발소리). 부정 지시만으로 억제를 시도하지 않는다.
2. **재생성한다.** 시도 횟수와 결과를 기록한다(기본 상한 3회).
3. **`separate` 경로**(외부 음성·효과음 합성)를 사용자에게 제안한다(유료 음성은 `AP-AUD`).
4. 그래도 안 되면 **무음을 제안하고 승인**을 받는다(`user_approved_fallback`).

### 4.3 QA5 결함 `unwanted_speech`
- 대사가 없는 구간(또는 대사 없는 컷)에서 전사에 단어가 나오면 결함이다. 기대 대사와 비교해 추가 단어가 임계(기본 2단어) 초과이거나 일치율이 임계(기본 0.75) 미만이면 REVIEW.
- `unwanted_speech`는 `voice_drift`·`unwanted_bgm`처럼 **conditional 허용 금지 결함**이다.
- 자동 폴백 전이는 만들지 않는다(무음화는 승인 사항). 대신 재생성 지침을 `change_evidence`에 남긴다.
- 도구: `video-production-skills/scripts/check_unwanted_speech.py`(Whisper는 선택 의존성, 없으면 `unverified` exit 3). 비교 로직은 순수 함수로 두어 테스트한다.

### 4.4 프리 lint
`prompt_lint`에 경고 규칙을 추가한다.
- `L23` 대사 없는 native 컷의 B5에 부정형 음성 억제 문구만 있고 소리 원인 서술이 없으면 경고.
- `L24` B5의 `Action:` 줄이 3단어 이하의 짧은 조각(예: 각본의 시간 표지 한 단어)이면 경고.

## 5. 변경 파일 요약

| 영역 | 파일 | 변경 |
|---|---|---|
| 프로 | `production/models.py` | `JoinRelation`, `JoinPlan.start_source/exception`, `Clip.silent_basis`, 해시 기본값 |
| 프로 | `production/contracts.py` | 체이닝·무음 근거 검증 |
| 프로 | `production/quality.py` | `unwanted_speech` 결함 분류 |
| 프로 | `schemas/state.schema.json` | 모델에서 재생성 |
| 프로 | `scripts/check_unwanted_speech.py` | 신규 |
| 프로 | `tests/` | 신규 테스트, fixture 갱신 |
| 프리 | `scripts/index_lint.py` | `IX12`–`IX14` |
| 프리 | `scripts/prompt_lint.py` | `L23`, `L24` (경고) |
| 프리 | 템플릿·`03-artifact-index.md` | 열·헤더 플래그 |
| 문서 | `02-reference-continuity.md`, `00-overview.md`, `07-video-prompt-spec.md`, `take-reviewer`, `continuity-reviewer`, `production-supervisor`, `operations.md` | 정책 반영 |

## 6. 하위 호환과 위험
- `continuity_contract` 헤더가 없으면 `IX12`–`IX14`는 실행하지 않는다. 신규 프로젝트 템플릿은 `2`로 시작한다.
- `JoinPlan.start_source` 기본 `panel`이므로 기존 접합 데이터가 체이닝 관계이면 `exception`을 요구하게 된다. 기존 fixture는 `exception`을 추가하거나 비체이닝 관계로 바꾼다. 영향 범위는 테스트 fixture에 한정된다.
- `Clip.silent_basis`는 `cut_audio_path == "silent"`일 때만 요구한다. 기본 해시 payload에서 `None`을 제거해 기존 승인·fingerprint 해시를 유지한다.
- 현재 작업 트리에 사용자의 미커밋 변경(`SKILL.md`, `references/phase-contract.md` 등)이 있다. 이 변경은 건드리지 않는다. `phase-contract.md`의 무음 관련 문구는 후속으로 사용자 변경과 함께 정리한다.
- production 테스트에는 기존 실패 45건이 있다(수정 전 기준선). 신규 실패와 구분해 비교한다.

## 7. 비범위 (후속)
- GEN ID 시퀀스 네임스페이스(두 자리 99개 한도 확장).
- Ludyte 공급자 어댑터와 `queue_full` 처리의 코드화.
- 이미지 프롬프트 lint를 QA3 게이트로 강제.
- 프롬프트 대명사 주어 해소 검사(의미 분석 필요).
