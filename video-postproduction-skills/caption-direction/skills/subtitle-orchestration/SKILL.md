---
name: subtitle-orchestration
description: Use when creating or revising coordinated video captions, selecting suitable subtitle specialist skills, or continuing a caption-direction session.
disable-model-invocation: true
---

# 자막 오케스트레이션

하나의 세션과 하나의 DirectionPlan을 소유한다. 에이전트가 의미를 판단하고, 제어기가 근거·선행조건·선택 스킬·승인·수정 횟수를 검증한다. Python CLI가 영상을 이해하거나 LLM을 자체 호출한다고 주장하지 않는다.

[실행 명령과 결과 계약](../../references/orchestration-session.md)을 읽고 다음 순서로 수행한다.

## 1. 시작·분석

영상과 요청 종류를 확인하고 세션을 시작한다. `next_action`이 지시하는 분석 스킬을 **먼저 읽고 실행**한다. `prepare`로 실제 수치/프레임을 추출하고 프레임 이미지를 직접 확인한다. AnalysisPacket에 관찰·추론·unknown, 프레임 참조, 표본 한계를 기록한 후 `advance`한다.

**완료:** 분석 패킷이 현재 원본 해시·실제 프레임·측정치와 함께 제어기에 수락되어 다음 행동이 `decision`이다. 지침 읽기만으로 완료하지 않는다.

## 2. 연출 판단·조건부 선택

분석을 바탕으로 3축 라이브러리([템플릿·모션 라이브러리](../../references/템플릿_모션_라이브러리.md), [실측 스타일 카탈로그](../../references/스타일_실측카탈로그.md), `caption_design.selector.select_kit()`)에서 프레임 템플릿(`templates/*.json`), 실측 자막 프로필(`profiles/*.json`), 모션 프리셋(`motions/*.json`)을 고르고, 문구·의미구·시간 근거·역할·배치 후보·명시적 레시피·전역 스타일과 선택 이유를 DirectionDecision에 기록한다. `auto`에 판단을 미루지 않는다. 데이터 그래픽은 근거 파일과 실제 typed payload가 있을 때만 선택한다.

음성 없는 영상에 문구가 없으면 발화 전사를 만들지 않는다. 사용자에게 문구/별도 음성/편집용 문안 제안 허가 중 필요한 정보를 묻고 그 지점에서 기다린다. 화면 문구 번역도 음성 전사로 표시하지 않는다.

**완료:** 판단이 수락되고 `required_skills`와 첫 `specialist` 행동이 반환된다. 짧고 복잡한 장면에는 hold도 정식 선택이다.

## 3. 선택된 전문 스킬 실행

`next_action.instruction`에 나온 지침만 읽고 실행한다. 타이포·색 검토는 자막의 공통 필수이며, 모션/그래픽은 선택 조건이 있을 때만 실행한다. 각 결과를 현재 `working_request` 해시에 바인딩한 SpecialistResult로 제출한다. 제안은 담당 필드만 변경하며 문구/시간/데이터를 몰래 바꾸지 않는다. 새 연출 의도나 선택 스킬이 필요하면 판단을 수정하고 하위 결과를 다시 만든다.

**완료:** 선택된 결과들이 순서대로 수락되고 다음 행동이 `plan`이다. 모든 owner 선로딩이나 체크박스만 채우기를 실행으로 취급하지 않는다.

## 4. 통합·승인·적용

`advance`가 실제 design/check를 실행해 단일 계획과 해시를 낸다. 문구/시간/연출과 표본 한계를 사용자에게 보여준다. 사람이 현재 해시를 승인하면 그 실제 승인 기록 파일을 `approve`에 전달한다. `render`는 실제 렌더, 원본 음성 복사, strict decode/프레임 범위/오디오 해시 검사를 수행한다.

**완료:** 최종 MP4·export receipt가 생성되고 다음 행동이 `qa`이다. 승인 전에는 출력하지 않는다.

## 5. 검수·수정

QA 행동에서 [subtitle-visual-qa](../subtitle-visual-qa/SKILL.md)를 읽고 실제 대표 프레임/모션 구간을 검사한다. 오류는 layout/contrast/timing/source/content로 분류해 제출한다. 제어기가 담당 단계로 돌아가며, 새 계획은 반드시 새 해시 승인으로 돌아간다. 최대 2회 수정 제안 뒤에도 해결되지 않으면 중단하고 이유를 보고한다.

**완료:** 기술 QA와 실제 수행한 시각/재생/청취/플랫폼/권리 상태를 분리해 남긴다. `complete`는 파이프라인 상태이지 모든 지각·권리 항목의 PASS가 아니다. 부족한 항목은 NOT_RUN으로 전달한다.
