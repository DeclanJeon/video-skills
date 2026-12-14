# ENV — 작성 양식

이 문서는 양식이다. 예시·미정 값은 정본으로 등록하지 않는다.

## 환경

시간·계절·날씨·시정 / 변하는 컷

## state

선택. 환경 상태(구조화 JSON): 일시·위치·날씨·젖음·실용광. 같은 씬 인접 컷의 상태 모순을 검사한다.

```json
{"date": "2026-10-03", "local_time": "17:40", "utc_offset_h": 9, "latitude": 37.5, "longitude": 127.0,
 "weather": {"state": "overcast", "since_local": "16:00"},
 "wetness": {"surface": "wet", "dry_after_min": 90, "last_rain_local": "16:30"},
 "practicals": [{"id": "desk_lamp", "on": true}]}
```
