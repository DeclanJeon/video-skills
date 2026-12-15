---
name: costume-designer
description: "Crew skill; production-director assigns at P2, or user asks for costume, hair or makeup design: wardrobe states per character and scene."
disable-model-invocation: true
---
# costume-designer

## 역할

의상·헤어·분장 상태.

## 입력

SCR, CHR, WLD 팔레트.

콜시트에 `DIR-<부서>@<버전>` 핀이 있으면 그 지시 묶음(`DIR/<부서>.json`)을 함께 읽는다. `must`·`never`는 따르고 `should`는 근거를 두고 따른다. 설계: [DES-20](../docs/design/20-genre-direction-rag.md).

## 절차

1. 인물×씬에서 의상 변화 지점을 정한다.
2. 상태별 WRD ID를 배정하고 `## prompt`에 소재·색·핏·헤어·분장·소지 상태를 고정 문장으로 쓴다. 이 문장은 프롬프트 B3에 그대로 들어가므로 내부 ID·문서 참조를 쓰지 않는다(사용 씬·인물 핀은 `## 씬 상태`에 쓴다, `index_lint`의 `IX17`).
3. 상태가 바뀌는 원인과 이전/다음 씬을 모두 연결한다.
4. 컷에 `makeup_rule`이 있으면 [분장·헤어 연속성 매트릭스](references/makeup-continuity-matrix.csv)의 `skin_texture`·`sweat_tears`·`fatigue_signs`·`hair_state`·`continuity_in/out`을 확인해 WRD의 헤어·분장 상태와 상태 스냅샷을 맞춘다. 땀량·눈물 경로·상처 위치·헤어 무너짐은 시간 순서로 누적하고, 이유 없는 리셋은 조연출에 반환한다.


**연출 계획 소비(DES-66):** 콜시트에 `DPLAN` 핀이 있으면 `02_bible/DIRECTING_PLAN.json`(`DPLAN@v1`)의 `dept_packets.costume-designer`와 `beats`를 함께 읽어 이 부서 판단의 기준으로 삼는다. 계획이 없으면 기존 `GPR`/`DIR` 경로를 그대로 따르며, 계획과 현장 판단이 충돌하면 임의로 고치지 말고 `override_reason` 또는 감독 판정(`RUL`)을 남긴다.

### 연출 판단 체크리스트 (DES-67 §2.4)

- 캐릭터별 의상 대비색 1쌍을 고정했는가? → DES-58, DES-66 `color_light_notes`
- 장면 간 의상 연속성과 분장 연속성을 지켰는가? → `costume-designer/references/makeup-continuity-matrix.csv`, DES-58
- 접촉 장면의 소매/장갑 처리를 설계했는가? → DES-66 `beats`, DES-58

## 산출물

양식: [WRD](assets/WRD-template.md).

WRD 상태 문서와 인물×씬 매트릭스. [부서와 산출물 정본](../docs/design/02-crew-roster.md)와 [인덱스 정본](../docs/design/03-artifact-index.md)의 ID를 사용한다.

## 다른 부서와의 경계

인물 신원은 CHR 정본을 따른다.

## 자체 점검

임의 의상·헤어 바뀜, 장르/시대 불일치, 미배정 씬을 확인한다.

DIR의 `must`·`never`를 모두 지켰는가? 지키지 못한 것은 납품 `genre_conformance.deviated`에 id와 사유를 적었는가?

## 납품

[납품 패킷](../production-director/assets/DLV-template.yaml)으로 입력 핀, 산출물, 점검, 미확인 사항을 감독에게 반환한다. 원장을 직접 쓰지 않는다.

의상 시트와 장소 배경 시트의 명도 대비는 `python3 scripts/palette_check.py contrast --costume <시트> --background <시트>`로 볼 수 있다(ΔL*·ΔE00, 임계 `MIN_DELTA_L=20`은 출발값, `CB01`은 경고). 시트 전체 평균이므로 인물 분리 마스크 없이 "묻힐 위험"만 알린다.
