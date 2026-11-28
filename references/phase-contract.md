# 단계·인계 계약

## 정본과 소유권

이 문서 경로는 video-skills 루트 기준이다.
- 프리: video-preproduction-skills/production-director/SKILL.md.
- 프로: video-production-skills/production-supervisor/SKILL.md와 video-production-skills/docs/operations.md.
- 기존 장비 정본: 이 루트의 형제 ../contents-production-skills/. 각 하위 패키지 README의 옛 ../contents-production-skills는 이관 전 경로다.
- public entry와 프리/프로/포스트 패키지 디렉터리를 공용·agent 경로에서 동일 정본으로 참조한다. 부서의 자동 호출 금지 플래그는 보존하며 배정된 파일을 명시적으로 읽는다. 포스트의 실제 진입점은 video-postproduction-skills/SKILL.md이며 실행·지원·수령·QA는 해당 패키지의 현재 계약으로 검증한다. 등록이나 파일 존재를 실제 작품 실행·납품 검증 완료로 재해석하지 않는다.

요청한 범위만 수행한다. 프롬프트만이면 실제 이미지/음성/영상 생성 없음. 이미지 포함이면 감독의 P5/QA3 실제 산출물 계약을 수행한다. 종합 인계는 영상 프롬프트와 QA4를 포함한 영상 생성 전 설계까지 감독 소유다. QA4 이후 실제 영상 생성과 테이크 검수는 총괄 소유이며 legacy P7은 포스트 대체물이 아니다.

### QA4 전 separate 오디오 선행 작업

video-preproduction-skills/docs/design/07-video-prompt-spec.md §9의 audio_path를 유지한다. native로 임의 전환하지 않는다. separate이면 오케스트레이터가 다음 한정 작업의 책임자다: sound-designer의 실제 APR → 필요한 음성/음악/SFX 실행자에 승인된 콜시트 배정 → 실제 파일·발화 실측·청취 근거 수령 → assistant-director에게 실측 시간 보정 배정 → 인덱스/의존 핀 갱신과 timeline 재검사 → video-prompt-engineer의 VPR → QA4. 실제 도구·전송·비용 승인이 없으면 해당 선행 작업에서 차단한다.

이 음성 생성은 프리 설계에 필요한 prerequisite이며 전체 영상 배치 init/G0/QA4 통과를 꾸미지 않는다. 실제 출력·job/attempt·승인·실측 근거는 기존 작품 이력/프리 원장에 기록하고 이후 프로 projection에 자산·핀·음성 coverage로 인계한다. 감독은 프리 설계 소유권을 유지하고 장비 결과가 돌아온 뒤 보정된 설계부터 재개한다. 별도 포스트 구현이나 legacy P7을 호출하지 않는다. 텍스트 전용 요청에서는 추정/미실측임을 표시하고 실제 음성을 생성하지 않는다.

## 프리 사운드 소스 확보 → 인계

실제 스톡 사운드가 필요한 요청은 video-preproduction-skills/sound-designer/SKILL.md와 해당 references/stock-audio-sourcing.md에 따라 CSV의 관련 사이트를 실제 순회·검색하고 후보 청취·개별 권리 확인·필요 파일 확보까지 프리에서 수행한다. 사이트 목록을 소스 납품으로 대체하지 않는다. 설계 완료와 소스 확보 완료를 구분하고 미확인 권리/청취/필수 파일은 partial/blocked로 남긴다. 확보된 AMB/SFX/MUS는 [프리 사운드 통합 정본](../video-preproduction-skills/docs/design/11-sound-sourcing-integration.md)의 단계/등록 계약에 따라 파일·해시·기술 정보, 큐별 사용 구간/용도, 검색·소스 원장, 권리 증빙·크레딧·수령자 전달 조건을 함께 핀한다. generation_input만 해당 생성 요청의 실제 입력이며 post_only를 일괄 업로드하지 않는다. 감독이 기존 writer 계약에 맞춰 등록하고 아래 projection의 audio_cues/asset closure와 포스트 인계에 보존한다. 포스트 패키지 구현은 이 변경의 대상이 아니다.

## 프리 → 프로: agent-authored projection

프로덕션은 artifact ledger/CSV를 직접 받는 범용 변환기가 아니다. 다음 절차로 **실제 작품 입력에서** 지원되는 Project JSON을 작성한다. 추출이 불명확하면 원본을 확인/교정하고 미매핑을 G0 blocker로 남긴다. 예제 fixture를 작품 데이터로 복사하지 않는다.

1. 프리 패키지의 production-ledger/SKILL.md와 scripts/index_lint.py --help, scripts/timeline_check.py --help를 읽는다. 원래 프로젝트 ledger.json, 04_board/index-header.json, index.csv, 정본 각본·아티팩트·QA 보고에서 현재 버전/상태를 검사한다. 프로젝트 단계에 맞는 index_lint와 timeline 및 QA4 검사를 실행해 실제 결과를 보존한다. 성공 판정/승인은 파일 존재로 만들지 않는다.
2. 프로 패키지 video-production-skills/production/upstream.py의 Project/Shot/Panel/Asset/Artifact/Character/CoverageEnvelope 모델과 video-production-skills/production/models.py를 읽는다. 각 CSV cut을 동일 ID의 shots[].id로 옮긴다. 각 패널은 실제 보드 ID, shot_id, beat_ids를 보존한다. segments의 로컬 b1은 컷별 소속을 유지하며 전역 ID를 새로 발명하지 않는다. 단일 컷 dialogue의 각 ID는 speech[].id로, 실제 사운드 cue는 audio_cue_ids로 옮긴다. 자막/cue의 시간·소속도 포함한다. 구조가 다르면 열 이름을 추측하지 말고 header/인덱스 계약에서 확인한다.
   **L/J-cut 중복 대사:** 같은 canonical dialogue ID가 여러 컷에 나타나면 Project의 speech:<id> 전역 중복 제약으로 직접 derive하지 않는다. 대신 지원되는 CoverageEnvelope 원본을 작성한다. 일반 shot/panel/beat/cue 의무와 전체 asset_uses closure는 모두 유지하고, 대사만 각 교차 컷별 고유 requirement 키 speech:<cut>:<dialogue>로 표현한다. 이는 coverage 키의 스코프이지 원본 대사 ID 변경이 아니다. 각 Requirement.shot/panels는 해당 컷, locator는 원본 CSV 행·대사 ID·L/J-cut 및 정확한 시간 구간을 가리킨다. canonical D001·교차 컷·실측 오디오/구간은 source_map 사이드카에도 보존하고 모든 교차 구간을 원본 timeline과 대조한다. 한 컷의 발화를 지워 중복을 숨기지 않는다. 이 envelope 원본도 불변으로 핀하고 export_coverage를 거쳐 origin 대조를 유지한다. 실제 mapping/closure 대조가 미완이면 G0 차단이다.
3. 컷/패널/대사/비트/cue마다 원본 상대 경로, 행 또는 anchor, artifact ID@vN와 해시를 projection의 source_map 메타데이터에 기록한다. 원본 CSV·header·각본·원장 스냅샷의 해시도 기록한다. 요구사항 분모를 clip 목록에서 역산하지 않는다. 미매핑/누락/중복을 원본과 대조해 해소한다.
4. mandatory 자산 closure를 완전히 포함한다: 컷 자산, 인물 identity와 SSOT, panel 이미지/시트/asset_version_refs, active LOOK, voice/spatial, cue/caption, artifact dependencies/asset_ids/required_asset_versions, source/master lineage. 실제 current 등록에서 id/version/path/sha256를 읽고 파일 바이트를 검증한다. legacy 원장의 consumes는 artifact dependencies로 유지한다. 누락된 identity 등의 새 역할 매핑은 실제 문서를 확인해야 하며 임의로 empty 처리하지 않는다. Asset status는 미디어 확인 근거에 따라 available/verified이며 legacy current를 검수 증거 없이 verified로 승격하지 않는다.
5. 원본과 대조·검수한 Project 또는 CoverageEnvelope projection을 작품 루트 내부의 새 불변 파일(예: production-input-v1.json)로 저장한다. 원본 ID·version·path·sha256는 보존한다. provenance/source_map은 별도 불변 사이드카로 저장하고 그 해시도 인계한다(CoverageEnvelope는 extra=forbid). Project의 extra=ignore로 무시되는 메타데이터 역시 별도 대조한다. source_map은 자동으로 검증되는 권리/창작 승인 증거가 아니다.
6. 프로 패키지의 실제 derive_coverage/derive_asset_uses로 projection을 읽고 export_coverage로 coverage envelope를 내보낸다. CLI를 쓸 때는 먼저 python3 scripts/production.py --help 및 coverage --help를 확인한다. origin.path는 작품 루트 기준 실제 상대 경로여야 한다(export가 basename만 쓸 수 있으므로 origin을 정확히 확인한다). origin과 envelope는 mutable ledger와 별개이며 둘 다 핀을 유지한다.
7. 모든 coverage와 mandatory 자산 핀을 clip.requirements와 assets/dependencies에 빠짐없이 결속한다. dependencies는 로컬 계보이고 외부 전송 승인이 아니다. 총괄의 실제 validate/ready와 기존 verify_scope를 적용한다. G0 통과 전 실제 reserve/submit로 넘어가지 않는다.

이 절차는 에이전트가 수행하는 변환·대조 계약이다. 일반 CSV 자동 변환기, QA4 통과 인증기 또는 공급자 연결 구현을 제공한다고 주장하지 않는다. qa/boundary-check.py는 합성 pre ledger/board → production projection 계약만 실행한다.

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
| source-only equipment | higgsfield-*, blender-previsualization, open-3d-production, suno-music | 구형 스킬 활성 등록은 전부 해제. 필요할 때 canonical legacy root의 <name>/SKILL.md를 명시적으로 읽고 현재 도구·승인으로 실행. 콜시트에 coordinator=video-skills, phase owner, no callback 전달 |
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

video-production-skills/docs/operations.md와 video-production-skills/production/handoff.py의 G5를 그대로 적용한다. 수령자·권리 근거·현재 selection/구간·접합·전체 흐름 재생이 없으면 sources_ready일 수 있어도 handoff 완료는 아니다. 실제 승인된 편집 수령자의 근거로 G5를 진행하고, 포스트 총괄은 별도 IntakeRequest로 현재 입력을 수령·검증한다. 슬롯 이름이나 오케스트레이터 자신을 가짜 post receiver로 입력하지 않는다. 요청 범위에 후반/최종 영상이 있으면 [포스트 연결 계약](postproduction-slot.md)에 따라 실제 entry → intake/validate → 편집·현재 QA·로컬 납품으로 진행한다. 필수 입력·승인·지원·검수가 부족하면 정확한 단계 차단과 재개점을 남기고 final 목표를 유지한다.
