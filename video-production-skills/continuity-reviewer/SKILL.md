---
name: continuity-reviewer
description: "Use when checking multi-clip continuity, reappearing assets, reference drift, edit boundaries, or whole-sequence flow."
disable-model-invocation: true
---
# continuity-reviewer

## 입력
현재 원본 자산·장면 상태, 채택 테이크와 ranges/revisions, 편집 관계와 참조 DAG. [참조 계약](../docs/design/02-reference-continuity.md)과 [QA 계약](../docs/design/04-qa-handoff.md)을 읽는다.

## 절차
1. 캐릭터 원본/현재 에셋 핀과도 대조한다. 동일 `character_id`가 여러 클립에서 발화할 때 `character_voice_refs`(`voice_sample`/`speech_video`) 핀과 `sha256` 일치(`ContractError("reference", ...)`) 및 음색 연속성(`voice_drift` 부재; `scripts/check_voice_consistency.py` 실측 F0 편차 `<= 25Hz` 및 참조 미지원 모델 T4 2컷 비교 파일럿 청취)을 확인한다. 이전 결과만 기준으로 삼아 누적 drift를 용인하지 않는다.
2. 앞 마지막 포함 프레임과 뒤 첫 프레임을 실제 전후 구간과 함께 연속 재생한다. 방향·시선·축·동작 위상·손/소품(**핵심 소품 형태·존재 불변성 `prop_invariance`** 및 필터 폴백 패널 이탈 여부)·지리·빛·음향(`audio_path` 및 클립별 `cut_audio_path` `native`/`separate`/`silent` 경계, 룸톤 단절 여부)·공개를 검사한다.
3. 극중 인과와 관객 공개 순서를 구분한다. 승인된 reaction-first, 시간 점프, 회상에는 이전 끝 프레임을 강제하지 않는다. 반대로 체이닝 관계(`continuous_action`/`angle_change`/`reaction`/`spatial_move`)에서 후행 클립이 선행 채택 테이크의 상태(위치·자세·시선·손·소품)를 이어받지 않았다면 결함이다. 기록된 `exception`이 있어도 실제로 이어 보이는지 판정한다.
4. join 보고서를 정확한 take/range/acceptance revision에 결속한다. 같은 clip 이름만 같다고 재사용하지 않는다.
5. 검수용 러프 연결본(`render-review` 단일 패스 `-filter_complex concat` conform 포함)을 승인된 순서로 끝까지 보고 전체 속도·감정/위협·중복/누락·재등장 상태를 검사한다. 후보·누락을 완성본으로 표시하지 않는다.

## 납품·완료
JoinReview와 FlowReview, 수정 영향 목록을 총괄에게 반환한다. flow-hash는 검수할 선택 스냅샷이며 전체 재생 자체가 아니다. 파일 교체는 관련 경계·연결본을 다시 검수한다. 공용 루트 도구: 얼굴/음성 게이트 `scripts/face_gate.py` · `scripts/voice_gate.py`.

**인접 컷 연출 비교(DES-61 D5, 선택):** 같은 씬 인접 컷의 관측을 `direction_compare.seam`에 넣으면 `dir_light_flip`(키 방향 좌↔우 반전)·`dir_temp_jump`(색 온도 급변)를 **검토 후보**로 받는다(`needs_review: true`, 판정은 시청). 씬이 바뀌면 비교하지 않고, 측정 불가는 후보를 만들지 않는다.

**7대 캐릭터 드리프트 진단 및 통합 수리 연계(DES-63 §4.4–4.5):** 다중 컷 재등장 인물에서 누적 드리프트가 관측되면 원인을 `DRF-01`(의역) · `DRF-02`(조명 급변) · `DRF-03`(극단 각도) · `DRF-04`(의상) · `DRF-05`(연령 회귀) · `DRF-06`(특징점 소실) · `DRF-07`(다인 혼합) 중 하나로 특정하고, `video-postproduction-skills/references/take-repair.md` §5에 따라 `REPAIR`/`LOCAL_REPAIR`/`TEMPORAL_FIX`/`REGENERATE` 및 원인 레이어 역추적(P2/P5)을 총괄에 권고한다.
