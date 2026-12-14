# SYN — 작성 양식

이 문서는 양식이다. 예시·미정 값은 정본으로 등록하지 않는다.

## 로그라인

인물·목표·저항·결말 대가

## 약속과 보상

초반 약속과 결말 보상 근거 씬

## target_emotion

선택(쇼츠·드라마 권장). 영상이 끝난 뒤 시청자가 느낄 감정 **하나**(구조화 JSON). 감정 ID(`EMO-nn`), 가족, 또는 관객 라벨(`분노`·`카타르시스`·`설렘` 등 `references/audience-label-aliases.yaml`) 중 하나로 적는다.

```json
{"audience_label": "카타르시스", "intensity": 4, "rationale": "참던 인물이 마지막에 우위를 회복한다"}
```

