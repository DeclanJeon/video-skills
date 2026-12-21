# DES-86 — 포스트프로덕션 마스터링 완성도 고도화(10-bit 중간본·4스템 통합·피부톤 샷매칭·음성 정렬·FCPXML·Handoff 컴파일러)

- 상태: `active`
- 작성일: 2026-12-21
- 관련 문서: [DES-76](76-native-audio-default-voice-extraction-and-non-silent-video-contract.md) · [DES-77](77-multimodal-ai-production-consolidation-and-pure-post-boundary.md) · [DES-84](84-postproduction-edit-craft-and-open-source-operations-upgrade.md) · [DES-85](85-stage-boundary-purification-and-postproduction-engine-completion.md)

## 1. 배경 및 목적

DES-85 이후 실시한 코드 수준 비판적 점검에서 확인된 7가지 엔지니어링 공백을 메운다: (1) `.mov` 중간본 8-bit `libx264` 다중 재인코딩 손실, (2) 모션 인서트 내부 키프레임·연속 베지어 스피드 램프·16:9→9:16 스마트 리프레임 부재, (3) RGB 평균/표준편차 `shot_match`의 피부톤 왜곡 가능성 및 방송 스코프 이미지 부재, (4) 음성 기반 발화 구간 추출·스크립트 정렬·액티브워드 ASS·자막/인서트 충돌 검사 부재, (5) 순수 파이썬 FCPXML v1.10 내보내기 부재, (6) `pipeline_runner.py` 내 4스템(`DX`/`VO`/`FX`/`MX`)·J/L컷·B-roll 통합 미연결, (7) `production.models.Handoff` → `PostPipelineSpec` 자동 컴파일러 부재.

## 2. 변경 범위

1. **10-bit ProRes 422 HQ 중간본 (`finish_ops.py`, `edit_ops.py`, `motion_inserts.py`):** `intermediate_video_codec()` / `intermediate_pix_fmt()` 공용 헬퍼를 추가해 `.mov` 중간본을 `prores_ks -profile:v 3 -pix_fmt yuv422p10le` + `pcm_s24le`로 통일한다(`.mp4`/`.mkv` 호환 불변).
2. **모션 디테일 3종 (`motion_inserts.py`, `edit_ops.py`):**
   - `stat_counter` 숫자 롤업(ease-out cubic), `checklist`/`chat_bubbles` 순차 스태거, `search_bar` 타이핑 커서 내부 키프레임과 `insert_bounding_box()` / `anchor="auto"|"top"|"bottom"`을 추가한다.
   - `speed_ramp()`에 `curve="step"|"bezier"`(프레임 합 보존 cubic-Hermite 세분화) 및 `optical_flow=True`(`minterpolate mci/aobmc`) 옵션을 추가한다.
   - `smart_reframe_vertical()`(`op="smart_reframe"`)로 엣지+피부톤 살리언스 중심 추적 및 전후방 지수 평활 기반 16:9→9:16 동적 리프레임을 구현한다.
3. **피부톤 보호 분위수 `shot_match` 및 컬러 스코프 (`color_ops.py`):**
   - `write_quantile_skin_cube()`를 기본 `method="quantile_skin_safe"`로 적용하고, 평탄 차트 등에서 ΔE 개선 미달 시 `mean_std`로 자동 폴백한다.
   - `render_color_scopes()`(`op="color_scopes"`)로 1280×720 2×2 진단 시트(원본·RGB Parade Waveform·Vectorscope·Histogram PNG)를 출력한다.
4. **음성 활동 정렬·액티브워드 ASS·충돌 회피 (`speech_align.py`):**
   - `extract_speech_ranges()`, `align_script_to_speech()`(무음 시 균등 분할 거부), `export_active_word_ass()`(`op="export_active_ass"`), `detect_insert_caption_collisions()`를 신설한다.
5. **순수 파이썬 FCPXML v1.10 (`otio_multitrack.py`):**
   - `export_fcpxml()`(`op="export_fcpxml"`) 및 `parse_fcpxml_summary()` 왕복 검증을 추가하고 `PG5_OPS`에 편입한다.
6. **멀티스템 통합 파이프라인 및 Handoff 컴파일러 (`pipeline_runner.py`, `handoff_compiler.py`, `cli_finish.py`, `finish_evidence.py`):**
   - `run_post_pipeline()`에 `join_leads`(핸들 동기 J/L컷), `broll_overlays`(`V2`), `deflicker_size`, `scopes_png`, 자동 인서트/자막 충돌 회피(`anchor="top"`), 4스템(`DX`/`VO`/`FX`/`MX`) 분리 및 `verify_stem_sum()` 선형 합 검증, `edl_output`/`fcpxml_output`/`otio_output` 멀티트랙 출력을 연결한다.
   - `compile_handoff_to_pipeline()`(`postproduction.py compile-handoff`)로 승인 `Handoff`의 자산 핀·핸들·`post_deferred_cues`·`vertical_mode`/`delivery_aspect`를 `pipeline_spec.json`과 `multitrack_spec.json`으로 자동 컴파일한다.

## 승인 기록

| 날짜 | 전환 | 승인자 | 근거 | 비고 |
|---|---|---|---|---|
| 2026-12-21 | `(신규)` → `draft` | user | 사용자 승인: 포스트프로덕션 엔지니어링 부족분 일괄 구현 요청 | `DES-85` 기준선 위 신규 작성 |
| 2026-12-21 | `draft` → `review` | agent | 10-bit 중간본·4스템 통합·피부톤 샷매칭·스코프·음성 정렬·FCPXML·Handoff 컴파일러 구현 완료 | `basedpyright` 및 20개 게이트 검증 진행 |
| 2026-12-21 | `review` → `approved` | user | [2026-12-21-des86-acceptance-report.md](../../../docs/qa/2026-12-21-des86-acceptance-report.md) | 수용 검증 리포트 기준 전 항목 승인 |
| 2026-12-21 | `approved` → `active` | user | [2026-12-21-des86-acceptance-report.md](../../../docs/qa/2026-12-21-des86-acceptance-report.md) | 20개 게이트 검증 통과 후 정본 활성화 |
