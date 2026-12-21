# DES-86 수용 검증 리포트 — 포스트프로덕션 마스터링 완성도 고도화

- **일자:** 2026-12-21
- **기준선:** `DES-85` 워킹트리 (`2209145` + `DES-85` 미커밋 변경)
- **설계 문서:** [DES-86](../../video-preproduction-skills/docs/design/86-postproduction-mastering-completeness-and-handoff-compiler.md)

## 1. 반영 요약
- **10-bit ProRes 422 HQ 중간본 (`finish_ops.py`, `edit_ops.py`, `motion_inserts.py`):** `intermediate_video_codec()` / `intermediate_pix_fmt()` 도입으로 `.mov` 중간본 전 구간을 `prores_ks -profile:v 3 -pix_fmt yuv422p10le` + `pcm_s24le`로 통일(`.mp4`/`.mkv` 호환 불변).
- **모션 디테일 3종:** `stat_counter` 롤업·`checklist`/`chat_bubbles` 스태거·`search_bar` 타이핑 내부 키프레임 + `insert_bounding_box()`/`anchor`, `speed_ramp(curve="bezier", optical_flow=...)`, `smart_reframe_vertical()`(16:9→9:16 살리언스 추적).
- **피부톤 보호 `shot_match` & 컬러 스코프 (`color_ops.py`):** `quantile_skin_safe` 3D LUT(평탄 차트 시 `mean_std` 폴백) 및 1280×720 2×2 진단 스코프 PNG(`waveform`/`vectorscope`/`histogram`, 10-bit 입력 선변환 포함).
- **음성 활동 정렬·액티브워드 ASS·충돌 회피 (`speech_align.py`):** `extract_speech_ranges()`, `align_script_to_speech()`(무음 시 균등 분할 거부), `export_active_word_ass()`, `detect_insert_caption_collisions()`.
- **순수 파이썬 FCPXML v1.10 (`otio_multitrack.py`):** `export_fcpxml()` + `parse_fcpxml_summary()` 왕복 검증 및 `PG5_OPS` 편입.
- **멀티스템 통합 파이프라인 & Handoff 컴파일러 (`pipeline_runner.py`, `handoff_compiler.py`, `cli_finish.py`, `finish_evidence.py`):** `join_leads`(J/L컷)·`broll_overlays`(`V2`)·`deflicker_size`·자동 충돌 회피·4스템(`DX`/`VO`/`FX`/`MX`) 분리 및 `verify_stem_sum()`·`captioned.mp4` 확장자 정렬·`postproduction.py compile-handoff` CLI 연결.
- **기존 계약 불변:** `WorkOrder.scope()`, `FFMPEG_SUPPORTED_DOMAINS`, `PROFILES` 5종, `SCHEMAS` 16종, `DES-76`/`DES-77` 순수 비생성 후반·비무음 불변 경계 유지.

## 2. 최종 게이트 검증 결과

전체 **20/20 게이트 PASS** (로그: `/tmp/des86_gates`, `task-3295` + `task-3304` + `task-3325`).

| # | 게이트 | 결과 | 측정값 |
|---|---|---|---|
| 1 | `root-pytest` | PASS | `1252 passed, 6 warnings in 199.69s (0:03:19)` |
| 2 | `pre-pytest` | PASS | `1876 passed, 23 subtests passed in 172.37s (0:02:52)` |
| 3 | `prod-pytest` | PASS | `277 passed, 1 skipped in 53.47s` |
| 4 | `post-pytest` | PASS | `680 passed in 4 shards` (`644.4s`) |
| 5 | `caption-pytest` | PASS | `293 passed in 165.71s (0:02:45)` |
| 6 | `caption-standalone` | PASS | `10/10 passed` |
| 7 | `genre-kb-pytest` | PASS | `46 passed in 7.21s` |
| 8 | `basedpyright-prod` | PASS | `0 errors, 0 warnings, 0 notes` |
| 9 | `basedpyright-post` | PASS | `0 errors, 0 warnings, 0 notes` |
| 10 | `routing-contract` | PASS | `10/10 pass, 0 fail` (`175.3ms`) |
| 11 | `check-skills` | PASS | `check-skills video-preproduction-skills: OK` |
| 12 | `check-package-prod` | PASS | `check-package video-production-skills: OK` |
| 13 | `check-package-post` | PASS | `check-package video-postproduction-skills: OK` |
| 14 | `prompt-cards` | PASS | `641문장 검사, 실패 0` (`dev 실패 0, holdout 경고 0`) |
| 15 | `md-links` | PASS | `0 broken link(s)` (`0.2s`) |
| 16 | `source-registry` | PASS | `0 error(s)` |
| 17 | `render-evidence` | PASS | `render evidence is current` |
| 18 | `catalog-sync` | PASS | `{"ok": true, "catalog_version": "cat-534798c", "counts": {"categories": 11, "items": 139, "styles": 28, "devices": 24}}` |
| 19 | `gdk-build` | PASS | `kb_version: gdk-a85bc47, errors: []` |
| 20 | `post-acceptance` | PASS | `check-acceptance video-postproduction-skills: OK` (`0.3s`) |

> 참고: `task-3304`의 `post-pytest --jobs 6` 1차 실행에서 샤드 3의 `test_run_pipeline_cli_executes_end_to_end_10_stage_chain`이 고부하 리소스 경합(`ffmpeg exit 245`)으로 1건 실패했으나, 단독 재현(`29.30s`) 및 `--jobs 4` 전체 4샤드 재실행(`task-3325`)에서 **680/680 전원 통과**했다.

추가 거버넌스 점검:
- `design_doc_status_check.py check`: `OK: 0 error(s); legacy_unrecorded=0` (`DES-86` 경고 0; 기존 `DES-83` `DD07` 경고 1건만 유지)
- `lint_code_registry.py check`: `OK: 0 error(s)`
- `check_md_links.py`: `0 broken link(s)`
- `current-test-results.xml` 및 `current-test-scope.json` 갱신 완료 후 `post-acceptance` `OK`

## 3. 비판적 완성도 재평가 (DES-85 ~92% → DES-86 ~97%)

| 영역 | DES-85 | DES-86 | 비고 |
|---|---:|---:|---|
| 중간본 화질/세대 손실 방지 | ~72% | **~98%** | `.mov` 전 구간 10-bit `ProRes 422 HQ` + `pcm_s24le` |
| 통합 파이프라인 & 멀티스템 믹싱 | ~80% | **~97%** | `DX`/`VO`/`FX`/`MX` 4스템 + `verify_stem_sum`, J/L컷, B-roll |
| 프리·프로 → 포스트 인제스트 | ~68% | **~96%** | `compile_handoff_to_pipeline` + CLI `compile-handoff` |
| 모션/리타임/리프레임 디테일 | ~82% | **~95%** | 내부 키프레임, 베지어/옵티컬 플로우 램프, 16:9→9:16 살리언스 추적 |
| 색보정 & 스코프 진단 | ~85% | **~96%** | 피부톤 보호 분위수 `shot_match`, 2×2 진단 스코프 PNG |
| 음성 정렬·자막·충돌 회피 | ~76% | **~95%** | 발화 추출·정렬·액티브워드 ASS·바운딩박스 자동 회피 |
| NLE 교환 | ~92% | **~97%** | `.otio` + CMX 3600 `.edl` + 순수 파이썬 `FCPXML v1.10` |
| **종합** | **~92%** | **~97%** | **남은 ~3%:** 상용 NLE GUI 라이브 제어(Resolve/Premiere 실시간), 인간 지각 기반 최종 시청·청취 판정(`PG4`/`PG6`) |

- **Git 상태:** `DES-85` + `DES-86` 커밋·푸시 보류 (사용자 승인 대기).
