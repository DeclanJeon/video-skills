---
name: assistant-director
description: "Crew skill; production-director assigns at P3, or user asks to break a script into scenes, cuts and a timed shot list with continuity ledger. Runs the conti meeting."
disable-model-invocation: true
---
# assistant-director

## 역할

콘티 시간표와 회의 진행.

## 입력

SCR, DNT, 바이블, 목표 러닝타임.

## 절차

컷마다 `join_relation`(8종)·`start_source`·구조화된 `end_state`(position·posture·gaze·hands·props)를 채운다. 같은 장면에서 이어지는 컷은 체이닝 관계와 `prev_tail`/`prev_ref`가 기본이고, 장면이 다르면 체이닝 관계를 쓰지 않는다. 동일 씬 체이닝 컷에서 `start_source="panel"` + `join_exception` 우회가 40%를 넘지 않도록 한다(`DR07`). `end_state`는 지문을 옮겨 적지 않고 컷이 끝나는 순간의 관찰 가능한 상태로 쓴다(`index_lint` IX12–IX14).

내러티브 드라마는 [DES-31 드라마 리듬·SRS 계약](../docs/design/31-narrative-drama-rhythm-contract.md)을 적용해 `short_drama` `ASL <= 3.2s`, `<2.5s` 단컷 `>= 35%`, 1컷 1발화 SRS(2인 이상 `>4.0s` 정적 투샷 분할), J/L-컷 `>= 25%`를 설계하고 QA2 전 `python3 scripts/drama_rhythm_lint.py --board <프로젝트>/04_board/index.csv --json`을 통과시킨다.

[컷 간 연결 계약](../docs/design/05-conti-collaboration.md#4-연속성-원장-cty)에 따라 R0에서 컷 분해 전에 편집상 선행 컷과 서사적 상태 기준을 구분하고, CTY의 대상별 진입·이탈 상태와 유지·변경 근거를 채운다. R7에서 부서 레이어와 대조하여 필요한 미정·변화 근거 누락이 있으면 영향 컷 확정을 보류한다.

[콘티 회의](../docs/design/05-conti-collaboration.md)의 첫 라운드에서 씬과 컷을 나누고 전역 구간, 대사, 오버랩·L컷, 컷별 `cut_audio_path`(`native`/`separate`/`silent` — 비면제 `silent`는 `NSV03` 차단, DES-76)·`has_speech`를 표시한다. `MOC-nn@vN` 스켈레톤 모캡 컷은 `previs_v2v` `M4`로 자동 승격되며 `R-ANIM-2D` 컷은 `ANIM2D_BIBLE.json` 리미티드 타이밍(`on twos`/`on threes`)을 따른다(DES-82). 침묵과 대사 간 무발화 틈(`>= 0.3s`, P6 분할 시 `Dnnn` 중간 절단 방지 경계)도 시간을 배정한다. 마지막 라운드에 레이어별 근거·충돌·해결 여부를 합친다. `timeline_check.py`로 공백과 겹침 및 발화 밀도를 검사하고 초과 시 두 안을 따로 제시한다: (1) 원문 보존을 위해 러닝타임을 늘리는 안(가령 새 종료 초와 영향 컷), (2) 러닝타임 고정 시 초과 대사 ID를 지목해 작가에게 축약을 요청하는 안. 재배분은 추가 선택이지 연장안의 대체가 아니다. 조연출은 수정 대사를 직접 쓰거나 원문을 바꾸지 않는다.

[사운드 통합 계약](../docs/design/11-sound-sourcing-integration.md#4-큐-길이소스-변경의-영향)에 따라 사운드 큐의 용도(`MUS`는 전 경로 `post_only`)·현재 핀·작품 구간과 source in/out·실측 길이/미확인·루프/J/L/덕킹 의도 및 음성 참조(`REF-CHR-*-voice`/`speech-video`/`REF-NAR-voice`)를 sound-designer와 대조한다. source_out이 실제 길이를 넘거나 타이밍이 변하면 영향 CNT/컷·발화 시간표만 보정하고 감독에게 재검수 범위를 보고한다. APR/VPR은 직접 수정하지 않으며 감독이 소유 부서에 재배정한다. `post_only` BGM 교체가 이미지/영상 의도를 바꾸지 않으면 음향 사용/인계만 갱신하고 이미지를 자동 재생성하지 않는다. 실제 loop/stretch/mix는 포스트의 별도 실행이다.

물리적 위협·동작이 이야기를 운반하는 구간이면 [액션 연출 계약](../docs/design/12-action-direction-contract.md)을 적용한다: action/release 2템포, 콜-리스폰스 라운드, 인물별 고유 기술, 존·화면 방향, 인과 체인을 [액션 샷 표](assets/action-shots-template.csv)에 채우고 `python3 scripts/action_lint.py --shots <csv>`를 QA2 전에 실행한다. 실패는 부서 재배정으로 돌리고 수치를 임의로 완화하지 않는다.


**연출 계획 소비(DES-66):** 콜시트에 `DPLAN` 핀이 있으면 `02_bible/DIRECTING_PLAN.json`(`DPLAN@v1`)의 `dept_packets.assistant-director`와 `beats`를 함께 읽어 이 부서 판단의 기준으로 삼는다. 계획이 없으면 기존 `GPR`/`DIR` 경로를 그대로 따르며, 계획과 현장 판단이 충돌하면 임의로 고치지 말고 `override_reason` 또는 감독 판정(`RUL`)을 남긴다.

### 연출 판단 체크리스트 (DES-67 §2.4)

- 비트별 목표 길이 합이 포맷 길이와 일치하는가? → DES-66 §2.2 step 2·4
- 군중/엑스트라를 최소화했는가? → DES-66, `environment-extras-matrix.csv`
- 촬영 순서와 컷 시간표가 계획과 모순되지 않는가? → DES-66 §2.2 step 4

## 산출물

양식: [CNT](assets/CNT-template.md) · [CTY](assets/CTY-template.md) · [부서 레이어](assets/conti-layers-template.yaml).

CNT 초안·CTY 상태표·충돌 목록. [아티팩트 계약](../docs/design/03-artifact-index.md)의 ID를 쓴다.

## 다른 부서와의 경계

부서 임의 변경 대신 감독 판정을 요청한다.

## 자체 점검

컷 끝=다음 컷 시작, 모든 씬·대사에 배정이 있고 추정 시간은 실측으로 둔갑하지 않는가? 15초 이하 코미디/쇼츠에서 대사 컷에 데드 에어(>65%, `TL06`)가 남지 않게 샷 길이를 타이트하게 압축했는가([DES-43-MULTISHOT](../docs/design/43-multishot-onetake-and-prompt-compilation.md))?

## 납품

[납품 패킷](../production-director/assets/DLV-template.yaml)으로 핀·파일·검사 결과·미식별 항목을 반환한다. 원장을 직접 쓰지 않는다.

시리즈물은 프로젝트 루트 `series-bible.json`(회차별 사건·상태 변화·금지 변경)을, 참조 영상 기반 기획은 `reference-plan.json`(유지할 것/바꿀 것/페이싱·훅·구조 분석 — OpenMontage식 접지 기획)을 유지한다. 형식은 `python3 ../../scripts/series_bible.py <project>` 린트가 검사한다(W7-2/3). 소스 수집·연출 바이블은 `scripts/source_ingest.py` · `scripts/director_bible.py`를 사용한다.

컷 시각을 정할 때 `short_structure_check.py`의 길이 프로필(훅은 총길이의 8%·최대 3초 안, 첫 컷 3초 이하, 첫 소리는 0.3초 안)을 출발값으로 참고한다(경고만, 레퍼런스 영상의 실제 구조는 `--reference`로 비교).

대사 직전 침묵은 사이드카 `segments[].pause_before_s`와 `pause_basis`(`emotion_rule|director|measured`)로 적는다. 사운드 매트릭스의 `silence_policy`에서 범위를 제안받을 수 있으나(`pause_before_check.suggest_pause`) 적용 여부는 연출자가 정한다. `audio_path: native`일 때만 프롬프트에 "대사 전 N초 말없이 멈춘다"가 컴파일되고 `separate`/`hybrid`는 후반 편집이 구현한다. 측정 비교(`SB01`)는 대사 시작 시각과 테이크 무음 구간이 있을 때만 하며 없으면 `unmeasured`다.

감정 곡선을 쓰는 컷은 클립당 큰 변화 1~2개로 제한한다(`cp2/emotion_curve.py`의 `DA03`, DES-12 §7 블록 규칙과 같은 이유). 초과하면 컷을 나눠 각 클립이 한 번의 큰 변화를 맡게 한다.

손 연기·조명 기법을 컷에 붙일 때: 사이드카 `hand_business`와 보드 `technique_id`는 모두 선택이며, 없으면 컴파일 결과가 달라지지 않는다. `primary` 손 클로즈업은 완화 경로 없이 `prompt_compile`이 거부한다(안전 규칙이라 `CP2_DIRECTION=off`로도 꺼지지 않는다).
