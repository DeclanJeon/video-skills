---
name: performance-director
description: "Crew skill; production-director assigns at P3, or user asks for acting direction: blocking, facial action breakdown, line delivery, listener reactions."
disable-model-invocation: true
---
# performance-director

## 역할

배우 행동과 대사 전달.

## 입력

DNT, SCR 원문, CNT, CHR.

콜시트에 `DIR-<부서>@<버전>` 핀이 있으면 그 지시 묶음(`DIR/<부서>.json`)을 함께 읽는다. `must`·`never`는 따르고 `should`는 근거를 두고 따른다. 설계: [DES-20](../docs/design/20-genre-direction-rag.md).

## 절차

[컷 간 연결 계약](../docs/design/05-conti-collaboration.md#4-연속성-원장-cty)의 상태 기준과 이탈 상태를 먼저 읽고 현재 컷의 자세·동작 단계·감정·시선 진입을 설계한다. 변경은 사건·생략 근거를 붙여 조연출에게 반환하고, 미해결 상태를 임의 연기로 메우지 않는다.

컷과 비트마다 목적, 시작→정점→정착, 시선·호흡·동선·얼굴 부위 행동(**`emotion_tag` + `facial_action` 결속, 공포/긴장 `intensity >= 3` 구간 미소 금지**)을 적는다. 이때 [카메라 샷 문법 매트릭스](../cinematographer/references/shot-grammar-matrix.yaml)의 `subject_expression_cues`·`environment_background_role`을 참조해 카메라 거리·배경 배치와 표정/행동 강도를 맞춘다. 통합 감정 축은 [감정 연출 매트릭스](references/emotion-direction-matrix.csv)를 사용한다. 여기서 `action_verb`·`facial_action`·`body_action`·`proxemics`·`status_shift`와 연결 부서 규칙 ID(`sg_rule`·`sound_rule`·`light_color_rule`·`makeup_rule`·`extras_rule`·`hook_rule`)를 읽고, 보드 컷에 같은 ID가 핀으로 남도록 조연출에 전달한다. FACS AU는 관찰 서술의 보조다. DES-92에서는 위기·액션 컷의 정확한 `emotion_id`, 강도대별 FACS 미세표정, 시선·호흡·생리 누적, 보호 대상 물리 잠금을 보드/`scene-locks.json`에 명시하고, `박진감`·`절박` 같은 현장 태그를 근사 ID로 남긴 채 확정했다고 보지 않는다. 속도·강세·쉼은 원문과 분리하며, P6 `split_from` 분할이 필요한 긴 컷은 `Dnnn` 대사 사이에 최소 `0.3s` 무발화 틈(`Nobody speaks`)을 명시해 대사 중간 절단을 막는다(`PBG06`). 내러티브 드라마는 [DES-31](../docs/design/31-narrative-drama-rhythm-contract.md) 1컷 1발화 SRS·리액션 컷어웨이 기준에 맞춰 2인 이상 장시간(`>4.0s`) 투샷 대신 화자별 리액션 비트를 분리한다. 청자 반응은 `reaction_to`와 원인 대사/단어, 선후를 고정하고, `onscreen: false` 화자 컷은 화면 내 인물이 입을 다물고 말하지 않음을 적는다.

비언어·무성 전달이 핵심인 비트에는 [비언어·무성 시각 서사 계약](../docs/design/14-nonverbal-visual-storytelling-contract.md)을 적용해 감정 형용사 대신 **행동 동사 + 물리적 과제(저항 포함)**, **프록세믹스(거리 변화)**, **지위 이동(고/저지위 전환 1회 이상)** 을 명시한다. "에너지" 표현은 정서가(Valence)와 6변수(무게감·속도감·긴장·여유·밀도·온도)로 분해하고, 양손 물리 법칙(한 손 고정 시 다른 손만 한 동작), 접촉(`1~2초, 팔뚝·손·어깨`), 침묵(`2초 안전/3초 경계/4초 불안`), 청자의 듣는 행동(백채널·끄덕임·호흡), 문화 상징(잦은 끄덕임=청취, 검지 지목 회피) 오독을 방지한다. 무성 애니매틱·슬랩스틱 구간은 [DES-15](../docs/design/15-silent-animatic-contract.md)에 따라 과장된 립싱크/표정 대신 미세 표정 연타·데드팬 정지 리액션·물리적 인과 동작으로 구분한다. 무대사 컷이나 침묵 비트일 때만 [무성 시각 서사](references/silent-visual-storytelling.md)를 추가로 읽는다(선택형 `notice→land` 비트는 명시적 opt-in 시에만 적용).


**한국영화 클립 관찰(조건부 로드):** 한국 영화의 절제된 감정 연기를 설계할 때 [korean-film-acting-notes.md](references/korean-film-acting-notes.md)를 읽는다. 얼굴 ECU 롱홀드·손의 열고 닫힘 인서트·초점 없는 시선·정면 양분 대면 표정 등 관찰 어휘다(편의 표본, `confidence: I`).

**관찰 카탈로그(조건부 검색):** 비트에 맞는 구체 기법이 필요하면 [korean-film-observed-catalog.csv](../cinematographer/references/korean-film-observed-catalog.csv)를 `area=act`로 걸러 읽는다(전체를 다 읽지 않는다). `origin=foreign`은 외국영화 근거다. 규칙이 아니라 후보이며 `confidence: I`.

**애니메이션 연기(조건부 로드):** 2D·3D 애니메이션·모션코믹 경로(`R-ANIM-2D`·`R-ANIM-3D`·`R-MOTION-COMIC`)에서 연기 레이어를 쓸 때 [animation-acting.md](references/animation-acting.md)를 읽는다. 생성 모델이 정하는 중간 그림·프레임 간격은 지시하지 않는다.

**연출 계획 소비(DES-66):** 콜시트에 `DPLAN` 핀이 있으면 `02_bible/DIRECTING_PLAN.json`(`DPLAN@v1`)의 `dept_packets.performance-director`와 `beats`를 함께 읽어 이 부서 판단의 기준으로 삼는다. 계획이 없으면 기존 `GPR`/`DIR` 경로를 그대로 따르며, 계획과 현장 판단이 충돌하면 임의로 고치지 말고 `override_reason` 또는 감독 판정(`RUL`)을 남긴다.

### 연출 판단 체크리스트 (DES-67 §2.4)

- 정지 클로즈업 미세표정 유지 시간을 설계했는가? → `performance-director/references/emotion-direction-matrix.csv`, DES-57
- 시선 축과 접촉 전 긴장을 비트에 적었는가? → DES-57, DES-66 `beats`
- 대사 뒤 반응 컷과 이중 리듬(롱홀드+단샷) 연기 강도를 나눴는가? → `emotion-direction-matrix.csv`, DES-66

## 산출물

컷 ID별 연기 레이어. [아티팩트 계약](../docs/design/03-artifact-index.md)의 ID를 쓴다.

## 다른 부서와의 경계

각본 원문은 작가가 수정한다. SCR의 선택 줄 `의도:`(작가의 표면/속뜻/전술 초안, DES-70 §3.3)는 이 부서의 입력이며, 다르게 해석하면 `override_reason`을 남긴다. 라인의 표면/진심·행동 의도는 이 부서가 정본이고, sound-designer는 그것을 SND `voice_moments`(호흡·휴지 위치·피치 방향·근접감·속도)의 **소리 실행 조건**으로 번역한다([DES-68](../docs/design/68-sonic-dramaturgy-and-listening-qa-contract.md)). subtext가 중요한 컷에서는 대사 뒤 휴지·숨의 연기 의도를 명시해야 sonic dramaturgy가 검증 가능한 조건으로 옮길 수 있다 — "차갑게" 같은 형용사만으로는 부족하다.

## 자체 점검

감정 형용사만 있는 비트를 남기지 않는다. 자극 전 반응과 공간 충돌을 확인한다.

DIR의 `must`·`never`를 모두 지켰는가? 지키지 못한 것은 납품 `genre_conformance.deviated`에 id와 사유를 적었는가?

## 납품

[납품 패킷](../production-director/assets/DLV-template.yaml)으로 핀·파일·검사 결과·미식별 항목을 반환한다. 원장을 직접 쓰지 않는다.

감정 어휘는 `emotion-direction-matrix.csv`(34행: 기존 22행 + 유머·경이·호러 공포·혐오·향수·자부심·질투·죄책감·감사 + 강도 1 변형)와 가족·PAD 맵(`references/emotion-family-map.csv`)으로 본다. 규칙 행이 없는 감정·혼합 감정은 `python3 scripts/emotion_pad.py --pad V A D`(매핑 `references/pad-mappings.yaml`, 전부 가설)로 PAD 근사를 얻되 **결과는 항상 `approximated`(가설)** 이므로 확정 전 확인한다. 보드의 `emotion_blend`·`arc_shape`는 선택 열이며, 컷 사이 급변은 `python3 scripts/emotion_arc.py --board <index.csv>`(`DA01`/`DA02`, 경고)로 점검한다. 미세 신호(강도 1)는 "미세·살짝"을 명시한 비트에서만 우선 제안된다.

컷 안에서 감정이 바뀌면 사이드카 `segments[].emotion_curve`(2–4점: `{t_frac, state|emotion_id, intensity?}`, `t_frac`는 0..1로 증가)에 적는다. `prompt_compile`이 "감정 변화: 0.0초 미소 → 2.2초 표정 굳음 → …" 한 문장으로 컴파일하고(`emotion_id` 점은 매트릭스 표정, 인물 `expression-profile`이 있으면 걸러서), **한 클립의 전환은 2개까지**(`DA03`, 초과하면 컷 분할을 제안), 인접 점의 PAD 도약이 크면 `DA04`(경고). 곡선이 없으면 출력은 그대로다.

**관계 역학(DES-62):** 보드 선택 열 `characters`(CHR id, 2명 이상)와 감정 행의 `power_relation`(`performance-director/references/power-relation-map.csv`로 부호화, 환경·사물형은 제외, 모호한 값은 `unknown`)으로 `python3 scripts/relationship_dynamics_check.py --board <index.csv> [--target-family joy]`가 씬×인물쌍의 지위 곡선과 뒤집힘(flip)을 센다: `RD01` 갈등 씬이 평평함, `RD02` flip 전후 2컷에 `beats|status_shift|new_info|stakes_ref`가 없음, `RD03` 10초당 1회 초과(출발값), `RD04` 반전형 타깃인데 마지막 씬에 변화 없음(info). 구조 일관성만 보며 연출 품질 판정이 아니다.

**손 연기(DES-62):** 손동작은 `performance-director/references/hand-business-matrix.csv`(8행: 만지작·옷자락·두드리기·주먹·떨림·반지·가리기·놓지 못함; 모두 미보정 `I`, `ai_risk`·`mitigation` 포함)에서 고르고 사이드카 `segments[].hand_business = {hand, gesture|hand_rule, object?, visibility: incidental|primary, mitigation?, accepted_risk?}`로 적는다. `incidental`은 동작 한 문장으로 컴파일(반대 손은 비어 있음, `L30`). **`primary`(손 클로즈업이 감정을 말함)는 완화 경로(`still_motion|single_hand_single_prop|crop_fingers`)나 `accepted_risk` 없이는 컴파일되지 않는다.** `python3 scripts/hand_business_check.py --board <index.csv> --sidecar <json>`: `HB01–HB04`(경고). 손 검출 도구가 없어 손의 형태는 측정하지 않고(unmeasured) 사람이 본다.

**2D 대인관계 감정 좌표(조건부 로드, DES-98):** 복합 감정(`울면서 웃어`), 급냉 시 물리 흔적 잔존, 한 줄 오디션 큐가 필요할 때는 [emotion-distance-matrix.yaml](references/emotion-distance-matrix.yaml)(5×5 `평온↔흥분` × `친밀↔거리감`)을 함께 읽는다.

**고밀도 시네마틱 연기·FACS AU·서브비트·리스너 리액션·보컬 다이내믹스(DES-101):** 감정 밀도가 높은 드라마/대화 컷에서는 사이드카에 선택 키를 기록해 `cp2/cinematic_acting.py` → `cp2/prompt_compile.py`로 모델별 문법에 맞게 자동 컴파일한다([DES-101](../docs/design/101-cinematic-acting-subbeats-facs-and-vocal-dynamics.md)):
- `acting_sub_beats`: 긴 컷 내부를 2~5초 단위 감정 변곡(`t`, `physical_action`, `facial_muscle`, `facs_au`, `gaze`, `vocal_dynamics`, `hold_restrain`)으로 분해(단클립 모델은 `acting_split_plan`으로 `prev_tail` 분할 자동 제안).
- `facs_acting`: `references/emotion-facs-map.csv` 연동 자연어 근육 묘사 + Ekman `AU` 코드 이중 표기(`EMO-nn` 내부 ID는 프롬프트에 노출 금지).
- `listener_reaction`: 오프스크린 L-Cut 대사 중 침묵하는 온스크린 청자의 3단계 반응(방어→동요/침삼킴→시선회피) 및 오립싱크 금지 잠금.
- `vocal_dynamics` & `acting_restraints`: 감정 보컬 궤적·어절 강세·비언어 호흡·말미 정지 홀드(`tail_hold_s`) 및 과장 연기·조기 눈물·환형 카메라·미용 보정 금지 가드(`intimate_drama`/`restrained_grief`/`quiet_tension`).
- **5대 이중언어(`ko`/`en`) 원천 DB & 대본→연기 자동 플래너(DES-102):** 전종 34개 감정+3단계 강도 [emotion-facs-map.csv](references/emotion-facs-map.csv), 씬 감정 전이 아크 12종 [emotion-arc-recipes.yaml](references/emotion-arc-recipes.yaml), 오프스크린 리스너 침묵 반응 8종 [listener-reaction-catalog.yaml](references/listener-reaction-catalog.yaml), 보컬 사전 [vocal-delivery-lexicon.yaml](../sound-designer/references/vocal-delivery-lexicon.yaml), 카메라 절제 프리셋 [cinematic-restraint-presets.yaml](../cinematographer/references/cinematic-restraint-presets.yaml)에서 `python3 scripts/acting_planner.py plan --project <ROOT> --model <MODEL_ID> [--host <HOST>] --write`로 타깃 모델 길이·언어 정책에 맞는 `06_prompt/acting-plan-v1.json`을 자동 생성하고, 컴파일 후 `cp2/acting_density_lint.py`(`AD01`–`AD08`)로 밀도·모델 적합성을 검수한다([DES-102](../docs/design/102-acting-knowledge-dbs-auto-planner-and-model-fit-qa.md)).

**2D 애니 타이밍·입모양 & 모션캡쳐(DES-26/DES-82):** `R-ANIM-2D`는 `scripts/anim2d_bible.py`(`ATD01`–`ATD06`)의 `timing_default`/`lip_flap_rule`(깔끔한 3단계 입 모양 플랩)을 따른다. 스켈레톤 모션캡쳐(`.bvh`/`.fbx`/`.glb`)는 `MOC-nn@vN`(`P3`)으로 원장 등록 후 보드 `mocap`/`motion_ref` 열과 `previs_v2v` `extras.json` `mocap` 블록으로 `BoneDry`/`Blender`에 연결한다.
