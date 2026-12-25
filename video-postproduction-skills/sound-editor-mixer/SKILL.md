---
name: sound-editor-mixer
description: Use when a video project has actual source audio or separate stems for native cue editing, mixing and bounce.
disable-model-invocation: true
---

# 사운드 편집·믹스

## 입력
실제 source/mix/independent stem·origin evidence(`post_deferred_cues`, `audio_path`, `clip_audio_paths`, `PostState.post_stems`, `AudioRightsGrant`), DES-59 `music-score-compile/1`(`post_deferred_cues`/`mpr_briefs`), picture lock pin, `CueSheet`, sample cues/권한과 명시 음량 목표. [공통 실행 계약](../references/execution-contract.md)을 먼저 읽는다. 분야 변경안은 총괄의 정본 commit으로 반영한다.

## 레퍼런스 (필독)
- [오디오 덕킹·대사 정리·2패스 라우드니스 마스터링(FFmpeg)](references/ducking-cleanup-and-mastering-ffmpeg.md) — `duck_music` 타이밍 엔벨로프 vs 사이드체인 압축, `dialogue_chain` vs `clean_dialogue`, `-40 LUFS` 앰비언스 보호, `-ar 48000` 고정.
- [사운드 디자인 패스와 자기 비평](references/sound-design-pass-and-self-critique.md) — 스코어→앰비언스·폴리→강조 3단계, 1차 믹스 비평 체크리스트, 스타일 일관성, 음악 진입·퇴장 원리(비생성, E0~E1).
- [보컬·대사 분리 선택 경로](references/optional-stem-separation.md) — 모델 라이선스 개별 확인·청취 게이트·null test 계약(op 미구현, E2 1차 불합격·지원 표기 금지, 생성형 MMAudio는 금지).
- [네이티브 우선 실행 레시피](references/native-first-sound-recipes.md) · [라우드니스 목표](references/loudness-targets.md).

## 절차
1. 시스템·동일 프로그램/필수 dependency를 먼저 점검해 적합한 설치를 재사용한다. 새 설정·폰트·프로그램은 정확한 계획을 실제 사용자에게 질문하고 명시 동의 후 설치한다. 동의 전 download/installer를 실행하지 않는다.
2. 현재 실제 파일을 전부 decode해 rate/channel/sample count를 대조한다.
   - `native` 클립 내장 오디오 추출은 `StemAsset.role="DX_FX"`, `origin="extracted_from_native"`, `source_video` 핀으로 검증한다. stereo mux/mix를 임의로 DX/MX/FX로 바꿔 stem을 만들지 않는다.
   - **컷별로 따로 생성한 `native` 클립을 한 타임라인에 잇는 경우의 기본값**: 대사가 있는 컷의 음성만 `DX_FX`로 추출해 쓰고, 나머지 클립의 내장 오디오(앰비언스·드론·모델이 얹은 소리)는 폐기한다. 연속 `AMB` 베드와 `SFX`는 이 단계에서 재구성한다. 클립마다 내장 베드의 음색·크기가 달라 이음새가 튀고, 프롬프트로 베드를 막을 수 없다는 관측이 있다(DES-28 §7-1). 내장 베드를 쓰려면 먼저 클립별 `python3 video-production-skills/scripts/audio_seam_check.py --media <CLIP>`의 `drone_suspects`를 확인하고(관측에서 이미 드론이 있던 클립 7개 중 5개만 검출했으므로 **빈 목록이 안전하다는 뜻은 아니며** 청취로 확인한다), 이어 붙인 뒤 이음새 검사가 `PASS`(또는 사유가 있는 `WARN`)여야 한다. 음성에 베드가 같이 있으면 검출된 주파수 노치와 발화 구간 게이트를 먼저 시험한다(이 처리는 저음을 얇게 할 수 있으니 결과를 청취한다). 음성 분리 모델 설치·사용은 별도 사용자 승인이다.
   - 포스트 소싱 오디오(MP3/WAV/FLAC/`.ogg` Vorbis 32k/44.1k/96kHz)는 `ffmpeg -map 0:a:0 -vn`으로 `mjpeg`/비오디오 스트림을 제거하고 `48kHz stereo` WAV로 사전 디코드해 등록한다.
3. BGM/OST 스템 수령 및 `CueSheet` (DES-77 순수 포스트):
   - AI BGM/OST(`MX`)·나레이션(`VO`)·보강 SFX(`FX`)는 프로덕션 Wave 2(`scripts/production_audio_assets.py`, `ace-music` 1순위 / `AP-MUS` 승인 완료)에서 생성되어 `07_takes/audio_stems/generated-audio-stems-v1.json`으로 수령된다. 포스트는 외부 AI 음악 생성 호출 없이 이 스템(또는 승인된 스톡 음원)을 전구간 실청취하고 라이선스·크레딧·Content ID 상태(`clear` | `claim_cleared` | `allowlisted` | `disputed` | `blocked` | `unknown`)를 확인해 `CueSheet` (`format: "post-cuesheet/1"`, `timeline_digest` 포함)를 확정한다. `32kHz`/`44.1kHz` 혼용 소스는 결합 전 `48kHz` 스테레오로 정규화한다. 신규 스템은 `PostState.post_stems` 및 `AudioRightsGrant`로 등록한다.
   - **원시 절차적 사인파 OST 금지(`no_bare_sine_ost`)**: NumPy 단일 사인파/서브베이스 드론 합성물을 최종 `MUS-*`로 납품하지 않는다(`check_voice_consistency.py --ost` 통과 필수).
4. 정본 picture lock과 sample offsets/gain/channel routing을 결속한다.
   - `SoundRecipe.allow_picture_audio = False` 기본값을 유지하며 유음 `picture.has_audio` 믹싱 시에만 명시적 `allow_picture_audio = True`를 사용한다.
   - `SoundCue`(`source_in_sample`, `length_samples`, `bus` `DX`/`MX`/`FX`/`AMB`, `fade_in_samples`/`fade_out_samples`, `gain_envelope`)로 트림·루프·페이드·대사 위 덕킹을 명세하고, SoundCraft CLI 미지원 시 FFmpeg 사전 가공(`origin="derived_from_cue"`, `source_stem_pin`) 스템을 SoundCraft에 배치한다.
   - 자동 덕킹 실행은 `postproduction.py finish` `op="duck_music"`(`speech_ranges` 제공 시 선행 어택 `0.12s` 타이밍 엔벨로프 모드 기본, 미제공 시 실측 `volumedetect` 기반 `sidechaincompress` 폴백)을 사용하고, 대사 정리·피크 제어는 `op="dialogue_chain"`(또는 `clean_dialogue`), 스템 합 검증은 `op="verify_stem_sum"`을 사용한다. `postproduction.py run-pipeline`에서는 `export_stems_dir`·`narration_cues`·`sfx_cues`·`auto_extract_speech_ranges`로 `DX`/`VO`/`FX`/`MX` 4스템을 분리 생성해 `verify_stem_sum` 검증 후 2패스 라우드니스 마스터링한다(DES-86).
   - `native` 클립 간 룸톤 단절 및 음압 편차는 클립별 통합 LUFS 측정/게인 평준화(`mix.volume`)·**씬 단위 연속 `AMB` 베드 + `finish_ops.room_tone_fill` + `finish_ops.crossfade_join(audio_lead_frames)`(J/L컷 브리지)** 로 보강해 컷 경계 `-6dB` 급감 비율 `<= 10%`를 유지한다. 핵심 물리 컷 경계에는 2층 폴리(`SFX`) 스템을 보강한다.
5. **큐 커버리지**: `SND` 필수 `AMB`·`SFX`·`VOC` 큐마다 믹스에 실제로 넣었는지를 `cue-placement.json`([배치 기록 계약](../../references/postproduction-slot.md#cue-placementjson))에 기록하고 `python3 video-production-skills/scripts/audio_cue_coverage.py --snd <SND.md> --placement <cue-placement.json> --media <MIX_OR_MASTER> --json`을 실행한다. 설계만 하고 믹스에 넣지 않은 큐는 사유(`absent_reason`)를 적어야 하며, 사유 없이 비어 있으면 완료로 보고하지 않는다. `placed_at` 구간마다 그 구간 안에 시작하는 스템(`stems[].at`)이 있어야 믹스 안 존재를 상관 검출로 확인할 수 있다. 스템이 없는 구간은 `unverified`다. 필수 큐가 없는 프로젝트나 `silent_master`에는 적용하지 않는다.
5b. **소리 드라마투르기 소비([DES-68](../../video-preproduction-skills/docs/design/68-sonic-dramaturgy-and-listening-qa-contract.md))**: 프로젝트에 `sonic-dramaturgy-compile/1`(`04_board/direction/sonic-dramaturgy-compile.json`, `consumable: true`)이 있으면 우선 컷의 `post_brief`를 실행 입력으로 읽는다 — sonic focus, `must_hear`/`must_remove`, 침묵 계획·목표 길이, 음악 dropout 의도, 전환 역할, `post_acceptance` 조건. 네이티브 오디오를 살리고 이음새·드롭아웃·덕킹을 실행할 때 [네이티브 우선 실행 레시피](references/native-first-sound-recipes.md)를 적용한다(Whisper 오인식 음소거 전 청취, 룸톤 채집 `+14 dB` 검증, L-cut 잔향 이음새, 음악 dropout 절차, dialogue headroom, 합성 노이즈 대체 금지, sonic motif 희석 방지). 의도와 다르게 실행한 부분은 사유를 기록하며, 씬/컷 의도 자체는 포스트가 바꾸지 않는다(정본은 SND).
5c. **의미 청취 보고 `listening-report-v1`**: 최종 믹스/마스터에 대해 기술 측정(seam·loudness·coverage)과 별도로 `post/qa/listening-report-v1.json`([양식](assets/listening-report-template.json), 스키마 DES-68 §2.11)을 작성한다 — 씬 아크 verdict, 우선 컷별 `intended_focus` 대비 `observed_focus`, 침묵·리듬·공간·보이스·강약 verdict, `post_acceptance` 조건 결과, 그리고 화면 없이 소리만 듣는 `sound_only` 테스트. self review는 `reviewer.type: self_agent`·`independent: false`를 숨기지 않고, 이미 영상을 알고 들었으면 `prior_context: true`를 적는다. LUFS/onset 통과만으로 verdict를 채우지 않으며, 열린 `fail`/`conditional`은 수정 또는 감독 판정으로 닫은 뒤에만 완료로 보고한다. 작성 후 `python3 video-preproduction-skills/scripts/sonic_dramaturgy.py report --project <ROOT> --listening post/qa/listening-report-v1.json --media <최종본>`으로 coverage와 stale을 검사한다. compile이 없는 프로젝트에는 적용하지 않는다.
5d. **`AMB`·`SFX`·`MX`를 배치하거나 다시 믹스했으면** 1차 믹스 뒤 [사운드 디자인 패스](references/sound-design-pass-and-self-critique.md) §2 체크리스트를 항목별 `pass/fix/unverified`로 반환하고 `fix`는 수정 후 다시 본다. 청취하지 않은 항목은 `unverified`다.
5e. **대사와 배경이 섞여 분리가 필요해 보이면** [분리 선택 경로](references/optional-stem-separation.md)의 조건을 확인한다. 현재는 지원하지 않으므로(E2 불합격) 프로덕션 스템 재요청 또는 `needs_user_action`으로 반환한다.
6. WAV/cue native session/bounce 후 전체 독립 waveform·sync·length·gain·silence를 계획과 대조한다. Mono-center 실제 -3dB 경로와 미검증 resample/AAF를 구별한다.
7. 발화·호흡/잔향·접합·clipping/phase·수치 목표와 실제 청취를 구분한다. 새 voice/clone/separation/model은 별도 사용자 명시 승인과 검증을 요청한다(음악은 `AP-MUS`).
   - 비언어·감정 피크 구간은 공간층(룸톤·호흡·사물 마찰음)과 침묵을 보존하고 음악이 비언어 연기를 덮지 않게 덕킹·믹스한다(`DES-14`). AV 동기는 소리 앞섬 `+45ms` 금지, 지연 `−125ms` 이내를 유지한다. 무성 애니매틱(`DES-15`)의 데드팬 정지 홀드(`Deadpan Hold`) 구간은 BGM을 순간 컷 또는 `-24dB` 이하로 급감쇠해 만화 여백의 정적을 살린다.
   - `O-POV-MASTERY` / `O-ANTI-AD` 프리셋(`diegetic_asmr_only`, `DES-32`): BGM 트랙을 **0%**로 비우고 현장 폴리/작업음(`DX_FX`/`SFX`)을 `-14 LUFS`(트루피크 `<= -1.5 dBTP`) 주연 오디오로 유지한다. 4~7kHz 금속성 치찰음만 미세 디에서 처리하고, 인간적 멈칫/리커버리 구간의 `0.3~0.5s` 룸톤 여백을 보존한다.
   - `O-HIST-STORYBOOK` 프리셋(`DES-33`): `DES-30` 1.5x 과속을 면제하고 `5.0~6.2음절/초` 낭독 + 전환 직전 `0.28~0.45s` 정적 구간을 보존하며 `-14 LUFS` · `LRA <= 4.0 LU`로 마스터링한다.

8. DX/MX 스템이 존재하는 프로젝트에서는 믹스 단계에서 stem 균형을 측정한다([DES-52](../../video-preproduction-skills/docs/design/52-loudness-stem-balance-measurement.md)): `python3 scripts/loudness_balance_check.py --dx <DX 스템> --mx <MX 스템> --mix <최종 믹스> --json`. 음악이 대사보다 기본 6 LU 이내로 따라붙으면(headroom 미달) 실패다 — 통합 LUFS가 맞아도 대사가 파묻히는 실패를 이 측정이 잡는다. 스템을 임의로 분해해 만들지 않으며, 스템이 없는 프로젝트에는 적용하지 않는다. LRA는 프로젝트 명시(`--max-lra-lu`)가 있을 때만 판정하고 아니면 보고만 한다. 이 측정은 전구간 실청취를 대체하지 않는다.
9. 음량·납품 수치는 [라우드니스 목표](references/loudness-targets.md)의 확인 출처 값만 목표로 쓴다. 미확인 플랫폼(YouTube/SNS/OTT 등)은 임의 수치 대신 수령자 사양서·사용자 지시를 받고, 없으면 "목표 미정"으로 기록한다(`finish_ops.PROFILES`의 SNS `-14.0 LUFS`는 명시 지시 시 쓰는 편의 기본값일 뿐 공식 보증이 아니다).

## 반환
현재 real stem inventory/sample map, native session·sidecar·mix/output hash, 독립 측정과 청취 verified/unverified, master 변경 영향. native meter/exit0은 청취 PASS가 아니다.

**믹스 프리셋(DES-62, 선택):** 체크리스트의 "대사 −12 dB"는 기준이 모호(대사 피크인지 음악 덕킹 깊이인지)해서 하나의 척도로 번역하지 않고 세 양으로 나눈다 — 최종 라우드니스는 프로젝트 `LoudnessPolicy`, MX가 DX보다 6 LU 이상 낮게(DES-52, 기존), 그리고 opt-in 프리셋 `references/mix-presets.yaml`의 `shorts_dialogue_forward`(`dx_peak_dbfs` −12±3, `duck_depth_db` 6–9, 모두 `I`). `python3 scripts/loudness_balance_check.py --dx <DX> --mx <MX> --preset shorts_dialogue_forward`는 DX true peak와 덕킹 깊이(대사 구간 대비 무대사 구간의 MX 레벨 차)를 재서 `MX01`(스템 없음·측정 불가)·`MX02`(덕킹 미달)·`MX03`(피크 이탈)을 경고로 낸다. 실제 스템이 있을 때만 측정하고 완성 믹스를 임의로 분해하지 않으며, 청취 검수는 면제되지 않는다. `--preset`이 없으면 출력은 달라지지 않는다.
