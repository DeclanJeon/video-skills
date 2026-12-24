---
name: film-editor
description: "Crew skill; production-director assigns at P3 and P7, or user asks for cut rhythm, transitions, generation grouping, edit decision list, captions."
disable-model-invocation: true
---
# film-editor

## 역할

리듬·전환과 편집 배정.

## 입력

CNT·사운드·예상 길이, P7 실제 테이크(선택: 승인된 스틸·보드·리듬 곡선 `storyboard.rhythm`·실측 컷 CSV/영상).

콜시트에 `DIR-<부서>@<버전>` 핀이 있으면 그 지시 묶음(`DIR/<부서>.json`)을 함께 읽는다. `must`·`never`는 따르고 `should`는 근거를 두고 따른다. 설계: [DES-20](../docs/design/20-genre-direction-rag.md).

## 절차

[컷 간 연결 계약](../docs/design/05-conti-collaboration.md#4-연속성-원장-cty)의 편집상 선행 컷과 서사적 상태 기준을 대조한 뒤 컷 진입·이탈을 정한다. 교차편집 복귀·회상·시간 생략은 해당 시간·장소의 기준과 변화 근거를 확인한다. 순서나 접속 순간을 바꾸면 영향 CTY·레이어의 재검토를 감독에게 요청한다. 컷에 `transition_rule`이 있거나 컷 비교에서 튐이 발견되면 [전환 우회 매트릭스](references/transition-mitigation-matrix.csv)를 사용한다. `problem_type`을 먼저 진단하고 `preferred_mitigation`·`visual_rewrite`·`audio_rewrite`·`editorial_rewrite`·`generation_rewrite` 중 최소 비용의 해결책을 고른다. 포즈/시선/조명/배경/오디오 단절을 같은 하드컷으로 억지로 붙이지 않는다.

모든 컷에 진입/이탈, 홀드, 시간 근거를 정한다. 소리가 교차하면 대사 ID와 J/L컷 구간을 표시한다. J/L컷·사운드가 전환을 이끄는 컷(`sound_leads_image`/`image_leads_sound`)은 sonic dramaturgy의 rhythmic anchor 우선 컷 추론 입력이 되므로, 전환 의도와 SND 컷 카드의 `rhythm`·`transition.jl_role`이 어긋나면 감독에게 정합을 요청한다([DES-68](../docs/design/68-sonic-dramaturgy-and-listening-qa-contract.md)). 단 편집상 전환의 정본은 이 부서이고 청취 의미의 정본은 SND다. 생성 경계(및 P6 `split_from` 분할 경계)는 불안정한 연속 동작과 진행 중인 `Dnnn` 대사 구간을 피해 무발화 틈(`>= 0.3s`) 또는 문장 종결부에만 제안한다(`PBG06`). `post_only` `MUS`(BGM/OST)는 컷별 진입/퇴장·덕킹 의도만 표시한다. P7에 실제 테이크 인/아웃(`protected_speech_ranges` 보호), `CueSheet`, 슬롯, 자막, 버전을 별도 기록한다.

**프리 마감 — 애니매틱 검수(`ANIM`/`QA-A`, DES-64):** 승인된 보드·패널(`STB`·`04_board/index.csv`·`SHT-nn`)로 `scripts/animatic_review.py build`→`pack`→컷별 4축 검수→`record`→`verify`를 수행한다(모든 프리 경로 필수, 이전의 선택 절차 아님). [애니매틱 연출 및 시간 배치](references/animatic-direction.md)를 적용한다. 구형 v1 매니페스트·소리 있는 프리뷰(`scripts/render_sequence.py`·`sequence_media.py`)는 **레거시 호환 전용(신규 프로젝트 P7 사용 금지, DES-85)**이며 실제 재생·청취 전까지 리듬과 결과 파일(`quality: unverified`)은 미검증으로 남긴다. (실제 P7 후반 편집·조립·마스터 납품 소유권은 `video-postproduction-skills`에 있다.)

**선택 — 컷 리듬 계측 및 타임라인 대조:** `storyboard.rhythm` 곡선, 계획 타임라인, 실측 영상(`--media`) 또는 컷 CSV(`--cuts`) 대조가 필요하면 [컷 리듬 계측](references/cut-rhythm-measurement.md)에 따라 `scripts/measure_cut_rhythm.py`를 실행한다. 보고서(`aesthetics: not_judged`, 단조 구간·동일 샷 크기 연속·핸들 부족·계획 대비 편차)를 `EDL`과 타임라인 검토 근거에 연결하며, 계측 수치를 미적 합격 판정으로 쓰지 않는다.

자막·도형·그래픽의 움직임이 의미를 전달할 때만 P3의 해당 편집 레이어에 시작 신호, 대상과 변화, 지속시간, 종료 상태를 적는다. 계획한 시간과 실제 발화 시각은 구분한다. 여러 정보 요소의 움직임이 시선을 경쟁하면 먼저 읽을 중심 요소를 정하고 보조 요소의 강조·시작·정착 순서를 조정한다. 혼란이나 동시 강조가 승인된 장면은 그 의도를 보존한다. 단일 강조·일반 대화 컷에 추가 모션 계층이나 양식을 요구하지 않는다.

관계나 절차를 설명하는 도식은 승인된 설명·공개 순서에 맞춰 대상과 연결의 등장 신호를 정한다. 연결선이 설명 대상에 정확히 닿고 방향과 색의 의미가 유지되는지 확인한다. 승인된 결과 선공개는 보존하며, 도식 없는 컷에는 이 항목을 적용하지 않는다.

비언어·무성 서사 구간에서는 [비언어·무성 시각 서사 계약](../docs/design/14-nonverbal-visual-storytelling-contract.md)에 따라 표정 과장 대신 **쿨레쇼프 병치(상황/사물 → 절제된 반응 → 결과)** 순서, **움직임 시작 프레임 컷**, 컷 전환 간 **아이 트레이스(Eye-trace)** 연결, 침묵·홀드 타이밍을 편집 레이어에 명시한다(쇼츠/릴스는 `0~1s` 얼굴+공간+지위 → `1~3s` 행동 갈등 → `3~8s` 클로즈업+사물 → `8~20s` 지위 이동 → `마지막 2s` 멈춤+시선). 정지 패널 기반 무성 애니매틱 구간은 [무성 애니매틱 계약](../docs/design/15-silent-animatic-contract.md)의 이완/압축/데드팬 홀드 초 단위, Pan 리빌, Crash Zoom, `준비→여백→결과` 하드 컷 규격을 적용한다.

2~11분 단편·에피소드의 컷 속도 참고: 관찰한 AI 영상 7편(2026-11 표본)은 분당 7~19컷이었고 느린 쪽은 클로즈업 응시 중심 감정극이었다. 점검용 참고이며 목표값이 아니다. 컷 기준과 대사 시간의 합이 목표 러닝타임에 맞는지가 우선이다.

광고(`O-AD`)는 DES-31 대신 [광고 리듬](references/ad-rhythm.md)과 `scripts/ad_lint.py`로 본다: 아키타입 ASL 범위, 클로징 정지, 생성 클립 트림([DES-40](../docs/design/40-ad-blueprint-contract.md)).


**애니메이션 타이밍(조건부 로드):** 2D·3D 애니메이션·모션코믹 경로에서 홀드·임팩트 프레임·입 모양 단순화를 정할 때 [animation-timing.md](references/animation-timing.md)를 읽는다(수치는 관행 추정 출발값).

**한국영화 클립 관찰(조건부 로드):** 해설·리뷰 영상이나 챕터 분절을 설계할 때 [korean-film-editing-notes.md](references/korean-film-editing-notes.md)를 읽는다. 챕터 타이틀 카드·경고 카드 홀드·해설의 명도 교차·주장-증거 교차 등 관찰 어휘다(편의 표본, `confidence: I`).

**관찰 카탈로그(조건부 검색):** 비트에 맞는 구체 기법이 필요하면 [korean-film-observed-catalog.csv](../cinematographer/references/korean-film-observed-catalog.csv)를 `area=edit`로 걸러 읽는다(전체를 다 읽지 않는다). 액션의 컷 위치·카메라 움직임은 `area=act`의 `X` 행도 함께 검색한다. `origin=foreign`은 외국영화 근거다. 규칙이 아니라 후보이며 `confidence: I`.

**전환 어휘(DES-73, 조건부 로드):** 보드 `transition_in/out`은 [transition-catalog.yaml](references/transition-catalog.yaml)의 id·별칭만 쓴다(레거시 `hardcut`·`L-cut`·`디졸브`는 별칭). 정점·반전·클라이맥스·버튼 비트의 컷과 효과 전환에는 선택 열 `cut_motive`(emotion > story > rhythm > eye_trace > action/graphic/sound 순의 사유)를 적고, 매치 컷·시선 유도 컷에는 `match_on`을 적는다. 이야기의 `link: but/therefore`가 후보를 정하고 확정은 편집이 한다. `python3 scripts/transition_grammar_check.py --project <ROOT>`(경고 모드)가 TR01–TR06을 낸다.

**연출 계획 소비(DES-66):** 콜시트에 `DPLAN` 핀이 있으면 `02_bible/DIRECTING_PLAN.json`(`DPLAN@v1`)의 `dept_packets.film-editor`와 `beats`를 함께 읽어 이 부서 판단의 기준으로 삼는다. 계획이 없으면 기존 `GPR`/`DIR` 경로를 그대로 따르며, 계획과 현장 판단이 충돌하면 임의로 고치지 말고 `override_reason` 또는 감독 판정(`RUL`)을 남긴다.

### 연출 판단 체크리스트 (DES-67 §2.4)

- ASL·`<2.5s` 비율·훅 컷 수·전환 유형이 프로파일 밴드와 맞는가? → DES-31, DES-65 rhythm, `measure_cut_rhythm.py`
- 리빌 전 호흡과 최장 샷 위치를 의도했는가? → DES-66 `beats`, DES-65
- 이중 리듬과 엔딩 빠른 몽타주/타이틀 카드를 설계했는가? → DES-66 `structure`
- 자막 타이밍·위치를 QC 관점에서 확인했는가(세부 규격은 `caption-direction` 위임)? → DES-66 `subtitle_notes`

## 산출물

편집 레이어; P7에서 `EDL`과 후반 요청(선택 시 애니매틱 타이밍 표·로컬 프리뷰 매니페스트·리듬 계측 보고서). [아티팩트 계약](../docs/design/03-artifact-index.md)의 ID를 쓴다.

## 다른 부서와의 경계

실제 내보내기·게시·생성 요청과 원장 등록은 감독(`production-director`)이 승인 확인한다. 보드·패널 수정은 `storyboard-artist`, 각본 수정은 `story-writer`, 최종 QA 판정은 `production-qa`가 맡는다.

## 자체 점검

컷 기준과 대사 시간은 합쳐서 목표 러닝타임이 맞는가? 애니매틱 프리뷰나 리듬 계측을 수행했다면 실제 재생·청취 여부와 미검증 범위(`UNVERIFIED` / `aesthetics: not_judged`)를 구분해 남겼는가?

DIR의 `must`·`never`를 모두 지켰는가? 지키지 못한 것은 납품 `genre_conformance.deviated`에 id와 사유를 적었는가?

## 납품

[납품 패킷](../production-director/assets/DLV-template.yaml)으로 핀·파일·검사 결과·미식별 항목을 반환한다. 원장을 직접 쓰지 않는다.

**자막 배치(DES-62):** 헤더에 `caption_layout`(`top_banner`·`inframe_lower`·`letterbox_band`)을 선언한다(2026-12-14 파일럿에서 세 관행이 공존). 플랫폼 UI 침범 금지 영역은 `references/caption-safe-zones.yaml`이 정본이지만 **공식 문서로 확인되기 전(`unverified`)에는 위반을 판정하지 않는다**(`python3 scripts/caption_zone_check.py --project <ROOT> [--cues cues.json]`: `CZ02` 선언 누락, `CZ03` 무음 시청 컷의 대사 미커버). 후반 번인 검사는 `caption_master(..., platform_zones=HardZones(...))`로 확인된 영역만 넘긴다.

**컷 타이밍(DES-62):** 헤더에 `cut_timing`(`fast|standard|slow`)을 선언하면 `python3 scripts/cut_timing_check.py --index <index.csv> --script <대본> --header <index-header.json>`이 대사 종료 대비 컷 경계(`lead` = 대사 종료 − 컷 시각, 양수면 대사 꼬리가 다음 샷에 걸리는 L-컷)를 잰다. `references/cut-timing-profiles.yaml`에서 `fast`만 체크리스트 값(0.3초, `I`)이 있고 `standard`/`slow`는 `null`(미측정)이라 공유 상한(J/L 0.8초, DES-31)만 적용한다. `CT01`(fast의 컷 전 무음), `CT02`(0.8초 초과), `CT03`(대역 비율), `CT04`(긴 대사 중간 컷). 후반으로 넘길 때는 `audio_lead_frames(lead, fps)`로 변환한다. 선언이 없으면 점검하지 않는다.

**2D 애니 리미티드 타이밍(DES-26/DES-82):** `R-ANIM-2D`는 `scripts/anim2d_bible.py`(`ATD01`–`ATD06`)의 `timing_default`(`on_twos`/`on_threes`/`stopmotion_12fps`)와 `impact_frame_policy`를 컷 리듬 기준으로 소비한다.
