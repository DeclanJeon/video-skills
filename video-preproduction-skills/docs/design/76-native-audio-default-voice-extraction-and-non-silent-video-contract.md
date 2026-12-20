# DES-76 — 네이티브 오디오 기본값, 캐릭터 보이스 추출 및 무음 영상 금지 계약

- **문서 ID:** `DES-76` · **버전:** `draft-r1` · **작성일:** 2026-12-20
- 상태: `active`
- **상위/연계 계약:** [DES-07](07-video-prompt-spec.md) · [DES-11](11-sound-sourcing-integration.md) · [DES-37](37-generation-manifest-and-reference-plan.md) · [DES-38](38-music-prompt-and-gemflow-routing.md) · [DES-47](47-provider-doc-sync-and-model-prompt-compiler.md) · [DES-49](49-reference-planner.md) · [DES-59](59-music-score-map-and-score-audit.md) · [DES-68](68-sonic-dramaturgy-and-listening-qa-contract.md)
- **적용 부서:** `production-director`, `sound-designer`, `video-prompt-engineer`, `production-supervisor`, `take-reviewer`, `postproduction-supervisor`, `sound-editor-mixer`, `finishing-operator`, `postproduction-qa`

## 1. 문제 진단 (7대 코드 결함 + 2대 신규 불변 원칙)

2026-12-20 전 단계 코드 대조 감사에서 다음 7가지 불일치·결함과 2가지 신규 의무 원칙이 확인되었다.

| 구분 | 단계 | 현상 (기존 코드) | 영향 |
|---|---|---|---|
| **G1** | 프리 P6 · 브릿지 | `NAR`(내레이션/해설) 대사가 포스트로 분리되지 않고 `B5` 영상 프롬프트 발화 지시와 `Shot.speech`에 섞여 들어감 | 영상 모델이 나레이션을 직접 읽거나 화면 속 인물의 입을 부자연스럽게 제어함 |
| **G2** | 프리→프로 · 프로 | `prompt_assemble.py` 기본값은 `native`이나 `project_pre_to_pro.py`·`generation_manifest.py`·`models.py`·`project_pro_to_post.py` 기본값은 `separate`이며 문서 간 표현도 충돌 | 헤더 생략 시 프로덕션이 외부 오디오 모드로 뒤집힘 |
| **G3** | 프리 P6 · 브릿지 | 보드의 컷별 `ambience`, `sfx`, `vfx` 효과음, 캐릭터 호흡, 리듬 지시가 `B5` 각 `Shot N` 본문에서 누락되고, `project_pre_to_pro.py`는 미등록 `SFX-*`/`AMB-*`를 파일 누락으로 차단 | 컷별 SFX·VFX 타격음·호흡·리듬이 영상과 동시 생성되지 않거나 투영 단계에서 막힘 |
| **G4** | 프리 P6 | `prompt_assemble.py`가 `slot_budget.audio=0`, `voice_references={}`로 고정되어 `REF-CHR-*-voice`/`speech-video`가 자동 결속되지 않음 | 참조 음성이 있어도 `@Audio 1` 바인딩과 제외 규칙이 빠짐 |
| **G5** | 프리 P6 · 린터 | `prompt_dialects.py`에만 `audio_ref`/`bgm_ref`가 존재하고 `references.py`·`refplan_check.py`(`RP1`/`RP9`)가 오디오/비디오 업로드 및 참조 음악 리듬 바인딩을 차단 | 참조 음악이 주어져도 BPM·비트·호흡 동기화 및 리듬 참조를 쓰지 못함 |
| **G6** | 프로 캔버스 | `canvas_graph.py`의 `dreamina_canvas`는 `image` 노드만 생성하고 `comfyui_graph`는 모든 에셋을 `LoadImage`로 변환 | 오디오/비디오 참조 에셋 연결 시 빈 노드 또는 잘못된 노드 생성 |
| **G7** | 프로→포스트 | 프리에서 확정한 `narration_plan`이 `project_pro_to_post.py`로 자동 병합·전달되지 않음 | 포스트 나레이션 합성 단계에서 수동 입력 필요 |
| **M1** | 프로→포스트 (신규) | 외부 보이스 참조 없이 영상 모델이 자체 생성한 캐릭터 보이스를 추출·보관하는 표준 도구가 없음 | 해당 캐릭터 보이스를 Fish Audio로 복제해 나레이션·후속 회차에 재사용할 수 없음 |
| **M2** | 전 단계 (신규) | `audio_path=silent`, `no audio`, `silent_master`, `anullsrc` 데드 트랙 등 무음 영상 생성·추출 차단 게이트가 부재 | 무음 또는实质 무음(`<= -55 dBFS`) 영상이 추출·납품될 위험 |

## 2. 결정 및 불변 계약

### 2.1 네이티브 오디오 기본값 (`audio_path = "native"`)

1. **별도 지시 없으면 전 구간 `native` 기본값:** 캐릭터 보이스, 대사, 씬/컷/테이크별 현장음(`ambience`), `SFX`, `VFX` 연동 효과음, 인물 호흡(`breathing`), 액션/컷 리듬(`rhythm`)은 **프로덕션 영상 생성 시 영상과 함께 동시 생성(`audio_path="native"`)**한다.
2. **포스트프로덕션 전담 영역:** 비다이제틱 **`BGM`/`OST`(`MUS-*`)** 와 **나레이션(`NAR`)** 구간만 포스트프로덕션에서 실행한다(프리는 구간·목소리·출처·톤만 잠근다).
3. **`separate` 전환 조건 축소:** "다중 컷 화자 + 보이스 클론 미지원"이라는 이유만으로 자동 `separate` 강등하지 않는다. `separate` 또는 `hybrid` 전환은 ① 사용자 명시 지시, ② 모델 자체가 오디오 생성 미지원(`native_audio=false`), ③ `unwanted_bgm` 2회 연속 등 검증된 실패 폴백일 때만 허용한다.
4. **하위호환 해시 보존:** `video-production-skills/production/models.py`의 `Clip` 기본값 직렬화 payload(`clip_hash_payload`)는 기존 `examples/authority.json` 해시 안정성을 위해 유지하되, 브릿지(`project_pre_to_pro.py`, `generation_manifest.py`, `project_pro_to_post.py`)의 기본값과 `non_silent_enforced=true` 시 `audio_required=True` 설정을 `native`로 통일한다.

### 2.2 나레이션(`NAR`) 자동 분리 및 `narration-plan-v1.json`

1. 프리 `prompt_assemble.py`와 `project_pre_to_pro.py`는 화자가 `NAR` / `NARRATOR` / `내레이션` / `해설`(또는 `speakers_offscreen=["NAR"]`이고 온스크린 화자가 비어 있는 컷)인 `Dnnn` 대사를 영상 모델 발화 지시(`B5` 대사 줄 및 `Shot.speech`)에서 분리한다.
2. 분리된 구간은 `06_prompt/narration-plan-v1.json` 및 `production-source-map-v1.json`의 `narration_plan`으로 기록한다(`format: "narration-plan/1"`, `design_stage: "preproduction"`, `execution_stage: "postproduction"`, `default_tts_backend: "typecast"`, `voice_clone_backend: "fish-audio"`).
3. 나레이션이 깔리는 컷이라도 **영상 자체는 절대 무음이 아니다.** 해당 컷의 `B5`에는 인물 호흡·룸톤·발소리·사물 마찰·`VFX` 효과음을 `Sound:` 줄로 채워 `native` 생성한다.

### 2.3 컷별 `SFX` · `VFX` 효과음 · 호흡 · 리듬 프롬프트 주입

1. `prompt_assemble.py`는 `02_bible/SND.md`, `02_bible/VFX-*.md`/`03_conti/VFX-*.md`, `02_bible/MSC-*.map.json`, `cue-sheet.json`, 보드 컬럼(`sfx`, `ambience`, `vfx`, `breathing`, `rhythm`, `tempo`, `sound_rule`, `performance`)에서 컷별 사운드·호흡·리듬 단서를 수집한다.
2. `B5`의 각 `Shot N`은 `audio_path != "separate"`일 때 **`Sound:`** 줄(현장음 + 물리/VFX 효과음 + 인물 호흡)을 항상 포함하고, BPM/싱크/템포 정보가 있으면 **`Rhythm:`** 줄을 포함한다.
3. Seedance 2.6(`angle_brackets`) 컴파일 시 `B5` 각 샷의 `Sound:` 줄은 `<효과음/호흡>` 기호로 변환되고, Veo/Flow(`flow_r2v`)에서는 `Ambient:`/`SFX:` 구조로 직렬화된다.
4. `project_pre_to_pro.py`는 `ledger.json`에 별도 오디오 파일로 등록되지 않은 보드 `ambience`/`sfx` 큐를 누락 에러로 막지 않고 `source_map.native_prompt_cues`에 기록해 모델 네이티브 생성을 허용한다.

### 2.4 참조 음성 및 참조 음악 바인딩 (`RP1` / `RP6` / `RP9`)

1. **캐릭터 보이스/참조 음성:** `REF-CHR-NN-voice`(또는 `REF-CHR-NN-extracted-voice`)가 있으면 `refplan`에 `role: "voice_sample"`(`kind: "audio"`, `imports: ["audio_voice", "emotion", "tempo"]`, `excludes: ["bgm", "background"]`), `side.voice_references[CHR-NN]`, `slot_budget.audio`를 자동 기록하고 `@Audio K` / `[Audio K]` / `<<<audio_k>>>` 바인딩 및 제외 문장을 생성한다. `REF-CHR-NN-speech-video`도 `role: "speech_video"`(`kind: "video"`)로 동일하게 처리한다.
2. **참조 음악(`music_rhythm_ref`):** 일반 `MUS-*` BGM 본편 생성은 계속 금지(`not_applicable`, `post_only`)하되, 사용자가 명시한 참조 음악(`REF-MUS-*` 또는 `header.music_reference`)이 있을 때만 `role: "music_rhythm_ref"`(`delivery: "reference"`, `imports: ["rhythm", "tempo"]`, `excludes: ["bgm"]`)로 리듬/템포 참조 슬롯을 열고 `MSC`/`cue-sheet`의 BPM·`sync_point_s`·`tempo_groove`를 `B5` 리듬 지시에 반영한다.
3. **`RP9` 멀티모달 업로드 순서:** `image` / `video` / `audio` 각 모달리티별 `1..N` 연속 슬롯 번호를 검증한다.
4. **`CanvasGraph` 멀티모달 변환:** `dreamina_canvas`는 `image`/`audio`/`video` 각 타입별 `node create <kind>` 명령을 생성하고, `comfyui_graph`는 `LoadImage`/`LoadAudio`/`LoadVideo` 노드를 정확히 생성한다.

### 2.5 네이티브 생성 캐릭터 보이스 추출 (`scripts/extract_character_voices.py`)

1. 외부 보이스 참조(`REF-CHR-*-voice`) 없이 **영상 모델이 자체(`native`) 생성한 캐릭터 보이스**가 있는 채택 테이크는, 포스트 인계 전후에 반드시 캐릭터별 클린 음성 샘플로 추출·보관한다.
2. 산출 위치:
   - 컷별 구간 WAV: `07_takes/extracted_voices/<CHR-ID>/<CHR-ID>_<CLIP>_<Dnnn>.wav` (`48000 Hz`, `pcm_s16le`, `highpass=f=80,lowpass=f=12000`)
   - 대표 클린 샘플: `07_takes/extracted_voices/<CHR-ID>/REF-<CHR-ID>-extracted-voice.wav`
   - 매니페스트: `07_takes/extracted_voices/extracted-character-voices-v1.json` (`character_id`, `canonical_wav`, `sha256`, `duration_s`, `peak_db`, `median_f0_hz`, `source_clips`, `dialogue_ids`, `ready_for_fish_audio_clone`)
3. 추출된 샘플이 실질 무음(`max_volume <= -55.0 dBFS`)이면 실패로 처리하며 매니페스트에 정상 등록하지 않는다.
4. `project_pro_to_post.py`는 디코드 가능한 채택 `native` 발화 테이크가 있으면 자동으로 추출기를 호출하고, `narration_plan` 내 특정 캐릭터 보이스 나레이션(`character_voice_id == "CHR-NN"`)에 외부 `voice_ref`가 없으면 추출된 `REF-<CHR-NN>-extracted-voice.wav`를 Fish Audio `voice_clone` 소스로 자동 결속해 `09_delivery/narration-plan-v1.json`을 출력한다.

### 2.6 무음 영상 추출 절대 금지 (`scripts/non_silent_video_gate.py`)

**어떠한 경우에도 무음(오디오 스트림 부재 또는 실질 무음 `peak <= -55.0 dBFS`)으로 생성·추출·납품되는 영상이 있어서는 안 된다.**

| 코드 | 심각도 | 검사 대상 | 의미 |
|---|---|---|---|
| `NSV01` | `error` | 테이크/중간/최종 MP4 | 오디오 스트림 자체가 없음 (`has_audio == false`) |
| `NSV02` | `error` | 테이크/중간/최종 MP4 | 오디오 스트림이 있으나 피크 음량이 임계값(`-55.0 dBFS`) 이하인 실질 무음 |
| `NSV03` | `error` | 프롬프트/페이로드/피니싱 설정 | `audio_path="silent"`, `no audio`, `silent_master`, `audio_policy="none"` 등 무음 영상 출력 지시 |
| `NSV04` | `warning` | 테이크/최종 MP4 | 영상 내부에 비의도적 장시간 데드 사일런스 드롭아웃(`>= 2.5s`) 존재 |
| `VPC07` | `error` | `prompt_lint.py` | `non_silent_enforced=true` 패킷에서 `silent`/`no audio`/`무음 컷` 지시 검출 |

- `prompt_assemble.py`는 `non_silent_enforced=True`를 기본값으로 적용해 `audio_path="silent"` 요청을 `native`(룸톤·호흡·물리 효과음)로 강제 보정하고 경고를 남긴다.
- `build_hybrid_clips.py`는 중간 `still_motion` 클립을 `--ambient-bed` 또는 룸톤 옵션으로 생성하거나, 포스트 오디오 베드 결합 필수 플래그(`requires_post_audio_bed: true`)를 매니페스트에 기록해 최종 납품본이 절대 무음이 되지 않게 보장한다.

## 3. 완료 기준

1. 린트 코드 `NSV01`–`NSV04`, `VPC07`이 `references/lint-code-registry.csv`에 등록되고 `lint_code_registry.py check`가 `0 error`다.
2. `DES-76` 및 작업지시서가 작성되고, 10개 핵심 `SKILL.md`/계약 문서의 기본 오디오 정책 모순이 제거되었다.
3. G1–G7 및 M1–M2 구현과 단위·통합(실제 `ffmpeg` 합성 영상 추출 및 무음 차단 포함) 테스트가 통과한다.
4. `qa/run_gates.py --quick` `17/17` 및 `design_doc_status_check.py check` `0 error` 달성 후 `docs/qa/2026-12-20-des76-acceptance-report.md` 근거로 `active` 전이한다.

## 승인 기록

| 날짜 | 전이 | 승인자 | 근거 | 비고 |
|---|---|---|---|---|
| 2026-12-20 | (신규) → `draft` | agent(agy) | 사용자 감사 요청 후 7대 코드 결함(G1~G7) 및 신규 2대 원칙(M1 캐릭터 보이스 추출, M2 무음 영상 금지) 정리 | |
| 2026-12-20 | `draft` → `review` | agent(agy) | 전 단계 실제 코드 대조(`prompt_assemble`, `project_pre_to_pro`, `generation_manifest`, `canvas_graph`, `refplan_check`, `project_pro_to_post`, `finish_ops`) 완료 | |
| 2026-12-20 | `review` → `approved` | user | 사용자 지시: "이 내용과 위 내용들을 문서에 기록해두고 작업지시서를 작성해서 누락된 부분들과 보완,개선해야될 것들을 패치작업을 진행하자. 그리고 여떤 영상의 경우에도 무음으로 추출되는 영상은 없어야한다." | 작업지시서 `docs/superpowers/plans/2026-12-20-native-audio-voice-extract-non-silent-des76.md` 기준 구현 진행 |
| 2026-12-20 | `approved` → `active` | agent(agy) | 구현 및 검증 완료: `docs/qa/2026-12-20-des76-acceptance-report.md` (`lint_code_registry` 0 error, `test_des76` 5/5, `test_canvas_graph` 6/6) | |
