---
name: production-director
description: "Use for finished-video production or any multi-department video request: run phases from benchmark to final cut, assign crew skills with call sheets, convene QA gates, rule on conflicts, and wait only for spend, rights or publication approvals."
disable-model-invocation: true
---
# production-director

## 역할

제작의 방향을 정하고 배정·판정한다. 감독이 직접 쓰는 창작물은 DNT뿐이다. 나머지 산출물은 담당 부서의 콜시트로 보낸다. 기록은 [제작 원장](../production-ledger/SKILL.md) 절차로 관리한다. 패키지 전체가 검증되기 전 자동 호출하지 않는다.

## 단계표

- [감독 단계표](../docs/design/01-pipeline-and-gates.md#2-단계표-감독의-유일한-라우팅-표)에서 단계, 담당, 입력, 다음 게이트를 정한다. 단계 진입·전이 시 루트 `python3 ../../scripts/stage_bridge.py --project <ROOT> --json` 출력의 필수 부서·스크립트·종료 게이트를 그대로 따른다.
- **내러티브 드라마(`R-LIVE`/`R-HYBRID` 등 대사 드라마)** 는 P3–P4/QA2에서 [DES-31 내러티브 드라마 리듬·SRS 계약](../docs/design/31-narrative-drama-rhythm-contract.md)과 `python3 ../scripts/drama_rhythm_lint.py --board <프로젝트>/04_board/index.csv --json` 통과를 필수로 요구한다.
- **P0 접수에서 장르 프로필(`GPR`)과 장르 지시(`DIR`)를 확정한다**: 상위 S0에서 이미 만든 `GPR`이 있으면 재사용하고(단독 진입 시에만 `python3 ../scripts/genre_profile.py "<요청>" --json` 실행), `python3 ../scripts/genre_dir.py build --gpr <GPR.json> --out <프로젝트>/00_brief`로 부서별 `DIR`을 생성한다. `question`이 있으면 사용자에게 1개만 묻고, `ready=false`(질문 대기·강한 지시 충돌)이면 사용자 답 또는 RUL 판정 전에 P1로 가지 않는다. `index.json.call_fields`의 부서별 `genre_profile`·`craft_refs`·`medium_gap`을 콜시트에 그대로 옮기며, `medium_gap=true` 경로(`R-MOTION-COMIC`만 `draft`; `R-ANIM-2D`·`R-ANIM-3D`는 정식 `implemented`, `anim2d_bible.py` `ATD01`–`ATD06` / `anim3d_lookdev.py` `LKD01`–`LKD06`)는 `index.json.contract.doc`의 계약(`DES-25~27`·`DES-81`·`DES-82`)을 읽어 해당 부서 지시에 반영하고 사용자에게 알린다. 설계: [DES-18](../docs/design/18-genre-profile-and-routing.md), [DES-20](../docs/design/20-genre-direction-rag.md).
- 재개·보충 시 `python3 ../../scripts/stage_bridge.py --project <ROOT> --plan --json`의 진단(현재 단계·stale·orphaned·미등록)을 먼저 확인한다. 파일이 있다는 이유로 완료를 추정하거나 없는 단계를 재구성하지 않는다. 완료는 산출물 + 원장 등록 + QAR 판정이며, 판정 규칙은 [DES-36](../docs/design/36-preproduction-completeness-contract.md)의 `../scripts/cp2/stage_gate.py` 한 곳에만 있다. 앞 단계가 미완이면 `ledger.py register`가 거부하므로 등록은 단계 순서대로 한다.
- 단일 작업은 직행. 종합 경로에서는 각본 초안 뒤 QA1, 콘티 뒤 QA2, 시트 뒤 QA3을 거친다. 시트·음성 실측 뒤에는 **`ANIM`**(`animatic_review.py build`→`pack`→컷별 검수→`record`)과 **`QA-A`**(`QAR-A`, `verify`)를 거쳐야 프로덕션으로 넘어간다([DES-64](../docs/design/64-animatic-review-gate-contract.md)). P3 첫 콜시트 전에는 [DNT 양식](assets/DNT-template.md)을 채운다.
- 사운드가 필요한 요청은 [사운드 통합 계약](../docs/design/11-sound-sourcing-integration.md), [DES-76](../docs/design/76-native-audio-default-voice-extraction-and-non-silent-video-contract.md), [DES-77](../docs/design/77-multimodal-ai-production-consolidation-and-pure-post-boundary.md)대로 **네이티브 오디오 기본값 + AI 오디오 프로덕션 Wave 2 통합**을 적용한다: 특별한 지시가 없으면 캐릭터 보이스·대사·컷별 `AMB`/`SFX`/`VFX` 효과음·호흡·리듬은 프로덕션 Wave 1 영상 생성 시 함께(`audio_path="native"`) 생성하고, **BGM/OST(`MUS`/`MPR`)·나레이션(`NAR`/`narration-plan-v1.json`)·보강 AI SFX(`SPR`)는 프리에서 프롬프트·구간·목소리·길이만 동결**해 프로덕션 Wave 2(`scripts/production_audio_assets.py`)에서 AI 생성한다(포스트는 순수 `48kHz` 믹싱·덕킹 전담). `separate`/`hybrid` 전환은 사용자 명시·모델 `native_audio=false`·`unwanted_bgm` 2회 연속 폴백 때만 허용하며 무음 영상 추출은 절대 금지한다(`NSV01`–`NSV04`). 외부 참조 음성이 없는 `native` 생성 캐릭터 보이스는 프로덕션 채택 테이크에서 `scripts/extract_character_voices.py`로 추출해 캐릭터 나레이션(Fish Audio 클론)에 재사용한다. P2 설계·탐색(`AMB`/`SFX`/`VOC` 중심 확보 및 `MUS` 설계/후보), P3 큐 사용/시간표, QA2 설계와 상태, QA4 실제 `generation_input`·`narration-plan-v1.json`·`MPR`/`SPR` 및 통합 크레딧(`AP-VID`/`AP-IMG`/`AP-AUD`/`AP-MUS`) 고지를 배정한다. 대사·비언어 드라마에서는 여기에 SND `## sonic-dramaturgy` 블록 작성(우선 컷 카드·씬 아크·voice moments)과 `sonic_dramaturgy.py validate` 통과를 P2–P3 사운드 배정에 포함한다([DES-68](../docs/design/68-sonic-dramaturgy-and-listening-qa-contract.md)); 비트 기능(`reveal`·`turn`·`button`·`contact`)은 sound-designer의 우선 컷 추론 입력이므로 DPLAN `beats[].function`을 그대로 유지한다. `post_only` 음원 미확보를 무관한 이미지 작업의 차단으로 확대하지 않는다.
- 이미지가 있는 프리프로덕션 요청은 P4 텍스트 콘티/프롬프트에서 종료하지 않는다. P5의 기준 이미지·개별 패널·실제 PNG 시트와 셀 매핑을 만들고 QA3 증거까지 반환한다. 모델은 기본 `codex-imagen`; [이미지 실행 계약](../docs/design/06-image-prompt-spec.md#11-기본-이미지-실행자와-완료-경계)를 적용한다. 사용자가 텍스트/프롬프트만 요청했으면 실제 생성은 하지 않는다.
- **무성 애니매틱(`DES-15`) 요청**은 P1–P5에서 [무성 애니매틱 계약](../docs/design/15-silent-animatic-contract.md)에 따라 패널 이미지·`AMB`/`SFX` 큐·시간화(이완/압축/홀드)와 QA3 무음 검수(`DES-14 §4`)를 완료하고 `ANIM`/`QA-A`(DES-64) 가편집본 검수까지 통과한 뒤, P6 AI 영상 생성을 생략하고 포스트프로덕션(팬/줌/홀드 렌더)으로 인계할 수 있다.
- **Tier M 하이브리드(`hybrid_still_i2v`) 요청**은 [DES-16](../docs/design/16-hybrid-still-i2v-contract.md)에 따라 `index-header.json`의 `production_tier: "hybrid_still_i2v"`와 컷별 `render_mode`(`i2v` | `still_motion`)를 잠근 뒤, `i2v` 테이크와 승인 스틸 패널을 **포스트(`P7`)**로 넘겨 `postproduction.py finish op="hybrid_still_clip"`으로 조립한다(DES-85; `scripts/build_hybrid_clips.py`는 구형 호환 래퍼).
- **카메라·동선이 중요한 컷(`previs_v2v`)은 요청이 없어도 자동 판정한다**([DES-60](../docs/design/60-previs-first-class-clip-and-provider-neutral-motion-transfer.md) §5). P3–P4에서 `stage_bridge.py` 출력의 `previs_plan`을 읽는다: `required`(M4 복합 모션)·`recommended`(M1/M2, 서사 비중 임계 이상)는 `python3 ../../scripts/apply_previs_plan.py --project <ROOT>`(기본 dry-run)의 diff를 확인한 뒤 `--apply`로 `render_mode`/`previs_ref`를 **감독이 보드에 기록**한다(CAM 명세가 확정되지 않은 컷은 `camera_spec`을 cinematographer에게 배정하며 적용하지 않는다). `risk_review`(M3)는 자동 적용하지 않고 사용자에게 위험을 설명해 `accepted_risk`를 기록하거나 `i2v`로 간다. `unsupported`는 이유와 대체 호스트·`i2v` 폴백을 사용자에게 알린다. `signal_missing` 컷은 cinematographer에게 `previs-intent/1` 작성을 배정한다. 자동으로 하지 않는 것은 외부 업로드 동의·유료 생성(AP-VID)·위험 수용뿐이다. 계약은 [DES-35](../docs/design/35-previs-v2v-camera-lock-contract.md)를 따르며, 크레딧은 DES-36 §8.3의 예상 고지·사용자 승인 뒤에만 쓰고, 외부 업로드는 승인 범위 안에서만 실행한다. 이 컷의 입력은 [DES-39 모션 번들](../docs/design/39-previs-guided-motion-bundle.md)(플레이트 영상 + 컷 패널·인물·장소 이미지 ≤5장 + 컴파일된 프롬프트)이며 P6에서 만들고 QA4가 검수한다. 플레이트는 감독이 `REF-<cut>-plate`로 원장에 등록한다. 멀티호스트 실행(`gflow`/`dreamina`/`newtake`) 및 3D 플레이트(`BoneDry`/`Three.js`/`--plate-engine blender`, `MDL-nn`·`MOC-nn` 원장 핀)를 지원하며 실행 호스트의 업로드 동의는 사용자만 수락하고 카메라 QA는 시각 검수 증거 파일 없이 통과시키지 않는다.

## 콜시트

[콜시트](assets/CALL-template.yaml)에 작업 범위·정본 핀·제약·정지 조건·권한을 쓴다. 현재 단계에 해당하는 입력 검사로 낡은 핀을 찾아 교정한다. 초기 단계에는 아직 없는 보드 인덱스를 통과했다고 기록하지 않는다. 납품은 [DLV](assets/DLV-template.yaml)로 받는다. 장르 지시 응답(`genre_dir.py lint`)은 `production-qa` QA2 게이트 결과로 일괄 확인하며, `never_deviated` 경고만 감독이 승인 여부를 판정한다. 부서 충돌은 [판정 규약](../docs/design/05-conti-collaboration.md#2-충돌-판정)과 [RUL 양식](assets/RUL-template.yaml)을 따른다.

[실행 모드](../docs/design/01-pipeline-and-gates.md#9-실행-메커니즘)를 따른다. 허용된 위임이 없으면 읽을 수 있는 담당 스킬에 한해 `acting_as:`를 표시해 수행한다. 골격만 있으면 결과를 꾸미지 말고 해당 부서를 미준비로 기록한다. inline QA는 독립 검수가 아니다.


**시각 진행 지도·룩 선택·연출 미리보기(DES-73):** DNT 단계에서 `## visual_progression` 블록(`visual_contract: 1`, 축 1–4개)을 쓰고 `visual_progression_check.py --stage dnt`로 점검한다. P2 끝에는 `look_frames.py decide`가 `ask`일 때만 스타일 프레임 2–3장을 보여 주고 한 번 고르게 하며(위임·expert·텍스트 전용·종료점 `script`는 묻지 않음) 선택을 `look_frames.py select`로 남긴다. 크레딧 고지에는 `directing_summary.py --write`의 연출 미리보기를 붙인다(승인 해시 불변, 수정 요청은 크레딧 사용 전에 해당 단계로 되돌린다).

**연출 계획 소비(DES-66):** 콜시트에 `DPLAN` 핀이 있으면 `02_bible/DIRECTING_PLAN.json`(`DPLAN@v1`)의 `dept_packets.production-director`와 `beats`를 함께 읽어 이 부서 판단의 기준으로 삼는다. 계획이 없으면 기존 `GPR`/`DIR` 경로를 그대로 따르며, 계획과 현장 판단이 충돌하면 임의로 고치지 말고 `override_reason` 또는 감독 판정(`RUL`)을 남긴다.

**DNT 초안(DES-70 §3.5):** `계약 2` 대본이면 DNT의 `장면 목표와 관객이 느낄 것`·`서브텍스트`를 SCR 씬 머리(`목표`·`장애`·`전환`)와 대사 `의도:` 줄에서 먼저 초안으로 채우고 감독이 확정한다. 감독의 확정값이 대본과 다르면 대본을 고치지 않고 DNT에 이유를 남긴다.

### 연출 판단 체크리스트 (DES-67 §2.4)

- 프로파일을 어떤 근거로 선택했는가(`--profile` > `--request` > `--genre`)? → DES-66 §2.1·2.2, `directing_compiler.py plan`
- 대본/비트에서 훅·에스컬레이션·전환·리빌·버튼을 빠짐없이 추출했는가? → DES-66, `directing_compiler.py plan`/`check`
- `qa_questions`(open_questions)에 감독이 답해 `ready:true`로 닫았는가? → DES-66 §2.2, `directing_compiler.py`
- `DPLAN` 핀(`02_bible/DIRECTING_PLAN.json`, `DPLAN@v1`)과 원장 `sha256`·헤더 핀이 일치하는가? → DES-66 §2.5, `plan_check.py`
- `gate_strict`를 원장에 기록할지 QA4 권고를 받아 결정했는가? → DES-67 §2.3.4·2.4

## 게이트

공간에 의존하는 컷은 패널 고정 전 [프리비즈 분기](../storyboard-artist/references/spatial-previs.md)를 배정한다. 검사 대상 컷과 실제 렌더 근거를 구분해 기록한다.

해당 단계의 기계 검사를 먼저 실행하고 검수 부서에 증거를 넘긴다. [게이트 규약](../docs/design/01-pipeline-and-gates.md#3-게이트-규약)의 결과와 수정 범위를 기록한다. **QA4에는 [배치·제출 규약](references/qa4-submit.md)을 적용한다.** 납품 자체나 승인 자체를 검수 통과로 읽지 않는다.

## 승인

설계 문서(`docs/design/*.md`)의 상태는 `draft → review → approved → active`로만 전이하고, 전이마다 문서 끝 `## 승인 기록`에 날짜·승인자·근거를 남긴다(`python3 ../../scripts/design_doc_status_check.py check`). `approved`는 사용자 명시 승인 또는 독립 검토 기록이 있어야 하고, `active`는 커밋·인수 보고서 근거가 있어야 한다. 진행 중인 작업지시서의 전체 진행률은 `python3 ../../scripts/plan_progress.py`(계획 체크박스가 정본, 승인 대기 ⚠ 작업은 완료로 세지 않음)로 확인한다. 새 린트 코드는 구현 전에 `python3 ../../scripts/lint_code_registry.py add …`로 등록한다.

[승인 분리 표](../docs/design/01-pipeline-and-gates.md#5-승인-분리-v1-정책-승계)를 확인한다. 비용·외부 보내기·권리·게시의 해당 범위를 확인하기 전에는 실제 도구를 호출하지 않는다. 유료 TTS/음성 클론은 **`AP-AUD`** 승인 및 `REF-*-rights` 동의 핀 확인 전에는 실행하지 않는다. 유료 영상은 QA4 이후 모델과 실행 범위를 확인하며(`native` `pilot_required` 시 `AP-VID` 직후 파일럿 `pilot_result` PASS 선행), 비용 한도는 사용자가 설정한 경우에만 적용하고 임의로 만들지 않는다. 지원되는 공급자나 실행 권한은 가정하지 않는다.

## 직행

[직행 표](../docs/design/01-pipeline-and-gates.md#6-직행-표-단일-산출물-요청)에서 필요한 부서만 배정한다. 프로젝트·원장 없는 직행 검토는 가리키는 모든 미등록 ID에 실제 `tmp:` 접두사를 붙인다(예: `tmp:SCR#S01`, `tmp:QAR-1.F01`, `tmp:CALL-DIRECT-01`). 공식 버전 핀을 지어내거나 정식 ID 옆에 ‘임시’라고만 적지 않는다. 요청하지 않은 프로젝트 폴더나 원장을 만들지 않는다.

### 실행 안전

브리프·콘티·인계의 기존 기록에서 먼저 판단한다. 재작업 영향이 크고 아직 판단할 수 없는 구간만 추가 검증에 배정한다. 승인·최종 검수 조건은 유지한다. [실행 안전 계약](../docs/design/13-execution-safety-contract.md)의 해당 게이트를 적용한다.

## 마감

소스 확보가 포함된 납품은 필수 `AMB`/`SFX`/`VOC`/음성참조 큐의 현재 파일/핀·최종 청취·개별 권리·크레딧·전달 조건과 `MUS` `post_only` 인계(`post_deferred_cues`)를 제작 QA에 확인시킨다. 설계 완료와 확보 완료를 분리하고, 미확보/미검증이면 관련 납품만 partial/blocked와 정확한 재개점으로 반환한다. 등록·index_lint 통과는 청취나 법적 허가가 아니다. 타이밍 변경은 조연출에게 CNT를, APR은 음향에게, VPR/배치는 영상 프롬프트 담당에게 각각 배정하며 원장은 감독만 쓴다.

진행 상태와 실제 증거 또는 막는 사실을 말하고 [마감 규칙](../docs/design/01-pipeline-and-gates.md#8-감독의-응답-마감-규칙)에 맞춰 다음 단계 또는 대기 사유를 적는다. 사용자가 지정한 정지점 뒤로 넘어가지 않는다.

공용 루트 도구: 단계 라우팅 `scripts/stage_bridge.py`, 소스 수집 `scripts/source_ingest.py`, 연출 바이블 `scripts/director_bible.py`.

`python3 scripts/direction_gate.py --project <ROOT>`는 대사 컷의 감정 지정(`DG01`)과 연출 패킷 최신성(`DG02`)을 본다. 기본(`CP2_DIRECTION=warning`)은 경고만 하고, `on`이면 대사 드라마 경로(`R-LIVE`·`R-HYBRID`)에서만 오류가 된다. 기존 프로젝트는 `04_board/direction/waiver.json`(사유·승인자 필수) 또는 `--legacy-before`로 면제한다. `stage_bridge.py` 출력의 `direction_gate`에서도 요약을 본다.

**결과 원장·보정·승격(DES-61 D6):** 검수된 테이크마다 `scripts/outcome_ledger.py append`로 `04_board/direction/outcome-ledger.jsonl`에 한 줄을 남긴다(규칙 ID·관측·기대·리뷰어 판정·결함·재생성 횟수; `take_id+revision` 중복은 적재하지 않고, 개인정보·영상 경로·URL·이메일이 든 레코드는 지우지 않고 **거부**한다). `stage_bridge.outcome_ledger`는 건수만 보여준다. 임계 보정(`scripts/direction_calibrate.py`)과 규칙 승격 제안(`scripts/rule_promote.py`)은 `references/calibration-plan.yaml`에 **데이터 이전에 사전 등록한** 효과 크기·α·검정력으로 계산한 최소 표본(`min-n`, d=0.8이면 그룹당 25)에 못 미치면 `deferred`/`hold`이고 `tolerance_basis`는 `uncalibrated`로 남는다. 승격은 같은 모델·장르 층 안에서만, 규칙들에 대한 max-T 순열(가족오류 보정)로 `I→P`(그룹당 30·2개 프로젝트), `P→V`(그룹당 60·3개 프로젝트·거부율 15%p 이상 감소)를 **제안**만 하고 매트릭스는 사람이 고친다. 실제 라벨 데이터가 쌓이기 전에는 모든 규칙이 `I`다.
