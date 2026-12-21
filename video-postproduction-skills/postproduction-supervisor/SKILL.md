---
name: postproduction-supervisor
description: Use when an explicitly selected postproduction project needs intake, work coordination, current adoption or local delivery.
disable-model-invocation: true
---

# 후반 총괄

## 입력
project JSON, 실제 pinned Handoff(`audio_path`, `post_deferred_cues`)/snapshot/schema/편집 brief(`bgm_policy`, `cue_sheet`, `beat_locked_edit`)/profile/authority, receiver, source approvals와 필요한 별도 stem(`clip_audio_paths`, `post_stems`, `AudioRightsGrant`)/graphic. [공통 실행 계약](../references/execution-contract.md)을 읽는다.

## 절차
1. 시스템·동일 프로그램을 먼저 점검하고 적합하면 재사용한다. 신규 설치가 필요하면 정확한 host/버전/의존성/위치/권한/network/비용/license/원복 계획을 실제 사용자에게 질문하고 명시 동의 후 설치한다. 작업 활성화는 설치 동의가 아니다.
2. `intake/validate`로 실제 source/approval/stream/range, `audio_path`, `clip_audio_paths`(`ClipAudioPathEntry`), `post_deferred_cues`(`local_pin()` 어댑터 통일)와 전체 요구 분모를 대조한다(프로덕션→포스트 투영은 루트 `scripts/project_pro_to_post.py`, 비동기 잡 세션 검증은 `postproduction.py validate-job-session` 사용). 정본의 유일한 writer가 되어 production/foreign 데이터를 보존한다. 포스트 신규 소싱·트림 BGM 스템은 `PostState.post_stems` 및 `AudioRightsGrant`로 등록하고, 새 수령은 `IntakeRevision`으로 과거 snapshot/job을 남긴다.
3. 승인된 명시 work order를 `prepare`로 예약하고 해당 실제 Craft에서만 실행한다. 분야별 source/recipe(`FinishingRecipe.mix_mode` 포함)/hash와 actual-consumed optional/derived lineage(`extracted_from_native`, `derived_from_cue`), `CueSheet`(`format: "post-cuesheet/1"`, `timeline_digest`)를 기록한다. **DES-84 표준 후반 순서:** ① Probe·Conform(VFR→CFR, HDR `tonemap_hdr`, `48kHz`) → ② 구조적 편집(`detect_silences`, `suggest_trims`, `speed_ramp`, J/L `crossfade_join`, `assemble_sequence`) 후 `timeline_digest` 잠금 → ③ 색(`shot_match`, `color_balance`, `color_qa(max_delta_e=8.0)`) → ④ **선(先) 1080p 업스케일**(`draft`/`480p` 등 1080p 미만 클린 원본 → `1920×1080` / `1080×1920` / 단변 `1080px`, `op="upscale"` 또는 승인 시 원격 `scripts/remote/upscale.py`) → ⑤ 오버레이·자막(`overlay_pip`, `caption_master`) → ⑥ 오디오(`dialogue_chain`, `room_tone_fill`, `duck_music`, `verify_stem_sum`, 2패스 `normalize_loudness`) → ⑦ 인코딩·시각 QA(`contact_sheet`). 전체 레퍼런스 체계: [오픈소스 편집 리서치 통합 02](../docs/research/open-source-editing-synthesis-02.md). AI BGM/OST·나레이션·보강 SFX 생성은 프로덕션 Wave 2(`ace-music` 1순위, `AP-MUS`/`AP-AUD` 승인 완료)에서 수행하며 포스트는 수령한 `VO`/`MX`/`FX` 스템의 편집·믹싱·권리 검증만 담당한다(DES-77). 의미 변경·fake handle/stem·추가 agent·전송이 필요하면 별도 권한/입력을 요청한다.
4. 실행 후 `observe`의 native IDs/readback/full decode와 현재성을 대조한다. 수령 테이크에 한 단어 발음·누락·해당 단어 립싱크 어긋남 같은 **국소 결함**이 있으면 컷 폐기 전에 [테이크 수리](../references/take-repair.md)를 먼저 적용한다(`postproduction.py repair-plan` → `repair-splice` → `repair-qa`). `qa_repair`의 `unverified`(`asr_diff`·`f0_delta`·`lip_sync`)는 실측 세션이 아니면 PASS로 세지 않는다. 완성 영상에 자막만 입히는 요청은 `PostIntake`를 만들지 않고 [자막 단독 라이브러리](../references/caption-only.md)의 `select_caption_profile`→`asr_to_cues`→`burn_captions`로 처리한다(진입 라우팅·최소 수령 스키마 적용). unknown/이미 성공한 작업은 재실행하지 않고 현재 process/files/journal을 조사한다. `progress`는 서로 다른 분모를 유지한다.
5. 고정 최종 파일의 보고된 전구간 시청·청취/coverage/조건 해소/`CueSheet` 권리·Content ID(`unknown`/`blocked` 차단, `PG6`)/`PG5`(`mix_mode` 분기) 및 `AttributionRecord`(`caption_style`/`audio_music`/`audio_stem`)를 QA로 받고 CAS 후 채택한다. **DES-76/77:** `python3 scripts/non_silent_video_gate.py check-video <MASTER_MP4> --json`(`NSV01`/`NSV02` 무음 영상 절대 금지) 및 프로덕션 Wave 2에서 생성·수령한 `VO`/`MX`/`FX` 스템(`generated-audio-stems-v1.json`)의 `48kHz` 믹싱 반영 여부를 함께 검증한다. `python3 video-production-skills/scripts/check_voice_consistency.py --media <MASTER_MP4> --board <04_board/index.csv> --ost <MUS_STEM_WAV> --json`(컷 이음새 `-6dB` 급감 `<= 10%` + `no_bare_sine_ost`) 통과를 함께 확인하고, 컷별 `native` 클립을 이은 경우 `audio_seam_check.py`(음색 불연속·지속 드론, `warn`), `SND` 필수 큐가 있으면(`silent_master` 제외) `audio_cue_coverage.py`(믹스 반영, `cue-placement.json`)의 결과를 QA에서 받아 `CC1`·`CC2`·`CC4`·`CC6` 오류(또는 사유가 적힌 `detection_waiver`)가 없는지 확인하고, 현재 receiver와 필수 master/variant/mix/stem/native/font 계약이 일치할 때만 로컬 납품한다.

## 반환
정본 revision/branch, 입력 수령 여부, work DAG·실제 reservation/job/artifact, scoped 영향/회복 조치, PG-E/PG0–PG6·필수 요구·분야·QA·납품 별 분모와 열린 사용자 질문. native 성공과 실제 인간/동의 진위 인증을 구별한다.
