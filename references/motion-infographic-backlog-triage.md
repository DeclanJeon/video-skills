# Motion infographic backlog triage — 2026-12-07

`motion-infographic-taxonomy.csv`의 `planned_remotion_or_py`는 구현 약속이 아니라 후보 상태다. 이번 배치에서는 손글씨/draw-on 계열을 실제 primitive로 승격했다.

## promoted now

- `MG-12` Underline Strike-through → `motion_fx.draw_underline_strike_through`
- `MG-37` Handwriting Draw-on Path → `motion_fx.draw_handwriting_path`

## implement next candidates

- `IG-03` Line Trend Curve — 설명형·경제·과학 포맷 재사용성 높음
- `IG-07` Waffle/Pictogram Grid — 비율 체감형 쇼츠에 유용
- `IG-17` Multi-Entity Status Matrix — 비교 검증 화면에 유용
- `MG-08` Redaction Blackout Bar — 기존 archival document primitive와 결합 가능

## experiment before implementation

- `IG-13` Geo Map Pin and Arc — 지도 저작권/projection 품질 검토 필요
- `MG-14` Parallax Layer Split — 원본 이미지 depth 추정 품질 의존
- `MG-17` Dolly Zoom Focal Callout — 문서 확대와 카메라 줌의 의미가 혼동되기 쉬움

## defer

- `MG-27` Liquid or Shape Morph — Remotion/SVG 편이 낫고 PIL primitive로는 품질 한계가 큼
- `IG-18` Venn Intersection Diagram — 사용 빈도가 낮고 정지형 카드로 충분할 가능성

이 문서는 backlog를 삭제하지 않고 다음 구현 우선순위와 보류 사유를 명시한다.
