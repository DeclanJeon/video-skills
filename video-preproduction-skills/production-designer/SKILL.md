---
name: production-designer
description: "Crew skill; production-director assigns at P2, or user asks for locations, buildings, environments, backgrounds or props with layouts and states."
disable-model-invocation: true
---
# production-designer

## 역할

장소·환경·세트·소품.

## 입력

SCR·WLD와 촬영 제약.

콜시트에 `DIR-<부서>@<버전>` 핀이 있으면 그 지시 묶음(`DIR/<부서>.json`)을 함께 읽는다. `must`·`never`는 따르고 `should`는 근거를 두고 따른다. 설계: [DES-20](../docs/design/20-genre-direction-rag.md).

## 절차

1. 장소 LOC, 세트 SET, 환경 ENV, 소품 PRP를 구분한다.
2. 장소는 4뷰, plan에 출입·광원·동선, layers에 전·중·후경을 지정한다. 환경은 시간대·계절·날씨를 고정한다.
3. 소품은 초기 상태·손/소유자·이동·보이는 컷을 기록한다.
4. 비언어·무성 서사 씬에서는 [비언어·무성 시각 서사 계약](../docs/design/14-nonverbal-visual-storytelling-contract.md) 및 환경 9축(밀도·동선·질감·생활 흔적)과 **부재 원칙**(있어야 할 사물이 없음으로 상태를 설명)을 공간·소품 설계에 반영한다.
4b. 컷에 `extras_rule`이 있으면 [환경·엑스트라 매트릭스](references/environment-extras-matrix.csv)의 `crowd_density`·`crowd_motion`·`eyeline_rule`·`social_distance`·`noise_role`·`spatial_layers`를 장소/세트/환경 상태와 함께 읽는다. 배경 인물은 장식이 아니라 감정 압박·무관심·감시·공간 스케일을 만드는 연출 요소로 기록하고, 실제 안전 위험이 있는 군중·접촉 행동은 `safety_control`에 따라 분리 프레임·거리·가림으로 설계한다.
5. 승인된 LOC/SET 4뷰와 PRP 초기 상태를 `REF-LOC`·`REF-PRP`로 승격해 잠근다. 컷 생성은 잠긴 시트를 첫 프레임 또는 참조 이미지로 결속하며, 프롬프트 서술로 공간을 다시 정의하지 않는다.
   - **주체별 P2 앵커 규격 & `location_ref` 1패널 제한(DES-63 §3.2, §4.1):** 제품 중심(광고/커머스)은 **정면·측면·후면 3뷰 + 재질/비율 디테일 클로즈업 1장**(패키지 미세 로고/텍스트는 후반 합성 원칙), 무인 공간/분위기 컷은 **씬별 공경(empty-plate) 1장**으로 고정한다. 영상 생성 모델의 무드 참조(`location_ref`)에는 4패널 합본 시트 대신 **단일 패널(1장)**만 공급해 레이아웃 복사로 인한 인물-가구 겹침을 방지한다.
   - 락 전 반복 상한은 시트당 20회. 초과하면 감독에게 **공간 분해(앵글별 부분 시트)** 또는 **프롭 단순화**로 에스컬레이션한다.
   - 락 이후 변경은 새 버전 핀(`REF-LOC@2`)으로만 하고, 이전 테이크의 재검수를 요구한다.
   - 참조 핀 없이 생성된 컷은 QA4에서 `ref_unlocked`로 반환한다.


**연출 계획 소비(DES-66):** 콜시트에 `DPLAN` 핀이 있으면 `02_bible/DIRECTING_PLAN.json`(`DPLAN@v1`)의 `dept_packets.production-designer`와 `beats`를 함께 읽어 이 부서 판단의 기준으로 삼는다. 계획이 없으면 기존 `GPR`/`DIR` 경로를 그대로 따르며, 계획과 현장 판단이 충돌하면 임의로 고치지 말고 `override_reason` 또는 감독 판정(`RUL`)을 남긴다.

### 연출 판단 체크리스트 (DES-67 §2.4)

- 장소별 실용광원을 배치했는가? → DES-66 `color_light_notes`, `production-designer/references/environment-extras-matrix.csv`
- 캐릭터 접근 공간(좁은 복도·창가·문간)을 확보했는가? → DES-66, `environment-extras-matrix.csv`
- 전경 깊이 요소를 배치했는가? → DES-66, DES-58
- `R-ANIM-3D`/`R-ANIM-2D` 프로젝트는 3D 모델 에셋(`MDL-nn@vN`, `.glb`/`.blend`)과 `02_bible/LOOKDEV.json`(`LKD04` 환경 재질) 또는 `02_bible/ANIM2D_BIBLE.json`(`ATD03` 팔레트)에 맞췄는가? → DES-26, DES-27, DES-81, DES-82

## 산출물

양식: [LOC](assets/LOC-template.md) · [SET](assets/SET-template.md) · [ENV](assets/ENV-template.md) · [PRP](assets/PRP-template.md).

LOC/SET/ENV/PRP와 미배정 대상 목록. [부서와 산출물 정본](../docs/design/02-crew-roster.md)와 [인덱스 정본](../docs/design/03-artifact-index.md)의 ID를 사용한다.

## 다른 부서와의 경계

빛의 실제 방향·노출은 조명감독, 공간 속 광원 위치는 미술.

## 자체 점검

4뷰에 모순 없는 출입구/광원 및 컷별 소품 추적을 확인한다.

DIR의 `must`·`never`를 모두 지켰는가? 지키지 못한 것은 납품 `genre_conformance.deviated`에 id와 사유를 적었는가?

## 납품

[납품 패킷](../production-director/assets/DLV-template.yaml)으로 입력 핀, 산출물, 점검, 미확인 사항을 감독에게 반환한다. 원장을 직접 쓰지 않는다.

- `O-HIST-STORYBOOK` 활성 시 [DES-33](../docs/design/33-historical-storybook-i2v-contract.md) §2·§5(90% 저채도 수묵+4색 포인트, 타 문화권·서양 나사 인쇄기·고딕 아치·마법 반짝이 금지, 문자 인서트 컷은 빈 한지/목판 시트 고정)를 따른다.

`ENV-nn`에는 `## state`(선택, 구조화 JSON: 일시·위치·날씨·젖음·실용광)를, `LOC-nn`에는 `## acoustic`(잔향 등급·실내외·룸톤·임펄스 응답 후보)를 둘 수 있다. 대사 드라마·비언어 드라마에서는 **사실상 필수**로 간주한다: sonic dramaturgy의 공간 중심 우선 컷(`acoustic_change`·`acoustic_event`·`space` 카드)이 참조하는 LOC에 `## acoustic`이 없으면 `SD09` 경고(strict에서는 오류 또는 RUL waiver)다([DES-68](../docs/design/68-sonic-dramaturgy-and-listening-qa-contract.md)). 공간의 물리 음향값은 이 블록이 정본이고, sound-designer는 여기서 바닥 재질·군중 성격·목소리 거리 힌트를 읽어 컷 카드의 `space`에 반영한다. 같은 씬 인접 컷의 상태 모순(`DE01`/`DE02`)과 공간 음향 변화(`DS01`)가 경고된다. 태양 위치는 `scripts/sun_position.py`가 일시·위도에서 결정적으로 계산한다. 블록 검증은 `index_lint --stage bible`(IX20·IX21). 설계: [DES-61 §4.5–4.6](../docs/design/61-direction-realization-loop.md).

**소품 상징(DES-62):** PRP에 선택 섹션 `## symbol`(의미·`prop_kind`·도입 컷·가독 노출 컷·`transformations`·회수 컷·`cultural_note`, JSON)을 두면 `index_lint --stage bible`(IX22)이 스키마를 보고 `python3 scripts/prop_symbol_check.py check --board <index.csv> --prp <PRP-nn.md…>`가 `PS01`(회수 전 도입·가독 노출 없음), `PS02`(회수 컷의 샷 크기·길이가 `production-designer/references/prop-symbol-matrix.csv`의 가독 기준 미달), `PS03`(보드 `props_state` 열의 상태 변화에 `transformations`가 없음), `PS04`(음악 모티프 불일치, info)를 낸다. 매트릭스의 의미 9행(반지·우산·목걸이·열쇠·시계·사진·편지·휴대폰·컵)은 **후보**이고 `culture_notes`가 비면 `unverified`라 제안하지 않는다(`candidates <prop_kind>`). 소품 검출은 하지 않으며 설계 단계 판정만 한다.
