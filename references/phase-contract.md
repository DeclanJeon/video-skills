# 단계·인계 계약

## 정본과 소유권

이 문서 경로는 video-skills 루트 기준이다.
- 프리: video-preproduction-skills/production-director/SKILL.md.
- 프로: video-production-skills/production-supervisor/SKILL.md와 video-production-skills/docs/operations.md.
- 기존 장비 정본: 이 루트의 형제 ../contents-production-skills/. 각 하위 패키지 README의 옛 ../contents-production-skills는 이관 전 경로다.
- public entry와 프리/프로/포스트 패키지 디렉터리를 공용·agent 경로에서 동일 정본으로 참조한다. 부서의 자동 호출 금지 플래그는 보존하며 배정된 파일을 명시적으로 읽는다. 포스트의 실제 진입점은 video-postproduction-skills/SKILL.md이며 실행·지원·수령·QA는 해당 패키지의 현재 계약으로 검증한다. 등록이나 파일 존재를 실제 작품 실행·납품 검증 완료로 재해석하지 않는다.

요청한 범위만 수행한다. 프롬프트만이면 실제 이미지/음성/영상 생성 없음. 이미지 포함이면 감독의 P5/QA3 실제 산출물 계약을 수행한다. 종합 인계는 영상 프롬프트와 QA4를 포함한 영상 생성 전 설계까지 감독 소유다. QA4 이후 실제 영상 생성과 테이크 검수는 총괄 소유이며 legacy P7은 포스트 대체물이 아니다.

### 단계 브릿지 실행 규약 (`scripts/stage_bridge.py`)

오케스트레이터와 단계 총괄은 모든 단계(`S0`–`QAF`) 진입 및 다음 단계 전이 전에 `python3 scripts/stage_bridge.py --project <ROOT> --json`을 실행해 현재 판정 단계(`detected_stage`)와 해당 단계의 필수 읽기 문서(`mandatory_read_skills`), 필수 검사(`mandatory_commands`), 종료 게이트(`exit_gates`), 금지 우회(`forbidden_shortcuts`)를 확인해야 한다. `bridge_warnings`에 보이스 락·리듬 경고가 뜨면 해소 또는 명시적 사용자/감독 결정 없이 다음 단계로 넘어가지 않는다. `stage_gap: requested=… detected=… missing=[…]`(지정 단계가 감지 단계보다 앞섬)도 같다: 빠진 산출물을 먼저 만들거나, 의도한 재개·수정이면 그 근거를 원장에 기록한 사용자/감독 결정을 남긴 뒤에만 진행한다. 종료 코드가 0이라는 사실은 통과가 아니다.

### 프리 완결 게이트와 크레딧 승인 (DES-36)

프리→프로 진입은 `cp2/stage_gate.py`의 `pre_complete`(필수 단계 전부 산출물·원장 등록·QAR 판정 충족)가 참일 때만 열린다. `project_pre_to_pro.py`가 이를 직접 확인하고(`pre_incomplete` 차단), `ledger.py register`는 앞 단계 미완 상태의 전진 등록을 거부한다. 면제는 사용자/감독 승인 근거가 있는 `RUL`(`waived_stage`·`reason`·`approved_by`)로만 한다. 생성(GEN) 예약 전에는 `scripts/credit_estimate.py`의 예상 크레딧 보고서를 사용자에게 알리고 승인(`approve`, 원문 기록)을 받아야 하며(`production reserve`가 확인), 한도·만료는 두지 않는다. 프리 마지막에는 `ANIM`(보드·패널로 가편집본을 조립해 렌더 프레임 컷별 4축 검수)과 `QA-A`(`QAR-A`, 현재 빌드·리뷰 해시 교차 검증)가 있으며 `video-preproduction-skills/scripts/animatic_review.py`가 단일 판정기다([DES-64](../video-preproduction-skills/docs/design/64-animatic-review-gate-contract.md)). 설계: [DES-36](../video-preproduction-skills/docs/design/36-preproduction-completeness-contract.md).

### QA4 전 오디오 경로 판정 및 네이티브 기본값 (DES-76)

video-preproduction-skills/docs/design/07-video-prompt-spec.md §9의 `audio_path`(`native` | `separate` | `hybrid`, `hybrid` 시 `hybrid_strategy`: `sfx_native` | `cut_level`)를 유지하되, **기본값은 무조건 `native`**다([DES-76](../video-preproduction-skills/docs/design/76-native-audio-default-voice-extraction-and-non-silent-video-contract.md)).
- **프로덕션 `native` 동시 생성 기본값:** 특별한 지시가 없으면 캐릭터 보이스, 대사, 씬/컷/테이크별 현장음(`AMB`), `SFX`, `VFX` 연동 효과음, 인물 호흡, 리듬은 **프로덕션 영상 생성 시 함께(`native`) 생성**한다. `separate`/`hybrid` 전환은 ① 사용자 명시 지시, ② 모델 자체가 `native_audio=false`, ③ `unwanted_bgm` 2회 연속 등 검증된 실패 폴백일 때만 허용한다(보이스 클론 미지원만을 이유로 자동 `separate` 강등하지 않는다).
- **BGM/OST(`MUS`) & 나레이션(`NAR`) 생성·믹스 분리 (DES-77):** 비다이제틱 BGM/OST(`MPR`), `NAR` 나레이션(`narration-plan-v1.json`), 보강 AI SFX(`SPR`)는 프리에서 프롬프트·구간·목소리·출처만 동결하고 **프로덕션 Wave 2(`scripts/production_audio_assets.py`)에서 AI 생성**해 `07_takes/audio_stems/`에 `48kHz` 스테레오 비무음 WAV로 보관한다. 포스트프로덕션은 외부 AI 생성 API 호출 없이 수령한 `VO`/`MX`/`FX` 스템의 믹싱·덕킹(`-6 LU`)·루프·트림만 전담한다. `NAR` 대사는 영상 생성 프롬프트 발화 지시에서 분리하되, 해당 컷의 영상 자체는 무음이 아니라 호흡·룸톤·효과음을 `native`로 생성한다.
- **레퍼런스 음성 클로닝·참조 음악:** 영상 모델에서 참조할 레퍼런스 음성을 클론해야 하면 **Fish Audio(`fish-audio`) 1순위**로 **프리프로덕션(`P5B_VOICE`, QA4 이전)**에서 완료해 `REF-CHR-*-voice`(`@Audio`/`@Video`)로 결속한다. 참조 음악이 있으면 `music_rhythm_ref`(BGM 본편 삽입 제외) 및 BPM·비트 싱크 리듬 지시로 프롬프트에 반영한다.
- **미참조 네이티브 캐릭터 보이스 추출(DES-76/77):** 외부 보이스 참조 없이 영상 모델이 자체 생성한 캐릭터 보이스는 채택 테이크에서 `scripts/extract_character_voices.py`로 `07_takes/extracted_voices/<CHR-ID>/REF-<CHR-ID>-extracted-voice.wav` + 매니페스트로 추출·보관(F0·길이·거부 테이크 배제 검증)해, 프로덕션 Wave 2에서 해당 캐릭터 보이스로 나레이션(Fish Audio 클론)을 만들거나 후속 컷/회차에 재사용할 수 있게 한다.
- **나레이션 기본 = Typecast / 모든 fallback = `native`:** 드라마·연기가 필요 없는 나레이션(`NAR`)은 **Typecast 기본**(원래 캐릭터 보이스 유지 시 **Fish Audio** 보이스 클론, 선택 백엔드 `ElevenLabs`/`Newtake`/`Dreamina`). 모든 음성 fallback은 영상 모델 `native`다(`scripts/backends/tts.py` `resolve_voice_backend()`).
- **무음 영상 추출 절대 금지(`NSV01`–`NSV04`, `VPC07`):** 어떤 경로·어떤 영상에서도 오디오 스트림이 없거나 실질 무음(`<= -55.0 dBFS`)인 영상은 생성·추출·납품할 수 없다(`scripts/non_silent_video_gate.py`).
fallback(`separate` 또는 `hybrid`)으로 전이된 경우 오케스트레이터가 다음 한정 작업의 책임자다: sound-designer의 실제 APR → 필요한 음성/SFX 실행자에 승인된 콜시트 배정(유료 TTS·음성 클론은 `AP-AUD` 사용자 승인 필수; BGM/OST 음악 생성은 제외) → 실제 파일·발화 실측·청취 근거 수령 → assistant-director에게 실측 시간 보정 배정 → 인덱스/의존 핀 갱신과 timeline 재검사 → video-prompt-engineer의 VPR → QA4. 실제 도구·전송·비용 승인이 없으면 해당 선행 작업에서 차단한다.

**세로 납품 인계.** 프로젝트 헤더의 선택 필드 `delivery_aspect`·`vertical_mode`([DES-18 §5.0](../video-preproduction-skills/docs/design/18-genre-profile-and-routing.md))를 인계 항목에 포함한다. `aspect`는 생성 화면비이고 두 필드는 납품 캔버스·방식이다. 값이 없으면 `aspect`를 따른다. 프로덕션은 `aspect` 기준으로 생성하고, 납품 방식은 포스트가 수령 시 읽는다.

**프로덕션 생성 해상도(`draft` 우선 / `480p` 기본) → 포스트 1080p 업스케일 경계.** 프로덕션 영상 생성은 가능하면 무조건 **`draft` 모드**, `draft` 미지원 시 **`480p` 해상도**로 실행한다(`cp2/prompt_compile.py`의 `resolve_production_quality()`가 `provider_params`에 `production_resolution_policy`·`post_upscale_target="1080p"`를 주입하고 `production/resolution_policy.py`의 `enforce_production_resolution()`이 미승인 720p/1080p 직접 생성을 차단한다). 두 옵션 모두 미지원 모델만 최저 지원 해상도로 폴백하고 사유를 남긴다. 프로덕션에서 생성된 1080p 미만 클린 테이크의 **1080p 업스케일**은 포스트프로덕션 전담이며, 자막·타이포그래피 합성 전에 클린 원본을 먼저 업스케일한다. `project_pro_to_post`는 `IntakeRequest.upscale_plan`에 클립별 `{clip_id, src_w, src_h, target_w, target_h, method, resolution_exception, quality_review_required}`와 `unknown_resolution_clips`(해상도 미상=불필요로 오독 금지, 경고)를 핀한다. target은 delivery-profile 캔버스 기준(시네마스코프는 1920×1080 레터박스 안쪽, 단변 1080 강제 금지). method는 `lanczos`(단순 확대, 화질 복구 아님)/`ai_remote`(승인 필요, 시간축 일관성 미보장·깜빡임 가능)로 고지하고, 크기 PASS와 품질 review를 분리한다(얼굴·텍스트 컷은 전후 프레임 육안 큐). `--scaffold-missing`은 brief/profile 초안(`status: draft_unapproved`, 비율·fps는 direction-brief 유도·불가 시 unknown)만 만들고 edit-authority는 만들지 않으며, draft authority/0 채움 digest는 intake가 거부한다. 네이티브 해상도 예외는 `resolution_exception: face_closeup|onscreen_text|hero|product_detail|none` 기준표 참조를 기록하고(경고 모드), 크레딧 보고서에 draft 절감액/네이티브 대안을 병기한다. 원격 업스케일 `--raw-scale`은 명시 승인 기록이 있을 때만 허용하고, 출력 fps/길이/오디오 동기 실측을 결과 JSON에 남기며 실패 시 부분 산출물을 무효 표시한다.

이 음성 생성은 프리 설계에 필요한 prerequisite이며 전체 영상 배치 init/G0/QA4 통과를 꾸미지 않는다. 실제 출력·job/attempt·승인·실측 근거는 기존 작품 이력/프리 원장에 기록하고 이후 프로 projection에 자산·핀·음성 coverage로 인계한다. 감독은 프리 설계 소유권을 유지하고 장비 결과가 돌아온 뒤 보정된 설계부터 재개한다. 별도 포스트 구현이나 legacy P7을 호출하지 않는다. 텍스트 전용 요청에서는 추정/미실측임을 표시하고 실제 음성을 생성하지 않는다.

## 프리 사운드 소스 확보 → 인계

실제 스톡 사운드가 필요한 요청은 video-preproduction-skills/sound-designer/SKILL.md와 해당 references/stock-audio-sourcing.md에 따라 프리에서는 **AMB·SFX·VOC**(및 `native`/`hybrid`용 `REF-CHR-*-voice`/`REF-CHR-*-speech-video`/`REF-NAR-voice` 참조 자산) 중심으로 CSV 관련 사이트를 순회·검색하고 후보 청취·개별 권리 확인·필요 파일 확보까지 수행한다. `MUS`(BGM/OST)는 전 경로 **`use_stage = "post_only"`** 로 고정해 비디오 생성 프롬프트에는 넣지 않는다. 프리에서는 서사 기능 설계·`MPR` 프롬프트 작성·후보 탐색까지 수행하고, **프로덕션 Wave 2(`scripts/production_audio_assets.py`, `ace-music` 1순위 / `gemflow` 레거시 폴백, `AP-MUS` 승인 필수)**에서 생성해 `07_takes/audio_stems/`에 저장하며, 포스트프로덕션은 수령한 `MX` 스템의 편집·덕킹·믹싱·권리/Content ID 확정만 전담한다(DES-77/DES-78). 사이트 목록을 소스 납품으로 대체하지 않는다. 설계 완료와 소스 확보 완료를 구분하고 미확인 권리/청취/필수 파일은 partial/blocked로 남긴다. 확보된 AMB/SFX/VOC/음성참조 및 `post_only` 설계 큐는 [프리 사운드 통합 정본](../video-preproduction-skills/docs/design/11-sound-sourcing-integration.md)의 단계/등록 계약에 따라 파일·해시·기술 정보, 큐별 사용 구간/용도, 검색·소스 원장, 권리 증빙(`REF-*-rights`)·청취(`REF-*-review`)·수령자 전달 조건을 함께 핀한다. `generation_input`만 해당 생성 요청의 실제 입력이며 `post_only`를 일괄 업로드하지 않는다. 감독이 기존 writer 계약에 맞춰 등록하고 아래 projection의 audio_cues/asset closure와 `post_deferred_cues` 포스트 인계에 보존한다. 포스트 패키지 구현은 이 변경의 대상이 아니다.

## 프리 → 프로: 결정론적 투영 (`scripts/project_pre_to_pro.py`)

프로덕션은 CSV를 직접 받는 범용 변환기가 아니므로, **표준 변환 스크립트**로 프리 원장·보드에서 불변 `Project` / `CoverageEnvelope`와 `source_map`을 생성·검증한다(예제 fixture를 작품 데이터로 복사하지 않음):

```bash
python3 scripts/project_pre_to_pro.py --project <ROOT> --json
```

이 스크립트가 자동으로 수행하고 보장하는 계약은 다음과 같다:
1. **사전 검사·격리**: `ledger.json`에 `production` 네임스페이스가 있으면 차단하고, `index_lint.py --stage board`와 `timeline_check.py` 기준 통과(빈틈/누락 시 G0 차단) 후 진행.
2. **모델 매핑 & L/J-cut 분기**:
   - 일반 작품은 `video-production-skills/production/upstream.py`의 `Project`(`shots[]`, `storyboard.panels[]`, `speech[]`, `audio_cue_ids`, `audio_path`/`hybrid_strategy`/`cut_audio_path`/`has_speech`, `Character`의 `voice_reference`/`speech_video_reference`, `asset_registry`, `artifacts`)로 직렬화하고 `derive_coverage` / `derive_asset_uses` / `export_coverage`를 실행한다.
   - **`MUS-*` 등 `post_only` BGM/OST 큐**는 영상 생성 `modality="audio"` 요구에서 제외하고 `post_deferred_cues`(`deferred_post_cues`)로 분리한다.
   - **L/J-cut 중복 대사**가 있으면 `CoverageEnvelope` 원본을 작성해 교차 컷별 `speech:<cut>:<dialogue>` 키와 원본 `locator`(CSV 행·구간)를 보존한다.
3. **핀·경로·해시 고정**: `production-input-v1.json`, `production-coverage-v1.json`(`origin.path`는 작품 루트 기준 상대 경로), `production-source-map-v1.json`(원본 CSV/header/SCR/`hybrid-still-manifest.json` 해시 포함; 단 `hybrid_stills` 실물 렌더링 소유권은 P7 포스트, `source_map`은 권리/창작 승인 증거가 아님)을 불변 파일로 저장한다.
4. **총괄 G0 검증**: 프로 패키지 `python3 scripts/production.py --help` / `python3 scripts/production.py coverage --help` 확인 후 기존 `validate`/`ready`/`verify_scope`를 통과해야 `reserve`/`submit`으로 진행한다.

수동 투영이 필요한 특수 예외에서도 위 1–4 계약(mandatory 자산 closure, `available`/`verified` status, `CoverageEnvelope` `extra=forbid`)은 동일하게 적용되며, `qa/boundary-check.py`가 합성 `Project`·`CoverageEnvelope` 계약을 검증한다.

## 생성 입력 동결 (`scripts/generation_manifest.py`, DES-37)

프로덕션은 프리 QA4가 통과시킨 입력만 쓴다. GEN마다 `VPR-nn.refplan.json`(재료별 전달 방식: `reference`/`text_anchor`/`model_native`/`not_applicable`)을 `refplan_check.py`로 검사하고, QA4 직후 동결한다:

```bash
python3 scripts/generation_manifest.py freeze --project <ROOT> --manifest <ROOT>/batch.json   # QA4 검사 + refplan 검사 통과 시에만
python3 scripts/generation_manifest.py compile-state --project <ROOT>                          # production init 입력 State
# 동결 뒤에 크레딧 보고서를 만든다(credit_estimate.py report가 gmf_sha256을 기록하고, credit_gate.check가 일치를 요구한다).
# 보고서가 동결보다 먼저 만들어졌다면 stamp-credit로 묶을 수도 있다(기존 승인은 어느 쪽이든 무효).
python3 scripts/generation_manifest.py stamp-credit --project <ROOT>
```

- `generation-manifest-v1.json`은 GEN별 VPR 바이트·참조 에셋 바이트(sha256)를 고정한다. `production prepare`는 GMF가 있거나 소스맵에 `gmf_required: true`가 있으면 `undesigned_generation`·`prompt_not_qa4_approved`·`delivery_downgrade_unapproved`·`refplan_mismatch`·`gmf_scope_mismatch`·`gmf_credit_unbound`로 설계 밖 입력을 거부한다.
- 거부는 프로덕션에서 생성으로 메우지 않고 소유 부서로 돌려보낸다(`return_to_pre`): 이미지 → storyboard-artist, 음성 → sound-designer, 프롬프트·전달 방식 → video-prompt-engineer. 해소는 `RUL` → GMF 재동결 → 새 크레딧 고지·승인 순서다.
- 예외: 같은 GEN의 같은 입력 핀 재시도, `prev_tail` 프레임의 로컬 추출(생성 아님), 안전필터 거절 시 P5 패널 수정(GMF 재동결로 추적).
- `CP2_GMF_LOCK=off`는 명시적 해제(경고 출력)이며 레거시 프로젝트(GMF도 래치도 없음)는 영향이 없다.

## 원장 writer 격리와 재작업

최초 초기화부터 프리 writer는 ledger.json만, 프로 ProjectStore는 별도의 production-ledger.json만 사용한다. 기존 작품 상태의 파일 링크로 둘을 연결한다. 한 writer만 활성화하고 이력 도구는 별도 .history를 사용한다. immutable coverage origin을 mutable 상태 파일과 같은 경로로 쓰지 않는다.

기존 ledger.json에 production namespace가 있으면 **cp2.Ledger.register/mark-stale 등 쓰기를 차단**한다. 단순 순차 실행으로는 namespace 손실을 막을 수 없다. 현재 파일과 원격 ID를 보존하고 status/read_recorded만 수행한 뒤 명시적 preservation migration을 마련할 때까지 프리 수정은 차단한다.

분리된 원장에서 프리 수정이 있으면 현재 projection/coverage와 영향받는 downstream을 invalid 상태로 기록한다. 실제 scope 변경 승인과 revise-scope/invalidate/revalidate 절차로 새 핀을 적용한다. 새 init으로 기존 원격 이력이나 unknown 예약을 지우지 않는다.

## 장비 keep / retire

| 구분 | 대상 | 정책 |
|---|---|---|
| public coordinator | video-skills | 공용 및 기존 agent roots에서 동일 canonical SKILL.md |
| source-only equipment (external/optional, not departments) | `camera-motion-reference-analysis`, `searching-social-media` | **부서가 아닌 선택적 외부 장비**(구형 활성 등록 해제, 필요 시 `../contents-production-skills/<name>/SKILL.md`를 명시적으로 읽고 콜시트에 `coordinator=video-skills`, `phase owner`, `no callback` 전달). **`camera-motion-reference-analysis`**: 제공된 레퍼런스 영상·타임코드 관찰 기록에서 카메라 움직임(워킹·돌리·트래킹·팬·틸트·오빗·핸드헬드, 공개 타이밍, 렌즈/움직임 구분, 모션 브리프 도출)을 분석할 때 사용하며 관찰된 화면 변화와 추론된 3D 움직임을 분리(생성·트래킹 근거 없는 정확한 카메라 솔브 제외). **`searching-social-media`**: Flucto를 통해 공개 SNS 영상 게시물(YouTube/Instagram/TikTok/X/Threads/Reddit, 미지정 시 YouTube 최대 10건)의 사례·레퍼런스·시청자 반응 근거를 검색·수집할 때 사용하며 범용 텍스트/이미지/댓글 크롤러·트렌드 예측기·다운로더·게시 도구가 아님 |
| source-only still/profile refs (external/optional, not departments) | `storytelling-with-still-images`, `community-shorts-stills-pipeline` | **부서가 아닌 선택적 외부 참조/프로필**. 필요 시 `../contents-production-skills/<name>/SKILL.md`를 읽고 아래 `still-only` 및 `webtoon-shorts` 경계에 따라 적용. 자동 발행·미승인 외부 생성 금지 |
| source-only equipment | higgsfield-*, blender-previsualization, open-3d-production | 구형 스킬 활성 등록은 전부 해제. 필요할 때 canonical legacy root의 <name>/SKILL.md를 명시적으로 읽고 현재 도구·승인으로 실행. 콜시트에 coordinator=video-skills, phase owner, no callback 전달 |
| music generation equipment | **ace-music**(1순위, MCP `ace-music`: `create_song` / `continue_score`) · **gemflow**(레거시 폴백, MCP `mcp__gemflow__gemflow_music`) | BGM/OST는 **프로덕션 Wave 2(`scripts/production_audio_assets.py`·`scripts/music_route.py`)에서 `AP-MUS` 승인 후 생성**하고, 포스트프로덕션은 수령한 `MX` 스템의 편집·덕킹·믹싱·권리 확정만 수행한다(Suno 미사용). 설계: [DES-38](../video-preproduction-skills/docs/design/38-music-prompt-and-gemflow-routing.md) · [DES-77](../video-preproduction-skills/docs/design/77-multimodal-ai-production-consolidation-and-pure-post-boundary.md) |
| source-only history | recording-production-history | 활성 등록 해제. 필요할 때 canonical legacy root의 recording-production-history/SKILL.md를 읽고 .history 도구 사용. 기존 설치본 별칭 대신 원본 경로 사용 |
| resource-only | video-production-assets/scripts | historical registration은 SKILL.md 없는 호환 디렉터리로 교체해 기존 auditor import 유지. 공급자는 canonical legacy root에서 관련 참조를 읽음 |
| retire planner/router | creative-production 및 나머지 legacy 기획·카메라 설계·스토리·보드·animatic 라우팅 | 활성 symlink와 Pi 양의 explicit 항목만 제거. 원본 전체는 보존 |

standalone image/web provider는 이번 영상 라우팅의 대상이 아니다. 영상 장비의 옛 creative-production callback은 현재 콜시트에서 superseded이며, 실제 지원 schema·선택 ref·승인은 계속 필수다.

## 스틸 전용 영상 분기 (`still-only`)

사용자가 **영상 생성 모델 없이** 승인된 스틸 사진·일러스트·스토리보드 패널·증빙 이미지와 오디오(내레이션·대사·음악·SFX)만으로 로컬 MP4 조립을 요청하면 `video-production-skills`의 영상 생성·테이크 단계를 건너뛰고 [포스트 연결 계약](postproduction-slot.md)과 [포스트 진입점](../video-postproduction-skills/SKILL.md)의 [스틸 조립 계약](../video-postproduction-skills/references/still-only-assembly.md)으로 연결한다. 기획·큐 표 참조 정본은 `../contents-production-skills/storytelling-with-still-images/SKILL.md`(선택적 외부 참조 장비; 부서 아님)다.

- **생성 금지 vs 조립 허용:** 영상 생성 모델 사용은 금지되지만 승인된 스틸과 오디오를 로컬 MP4로 조립·인코딩하는 것은 허용된다. 새 스틸 제작이 추가로 필요하면 영상 생성 모델로 대신하지 않고 별도 승인된 이미지 경로만 사용한다.
- **필수 입력·차단:** 승인된 스틸 목록(순서·파일·해시 확인; 미관찰 스틸은 `proposed—not inspected`로 분리하고 조립에서 제외), 승인된 오디오·대사(실측 길이 또는 생성 전 `estimated` 표시·권리 근거), 큐 표(`Start–end`, hold 목적, exact speech, 사운드/전환), 전달 프로필·수령자(`receiver`)가 필요하다. 기획·읽기 전용·비생성 요청이면 큐 표와 대본만 반환하고 오디오 합성·파일 조립·MP4 인코딩을 수행하지 않는다.
- **로컬 조립·QA:** 기존 FFmpeg 또는 지원되는 로컬 Craft(FilmCraft/EffectCraft/SoundCraft) 경로로 로컬 MP4를 조립한다(no-clobber; 외부 업로드·게시 없음). 실제 디코드·전구간 재생/청취·런타임·해상도·오디오·자막·스틸 순서·크롭 가독성·사실 경계 QA를 수행하며, 인코드/probe 성공만으로 내용·가독성 QA 통과를 주장하지 않는다(미검수는 `UNVERIFIED`).

### 선택형 웹툰 쇼츠 프로필 경계 (`webtoon-shorts`)

이미 그려진 정지 웹툰·일러스트 에피소드로 9:16(1080×1920, 30fps, 60초 원장 기준) 한국어 커뮤니티 사연 쇼츠를 로컬 조립·검증할 때만 `../contents-production-skills/community-shorts-stills-pipeline/SKILL.md` 프로필 경계를 선택적으로 적용한다(생성형 영상 모델·실사 촬영·단독 이미지 생성 비대상).
- **금지 범위:** 외부 게시·YouTube 업로드·재생목록 편입·Drive/Sheets 미러링 등 자동 발행 부작용을 실행하지 않으며, 승인 없는 외부 생성(기존 고정 내레이션 WAV가 있을 때 TTS 재합성, 미승인 TTS/이미지/LLM 메타데이터 호출)과 비밀값 저장·노출을 금지한다.
- **불변 규칙:** 60초 기준 원장(`target_duration_s=60`)은 후처리 배속(`setpts`/`atempo`) 때문에 재작성하지 않으며, 비전 모델 판독보다 픽셀 기하 측정(패널 채움/머리 여백)을 우선하고, 렌더 성공이나 sidecar만으로 `audio_listening_verified`·발행 게이트 통과를 선언하지 않는다.

## 프로 → 포스트

video-production-skills/docs/operations.md와 video-production-skills/production/handoff.py의 G5를 그대로 적용한다. 수령자·권리 근거·현재 selection/구간·접합·전체 흐름 재생과 `audio_path`/`clip_audio_paths`/`post_deferred_cues` 인계가 없으면 sources_ready일 수 있어도 handoff 완료는 아니다. 실제 승인된 편집 수령자의 근거로 G5를 진행하고, 포스트 총괄은 별도 IntakeRequest로 현재 입력을 수령·검증한다. 슬롯 이름이나 오케스트레이터 자신을 가짜 post receiver로 입력하지 않는다. 요청 범위에 후반/최종 영상이 있으면 [포스트 연결 계약](postproduction-slot.md)에 따라 실제 entry → intake/validate → 편집·현재 QA·로컬 납품으로 진행한다. 필수 입력·승인·지원·검수가 부족하면 정확한 단계 차단과 재개점을 남기고 final 목표를 유지한다.

### Tier M 하이브리드(`hybrid_still_i2v`) 경계

옵트인 경로인 Tier M 하이브리드(`production_tier: "hybrid_still_i2v"`)의 단계·게이트 계약은 [DES-16](../video-preproduction-skills/docs/design/16-hybrid-still-i2v-contract.md)을 따른다. 기존 `studio_full` 기본 경로와 원장 격리·오디오 3원칙은 변경되지 않는다.

### 컷 단위 `previs_v2v` 경계

`render_mode: previs_v2v` 컷은 다중 컷 GEN 패킷에는 들어가지 않지만(PBG02), 일반 컷처럼 coverage(shot·panel·대사·cue)에 포함되고 `freeze`가 컷마다 단독 GEN `PV-<cut>`(번들 QA4 통과 필수, 없으면 freeze 거부)으로 GMF에 등재하며 production Clip·handoff·post까지 일반 테이크와 같은 체인을 탄다([DES-60](../video-preproduction-skills/docs/design/60-previs-first-class-clip-and-provider-neutral-motion-transfer.md)). 계약·가드·QA·폴백은 [DES-35](../video-preproduction-skills/docs/design/35-previs-v2v-camera-lock-contract.md)를 따르며, 인계 산출물은 컷별 `previs-v2v-manifest.json`(레거시 PV `audio_stripped` 기록 + 플레이트·명세 해시 + 카메라 QA 증거)이다. 신규 파이프라인에서는 읽기 전용 `--stage measure_fix`로 `camera_fix.json`만 생성하고, 실제 줌 보정(`camera_zoom_fix`)과 최종 오디오 믹싱은 `P7` 포스트가 소유한다(DES-76/85/87). 이미 만들어진 클립의 재사용은 카메라 QA PASS·해시 일치·사람 시각 QA 기록이 모두 있을 때만 `previs_import.evaluate`가 `ready`를 낸다.
