# STB — 작성 양식

이 문서는 양식이다. 예시·미정 값은 정본으로 등록하지 않는다.

## 정본

콘티 핀 / 대상 비율 / 시트 범위

## 패널

패널 ID / 담당 컷·비트 / 시작·정점·끝 / 인물·소품 / 카메라·조명

## 패널 기하·타이밍 (원본에서 잘라 쓰는 패널은 필수)

- `source`: 원본 파일·페이지(스캔·웹툰·스틸). 없으면 `proposed`
- `crop_box`: `x0,y0,x1,y1`(원본 픽셀 기준). 크롭한 패널은 이 값 없이 시트에 넣지 않는다
- `panel_aspect`: 납품 화면비와의 관계(예: `9:16`, `원본 0.692 → 좌우 크롭`)
- `source_px`·`upscale_to_delivery`: 원본 픽셀 폭과 `1080/폭` 배율. **1.5배 초과면 `upscale_warning`**
- `hold_ms`: 패널 노출 시간(애니매틱·스틸 경로에서 필수)
- `text_safe`: 말풍선·글자가 잘리면 안 되는 상자(`x0,y0,x1,y1`)
- `lettering`: 이미지 안 글자 유무(`baked`/`none`), `crop_risk`: 경계에 붙은 대사·페이지 번호 등

## 연재 필드 (2화 이상)

- 회차 첫 컷: `hook_type`(H1 미해결 질문 / H2 시간 제한 / H3 정보 지연 / H4 되돌릴 수 없는 사건 / H5 잃은 채의 해소)
- 회차 마지막 컷: `new_info`(독자만 얻는 정보 1개), `open_question`(미해결 질문 1개)
- 회차 상태: `state_in`·`state_out`(같으면 스테이시스로 반려), `stakes_ref`(`SYN`의 `STK` 핀)
- 첫 컷에 배경 단독 컷 금지, 마지막 컷에 결론·해석 캡션 금지 ([DES-17](../../docs/design/17-episodic-serial-contract.md))

## 인계

index.csv / index-header.json / 개별 패널 경로와 해시 / 조립 셀 매핑
