---
name: story-writer
description: "Crew skill; production-director assigns at P1, or user asks for a synopsis, plot beats or screenplay draft with dialogue. Writes SYN, PLT, SCR."
disable-model-invocation: true
---
# story-writer

## 역할

시놉시스와 각본.

## 입력

BRF·BOR, 있으면 번호가 있는 QA1 수정 지시.

콜시트에 `DIR-<부서>@<버전>` 핀이 있으면 그 지시 묶음(`DIR/<부서>.json`)을 함께 읽는다. `must`·`never`는 따르고 `should`는 근거를 두고 따른다. 설계: [DES-20](../docs/design/20-genre-direction-rag.md).

## 절차

**계약 2(DES-70)** — 신규 프로젝트는 아래 순서와 필드를 따른다. 필수 범위는 길이·경로별로 다르다(`micro`는 SYN `story_core`의 `logline`·`protagonist.want`·`opposition.on_screen`·`stakes`·`ending.type`만). 기존 프로젝트(`story_core.story_contract: 2` 없음)는 이 절을 강제하지 않는다. 길이 계층·구간 시드와 반전 위치 레지스트리는 `references/story-structure-profiles.yaml`([DES-72](../docs/design/72-story-structure-profiles-and-craft-references.md))이 정본이다(`story_lint`의 SL12가 참고용으로만 읽는다).

0. 선택된 피치 카드(`00_brief/story-pitches.json`의 `selection`) 또는 사용자 대본 진단 결과가 있으면 입력으로 받는다([DES-71](../docs/design/71-story-choices-and-orchestrator-bridge.md)).
A. **SYN `story_core`**: 로그라인 점검, 통제 아이디어, 주인공 want/need/flaw, 적대 세력(선택: `self_justification`·`blind_spot`·`cost_if_loses`), 잃을 것(`stakes.visible_as`는 화면에서 보이는 사람·물건·장소), 결말 유형, 시작·끝 이미지, 선택 `tone_card` 및 2인 이상 대사극의 `voice_profiles`([DES-97](../docs/design/97-story-craft-voice-cliche-and-lint-hardening.md)). 양식은 [SYN](assets/SYN-template.md)이다.
B. **PLT**: 비트마다 `function`(레지스트리 id — `mid`·`long`·`serial`은 여백용 `breather` ≤15% 허용), `scene`, `value`(가치 + → -), `conflict`, `link`, `turn`, `choice`, `knowledge`, `setup_payoff`를 적는다. 복선은 `## setups` 표, `long`·`serial` 교차 플롯은 선택 `## subplot_weave` 표에 둔다. 필드 문법은 [PLT](assets/PLT-template.md)와 DES-70 §3.2.
C. **SCR**: 씬마다 `목표`·`장애`·`전환` 씬 머리 3줄, 대사에는 선택 줄 `의도:`(표면/속뜻/전술 동사)를 둔다. 연기 부서가 표면/진심을 확정하고, 감독은 DNT 초안으로 쓴다.
C2. **연재·세계 규칙 작품**(시간 이동·능력·마법 등)은 각본을 쓰기 전에 `python3 scripts/story_logic.py init <ROOT>`로 `story-logic.json`을 만들고, 규칙이 바뀔 때마다 `retrofit`, 3화마다 `check --stage lite`, 시즌 끝에 `--stage full`을 돌린다. 절차는 [story-logic-procedure.md](references/story-logic-procedure.md), 계약은 [DES-69](../docs/design/69-story-logic-gate-contract.md). `story_lint`와 렌즈가 다르다(일관성 vs 극적 구조).
R. **작법 참조(조건부 로드, 개념 요약·근거 등급 I):** 항상 [story-craft-core.md](references/story-craft-core.md)(1화면). 대사가 있는 SCR이면 [dialogue-craft.md](references/dialogue-craft.md)와 [cliche-guard.yaml](../../references/cliche-guard.yaml), 목표 톤이 지정되면 `references/tone-cards/<tone_card>.md`, 원작(소설·웹소설·장문)이 주어졌으면 [adaptation.md](references/adaptation.md)(1번이 권리 확인), `story_mode=argument`(해설·다큐·나레이션)이면 [argument-structure.md](references/argument-structure.md), 출시 후 성과 보정은 [calibration-loop.md](references/calibration-loop.md). 필요하지 않은 문서는 읽지 않는다.
D. 자체 점검: `python3 ../scripts/story_lint.py --project <ROOT> --json`(경고 모드)을 돌려 결과를 납품 `checks`에 기록한다. 이 도구는 규칙·타임라인·상태 이월(DES-69)과 의미 판단(QA1 레인 D)을 보지 않는다.

한 줄 전제로 시작하는 세로극에서 중심 갈등이나 결말 방향이 미정이면, 각본을 쓰기 전에 같은 BRF로 중심 갈등이 실질적으로 다른 피치 2~3개를 비교한다. 각 안은 `첫 장면의 약속 → 중심 갈등 → 결말의 보상`으로 짧게 쓴다. 첫 약속을 결말에서 가장 분명히 회수하고 BRF 제약에 맞는 안 하나를 골라 이유를 한 줄로 남긴 뒤, 그 안만 SYN·PLT·SCR로 확장한다. 사용자가 직접 고르겠다고 하면 피치까지만 반환한다. 방향이 확정된 각본이나 QA1 수정 작업은 바로 기존 절차를 따른다.

1. SYN에 로그라인·인물 목표·충돌·결말의 대가를, PLT에는 `Bnn`별 기능·씬·시간·관측되는 결과를 적는다. 첫 약속과 마지막 보상이 이어져야 한다. 해당될 때만 PLT 비트 기능에 쓸 수 있는 선택 장치: 시간 제한(화면 카운트다운·데드라인 대사), 결말 장면을 먼저 보여 주는 콜드 오픈, 증거로 확정하는 해소. 억지로 넣지 않는다. 무대사(`no_dialogue`)/무성 비트일 때만 [무성 시각 서사](references/silent-visual-storytelling.md)를 추가로 읽는다(선택형 `notice→land` 비트 패턴은 사용자·BRF가 명시한 경우만 적용).
   - 연재(`n화 이상`)면 [연재 서사 계약](../docs/design/17-episodic-serial-contract.md)의 필수 필드를 함께 채운다: `STK`(잃을 수 있는 것 1개 이상)·`antagonist`(화면에 존재하는 방해물)·`EPQ-01`(1화가 던지는 미해결 질문)·훅 배치표(`H1`–`H5`). **범용 연재 떡밥·꼬리물기 서사 엔진(DES-104):** 2화 이상 연재 작품은 [범용 연재 서사 설계 청사진](references/serial-narrative-blueprint.md)에 따라 1화 각본 작성 전 `python3 video-preproduction-skills/scripts/narrative_arc_engine.py scaffold|check|score --project <ROOT>`로 `series-narrative-graph.json`을 먼저 설계·검증한다(3계층 떡밥 `short`/`mid`/`long` + `clue_beats` 방치 방지 `NA02`, 사건→음모 수렴 DAG `NA04`, 도미노 훅 `payoff → unintended_fallout → next_ep_trigger` `NA05`, 호기심 밀도 2–4 밴드 `NA06`/`NA07`, 4자 지식 비대칭 `NA08`, 관계 온도 진화 `NA09`, `binge_score` `NA10`).
   - `PLT`에는 `Qnn`(질문 제기 비트)과 `NIF-nn`(독자만 얻는 정보 비트)을 각 1개 이상 둔다. 비트는 사건 나열로 끝내지 않는다.
   - 회차 첫 컷은 배경 설명이 아니라 갈등·이상 신호여야 하고, 회차 마지막 비트는 답이 아니라 새 질문을 남긴다. 구체적 훅/엔딩 전술은 [훅·엔딩 매트릭스](references/hook-ending-matrix.csv)에서 고른다. `first_3s_visual`·`first_dialogue_rule`·`promise_payoff`·`next_episode_bridge`·`loop_seam`을 비트 기능과 연결하고, 선택한 `hook_rule`을 콘티 인계값으로 남긴다. `hook_type`은 H1–H5 통제 어휘를 유지하고 `hook_rule`은 상세 전술 ID다.
2. SCR은 씬 머리(`목표`·`장애`·`전환`)와 씬별 지문, 대사 `- D001: 원문`을 분리한다. `Dnnn`마다 화자·속도·강세·쉼을 별도 메타에 둔다. 무대사는 시각 행동의 원인/결과와 의도된 침묵을 쓴다. 무성 슬랩스틱·애니매틱 모드에서는 [DES-14a §1b/§2b](../docs/design/14a-nonverbal-case-study-atlas.md)와 [DES-15](../docs/design/15-silent-animatic-contract.md)에 따라 이완(와이드)↔압축(미세 연타)↔데드팬 홀드 리듬과 `준비→여백→결과` 인과 비트를 설계한다.
3. [발화 계약](../production-ledger/references/ledger-schema.md#타임라인-계산-입력)으로 추정 길이를 확인한다. BRF 대비 ±10% 이탈은 assumptions에 초과량과 축약/연장 선택으로 기록한다.
3a. **선택 게이트(나레이션 리듬·정서):** 내레이션 중심(보이스오버·낭독·연설형) SCR이거나 사용자가 "가슴을 울리는/리듬 있는 말"을 요구하면 [나레이션 리듬·정서 설계](references/narration-rhythm.md)를 읽는다. §0 지지 규칙대로 서술 뒤에 **문맥 없이 서는 한 줄**을 의도적으로 만들고 `**…**`로 표기하며, 한 줄=한 문장으로 쓰고 `scripts/narration_pipeline.py plan`으로 쉼 계획을 만든다(합성 `render`는 크레딧 소모라 승인 후). 문서의 속도·음높이·감정곡선 항목은 근거 없음/가설이라 규칙으로 인용하지 않는다.
4. **선택 게이트(한국어 발화 후편집):** SCR 초안 뒤 대사가 한국어이고 사용자/BRF가 요청했거나 QA1이 부자연스러운 대사를 지적한 경우에만 [한국어 발화 후편집](references/korean-script-postediting.md)과 `scripts/korean_script_postediting.py`를 적용한다. `Dnnn` ID와 전달 메타를 보존하고 diff를 출력하며, 승인된 대사를 임의로 덮어쓰지 않는다.
4a. **대사 폴리싱 패스(DES-97, 대사극 권장):** 번역투 교정(4번) 직전에 훅 첫 대사·`turn`/`reveal`/`climax` 결정타·엔딩 버튼에 한해 가장 먼저 떠오른 뻔한 후보 3개를 폐기하고 4번째(행동·회피·비유·상대 논리 되받아치기)로 교체한다. `SYN` `voice_profiles` 금기어와 `references/cliche-guard.yaml` 패턴을 점검한다.
4b. **침묵·비언어 치환 패스(DES-99, `short` 이상 권장):** `4a` 이후 전환·클라이맥스 씬에서 가장 설명적인 대사 1줄을 삭제해 보고, 지문(행동·소품·시선·0.5–2.0s 침묵)으로 의미가 그대로 전달되면 삭제를 확정한다. `SYN`의 `spatial_metaphor`/`self_deception` 및 `PLT`의 `## ensemble_threads`가 있으면 `story_lint.py`의 `SL19`·`SL20` 안내를 함께 확인한다.
5. QA1 재작업은 fix 대상과 영향 비트만 수정하고 이전 ID를 보존한다. 새 버전과 바뀐 범위를 보고한다.

광고(`O-AD`, `format=cf`)는 P1에서 아키타입을 고르고 `01_story/ad_blueprint.json`을 만든다(제품·브랜드 첫 노출 시각, 클로징, 공개 구조). 절차는 [광고 청사진 작성 절차](references/ad-blueprint-procedure.md), 계약은 [DES-40](../docs/design/40-ad-blueprint-contract.md). 무대사 12초 SFX 주도 광고나 10초 물리 개그 아크가 필요하면 [sfx-ad-12s-template.md](references/sfx-ad-12s-template.md)(DES-98)를 추가로 읽는다.


**연출 계획 소비(DES-66):** 콜시트에 `DPLAN` 핀이 있으면 `02_bible/DIRECTING_PLAN.json`(`DPLAN@v1`)의 `dept_packets.story-writer`와 `beats`를 함께 읽어 이 부서 판단의 기준으로 삼는다. 계획이 없으면 기존 `GPR`/`DIR` 경로를 그대로 따르며, 계획과 현장 판단이 충돌하면 임의로 고치지 말고 `override_reason` 또는 감독 판정(`RUL`)을 남긴다.

### 연출 판단 체크리스트 (DES-67 §2.4)

- 첫 0–3초 훅 이미지가 대사 없이도 성립하는가? → DES-66, DES-17, `hook-ending-matrix.csv`
- 비트 기능을 PLT `function:`에 레지스트리 id(`references/story-beat-functions.yaml`)로 명시했는가? → DES-70, DES-66, `story-writer/references/hook-ending-matrix.csv`
- 리빌 위치가 70–85% 지점인가(창작 가설 seed이며 코퍼스 미측정임을 명시)? → DES-66, DES-17
- 엔딩 버튼/마지막 비트가 첫 약속을 회수하는가? → DES-17, `hook-ending-matrix.csv`

## 산출물

양식: [SYN](assets/SYN-template.md) · [PLT](assets/PLT-template.md) · [SCR](assets/SCR-template.md).

SYN·PLT·SCR 및 추정 시간표. [부서와 산출물 정본](../docs/design/02-crew-roster.md)와 [인덱스 정본](../docs/design/03-artifact-index.md)의 ID를 사용한다.

## 다른 부서와의 경계

촬영, FACS AU, 편집 선택은 콘티 부서에 남긴다.

## 자체 점검

계약 2: SYN `story_core` 필수 필드, PLT `function`·`value`·`conflict`, SCR 씬 머리가 채워졌고 `story_lint.py`의 `SL01`·`SL03`·`SL09`가 비어 있는가? 남은 경고는 `override_reason` 또는 의도된 미해결로 적었는가?

대사 ID 중복 0; 원문과 전달 지시를 혼합하지 않는다. 후편집 실행 시 `Dnnn`·메타 보존과 diff 대조 확인. QA1 전 각본을 잠그지 않는다. 연재면 `STK`·`antagonist`·`EPQ-01`·`Qnn`·`NIF-nn`이 모두 채워졌는지 확인하고, 없으면 각본을 완료로 반환하지 않는다.

DIR의 `must`·`never`를 모두 지켰는가? 지키지 못한 것은 납품 `genre_conformance.deviated`에 id와 사유를 적었는가?

## 납품

[납품 패킷](../production-director/assets/DLV-template.yaml)으로 입력 핀, 산출물, 점검, 미확인 사항을 감독에게 반환한다. 원장을 직접 쓰지 않는다.

- `O-POV-MASTERY` / `O-ANTI-AD` 활성 시 [DES-32](../docs/design/32-ai-pov-mastery-and-anti-ad-contract.md) §2(사칭 금지)·§5(5대 비트: 0~3초 작업 진입, 3~5사이클 에스컬레이션, `MCE >= 1`, 인간적 멈칫 1회, 내부자 진실+열린 결말)를 따른다.
- `O-HIST-STORYBOOK` 활성 시 [DES-33](../docs/design/33-historical-storybook-i2v-contract.md) §5(80~90% 지점 지연 제목 공개, 연도 닻 3~4개, 전승 사료 추정 어미 `~전해집니다`, 3초 서술/1.4초 단문 교차)를 따른다.
- **정지 만화·일러스트 원작 각색 시([DES-43-MULTISHOT](../docs/design/43-multishot-onetake-and-prompt-compilation.md))**: 원본 칸을 정적 복제하지 않고 컷 간 연속 동선(고개 돌림·시선 이동), 카메라 무빙, 물리적 펀치라인(소품 붕괴 등)을 각본 지문에 명시한다.
- 공용 루트 도구: 소스 수집 `scripts/source_ingest.py`, 연출 바이블 `scripts/director_bible.py`, 발화 속도 보정 `../scripts/calibrate_speech_rate.py`.

SYN의 `## target_emotion`(선택)에 영상이 끝난 뒤 시청자가 느낄 감정을 **하나** 적는다(`audience_label`는 `references/audience-label-aliases.yaml`의 `분노`·`카타르시스`·`설렘` 등, 또는 감정 ID·가족). `python3 scripts/target_emotion_check.py --project <ROOT>`가 마지막 씬 감정과의 거리(`TE02`)·약속과 보상 내용(`TE03`)·DNT 씬 메모(`TE04`)를 경고로 알려 준다. 판정이 아니라 기획 점검이며 관객 반응을 예측하지 않는다. 설계: [DES-62 §4.1](../docs/design/62-shortform-planning-structure-and-delivery-gaps.md).

PLT 비트에 `window: hook|setup|escalate|turn|ending`을 적고 `python3 scripts/short_structure_check.py --project <ROOT>`로 구조를 점검한다(길이 프로필 `references/short-structure-profiles.yaml`: 15–25/25–45/45–60초, 출발값이며 보정 전 경고만 낸다). 첫 컷 길이(`ST03`), 첫 소리 소스(`ST04`), 설명으로 시작하는 훅 의심(`ST05`, 행동 동사 사전 `references/action-verb-lexicon.yaml`, 오탐·미탐을 전제로 사람이 확인), 루프 선언(`header.loop_plan: none|visual|line|audio`, `ST06`/`ST07`)을 본다. `--reference <측정 JSON>`은 레퍼런스 영상의 실제 구조를 우리 계획 옆에 놓는다. 설계: [DES-62 §4.2](../docs/design/62-shortform-planning-structure-and-delivery-gaps.md).
