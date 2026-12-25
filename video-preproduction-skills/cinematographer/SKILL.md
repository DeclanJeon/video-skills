---
name: cinematographer
description: "Crew skill; production-director assigns at P3, or user asks for camera design: shot size, lens, axis, movement and transitions per cut."
disable-model-invocation: true
---
# cinematographer

## 역할

촬영 거리·축·구도·무빙.

## 입력

CNT·LOC 평면·DNT·연기 레이어.

콜시트에 `DIR-<부서>@<버전>` 핀이 있으면 그 지시 묶음(`DIR/<부서>.json`)을 함께 읽는다. `must`·`never`는 따르고 `should`는 근거를 두고 따른다. 설계: [DES-20](../docs/design/20-genre-direction-rag.md).

## 절차

[컷 간 연결 계약](../docs/design/05-conti-collaboration.md#4-연속성-원장-cty)에서 상태 기준과 연결 의도를 먼저 읽고 카메라를 설계한다. 인물·소품의 세계 공간 상태를 계승하되 리버스숏의 화면 투영은 새 CAM에서 검토한다. 선행 구도 복제 대신 축·시선·동작 연결을 확인하고 충돌을 반환한다.

컷마다 앵글·렌즈·심도·프레임 크기·주제 위치·시선을 적고 무빙 이유 또는 고정 이유를 적는다. 화면 방향을 기준으로 CTY 축을 기록한다. 축 이탈은 동기와 리셋 컷을 제안한다. 컷별로 제안한 키 라이트의 화면 방향(좌·우·위·정면·후면)과 근거를 적는다. 확정되지 않은 리버스 투영이나 키 선택은 컷마다 `unverified`로 남겨 조명 부서에 넘기고, 공통 광원 설명으로 대신하지 않는다. 장면 정점이 지정되고 구도 고정 제약이 없으면, 같은 인물의 이전 컷보다 정점 컷을 한 단계 타이트하게 잡아 차이를 컷별 표에서 확인한다(PP-19). 반대로 고정 제약이 있으면 예외와 이유를 남긴다. 블로킹·180도 축·가림 여유를 컷 리스트 확정 전에 수치·평면 투영으로 미리 점검해야 하면 선택 단계로 [2D 평면·핀홀 투영 검증](references/spatial-projection.md)의 `spatial_spec.py`와 `render_projection.py`를 사용한다. 실제 프리비즈가 필요하면 감독에게 요청한다.

반복해서 쓰는 카메라 셋업은 `CAM-nn`으로 이름 붙이고 `camera-spatial-1.0` 수치 명세를 `04_board/previs/specs/CAM-nn@vN.json`에 저장한다. 컷이 `render_mode: previs_v2v`이면 이 핀을 `previs_ref`로 참조한다(수치가 없으면 채우지 말고 빈 항목을 돌려보낸다). 이미 승인된 컷이 참조한 버전은 고치지 않고 새 버전을 만든다. [DES-35 §3](../docs/design/35-previs-v2v-camera-lock-contract.md). 이 명세가 컷의 **모션 정본**이다: 카메라 궤적(키프레임)과 피사체 동선·방향(`extras.json`)이 정적 이미지가 어떻게 움직일지를 정한다. 컷의 카메라·피사체 움직임은 말로만 두지 말고 [`previs-intent/1`](assets/previs-intent-template.json)로 `04_board/previs/intent/<컷>.json`에 구조화해 남긴다(무빙 종류·크기·서사 역할·피사체 동작·위험·복합 모션 클립; 수치 앵커를 적으면 `previs_v2v/spec_draft.py`가 `CAM` 초안을 `specs/drafts/`에 만든다). 이 구조화 정보가 있어야 `previs_v2v/planner.py`(`stage_bridge`의 `previs_plan`)가 감독의 지시 없이도 `required`/`recommended`/`risk_review`/`unsupported`/`not_needed`를 판정한다([DES-60 §5](../docs/design/60-previs-first-class-clip-and-provider-neutral-motion-transfer.md)). 초안은 검토·확정(`CAM-nn@vN.json`)이 이 부서의 일이며 확정 전에는 `previs_ref`가 보드에 들어가지 않는다. 보드 기록은 감독만 한다([DES-39 §4](../docs/design/39-previs-guided-motion-bundle.md)).

액션 구간은 [액션 연출 계약](../docs/design/12-action-direction-contract.md) §4 샷 팔레트로 크기·앵글·무빙·위협 노출을 배분한다. 정면 일렬 구도와 같은 룩 연속을 피하고, 위협 신체 일부를 전경에 둔 깊이 샷과 매크로 인서트로 동작을 운반한다.

대사 없이 감정·관계·서브텍스트를 전달해야 하는 구간은 [비언어·무성 시각 서사 계약](../docs/design/14-nonverbal-visual-storytelling-contract.md)에 따라 전/중/배경 깊이 평면, 블로킹과 가림(occlusion), 프레임 내 갇힘, 샷 스케일·앵글의 지위 근거, 시각 구조 대비를 컷 설계에 반영한다. 배경이 인물을 이기지 않도록 인물 중심 컷에서는 심도·대비를 조절한다. 무성 애니매틱(`DES-15`) 구간은 [무성 애니매틱 계약](../docs/design/15-silent-animatic-contract.md)에 따라 로우 앵글 지위 역전, 컷 간 아이 트레이스(Eye-trace) 좌표, Pan 리빌·Crash Zoom 앵커를 함께 지정한다.

내러티브 드라마는 [DES-31 드라마 리듬·SRS 계약](../docs/design/31-narrative-drama-rhythm-contract.md) 및 [카메라 샷 문법 매트릭스](references/shot-grammar-matrix.yaml)([CSV](references/shot-grammar-matrix.csv))에 따라 `WS/EWS <= 30%`, `CU/MCU/ECU >= 35%`(대화 씬 내 인물 `CU/MCU` 최소 10초당 1회)를 배분하고, 의도된 공포 정적이 아니면 연속 3컷 이상 `static` 카메라를 금지한다. 컷별 감정·서사 비트에 맞는 샷 사이즈 9종(`ELS`/`LS`/`FS`/`MFS`/`MS`/`MCU`/`CU`/`ECU`/`OTS`, 신체 크롭 기준)·앵글·렌즈·무빙(`dolly_in` 원근 이동 vs `zoom_in` 평면 확대 구분)·배경/환경 연출·9:16 프레이밍·AI 프롬프트 최전방 샷 고정(`ai_prompt_prefix`)은 `python3 scripts/shot_grammar.py match --query "<비트>" --aspect <비율> --json`으로 조회한다. 모든 온스크린 대사·호통·감정 비트는 **DES-31 §3.1 감정·발화 카메라 샷 설계 조합표**에 따라 `OTS`·`MCU`·`CU`·`ECU`를 조합해 화자의 얼굴·입 모양·감정 묘사가 선명히 드러나게 설계하며(`DR10`: 온스크린 대사 블록을 `WS`/`MS` 전신에만 두지 않는다), 모든 인물 대사·감정 컷에서 머리 상단·목 위가 잘리지 않는 headroom 안전 프레이밍을 유지한다.

컷에 감정 비트가 있으면 보드 행의 `emotion_tag`와 확정한 규칙 `sg_rule`(SG-nn)을 기록한다([DES-57](../docs/design/57-emotion-direction-thread-and-previs-grammar-check.md)). `sg_rule` 핀은 텍스트 자동매칭보다 우선하며 check-board가 위반을 오류로 검출한다. 프리비즈 대상 컷은 CAM 명세 shot에 같은 내용을 `intent` 블록(`emotion_tag`·`sg_rule`·`target_size`·`target_angle`·`rationale`)으로 적는다 — 이 의도가 플레이트 측정(`emotion_grammar`)과 V2V 프롬프트 최전방 리드에 자동으로 실린다.

`O-POV-MASTERY` / `O-ANTI-AD` 활성 시에는 [DES-32 AI 1인칭 숙련 POV 계약](../docs/design/32-ai-pov-mastery-and-anti-ad-contract.md)을 우선 적용한다: 45° 작업대 하향 POV를 유지하고, 장갑·도구 우선(`AI-POV-H1`) 및 컷당 조작 소품 2개 이하로 `rlm_form_break`를 방지하며, `POV_HAND/CU/ECU >= 60%`·`WS <= 15%`로 배분한다(얼굴 CU 강제 면제).

`O-HIST-STORYBOOK` 활성 시에는 [DES-33 역사·인물 그림동화 계약](../docs/design/33-historical-storybook-i2v-contract.md)을 따른다: 건축 포털 관통·소품 전경 와이프·매체 일치 모핑(연기 ≤3회/60초)과 매크로↔거대 와이드 교차를 설계하고, `WS <= 55%`·`CU/ECU >= 25%`를 유지한다(얼굴 CU 강제 면제).

화면비가 `9:16`인 컷은 [세로 샷 설계](references/vertical-916.md)를 적용하고, 컷 표에 `aspect`·`safe_zone_ok`를 적는다. 상단 12%·하단 20% 안전영역과 상하 축 이동은 가로 기준 설계로 대체되지 않는다.

광고(`O-AD`)는 드라마의 WS·CU 비율 규칙을 쓰지 않고 [광고 샷 사전](references/ad-shot-dictionary.md)의 카테고리별 샷 순서·전환 T10–T19·프레이밍을 따른다([DES-40](../docs/design/40-ad-blueprint-contract.md)).


**구도 어휘(조건부 로드, 개념 요약):** 한 컷의 구성을 설명하거나 패널·스타일 프레임을 검수할 때, 특히 `9:16` 컷과 시각 진행 지도(DES-73)의 `lens`·`contrast`·`space` 축을 쓸 때 [composition-craft.md](references/composition-craft.md)를 읽는다. 규칙이 아니라 판단의 어휘이며 샷 크기·렌즈의 결정은 위 매트릭스가 먼저다.

**한국영화 클립 관찰(조건부 로드):** 한국 실사 영화 문법으로 구도·샷을 변주할 때 [korean-film-shot-notes.md](references/korean-film-shot-notes.md)를 읽는다. 정면 양분 극클로즈업 대면·뒷모습 시선 앵글·전경 차단 기둥·통과 블로킹·수직 계단·색 포인트 같은 관찰 어휘다(편의 표본, `confidence: I`). 전 샷 판독에서 추가한 구도·앵글·난투 어휘는 [korean-film-frame-notes.md](references/korean-film-frame-notes.md)를 함께 읽는다.

**관찰 카탈로그(조건부 검색):** 비트에 맞는 구체 기법이 필요하면 [korean-film-observed-catalog.csv](references/korean-film-observed-catalog.csv)를 `area=shot`로 걸러 읽는다(전체를 다 읽지 않는다). 액션의 컷 위치·카메라 움직임은 `area=act`의 `X` 행도 함께 검색한다. `origin=foreign`은 외국영화 근거다. 규칙이 아니라 후보이며 `confidence: I`.

**시각 진행 목표(DES-73):** 콜시트에 DNT `visual_progression`이 있으면 DPLAN `beats[].visual_targets`(키 비트의 `shot_scale`·`lens`·`camera_height`·`space` 등 사다리 값)를 컷별 샷 설계의 입력으로 읽는다. 다르게 고르면 `override_reason`을 남긴다. 작품 전체 추세 점검은 `visual_progression_check.py --stage board`.

**연출 계획 소비(DES-66):** 콜시트에 `DPLAN` 핀이 있으면 `02_bible/DIRECTING_PLAN.json`(`DPLAN@v1`)의 `dept_packets.cinematographer`와 `beats`를 함께 읽어 이 부서 판단의 기준으로 삼는다. 계획이 없으면 기존 `GPR`/`DIR` 경로를 그대로 따르며, 계획과 현장 판단이 충돌하면 임의로 고치지 말고 `override_reason` 또는 감독 판정(`RUL`)을 남긴다.

### 연출 판단 체크리스트 (DES-67 §2.4)

- 샷 크기가 CU/MCU ↔ WS/insert로 교대하는가? → DES-31, DES-66 `beats`
- 카메라 어휘가 `camera-move-catalog.yaml` 검증 상태를 따르는가(미검증 이동은 `I`)? → `../../references/camera-move-catalog.yaml`, P-14
- 180도 축과 시선이 유지되는가? → DES-66, DES-58, DES-99(`03_conti/floorplans/Snn.json` → `python3 scripts/floorplan_svg.py check`, `FP01`·`FP02`)
- 오버/인서트 타이밍과 눈·입·손 ECU 인서트를 배치했는가? → DES-66 `beats`, DES-58
- `R-ANIM-3D` 컷은 `previs_v2v`(`BoneDry`/`Three.js`/`--plate-engine blender`/`scripts/previs_v2v/external_3d.py` Blender·Dreamina `model3d`·Newtake `run_3d_previs`, 멀티호스트 `gflow`/`dreamina`/`newtake`), `MOC-nn@vN` 모캡(`.bvh`/`.fbx`/`.glb` → `M4` 자동 승격), `scripts/anim3d_lookdev.py`를 통과했는가? → DES-27, DES-81, DES-82

## 산출물

CAM 셋업과 컷별 카메라 레이어. [아티팩트 계약](../docs/design/03-artifact-index.md)의 ID를 쓴다.

## 다른 부서와의 경계

조명의 품질·방향은 조명 부서와 합의한다.

## 자체 점검

반대 쇼트의 시선이 만나고 카메라 위치·가시성이 공간에서 가능한가?

DIR의 `must`·`never`를 모두 지켰는가? 지키지 못한 것은 납품 `genre_conformance.deviated`에 id와 사유를 적었는가?

## 납품

[납품 패킷](../production-director/assets/DLV-template.yaml)으로 핀·파일·검사 결과·미식별 항목을 반환한다. 원장을 직접 쓰지 않는다. 공용 도구: 카메라 모션 어휘 사전 `../scripts/camera_motion_lexicon.py`, 샷 문법 매트릭스 `../scripts/shot_grammar.py`.
