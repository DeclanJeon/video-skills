# DES-87 수용 검증 리포트 — 전 구간 재QA 결함 보완

- **일자:** 2026-12-21
- **기준 커밋:** `42476f5` (`DES-85`/`DES-86`)
- **설계 문서:** [DES-87](../../video-preproduction-skills/docs/design/87-full-pipeline-qa-lineage-seam-and-direct-edit-hardening.md)

## 1. 반영 요약
- **PG3/PG5 교차 게이트 계보 복구:** `gate_evidence_status()` 신설, `pipeline_runner.py` 전 단계 브리지 증거(`extract_audio`/`render_stem`/`sum_stems`/`build_multitrack_spec`), `VO` 전용 트랙 분리, 비-번인 자막 시 10-bit 원본 유지, `_attach_many()` 원자 기록.
- **Pro↔Post 경계 강화:** `intake.py` 비음수 검증 핸들 수락, `handoff_compiler.py` `output_dir` 경계·`source_range` 트림·Wave 2 스템 SHA 검증·비무음 가드, `project_pro_to_post.py` 승인 전 선기록 차단/심볼릭링크 차단, `+inf` dBFS 거부.
- **10-bit `.mov` 통일 & FCPXML 상대 좌표 & 엣지 가드:** `ffmpeg_backend`/`hybrid_stills`/`tonemap_hdr`/`apply_lut`, FCPXML v1.10 부모 상대 오프셋, `crossfade_join`/`speed_ramp`/`color_stats`/`speech_align`/`motion_inserts` 가드.
- **Pre/Pre→Pro 경계 정합 & 직행 편집 게이트:** `previs_v2v` `rows` 전달·읽기 전용 `measure_fix`, `narration_plan.execution_stage="production"`, `R-CAPTION-ONLY` CLI 교정, `apply_previs_plan` 미생성 차단, 직행 편집 3스크립트 `check_non_silent()` 및 `--smart-reframe` 연결.

## 2. 최종 게이트 검증 결과

전체 **20/20 게이트 PASS** (로그: `/tmp/des87_gates`, `task-3515` + `task-3525`).

| # | 게이트 | 결과 | 측정값 |
|---|---|---|---|
| 1 | `root-pytest` | PASS | `1259 passed, 6 warnings in 212.93s (0:03:32)` |
| 2 | `pre-pytest` | PASS | `1876 passed, 23 subtests passed in 178.09s (0:02:58)` |
| 3 | `prod-pytest` | PASS | `277 passed, 1 skipped in 53.96s` |
| 4 | `post-pytest` | PASS | `686 passed in 4 shards` (`667.4s`) |
| 5 | `caption-pytest` | PASS | `293 passed in 152.20s (0:02:32)` |
| 6 | `caption-standalone` | PASS | `10/10 passed` |
| 7 | `genre-kb-pytest` | PASS | `46 passed in 7.11s` |
| 8 | `basedpyright-prod` | PASS | `0 errors, 0 warnings, 0 notes` |
| 9 | `basedpyright-post` | PASS | `0 errors, 0 warnings, 0 notes` |
| 10 | `routing-contract` | PASS | `10/10 pass, 0 fail` (`190.4ms`) |
| 11 | `check-skills` | PASS | `check-skills video-preproduction-skills: OK` |
| 12 | `check-package-prod` | PASS | `check-package video-production-skills: OK` |
| 13 | `check-package-post` | PASS | `check-package video-postproduction-skills: OK` |
| 14 | `prompt-cards` | PASS | `641문장 검사, 실패 0` (`dev 실패 0, holdout 경고 0`) |
| 15 | `md-links` | PASS | `0 broken link(s)` (`0.2s`) |
| 16 | `source-registry` | PASS | `0 error(s)` |
| 17 | `render-evidence` | PASS | `render evidence is current` |
| 18 | `catalog-sync` | PASS | `{"ok": true, "catalog_version": "cat-534798c", "counts": {"categories": 11, "items": 139, "styles": 28, "devices": 24}}` |
| 19 | `gdk-build` | PASS | `kb_version: gdk-a85bc47, errors: []` |
| 20 | `post-acceptance` | PASS | `check-acceptance video-postproduction-skills: OK` (`0.4s`) |

추가 거버넌스 점검:
- `design_doc_status_check.py check`: `OK: 0 error(s); legacy_unrecorded=0` (`DES-87` 경고 0; 기존 `DES-83` `DD07` 경고 1건만 유지)
- `lint_code_registry.py check`: `OK: 0 error(s)`
- `check_md_links.py`: `0 broken link(s)`
- `current-test-results.xml` 및 `current-test-scope.json` 갱신 완료 후 `post-acceptance` `OK`

## 3. Git 상태
- `DES-87` 변경 사항 커밋·푸시 보류 (사용자 승인 대기).
