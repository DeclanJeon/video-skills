---
name: video-postproduction-skills
description: Use when an explicitly selected video project needs local postproduction from approved production sources.
disable-model-invocation: true
---

# 로컬 후반작업

## 입력
실제 production Handoff(`audio_path`, `clip_audio_paths`, `post_deferred_cues`, `narration_plan`, `extracted_character_voices`, Wave 2 `07_takes/audio_stems/generated-audio-stems-v1.json`)와 고정 요구 snapshot/schema/brief(`bgm_policy`, `cue_sheet`, `beat_locked_edit`)/profile/권한, 승인 source/take/range, receiver가 필요하다. source deliverable은 최종 영상 완료가 아니다. **DES-76/77 불변 원칙:** 포스트프로덕션은 **순수 비생성 편집·믹싱·납품 단계**다(외부 생성형 AI API 호출 0건). AI 음악(`MX`)·나레이션(`VO`)·보강 효과음(`FX`)은 프로덕션 Wave 2에서 생성·검증되어 수령되며, 포스트는 `32kHz`/`44.1kHz`/`48kHz` 이기종 오디오를 `48kHz` 스테레오로 정규화해 믹싱·덕킹(`-6 LU`)한다. 어떤 납품 영상도 무음(`NSV01` 오디오 스트림 부재, `NSV02` 실질 무음 `<= -55.0 dBFS`)으로 추출할 수 없다(`scripts/non_silent_video_gate.py`).
영상 생성 모델 없이 승인 스틸+오디오로 로컬 MP4를 조립하는 `still-only` 경로(상위 `video-skills` 배정)는 [스틸 조립 계약](references/still-only-assembly.md)의 승인 스틸·오디오·큐 표·프로필·권리·receiver 입력을 따른다(가짜 Handoff/source video 생성 금지).

`R-CAPTION-ONLY`(완성 영상 + 자막만)는 이 패키지의 [자막 단독 라이브러리](references/caption-only.md)와 [DES-34](../video-preproduction-skills/docs/design/34-caption-only-entry.md)를 따른다. 이 경로만 `PostIntake`·`PostState`를 만들지 않는다.

`R-BRANDED-SHORTS-EDIT`(사용자 소유 기존 클립의 브랜드 쇼츠 재편집)는 [브랜디드 쇼츠 재편집 계약](references/branded-shorts-edit.md)을 따른다. 이 경로는 가짜 production Handoff를 만들지 않고 전용 `BrandedEditRequest` 수령 모델, 사람 큐레이션, `style_lock`, 저해상도 프록시 반복을 사용한다.

## 절차
1. [실행 계약](references/execution-contract.md)을 읽고 시스템·동일 프로그램을 점검한다. 새 설치가 필요하면 정확한 계획을 실제 사용자에게 질문하고 명시 동의 후에만 설치한다. 기존 적합한 설치를 먼저 재사용한다.
2. [총괄](postproduction-supervisor/SKILL.md)이 현재 정본·단일 writer·작업 DAG를 소유한다. [picture](picture-editor/SKILL.md)(`protected_speech_ranges` 트림 가드·`beat_locked_edit`), [motion](motion-compositor/SKILL.md), [color](color-finisher/SKILL.md), [sound](sound-editor-mixer/SKILL.md)(`post_deferred` BGM 포스트 전담 소싱·`CueSheet`·`extracted_from_native` `DX_FX`·`.ogg`/`mjpeg` `48kHz stereo` 디코드·덕킹/루프/트림·LUFS 평준화), [caption](caption-editor/SKILL.md)(`has_speech` → `audio_mode` 매핑), [caption-direction](caption-direction/SKILL.md)은 승인 범위의 분야 변경안을 반환한다. 이 링크는 새 agent dispatch 권한이 아니다. `still-only` 경로에서는 [스틸 조립 계약](references/still-only-assembly.md)(필요 시 선택형 `webtoon-shorts` 프로필 경계 포함)에 따라 `video-production` 생성을 건너뛰고 기존 FFmpeg 또는 지원 Craft로 로컬 조립·검증을 수행한다.
2-1. 이 패키지 밖(임시 `ffmpeg` 스크립트 등)에서 합성·믹스·자막을 이미 처리했거나 처리할 수밖에 없는 경우 그 산출물은 **비정식(informal)** 이다. 어떤 스크립트로 무엇을 했는지 QAR에 적고, 컷별 `native` 클립을 이은 영상이면 `audio_seam_check.py`, `SND` 큐가 있으면 `audio_cue_coverage.py` 결과 없이는 완료로 보고하지 않는다([슬롯 계약](../references/postproduction-slot.md)).
3. [finishing](finishing-operator/SKILL.md)의 `mix_mode`(`soundcraft_mix` | `native_picture_audio` | `silent_master`)별 실제 결과를 [QA](postproduction-qa/SKILL.md)가 최종 파일(`PG5`), `CueSheet` 권리·Content ID·`timeline_digest`, `AttributionRecord` 확장(`caption_style`/`audio_music`/`audio_stem`) 기준으로 검수한다. 불완전/unknown/stale/미청취/조건 미해소는 완료로 세지 않는다.
4. 현재 PG와 필수 deliverables가 닫힐 때 로컬 납품한다. master-only/editable, fixture/reported, 가로/세로 branch를 구별한다. global 등록·업로드·게시를 수행하지 않는다.

## 반환
원장 revision, 실제 source→native→output 계보, 분야/coverage/fix/render/QA/delivery 별 진행, 열린 조치. 현재 CLI는 `python3 scripts/postproduction.py --help`, 외부 입력은 [schemas](schemas/)를 따른다. 마무리·편집 연산(1080p 업스케일·무음 컷 제안·승인 트림 적용·사후 줌 보정·스틸 모션 클립·스피드 램프(베지어/옵티컬 플로우)·16:9→9:16 스마트 리프레임·PiP/분할/컷어웨이·10종 모션 인서트 알파 렌더/합성(내부 키프레임·앵커)·3-way 컬러·HDR 톤맵·LUT·컬러 스코프 PNG·음량·타이밍/사이드체인 덕킹·대사 정리·보간·납품 인코딩·콘택트 시트·액티브워드 ASS·멀티트랙 OTIO/CMX 3600 EDL/FCPXML v1.10·SSIM/PSNR)은 `python3 scripts/postproduction.py finish <project.json> <spec.json> [--attach <submission.json>]`, 10단계 선언형 일괄 실행(4스템 `DX`/`VO`/`FX`/`MX` 분리·`verify_stem_sum`·J/L컷·B-roll·충돌 회피·`10-bit ProRes 422 HQ` 중간본)은 `python3 scripts/postproduction.py run-pipeline <project.json> <spec.json> [--attach <submission.json>]`, 프로덕션 `Handoff` 자동 컴파일은 `python3 scripts/postproduction.py compile-handoff <project.json> <handoff.json> --out-dir <rel_dir>`로 실행하고 증거를 `QualitySubmission.finish_evidence`에 붙인다([04 §5-1](docs/design/04-gates-and-delivery.md), [납품 프리셋](docs/design/07-delivery-profiles.md), [오픈소스 편집 리서치 통합 02](docs/research/open-source-editing-synthesis-02.md)).

## 표준 후반 실행 순서 (DES-84)
1. **Probe & Conform** (`color-probe`, VFR→CFR, HDR→SDR `tonemap_hdr`, 짝수 해상도, `48kHz` 스테레오)
2. **구조적 편집** (`suggest_trims`, `detect_silences`, 트림, `speed_ramp`, J/L `crossfade_join`) → **`assemble_sequence` & `timeline_digest` 잠금**
3. **색 보정·매칭** (컷별 보정 → `shot_match` → `color_balance` / `apply_lut` → `color_qa`)
4. **선(先) 1080p 업스케일** (`draft`/`480p`/`720p` 클린 원본 → `op="upscale"` 또는 승인 시 원격 `scripts/remote/upscale.py` 기본 `1080p`, **자막·타이포그래피 burn-in 이전 필수**)
5. **모션·오버레이·자막** (`overlay_pip` / 알파 ProRes 4444 합성 / `caption_master`)
6. **오디오 믹스·마스터링** (`dialogue_chain` → `room_tone_fill` → `duck_music` → `verify_stem_sum` → 2패스 `normalize_loudness`)
7. **납품 인코딩 & 4계층 QA** (`encode_delivery`, `contact_sheet`, `audio_seam_check.py`, `audio_cue_coverage.py`, `non_silent_video_gate.py`, `PG5`/`PG6`, `attribution`)
8. **DES-106 AI 포스트 심화 & 감각 분리 3-Pass QC** (`postproduction/cinematic_fx_ops.py` 9종: `apply_hit_stop`, `apply_impact_frame`, `apply_directional_shake`, `apply_posterize_time`, `apply_paper_texture_overlay`, `apply_atmosphere_and_optics`, `build_layered_impact_sfx`, `apply_micro_fades_and_seamless_loop`, `retime_floaty_ai`; `postproduction/delivery_matrix.py` 4종 납품·`-c copy` 금지 `DV01`·업스케일/립싱크 선행 `DV02`·5-Stem/M&E/Textless `DV03`·컴플라이언스 `DV04`; `scripts/sensory_split_qc.py` 무음/블라인드/모바일 모노 `SQ01`–`SQ04`; 정본 플레이북 `finishing-operator/references/ai-post-mastering-playbook.md`)
