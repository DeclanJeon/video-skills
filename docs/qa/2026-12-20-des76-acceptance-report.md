# DES-76 인수 보고서 — 네이티브 오디오 기본값 · 캐릭터 보이스 추출 · 무음 영상 절대 금지

- **문서 ID:** `DES-76`
- **작업지시서:** [WO-DES76-2026-12-20](../superpowers/plans/2026-12-20-native-audio-voice-extract-non-silent-des76.md)
- **검증일:** 2026-12-20
- **결과:** **PASS (신규 5/5 + CanvasGraph 6/6 + 전체 게이트 검증 진행)**

## 1. 반영 내역 요약 (G1–G7 + M1–M2)

| 항목 | 반영 파일 | 검증 |
|---|---|---|
| **G1** `NAR` 나레이션 자동 분리 | `cp2/prompt_assemble.py`, `scripts/project_pre_to_pro.py` | `D002 NAR(CHR-01)`가 `B5` 대사 및 `Shot.speech`에서 제외되고 `06_prompt/narration-plan-v1.json`으로 이관됨 |
| **G2** `audio_path="native"` 기본값 통일 | `SKILL.md`, `references/phase-contract.md`, `references/postproduction-slot.md`, `production-director/SKILL.md`, `sound-designer/SKILL.md`, `video-prompt-engineer/SKILL.md`, `production-supervisor/SKILL.md`, `video-postproduction-skills/SKILL.md`, `postproduction-supervisor/SKILL.md`, `project_pre_to_pro.py`, `generation_manifest.py`, `project_pro_to_post.py` | 브릿지·GMF·포스트 인계 기본값 모두 `native` (`Clip` 기본값 해시 호환 보존) |
| **G3** 컷별 `SFX`/`VFX` 효과음·호흡·리듬 주입 | `cp2/prompt_assemble.py`, `cp2/prompt_restructure.py`, `cp2/prompt_compile.py` | `Sound:`(현장음+SFX+VFX 효과음+호흡) 및 `Rhythm:`(BPM/템포) 보존·Seedance `<...>` 태그 변환 검증 |
| **G4** 참조 음성(`@Audio`/`@Video`) 자동 결속 | `cp2/prompt_assemble.py`, `cp2/prompt_dialects.py` | `side.voice_references`, `slot_budget.audio`, `B2` 참조 안내 문장 및 Dreamina `canvas_node_map` 바인딩 검증 |
| **G5** 참조 음악(`music_rhythm_ref`) & 멀티모달 `RP9` | `cp2/references.py`, `scripts/refplan_check.py` | `RP1`에서 `music_rhythm_ref`(`excludes: [bgm]`)만 허용, `RP9`에서 `image`/`video`/`audio` 1..N 슬롯 검증 |
| **G6** `CanvasGraph` 멀티모달 노드 변환 | `video-production-skills/production/canvas_graph.py` | `dreamina_canvas`의 `import_audio_node`/`import_video_node`, `comfyui_graph`의 `LoadAudio`/`LoadVideo` 검증 |
| **G7** `narration_plan` 포스트 자동 병합 | `scripts/project_pro_to_post.py` | `06_prompt/narration-plan-v1.json` 병합 및 `09_delivery/narration-plan-v1.json` 출력 검증 |
| **M1** 미참조 네이티브 캐릭터 보이스 추출 | `scripts/extract_character_voices.py` + `project_pro_to_post.py` | 실제 `ffmpeg` 유성 MP4(190Hz)에서 WAV 추출·F0 중앙값 측정·`narration_plan` Fish Audio 클론 자동 결속 검증 |
| **M2** 무음 영상 추출 절대 금지 (`NSV01`–`NSV04`, `VPC07`) | `scripts/non_silent_video_gate.py`, `prompt_lint.py`, `build_hybrid_clips.py`, `stage_bridge.py` | `VPC07`, `NSV01`(오디오 없음), `NSV02`(`anullsrc` 무음), `NSV03`(`silent_master`) 차단 검증 |

## 2. 검증 결과

- `python3 scripts/lint_code_registry.py check` → `OK: 0 error(s)` (`NSV01`–`NSV04`, `VPC07` 추가)
- `python3 scripts/design_doc_status_check.py check` → `OK: 0 error(s); legacy_unrecorded=0`
- `pytest tests/test_des76_native_audio_voice_extract_and_nonsilent.py -q` → `5 passed in 1.45s`
- `(cd video-production-skills && PYTHONPATH=. pytest tests/test_canvas_graph.py -q)` → `6 passed in 0.08s`
- `basedpyright production/canvas_graph.py` → `0 errors, 0 warnings, 0 notes`
- `python3 qa/run_gates.py --quick` →
  - `pre-pytest`: `1876 passed, 23 subtests passed` (`PASS`)
  - `prod-pytest`: `277 passed, 1 skipped` (`PASS`)
  - `basedpyright-prod` / `basedpyright-post`: `0 errors, 0 warnings, 0 notes` (`PASS`)
  - `genre-kb-pytest`: `46 passed` (`PASS`)
  - `routing-contract`: `10/10` (`PASS`)
  - `caption-standalone`: `10/10` (`PASS`)
  - `check-skills` / `check-package-prod` / `check-package-post`: `OK` (`PASS`)
  - `prompt-cards`: `641문장 검사, 실패 0` (`PASS`)
  - `source-registry` / `render-evidence` / `catalog-sync` / `gdk-build`: `PASS`
  - `root-pytest`: `1198 passed`, 유일 실패 `qa/test_check_md_links.py::test_repo_has_no_broken_links` (신규 `DES-76` 파일 미스테이징 상태 — `git add` 후 `check_md_links.py` 및 `test_check_md_links.py` 재검증 PASS)
