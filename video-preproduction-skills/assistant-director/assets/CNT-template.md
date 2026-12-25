# CNT — 작성 양식

이 문서는 양식이다. 예시·미정 값은 정본으로 등록하지 않는다.

## 핀과 러닝타임

각본·DNT·바이블 버전 / 목표와 추정

## 컷과 비트

컷 / 시작–끝 / 타임라인 / 대사 / 씬 기능 / 오버랩·L컷 / continuity: CTY@vN#Snn-Cnn

연결 상태의 정본은 CTY에 둔다. 위 핀은 양식이며 실제 버전·컷 앵커로 교체한다. 연결 계약 미해결 시 영향 컷 확정은 보류한다.

## 레이어

연기·촬영·조명·음향·효과·편집 작성자 및 정본 핀

### 사운드 사용

사운드 정본/현재 소스는 SND·소스 원장에 둔다. 여기에는 컷의 사용 결정(`cut_audio_path`: `native` | `separate` | `silent`, `has_speech`)과 음성 참조(`REF-CHR-*-voice`/`speech-video`/`REF-NAR-voice`)만 연결한다. `MUS-nn`(BGM/OST)은 전 경로 `use_stage="post_only"`로 표기한다. 한 컷을 분할 생성할 때는 대사(`Dnnn`) 중간 절단을 금지하고 무발화 틈(`>= 0.3s`) 경계에서만 나누며(사이드카 `split_from`), [사운드 통합](../../docs/design/11-sound-sourcing-integration.md)에 따른다.

| cue_ref·SND 핀 | use_stage·required | 작품 in/out(초) | source in/out(초) | 실측 길이 또는 추정/미확인 | 루프/J/L·덕킹 의도 | 권리·리뷰 핀 | 미해결·영향 범위 |
|---|---|---|---|---|---|---|---|

소스 교체/길이 초과는 영향 컷의 시간표와 사용 의도만 보정한다. APR/VPR 수정은 감독이 소유 부서에 재배정한다. 위 구간은 편집 지시이지 실제 믹스/루프 적용 증거가 아니다.

## 충돌

발견·영향 컷·감독 판정 핀

## 2D 탑뷰 동선·카메라 배치도 (선택, DES-99)

복잡한 실내 동선·180° 시선 축 관리가 필요한 씬은 `03_conti/floorplans/Snn.json`(`floorplan-v1`)을 두고 `python3 scripts/floorplan_svg.py check <Snn.json> --json`(`FP01` 180° 축 위반·`FP02` 경계 이탈)으로 점검한 뒤 스토리보드 PDF에 자동 삽입한다.
