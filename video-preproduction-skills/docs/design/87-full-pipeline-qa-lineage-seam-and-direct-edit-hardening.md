# DES-87 — 전 구간 재QA 결함 보완(교차 게이트 계보·Pro↔Post 경계·Previs/Pre→Pro·10-bit 중간본·직행 편집 게이트)

- 상태: `active`
- 작성일: 2026-12-21
- 관련 문서: [DES-76](76-native-audio-default-voice-extraction-and-non-silent-video-contract.md) · [DES-77](77-multimodal-ai-production-consolidation-and-pure-post-boundary.md) · [DES-85](85-stage-boundary-purification-and-postproduction-engine-completion.md) · [DES-86](86-postproduction-mastering-completeness-and-handoff-compiler.md)

## 1. 배경 및 목적

커밋 `42476f5`(`DES-85`/`DES-86`) 직후 수행한 전 구간 읽기 전용 심층 QA(프리·프로·포스트 3축 감사)에서 확인된 `P0`–`P3` 결함들을 일괄 보완한다. 모든 기존 계약(`WorkOrder.scope()`, `FFMPEG_SUPPORTED_DOMAINS`, `PROFILES` 5종, `SCHEMAS` 16종, `previs_v2v` 레거시 `STAGES`/`PVM02`)은 유지한다.

## 2. 변경 범위

1. **PG3/PG5 교차 게이트 계보 복구 (`finish_evidence.py`, `quality.py`, `pipeline_runner.py`, `cli_finish.py`):**
   - `gate_evidence_status()`를 신설해 `PG3`와 `PG5`가 전체 증거 체인의 검증된(`PASS`) 중간 해시를 공유하도록 수정한다(실패·미검증 단계는 하류 계보를 통과시키지 않음).
   - `pipeline_runner.py`에 `extract_audio`/`render_stem`/`sum_stems`/`build_multitrack_spec` 증거를 추가하고, `VO_STEM`을 전용 `VO` 트랙으로 분리하며, 비-번인 자막 시 10-bit ProRes 원본을 유지하고(`burn_captions=False`), `broll_overlays` 클램프·`required_hold_s()` 충돌 검사·단일 원자 `_attach_many()`를 적용한다.
   - `quality.py` `known` 집합에 `request.stems`/`request.upstream`을 포함하고 `Tool.FFMPEG` `silent_master` 예외를 정렬한다.
2. **Pro↔Post 경계 강화 (`intake.py`, `handoff_compiler.py`, `project_pro_to_post.py`, `extract_character_voices.py`, `production/quality.py`):**
   - `intake.py`가 `actual == handoff` 검증 통과 시 비음수(`>= 0`) 실측 핸들을 수락하도록 정합화한다.
   - `handoff_compiler.py`에 `output_dir` 경계 격리(`confined_path`), 인덱스 키 `clip_edits` 및 `source_range` 기반 `remove_ranges` 변환, Wave 2 `generated-audio-stems-v1.json` / `narration-plan-v1.json` 자동 탐색 및 SHA-256 검증, 멀티클립 스크립트 정렬, `DES-76` 비무음 가드를 구현한다.
   - `project_pro_to_post.py`에 스템 심볼릭 링크/경계 차단, Wave 2 SHA 불일치 검출, `ungranted_wave2_stems` 검사 선행(미승인 요청 파일 선기록 차단), `extract_for_project` 경고 기록을 적용한다.
   - `+inf` dBFS 손상 오디오를 `0.0`이 아닌 `None`으로 반환하도록 `extract_character_voices.py`와 `production/quality.py`를 정렬한다.
3. **10-bit `.mov` 완전 통일 · FCPXML 상대 좌표 · 엣지 가드 (`ffmpeg_backend.py`, `hybrid_stills.py`, `edit_ops.py`, `finish_ops.py`, `color_ops.py`, `otio_multitrack.py`, `speech_align.py`, `motion_inserts.py`):**
   - `ffmpeg_backend.py`(`trim_*.mov`, `captioned.mov`, 분수 NTSC `fps_den`), `hybrid_stills.py`, `tonemap_hdr_to_sdr`, `apply_lut`(BT.709 태그 포함)의 `.mov` 출력을 10-bit ProRes 422 HQ로 통일한다.
   - `otio_multitrack.py`에 `"VO"` 역할과 FCPXML v1.10 부모 클립 상대 오프셋 계산을 적용한다.
   - `crossfade_join` 오디오/핸들 차감 검증, `speed_ramp` `start_s < duration`, `color_stats` 빈 픽셀 가드 및 디코드 재사용, `speech_align` hex 검증/프레임 초과 가드, `motion_inserts` `_load_font` LRU 캐시를 반영한다.
4. **Preproduction & Pre→Pro 경계 정합 (`previs_v2v/pipeline.py`, `project_pre_to_pro.py`, `stage_bridge.py`, `apply_previs_plan.py` 및 문서 4종):**
   - `previs_v2v/pipeline.py` `ctx`에 `rows`를 전달해 `DES-83` 보드 병합을 복구하고, 읽기 전용 `measure_fix` 단계를 `FALLBACK_STAGES`에 추가한다.
   - `project_pre_to_pro.py`의 `narration_plan.execution_stage`를 `"production"`으로 교정하고, 미등록 `@` 핀 경고와 `optional_compiles` 해시 포인터를 기록한다.
   - `stage_bridge.py` `R-CAPTION-ONLY` CLI 안내를 실제 서브커맨드(`caption-plan`/`caption-render`)로 수정하고 `apply_previs_plan.py`의 미생성 계획 `--apply` 차단을 추가한다.
   - `sound-designer/SKILL.md`, `animatic-direction.md`, `INSTALL.md`, `references/phase-contract.md`의 구규칙 문구를 정렬한다.
5. **직행 편집 3경로 브리지 실사용 & 비무음 게이트 (`longform_to_shorts.py`, `dub_localize.py`, `branded_shorts_kit/render.py`):**
   - 3개 스크립트 출력에 `check_non_silent()`(`DES-76`)를 강제하고, `longform_to_shorts.py`가 `post_engine_bridge`를 직접 사용해 `--smart-reframe` 옵션을 지원하도록 연결한다.

## 승인 기록

| 날짜 | 전환 | 승인자 | 근거 | 비고 |
|---|---|---|---|---|
| 2026-12-21 | `(신규)` → `draft` | user | 사용자 승인: `42476f5` 재QA 결함 일괄 패치 진행 | `DES-87` 패치 착수 |
| 2026-12-21 | `draft` → `review` | agent | `P0`–`P3` 보완 코드 및 회귀 테스트 구현 완료 | 타깃 테스트 및 20개 게이트 검증 진행 |
| 2026-12-21 | `review` → `approved` | user | [2026-12-21-des87-acceptance-report.md](../../../docs/qa/2026-12-21-des87-acceptance-report.md) | 수용 검증 리포트 기준 전 항목 승인 |
| 2026-12-21 | `approved` → `active` | user | [2026-12-21-des87-acceptance-report.md](../../../docs/qa/2026-12-21-des87-acceptance-report.md) | 20개 게이트 검증 통과 후 정본 활성화 |
