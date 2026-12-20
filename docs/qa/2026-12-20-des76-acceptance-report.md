# DES-76 인수 보고서 — 네이티브 오디오 기본값 · 캐릭터 보이스 추출 · 무음 영상 절대 금지

- **문서 ID:** `DES-76`
- **작업지시서:** [WO-DES76-2026-12-20](../superpowers/plans/2026-12-20-native-audio-voice-extract-non-silent-des76.md)
- **검증일:** 2026-12-20
- **결과:** **PASS (`17/17 gates passed`, 2차 교차모듈 QA 결함 10건 수정 · E2E `7/7` 통과)**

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

## 2. 2차 교차모듈 전체 QA 감사 및 수정 내역 (10건)

| # | 심각도 | 발견 모듈 | 결함 요약 | 수정 내용 |
|---|---|---|---|---|
| 1 | CRITICAL | `cp2/prompt_assemble.py` + `cp2/prompt_batch.py` | `NAR` 대사를 `narration-plan-v1.json`으로 이관할 때 `PBG03`이 보드 `dialogue` 열과 불일치로 실패 | `shot_dict['deferred_narration']` 기록 및 `_shot_dialogue()`에 `deferred_narration` 합산(발화·중복 충돌 차단) |
| 2 | CRITICAL | `scripts/prompt_lint.py` | `music_rhythm_ref`/`voice_sample`의 `bgm` 제외 문구(`복사하지 않는다`/`가져오지 않는다`/`Do not copy its bgm`)가 `L21` 오탐 유발 | `_REF_BGM_EXCLUSION` 추가 및 `_NEGATED_EN`/`_NEGATED_KO` 확장(`가져오지 않*`, `복사하지 않*`, `do not copy`) |
| 3 | CRITICAL | `cp2/prompt_assemble.py` + `prompt_lint.py` + `cp2/prompt_batch.py` | 혼합 캐스트·검증된 `model_facts` 환경에서 미참조 네이티브 화자(M1)가 `L22`/`PBG05` 에러로 차단 | `side['unreferenced_native_voices']` 명시 선언 시에만 `L22`/`PBG05` 면제(기존 미선언 차단 규칙 유지, 패킷 간 임의 변경은 `RUL` 없이 차단) |
| 4 | HIGH | `cp2/prompt_assemble.py` | 오프스크린 캐릭터 화자(`speakers_offscreen`)가 `characters_visible` 밖일 때 `REF-<CHR>-voice` 결속 누락 | `_resolve_gen_refplan`에 `ordered_voice_chrs`(`characters_visible` + `speakers_onscreen` + 비-`NAR` `speakers_offscreen` + 대본 화자) 도입 |
| 5 | HIGH | `cp2/prompt_assemble.py` | `_split_list()`가 `none(오프스크린)`/`none(온스크린)` 같은 주석형 빈값을 유효 토큰으로 통과시켜 `NAR` 분리가 누락 | `_split_list()`에서 `_base_id(s).lower() in ('none', 'n/a', 'tbd', '-')` 필터 적용 |
| 6 | HIGH | `cp2/prompt_assemble.py` | `_narration_char_voice_id()`가 `speakers_offscreen`의 `NAR(CHR-02)`를 탐색하지 못해 보이스 ID 추출 누락 | `_narration_char_voice_id()` 후보군에 `row.get('speakers_offscreen')` 추가 |
| 7 | HIGH | `cp2/prompt_assemble.py` | `CTY.map.json`/`LGT-01.map.json` 값이 이미 `Axis: `/`Light: `로 시작하면 `Axis: Axis: ...` 중복 접두어 생성 | `lines` 구성 직전 `re.sub(r'^Axis:\s*', ...)` / `re.sub(r'^Light:\s*', ...)` 중복 접두어 제거 |
| 8 | HIGH | `cp2/prompt_restructure.py` | 예산 압축(`fit_sections`) 단계에서 `body_fit()`이 `Sound:` 항목을 전량 누락 | Pass 1.5에서 예산 여유 시 샷당 간결한 `Sound: <첫 절>.` 보존 및 `body_fit()` 방출 |
| 9 | HIGH | `scripts/extract_character_voices.py` | 다중 화자·트림(`source_range.start/fps`)·보드 전역 시각(`board_time`) 오프셋 미반영 및 범위 초과 시 전체 파일 추출 오염 위험 | `_collect_take_metadata()` 트림 오프셋 반영, `overlap`/다중 화자 스킵, 보드→클립 로컬 시각 환산, 다중 컷 범위 초과 시 전체 폴백 차단 |
| 10 | MEDIUM-HIGH | `scripts/non_silent_video_gate.py` | `09_delivery/<bundle>/master/master.mov` 등 중첩·비-`.mp4` 산출물 누락 및 0개 파일 공허 통과 가능 | `.mp4/.mov/.mkv/.webm` 재귀 `rglob` 스캔(`.part.*` 제외), `pro` 단계에 한해 `requires_post_audio_bed` 중간 플레이트 예외 처리, `--require-videos` 옵션 추가 |

## 3. 검증 결과

- `python3 scripts/lint_code_registry.py check` → `OK: 0 error(s)` (`NSV01`–`NSV04`, `VPC07` 포함)
- `python3 scripts/design_doc_status_check.py check` → `OK: 0 error(s); legacy_unrecorded=0`
- `python3 qa/check_md_links.py` → `0 broken link(s)`
- `python3 -m pytest tests/test_des76_native_audio_voice_extract_and_nonsilent.py -q` → `7 passed in 2.85s` (혼합 화자+`NAR(CHR-02)`+`REF-MUS-01`+`L2/L5/L21/L22/L25-L28/VPC07`+`PBG01-PBG06`+`RP0-RP9`+`pre_to_pro`+`freeze_gmf`/`compile_state`+실제 `ffmpeg` 140Hz/245Hz 분리 추출+`pro_to_post` Fish Audio 자동 결속+중첩 `.mov/.mp4` 및 무음 변이 `NSV01` 탐지 E2E 포함)
- `python3 -m pytest video-preproduction-skills/tests/test_prompt_lint.py video-preproduction-skills/tests/test_prompt_batch.py video-preproduction-skills/tests/test_prompt_restructure.py -q` → `96 passed in 0.88s`
- `(cd video-production-skills && python3 -m pytest tests/test_canvas_graph.py -q)` → `6 passed in 0.06s`
- `(cd video-postproduction-skills && python3 -m pytest tests/test_finishing.py -q)` → `9 passed in 85.50s`
- `python3 qa/run_gates.py --quick` → **`17/17 gates passed`** (단일 연속 실행, 종료 코드 `0`):
  - `pre-pytest`: `1876 passed, 23 subtests passed` (`208.1s`)
  - `prod-pytest`: `277 passed, 1 skipped` (`66.9s`)
  - `basedpyright-prod` / `basedpyright-post`: `0 errors, 0 warnings, 0 notes`
  - `root-pytest`: `1201 passed, 6 warnings` (`174.2s`)
  - `genre-kb-pytest`: `46 passed`
  - `routing-contract`: PASS
  - `caption-standalone`: `10/10 passed`
  - `check-skills` / `check-package-prod` / `check-package-post`: `OK`
  - `prompt-cards`: `641문장 검사, 실패 0`
  - `md-links`: `0 broken link(s)`
  - `source-registry`: `0 error(s)`
  - `render-evidence`: `render evidence is current`
  - `catalog-sync`: `{"ok": true, "catalog_version": "cat-534798c"}`
  - `gdk-build`: PASS
  - (참고: 환경 의존 skip `prod-pytest: 1`)
