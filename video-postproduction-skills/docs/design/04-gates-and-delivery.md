# 04 — 검수·조건 해소·최종 마스터·납품

## 1. 게이트와 책임

아래 PG는 production의 G0–G5를 대체하지 않는 post 게이트다. 모든 판정은 pass/fail/unverified/not_applicable와 범위·이유·현재 evidence를 가진다. 증거 종류는 문서/metadata, 실제 기술 검사, 보고된 시청·청취, 직접 관측을 구분한다.

| 게이트 | 통과 조건 / 결과 |
|---|---|
| PG-E 환경 준비 | 필요한 앱/실제 CLI·의존성·권리/환경 적합성 탐지. 없으면 설치·설정·격리 기능/보안 검증 후 재개. 미해결 조치가 있으면 구체적 상태로 보존. 실제 미디어 투입 전 통과. |
| PG0 수령 | 원본 Handoff(`audio_path`, `post_deferred_cues`)+요구/인덱스 보완 입력(`clip_audio_paths`, `EditBrief.bgm_policy`/`cue_sheet`/`beat_locked_edit`), source/approval/권리·범위/실제 stream/timebase/색, 조건부 ticket·수령 범위. 미제공 stem/handle을 생성하지 않음. |
| PG1 편집 계획 | 승인 edit brief/변경 범위·정확한 clock/profile, 필수 사건/대사(`protected_speech_ranges`)와 edit map, backend capability·권한·출력/비용. 새 서사/부족 범위·지원 불가를 사람에게 반환. |
| PG2 picture | 실제 assembly/fine cut에서 사건/연기/화자/반응·공개 순서·페이싱/연속성·J/L cut/retime/재구도·`protected_speech_ranges` 트림 가드·`beat_locked_edit` 검수. 미변경 범위의 재사용 근거와 변경 범위의 새 검수 구분. |
| PG3 분야 | 합성·색(`color_ops.shot_match`·`color_qa` ΔE ≤ 8.0)·음향(`CueSheet`, `extracted_from_native` `DX_FX`, `derived_from_cue`, `.ogg`/`mjpeg` `48kHz stereo` 디코드, LUFS 평준화·룸톤 베드·5~15ms 페이드·`no_bare_sine_ost`, `allow_picture_audio` 정책)·자막(`has_speech` → `audio_mode` 매핑, `orphan_word_guard`·`style_variant`)의 실제 결과, 해시/recipe/폰트/clock, conditional fix 결과와 분야별 리뷰. 원본+각 patch/합친 결과의 부작용 대조. |
| PG4 결합 검수본 | 고정 timeline/분야 결과를 결합한 파일의 전체 재생(무음 1회 포함)·해당 청취. 의미·정체성·표정/가시성·대사/자막/음향/덕킹·접합·룩·전체 흐름을 다시 확인. |
| PG5 최종 파일 | 승인 설정(`FinishingRecipe.mix_mode`: `soundcraft_mix` \| `native_picture_audio` \| `silent_master`)으로 실제 전체 렌더 종료, 파일/hash/전체 decode·길이·frame/sample/channel/색/`audio_required=(mix_mode != "silent_master")`·loudness 등 대조. PG4 후 재인코딩/수정됐으면 최종 파일에 필요한 새 검수. |
| PG6 채택/납품 | 최종 파일 전구간 시청·해당 청취, 현재 요구 전부/해소 ticket·**`CueSheet` 권리/크레딧/Content ID(`unknown`/`blocked` 차단) 및 `timeline_digest` 일치**·`AttributionRecord`(`caption_style`/`audio_music`/`audio_stem`)·수령자/납품물 completeness. 최종 채택 승인과 현재 CAS. |

기술 decode나 정지 contact sheet는 PG4/PG6의 시간 흐름·청취 검사를 대체하지 않는다. 실제 검사 능력이 없으면 unverified이고 preview는 만들 수 있어도 정식 master release는 닫힌다. 사람이 제공한 선언도 ‘보고된 evidence’로 식별하고 code가 동의·시청 진위를 인증했다고 쓰지 않는다.


### 브랜디드 쇼츠 재편집의 저해상도 프록시 반복

사용자 소유 기존 클립을 브랜드 편집 문법의 쇼츠로 재편집하는 `R-BRANDED-SHORTS-EDIT`는 고해상도 최종 렌더 전 저해상도/러프 프록시를 만든다. 9:16 기준 예시 해상도는 `540×960`이다. 사람은 총평만이 아니라 적용할 부품 ID와 타임코드로 수정 지시한다(예: `CAPTION-KINETIC-02`, `00:04.2–00:06.0`). 반복이 끝나면 동일 타임라인/스타일 토큰으로 고해상도 마스터를 만든다. 저해상도 PASS는 편집 방향 승인일 뿐 PG4/PG6를 대체하지 않는다. 편집 브랜딩 정체성 유지 검사는 HEX·폰트·자막 계층·B-roll 질감·금지 스타일 회귀를 대조하며, 캐릭터/장소 고정 검사와 별개 축이다.

## 2. 조건부 source와 변경의 해소

production의 conditional verdict는 과거 사실로 보존한다. post는 `FixTicket(source/range/defect/required_fix/receiver/acceptance_policy)`를 받아 별도 `ResolutionRecord`로 닫는다. resolution에는 실제 적용 산출물/recipe, 수정 전·후 구간, 결함 해소와 부작용 검수, reviewer·현재 revision이 필요하다.

‘작업 예정’, native effect가 추가됨, 담당자 이름만 있음은 해소가 아니다. imports/필수 행동에 영향을 준 결함, 실행 불가능한 복구는 production 반환 또는 명시적 scope 변경으로 처리한다. 미해소 conditional/stale을 최종 master accepted로 올리지 않는다. 원래 조건부 source를 후속 변형/효과에 소비할 때도 현재 usable한 속성인지 확인한다.

scope/구간/순서/retime/합성/자막·번역/대사·믹스/색/재구도가 바뀌면 영향받은 event coverage·접합·분야/전체 증거를 invalidate한다. 미변경 독립 작업의 evidence는 relevant fingerprint가 동일하고 물리 핀이 유효한 경우만 유지한다. 전체 재검을 무조건 매번 요구하는 것과 관련 변경 검수를 건너뛰는 것을 모두 피한다.

## 3. 실제 파일 QA

- source/offline/relink: basename 비슷함이 아니라 hash/native resource ID/range/편집 readback으로 확인. 누락을 검정 프레임/placeholder로 메우지 않는다.
- 영상: 전체 frame decode, 실제 크기/SAR/DAR/fps/PTS/길이, 예상한 공백/hold와 예상 밖 black/freeze/duplication 구분, 색 range/transfer·잘림·alpha edge·오류/워터마크·기밀 노출 확인.
- 음향: 필요한 stream/채널/sample rate, 실제 길이/입출구/접합 sync, clipping·true peak·LUFS와 profile 허용치, 대사 가청성/중복·음악/SFX 관계. 의도된 무음/암전은 승인 구간과 대조한다.
- 컷별로 생성한 `native` 클립을 이은 영상은 이음새의 **음색 연속성**(`audio_seam_check.py`)과 `SND` 필수 큐의 **믹스 반영**(`audio_cue_coverage.py`)을 확인한다. `audio_seam_check`는 `warn` 등급(DES-28 §2, 청취 확인 대상)이다. `audio_cue_coverage`는 기록 대조라 `CC1`·`CC2`·`CC4`가 차단이고, 스템 검출 실패 `CC6`은 임계값이 가설이므로 사람의 `detection_waiver`(사유 기록)로 미검증으로 내릴 수 있다. `audio_seam_check`의 `out_of_range_s`(미디어 길이를 넘는 컷 경계)는 보드·미디어 불일치 신호라 `WARN`이며 통과가 아니다. `audio_cue_coverage`는 필수 표시인데 id가 파싱되지 않는 행(`SFX-05 유리`처럼)이 있으면 입력 오류(종료 2)로 멈춘다(필수 큐가 조용히 빠지는 것을 막는다). 둘 다 청취를 대신하지 않는다. 설계: [네이티브 오디오 연속성 설계](../../../docs/superpowers/specs/2026-12-06-native-audio-continuity-cue-coverage-design.md).
- 자막/그래픽: 승인 원문/화자/번역·cue timing, 실제 font/glyph/line bounds, face/action/UI safe mask 가림, 중복 burn-in·오탈자·반전 누설, attribution.
- 최종 인코딩 변경으로 마지막에 오디오/자막이 빠지거나 duration이 바뀔 수 있다. 중간 preview PASS만으로 최종 master를 인증하지 않는다.

profile은 프로젝트가 정한 수치/허용치를 가진다. 모르는 규격을 임의 숫자로 채워 ‘표준 PASS’로 만들지 않는다. 기술/지각/권리·동의의 서로 다른 판정 범위를 보존한다.

## 4. 채택은 작업 성공과 별도 원자적 commit

실행 사실은 원래 job/명령 snapshot에 남긴다. 채택 직전에는 현재 요구/편집 fingerprint, 실제 소비한 source·승인/권리·recipe/font/LUT/plugin/backend/output 파일, PG 증거를 동일 writer/CAS에서 다시 대조한다. 틀리면 역사적 succeeded/rendered를 유지하되 current/master/납품을 열지 않는다.

특히 GUI export 성공·파일 존재·렌더 queue 완료·native inspect의 명령 개수는 최종 품질 판정이 아니다. 이미 관측한 job 사실을 준비 파일 검증 오류로 지우지 않고, 반대로 역사적 완료를 현재 유효성으로 쓰지 않는다.

## 5. 납품 구성

승인된 `DeliveryProfile`은 필수 납품물과 각각의 형식/길이/대상/수령 조건을 명시한다.

- 최종 master 및 지정 variant(가로/세로·clean/burned caption·언어·해상도 등 실제 요구만).
- 실제 존재하는 mix(`mix_mode == "soundcraft_mix"` 시 필수; `native_picture_audio`/`silent_master` 시 선택)/stems(`PostState.post_stems`, `extracted_from_native`, `derived_from_cue`)와 `CueSheet`(`format: "post-cuesheet/1"`, `timeline_digest`, `content_id_status`)·cue/offset/측정 기록. 없는 stem은 제공하지 못한 것으로 표시.
- 실제 편집 가능한 native 프로젝트/교환 프로젝트와 필요한 자산·폰트·플러그인 의존성, relink 지침·손실 목록. 재배포 불가 자산을 무단 bundle하지 않는다(`CueSheet.redistribute_with_editable` 준수).
- 선택 범위/전체 edit map, 원본→변환→출력 hash/버전, 요구 충족표, QA/수정/승인, 권리/`AttributionRecord`(`records/attribution.json`: `caption_style`, `audio_music`, `audio_stem`)/표기/수령자·주의사항.
- checksum manifest와 실제 파일 inventory. credentials·쿠키·signed URL·불필요한 개인 절대경로를 제거하고 수령자 접근/원본 제공 권한을 확인한다.

master-only 계약과 editable-project 계약은 다르다. 편집 프로젝트에 필수 폰트/플러그인이 빠졌는데 영상만 재생된다고 전체 납품 PASS를 하지 않는다. 필수 납품물 변경은 새 승인이 필요하다. 이 패키지는 로컬 납품 패키지까지이며 외부 업로드·게시를 기본 제공/자동 실행하지 않는다.

## 5-1. 실행 도구와 증거 (`postproduction/finish_ops.py`)

`apply_lut`, `normalize_loudness`, `clean_dialogue`, `interpolate_fps`, `encode_delivery`는 입·출력 sha256, 명령 snapshot, 측정값을 가진 `OpResult`를 남긴다. 이는 `QualitySubmission.finish_evidence`(선택, 기본 빈 튜플)에 첨부한다. `finish_evidence.evidence_status`가 계보(입력이 현재 source/artifact이거나 앞선 op의 출력)와 기록된 측정값(음량 ±1 LU·TP 한도, OTIO 왕복 일치, 품질 측정의 임계값 검증 여부)을 판정한다. 색·음향 등 분야 op는 PG3에, encode/quality/OTIO는 PG5에 결합된다. 증거는 게이트를 **낮출 수만 있고 올리지 못한다**. 없으면 판정은 그대로다.

정본 프로파일은 승인된 `edit_models.DeliveryProfile`이다. `07-delivery-profiles.md`의 `PROFILES`는 인코딩 레시피이고, `to_edit_profile(profile, fps=, channels=, tolerance_lu=)`로 *초안*만 만든다(fps·채널·허용오차는 사람이 정한다; 고정 크기 없는 프리셋은 거부). 최종 파일 검증은 기존 PG5(`verify_encoding`·`measure_loudness`)가 맡고, `has_faststart`만 별도 헬퍼다. 키프레임·비트레이트 상한은 측정하지 않으므로 unverified다. 시청·청취(PG4/PG6)는 대체하지 않는다.

CLI: `postproduction.py finish <project.json> <spec.json> [--attach <submission.json>]`. 프로젝트 안에서 연산 1개를 실행해 `OpResult`를 출력하고, `--attach`면 해당 `QualitySubmission`의 `finish_evidence`에 추가한다(상태 ledger는 건드리지 않음). `measure_quality`(SSIM·PSNR, libvmaf가 있으면 VMAF)와 `min_ssim`/`min_psnr`/`min_vmaf` 임계값을 spec에 줄 수 있다. 요청한 VMAF를 측정하지 못하면 unverified이므로 실패로 처리한다. 레터박스·크롭된 출력은 원본과 직접 비교할 수 없다. VMAF 패스는 `POSTPRODUCTION_VMAF_FFMPEG`, 없으면 `~/.local/share/postproduction-ffmpeg/ffmpeg`(사용자 로컬 libvmaf 정적 빌드, johnvansickle git build, 같은 호스트 md5로 무결성만 확인), 없으면 기본 ffmpeg를 쓴다. 시스템 ffmpeg는 바꾸지 않는다.

P2 연산(모두 `finish` spec으로 실행, `OpResult` 증거):
- 음향: `dialogue_chain`(de-ess→하이패스·presence EQ→compressor→정적 게인→192 kHz 리미터, 샘플 길이 보존), `room_tone_fill`(사람이 승인한 무음 구간에만 룸톤을 루프·10 ms 경계 페이드로 깐다. 무음을 스스로 판정하지 않는다), `verify_stem_sum`(스템 합과 믹스의 잔차 ≤ −40 dB).
- 픽처: `upscale`(저해상도/draft/480p 클린 테이크를 기본 **1080p** — 16:9 `1920×1080` / 9:16 `1080×1920` / 단변 `1080px` — 로 Lanczos+BT.709 업스케일. 타이포그래피·자막 burn-in 전에 실행하며 `upscaled_to_1080p` 측정값으로 PG3 증거를 남긴다; 별도 승인 원격 AI 업스케일 `scripts/remote/upscale.py`도 기본 `1080p` 타깃), `conform_clip`(이종 해상도·fps·SAR → 레터박스·정사각 픽셀·CFR·48k 스테레오. 오디오 없는 클립엔 무음 베드를 기록·추가), `retime_clip`(25–400 %, 슬로는 blend/mci 보간, 오디오는 피치 유지 atempo, 길이 1프레임 이내), `crossfade_join`(디졸브 overlap, `audio_lead_frames`로 J/L 컷, 5 ms 디클릭), `suggest_trims`(black·frozen·scene cut을 **제안만** 한다. `adopted: false`, `--attach` 불가).
- 중간 파일은 `.mov`(PCM)를 쓰면 샘플 단위로 정확하다. `.mp4`(AAC)는 인코더 패딩이 생긴다.
- 이 연산들은 클립 준비·대체 산출물을 만든다. 최종 master 채택은 native 조립과 PG 게이트를 거친다.

P3 연산:
- 색(`postproduction/color_ops.py`): `shot_match`(기준 컷 대비 채널 평균·표준편차 전이를 17³ `.cube`로 굽고 적용한다. ΔE가 줄지 않으면 실패), `color_qa`(인접 컷 평균 Lab ΔE76와 블랙/화이트 클리핑 비율 게이트. 기본 ΔE 8·클리핑 5 %는 프로젝트가 바꿀 수 있는 시작값이며 업계 표준이 아니다). 납품 인코딩은 BT.709 primaries/transfer/matrix와 tv range를 태깅한다.
- 자막(`postproduction/subtitles.py`, `caption_master.py`): Netflix Korean TTSG(16자/줄, 라틴·공백·문장부호 0.5자, 2줄, 성인 12 CPS)와 일반 요구(5/6초–7초)로 lint한 뒤, 통과한 큐만 FilmCraft 네이티브 자막 트랙으로 SRT/VTT 사이드카(+선택 burn-in)를 내보낸다. 사이드카를 다시 파싱해 승인 프레임·문구와 일치해야 하고, 프레임 수가 그대로여야 한다. burn-in은 큐마다 글자가 있고 title-safe(가장자리 5 %) 안이며 큐 밖 프레임은 변하지 않아야 한다. 자막이 얼굴을 가리는지는 검사하지 않는다(unverified).

`export_otio`: 컷 리스트 JSON(`name`, `fps`, `clips[name, media, media_frames, start_frame, frames]`)을 실제 OpenTimelineIO로 `.otio`에 쓰고 다시 읽어 완전히 일치해야 성공한다. 단일 비디오 트랙의 source range만 다루며 이펙트·오디오·마커는 없다. 패키지가 Python 3.14라 OTIO wheel이 없으므로 별도 인터프리터(기본 `~/.local/share/postproduction-otio/bin/python`, `POSTPRODUCTION_OTIO_PYTHON`으로 변경)에서 `scripts/otio_bridge.py`를 실행한다. 없으면 environment 오류다.

## 6. 진행률

각 branch별 서로 다른 분모를 별도로 표시한다: 수령 필수 입력, 필수 사건/대사 보존, 승인된 편집 work order, 분야별 작업·검수, 조건부 fix 해소, 실제 렌더, 최종 전구간 QA, 필수 납품물. 작업 성공/렌더 프레임률을 품질 완료율과 합치지 않는다.

planned/failed/unknown/unverified/stale/미해소 conditional은 해당 완료 분자에서 제외한다. 실제로 미선택인 optional만 근거에 따라 제외하고, 실제 소비한 optional의 실패는 감추지 않는다. 필수 요구/납품을 줄이려면 원/새 revision과 delta 승인이 필요하다. 프로젝트 완료는 필요한 환경의 PG-E 및 PG0–PG6와 필수 coverage/fix/deliverables가 현재 모두 닫힌 경우다.
