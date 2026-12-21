# DES-89 영화·애니 리뷰 모드(`R-REVIEW`) 인수 검증 보고서

- 작성일: 2026-12-21
- 대상 설계: [DES-89](../../video-preproduction-skills/docs/design/89-video-review-mode-research-and-route-design.md)
- 근거 코퍼스: [영화·애니 리뷰 34개 레퍼런스 실측 코퍼스](../../video-preproduction-skills/docs/research/2026-12-21-movie-anime-review-30refs-corpus.md)

## 1. 구현 범위

- **라우팅·택소노미·오케스트레이션 (Wave 1)**:
  - `concept-taxonomy.ext.yaml`, `genre-aliases.yaml`: `content_kind.movie_review`, `content_kind.anime_review` 신설(기존 `movie_recap` 644문장 카드 회귀 보존).
  - `genre_profile.py`: `R-REVIEW` 라우팅 및 서브모드(`review_summary`/`review_critique`/`review_shorts`) 자동 분기, 애니메이션 리뷰 시 AI 2D/3D 모호성 질문 억제.
  - `route-registry.json`, `folder-taxonomy.json`(`28_리뷰-해설`), `stage_gate.py`, `suggest_cards.py`, `look_frames.py`, `genre_crosswalk.py`, `vertical-layout-vocabulary.yaml`, `stage_bridge.py`(`00_review/review-intake-v1.json`), `SKILL.md`, `prompt-guides/cards/video-review.md`, `qa/test_orchestrator_connectivity.py`.
- **스키마·자막 프로필·공정이용 안전 게이트 (Wave 2)**:
  - `references/schemas/review-edl-v1.schema.json`.
  - `references/review-caption-profiles/`: `longform-ko-review-hud.json`, `longform-ko-review-dual.json`, `shorts-ko-review-impact.json` (`video-postproduction-skills/` 기존 33개 프로필 스냅샷 무수정 유지).
  - `scripts/review_fairuse_lint.py`: `RFU01`–`RFU10` 결정론적 검증기(`licensed` + 해시 증빙 시 선택적 완화, `RFU03`/`RFU10` 상시 차단).
- **리뷰 모드 실행 엔진 (Wave 3)**:
  - `scripts/review_mode.py`: `intake` → `script-lint` → `align`(`speech_align` 연동, `VOICE_LOCKED`) → `match-beats`(비선형 재배치 + 인터컷 자동 주입 + `DX_QUOTE` 창) → `approve` → `fairuse-lint` → `render`(1080p·`-14/-16 LUFS`·`-1.0 dBTP`·`-12 dB` 덕킹·3계층 ASS·`contact_sheet.png`·CMX 3600 EDL/OTIO·`NSV01`–`04` 비무음 검증) → `package`(`packaging-pack-v1.json`, `PACKAGING.md`, `thumbnail_preview.jpg`).

## 2. 검증 결과

- `pytest tests/test_des89_review_mode.py`: **`7 passed in 27.30s`** (라우팅·버킷·`stage_bridge`·자막 프로필 3종·`RFU01`–`RFU10` 차단/완화·실제 FFmpeg 1920×1080 `review_critique` & 1080×1920 `review_shorts` E2E 통과, 미승인 렌더 fail-closed 차단 포함).
- `prompt-guides/verify.py -q --variants`: **`644문장 검사, 실패 0`** (`dev 실패 0, holdout 경고 0`).
- `qa/test_route_registry.py`, `qa/test_orchestrator_connectivity.py`, `video-preproduction-skills/tests/test_genre_profile.py`: 전체 통과.
- `video-postproduction-skills/` 스냅샷 보호: **무수정 유지** (`post-acceptance` `OK`, `caption-pytest` 33개 프로필 불변).
- `qa/test_lint_code_registry.py`: **`12 passed`** (`RSL00`–`RSL05` 정식 등록, `lint_code_registry.py check` `OK: 0 error(s)`).
- 전체 `qa/run_gates.py --full`: **18/20 PASS** (`pre-pytest` 1,876 · `prod-pytest` 277 · `basedpyright-prod` 0 · `basedpyright-post` 0 · `genre-kb-pytest` 46 · `routing-contract` PASS · `caption-standalone` 10/10 · `check-skills` OK · `check-package-prod/post` OK · `prompt-cards` 644/644 · `source-registry` 0 · `render-evidence` current · `catalog-sync` OK · `gdk-build` OK · `caption-pytest` 293 · `post-pytest` 692 · `post-acceptance` OK).
  - 최초 실패 2건 원인 분리:
    1. `qa/test_lint_code_registry.py` (`RSL00`–`RSL05` 미등록) → **`references/lint-code-registry.csv` 등록 완료 후 12/12 PASS**.
    2. `md-links` 2건 및 `test_design_doc_status_check` 2건 → 본 작업 외 병행 미추적 파일(`90-action-frame-pack-and-microcut-choreography.md`, `DES-90`)에서 발생했으며 타 작업 침범 방지를 위해 미수정 유지. `DES-89` 관련 링크 깨짐·`DD` 오류는 **0건**.

## 3. 한계 및 유의사항

- `RFU01`–`RFU10` 통과는 Content ID 오탐 및 수익화 제한 리스크를 구조적으로 낮추기 위한 편집 안전장치이며 **법적 면책이나 Content ID 완전 무력화를 보장하지 않는다**.
- 한국어 `<= 90s` 자막 제공 리뷰 쇼츠(`#shorts`)는 익명 검색 미확보로 기존 쇼츠 계약(`DES-30`) 및 요약 채널 실측(`ASL 1.7~2.3s`) 기반 추론(`[INF]`) 수치를 사용했다.
