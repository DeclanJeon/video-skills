---
name: video-skills
description: "Use when video preproduction, production, postproduction, still-only assembly, combined or nonstop final-video work is requested, including 영상 제작, 기획, 각본, 콘티, 영상 프롬프트, 생성, 스틸 영상, 편집, 후반작업, 자막·음향·색보정, 제작 재개, or 최종 영상까지. Also use for video-related equipment requests; not standalone images, websites, or social publishing."
---
# Video skills — 영상 제작 오케스트레이터

요구사항을 읽고 요청한 종료점까지 실제 단계 지침·검사·도구로 이어 진행하는 공용 진입점이다. 이 디렉터리의 현재 부서 스킬과 실행 계약이 정본이다. 전역 등록본에 별도 복사한 절차나 과거 QA 기록의 패키지 상태로 현재 단계를 판단하지 않는다.

## 접수와 라우팅

기존 프로젝트·원장·입력과 사용자 종료점·승인 범위를 먼저 확인한다. 이미 답이 있는 질문과 단계별 “계속할까요?”는 반복하지 않는다. 단일 산출물은 필요한 부서만 읽고 요청하지 않은 프로젝트를 만들지 않는다.

| 요청 | 경로와 종료점 |
|---|---|
| 프리프로덕션만 | [감독](video-preproduction-skills/production-director/SKILL.md), 요청한 설계/프롬프트 종료점 |
| 이미지 포함 프리프로덕션 | 감독의 실제 기준 이미지·패널·PNG 시트·QA 계약까지. 프롬프트만으로 완료 처리하지 않음 |
| 프로덕션만 | [총괄](video-production-skills/production-supervisor/SKILL.md), 실제 승인 입력 검증부터. 누락은 G0 차단으로 보고 |
| 포스트프로덕션만 / 편집·후반 수정 | [포스트 진입점](video-postproduction-skills/SKILL.md) → 후반 총괄. 실제 production Handoff와 IntakeRequest 입력 검증부터, 누락은 정확한 수령 차단으로 보고 |
| 스틸 전용 영상 (영상 생성 모델 없음) | [인계 계약](references/phase-contract.md) → [포스트 연결 계약](references/postproduction-slot.md) → [포스트 진입점](video-postproduction-skills/SKILL.md) ([스틸 조립 계약](video-postproduction-skills/references/still-only-assembly.md)). `video-production` 생성 단계 건너뜀, 승인 스틸+오디오로 로컬 MP4 조립·QA까지 |
| 프리+프로덕션 | 감독 → [인계 계약](references/phase-contract.md) → 총괄, 요청 범위 내 연속 실행 |
| 최종 영상까지/논스톱 | 프리 → 프로 → [포스트 진입점](video-postproduction-skills/SKILL.md), [포스트 연결 계약](references/postproduction-slot.md)에 따라 현재 QA·로컬 납품까지 |
| 기존 작업 재개/수정 | 실제 원장의 마지막 유효 판정부터, 영향받는 단계만 재검수. 승인된 현재 입력·산출물은 재사용 |

종합 영상 제작이고 종료점이 따로 없으면 최종 영상 납품을 목표로 해석한다. “논스톱”만으로 텍스트 전용/프리만 같은 명시 종료점을 확장하지 않는다. 포스트만 요청한 경우 프리/프로를 처음부터 다시 수행하지 않는다. 현재 포스트가 요구하는 입력이 없으면 임의 Handoff나 승인 상태를 만들지 않고 누락 항목과 준비할 단계를 보고한다.

스틸 전용 영상(`still-only`) 경로는 `video-production` 영상 생성 모델을 건너뛰고 승인된 스틸+오디오만으로 로컬 MP4를 조립한다(외부 참조: `storytelling-with-still-images`). 9:16 정지 일러스트 사연 쇼츠 요청에는 선택형 `webtoon-shorts` 프로필 경계(`community-shorts-stills-pipeline`)를 적용하며, 승인 없는 외부 생성(TTS·이미지·LLM)과 자동 업로드·게시·외부 미러링은 금지한다.

## 단계 경계 — 배정할 때 함께 전달

실행 전 [단계·인계 계약](references/phase-contract.md)을 읽는다. 이 오케스트레이터의 배정 범위가 기존 부서의 넓은 라우팅 설명보다 우선한다.
- 감독: 프리프로덕션 설계·에셋·보드·프롬프트·QA4까지.
- 프로 총괄: 실제 영상 생성·테이크/연속성 검수·프로덕션 상태·G5 인계.
- 후반 총괄: 실제 포스트 수령·편집/모션/컬러/음향/자막·피니싱·현재 QA·로컬 납품.

기존 entry의 자동 호출 금지 플래그는 보존한다. 상위 요청에 배정된 파일을 부서 지침으로 명시적으로 읽고, 상대 경로는 **그 파일의 디렉터리**에서 해석한다. 파일을 읽는 것은 별도 에이전트 실행 권한이 아니다. 위임은 현재 하네스와 사용자 권한이 허용할 때만 하며, inline 검수를 독립 검수라 부르지 않는다.

별도 오디오 경로의 QA4 전 필수 음성 생성은 인계 계약의 선행 오디오 작업으로 배정하고 실측 결과를 프리에 반환한다. 감독 문서의 자체 영상 생성/P7 경로를 자동으로 이어 쓰지 않는다. 각 단계의 안전·권리·승인·QA 규칙은 그대로 적용한다.

기존 공급자 장비는 현재 콜시트의 범위·핀·승인으로 수행하고 결과를 해당 단계 총괄에게 반환한다. 장비 내부의 `creative-production` 재호출 문구는 이 배정에서 사용하지 않는다. 실제 모델/schema 확인과 전송·비용·권리 게이트를 유지한다.

## 연속 진행·재개

요청 범위 안에서 유효한 인계가 되면 다음 단계로 진행한다. 실행 순서는 **요구사항/종료점 확인 → 현재 입력·핀 검증 → 해당 단계 실행 → 실제 QA/인계 확인 → 다음 요청 단계**다. 단계 지침을 읽었다는 사실을 실행 완료로 세지 않는다.

최초 실행부터 프리 원장과 프로 원장을 분리한다. combined 원장에 legacy writer를 쓰지 않는다. 포스트는 후반 총괄이 기존 프로젝트 JSON의 postproduction namespace만 단일 writer로 기록하고 production/foreign 데이터를 보존한다. 원장·불변 snapshot 경계는 포스트 연결 계약을 따른다. 원격/native unknown 작업은 실제 이력·프로세스·파일 대조 전 재제출하지 않는다.

논스톱은 승인된 실행의 연속이지 무제한 과금·전송·설치·게시 권한이 아니다. 이미 유효한 승인은 재사용한다. 미승인 외부 영향·신규 설치 또는 필수 도구/입력 부족에만 필요한 결정을 묻고, 차단 근거와 정확한 재개점을 남긴다. 포스트 프로그램은 기존 설치를 점검·재사용하고 신규 설치는 정확한 계획에 대한 실제 사용자 명시 동의 후에만 수행한다.

## 완료 계약

기존 작품 상태/원장에 요청 종료점, 실제 단계, 산출물/핀, 검수 근거, 차단 사유, 다음 실행을 기록한다. 병렬 원장을 새로 만들지 않는다.

- `sources_ready`: 소스 준비 상태, G5나 최종 영상 완료가 아님.
- `g5_blocked` / `handed_off`: 실제 수령·권리·전체 흐름 검수에 따른 프로덕션 인계 상태. post intake 수령 검증과는 구분.
- `master_delivered`: 포스트의 실제 출력·필수 전구간 시청/청취·현재 QA·필수 납품물과 로컬 bundle 검증이 충족된 오케스트레이터 완료 판정. 포스트 JSON에 이 이름의 상태를 임의로 추가하지 않음.

요청 종료점까지 증거가 충족된 경우에만 완료라 한다. 실제 entry/도구/입력/수령/QA가 부족하면 해당 단계의 차단으로 보고하고 최종 영상 목표를 유지한다. 포스트 파일이 존재한다는 사실만으로 G5·수령·렌더·납품을 통과시키지 않는다. 소스·러프 연결본·synthetic fixture를 실제 작품 최종 납품으로 대체하지 않는다.
