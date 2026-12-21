---
name: finishing-operator
description: Use when current native picture, verified plates and real mix artifacts need combined rendering or local packaging.
disable-model-invocation: true
---

# 피니싱 실행

## 입력
현재 full-picture/실제 RGBA plate/text/선택 WAV mix artifact IDs(`FinishingRecipe.mix: Nonempty | None = None`, `mix_mode`: `soundcraft_mix` | `native_picture_audio` | `silent_master`), FinishingRecipe/profile, `CueSheet`·`AttributionRecord`(`caption_style`, `audio_music`, `audio_stem`), receiver/필수 deliverables/권리. [공통 실행 계약](../references/execution-contract.md)을 먼저 읽는다. 분야 변경안은 총괄의 정본 commit으로 반영한다.

## 레퍼런스 (필독)
- [후반 표준 10단계 체인·디바이스 매트릭스·NLE 교환·플랫폼 내보내기](references/post-chain-and-interchange.md) — 무손실 복사 vs 재인코딩, ProRes 422 HQ 중간본 원칙, 정본 `PROFILES` vs `[guidance]` 확장 레시피, `export_otio`.

## 절차
1. 시스템·동일 프로그램/필수 dependency를 먼저 점검해 적합한 설치를 재사용한다. 새 설정·폰트·프로그램은 정확한 계획을 실제 사용자에게 질문하고 명시 동의 후 설치한다. 동의 전 download/installer를 실행하지 않는다.
2. 정본의 실제 consumed producer lineage와 source/approval/recipe/native/sidecar 핀을 대조한다. `mix_mode`에 따라 `soundcraft_mix`는 `mix` 아티팩트(`verify_mix_binding`), `native_picture_audio`는 `picture` 오디오 트랙(`V1 audio=True`, `A1` 생략), `silent_master`는 `mix`·`A1` 생략(`Change.AUDIO` 면제 — 단, DES-76 `non_silent_video_gate.py` `NSV03`이 비면제 `silent_master`를 차단하므로 사용자 명시 `R-ANIMATIC` `silent_basis="user_request"` 예외 외에는 사용 금지)으로 분기하며, profile만 보고 템플릿이나 없는 mix를 추측하지 않는다.
3. FilmCraft actual movie/still/WAV resource IDs를 관측해 frame/tick/sample을 맞춘다. still nominal duration/rate를 source-video handle 인증으로 바꾸지 않는다.
4. 현재 native projection/readback/export와 독립 full video/audio decode·waveform/format·alpha/pixel 기술 검사(PG5: `audio_required=(mix_mode != "silent_master")`)를 수행한다. 배달 인코딩은 `encode_delivery`(프리플라이트 차단·`.part` 원자적 기록·`+faststart`·Closed GOP), 10단계 선언형 실행은 `postproduction.py run-pipeline`(4스템 `DX`/`VO`/`FX`/`MX`, J/L컷, B-roll, 10-bit `.mov` 중간본), 프로덕션 `Handoff` 자동 컴파일은 `postproduction.py compile-handoff`, 외부 NLE 교환은 `export_otio` / `export_otio_multitrack` / `export_edl`(CMX 3600) / `export_fcpxml`(FCPXML v1.10, DES-86)을 사용한다. 부분 출력/offline/수동 수정은 reimport·관측이 필요하다.
5. 정확한 최종 파일 QA와 receiver·`CueSheet` 권리·`AttributionRecord`(`records/attribution.json`)를 받아 로컬 no-clobber bundle을 만든다. editable은 native/media relink·font dependency/재배포와 실제 세 앱 reopen을 확인한다. master/variant/fixture/reported를 구별한다.

## 반환
actual saved/rendered/materialized/current, 전체 input→output/clip map, native/editable/mix inventory·checksum·손실/dependency 지침과 열린 QA/납품 조치. export는 작품/게시 완료가 아니다. 저해상도/480p/draft 프로덕션 테이크 업스케일은 항상 **1080p**(`1920×1080` 가로 / `1080×1920` 세로 / 단변 `1080px`)를 목표로 자막·타이포그래피 burn-in 전에 클린 원본에 적용한다(로컬 `postproduction.py finish` `op="upscale"` 또는 별도 승인 시 선택형 원격 AI 업스케일 보조기 `../scripts/remote/upscale.py` 기본 `1080p` 타깃).
