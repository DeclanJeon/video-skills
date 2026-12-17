# LOC — 작성 양식

이 문서는 양식이다. 예시·미정 값은 정본으로 등록하지 않는다.

## plan

방위·출입·창·동선·광원

## layers

전경·중경·후경

## 4뷰

각 뷰 가시·차폐 요소

## acoustic

선택(단, 대사 드라마·비언어 드라마의 sonic dramaturgy 공간 중심 우선 컷이 참조하는 LOC에서는 사실상 필수 — 없으면 `SD09`). 장소의 공간 음향(구조화 JSON). 이 블록은 공간의 **물리** 음향 정본이고, 그 물리값을 이용한 청취 연출(POV·포커스)은 SND `## sonic-dramaturgy`가 소유한다([DES-68](../../docs/design/68-sonic-dramaturgy-and-listening-qa-contract.md)). 임펄스 응답은 라이선스가 확인된 항목만 후보로 둔다. 완벽한 음향학 수치가 아니라 **이 공간이 어떻게 들려야 하는지**를 선언하는 것이 목적이다.

```json
{
  "rt60_class": "hall",
  "interior": true,
  "noise_floor_layer": "AMB-01",
  "floor_surface": "polished marble",
  "crowd_noise_character": "formal restrained murmur",
  "voice_distance_hint": "medium-far in WS, intimate in CU",
  "ir_candidate": null
}
```

- `rt60_class`: `dry|room|hall` 상대 등급(`<0.3s | 0.3–0.8s | >1.2s`, DES-61 §4.6). `interior`가 실내외를 담당하므로 outdoor를 rt60에 넣지 않는다
- `floor_surface`/`crowd_noise_character`: 폴리와 군중음의 물성 — 발소리·의복·반응의 질감을 결정한다
- `voice_distance_hint`: shot size별 목소리 거리감의 기준. WS인데 너무 가까우면 공간이 죽고, CU인데 너무 멀면 친밀함이 죽는다
