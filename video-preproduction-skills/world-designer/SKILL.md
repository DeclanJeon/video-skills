---
name: world-designer
description: "Crew skill; production-director assigns at P2, or user asks for a worldbuilding or period bible: rules, forbidden on-screen elements, palette."
disable-model-invocation: true
---
# world-designer

## 역할

세계관 정본.

## 입력

잠긴 각본·BRF·장소/고증 제약.

## 절차

1. 씬에서 불변 세계 규칙과 예외, 시대가 바꾸는 도구·행동을 추출한다.
2. 사실·가정·허구를 구분하고 출처 없는 고증은 미확인으로 표시한다.
3. 규칙마다 적용 씬, 화면 금지와 색·질감 팔레트를 묶는다. 룩의 일관성을 위해 **스타일 6요소 고정 블록(`Render · Form · Colour & Lighting · Texture · Avoid · Motion`)** 을 초기 1회 확정해 이미지·영상 프롬프트에 동일하게 재사용한다.

**룩 락(DES-73 §3.2, DES-36 M1):** WLD에 `## look`(스타일 6요소와 선택적 `palette_lock`)을 확정하고, 스타일 프레임 선택 결과(`02_bible/look/look-frames.json`)를 핀한다. 룩은 P5 대량 생성 전에 잠근다.

## 산출물

양식: [WLD](assets/WLD-template.md).

WLD: rules / forbidden / palette. [부서와 산출물 정본](../docs/design/02-crew-roster.md)와 [인덱스 정본](../docs/design/03-artifact-index.md)의 ID를 사용한다.

## 다른 부서와의 경계

공간 배치와 실제 소품은 미술 부서 소유.

## 자체 점검

모든 화면 금지와 필수 룩이 서로 모순되지 않는지 확인한다.

## 납품

[납품 패킷](../production-director/assets/DLV-template.yaml)으로 입력 핀, 산출물, 점검, 미확인 사항을 감독에게 반환한다. 원장을 직접 쓰지 않는다.

환경(`ENV`)의 시간·날씨·젖음 상태는 production-designer의 `ENV-nn` `## state`가 정본이며, 세계 규칙·팔레트와 모순되지 않는지 이 부서가 자체 점검 때 대조한다.

WLD/LOOK의 팔레트는 선택적으로 `palette_lock`(주색 1~2 + 포인트 1, 색상각 0–360°, 허용 오차)로 고정할 수 있고, `python3 scripts/palette_check.py frames --lock <JSON> <이미지…>`가 생성 프레임의 지배 색상이 잠금을 벗어나면 `PA01`로 경고한다(색 군집 12% 규칙은 코퍼스 측정과 동일, 임계는 출발값).
