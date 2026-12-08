# W12 — `video-skills` 전체 연결성·인계·게이트 순차 수리 설계 (2026-12-09)

- 상태: 승인 → 3-Wave 순차 수리 실행 (`W12-01` ~ `W12-18`)
- 진행률 추적 정본: [w12-repair-tracker.csv](../../plans/w12-repair-tracker.csv)

## 1. 목적 및 배경

2026-12-09 전수 심층 QA에서 단위 테스트는 통과하지만 **모듈 간 경계(연결부)**에서 실제로 단절·무음 오작동하는 결함 28건(CRITICAL 9 · HIGH 12 · MEDIUM 7)이 확인되었다. 본 설계는 이를 3개 Wave로 나누어 0% → 100%까지 순차 수리하고 상시 회귀 게이트(`qa/test_w12_repairs.py`, `post-acceptance` 52/52)로 잠근다.

## 2. 3-Wave 수리 아키텍처

### Wave 1 — 라우팅 · 게이트 · CLI 크래시 (`W12-01`~`W12-07`, 목표 38.9%)
1. **`W12-01`**: `previs_v2v/bundle.py` 및 `motion_kit/forced_captions.py` 직접 CLI 실행 시 `sys.path` 상대 import 크래시 해결.
2. **`W12-02`**: `rhythm-profile-map.yaml`에 실존 `taxonomy_v2` ID + `content_kind`/`device` 매핑 추가, `stage_bridge.py` `--genre` 9개 프로필 전원 허용, `drama_rhythm_lint.py` `DR03` 하드코딩 `7.0s` → `max(7.0, prof.long_threshold_s)` 보정.
3. **`W12-03`**: `stage_gate.py` `ROUTE_SKIPS` 및 `stage_bridge.build_plan`·`suggest_cards.py` `NOOP_ROUTES`에 `R-BRANDED-SHORTS-EDIT`, `R-LONG-TO-SHORTS`, `R-DUB-LOCALIZE` 직행 면제 추가.
4. **`W12-04`**: `folder-taxonomy.json`에 표준 단편 장르/포맷 인식 추가(76/138 카탈로그 항목 `new_bucket` 오차단 해소) 및 `project_home.py` `create_on_demand` `match`·중복 규칙 방지.
5. **`W12-05`**: `genre-aliases.yaml`에서 5대 화풍(`지브리`/`픽사`/`클레이메이션`/`픽셀아트`/`웹툰체`) → `visual_aesthetic.*` 브리지, 죽은 `genre-card` 2장(`format.emotional_essay`, `romance_concept.office_romance`) 복구, `genre_profile.py` `R-STILLS`/`R-WEBTOON-SHORTS`/`C06-09`/`EMPHASIS`/`ROUTE_CONTRACT`/`NATIVE_VERTICAL_ROUTES` 보강.
6. **`W12-06`**: `DES-42` / `DES-43` 설계 번호 충돌을 `DES-42-HOME` / `DES-43-MULTISHOT`으로 명시 분리.
7. **`W12-07`**: 누락 6개 route 프롬프트 카드 추가 + `prompt-guides/README.md` 정정.

### Wave 2 — Pre → Pro → Post 인계 정합 (`W12-08`~`W12-13`, 목표 72.2%)
8. **`W12-08`**: `cp2/ledger.py`가 `production` 네임스페이스 존재 시 쓰기를 거부해 무음 덮어쓰기 원천 차단.
9. **`W12-09`**: `credit_gate.py` 게이트별 리포트 파일 분리(`AP-VID` vs `AP-IMG`/`AP-AUD`) + `gmf.py`/`generation_manifest.py` `gate == "AP-VID"` 검증.
10. **`W12-10`**: `project_pre_to_pro.py` & `generation_manifest.py`에서 `still_motion`/`previs_v2v` 분리(`compile-state` 크래시 해소), `rglob("VPR*.md")`, `silent` 보존, 다중 컷 `MUS-*` 보존, `delivery_aspect`/`vertical_mode` 전파, 참조 SHA-256 검증.
11. **`W12-11`**: `stage_bridge` / `production_journal` / `stage_hook` 경로 통일(`qa/`·`02_qa/`, `08_post/`·`07_post/`, `08_final/`·`09_delivery/`), `*-P1.png` 스킵 제거, `advance()`에서 `stage_hook.py` 실연결(`DES-44`).
12. **`W12-12`**: `check_voice_consistency.py` `production-ledger.json` 연동 및 대사 컷 0건 측정 시 `UNVERIFIED` 반환, `revisions.py` `cut_audio_path` 동기화, `gmf.py` `duration_s`/`audio_path` 검증.
13. **`W12-13`**: `Handoff`/`Intake` 연속성(`clip_audio_paths`, `has_speech`, `delivery_aspect`, `vertical_mode`, `audio_path` 일치) + `scripts/project_pro_to_post.py` 패키저 신설.

### Wave 3 — 부서 스킬 · 카탈로그 · 후반 마감 (`W12-14`~`W12-18`, 목표 100.0%)
14. **`W12-14`**: 35개 부서 `SKILL.md`에 공용 실행·QA 스크립트(`director_bible.py`, `source_ingest.py`, `sfx_indexer.py`, `face_gate.py`, `voice_gate.py`, `credit_spend.py`, `project_pro_to_post.py`, `stage_bridge.py`) 연결 및 깨진 경로 수정.
15. **`W12-15`**: `genre-master-catalog.xlsx` C11(`R-LONG-TO-SHORTS`·`R-DUB-LOCALIZE`) 동기화 + `motion_kit/presets/` 누락 4종 YAML(`finance_biz`, `science_history`, `shorts_viral`, `news_explainer`) 추가 + `MG-18`/DES-30 문서 정정.
16. **`W12-16`**: `caption-direction/SKILL.md` 4개 서브스킬 링크 및 수량(62종) 동기화, `build_ass.py` `karaoke_highlight` 지원 및 `supported_renderers` 검증, `cli_work.py` `validate-job-session` 노출.
17. **`W12-17`**: `video-postproduction-skills` 전체 pytest JUnit XML + `current-test-scope.json` 스냅샷 정식 재생성(`check-acceptance` 52/52 PASS).
18. **`W12-18`**: `qa/test_w12_repairs.py` 추가, `qa/run_gates.py --quick` 17/17 + `post-acceptance` 52/52 달성, 커밋 및 Second Brain 기록.
