# DES-42 — R-LONG-TO-SHORTS 계약

- 상태: `active`

## 목적

사용자 권리가 확인된 기존 롱폼(강의·인터뷰·팟캐스트·세미나)에서 복수의 쇼츠 후보를 분석·제안하고, 사람이 승인한 클립 계획만 렌더링한다.

## 진입 조건

- 실재 비디오 파일 또는 명확한 기존 소스가 있다.
- 사용자가 롱폼/원본/강의/인터뷰/팟캐스트에서 여러 쇼츠, 하이라이트, 클리핑을 요청한다.
- 브랜드 레퍼런스 스타일 재편집이 명시되면 `R-BRANDED-SHORTS-EDIT`가 우선한다.
- 자막만 요청하면 `R-CAPTION-ONLY`가 우선한다.

## 필수 산출물

```text
analysis/transcript.words.json
analysis/scenes.json
analysis/silence_proposals.json
analysis/highlight_proposals.json
approval/clip_plan.approved.json
```

## 실행 원칙

1. 침묵·장면·하이라이트는 proposal이며 자동 삭제 또는 자동 채택이 아니다.
2. 렌더 가능한 `clip_plan`은 `approved_by`, `approved_at`과 각 클립의 `approval_state: approved`를 가져야 한다.
3. 채택/기각 사유는 ledger에 남긴다.
4. proxy preview와 full-range QA를 통과하기 전 final render로 진행하지 않는다.

## 비범위

- 권리가 없는 타인 영상의 자동 수집·재배포
- 무인 자동 삭제형 auto-editing
- 최종 립싱크 보정 없이 더빙 품질을 보장하는 것

## 승인 기록

| 날짜 | 전이 | 승인자 | 근거 | 비고 |
|---|---|---|---|---|
| 2026-12-07 | (신규) → `draft` | legacy(소급) | 최초 작성 커밋 5b06d50 | DES-75 §2.4 소급 기록 |
| 2026-12-07 | `draft` → `review` | legacy(소급) | 설계·구현 정합 확인 | DES-75 §2.4 소급 기록 |
| 2026-12-19 | `review` → `approved` | user | 사용자 지시 "남은 작업들을 전부 진행하자"(2026-12-19, 기존 구현 문서 상태·승인 기록 소급 정비) | DES-75 §2.4 소급 |
| 2026-12-07 | `approved` → `active` | legacy(근거 커밋) | 구현 커밋 5b06d50 및 회귀 테스트 확인 | DES-75 §2.4 소급 기록 |
