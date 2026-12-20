# WO-DES77-2026-12-20 — 멀티모달 AI 프로덕션 통합 및 단계 경계 하드닝 작업지시서

- **정본 설계:** [DES-77](../../../video-preproduction-skills/docs/design/77-multimodal-ai-production-consolidation-and-pure-post-boundary.md)
- **연계 설계:** [DES-76](../../../video-preproduction-skills/docs/design/76-native-audio-default-voice-extraction-and-non-silent-video-contract.md)
- **목표:** "설계(Pre) → 모든 AI 미디어 생성(Pro: Wave 1 영상 + 보이스 추출 → Wave 2 음성·음악·SFX) → 순수 후반 편집·믹싱·납품(Post)" 경계 정립 및 전 단계 QA 결함 완결 패치

## Wave 1 — 멀티모달 AI 오디오 프로덕션 통합
- [ ] `references/backend-registry.yaml`: `ace-music`, `elevenlabs`, `newtake-tts`, `fish-audio-sfx` 등록
- [ ] `video-preproduction-skills/scripts/music_prompt.py`: `render_ace_music_spec`, 권위 길이(`pre:board:*`/`pre:animatic:*`/`production:*`/`post:picture_lock`), 보컬 OST 허용(`ace_music`/`dreamina_music`)
- [ ] `scripts/music_route.py`: `ace-music` 1순위 라우팅(`create_song`/`continue_score`), 기존 `gemflow` 패킷 호환 유지
- [ ] `scripts/backends/tts.py`: 멀티 백엔드(`fish-audio`, `typecast`, `voxcpm2-colab`, `elevenlabs`, `newtake`, `dreamina`), `narration` `execution_stage="production"`, `prepare_sfx_call`
- [ ] `scripts/production_audio_assets.py`: Wave 2 `plan`/`prepare`/`record`/`verify` (`48kHz` 스테레오 WAV 정규화 + 무음 차단)
- [ ] `cp2/credit_gate.py` & `scripts/credit_estimate.py`: `AP-MUS` 게이트, `cpp-dashboard` 실시간 잔액 조회, `bundle` 통합 요약
- [ ] `SKILL.md`, `references/phase-contract.md`, `references/postproduction-slot.md`, `references/music-gemflow.md`, 부서 `SKILL.md` 및 `scripts/stage_bridge.py` 동기화

## Wave 2 — 프리·프로 정합성 및 품질 게이트 보강
- [ ] `video-production-skills/production/canvas_graph.py`: `_AUDIO_ROLES` 확장, `t2v` 엣지 차단
- [ ] `video-preproduction-skills/scripts/cp2/prompt_assemble.py`: `canvas_node_map` 1:1 정렬, `sync_points` 주입, `REF-MUS-*` 예산, `allow_silent_override` 정리
- [ ] `video-preproduction-skills/scripts/prompt_lint.py`: `VPC07` 대소문자 구분(`silent footsteps` 오탐 제거)
- [ ] `video-preproduction-skills/scripts/cp2/prompt_compile.py` & `prompt_restructure.py`: Seedance `<...>` 화자 경계, KO 이중 `말한다`, `flow_r2v` 인라인 `SFX:`, `music_rhythm_ref` 슬롯 안내
- [ ] `scripts/extract_character_voices.py`: 거부 클립 배제, 파일명 보안, `60s` 상한, F0·길이 기반 `ready_for_fish_audio_clone`, `verify_manifest` 엄격화
- [ ] `video-production-skills/production/resolution_policy.py` & `quality.py`: `model_recommended_720p` 정책 및 QA5 비무음(`-inf` / `<= -55 dBFS`) 차단
- [ ] `scripts/project_pre_to_pro.py`: `_NAR_SPEAKER_RE`, 혼합 컷 대사 단위 분리, `_bare_pin` 예외 처리

## Wave 3 — 순수 포스트 인계, 48kHz 리샘플링 및 Fail-Closed 모델
- [ ] `scripts/project_pro_to_post.py`: `06_prompt/narration-plan-v1.json` 우선순위, `ready_for_fish_audio_clone` 가드, Wave 2 스템 자동 패킹, `cue-sheet.draft.json`, `native` 기본 폴백
- [ ] `video-postproduction-skills/postproduction/audio.py` & `finish_ops.py`: `32kHz`/`44.1kHz` → `48kHz` 스테레오 정규화(`assemble_sequence`, `encode_delivery`)
- [ ] `scripts/non_silent_video_gate.py`: `.m4v`/재귀 폴더(`08_final`, `09_makingof`), `-vn` 단일 패스, 98% 무음 우회(`NSV02`), 손상 파일(`NSV01`), 중첩 JSON(`NSV03`), 영문 `SILENT.` 탐지
- [ ] `video-postproduction-skills/postproduction/{common,edit_models,state_models}.py` + `schemas/*.json`: `Pin.relative_path`, `content_id_status="unknown"`, 중복 `audio_grants` 거부 및 스키마 동기화

## 검증
- [ ] `tests/test_des77_multimodal_production_and_pure_post.py` E2E 검증
- [ ] `basedpyright` (`prod`/`post`) 0 errors, `check_package.py` (`prod`/`post`) OK
- [ ] `python3 qa/run_gates.py --quick` `17/17` PASS 및 `origin/main` 푸시
