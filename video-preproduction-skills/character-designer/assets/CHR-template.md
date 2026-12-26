# CHR — 작성 양식

이 문서는 양식이다. 예시·미정 값은 정본으로 등록하지 않는다.

## anchor

인물 고정 외형 문장 (숫자 연령 범위·골격·피부 질감·식별 표지 위치/크기 포함; 모든 하류 B3에 원문 그대로 복사)

<!-- 선택: 고정/자유 경계 선언 (DES-63 §4.3)
LOCKED: 얼굴 구조, 눈 색, 표지/흉터, 헤어, 기본 의상
FREE:   표정, 포즈, 고개 각도
-->

## detail-plates

선택. 흉터·점·안경·헤어라인·핵심 의상 디테일 클로즈업 및 본 제작 전 극단 조명 스트레스 테스트 1장 결과 기록.

## reference-board-card

선택. 사용자 검토용 캐릭터·공간 레퍼런스 보드에 실을 카드 라벨, 상태(기본/저주/진짜 모습 등), 눈 색 같은 핵심 판별 표지, 필수 3뷰(`front`/`back`/`face`) 외 추가로 보여줄 승인 뷰를 적는다. 상태가 다르면 카드도 분리한다. 보드는 검토용이며 생성 입력은 개별 뷰 파일이다.

## persona

욕망·회피·결정 규칙

## voice-identity

음역·질감 (P1 `SYN` `voice_profiles` 말투 지문이 있으면 먼저 승계하고, 보이스 바이블의 속도·말버릇·감정 폭·금지는 sound-designer `VOC-nn`에서 구체화)

## expression-habits

관찰 가능 행동

## 7뷰

뷰별 가시 요소와 불변 요소

## expression-profile

선택. 인물이 감정을 조절·누출하는 방식(구조화 JSON). 없으면 감정 행의 기본 표현을 그대로 쓴다.

```json
{"baseline_pad": {"v": 0.0, "a": 0.0, "d": 0.0}, "regulation_style": "suppress",
 "display_context": {"public": "mask", "private": "amplify"},
 "tells": [{"channel": "jaw", "trigger": "any", "amplitude": 0.3}],
 "onset_s": 0.4, "decay_s": 1.5, "forbidden_expressions": []}
```

## relations

선택. 인물 쌍의 시작 지위(구조화 JSON, `initial`은 감정 매트릭스의 `power_relation` 중 대인 관계 값). `scripts/relationship_dynamics_check.py`가 컷 순서의 지위 곡선·뒤집힘을 센다. 없으면 점검하지 않는다.

```json
{"relations": [{"with": "CHR-02", "initial": "low_under_high", "basis": "상사-부하, 대본 1장"}]}
```

## persona-architecture

DES-104. 입체 캐릭터 구조화 블록(주·조연 권장, `scripts/character_persona_lint.py` `CP01`–`CP04` 검증). 표면 가면(`surface_mask`), 숨긴 본질·집착(`true_core`), 내부 모순(`internal_paradox`), 혈통·과거 비밀(`lineage_secrets` → `foreshadow_id`), 외형 상태 변형(`state_variants` → `ref_image`), 비대칭 관계 진화(`chemistry_tracks`)를 기록한다.

```json
{
  "role": "lead",
  "surface_mask": {
    "public_role": "눈에 띄지 않는 실무자",
    "concealment_method": "의도적 분장·무표정으로 실력과 외모를 숨김",
    "survival_goal": "조용히 버티고 원래 일상으로 돌아가기"
  },
  "true_core": {
    "hidden_capabilities": ["전문 분야 감별력", "미세 단서 추리"],
    "irresistible_obsession": "특정 이상 현상/관심 대상을 보면 생존 목표를 잊고 개입함",
    "blind_spot": "타인의 호의·정치적 파장을 과소평가함"
  },
  "internal_paradox": {
    "pole_a": "현실적 생존 목표",
    "pole_b": "참지 못하는 탐구·집착 본능",
    "story_ignition_rule": "매 화 사건은 pole_b가 pole_a를 돌파하면서 점화된다"
  },
  "lineage_secrets": [],
  "state_variants": [],
  "chemistry_tracks": []
}
```
