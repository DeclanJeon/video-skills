# DES-83 — 전수 QA 회귀·배선·스키마·문서 통합 패치

- 상태: `active`
- 작성일: 2026-12-21
- 관련 문서: [DES-26](26-anim-2d-contract.md) · [DES-27](27-anim-3d-contract.md) · [DES-35](35-previs-v2v-camera-lock-contract.md) · [DES-76](76-native-audio-default-voice-extraction-and-non-silent-video-contract.md) · [DES-77](77-multimodal-ai-production-consolidation-and-pure-post-boundary.md) · [DES-78](78-sound-design-end-to-end-integrity-and-mcp-alignment.md) · [DES-79](79-cuesheet-unification-soundcraft-multifps-and-doc-sync.md) · [DES-80](80-directing-camera-continuity-and-previs-integrity.md) · [DES-81](81-previs-multihost-3d-bridge-and-anim3d-production-maturity.md) · [DES-82](82-anim2d-production-maturity-mocap-bvh-and-3d-asset-pre-to-pro-wiring.md)

## 1. 배경 및 목적

DES-82(`77b078f`) 이후 전수 게이트(`qa/run_gates.py --quick`, `caption-pytest`, `post-acceptance`, 포스트 핵심 스위트)와 3개 병렬 적대적 코드 감사를 수행한 결과, `pre-pytest` 7건·`root-pytest` 6건·`post-acceptance` 스냅샷 드리프트·`test_finish_ops` 1건 실패와 단계 간 배선·MCP 스키마·문서 불일치가 확인되었다. 본 문서는 P0~P3 전 항목을 4웨이브로 해소하는 단일 정본이다.

## 2. 웨이브별 수정 범위

### Wave 1 (P0)
- `previs_v2v/gen_sidecar.py`: `side_refs` `ref`/`imports`/`excludes` 정규화(정적 플레이트의 `attach: "prev_tail_video"` 제거), `uploads` `kind` 부여, `panel_plan` `decision`/`reason` 준수, `silent_basis` 없는 `silent` 방어.
- `cp2/prompt_dialects.py`: `_VIDEO_ROLES`에 `'motion_ref'`, `'camera_motion'` 추가(12개 방언 `@Video` 바인딩 복구).
- `cp2/prompt_compile.py`: `_keyframe_cast_strip()`으로 `FLF2V`·Runway `I2V`의 정적 외형 서술(`pale skin`, `leather apron`) 제거.
- `postproduction/finish_evidence.py` & `video-production-skills/scripts/audio_seam_check.py`: `encode_delivery` 모노→스테레오 업믹스 PASS 복구, `audio_seam_check` 실측 키(`jump_count`/`out_of_range_s`/`drone_suspects`/`failed_seams`) 정렬.
- `tests/test_previs_planner.py`, `cp2/model_facts.py`, `tests/test_model_facts.py`: 멀티호스트 대안 단언 갱신 및 `today=D` 고정으로 TTL 만료 폭탄 제거.

### Wave 2 (P1)
- `cp2/refplanner.py`, `cp2/prompt_assemble.py`, `refplan_check.py`: `.bvh`/`.fbx`/`.glb` 스켈레톤 `MOC-*`와 `@Video` 업로드 분리, `max_videos` 분할, 다중 모션 영상 고유 라벨 부여, `slot_chars_budget` 차감, Dreamina `canvas_node_map` 비디오 슬롯 동기화, `RP9` 비비디오 확장자 차단.
- `project_pre_to_pro.py`, `index_lint.py`, `cp2/stage_gate.py`, `previs_v2v/external_3d.py`, `previs_v2v/planner.py`, `previs_v2v/pipeline.py`: `motion_ref`/`mocap`/`model_3d` 업스트림 closure 편입, `MDL`/`MOC` `bible-inventory` 허용, `MSC`(`P2`)/`SPR`(`P6`) `PREFIX_STAGE` 등록, `_resolve_ledger_pin()`, 보드 `mocap`/`model_3d` 자동 병합.
- `anim2d_bible.py`, `anim3d_lookdev.py`, `prompt_batch_check.py`, `scripts/stage_bridge.py`: `ATD06` 패널 경로(`05_sheet/panels`, `05_panels`, `04_board/panels`), `v2v_prompt.txt`·`*.compiled.txt` 스캔, `prompt_batch_check` 및 `stage_bridge` 강제 연결(`CP2_STAGE_LOCK=off` 누락 경고 완화).
- `scripts/non_silent_video_gate.py`, `scripts/extract_character_voices.py`, `scripts/production_audio_assets.py`, `scripts/stage_bridge.py`: `PV-*`/`separate`/`review`·`08_post` 중간 작업본·사용자 명시 `R-ANIMATIC` 면제, `R-ANIMATIC` `QA-A`→`P7` 라우팅, `PV-<cut>` 캐릭터 대사 Wave 2 잡 생성·`fish-audio`→`typecast` 폴백·`MPR` 무수정.
- `scripts/project_pro_to_post.py`, `postproduction/backends/sound_models.py`, `postproduction/backends/soundcraft.py`: 미승인 Wave 2 스템 `missing` 정직 보고, `SoundCue.bus` `VO→DX`/`AMBIENCE→AMB` 정규화, `bus_groups()` 실연결.

### Wave 3 (P2)
- `previs_v2v/hosts/dreamina.py`: v2 엔벨로프 언래핑, `auth account` 크레딧 조회, 로컬 파일 `resource upload` & `resource download`.
- `cp2/paradigm_router.py`, `references/host-recipes/gemflow_flow.yaml`, `production/canvas_graph.py`: 호스트 단축 별칭, `gemflow_flow` `video_edit`, `generation-manifest-v1.json`·`PV-<cut>` 캔버스 병합, `newtake_canvas`·`elevenlabs_flow` 실 MCP 스키마 정렬.
- `references/genre-crosswalk.yaml`, `cp2/prompt_assemble.py`, `cp2/prompt_restructure.py`, `cp2/prompt_compile.py`, `previs_v2v/bundle.py`: `ps1_lowpoly_3d` 추가, 2D/3D `LOOK.md` 중복·영문 한글 누수 차단, `SCENE_RULE`·`_CONTAINER_DUR_RE`·애니메이션용 양성 치환·`PIN_PILL_ANIM2D_GUARDS`·`BN11` 기본 활성.
- `previs_v2v/external_3d.py`, `previs_v2v/plate.py`, `scripts/backends/tts.py`, `video-production-skills/scripts/audio_cue_coverage.py`, `video-preproduction-skills/scripts/shot_grammar.py`: 화면비 기반 기본 해상도, `.bvh` FPS 스케일, `facing_deg` 적용, `{shot_id}-P{i}.png` 정본 패널 동시 출력, FBX+Blender 미설치 `BLOCKED`, ElevenLabs SFX 엔벨로프, 단편 스템 z-score 청크, `"INSERT"` 샷 사이즈 등록.

### Wave 4 (P3)
- `scripts/preflight.py`: `blender` 플레이트 엔진 및 `previs_host`(`gflow`/`dreamina-canvas`/`newtake_mcp`) 감지.
- `STATUS.md` 재생성, `production-director`/`sound-designer`/`production-designer`/`storyboard-artist`/`video-prompt-engineer`/`production-qa`/`assistant-director`/`cinematographer`/`production-supervisor`/`finishing-operator`/`postproduction-qa` 및 `03-artifact-index.md`·`prerequisites.md`·`model-prompt-assembly-playbook.md`·`prompt-guides`·`spatial-previs.md` 동기화.

## 승인 기록

| 날짜 | 전환 | 승인자 | 근거 |
|---|---|---|---|
| 2026-12-21 | `(신규)` → `draft` | user | 사용자 전수 QA 패치 승인 (`응 진행해`) — DES-82(`77b078f`) 이후 전수 QA 결과 반영 |
| 2026-12-21 | `draft` → `review` | impl | Wave 1–4 구현 완료 — 통합 회귀 테스트 및 전체 게이트 검증 진행 |
| 2026-12-21 | `review` → `approved` | user | [2026-12-21-des83-acceptance-report.md](../../../docs/qa/2026-12-21-des83-acceptance-report.md) 수용 검증 리포트 기준 전 항목 승인 |
| 2026-12-21 | `approved` → `active` | user | [2026-12-21-des83-acceptance-report.md](../../../docs/qa/2026-12-21-des83-acceptance-report.md) DES-82(`77b078f`) 기준선 위 DES-83 패치 적용 |
