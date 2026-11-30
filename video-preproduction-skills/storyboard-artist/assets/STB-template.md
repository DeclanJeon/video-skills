# STB — 작성 양식

이 문서는 양식이다. 예시·미정 값은 정본으로 등록하지 않는다.

## 정본

콘티 핀 / 대상 비율 / 시트 범위

## 패널

패널 ID / 담당 컷·비트 / 시작·정점·끝 / 인물·소품 / 카메라·조명

## 연재 필드 (2화 이상)

- 회차 첫 컷: `hook_type`(H1 미해결 질문 / H2 시간 제한 / H3 정보 지연 / H4 되돌릴 수 없는 사건 / H5 잃은 채의 해소)
- 회차 마지막 컷: `new_info`(독자만 얻는 정보 1개), `open_question`(미해결 질문 1개)
- 회차 상태: `state_in`·`state_out`(같으면 스테이시스로 반려), `stakes_ref`(`SYN`의 `STK` 핀)
- 첫 컷에 배경 단독 컷 금지, 마지막 컷에 결론·해석 캡션 금지 ([DES-17](../../docs/design/17-episodic-serial-contract.md))

## 인계

index.csv / index-header.json / 개별 패널 경로와 해시 / 조립 셀 매핑
