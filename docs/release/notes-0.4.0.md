# video-skills 0.4.0

2026-12-16. 세 패키지(`video-preproduction-skills`, `video-production-skills`, `video-postproduction-skills`) 버전을 0.4.0으로 함께 올렸다.

> **먼저 읽을 한계.** 이 릴리스의 애니매틱 검수는 **무음 가편집본**이다(프리 단계는 음성을 섞지 않는다). 판정은 검수자의 해시 결속 선언이며(프레임·영상 해시와 `opened_frames` 목록을 요구하지만, 코드가 사람의 실제 시청을 증명하지는 못한다). 검증은 `qa/run_gates.py --quick` 17/17과 신규 테스트 기준이고, `--full` 게이트와 실제 콘텐츠 프로젝트의 가편집본 렌더는 이번 릴리스에서 실행하지 않았다.

## 추가

### DES-64 — 애니매틱(가편집본) 검수 게이트 `ANIM` / `QA-A`
- `PRE_STAGES`를 `… P5B_VOICE → ANIM → QA-A → P6 → QA4`로 확장. 프리 마감에 보드(`04_board/index.csv`)와 패널로 **버전별 무음 가편집본**(`06_animatic/vNN/animatic.mp4`)을 렌더하고, 컷별 렌더 프레임을 4축(`story_flow`, `rhythm`, `emotion_fit`, `legibility`)으로 검수해 전 컷 PASS가 확정된 뒤에만 프로덕션으로 넘어간다. `pre_complete`·`project_pre_to_pro`·`ledger`가 미통과 시 자동 차단한다.
- **`scripts/animatic_review.py`**: `build`(누적 `round(t*fps)` 프레임 양자화, `build_key` 멱등 재사용, 입력·렌더 해시 핀) → `pack`(컷 미드포인트 프레임 PTS 각인 + 검수 시트 PNG/JSON + 리뷰 템플릿, 바뀐 컷만 `pending`·동일 컷은 `carried_from_round` 승계) → `record`(4축 판정·증거 해시·`silent_narrative_watched` 검증, `review.json`/`reviews/review-rN.json`/`qa/QAR-A-rN.md` 원자적 기록) → `verify`(0 pass / 1 fail·stale / 3 unverified).
- **`scripts/cp2/animatic_gate.py`**: CLI와 `stage_gate`가 공유하는 순수 판정기. 입력(헤더·패널·서사 문서 핀·CAM 문서·시트 셀)·pack 산출물·증거 해시를 현재 파일과 대조하고, `QA-A`는 `QAR-A` 머리의 `build_sha256`/`review_sha256`을 현재 빌드·리뷰와 교차 검증한다(`REVISE`+`round>=2`+`residual_risk` 오독 방지).
- **경로·면제**: `R-ANIMATIC`은 `P5B_VOICE`·`P6`·`QA4`를 건너뛰되 `ANIM`·`QA-A`는 필수. `R-STILLS`·`R-WEBTOON-SHORTS`도 필수. `ANIM`은 감독 `RUL`, `QA-A`는 사용자 승인 `RUL`로만 면제.
- **부가**: `cp2/ids.py` QAR 문법 `QAR-A`, lint 코드 `AM01`–`AM07` 등록, `build_animatic.make_motion_filter(..., fps=)` 하위호환 인자, `stage_bridge` `ANIM`/`QA-A` 스펙·`next_stage` 갱신·`--plan` revise 컷 정지 사유.

### 문서
- 신규 계약 `video-preproduction-skills/docs/design/64-animatic-review-gate-contract.md` (`active`), 설계 문서 `docs/superpowers/specs/2026-12-16-animatic-review-gate-design.md`, 작업지시서 `docs/plans/2026-12-16-animatic-review-gate-work-order.md`(10/10), 구현 계획.
- `SKILL.md`, `references/phase-contract.md`, DES-01/03/15/36, `production-director`·`production-qa`·`film-editor`·`storyboard-artist` SKILL, README 갱신.

## 수정
- 기존 `05_panels`/`SHT` 셀 해석·CAM 핀 모션 해석을 `ANIM` 빌드에서 명시(수식어 → CAM 문서 → 정적, 미해석은 advisory).
- `qa/pre_fixtures.py`가 ffmpeg 없이 해시 일관 합성 `ANIM`/`QA-A` 산출물을 만들도록 확장.

## 검증 (2026-12-16)
| 항목 | 결과 |
|---|---|
| `python3 qa/run_gates.py --quick` | **17/17 PASS** |
| 프리프로덕션 pytest | 1462 passed, 23 subtests |
| 루트 pytest | 880 passed |
| 프로덕션 pytest | 259 passed, 1 skipped |
| 타입 검사 | basedpyright production·postproduction 0 errors |
| 신규 테스트 | `video-preproduction-skills/tests/test_animatic_review.py` 10건 + `qa/test_stage_gate.py`/`test_stage_bridge.py` ANIM/QA-A 케이스 |
| 스킬·패키지 검사 | check-skills OK, check-package ×2 OK, md-links 0 broken |

## 알려진 한계
- 무음 가편집본이라 대사 호흡·음성 타이밍은 프리에서 검수하지 않는다(소리 프리뷰는 포스트 `render_sequence.py`, `quality: unverified`).
- 컷 리듬·감정 판정은 사람 검수 선언이며 기계 린트는 advisory다.
- 진행 중인 기존 프로젝트는 `ANIM`/`QA-A` 산출물이 없어 `RUL-nn` waiver 또는 빌드·검수가 필요하다.
- `--full` 게이트, 실제 콘텐츠 프로젝트에서의 ffmpeg 렌더(장편 성능 포함)는 미실행.
