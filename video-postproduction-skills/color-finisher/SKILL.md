---
name: color-finisher
description: Use when source or final-output color tags, explicit assignments or look evidence need postproduction verification.
disable-model-invocation: true
---

# 색·룩 검증

## 입력
현재 source/output pins, LOOK evidence, stream tags와 승인 source assignment/output target. [공통 실행 계약](../references/execution-contract.md)을 먼저 읽는다. 분야 변경안은 총괄의 정본 commit으로 반영한다.

## 절차
1. 시스템·동일 프로그램/필수 dependency를 먼저 점검해 적합한 설치를 재사용한다. 새 설정·폰트·프로그램은 정확한 계획을 실제 사용자에게 질문하고 명시 동의 후 설치한다. 동의 전 download/installer를 실행하지 않는다.
2. 실제 primaries/transfer/matrix/range/pixel format/bit depth를 조회한다. 누락은 unknown으로 보존하고 명시 assignment는 검출 사실과 분리한다.
3. 정본 source SHA·assignment evidence·target을 결속한다. metadata 충돌/미확인 gamut을 표준 Rec709 PASS로 채우지 않는다.
4. 현재 구현의 색 경로는 `color-probe`(실제 태그·비트심도 검사), `finish op=apply_lut`(FFmpeg `lut3d` tetrahedral LUT 변환 및 `LutResult` 해시 기록), 그리고 **`postproduction/color_ops.py`의 `shot_match`(17³ `.cube` 컷 간 노출·색감 정렬) 및 `color_qa`(인접 컷 평균 Lab ΔE76 ≤ 8.0 · 클리핑 게이트)** 를 포함한다. 다중 컷 드라마 타임라인은 `postproduction.py finish`로 `shot_match`와 `color_qa`를 실행한다. 복합 수동 그레이드가 추가로 필요한 경우에만 구체적 `needs_user_action`을 반환한다.
5. 최종 인접 컷/피부·의상/black·highlight/alpha edge·변환 순서를 실제 파일 QA로 보낸다. identity/의미 결함을 색 보정으로 자동 수락하지 않는다.

## 반환
관측 tags/unknown, 별도 assigned evidence, 실제 수행 변환 또는 미지원 조치, target/current LOOK QA 근거. tag는 gamut/지각 인증이 아니다.
