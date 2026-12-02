---
name: postproduction-qa
description: Use when a fixed current postproduction preview or final file needs reported playback, listening or acceptance review.
disable-model-invocation: true
---

# 후반 QA

## 입력
정확한 current final pin/input fingerprint/timeline digest, 전체 요구/event map(`protected_speech_ranges` 포함)·conditional tickets, `CueSheet`(`timeline_digest`), `FinishingRecipe.mix_mode`와 실제 시청/청취·권리/`AttributionRecord` evidence. [공통 실행 계약](../references/execution-contract.md)을 먼저 읽는다. 분야 변경안은 총괄의 정본 commit으로 반영한다.

## 절차
1. 시스템·동일 프로그램/필수 dependency를 먼저 점검해 적합한 설치를 재사용한다. 새 설정·폰트·프로그램은 정확한 계획을 실제 사용자에게 질문하고 명시 동의 후 설치한다. 동의 전 download/installer를 실행하지 않는다.
2. 정본/물리 source·앱·native 결과와 검수 파일 hash/범위를 고정한다. preview 검수를 재인코딩된 최종 파일에 승계하지 않는다.
3. 실제 전구간 재생과 필요한 청취로 사건/화자/반응·공개 순서/페이싱·자막/룩/음향/가림을 대조한다. 능력이 없거나 정지 이미지만 있으면 unverified다.
   - 비언어·무성 서사 구간은 **소리·자막을 끈 무음 재생 1회**로 공간·욕구/행동·지위 변화를 먼저 확인한 뒤, 소리를 켜서 음악·효과가 서사를 보강하는지(과잉으로 덮지 않는지) 대조한다.
   - 정보·데이터 해설 및 증거 B-roll 포함 영상은 [모션그래픽·B-roll 무가림·QA 규칙](../../references/motion-graphics-and-broll-qa.md)에 따라 **전수 B-roll 고해상도 시트**로 원본 텍스트 무가림, 좌측 상단 단일 헤드라인, 이모지 `☒` 부재, 정본 자막 무오타 및 대사-화면 1:1 싱크를 확인한다.
   - 코드 모션·해설·유튜브 납품 패키지는 [DES-30](../../video-preproduction-skills/docs/design/30-rhythm-dual-format-and-motion-sfx-contract.md)의 `rhythm_linter.py`(컷 편차·호흡/무음·SFX 밀도)와 [DES-29](../../video-preproduction-skills/docs/design/29-thumbnail-corpus-and-archetype-contract.md)의 `thumb_benchmark.py qa`(`168×94` 모바일 축소·타임스탬프·제목 중복률) 통과 증빙을 확인한다.
   - 내러티브 드라마는 `color_ops.color_qa`(ΔE ≤ 8.0) 증빙, `check_voice_consistency.py --media <MASTER_MP4> --board <04_board/index.csv> --ost <MUS_STEM_WAV> --json`(컷 이음새 `-6dB` 급감 `<= 10%` 및 `no_bare_sine_ost`), 자막 `orphan_word_guard` 및 무전/독백 `style_variant` 분리 여부를 확인한다.
4. 각 required occurrence와 `protected_speech_ranges` 보존을 모두 검사하고 원 분모를 유지한다. `mix_mode`(`soundcraft_mix` | `native_picture_audio` | `silent_master`)에 따라 PG5(`audio_required=(mix_mode != "silent_master")`, `facts.has_audio == (mix_mode != "silent_master")`)를 검증한다. conditional은 실제 적용 artifact/before-after/부작용의 현재 ResolutionRecord로만 닫는다. scheduled/applied 메모는 해소가 아니다.
5. PG6에서는 `CueSheet` 권리·크레딧·Content ID 상태(`unknown`/`blocked` 시 차단)와 `timeline_digest` 일치, 그리고 `AttributionRecord`(`caption_style`, `audio_music`, `audio_stem`)를 확인한다. QualitySubmission으로 scope/evidence/status를 반환하고 local PG-E/PG0–PG6 계산/CAS를 받는다. reported는 보고 일치 검사이지 인간/권리 발급자 진위 인증이 아니다. fixture는 formal master가 아니다.

## 반환
time/frame/sample 범위·evidence·pass/fail/unverified/not_applicable, 전체 요구/각 occurrence·조건·분야/전체·최종 파일 판정과 재작업/입력/권한 조치. 실행 성공과 판정 책임을 분리한다.
