# DES-78: Sound Design End-to-End Integrity, Sync Math, MCP Schema Alignment & Single-Parser Governance

- 상태: `active`
- 작성일: 2026-12-20
- 상위 기준: [DES-38](38-music-prompt-and-gemflow-routing.md), [DES-68](68-sonic-dramaturgy-and-listening-qa-contract.md), [DES-76](76-native-audio-default-voice-extraction-and-non-silent-video-contract.md), [DES-77](77-multimodal-ai-production-consolidation-and-pure-post-boundary.md)

## 승인 기록

| 날짜 | 전이 | 승인자 | 근거 | 비고 |
|---|---|---|---|---|
| 2026-12-20 | (신규) → `draft` | agent(agy) | 사운드 디자인 전수 QA(Pre/Pro/Post/루트 도구) 결함 도출 | |
| 2026-12-20 | `draft` → `review` | agent(agy) | 실제 MCP 스키마 및 `ffmpeg` 검증 기반 3-Wave 패치 설계 | |
| 2026-12-20 | `review` → `approved` | user | 사용자 승인("응 좋아 진행해") | |
| 2026-12-20 | `approved` → `active` | agent(agy) | Wave 1~3 구현 및 수용 리포트(`docs/qa/2026-12-20-des78-acceptance-report.md`) 검증 완료 | |

## 목표

1. **Wave 1 — 크래시 · 승인 우회 · MCP 스키마 · A/V 싱크 복구**
   - `scripts/production_audio_assets.py`: `VO-{idx:s}` 크래시 수정, `"AP-AUD approved"` 임의 날조 제거(승인 미지정 시 fail-closed), `dreamina`/`voxcpm2-colab`/미지 백엔드 오라우팅 차단, `_safe_stem_id` 전 단계 적용, `src != dst` + 원자적 임시파일 쓰기, `ready_for_fish_audio_clone` fail-closed(`False` 기본), `plan` 시 `MPR` 임의 덮어쓰기 방지, `+inf` 클리핑 오류 분리, `verify_audio_assets` 경로 격리 및 비트심도/클리핑 검증.
   - `scripts/music_route.py`: `ace-music` `create_song`(`style`/`duration_sec`/`lyrics`/`model`/`score`/`title`) 및 `continue_score`(`abc`/`midi_base64`/`style`/`lyrics` → `create_song` 2단계 안내) 실제 MCP 스키마 정렬, `record_result()`에서 `completed`/`complete`/`ready` 및 `audio_path` 처리, `prepare_call()` idempotency 키에 `provider`·`plan_sha256` 포함, `set_duration()` `NaN`/`inf` 차단, `measure_audio()` `-select_streams a:0`, `RUL-\d+` 확장, 제공자별 파일명/재시도 안내 분리.
   - `scripts/backends/tts.py`: `typecast`/`newtake`/`elevenlabs` 실제 MCP 스키마 필드 검증 및 `prepare_typecast_call` 백엔드 가드 추가, `elevenlabs` SFX 미지원 명시 차단, `fish-audio-sfx` 정규 ID 지원(기존 `fish-audio`와 구분), `reference_sha256` 64-hex 검증, `alignment_from_typecast` 중복 방지, `resolve_voice_backend` `override_backend` 검증.
   - `video-postproduction-skills/postproduction/finish_ops.py`: `assemble_sequence` 전환별 오디오 동기화(하드컷 0ms / 디졸브 `eff_ov` 일치, 누적 드리프트 제거), `crossfade_join` handle-synced J-cut `fade_s` 길이 보정 및 L-cut 디지털 무음(`apad`) 방지 + `stereo` 정규화, `normalize_loudness` `-c:v copy`·`-c:a pcm_s24le`·`-map 0:v:0? -map 0:a:0`·무음(`-inf`) 차단 및 `dynamic` 폴백 보고, `encode_delivery(mix_audio=True)` `alimiter` 클리핑 방지 및 `insert_silence` 채널/샘플레이트 정렬, `dialogue_chain` `alimiter=latency=true` 및 출력 검증, `room_tone_fill` `fade_ms > 0` 및 구간 검증.

2. **Wave 2 — 파서 · 컴파일 · 핸드오프 · 권리 게이트 단일화**
   - `video-preproduction-skills/scripts/cp2/prompt_assemble.py`: `_parse_snd_cues()`에서 11열 표 전체 캡처 버그 수정 및 `use_stage` 필터링(`post_only`/`design_only` 유출 차단), `_parse_music_rhythm_cues()` `MSC` 템플릿 실제 키(`scope.cuts`, `tempo_bpm` list, `density_curve`/`intensity_curve`, `sync_points`) 지원, `native_clauses`를 `MSC-*.compile.json`에서 로드, `compile_for_model()`에 `model_facts` 전달, `narration-plan-v1.json`에 `voice_ref_sha256` 포함, 컷별 `cut_audio_path` 기준 `Sound:`/`Rhythm:` 주입.
   - `video-preproduction-skills/scripts/cp2/prompt_compile.py`, `prompt_restructure.py`, `scripts/project_pre_to_pro.py`: Seedance 중복 발화 동사·B6 과잉 래핑 수정, `\bambien\b` → `\bambient|ambience\b`, `hybrid` `generate_audio=True`, `music_rhythm_ref` 이미지 캡 제외, 압축 시 `Rhythm:`/`Sound:` `;` 절·한국어 `"배경음악 없음"` 보존, `project_pre_to_pro.py` 혼합 컷 `NAR` 판별 및 `extracted-voice` 인식.
   - `scripts/project_pro_to_post.py`, `video-postproduction-skills/postproduction/delivery_attribution.py`, `finish_evidence.py`, `authority.py`, `edit_models.py`: `AudioRightsGrant.role`에 `"DX_FX"` 추가, `delivery_attribution.py` `unknown` 차단 및 `seen_cues` 네임스페이스 분리 + 전 스템(`VO`/`AMBIENCE`/`DX_FX`/`MIX`) 누락 점검, `authority.py` Round-15 `unverified` 계약 정합, `finish_evidence.py` 거짓 PASS 제거(`audio_streams_out == 0`, `loudness_reverify_required`, `dialogue_chain`/`crossfade_join`/`assemble_sequence`/`room_tone_fill`), `project_pro_to_post.py` `stem_id` 경로 안전화 + `cue-sheet` 호환 필드 안내/정합 + `ready_for_fish_audio_clone` fail-closed.
   - `SPR` 템플릿(`video-preproduction-skills/sound-designer/assets/SPR-template.json`) 및 `cp2/ids.py` `SPR` 등록.

3. **Wave 3 — DSP · 측정 · 문서 정합**
   - 4개 파일(`production_audio_assets.py`, `extract_character_voices.py`, `quality.py`, `non_silent_video_gate.py`) `+inf` 처리 통일(무음 오판 금지).
   - `scripts/extract_character_voices.py`: 세그먼트 간 오버랩 검출 및 보드 폴백 `CHR+NAR` 오버랩 차단, 다중 클립 concat 크로스페이드(`acrossfade`), `verify_manifest` 경로 격리 및 `sha256` 검증.
   - `video-production-skills/scripts/audio_seam_check.py`: 계획 큐가 디지털 클릭을 면제하지 않도록 분리, 텍스트 출력 보강, 단일 디코드 및 50Hz 험 포함.
   - `video-production-skills/scripts/audio_cue_coverage.py`: `cs` 부동소수점 음수 방어(`np.maximum(0.0, ...)`), `stem_path` 경로 격리, `SND.md` `use_stage` 필터.
   - `video-production-skills/scripts/check_voice_consistency.py`: `ffmpeg` 타임아웃 추가, `FAIL`이 `UNVERIFIED`에 가려지지 않도록 수정, `silence` 경계 `UNJUDGED` 처리.
   - `scripts/voice_gate.py`: 임시파일 `finally` 삭제 및 `sampwidth == 2` 검증.
   - `scripts/motion_kit/sfx_engine.py`: `build_ambient_bed` 비추천(합성 사인파 드론) 명시 및 `native-first-sound-recipes.md` R6 구버전 문구 갱신.
   - `references/backend-registry.yaml`, `references/phase-contract.md`, `references/music-gemflow.md`, `video-postproduction-skills/sound-editor-mixer/SKILL.md` (`content_id_status` enum, `dBTP`), `scripts/stage_bridge.py` (`P7`/`QAF` 오디오 게이트 명령 추가).
   - `video-postproduction-skills/postproduction/audio.py`: `native_seam_crossfade_filter` `qsin` 등전력 옵션 추가(기존 기본 `tri` 호환 유지).
   - `tests/test_des78_sound_design_integrity.py` 종단 검증 추가.

## 비변경(하위 호환) 불변식
- `video-production-skills/production/models.py` `Clip.audio_path` Pydantic 기본값(`"separate"`)과 `clip_hash_payload`는 기존 `examples/authority.json` 해시 안정성을 위해 유지한다.
- `scripts/music_route.py` `prepare_call(..., provider="gemflow")`의 기존 패킷 키는 `qa/test_music_route.py` 호환을 위해 유지한다.
- `video-postproduction-skills/postproduction/audio.py` `native_seam_crossfade_filter`의 기본 파라미터 호출 결과는 `test_audio.py` 호환을 위해 유지한다.
