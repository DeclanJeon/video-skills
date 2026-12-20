# DES-77 — 멀티모달 AI 프로덕션 통합 및 순수 포스트프로덕션 경계 계약

- **문서 ID:** `DES-77` · **버전:** `r1` · **작성일:** 2026-12-20
- 상태: `active`
- **상위/연계 계약:** [DES-07](07-video-prompt-spec.md) · [DES-11](11-sound-sourcing-integration.md) · [DES-36](36-preproduction-completeness-contract.md) · [DES-37](37-generation-manifest-and-reference-plan.md) · [DES-38](38-music-prompt-and-gemflow-routing.md) · [DES-47](47-provider-doc-sync-and-model-prompt-compiler.md) · [DES-76](76-native-audio-default-voice-extraction-and-non-silent-video-contract.md)
- **적용 부서:** `production-director`, `sound-designer`, `video-prompt-engineer`, `production-supervisor`, `generation-operator`, `take-reviewer`, `postproduction-supervisor`, `sound-editor-mixer`, `finishing-operator`, `postproduction-qa`

## 1. 배경 및 목표

`DES-76` 이후 단계별 QA 감사에서 가장 큰 구조적 경계 불일치가 확인되었다. 기존 구조는 프로덕션(`video-production-skills`)을 "AI 영상만 생성하는 단계"로 좁게 정의해 AI 생성 작업이 3개 단계에 분산되어 있었고(`P5`/`P5B_VOICE` → `GEN` 영상만 → `P7` 포스트에서 AI 음악·나레이션 생성), 음악 라우터(`music_route.py`)는 제거된 `gemflow` MCP 단독에 고정되어 있었다.

`DES-77`은 **3단계 책임을 Studio 원칙으로 단일화**한다.

1. **프리프로덕션 (설계·프롬프트 동결):** 기획·대본·바이블·콘티·애니매틱(`ANIM`)과 **모든 AI 생성 명세 동결**(`VPR` 영상, `narration-plan-v1.json`/`APR` 음성, `MPR` 음악[보드/애니매틱 길이 및 선택적 보컬 OST 지원], `SPR` 보강 AI SFX) 및 통합 멀티모달 크레딧 고지(`AP-VID`, `AP-IMG`, `AP-AUD`, `AP-MUS`).
2. **프로덕션 (모든 AI 미디어 생성·추출·QA):**
   - **Wave 1:** AI 영상 생성(`audio_path="native"` 기본 — 캐릭터 보이스·대사·현장음·SFX·VFX 효과음·호흡·리듬 동시 생성) + 미참조 네이티브 캐릭터 보이스 추출(`scripts/extract_character_voices.py`, Fish Audio 클론 품질 검증 포함).
   - **Wave 2:** AI 음성/나레이션 합성(`Fish Audio` 클론, `Typecast`, `ElevenLabs`, `Newtake`, `Dreamina`), AI 음악/OST 생성(**`ace-music` MCP 1순위**, `Dreamina`/레거시 `gemflow` 폴백), 보강 AI SFX 생성(`Fish Audio` `generate_sound_effect`, `ElevenLabs`). 오케스트레이션은 `scripts/production_audio_assets.py`가 담당하고 검증된 `48kHz` 스테레오 비무음 WAV 스템을 `07_takes/audio_stems/`에 저장한다.
   - **QA5 / G5:** 영상 테이크와 모든 생성 오디오 스템이 무음 게이트(`NSV01`–`NSV04`)를 통과한 뒤 인계한다.
3. **포스트프로덕션 (순수 비생성 편집·믹싱·납품):** 외부 생성형 AI API 호출 0건. 프로덕션에서 넘겨받은 영상 + `VO`/`MX`/`FX` 스템(`project_pro_to_post.py` 자동 패킹)으로 `1080p` 업스케일, `48kHz` 리샘플링 및 다중 트랙 믹싱(`DX_FX` + `VO` + `MX` `-6 LU` 덕킹 + 룸톤 J/L컷), 색보정, 자막, Fail-Closed 권리/경로 검증, 무음 차단 및 로컬 납품을 수행한다.

## 2. 핵심 계약 변경 요약

### 2.1 Wave 1 — 멀티모달 AI 오디오 프로덕션 통합
- **백엔드 레지스트리:** `references/backend-registry.yaml`에 `ace-music`(1순위 음악, `canonical: true`), `elevenlabs`, `newtake-tts`, `fish-audio-sfx`(`canonical: true`)를 등록한다.
- **음악 프롬프트 & 라우팅:** `music_prompt.py`는 `providers.ace_music`/`dreamina_music`/`gemflow`를 지원하고, 보드/애니매틱 권위 소스(`pre:board:*`, `pre:animatic:*`, `production:*`, `post:picture_lock`)의 `target_duration_s`와 `ace_music`/`dreamina_music` 보컬 OST를 허용한다. `scripts/music_route.py`는 `ace_music` (`mcp__ace-music__create_song` / `continue_score`)을 1순위로 라우팅하되 기존 `gemflow` 패킷 호환성을 유지한다.
- **음성/SFX 라우팅 & 실행:** `scripts/backends/tts.py`는 `fish-audio`, `typecast`, `voxcpm2-colab`, `elevenlabs`, `newtake`, `dreamina`와 `sfx-job/1`(`fish-audio`/`elevenlabs`)을 지원하며, `resolve_voice_backend("narration")`은 `execution_stage="production"`, `mix_stage="postproduction"`, `tts_fallback`을 반환한다. `scripts/production_audio_assets.py`(`plan`/`prepare`/`record`/`verify`)가 Wave 2 스템을 관리한다.
- **통합 크레딧 게이트:** `cp2/credit_gate.py` `GATES`에 `AP-MUS`를 추가하고, `~/.config/cpp-dashboard/state.json` 실시간 잔액 조회 및 `scripts/credit_estimate.py bundle` 통합 요약을 제공한다.

### 2.2 Wave 2 — 프리·프로 정합성 및 품질 게이트 보강
- **`CanvasGraph` / `prompt_assemble.py`:** `_AUDIO_ROLES`에 `music_rhythm_ref`, `audio_ambience_ref`를 추가하고, `t2v` 모드에서 모든 미디어/음성 엣지를 차단하며, `canvas_node_map` 할당 순서를 `refplan["elements"]`와 1:1 일치시킨다. `sync_points`를 컷별 `Rhythm:` 줄에 주입하고 `group_cuts_into_gens()`에서 `REF-MUS-*` 슬롯 예산을 반영하며 `allow_silent_override` 시 `Sound:`/`Rhythm:` 출력을 억제한다.
- **`VPC07` 정밀화:** 대문자 `SILENT` 및 명시적 `no audio`/`without audio`/`mute output`/`무음 컷`만 차단해 `"silent footsteps"` 같은 정상 영어 산문 오탐을 제거한다.
- **Seedance/Veo 컴파일 보정:** `_seedance_format_shot_sfx()`가 화자/오프스크린 구문을 `<...>` 태그로 삼키지 않도록 경계를 보강하고, KO 이중 `말한다`를 정리하며, `flow_r2v` 인라인 `Sound:` → `SFX:` 변환 및 `plain_slot_lines()` `music_rhythm_ref` 문구를 수정한다.
- **보이스 추출 품질 검증:** `scripts/extract_character_voices.py`는 거부 전용 클립을 제외하고 파일명을 정규화하며 `60s` 상한(최고 피크 단독 구간 우선) 및 `median_f0_hz != None`·`1.5s <= duration <= 270.0s` 조건으로 `ready_for_fish_audio_clone`을 산출한다.
- **해상도 & QA5 비무음:** `production/resolution_policy.py`는 `model_native_min_720p`/`multishot_consistency` 예외와 `model_recommended_720p` 정책을 지원하고, `production/quality.py`는 `-inf` 피크 파싱 및 `req_audio=True` 시 `<= -55.0 dBFS` 무음 테이크를 차단한다.
- **혼합 컷 커버리지:** `scripts/project_pre_to_pro.py`는 `_NAR_SPEAKER_RE`로 `NARRATOR`/`내레이션`/`해설`을 처리하고 온스크린 대사 + `NAR` 혼합 컷을 대사 단위로 분리한다.

### 2.3 Wave 3 — 순수 포스트 인계, 48kHz 리샘플링 및 Fail-Closed 모델
- **`project_pro_to_post.py`:** `06_prompt/narration-plan-v1.json`을 구식 `source_map["narration_plan"]`보다 우선 적용하고, `ready_for_fish_audio_clone` 검증을 통과한 추출 WAV만 결속하며, `07_takes/audio_stems/generated-audio-stems-v1.json`의 `VO`/`MX`/`FX` 스템을 `IntakeRequest.stems`로 자동 패킹하고 `cue-sheet.draft.json`을 생성한다.
- **48kHz 정규화:** `postproduction/audio.py` `native_seam_crossfade_filter` 및 `finish_ops.py` `assemble_sequence`/`encode_delivery(mix_audio=True)`가 `32kHz`(`Seedance 2.6 Flash`)·`44.1kHz`·`48kHz` 혼용 소스를 `48kHz` 스테레오로 정규화한 뒤 결합한다.
- **비무음 게이트 완결:** `scripts/non_silent_video_gate.py`는 `.m4v` 포함 재귀 스캔(`08_final`/`09_makingof` 포함), `-vn` 단일 패스 `volumedetect+silencedetect`, 1샘플 클릭 후 98% 무음 우회(`NSV02`), 손상 파일/도구 부재 차단(`NSV01`), 중첩 JSON `silent_master`/`insert_silence` 및 영문 `"SILENT. Nobody speaks"` 탐지를 수행한다.
- **Fail-Closed 경계 모델:** `Pin.relative_path`가 `"./"`, `"sub/"`, `"a/./b"`, `"a//b"`를 거부하고, `AudioRightsGrant.content_id_status` 기본값을 `"unknown"`으로 잠그며, `EditAuthority` 및 `PostState`가 중복 `audio_grants` `id`/`stem_id`를 거부한다.

## 승인 기록

| 날짜 | 전이 | 승인자 | 근거 | 비고 |
|---|---|---|---|---|
| 2026-12-20 | (신규) → `draft` | agent(agy) | 전 단계(Pre/Pro/Post) QA 감사에서 AI 생성 3단계 분산 및 `gemflow` 단독 교착 식별 | |
| 2026-12-20 | `draft` → `review` | agent(agy) | `music_prompt`, `music_route`, `tts`, `credit_gate`, `canvas_graph`, `resolution_policy`, `finish_ops`, `non_silent_video_gate` 코드 대조 완료 | |
| 2026-12-20 | `review` → `approved` | user | 사용자 승인("응 진행해줘" — DES-77 3-Wave 통합 아키텍처 제안 승인) | 작업지시서 `docs/superpowers/plans/2026-12-20-multimodal-ai-production-consolidation-des77.md` 기준 구현 |
| 2026-12-20 | `approved` → `active` | agent(agy) | 구현 및 검증 완료: `docs/qa/2026-12-20-des77-acceptance-report.md` (`17/17 gates passed`) | |
