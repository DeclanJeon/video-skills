# W14 심층 E2E 연결성·인계·라우팅·자막 수리 설계서

**기준 커밋:** `06d63d9` (W12 `cca6ec9` 이후 후속 정밀 QA 감사 결과 기반)
**목표:** W12에서 단위 게이트를 통과했으나 실전 E2E 추적에서 드러난 **CRITICAL 8건 · HIGH 13건 · MEDIUM/LOW 16건**을 Wave 1~3 순차 배치(`W14-01`~`W14-14`)로 100% 수리한다.

## Wave 1 — 장르 · 라우팅 · 폴더 분류 · 리듬 (`W14-01`~`W14-04`, 목표 28.6%)
1. **`W14-01` (`genre-aliases.yaml` + `genre_profile.py`)**: `anim_style`·`genre` 스팬 마스킹에 가려진 `visual_aesthetic` 5종(13개 별칭) 및 `story_nature.{legal,medical}_drama`를 `implies:`로 연결하고, `genre_profile.py`에서 `code_motion` > `caption_only_probable`, `R-DUB-LOCALIZE`·`R-LONG-TO-SHORTS` 트리거 보강, `R-HYBRID` `ROUTE_CONTRACT`(`DES-16`) 추가, `EMPHASIS`/`NATIVE_VERTICAL_ROUTES` 보완.
2. **`W14-02` (`rhythm-profile-map.yaml` + `stage_bridge.py` + `drama_rhythm_lint.py`)**: 47개 미존재/축 오류 ID를 `taxonomy_v2.load()` 실존 ID 및 정확한 축(`formats`/`subgenres`/`visual_aesthetics`/`content_kinds`/`devices`)으로 전수 교정, `stage_bridge.py` 미존재 ID 10개 교정, `drama_rhythm_lint.py` 컷 길이 출력 라벨 파라미터화.
3. **`W14-03` (`folder-taxonomy.json` + `project_home.py`)**: `45_애니-웹툰` 버킷 정식 등록 및 `generic_signals` 전수 보강으로 카탈로그 139개 중 `new_bucket` **0건**(138 `create` + 1 `no_project` `R-CAPTION-ONLY`) 달성.
4. **`W14-04` (`MG-37` + `DES-30` + `SKILL.md` + `DES-42`/`43` + `C11-04`)**: `MG-37` 프리셋 교정, `DES-30` 61종/7프리셋 반영, `SKILL.md:32` `139소분류`, `C11-04` 정본 `R-LIVE` 정리 및 `catalog_sync.py`, 잔여 `DES-42`/`DES-43` 및 `DES-25..27` H1 번호 정정.

## Wave 2 — Pre → Pro → Post E2E 인계 · 원장 · 음성 · 브리지 (`W14-05`~`W14-09`, 목표 64.3%)
5. **`W14-05` (`stage_bridge.py` + `production_journal.py`)**: `GEN` `production.py init` 입력을 `production-state-v1.json`으로 교정(이미 `production-ledger.json` 존재 시 재초기화 생략), `P7`에 `postproduction.py intake` 추가, `advance()` 직행 경로 분기 + 실행 후 `stage_gate.evaluate()` 재평가로 `advanced`/`_run_stage_hook_nonblocking` 실동작, `07_takes/hybrid_stills/` `QA5` 오판 차단, `production_journal.py` `08_post/` + 영문 `Verdict:` 지원.
6. **`W14-06` (`project_pre_to_pro.py` + `generation_manifest.py` + `upstream.py` + `cp2/ledger.py` + `cp2/credit_gate.py`)**: `still_motion` 제외를 루프 상단으로 이동(대사/큐 오염 차단), `input_hashes` 실제 `07_takes/hybrid_stills/`·`04_board/previs/` 경로 해싱, `upstream.py` `silent` 샷 보이스 참조 제외, `cp2/ledger.py` `postproduction`/`history` 등 비-`production` 키 보존, `credit_gate.py` `AP-AUD` 오디오 큐 집계 분리.
7. **`W14-07` (`check_voice_consistency.py` + `revisions.py` + `contracts.py` + `gmf.py`)**: `_ledger_take_map()`을 실제 `State.selections` + `batch.clips` 스키마로 수정 및 보드 `gen` 컬럼/`utf-8-sig` BOM/부분 누락 `UNVERIFIED` 보완, `transition_audio_path` `clip_for` 검증 + `separate -> native` 대칭 처리, `ready_clips()` `REJECTED` 재시도 데드락 해제, `gmf.enforce_prepare` `state.audio_history` 허용 및 손상 JSON fail-closed 처리.
8. **`W14-08` (`project_pro_to_post.py` + `production/cli.py` + `Handoff`/`IntakeRequest` + 스키마 4종)**: 모든 `Pin`에 `version` 추가, `models.py`와 `production-snapshot.json`을 `<project>/.post-intake/` 내부 상대경로로 고정, `upstream`/`stems` 매핑, `dual` `delivery_aspect`(`str | tuple[str, ...]`) 지원, `production.py handoff` CLI `delivery_aspect`/`vertical_mode` 전달, JSON 스키마 4종 재생성 및 `load_intake`/`adopt_request` E2E 검증.
9. **`W14-09`**: Wave 2 검증 및 `w14-repair-tracker.csv` 64.3% 갱신.

## Wave 3 — 자막 연출 · `repair` CLI · 오펀 스크립트 · 100% 게이트 (`W14-10`~`W14-14`, 목표 100.0%)
10. **`W14-10` (`caption-direction`)**: `selector.py` `REGION_OVERRIDES` `forbidden_genres` 충돌 회피(190/190 조합 성공), `compose_kit.py` `--renderer effectcraft --cues` 크래시 방지, `build_ass.py` `karaoke_highlight`(`emph`/멀티라인 `words`/`style_variant`) 및 `typewriter_docu` 수정, `render_caption_pngs.py` `HERE` path 및 스타일 패리티, `templates/*.json` `recommended_profiles` 보강, `caption-direction` 문서 수량 정정.
11. **`W14-11` (`postproduction/cli_work.py` + `repair.py`)**: `repair-plan`, `repair-splice`, `repair-qa` CLI 커맨드 노출 및 `postproduction-supervisor/SKILL.md` 연결.
12. **`W14-12` (오펀 스크립트 & 혼재 경로)**: 7개 미배선 스크립트(`tts.py`, `calibrate_speech_rate.py`, `review_stills.py`, `camera_motion_lexicon.py`, `genre_pilot.py`, `web_evidence.py`, `upscale.py`) `SKILL.md`/`references/` 연결 및 `production-director`/후반 3개 `SKILL.md` 경로 정리.
13. **`W14-13`**: `video-postproduction-skills` 전체 pytest + `acceptance --snapshot` 재생성 (`check-acceptance: OK`).
14. **`W14-14`**: `qa/test_w14_repairs.py` 작성, 트래커 100%, `qa/run_gates.py --quick` 17/17 + `check-acceptance` OK, 커밋 및 Second Brain 기록.
