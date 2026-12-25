# QAR-1 보정·역류 루프 (DES-97 §6 · DES-04 §6)

업로드 후 실제 성과(유지율 이탈 초, 베스트/비판 댓글, 완주율)가 들어오면, `QAR-1.cal` 메모를 넘어 다음 작품의 **클리셰 가드(`references/cliche-guard.yaml`)**와 **톤 카드(`tone-cards/`)**에 역반영하는 경량 절차다.

## 절차 (3단계)

1. **`QAR-1.cal` 작성 (프로젝트 `qa/QAR-1.cal.md`):**
   - 예측 vs 실제 이탈 지점 표(초/씬 ID, `QAR-1` 패널 예측, 실제 이탈, 원인 추정).
   - 댓글 신호: 인용·극찬된 대사 1~3줄(`kept_voice`)과 어색·오글거림 지적 대사(`cringe_hit`).
2. **규칙 승격 제안 (사람 승인 전 자동 수정 금지):**
   - `cringe_hit`가 같은 장르에서 2회 이상 반복되면 `references/cliche-guard.yaml`의 신규 항목 또는 `genre_overrides` 후보로 제안한다.
   - `kept_voice`의 호흡 패턴이 반복 입증되면 `tone-cards/`의 리듬 샘플(원작 대사 복제 금지, 패턴만 자체 작성) 후보로 제안한다.
3. **버전 기록:** 승인된 반영만 `cliche-guard.yaml`·`tone-cards/`에 추가하고 `story-writer` 변경 내역과 함께 커밋한다.
   - 조회수·유지율 수치를 “흥행 예측 점수”로 쓰지 않고, **관찰된 이탈·언어 반응**만 근거로 남긴다.
