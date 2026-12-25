# DNT — 연출 노트

각 씬에 아래 항목을 채운 뒤 P3을 배정한다. 구체적인 카메라·연기 구현은 담당 부서에 남긴다.

## 씬 ID

1. 장면 목표와 관객이 느낄 것: (SCR 씬 머리 `목표`·`장애`에서 초안, 감독이 확정)
2. 서브텍스트: (SCR 대사 `의도:` 줄에서 초안, 감독이 확정)
3. 톤·연기 양식:
4. 블로킹 콘셉트:
5. 카메라 철학 한 줄:
6. 무음 핵심 전달 (DES-14, 비언어 구간 필수): 거리·지위 이동 / 물리적 과제 / 가림·깊이

## visual_progression

작품 전체의 시각 진행 지도([DES-73](../../docs/design/73-visual-progression-transition-grammar-and-directing-preview.md) §3.1). 감독이 DNT 단계(룩 선택 뒤, P3 첫 콜시트 전)에 쓴다. 축은 1–4개(60초 이하 2개), `follows`는 PLT의 `story.intensity` 또는 `value:<가치 축>`, 곡선은 `rise`·`fall`·`arc`·`hold`·`break`(`break_at` 필수). 아래 값은 예시다.

```json
{"visual_contract": 1,
 "spine": "<이야기가 고조될수록 화면이 어떻게 변하는가 한 문장>",
 "spatial_rule": "<선택(DES-99): SYN spatial_metaphor를 승계한 공간·높낮이·문턱 연출 규칙>",
 "axes": [{"axis": "shot_scale", "follows": "story.intensity", "curve": "rise", "start": "MS", "end": "ECU", "reason": "<왜>"}],
 "key_beats": [{"beat": "B01", "intent": "<이 비트의 시각 의도>", "targets": {"shot_scale": "MS"}}],
 "contrast_affinity": [],
 "color_script": [{"scenes": ["S01"], "look": "LOOK-01", "temp": "neutral", "sat": "mid", "key_side": "left", "mood": "<분위기>"}]}
```

