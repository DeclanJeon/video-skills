# DES-83 수용 검증 리포트 — 전수 QA 회귀·배선·스키마·문서 통합 패치

- **일자:** 2026-12-21
- **기준 커밋:** `77b078f` (`DES-82`)
- **설계 문서:** [DES-83](../../video-preproduction-skills/docs/design/83-full-pipeline-qa-remediation-and-cross-stage-contract-hardening.md)

## 1. 수정 요약 (Wave 1–4)
- **Wave 1 (P0):** `gen_sidecar.py` `PV-<cut>` `KeyError: 'ref'` 및 `RP6`/`RP8`/`RP9` 해소 · `prompt_dialects.py` `_VIDEO_ROLES` `@Video` 복구 · `prompt_compile.py` `_keyframe_cast_strip()` · `finish_evidence.py` & `audio_seam_check.py` · `test_previs_planner.py` / `model_facts.py` / `test_model_facts.py`.
- **Wave 2 (P1):** `.bvh`/`.fbx`/`.glb` vs `@Video` 분리 · `max_videos` & Dreamina `asset_NN` 동기화 · `CUT_REF_COLS`/`MATERIAL_COLUMNS`/`bible-inventory`/`PREFIX_STAGE`(`MSC`/`SPR`) · `external_3d._resolve_ledger_pin()` & 보드 `mocap`/`model_3d` 병합 · `ATD06` 패널 경로 및 `prompt_batch_check`/`stage_bridge` 강제 · `non_silent_video_gate` `PV-*`/`08_post`/`R-ANIMATIC` 면제 · `R-ANIMATIC` `QA-A`→`P7` · `PV-<cut>` Wave 2 대사 잡 · `project_pro_to_post` `ungranted_wave2_stems` · `SoundCue.bus` & `bus_groups()`.
- **Wave 3 (P2):** `DreaminaAdapter` v2 엔벨로프/업로드/다운로드 · `paradigm_router`/`canvas_graph` 별칭·`PV-<cut>`·Newtake/ElevenLabs MCP 스키마 · `ps1_lowpoly_3d` · 2D/3D `LOOK.md` 중복·누수·`SCENE_RULE`·양성 치환·`PIN_PILL_ANIM2D_GUARDS`·`BN11` 기본 활성 · `external_3d.py` 화면비/`facing_deg`/BVH FPS/`P{i}.png` · `plate.py` FBX `BLOCKED` · `tts.py` ElevenLabs SFX · `audio_cue_coverage.py` 단편 스템 z-score · `shot_grammar.py` `INSERT`.
- **Wave 4 (P3):** `preflight.py` `blender`/`previs_host` · `STATUS.md` 재생성 · 부서 `SKILL.md` 및 레퍼런스 문서 동기화.

## 2. 최종 게이트 검증 결과

### 2.1 `--quick` (17/17 PASS)
| 게이트 | 결과 | 소요 시간 | 실측 요약 |
|---|---|---|---|
| `pre-pytest` | PASS | 167.1s | 1876 passed, 23 subtests passed |
| `prod-pytest` | PASS | 52.8s | 277 passed, 1 skipped |
| `basedpyright-prod` | PASS | 3.8s | 0 errors, 0 warnings, 0 notes |
| `basedpyright-post` | PASS | 7.2s | 0 errors, 0 warnings, 0 notes |
| `root-pytest` | PASS | 182.8s | 1249 passed, 6 warnings |
| `genre-kb-pytest` | PASS | 7.4s | 46 passed |
| `routing-contract` | PASS | 0.2s | OK (`duration_ms 175.994378`) |
| `caption-standalone` | PASS | 0.1s | 10/10 passed |
| `check-skills` | PASS | 1.5s | `check-skills video-preproduction-skills: OK` |
| `check-package-prod` | PASS | 0.3s | `check-package video-production-skills: OK` |
| `check-package-post` | PASS | 0.5s | `check-package video-postproduction-skills: OK` |
| `prompt-cards` | PASS | 2.2s | 641문장 검사, 실패 0 |
| `md-links` | PASS | 0.2s | 0 broken link(s) |
| `source-registry` | PASS | 0.1s | 0 error(s) |
| `render-evidence` | PASS | 0.4s | `render evidence is current` |
| `catalog-sync` | PASS | 0.3s | `cat-534798c` (11 categories, 139 items, 28 styles, 24 devices) |
| `gdk-build` | PASS | 0.6s | OK |

### 2.2 `--full` (3/3 PASS)
| 게이트 | 결과 | 소요 시간 | 실측 요약 |
|---|---|---|---|
| `caption-pytest` | PASS | 150.0s | 293 passed |
| `post-pytest` | PASS | 417.0s | 655 passed in 6 shards |
| `post-acceptance` | PASS | 0.3s | `check-acceptance video-postproduction-skills: OK` (실측 JUnit XML & SHA-256 스냅샷 갱신) |

- **총계:** **20/20 게이트 통과** (환경 의존 skip: `prod-pytest` 1건).
- **비고:** `scripts/production_audio_assets.py`에서 미구현 `music_route.plan_approved(root)` 호출을 제거해 `dur_val is None`일 때만 `set_duration()`을 호출하도록 수정한 뒤 전체 게이트를 재실행했다.
