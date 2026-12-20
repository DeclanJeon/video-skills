# DES-76 작업지시서 — 네이티브 오디오 기본값 · 캐릭터 보이스 추출 · 무음 영상 절대 금지 패치

- **문서 ID:** `WO-DES76-2026-12-20`
- **설계 정본:** [DES-76](../../../video-preproduction-skills/docs/design/76-native-audio-default-voice-extraction-and-non-silent-video-contract.md)
- **작성일:** 2026-12-20
- **목표:** ① 별도 지시가 없으면 캐릭터 보이스·대사·SFX·VFX 효과음·호흡·리듬을 프로덕션 `native` 동시 생성 기본값으로 통일 ② `BGM/OST`와 `NAR`(나레이션)은 포스트프로덕션으로 자동 분리 인계 ③ 참조 음성·참조 음악을 프롬프트 슬롯 및 리듬 지시에 자동 반영 ④ 미참조 `native` 생성 캐릭터 보이스를 WAV로 자동 추출·보관(Fish Audio 캐릭터 나레이션 재사용) ⑤ 어떤 영상도 무음으로 추출되지 않도록 전 단계 차단 게이트(`NSV01`–`NSV04`, `VPC07`) 신설.

## 작업 목록

- [x] **Task 1 — 린트 코드 등록 (`references/lint-code-registry.csv`)**
  - `NSV01`–`NSV04`(소유: `scripts/non_silent_video_gate.py`), `VPC07`(소유: `video-preproduction-skills/scripts/prompt_lint.py`) 등록.
  - 검증: `python3 scripts/lint_code_registry.py check` (`0 error`).
- [x] **Task 2 — 설계 문서·작업지시서·핵심 `SKILL.md`/계약 정합화**
  - 대상 문서(10종): `SKILL.md`, `references/phase-contract.md`, `references/postproduction-slot.md`, `references/model-prompt-assembly-playbook.md`, `production-director/SKILL.md`, `sound-designer/SKILL.md`, `video-prompt-engineer/SKILL.md`, `production-supervisor/SKILL.md`, `video-postproduction-skills/SKILL.md`, `postproduction-supervisor/SKILL.md`.
  - `"separate"` 기본값 충돌 제거 및 `DES-76` 5대 원칙 명시.
- [x] **Task 3 — 참조 역할·멀티모달 슬롯(`RP9`)·참조 음악(`RP1`) 정비**
  - 파일: `video-preproduction-skills/scripts/cp2/references.py`, `cp2/prompt_dialects.py`, `scripts/refplan_check.py`.
  - `music_rhythm_ref`, `audio_ref` 역할 및 `rhythm`, `tempo`, `emotion`, `bgm` 속성 추가.
  - `RP6` 분리 구조(`voice_references` vs `references`) 보존. `RP9`에서 `image`/`video`/`audio` 모달리티별 `1..N` 슬롯 번호 검증.
  - `RP1`에서 일반 `MUS-*`는 `not_applicable` 유지, `music_rhythm_ref`+`bgm` 제외 선언 시만 참조 허용.
- [x] **Task 4 — 범용 프롬프트 조립기·컴파일러·린트 업그레이드**
  - 파일: `cp2/prompt_assemble.py`, `cp2/prompt_compile.py`, `scripts/prompt_lint.py`.
  - `non_silent_enforced=True` 기본 적용(`silent` 요청 시 `native` 강제 보정 + 경고).
  - `NAR` 대사 분리 → `06_prompt/narration-plan-v1.json` + `batch.json` 내 `narration_plan`.
  - `SND`/`VFX`/`MSC`/`cue-sheet`/보드 컬럼에서 컷별 `Sound:`(현장음+SFX+VFX 효과음+호흡) 및 `Rhythm:`을 `B5` 각 `Shot N`에 주입.
  - `REF-CHR-*-voice`/`speech-video`/`REF-MUS-*` 자동 슬롯 바인딩(`slot_budget.audio`/`videos` 실집계, `side.voice_references`, Dreamina `canvas_node_map`).
  - Seedance 2.6 컴파일 시 `B5` `Sound:`를 `<효과음/호흡>` 태그로 변환. `prompt_lint.py`에 `VPC07` 추가.
- [x] **Task 5 — 프리→프로 브릿지 & GMF 기본값 수정**
  - 파일: `scripts/project_pre_to_pro.py`, `scripts/generation_manifest.py`.
  - `audio_path` 기본값을 `"native"`로 변경(단 `Clip` Pydantic 기본값과 `clip_hash_payload`는 기존 해시 보존).
  - 미등록 `AMB`/`SFX` 큐는 `source_map.native_prompt_cues`로 통과.
  - `NAR` 대사를 `Shot.speech`에서 제외하고 `source_map.narration_plan`으로 이관.
  - `non_silent_enforced=True`인 `native` 클립은 `audio_required=True`로 설정.
- [x] **Task 6 — `CanvasGraph` 멀티모달 에셋 노드 변환 수정**
  - 파일: `video-production-skills/production/canvas_graph.py`.
  - `voice_references` 누락 보완 및 전 패러다임 오디오/비디오 참조 연결.
  - `dreamina_canvas`의 `node create audio`/`video`, `comfyui_graph`의 `LoadAudio`/`LoadVideo` 출력.
- [x] **Task 7 — 미참조 캐릭터 보이스 추출기 신설 및 `project_pro_to_post.py` 연결**
  - 신설: `scripts/extract_character_voices.py` (`extract` / `verify`).
  - 채택 `native` 발화 테이크에서 외부 보이스 참조가 없는 캐릭터 음성을 `07_takes/extracted_voices/<CHR-ID>/REF-<CHR-ID>-extracted-voice.wav` + `extracted-character-voices-v1.json`으로 추출(피크 `<= -55.0 dBFS` 차단, F0 중앙값 기록).
  - 수정: `scripts/project_pro_to_post.py`에서 `audio_path` 기본 `"native"`, 자동 보이스 추출 호출(디코드 가능 파일 대상), `narration_plan` 병합 및 캐릭터 보이스 나레이션에 추출 WAV 자동 결속(`09_delivery/narration-plan-v1.json`).
- [x] **Task 8 — 무음 영상 절대 금지 게이트 신설 · 하이브리드 클립 보완 · 브릿지 연결**
  - 신설: `scripts/non_silent_video_gate.py` (`check-video` / `check-project`, `NSV01`–`NSV04`).
  - 수정: `video-preproduction-skills/scripts/build_hybrid_clips.py` (`--ambient-bed`, `--room-tone-hz`, `requires_post_audio_bed`).
  - 수정: `scripts/stage_bridge.py` (`voice_policy` 확장 및 `P6`/`QA4`/`QA5`/`P7`/`QAF` 명령·게이트 연결).
- [x] **Task 9 — 전수 테스트 · 인수 보고서 · `DES-76` active 전이 · 17개 게이트 · 커밋**
  - 신설: `tests/test_des76_native_audio_voice_extract_and_nonsilent.py`.
  - 확장: `video-production-skills/tests/test_canvas_graph.py`.
  - 인수 보고서: `docs/qa/2026-12-20-des76-acceptance-report.md`.
  - 검증: `lint_code_registry.py check`, `design_doc_status_check.py index && check`, `qa/run_gates.py --quick` (`17/17`).
