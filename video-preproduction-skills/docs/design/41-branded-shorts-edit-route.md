# DES-41 — 브랜디드 쇼츠 재편집 route 계약

- 상태: `active` (원 표기: implemented(라우팅 계약))
- 날짜: 2026-12-06
- 설계 정본: `../../../../docs/superpowers/specs/2026-12-06-branded-shorts-edit-design.md`
- 실행 정본: `../../../video-postproduction-skills/references/branded-shorts-edit.md`

`R-BRANDED-SHORTS-EDIT`는 사용자가 이미 가진 영상 파일(토킹헤드·인터뷰·강의·팟캐스트 등)을 브랜드/레퍼런스 편집 문법의 쇼츠로 재편집하는 요청이다. 신규 AI 생성 제작, 외부 소스 짜집기, 완성 영상 자막 단독 작업과 구분한다.

## 판정

실제 영상 파일 확장자(`mp4|mov|mkv|webm`)와 브랜딩/브랜디드/브랜드 스타일/레퍼런스 스타일 단서, 쇼츠 단서, 편집·재편집·변환·제작 단서가 함께 있을 때 결정적으로 판정한다. 자막 요청이 동시에 있어도 재편집 의도가 있으면 `R-CAPTION-ONLY`보다 우선한다. 파일이 없는 “브랜디드 쇼츠 만들어줘”는 이 경로가 아니다.

## 실행 경계

- 프리프로덕션 신규 생성 프로젝트를 만들지 않는다.
- 가짜 production Handoff를 만들지 않는다.
- 포스트프로덕션의 브랜디드 쇼츠 재편집 참조를 따라 실제 파일·권리·플랫폼·스타일 지시를 수령한다.
- 스타일 부품은 사람/감독이 큐레이션하고 `style_lock`으로 동결한다.
- 고해상도 렌더 전 저해상도 프록시 반복을 거치고, 프록시 통과가 PG4/PG6를 대체하지 않는다.

## W13 크리에이터 편집 게이트

`style_lock` 동결 이후에는 [creator-editing-playbook](../../../references/creator-editing-playbook.md)을 따라 `pipeline/roughcut-plan.json`과 `pipeline/storyboard-plan.json`을 사람이 승인한 뒤에만 프록시 렌더한다. 마스터 렌더 전에는 `pipeline/sound-curation.json` 승인과 `pipeline/hardware-report.json`이 필요하다. 이 게이트는 실행 CLI가 차단하며, 기존 `style_lock`/프록시/스타일 회귀 게이트를 대체하지 않는다.

## 승인 기록

| 날짜 | 전이 | 승인자 | 근거 | 비고 |
|---|---|---|---|---|
| 2026-12-06 | (신규) → `draft` | legacy(소급) | 최초 작성 커밋 2fa041d | DES-75 §2.4 소급 기록 |
| 2026-12-09 | `draft` → `review` | legacy(소급) | 설계·구현 정합 확인 | DES-75 §2.4 소급 기록 |
| 2026-12-19 | `review` → `approved` | user | 사용자 지시 "남은 작업들을 전부 진행하자"(2026-12-19, 기존 구현 문서 상태·승인 기록 소급 정비) | DES-75 §2.4 소급 |
| 2026-12-09 | `approved` → `active` | legacy(근거 커밋) | 구현 커밋 06d63d9 및 회귀 테스트 확인 | DES-75 §2.4 소급 기록 |
