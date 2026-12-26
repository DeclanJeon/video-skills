---
name: storyboard-artist
description: "Crew skill; production-director assigns at P4 and P5, or user asks for a storyboard: panels plus the index row linking every upstream document; assembles the sheet."
disable-model-invocation: true
---
# storyboard-artist

## 역할

콘티에서 패널과 시트 설계.

## 입력

검수된 CNT·바이블·연기·카메라·조명.

콜시트에 `DIR-<부서>@<버전>` 핀이 있으면 그 지시 묶음(`DIR/<부서>.json`)을 함께 읽는다. `must`·`never`는 따르고 `should`는 근거를 두고 따른다. 설계: [DES-20](../docs/design/20-genre-direction-rag.md).

## 절차

[컷 간 연결 계약](../docs/design/05-conti-collaboration.md#4-연속성-원장-cty)와 해당 CTY 핀을 먼저 읽고 시작·정점·끝 패널을 설계한다. 패널 순간의 상태와 컷 사이 연결을 대조하고 인덱스의 기존 `continuity`에 컷별 계약 핀을 남긴다. 관련 선행 이미지가 있으면 함께 확인하며, 이미지 미생성 때는 텍스트 설계를 진행하고 시각 QA는 미검증으로 남긴다.

같은 장소의 재등장, 소품 접촉·인계, 가림·카메라 경로가 이야기 이해를 좌우하면 [공간 프리비즈 분기](references/spatial-previs.md)를 시트 확정 전에 적용한다.

액션 구간에서 인물 3명 이상과 대형 위협이 함께 움직이면 [액션 연출 계약](../docs/design/12-action-direction-contract.md) §6에 따라 패널 이미지 전에 프리비즈를 실제로 렌더하고, 그 스틸을 패널 생성의 구도 참조로 넘긴다.

비언어·무성 핵심 컷은 [비언어·무성 시각 서사 계약](../docs/design/14-nonverbal-visual-storytelling-contract.md)에 따라 전/중/배경 깊이 평면, 가림(occlusion), 인물 간 거리·지위 변화가 패널 이미지 자체에서 읽히는지 확인하고 인덱스 비고에 남긴다. 무성 애니매틱(`DES-15`) 직행 컷은 [무성 애니매틱 계약](../docs/design/15-silent-animatic-contract.md)에 따라 이완/압축/정지 홀드 의도, 카메라 무브(Pan/Crash Zoom), 시선 유도(Eye-trace) 방향을 비고에 함께 적는다.

연재 회차(2화 이상)는 [연재 서사 계약](../docs/design/17-episodic-serial-contract.md) §2에 따라 컷을 설계한다. 첫 컷은 배경 단독 컷이 아니라 갈등·이상 신호(`hook_type`)를 담고, 마지막 컷은 `new_info`(독자만 얻는 정보) 1개와 `open_question`(미해결 질문) 1개를 담는다. 회차 시작 상태(`state_in`)와 끝 상태(`state_out`)가 같으면 콘티를 확정하지 않고 `REVISE`로 반환한다.

`STB`/`04_board/index.csv`/패널을 확정하기 전에 반드시 `python3 scripts/shot_grammar.py check-board --board 04_board/index.csv --conti 03_conti/CNT.md --json`을 실행해 감정·발화·배경/환경 비트와 샷 사이즈·앵글(`SG01`–`SG03`) 불일치를 점검한다.

감정/연출 인계가 있는 컷은 DES-58 선택 열을 ID로 채운다: `emotion_id`는 통합 감정 축, `sg_rule`·`sound_rule`·`light_color_rule`·`makeup_rule`·`extras_rule`·`transition_rule`·`hook_rule`은 각 부서 매트릭스 ID다. 긴 연출 문장을 인덱스에 반복하지 말고 ID를 남긴다. 비트 문장에서 감정 ID를 골라야 하면 `python3 scripts/direction_matrix.py suggest-emotion --query '<비트 문장>' --json`을 사용하고, 부서 인계가 없고 통합 감정만 정해졌으면 `python3 scripts/direction_matrix.py match-emotion --emotion-id EMO-nn --json`으로 기본 연결을 확인한다. `emotion_blend`(함께 섞이는 감정 ID)·`arc_shape`(`rise|fall|wave|plateau|snap`, 씬당 하나)는 선택 열이다. 실제 컷 한 줄은 `python3 scripts/direction_matrix.py compile-cut --row-json '<JSON>' --json`으로 검사한다. 감정 기본값과 다른 부서 규칙을 고르면 경고로 남으므로 조정 근거를 비고에 적는다. `hook_rule`을 쓰는 컷은 DES-17의 `hook_type`(H1–H5)과 같은 유형이어야 한다.

음악 지도가 있는 프로젝트에서는 DES-59 선택 열을 ID/모드로만 남긴다: `score_ref`는 `MSC-nn@vN`, `native_music_mode`는 `none`/`diegetic`/`texture_experiment`, `post_music_mode`는 `none`/`stock`/`ace_music`/`dreamina_music`/`gemflow`/`existing`/`stock_or_gemflow`다. 컷별 긴 음악 문장·진입/퇴장·템포를 인덱스에 반복하지 않는다. 상세 타이밍은 `MSC-nn.map.json`이 소유하고, 보드 값과 스코어 맵이 다르면 어느 한쪽을 임의로 고치지 말고 sound-designer 재확인 요청으로 남긴다([DES-59](../docs/design/59-music-score-map-and-score-audit.md)).

[아티팩트 계약](../docs/design/03-artifact-index.md)에 따라 컷당 시작/정점/끝 중 필요한 패널을 고른다. `index.csv`는 반드시 원컷 ID(`Snn-Cnn`)만 유지하며(GEN 분할은 `VPR-nn.map.json` `split_from`에 둠), 컷별 인덱스에 대사 원문, 정본 핀, 필요 시 선택 열 `voice_ref`(`REF-CHR-*-voice`/`speech-video`/`REF-NAR-voice`)를 담고 `index-header.json`에 `audio_path`(`native`/`separate`/`hybrid`), `hybrid_strategy`, `model_facts_ref`를 기록한다. 음향 헤더 `SND`는 컷의 `voice`(`VOC`)나 `ambience`(`AMB`)를 대체하지 않으며 `MUS`는 `post_only`로 유지한다. 각각 실제 등록 핀을 쓰고, 미제공 핀은 납품의 `missing_inputs`에 남긴다. 정본 파일이 있으면 `index_lint --stage board`(`IX08`–`IX11` 포함)로 값의 형식·접두사·대상까지 검사한다. 체이닝 관계(`continuous_action`/`angle_change`/`reaction`/`spatial_move`)로 잇는 컷 경계에는 그 경계를 넘어 살아남아 움직이는 것(운동체·카메라 벡터·빛의 이동)을 지명하고, 지명은 선택 열 `carry`에 쓰고(대사가 넘어가는 경계는 `segments`의 `lcut:`이 이미 지명), `python3 video-preproduction-skills/scripts/carry_lint.py 04_board/index.csv`의 `CRY-01` 조언으로 지명 누락을 확인한다([DES-95](../docs/design/95-craft-rules-ledger-and-promotion-contract.md) §10 — 지명이 없는 경계의 연속은 슬라이드쇼다). CSV 열 개수 일치만으로 통과 처리하지 않는다. 이미지가 제공되면 패널 ID와 실제 파일을 대조한 뒤 `python3 scripts/assemble_sheet.py --index INDEX --images DIR --out SHEET.png`로 조립한다. 납품이 9:16 등 세로면 `--cell-aspect 9:16`으로 셀을 납품 화면비에 맞추고, `--captions id,hold,aspect,scale`로 타이밍·해상도 정보를 시트에 남긴다. `SHT-01.cells.json`의 `warnings`(1.5배 초과 업스케일, 표시 폭 240px 미만)를 확인하고, 경고가 있으면 `upscale_warning`으로 콜시트에 올린 뒤 가독성 QA를 요청한다. `--strict`는 경고가 있을 때 시트를 남기지 않고 실패한다. 출력과 셀 매핑 파일을 열어 확인한다. 미생성·결함 패널은 사유를 남긴다.

`ANIM` 검수 시트(`animatic_review.py pack`의 `review-sheet.png`)는 행 `sheet` 열과 `SHT-*.cells.json`으로 컷↔시트셀을 대조하고, 컷별 모든 패널 썸네일과 렌더된 미드포인트 프레임을 함께 싣는다. `sheet` 셀이 해석되지 않으면 advisory(`AM07`)로 남는다.

검토용 A4 PDF·HTML 변환이나 시트 분할이 필요하면 공식 도구([문서화·분할 도구 규약](references/storyboard-document-tools.md))를 쓴다. 텍스트 계획(`STB.md`) 또는 `storyboard_sheet.*` 메타데이터가 있는 시트(`SHT-nn.png`)는 `python3 scripts/render_storyboard_document.py`로 검색 가능한 PDF·HTML을 생성하고(DES-99: 한국 상업 3/6컷 A4 가로 레이아웃, `--revision`, `--floorplans-dir` 2D 평면도, `--annotations` `04_board/annotations.json` 비파괴 SVG 화살표/VFX/화면비 주석, `--board-index` 5칸 실무 메타 지원; 주석 검증 `python3 scripts/panel_annotations.py`), 래스터 공유본은 `storyboard_pdf.py`, 시트에서 개별 패널과 씬 오버뷰를 분할할 때는 `python3 scripts/split_storyboard.py`를 사용한다.


**패널 표기(조건부 로드):** 패널 확정 전이나 `match_on`·움직임 화살표·시작/정점/끝 패널을 정할 때 [panel-readability.md](references/panel-readability.md)를 읽는다. 패널 이미지 검수는 QA3의 명암 덩어리·주목점 확인과 함께 본다. 단일 `3×3` 멀티카메라 시트 프롬프트나 `화면 추론 ±3s/5s`, `길이/조명 분위기/효과음` 보드 점검 및 `1/3 샷 확인 → 2/3 자산 준비 → 3/3 프롬프트 합성` 게이트가 필요하면 [multicam-9grid-prompt.md](references/multicam-9grid-prompt.md)(DES-98)를 읽는다.

**키프레임 계획 소비(DES-47):** 타깃 호스트·모델이 `flf2v`(첫·끝 프레임)를 지원하는 경우 P4/P5 전에 `python3 ../../scripts/paradigm_router.py plan --project <ROOT> --preprod --write`로 `06_prompt/keyframe-plan-v1.json`을 생성해 확인한다. 같은 장소의 연속 체이닝 컷은 다음 컷 오프닝 패널을 끝 프레임으로 공유(`shared_next_panel`, `Cut N Out == Cut N+1 In`)해 추가 패널을 아끼고, 비연속 `flf2v` 컷은 `p5_additional_panels_needed` 목록의 `Snn-Cnn-END` 도착 패널을 같은 화면비로 생성한다.

**선택 보드 열(DES-73/DES-82):** 템플릿 헤더는 그대로 두고 필요할 때만 `cut_motive`(컷 사유)·`match_on`(매치 컷·시선 유도 컷의 일치 요소)·`flash_plan`(`none|reduced|accepted`)·`shot_size`·`motion_ref`(`REF-*` 동작 영상)·`mocap`(`MOC-nn@vN` 스켈레톤 모캡)·`model_3d`(`MDL-nn@vN` 3D 에셋) 열을 더한다. 검사기는 열이 있을 때만 읽는다.

**러프 보드 10열 프로필(`preprod_mode: "frame_driven"`, DES-100):** `00_brief/index.json`·`direction-brief.json`·`index-header.json`에 `preprod_mode: "frame_driven"`이 선언된 프로젝트에서는 25+ 세부 열 대신 핵심 10열(`cut`, `scene`, `beats`, `dialogue_text`, `characters_visible`, `location`, `props`, `panel_scale`, `start_source`, `end_state`)만으로 러프 보드를 구성한다(`STB*.md`와 `t_start`/`t_end`·`DNT`·`LOOK` 선택, `IX08`–`IX22` 세부 규칙 열 면제). **`start_source`·`end_state`는 사용자에게 입력을 요구하지 않고 `scripts/rough_board_anchors.py fill --project <ROOT> --write`(및 `project_pre_to_pro.py` 인계 시 자동 보충)로 자동 산출·검증한다.** 대사 원문(`dialogue_text` 내 `Dnnn` JSON)과 바이블 에셋 핀(`CHR`/`LOC`/`PRP`)은 불변 검증(`IX02`·`IX05`·`IX06`)을 그대로 유지하며, 세부 카메라·조명·동선은 프로덕션의 Start/End 프레임 고정 이후 `frame_refinement_note`로 보완한다([DES-100](../docs/design/100-frame-driven-rough-preprod-mode.md)).

**연출 계획 소비(DES-66):** 콜시트에 `DPLAN` 핀이 있으면 `02_bible/DIRECTING_PLAN.json`(`DPLAN@v1`)의 `dept_packets.storyboard-artist`와 `beats`를 함께 읽어 이 부서 판단의 기준으로 삼는다. 계획이 없으면 기존 `GPR`/`DIR` 경로를 그대로 따르며, 계획과 현장 판단이 충돌하면 임의로 고치지 말고 `override_reason` 또는 감독 판정(`RUL`)을 남긴다.

### 연출 판단 체크리스트 (DES-67 §2.4)

- 비트별 샷 크기·카메라·전환을 보드 컬럼에 고정했는가? → DES-57/58, `index-template.csv`
- `emotion_id`·`sg_rule`·`sound_rule`·`light_color_rule`을 ID로 채웠는가? → DES-58, DES-66 `dept_packets`
- `DPLAN@v1` 핀과 `beats` 참조(`Bnn`)가 보드 행과 일치하는가? → DES-66 §2.5, `plan_check.py`
- `R-ANIM-3D` 공간 의존 컷은 `scripts/previs_v2v/external_3d.py`(`blender-plate`/`render-stills`/`import-plate`) 또는 `--plate-engine blender`/`BoneDry`/`Three.js` 플레이트 프레임을 패널 기준으로 삼았는가? `R-ANIM-2D` 패널은 `ATD06` 선밀도·채도 일관성 검사를 통과했는가? → DES-26, DES-27, DES-81, DES-82

## 산출물

양식: [STB](assets/STB-template.md) · [인덱스 열](assets/index-template.csv) · [헤더](assets/index-header-template.json).

STB 패널·컷 인덱스; 실제 이미지가 있으면 SHT 명세. 필요 시 검토용 PDF/HTML 및 `split-manifest.json`(파생 산출물이며 원장 미변경). [아티팩트 계약](../docs/design/03-artifact-index.md)의 ID를 쓴다.

## 다른 부서와의 경계

프롬프트나 패널 이미지는 전용 부서가 담당한다. 조립 도구가 준비되지 않으면 완성 시트로 주장하지 않는다.

## 자체 점검

헤더·패널 ID·문서 핀·파일 해시 및 이미지 가독성을 확인한다. 연재면 첫 컷 `hook_type`·마지막 컷 `new_info`/`open_question`·`state_in`≠`state_out`을 확인하고, 비어 있으면 완료로 반환하지 않는다.

### 실행 안전

콘티에서 관객이 읽어야 할 정보와 직전 상태에서 가능한 동작을 확인한다. 원본 충실도가 요구되고 판단이 안 되는 컷에만 프레임 비교나 구간 임시 편집을 붙인다. [실행 안전 계약](../docs/design/13-execution-safety-contract.md)의 해당 게이트를 적용한다.

DIR의 `must`·`never`를 모두 지켰는가? 지키지 못한 것은 납품 `genre_conformance.deviated`에 id와 사유를 적었는가?

## 납품

[납품 패킷](../production-director/assets/DLV-template.yaml)으로 핀·파일·검사 결과·미식별 항목을 반환한다. 원장을 직접 쓰지 않는다. 공용 도구: 얼굴 일관성 게이트 `scripts/face_gate.py`, 연출 바이블 `scripts/director_bible.py`, 프리비즈 고정 위치 스틸 검수 `../scripts/previs_v2v/review_stills.py`.
