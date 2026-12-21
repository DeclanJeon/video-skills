# DES-85 — 단계 경계 정화(프리·프로 후처리 침범 제거) 및 포스트프로덕션 실행 엔진 완성

- 상태: `active`
- 작성일: 2026-12-21
- 관련 문서: [DES-16](16-hybrid-still-i2v-contract.md) · [DES-35](35-previs-v2v-camera-lock-contract.md) · [DES-39](39-previs-guided-motion-bundle.md) · [DES-76](76-native-audio-default-voice-extraction-and-non-silent-video-contract.md) · [DES-77](77-multimodal-ai-production-consolidation-and-pure-post-boundary.md) · [DES-84](84-postproduction-edit-craft-and-open-source-operations-upgrade.md)

## 1. 배경 및 목적

DES-84(`2209145`) 직후 코드 기반 비판적 감사에서 (1) 프리·프로 단계에 잔존한 편집/후처리 침범 5건과 (2) 포스트프로덕션 실행 계층의 병목(`FfmpegNativeBackend` 단일 클립 스텁, 10종 모션 인서트 알파 렌더러 부재, 멀티트랙 OTIO/CMX 3600 EDL 부재, 선언형 멀티스테이지 실행기 부재, 승인 트림 적용 브리지 부재)이 확인되었다. 본 문서는 단계 경계를 정화하고 포스트 실행 엔진을 실가동 수준으로 완성한다.

## 2. 변경 범위

### 2.1 단계 경계 정화 (Pre/Pro 후처리 침범 5건 제거)
1. **`previs_v2v` 사후 줌 보정(`--stage fix`) 이관:** `stage_bridge.py` `GEN`에서 `--stage fix`를 제거하고 금지 우회로 명시했으며, `P7` 필수 명령에 `postproduction.py finish op="camera_zoom_fix"`(오디오 보존, `edit_ops.camera_zoom_fix`)를 연결했다.
2. **Tier M 하이브리드 스틸 모션 이관:** `postproduction/hybrid_stills.py`(`op="hybrid_still_clip"`, 비무음 `48kHz` 룸톤/앰비언트 + BT.709)를 정본 `P7` 경로로 신설하고 `build_hybrid_clips.py`는 구형 호환 래퍼로 격리했다.
3. **광고 색보정 게이트 이관:** `stage_bridge.py`에서 `color_grade.py` 검사를 `GEN`에서 제거하고 `P7`(`color-finisher`) 전용으로 분리했다.
4. **레거시 v1 시퀀스 렌더러 격리 & 단계표 정합:** `film-editor/SKILL.md`의 `render_sequence.py`를 레거시 호환 전용으로 명시하고 `01-pipeline-and-gates.md` 단계표의 `생성`/`QA5`(`production-supervisor`), `P7`(`postproduction-supervisor`), `QA-F`(`postproduction-qa`) 소유권을 정본화했다.
5. **루트 직행 편집 브리지 신설:** `scripts/post_engine_bridge.py`를 추가해 `dub_localize.py`, `longform_to_shorts.py`, `branded_shorts_kit/render.py`가 정본 포스트 엔진·비무음 게이트를 참조하도록 단일화했다.

### 2.2 포스트프로덕션 실행 엔진 완성
- **`FfmpegNativeBackend` 실구현 (`postproduction/backends/ffmpeg_backend.py`):** `FFMPEG_SUPPORTED_DOMAINS`(`FINISHING`/`COLOR`/`CAPTIONS`)와 `WorkOrder.scope()` 불변 계약을 유지한 채, 다중 세그먼트 타임라인 트림/컨폼/조립(`assemble_sequence`), `.cube` LUT(`apply_lut`), `.srt`/`.ass` 자막 번인, `mix_mode`별 `soundcraft_mix`/`native_picture_audio`/`silent_master` 믹싱 및 정확한 세그먼트별 `NativeMapping` 관측을 구현했다.
- **10종 모션 인서트 알파 렌더러 (`postproduction/motion_inserts.py`):** `stat_counter`, `keyword`, `checklist`, `chat_bubbles`, `search_bar`, `proof_card`, `icon_card`, `quote_card`, `lower_third`, `end_card`를 MD3 Emphasized/Accelerate 베지어 이징·읽기 유지 공식(`0.6 + 0.25×단어수`) 검증과 함께 직교 알파 ProRes 4444(`yuva444p10le`) `.mov`/`.png`로 렌더·합성한다.
- **멀티트랙 OTIO & CMX 3600 EDL (`postproduction/otio_multitrack.py`, `scripts/otio_bridge.py`):** 비디오(`V1`/`V2`)·오디오(`DX`/`FX`/`AMB`/`MX`)·디졸브 전환·마커를 지원하는 순수 파이썬 CMX 3600 `export_edl`과 `otio_bridge.py export-multi/read-multi` 라운드트립을 추가했다.
- **승인 트림 리플 적용 (`edit_ops.apply_approved_trims`):** `protected_speech_ranges` 교차 시 하드 차단(`speech_guard`)하고 승인 구간만 리플 제거한다.
- **선언형 10단계 포스트 실행기 (`postproduction/pipeline_runner.py`, `postproduction.py run-pipeline`):** 컷별 줌/트림/램프 → 컨폼 → 샷매칭 → 조립 → 컬러 → **선(先) 1080p 업스케일**(이미 1080p면 무의미 리사이즈 생략) → 모션 인서트 → 자막 → 오디오 덕킹/2패스 라우드니스 → 배달 인코딩 → 콘택트 시트/EDL까지 체인으로 실행한다.

## 승인 기록

| 날짜 | 전환 | 승인자 | 근거 | 비고 |
|---|---|---|---|---|
| 2026-12-21 | `(신규)` → `draft` | user | 사용자 승인: 다음 작업 진행(단계 경계 정화 + 포스트 실행 엔진 완성) | `2209145`(`DES-84`) 기준선 위 신규 작성 |
| 2026-12-21 | `draft` → `review` | agent | 경계 정화 5건·`FfmpegNativeBackend`·`motion_inserts`·`otio_multitrack`·`pipeline_runner` 구현 완료 | 타깃 테스트 및 `basedpyright-post` 검증 진행 |
| 2026-12-21 | `review` → `approved` | user | [2026-12-21-des85-acceptance-report.md](../../../docs/qa/2026-12-21-des85-acceptance-report.md) | 수용 검증 리포트 기준 전 항목 승인 |
| 2026-12-21 | `approved` → `active` | user | [2026-12-21-des85-acceptance-report.md](../../../docs/qa/2026-12-21-des85-acceptance-report.md) | 20개 게이트 검증 통과 후 정본 활성화 |
