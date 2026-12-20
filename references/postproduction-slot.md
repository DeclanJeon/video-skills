# 프로덕션 → 포스트 연결 계약

## 정본과 적용 조건

현재 포스트 진입점은 [video-postproduction-skills/SKILL.md](../video-postproduction-skills/SKILL.md)이며 [후반 총괄](../video-postproduction-skills/postproduction-supervisor/SKILL.md)이 후반 상태를 소유한다. 요청에 후반작업이나 최종 영상이 포함되면 이 파일들을 실제 지침으로 읽는다. 자동 호출 금지 플래그는 유지한다.

실행 절차·지원 범위·권한은 포스트의 [references/execution-contract.md](../video-postproduction-skills/references/execution-contract.md), [운영 문서](../video-postproduction-skills/docs/operations.md), 현재 CLI `--help`와 [schemas](../video-postproduction-skills/schemas/)가 정본이다. 이 연결 계약은 별도 후반 구현이나 범용 입력 변환기가 아니다.

## 1. 프로덕션 G5와 실제 수령자

프로 총괄이 현재 [G5 구현](../video-production-skills/production/handoff.py)과 [운영 계약](../video-production-skills/docs/operations.md)을 적용한다. 실제 source/approval 파일·범위·selection revision/hash·coverage·접합 및 전체 흐름 재생/해당 오디오 청취·권리·receiver를 확인한다. 조건부 결함은 실제 수령자가 인수한 범위와 수리 책임을 유지한다.

사용자가 승인한 실제 작업 수령자를 receiver로 사용한다. 폴더 이름·슬롯·오케스트레이터 이름만 넣어 수령 근거를 만들지 않는다. G5 Handoff 생성과 포스트 intake 검증은 별도 판정이다. G5가 막히면 sources_ready 여부와 정확한 결함·다음 조치를 반환하고 handed_off로 승격하지 않는다.

## 2. 후반 입력과 원장 경계

후반 총괄이 현재 [IntakeRequest](../video-postproduction-skills/postproduction/intake_models.py)와 [실제 intake 검증](../video-postproduction-skills/postproduction/intake.py)을 읽고 작품 입력으로 요청 파일을 작성한다.
- 고정된 production Handoff, 불변 production snapshot, 실제 production model schema pin.
- `audio_path` (`native` 기본 | `separate` | `hybrid`), `clip_audio_paths` (컷별 `native`/`separate`/`silent` 및 `has_speech`), `post_deferred_cues` (`MUS` 등 포스트 믹싱 대상 큐 요약), `narration_plan` (프로덕션 Wave 2에서 생성된 `VO` 나레이션 스템의 구간·화자·백엔드; 미참조 캐릭터 보이스 나레이션은 `extract_character_voices.py`의 클론 적합성 검증 WAV 자동 결속), Wave 2 `07_takes/audio_stems/generated-audio-stems-v1.json`(`VO`/`MX`/`FX` `48kHz` 스테레오 WAV 자동 패킹), `native` 클립 내장 오디오(`extracted_from_native`로 분리 추출)와 `hybrid`/`separate` 별도 stem의 구분 명세. 포스트는 외부 AI 생성 호출 없이 `32kHz`/`44.1kHz`/`48kHz` 이기종 소스를 `48kHz` 스테레오로 정규화해 믹싱한다(DES-77).
- **무음 영상 절대 금지(DES-76):** 어떤 납품/중간 영상도 오디오 트랙 부재(`NSV01`) 또는 실질 무음(`<= -55.0 dBFS`, `NSV02`) 상태로 추출하지 않으며 `python3 scripts/non_silent_video_gate.py check-video <MASTER_MP4>`로 검증한다.
- 편집 brief, 출력/branch/자막/음향/납품 profile, 유효한 편집 authority와 source 승인. scaffold 초안(`status: draft_unapproved`) brief/profile은 경고로 가시화되고, draft edit-authority는 수령 근거가 아니며 intake가 거부한다.
- `upscale_plan`: 클립별 업스케일 대상·src/target(캔버스 기준)·method(`lanczos` 단순 확대/`ai_remote` 승인 필요·깜빡임 가능)·`resolution_exception`, 해상도 미상 클립 목록과 경고. 콘솔 출력만으로 인계하지 않는다.
- full original 요구 분모, 정확한 source/take/range/revision/hash, 필수 upstream 자산·별도 stem·권리 근거.
- 실제 receiver, 조건부 결함의 인수·해소 계약, 요청한 master-only/editable 및 필수 variant/native/font 범위.

단독 Handoff나 임의 MP4 목록만으로 수령을 통과시키지 않는다. 현재 초기 경로가 지원하지 않는 exterior handle/retime/format/세로 reframe 등을 지원으로 꾸미지 않는다. 예제 fixture의 승인·소스·QA를 작품 데이터로 복사하지 않는다.

**세로 납품(`vertical_mode`).** 인계에 `letterbox_16x9`가 있으면 후반 총괄은 `shorts_vertical`(`scale + pad`, 크롭 없음) 납품 프로파일과 `caption-direction`의 `source_aspect=16:9` 리퍼포즈 경로(상단 훅 바, 하단 자막 영역 62px 이상)를 기본 후보로 검토한다. `native_9x16`이면 자막은 `source_aspect=9:16`, `dual`이면 16:9 본편과 9:16 피더를 독립 연출한다. 선택 도구: 납품 프로파일은 `finish_ops.delivery_profile_ids(vertical_mode, platform)`(letterbox/native → `shorts_vertical`·`reels_vertical`·`tiktok_vertical`, dual → `youtube_1080p`+세로), 자막 키트는 `compose_kit.py --vertical-mode <값>`(내부적으로 `source_aspect`로 변환, `--source-aspect`와 충돌하면 오류), 쇼츠 썸네일 QA는 `scripts/thumb_benchmark.py qa --delivery-aspect <r9_16|r16_9>`다. 이는 프로파일 선택 규칙이며 임의 9:16 재구도(크롭) 지원을 뜻하지 않는다. 재구도는 picture 단계 승인 사항이고 레터박스 결과도 실제 시청 QA 대상이다.

프리는 ledger.json, 프로는 별도 production-ledger.json을 유지한다. 포스트는 기존 프로젝트 JSON의 postproduction namespace만 후반 총괄이 단일 writer로 commit하며 production/foreign 필드를 보존한다. 실제 프로젝트 상태 위치는 기존 작품 링크에서 확인한다. intake용 snapshot은 mutable 상태 파일과 분리된 불변 핀으로 준비하고, 프로젝트와 snapshot 경계는 실제 intake 검증을 따른다. 같은 내용을 담은 병렬 상태 원장을 새로 만들지 않는다. 프리 writer를 프로/포스트 정본에 적용하지 않는다.

## 3. 실행과 다음 단계

포스트 디렉터리를 기준으로 `python3 scripts/postproduction.py --help`와 해당 명령의 도움말을 먼저 확인한다.
1. `inspect-env`: 기존 시스템·동일 프로그램을 점검하고 충분하면 재사용한다. unknown은 미설치 판정이 아니다. 새 프로그램/font/plugin/model/dependency 설치는 정확한 계획에 대한 실제 사용자 명시 동의 후에만 수행한다.
2. `intake PROJECT.json --request REQUEST.json` → `validate PROJECT.json`: 현재 입력·승인·범위·전체 요구를 실제 검증한다. 재수령은 실제 IntakeRevision으로 과거 상태를 보존한다.
3. `plan`: 명시한 EditProposal을 검사하고 승인 범위에서만 commit한다. 분야 지침은 포스트 entry가 연결한 파일을 읽고 변경안·관측을 후반 총괄에게 반환한다.
4. `prepare` → `run` → `observe`: 명시 WorkOrder, 실제 지원 Craft, 실제 job/native readback/full decode/출력 핀을 대조한다. 예약·성공 메모·렌더 파일 존재와 현재 materialization/QA/채택을 구분한다.
5. `review`: (최종 QA 점검 항목에 포함) `python3 scripts/flash_safety_check.py --video <최종 MP4> --json`으로 광과민 점멸 후보를 측정해 구간·초당 횟수·면적을 보고한다. 기준값이 `unverified`인 동안은 경고이며 통과·불통과 판정이 아니다([DES-74](../video-preproduction-skills/docs/design/74-flash-safety-and-early-risk-register.md)). 정확한 최종 파일에 대한 PG-E/PG0–PG6, 전구간 시청·청취, coverage·조건부 결함·권리·`CueSheet`(BGM/OST 라이선스·Content ID·크레딧·`timeline_digest`)·믹싱·어트리뷰션·현재 계보를 검증한다.
6. `deliver`: current QA·receiver·권리·`CueSheet`·어트리뷰션·필수 main/variant/mix/stem/native/font와 bundle hashes를 다시 확인하고 로컬 no-clobber 납품을 수행한다. 외부 업로드·게시를 포함하지 않는다.

기존 유효한 승인은 재사용하고 통상 단계 전환을 다시 묻지 않는다. 실제 도구 부재/미지원·누락 입력·필수 승인·현재 QA 실패에서만 해당 조치를 요청한다. unknown/live/이미 완료한 job은 process/files/journal 대조 없이 재실행하지 않는다.

## 4. 반환과 완료

현재 프로젝트/branch/revision, 실제 명령·job·source→native→output 계보·핀, G5와 intake, 분야/coverage/fix/render/QA/delivery별 진행, 열린 조치·소유자·정확한 재개점을 기존 작품 상태에 반환한다.

`technical_fixture`는 synthetic 기술·보고된 의미 계약 시험이며 실제 작품의 인간 시청/청취가 아니다. `reported_not_authenticated`도 보고서의 scope/hash 대조이지 발급자 진위 인증이 아니다. metadata/contact sheet·옛 QA를 현재 최종본의 전구간 검수로 바꾸지 않는다.

필수 납품물·현재 QA·`CueSheet`/권리/믹싱/어트리뷰션·로컬 bundle까지 충족될 때만 오케스트레이터가 master_delivered로 판정한다. 누락되면 요청 목표=final master를 유지하고 실제 sources_ready/G5/intake/PG/delivery 중 막힌 위치를 보고한다. 임의 FFmpeg/legacy P7로 포스트 계약을 우회하지 않는다.

## 5. 스틸 전용 영상(`still-only`) 및 선택형 웹툰 쇼츠 연결 경계

“영상 생성 모델 없이 승인 스틸+오디오로 로컬 MP4 조립” 경로에서는 `video-production`의 영상 생성·테이크 단계와 G5 take handoff를 건너뛰고 [스틸 조립 계약](../video-postproduction-skills/references/still-only-assembly.md)에 따라 [video-postproduction-skills/SKILL.md](../video-postproduction-skills/SKILL.md)로 연결한다.

- **입력·비위조 경계:** 가짜 production `Handoff`나 가짜 source video `SourceCaps`를 만들어 `IntakeRequest`를 속이지 않는다. 대신 승인 스틸 목록(순서·파일·해시; 미관찰 스틸은 `proposed—not inspected`로 제외), 승인 오디오(내레이션/대사/BGM/SFX 실측 길이·권리), 큐 표, 전달 프로필, 실제 `receiver`를 수령한다. 기획·읽기 전용 요청이면 큐 표까지만 반환한다.
- **조립·QA·납품:** 기존 설치 점검·명시 동의 후 신규 설치·no-clobber 로컬 출력·외부 업로드/게시 금지 경계는 [실행 계약](../video-postproduction-skills/references/execution-contract.md)을 그대로 따른다. 기존 FFmpeg 또는 지원되는 로컬 Craft(FilmCraft/EffectCraft/SoundCraft)로 로컬 MP4를 조립한 뒤 실제 디코드·전구간 시청/청취·스틸 순서·크롭 가독성·사실 경계 QA를 수행한다(인코드/probe 성공 ≠ 내용·가독성 QA 통과).
- **선택형 웹툰 쇼츠 프로필(`webtoon-shorts`):** 이미 그려진 9:16 정지 웹툰·커뮤니티 사연 쇼츠에만 선택적으로 적용하며, 자동 업로드·재생목록·Drive/Sheets 미러링(게시 금지) 및 승인 없는 외부 생성(고정 WAV 재합성·미승인 TTS/이미지/LLM 호출 금지)을 허용하지 않는다.

## `cue-placement.json`

`SND` 큐가 최종 믹스에 들어갔는지 대조하는 입력이다(`audio_cue_coverage.py`). 후반 담당이 믹스를 만들 때 함께 쓴다. 경로는 이 파일이 있는 디렉터리 기준 상대경로.

```json
{
  "SFX-01": {"placed_at": [1.4, 3.3], "stems": [{"path": "stems/wire.wav", "at": 1.5}]},
  "SFX-04": {"placed_at": [[8.6, 9.5], [13.2, 14.1]], "stems": [{"path": "stems/cloth.wav", "at": 8.6}, {"path": "stems/cloth2.wav", "at": 13.2}]},
  "AMB-01": {"placed_at": [0.0, 15.0], "stems": [{"path": "stems/bed.wav", "at": 0.0}]},
  "SFX-02": {"absent_reason": "의도된 무음: 감독 판정 RUL-05"},
  "SFX-03": {"placed_at": [3.0, 5.0], "stems": [{"path": "stems/heart.wav", "at": 3.0}], "detection_waiver": "버스 압축으로 상관이 낮음, 청취 확인"}
}
```

- 필수(`SND`에서 `필수`) `AMB`·`SFX`·`VOC` 큐는 `placed_at`(믹스 시각, 초) 또는 비어 있지 않은 `absent_reason` 중 하나가 있어야 한다.
- `stems`는 믹스에 넣은 실제 스템 파일과 시작 시각이다. 있으면 믹스 안 존재를 상관 검출(z-score)로 확인하고, 없으면 구간이 무음이 아닌지만 보며 `unverified`로 남는다.
- `placed_at` 구간마다 그 구간 안(±0.5초)에 시작하는 스템이 하나는 있어야 검증된다. 구간 밖의 스템은 `CC4`, 스템 없는 구간은 `unverified`다. `detection_waiver`(비어 있지 않은 문장)는 검출 실패 `CC6`을 사람의 판정으로 미검증으로 내리는 장치이며 보고서에 그대로 남는다. 순음·매우 낮은 베드 스템은 상관이 낮아 오탐이 날 수 있다.
- 검사는 청취를 대신하지 않는다. `VOC`의 대사 내용은 별도 ASR로 확인한다.
- 임계값과 한계: [설계](../docs/superpowers/specs/2026-12-06-native-audio-continuity-cue-coverage-design.md).
