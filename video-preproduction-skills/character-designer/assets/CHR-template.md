# CHR — 작성 양식

이 문서는 양식이다. 예시·미정 값은 정본으로 등록하지 않는다.

## anchor

인물 고정 외형 문장

## persona

욕망·회피·결정 규칙

## voice-identity

음역·질감 (보이스 바이블의 속도·말버릇·감정 폭·금지는 sound-designer `VOC-nn`에서 구체화)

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
