---
name: production-qa
description: "Crew skill; production-director assigns at QA2 to QA-F gates, or user asks to review storyboard, sheet, prompts, takes or final cut against checklists."
disable-model-invocation: true
---
# production-qa

## 역할

단계별 제작 검수.

## 입력

게이트, 검수 대상 핀, 기계 검사 결과 및 실제 미디어.

## 절차

[컷 간 연결 계약](../docs/design/05-conti-collaboration.md#4-연속성-원장-cty)를 기준으로 QA2에서 선행 컷/상태 기준·진입/이탈·변화 근거를 대조한다. QA3에서는 관련 연결 패널을 함께 열어 확인하고 파일·해시와 관찰된 상태를 기록한다. 계약 누락은 영향 컷 수정 대상으로, 이미지 미생성은 시각 QA 미검증으로 구분한다.

**일관성 루프(DES-96):** `consistency/contract.json`이 있으면 QA1~QA4는 [일관성 검수와 루프](references/consistency-review.md)를 먼저 닫는다. 필수 항목은 residual·waiver로 넘기지 않는다.

[아티팩트 계약](../docs/design/03-artifact-index.md)의 해당 QA 체크리스트를 읽는다. QA2는 인덱스(`IX08`–`IX22`)·타임라인·**내러티브 드라마 시 [DES-31](../docs/design/31-narrative-drama-rhythm-contract.md) `drama_rhythm_lint.py`(`DR10` 포함) 및 `shot_grammar.py check-board`(`SG01`–`SG03`) 통과**를 본다. QA3은 [시트 파일과 검수 기록](references/qa3-sheet.md)을 대조한 후 실제 패널 가독성·연속성·**핵심 소품 불변성(`prop_invariance`)·머리 여백(`rlm_headroom_cropped` 금지)·감정 표정 일치(`rlm_expression_mismatch` 금지)·대사/감정 컷 샷 스케일 일치(`rlm_shot_scale_mismatch` 금지: 보드 `CU`/`MCU`/`OTS`가 실제 이미지에서 전신 풀샷으로 밀리면 반려)** 를 본다. QA-A는 `animatic_review.py verify`와 `06_animatic/review.json`을 대조해 렌더된 가편집본의 컷별 4축(`story_flow`·`rhythm`·`emotion_fit`·`legibility`) 판정·증거 해시·`QAR-A`의 `build_sha256`/`review_sha256` 핀을 본다([DES-64](../docs/design/64-animatic-review-gate-contract.md)); 실제 재생·프레임 열람 없이 통과시키지 않는다. QA4는 프롬프트(`L1`–`L33`, `VPC01`–`VPC07`)·배치(`PBG05`/`PBG06`)·`R-ANIM-2D` `anim2d_bible.py`(`ATD01`–`ATD06`, `ATD06` 패널 선밀도·채도)·`R-ANIM-3D` `anim3d_lookdev.py`(`LKD01`–`LKD06`)·모델과 의도·**2단계 보이스 락(재등장 화자 `custom_audio_clone=false` 시 `Voice-First Hybrid` 또는 파일럿 `F0` 검증)** 을 본다. QA5는 테이크(`non_silent_video_gate.py` `NSV01`–`NSV04`, 실효 무음 `-55 dBFS` 차단; `unwanted_bgm` 연속 2회 시 `separate` 자동 fallback·`voice_drift` **`check_voice_consistency.py` 실측 필수, Whisper 단어 일치만으로 통과 금지**·`rlm_expression_mismatch`/`rlm_headroom_cropped`/`rlm_shot_scale_mismatch`/`prop_invariance` 반려·컷 상태 연속성은 `scripts/cp2/state_lint.py <project>` 결과의 `rlm_actor_count_mismatch`/`rlm_prop_state_break`/`rlm_landmark_miss`/`rlm_position_jump`/`rlm_wardrobe_drift` 반려)를 본다. 파일이 없거나 재생하지 않으면 시각·청취 확인을 미검증으로 표시한다. 수정 대상과 영향 범위만 다시 검사한다.

[사운드 통합 계약](../docs/design/11-sound-sourcing-integration.md)에 따라 QA2에서는 큐 설계/용도(`MUS -> post_only`)/필수성/탐색·확보 상태를, QA4에서는 실제 `generation_input`(`AMB`/`SFX`/`AP-AUD` 승인 `VOC`/음성참조 `REF-CHR-*-voice`·`speech-video`·`REF-NAR-voice`, 등록 순서 `rights -> media -> review`)의 현재 파일·권리·청취·모델 입력/승인 근거를 대조하고 `post_only` `MUS`가 `generation_input`에 섞이지 않았는지 확인한다. 소스 확보 포함 납품은 프리 필수 `AMB`/`SFX`/`VOC`/음성참조 큐의 실제 파일/해시·기술 검사·최종 청취·개별 권리/크레딧·원본 전달 조건을 별도 확인한다. 미확인 소스는 2회 상한 뒤에도 ready로 승격하지 않는다. `post_only`의 미확보는 관련 소스 납품을 막을 뿐 독립 시각 QA를 막지 않는다. `index_lint`는 직접 참조 파일만 검사하므로 소스 원장의 증빙/리뷰 핀과 현재 바이트도 대조하고, 법적 판정/청취 관측을 기계 검사라고 부르지 않는다.

[보이스·음악·VFX 설계 계약](../docs/design/22-voice-music-vfx-design-contract.md)에 따라 QA2에서는 `VOC` 보이스 바이블(감정 폭·금지)과 `MUS` 모티프/스포팅/감정 곡선(`post_only`), `VFX` 필요 판정과 소싱 상태(소스 원장·개별 권리·미리보기 확인)가 있는지 설계 판정과 확보 판정을 분리해 대조한다. 캐스팅 후 보이스 청취 검수(일관성·감정 폭·구별성·가독성)는 실제 청취 없이 통과 처리하지 않는다.

소리 드라마투르기([DES-68](../docs/design/68-sonic-dramaturgy-and-listening-qa-contract.md))가 있는 프로젝트에서는: **QA2**에서 `python3 ../scripts/sonic_dramaturgy.py validate --project <ROOT> --route <경로>` 결과의 `SD01`–`SD10`·`SD13`·`SD15`를 본다 — 우선 컷 카드의 필수 필드, 참조 정합(보드·LOC·MSC·VOC), 큐 실재성, confirmed 상태의 compile 가능 여부. `CP2_SONIC_DRAMATURGY=warning`에서는 경고로 기록하고 strict에서는 오류다. **QA5**에서는 네이티브 오디오가 있는 우선 컷의 테이크 리뷰에 `sound_performance` 하위 판정(`event_accuracy`·`microtiming`·`acoustic_perspective`·`breath_voice`·`focus_match`·`native_usability`)이 기록됐는지 확인하되, compile이 없거나 `consumable:false`일 때 `not_applicable_no_compile`은 누락이 아니다. **포스트 QA/QA-F**에서는 `post/qa/listening-report-v1.json`의 존재와 `sonic_dramaturgy.py report` 결과(`SD11` coverage·`SD12` 열린 fail/conditional·`SD14` stale)를 본다 — 열린 `fail`/`conditional`이 있으면 완료로 보고하지 않으며, 기술 측정(seam·LUFS·coverage) 통과만으로 의미 청취 verdict를 대신 승인하지 않는다.

액션 구간이 있으면 QA2에서 `action_lint.py` 결과를 확인하고, QA3에서 실제 패널을 열어 위협 노출·일렬 타블로·인서트·공간 존 일치를 판정한다. lint 종료 0을 박진감 합격으로 기록하지 않는다([액션 연출 계약](../docs/design/12-action-direction-contract.md)).

QA3(패널)·QA-A(가편집본)·QA5(테이크)·QA-F(최종본)에서는 [비언어·무성 시각 서사 계약](../docs/design/14-nonverbal-visual-storytelling-contract.md) §4에 따라 **무음 검수(`silent_narrative_watched`: 소리·자막 끄고 1회 확인)** 로 공간·욕구/행동·지위 변화를 판정한다. 2개 이상 판독 불가이면 대사·자막 보강 대신 블로킹·스테이징·병치 수정을 지시한다.

QA2에서 부서 납품마다 `python3 ../scripts/genre_dir.py lint --index <프로젝트>/00_brief/index.json --dept <부서> --dlv <DLV> --text <산출물>`을 실행해 결과를 `QAR-2`에 첨부한다. 연재·에피소드물(`DES-17`)이면 `python3 ../scripts/serial_lint.py --project <프로젝트>`도 함께 실행해 `EP01`–`EP05` 결과를 첨부한다. 오류는 수정 지시 대상이고, 경고(`never_deviated`)는 감독 승인 여부를 확인할 항목이다. `reference_soft_untracked`는 reference/should/may 지시를 아직 soft conformance로 기록하지 않았다는 선택적 추적 경고이며 실패가 아니다. 통과는 준수의 증명이 아니다(응답 완전성·핀 일치·금지어 문자열 검사만 본다).

광고(`O-AD`)는 QA2·QA4에서 [광고 QA `ADQ-1..5`](references/ad-qa.md)를 추가로 확인한다(훅·브랜드 식별·클로징 정지·텍스트 후합성·표기·고지).

**미디어키트 반례 QA 가드(DES-98):** 패널·테이크·엔드카드 검수 시 [mediakit-qa-guards.md](references/mediakit-qa-guards.md)(`MKQ-01` 문자 누수, `MKQ-02` 시대 건축 불일치, `MKQ-03` 빈 배지·오타·템플릿 잔재, `MKQ-04` 보드↔렌더 동작 드리프트)를 대조한다.


**연출 계획 소비(DES-66):** 콜시트에 `DPLAN` 핀이 있으면 `02_bible/DIRECTING_PLAN.json`(`DPLAN@v1`)의 `dept_packets.production-qa`와 `beats`를 함께 읽어 이 부서 판단의 기준으로 삼는다. 계획이 없으면 기존 `GPR`/`DIR` 경로를 그대로 따르며, 계획과 현장 판단이 충돌하면 임의로 고치지 말고 `override_reason` 또는 감독 판정(`RUL`)을 남긴다.

### 연출 판단 체크리스트 (DES-67 §2.4)

- `directing_compiler.py check`·`plan_check.py`·`quality_gap.py check` findings를 처리했는가? → DES-67 §2.2·2.3·2.4, DES-61
- waiver의 사유·승인자·만료일이 유효한가? → DES-67 §2.2, DES-61
- `gate_strict` 승격을 QA4에서 권고하고 원장 기록 주체와 분리했는가? → DES-67 §2.3.4
- 리뷰 §11 자사 6편 median 기준선 정합을 검증했는가? → DES-67 §2.4, `reverse_analyze.py review-check`

### DQP findings·waiver·gate_strict 절차 (DES-67 B9)

1. QA4에서 `python3 scripts/quality_gap.py check --analysis <분석 JSON>`(또는 `--analysis-dir <DIR>`) `--profile genre-kb/profiles/<profile_id>.yaml --project <ROOT> --json`을 실행해 `quality-gap-v1`을 남기고 `DQP-01..09` findings를 `QAR-4`에 복사한다.
2. `unmeasured`·`optional_unmeasured`·`reference_only`를 통과로 계산하지 않는다. 빈 입력의 `assessment:"unmeasured"`·`NOT pass`와 `DQP-09` 경고를 그대로 기록한다.
3. waiver는 `[{id, metric, reason, approved_by, expires_at}]` 형식과 만료·미등록 metric을 확인한다(무효 waiver는 `DQP-06` error). waiver 사유가 해당 지표 밴드 이탈을 실제로 정당화하는지 판단한다.
4. `gate_strict=false`(기본)에서는 `DQP-01..04/07/08` warning을 검토 기록으로 남기고, `gate_strict=true` 승격이 필요하면 QA4에서 **권고만** 남긴다. 원장 `ledger.json` 최상위 `gate_strict: true` 기록은 `production-director`가 한다(DES-67 §2.2·2.3.4).
5. QA5 리포트에는 최종 MP4/프록시의 `quality-gap.json` findings와 waiver 검토를 복사하고, `stage_bridge.py`의 `strict_gate_commands` 실패(exit 2 포함)를 통과로 처리하지 않는다.

## 산출물

양식: [QAR](assets/QAR-template.md).

QAR: 증거, PASS/REVISE/RETHINK, 수정 지시, reviewer_mode. [아티팩트 계약](../docs/design/03-artifact-index.md)의 ID를 쓴다.

## 다른 부서와의 경계

직접 수정하거나 승인·제출하지 않는다. 인라인은 독립 검수가 아니다.

## 자체 점검

기계 검사 통과와 제작 판정, 실행 승인, 실제 검수 증거를 분리한다.

### 실행 안전

계획 대응과 실제 재현을 분리한다. 시험이 필요한 구간은 검수 전 확장을, 최종 파일은 필요한 시청·청취 증거 없이 승격을 차단한다. [실행 안전 계약](../docs/design/13-execution-safety-contract.md)의 해당 게이트를 적용한다.

## 납품

[납품 패킷](../production-director/assets/DLV-template.yaml)으로 핀·파일·검사 결과·미식별 항목을 반환한다. 원장을 직접 쓰지 않는다. 공용 도구: 얼굴/음성/크레딧 게이트 `scripts/face_gate.py` · `scripts/voice_gate.py` · `scripts/credit_spend.py`, 프리비즈 스틸 검수 `../scripts/previs_v2v/review_stills.py`.
