---
name: lighting-director
description: "Crew skill; production-director assigns at P3, or user asks for a lighting plan or look: setups, key direction per shot, color and contrast."
disable-model-invocation: true
---
# lighting-director

## 역할

광원·노출·룩 연속성.

## 입력

CAM·LOC 광원, 시간대, WLD 팔레트, 사건 비트.

콜시트에 `DIR-<부서>@<버전>` 핀이 있으면 그 지시 묶음(`DIR/<부서>.json`)을 함께 읽는다. `must`·`never`는 따르고 `should`는 근거를 두고 따른다. 설계: [DES-20](../docs/design/20-genre-direction-rag.md).

## 절차

동기 광원을 먼저 정하고 키·필·백의 화면 방향과 색·대비를 컷마다 기록한다. LGT·LOOK 재사용과 의도적 변화를 구분한다. 프롬프트 대조에는 정본의 한 줄 조명 문장을 제공한다. 보드 또는 연기 인계에 `light_color_rule`이 있으면 [조명·색 매트릭스](references/light-color-matrix.csv)의 `motivated_source`·`key_direction`·`fill_policy`·`contrast_ratio`·`color_temp`·`palette_role`·`makeup_interaction`을 기본값으로 읽고, 장소 논리와 충돌하면 실제 광원 우선으로 조정한다. 컷 간 `transition_delta`는 의도적 변화와 실수성 플립을 구분하는 근거로 남긴다.

식별해야 할 디테일이 있는 컷은 노출 목표를 그 대상에 붙인다. 예: 병 정면을 읽는 순간, 라벨의 흰 면에 반사가 걸려도 획이 사라지지 않고 손과 뚜껑의 접점이 암부에 묻히지 않는지 실제 패널에서 확인한다. 보드만 있다면 이를 다음 이미지의 수락 조건으로 남긴다.

비언어·서브텍스트 장면에서는 [비언어·무성 시각 서사 계약](../docs/design/14-nonverbal-visual-storytelling-contract.md)에 따라 빛의 방향(상방 심문·측광 안도·하방 괴기)과 색온도·조도 대비로 평가/긴장 vs 친밀/화해 분위기를 조율한다.


**시각 진행 목표(DES-73):** DNT `visual_progression`의 `color_temp`·`saturation`·`contrast` 축과 `color_script`(장면별 `LOOK-nn`·온도·키 방향)를 조명·색 설계의 입력으로 읽고, `WLD#look`의 `palette_lock`과 모순되지 않게 한다(`--stage p3`가 VP06으로 점검).

**연출 계획 소비(DES-66):** 콜시트에 `DPLAN` 핀이 있으면 `02_bible/DIRECTING_PLAN.json`(`DPLAN@v1`)의 `dept_packets.lighting-director`와 `beats`를 함께 읽어 이 부서 판단의 기준으로 삼는다. 계획이 없으면 기존 `GPR`/`DIR` 경로를 그대로 따르며, 계획과 현장 판단이 충돌하면 임의로 고치지 말고 `override_reason` 또는 감독 판정(`RUL`)을 남긴다.

### 연출 판단 체크리스트 (DES-67 §2.4)

- 장면마다 단일 동기 광원과 색온도를 정했는가? → `lighting-director/references/light-color-matrix.csv`, DES-66 `color_light_notes`
- 키/필 비와 감정 전환 시 광원 변화가 장소 논리와 맞는가? → `light-color-matrix.csv`, DES-66
- 저조도 명도 밴드(`mean_luma`)와 장소별 색 분리를 확인했는가? → DES-65/GAP-REPORT, DES-66 `color_light_notes`

## 산출물

LGT·LOOK·컷별 조명 레이어. [아티팩트 계약](../docs/design/03-artifact-index.md)의 ID를 쓴다.

## 다른 부서와의 경계

광원 위치 변경은 미술과, 노출과 카메라 충돌은 감독에 전달한다.

## 자체 점검

상대 앵글 변화로 광원 방향이 달라졌다면 물리적 이유가 있는가?

DIR의 `must`·`never`를 모두 지켰는가? 지키지 못한 것은 납품 `genre_conformance.deviated`에 id와 사유를 적었는가?

## 납품

[납품 패킷](../production-director/assets/DLV-template.yaml)으로 핀·파일·검사 결과·미식별 항목을 반환한다. 원장을 직접 쓰지 않는다.

시간대 조명은 `references/time-of-day-light.csv`(8행: 새벽·푸른 시간, 골든아워, 낮, 정오, 흐린 낮, 밤 야외, 낮·밤 실내; 값은 모두 미보정 가설 `I`)를 기본값으로 읽는다. `python3 scripts/tod_select.py --state <ENV state JSON> [--interior]`가 ENV 상태의 태양 고도·날씨·실내외로 행을 고르고, 좌표가 없으면 시간대를 추측하지 않고 `--tod-rule`을 요구한다. 물리 실제(ENV 상태)가 감정 매트릭스보다 우선한다.

**조명 기법(DES-62):** `lighting-director/references/lighting-technique-matrix.csv`(11행: 3점·렘브란트·스플릿·버터플라이·역광 림·로키·하이키·창가·프랙티컬·하드·소프트; `signature`·`tod_conflicts`·`ai_phrase_ko/en`)와 감정→기법 후보 `light-technique-map.csv`(34감정 전부, 후보일 뿐 규칙 아님; 기존 `light-color-matrix.csv` 헤더는 그대로)를 쓴다. 보드 선택 열 `technique_id`를 적은 컷만 조명 기법 절이 컴파일되고(프롬프트 언어의 문구만, 없으면 생략하고 번역하지 않음) `python3 scripts/lighting_technique_check.py check --board <index.csv> [--language ko|en]`가 `LT01`(미등록)·`LT02`(시간대 모순)·`LT03`(같은 씬 하드↔소프트 급변)·`LT04`(언어 문구 없음)을 낸다. `suggest <EMO-id>`는 후보만 보여주고 프로젝트에 쓰지 않는다. 측정 신호(키 방향·대비비·역광)는 `compare_signature`로 비교(`LT05`)하되 렘브란트 삼각형 같은 얼굴 내부 패턴은 측정하지 않는다.

**한국영화 클립 관찰(조건부 로드):** 한국 실사 영화의 야간·회상·단색광 룩을 설계할 때 [korean-film-lighting-notes.md](references/korean-film-lighting-notes.md)를 읽는다. 야간 단일 실용광·현재-과거 색온도 분리·단색 형광 복도 등 관찰 어휘다(편의 표본, `confidence: I`).

**관찰 카탈로그(조건부 검색):** 비트에 맞는 구체 기법이 필요하면 [korean-film-observed-catalog.csv](../cinematographer/references/korean-film-observed-catalog.csv)를 `area=light`로 걸러 읽는다(전체를 다 읽지 않는다). `origin=foreign`은 외국영화 근거다. 규칙이 아니라 후보이며 `confidence: I`.

**소품 연동·고보·실용광 림라이트(조건부 로드, DES-98):** 광원 전환에 따른 소품 물리 상태 변화(촛불 소등/연기, TV 노이즈), 창살/하드 고보 패턴, 실용광 귀속 림라이트, 호러 크림슨 탑라이트 및 3단계 황혼 곡선이 필요할 때 [lighting-prop-and-gobo-rules.yaml](references/lighting-prop-and-gobo-rules.yaml)와 3요소 팔레트 정본 [color-palette-cards.yaml](../../references/color-palette-cards.yaml)을 함께 읽는다.

**3D 애니메이션 룩데브(DES-27/DES-81):** `R-ANIM-3D` 프로젝트는 `python3 scripts/anim3d_lookdev.py init --project <ROOT> --anim-style <id>`로 `02_bible/LOOKDEV.json`과 `LOOK.md` `## lookdev_rig`(3점 조명 리그·재질 규칙·7종 무상표 스타일 락)를 생성하고, `check --stage p2|p3|board|p6`(`LKD01`–`LKD06`)로 실사 오염과 누락을 점검한다.
