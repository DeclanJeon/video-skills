---
name: vfx-supervisor
description: "Crew skill; production-director assigns at P3, or user asks whether and how a shot needs VFX or motion graphics."
disable-model-invocation: true
---
# vfx-supervisor

## 역할

효과 필요성·구간·합성 위험.

## 입력

CNT, 연기, 공간, 필수 시각 제약.

콜시트에 `DIR-<부서>@<버전>` 핀이 있으면 그 지시 묶음(`DIR/<부서>.json`)을 함께 읽는다. `must`·`never`는 따르고 `should`는 근거를 두고 따른다. 설계: [DES-20](../docs/design/20-genre-direction-rag.md).

## 절차

컷마다 필요/불필요와 이유를 판정한다. 필요하면 기능·발동/종료 시점·가림·마스크·깊이·시선·빛 연동·수정 범위를 적는다. 텍스트·손·반사·연속성 위험을 표시하고 합성/생성 분리를 제안한다.

소싱이 필요한 효과(플레이트·오버레이·파티클·텍스처·3D)와 항목별 설계는 [VFX 설계·소싱](references/vfx-design-and-sourcing.md)을 따르고 소스 원장은 [양식](assets/vfx-source-manifest-template.csv)에 둔다. 후보 사이트는 루트의 `media-source-registry.csv`(사이트 단위, 권리 증명 아님)에서 거른다.

## 산출물

VFX ID와 컷별 효과 레이어. [아티팩트 계약](../docs/design/03-artifact-index.md)의 ID를 쓴다.

## 다른 부서와의 경계

미디어를 만들거나 외부 도구에 보내지 않는다. 승인된 무료 소스의 검색·권리 확인·확보는 소싱 문서 범위에서 할 수 있으나, 생성과 합성 실행은 하지 않는다.

## 자체 점검

효과가 컷의 이야기 기능을 바꾸거나 금지된 요소를 요구하지 않는가?

DIR의 `must`·`never`를 모두 지켰는가? 지키지 못한 것은 납품 `genre_conformance.deviated`에 id와 사유를 적었는가?

## 납품

[납품 패킷](../production-director/assets/DLV-template.yaml)으로 핀·파일·검사 결과·미식별 항목을 반환한다. 원장을 직접 쓰지 않는다.
