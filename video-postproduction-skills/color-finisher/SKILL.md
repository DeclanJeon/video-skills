---
name: color-finisher
description: Use when source or final-output color tags, explicit assignments or look evidence need postproduction verification.
disable-model-invocation: true
---

# 색·룩 검증

## 입력
현재 source/output pins, LOOK evidence, stream tags와 승인 source assignment/output target. [공통 실행 계약](../references/execution-contract.md)을 먼저 읽는다. 분야 변경안은 총괄의 정본 commit으로 반영한다.

## 레퍼런스 (필독)
- [컬러 파이프라인·룩 프리셋·HDR/Log 처리 가이드](references/color-pipeline-looks-and-hdr.md) — 5단계 그레이딩 순서, 3-way Lift/Gamma/Gain 대표 룩, `GENRE_LOOKS`, HDR PQ/HLG 톤맵(`hable`/`mobius`), Log·BT.601 함정.

- [룩 브리프와 스코프 판독](references/look-brief-and-scope-reading.md) — 히어로샷 우선 룩 브리프 입력, 서술→측정 번역, Waveform→Parade→Vectorscope 판독 순서(근거등급 E0, 구조 가이드).

## 절차
1. 시스템·동일 프로그램/필수 dependency를 먼저 점검해 적합한 설치를 재사용한다. 새 설정·폰트·프로그램은 정확한 계획을 실제 사용자에게 질문하고 명시 동의 후 설치한다. 동의 전 download/installer를 실행하지 않는다.
2. 실제 primaries/transfer/matrix/range/pixel format/bit depth를 조회한다(`color-probe`). **10-bit ≠ HDR** 원칙을 지키며 누락은 unknown으로 보존하고 명시 assignment는 검출 사실과 분리한다. 카메라 Log(`S-Log`/`V-Log`/`D-Log`)는 SDR 태그여도 기술 LUT 선적용 여부를 육안 확인한다.
3. 정본 source SHA·assignment evidence·target을 결속한다. metadata 충돌/미확인 gamut을 표준 Rec709 PASS로 채우지 않는다.
3-1. **룩 지시가 있으면**(사용자 서술·승인 레퍼런스·`genre_look` 지정) 4단계 전에 [룩 브리프](references/look-brief-and-scope-reading.md) §1을 작성하고 모호어는 측정 항목으로 바꾼다. 히어로샷 1개를 먼저 ①·②·④까지 끝내 같은 문서 §2 순서(Waveform→Parade→Vectorscope→육안)로 대조한 뒤 `shot_match`로 전파한다. 지시가 없으면 건너뛰고 `룩 브리프 없음`을 반환에 적는다.
4. **5단계 표준 색 경로(순서 준수):** ① 입력 변환(HDR PQ/HLG → `postproduction.py finish` `op="tonemap_hdr"` [`hable`/`mobius`], `zscale`/`tonemap` 미지원 시 정직하게 차단) → ② 컷별 노출/화이트밸런스 보정 → ③ **`shot_match`**(히어로 컷 기준 분위수+BT.709 피부톤 보호 `17³ .cube` 기본, 평탄 차트는 `mean_std` 자동 폴백, DES-86) → ④ 공통 크리에이티브 룩(`op="color_balance"` 3-way Lift/Gamma/Gain 또는 `op="apply_lut"` tetrahedral) → ⑤ **`color_qa`**(인접 컷 평균 Lab `ΔE76 <= 8.0` · 클리핑 게이트, 로우키는 `GENRE_LOOKS` 예외). 복합 수동 그레이드가 추가로 필요한 경우에만 구체적 `needs_user_action`을 반환한다.
5. 최종 인접 컷/피부·의상/black·highlight/alpha edge·변환 순서를 실제 파일 QA(`op="contact_sheet"`) 및 2×2 진단 스코프(`op="color_scopes"`: 원본/RGB Parade Waveform/Vectorscope/Histogram PNG, DES-86)로 보낸다. identity/의미 결함을 색 보정으로 자동 수락하지 않는다.

## 반환
관측 tags/unknown, 별도 assigned evidence, 실제 수행 변환 또는 미지원 조치, target/current LOOK QA 근거. tag는 gamut/지각 인증이 아니다.
