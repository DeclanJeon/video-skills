# DES-88: Full-Pipeline E2E, Seam, Mastering & Multi-Host QA Remediation

- 상태: `active`
- 작성일: 2026-12-21
- 기준선: `a603d98` (`DES-87`, 20/20 게이트 통과 상태에서 심층 E2E·라이브 프로브 감사로 적발된 `P1` 12건 + 주요 `P2`/`P3` 일괄 해소)

## 1. 목적 및 배경

`DES-87`(`a603d98`) 이후 전수 감사(20/20 자동화 게이트 + 프리·프로·포스트 3영역 병렬 심층 감사 + 실측 프로브)에서 `P0` 0건이었으나, 단위 테스트 사각지대의 실전 E2E·경계 결함(`P1` 12건, `P2` 8건, `P3` 일부)이 확인되었다. `DES-88`은 이를 단일 회차로 해소하고 회귀 테스트·스냅샷·20/20 게이트로 잠근다.

## 2. 핵심 수정 사항

### Wave 1 — 프리프로덕션 & Pre→Pro 경계
- `anim2d_bible.py` / `anim3d_lookdev.py`: `_strip_negative_context()`로 `[B7]` 부정 잠금 및 부정 구문 제외(`ATD05`/`LKD05` 자가 파손 해소), `LKD02` 조명 어휘 오탐 제거(`soft ambient illumination` 허용), `color_chart`/`materials`/`three_point_rig` 브랜드 누수 확장, `ATD06` 암전 패널 제외, `LKD06` `board` 단계 추가.
- `cp2/stage_gate.py` / `scripts/stage_bridge.py`: `R-ANIM-2D`/`3D` 바이블·룩데브 게이트(`P2`/`P4`/`P6`) 연동, `P5B_VOICE` `voice-manifest.json` 8개 후보 경로 통일(교집합 `∅` 데드락 해소), DES-77 기준 `P2` 설명 갱신.
- `cp2/prompt_assemble.py`: `_load_ledger_pins()` `refs`에 `sha256` 보존(Fish Audio 클론 나레이션 `typecast` 침묵 강등 차단).
- `cp2/credit_gate.py`: `generation-manifest-v1.json` / `PV-<cut>` 과금 클립 합산, `production-ledger.json` 우선 `attempts` 조회.
- `scripts/apply_previs_plan.py`: CLI `--require-written` 플래그 추가.
- `prompt_lint.py`: `_REF_BGM_EXCLUSION`에 `music`/`symphony`/`orchestra`/`melody` 및 한국어 동치 차단 추가.

### Wave 2 — 프로덕션, Wave 2 오디오, 캔버스 & 프리비즈 호스트
- `scripts/project_pro_to_post.py`: `--scaffold-missing` `DeliveryProfile.fps: ClockRate` 직렬화·검증, `required_assets` 심볼릭/루트 탈출 차단, `ffprobe format=duration` 폴백, `--apply-stems-patch --approved-by` 소비자 추가.
- `video-production-skills/production/quality.py`: `req_audio=True`에서 손상 `+inf`/`NaN` 피크(`peak_db is None`) fail-closed 차단.
- `previs_v2v/hosts/dreamina.py`: v2 `{ok:false}`/`errorCode` 에러 분류 및 업로드/다운로드 실패 `FAIL` 반환.
- `previs_v2v/hosts/newtake.py` & `production/canvas_graph.py`: 가짜 모델명·null 해상도 제거, `flf2v` `last_frame` 및 오디오/참조 엣지 보존(`left` 정렬).
- `previs_v2v/external_3d.py` & `plate.py`: 9:16/1:1/4:3/3:4 Blender 기본 해상도 일치, `cut` 경로 탈출 차단 + `w`/`h` 메타 호환, 다중 BVH 신규 액션 한정 시간 스케일링, `.bvh` Blender 폴백 라우팅.
- `scripts/production_audio_assets.py` / `scripts/cue_sheet.py` / `postproduction/backends/soundcraft.py`: 로컬 `voice_ref` 자동 해시, `(?:E\d+-)?D\d{2,4}` 대사 ID 포착, `plan()` 시 `MPR-*.map.json` 무수정, `-1.0 dBFS` 리미터·클리핑·누락 스템 검증, `cue_sheet` 미지원 포맷·`bool`·중복 차단, `SoundCraft` `bus_groups.json` 저장.

### Wave 3 — 포스트 엔진, NLE, 리니지 & 직행 편집
- `pipeline_runner.py` / `finish_ops.py`: 480p 입력 시 Stage 1 드래프트 캔버스 유지 → **Stage 5 `upscale_1080p` 실실행** → Stage 5b B-roll 순서 정합, `burn_captions=False` 순수 파이썬 `.srt` 사이드카(10-bit ProRes 422 HQ 무중단 유지), `separate` 무음 `DX` `dialogue_chain` 가드 및 `dialogue_cues` 지원, **납품 4스템(`DX`/`VO`/`FX`/`MX`) 동일 선형 게인 선적용**으로 `verify_stem_sum` ↔ 마스터 일치, `v1_clips` 트림 `start_frame` 보존.
- `handoff_compiler.py`: `handoff_path` 루트 내부 confinement, `sr.start > 0` 이중 헤드 트림 제거, `DX` 스템·`VO-Dnnn` 오프셋·누락 스템 차단, 전 `audio_path` 비무음 가드, `script_lines` 트림 구간 정렬.
- `otio_multitrack.py` / `scripts/otio_bridge.py`: OTIO `Gap` 기반 `record_in_frame` 보존, FCPXML `<gap>`·오디오 전용 `<asset>`(비디오 `format` 제거)·프로젝트 루트 `file://` URI·마커 색상·오버랩 전환 오프셋 수정.
- `backends/ffmpeg_backend.py` / `materialization.py` / `delivery.py`: `FfmpegPlan.capability` 추가, `synthetic.mp4` 검은 무음 폴백 제거, `soundcraft_mix` 누락 차단, `verify_artifact_current` `(Tool.FFMPEG, Domain.FINISHING)` 지원.
- `finish_evidence.py` / `quality.py`: `extra_input_sha256s` 다중 입력 도달 검증, `known`에 `post_deferred_cues`/`post_stems` 추가, `scale_stem`/`caption_sidecar` 판정 등록.
- `edit_ops.py` / `speech_align.py` / `color_ops.py` / `motion_inserts.py` / `cli_finish.py`: 베지어 `speed_ramp` 프레임-속도 역산 정합(`tpad` 클램프), `color_balance_grade` `size>=2` + 3D LUT 내부 `contrast`/`saturation` 베이킹(10-bit 유지), `smart_reframe_vertical` 세로/비무음 가드, `align_script_to_speech` 자동 병합 및 `MIN_SECONDS` 검증, `export_active_word_ass`/`render_motion_insert` `source_sha256`, `FinishSpec.output` 선택화 + `b_handle_in_frames`/`join_transition`, `render_color_scopes` `gbrp` RGB Parade & 단일 시점 계측, `_animate_stat_title` 지표 우선 매칭·CJK 폭 맞춤 줄바꿈·`icon_card`/`proof_card` 시각 차별화.
- 직행 편집(`dub_localize.py`, `longform_to_shorts.py`, `branded_shorts_kit/render.py`): `sys.path` 보강(`import scripts.dub_localize` 성공), 48kHz 스테레오·발화 구간 `-6 dB` 덕킹, 무음 분기 `check_non_silent` 무조건 강제.

### Wave 4 — 문서 & 서브스킬 위생
- `caption-direction/skills/*/SKILL.md` 6종 `disable-model-invocation: true` 추가.
- `SKILL.md` / `references/code-motion-pipeline.md`의 유령 `Ludyte MCP` 표기 제거(`CHR-*` SSOT로 대체).
- `DES-83` 승인 기록 표 헤더(`DD07` 경고) 정규화.

## 승인 기록

| 날짜 | 전환 | 승인자 | 근거 |
|---|---|---|---|
| 2026-12-21 | `(신규)` → `draft` | user | 사용자 전수 QA 패치 승인 (`응 진행해`) — `a603d98` 심층 QA P1 12건·P2/P3 해소 |
| 2026-12-21 | `draft` → `review` | impl | Wave 1–4 구현 완료 — 회귀 테스트 및 20/20 게이트 검증 진행 |
| 2026-12-21 | `review` → `approved` | user | [2026-12-21-des88-acceptance-report.md](../../../docs/qa/2026-12-21-des88-acceptance-report.md) 수용 검증 기준 |
| 2026-12-21 | `approved` → `active` | user | [2026-12-21-des88-acceptance-report.md](../../../docs/qa/2026-12-21-des88-acceptance-report.md) `a603d98` 기준선 위 `DES-88` 반영 |
