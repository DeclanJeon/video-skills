# DES-42 — R-LONG-TO-SHORTS 계약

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
