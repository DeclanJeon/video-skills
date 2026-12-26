---
name: video-prompt-engineer
description: "Crew skill; production-director assigns at P6, or user asks to turn a storyboard into timeline AI video prompts: 8-block prompts, generation grouping, sidecars. Also learns patterns from reference prompts."
disable-model-invocation: true
---
# video-prompt-engineer

## 역할

시트에서 생성 배치와 프롬프트.

## 입력

검수된 인덱스·시트·SCR·모델 증거.

콜시트에 `DIR-<부서>@<버전>` 핀이 있으면 그 지시 묶음(`DIR/<부서>.json`)을 함께 읽는다. `must`·`never`는 따르고 `should`는 근거를 두고 따른다. 설계: [DES-20](../docs/design/20-genre-direction-rag.md).

## 절차

[영상 명세](../docs/design/07-video-prompt-spec.md)의 8블록으로 컷과 비트를 기술한다(총 길이 ≤ 15초 다중 샷 원테이크에서 `omni-1.2-flash` 등 `r2v` 모델이 가용하면 `prompt_profile: multishot_compact` + 1 GEN `r2v`를 우선 검토, [DES-43-MULTISHOT](../docs/design/43-multishot-onetake-and-prompt-compilation.md)). **DES-76 네이티브 오디오 기본값:** 별도 지시가 없으면 `audio_path="native"`가 기본값이며, 각 샷의 `B5` 본문에 현장음(`AMB`)·`SFX`·`VFX` 효과음·인물 호흡(`Sound:`)과 BPM/템포 리듬(`Rhythm:`)을 직접 넣어 영상과 함께 동시 생성한다. `NAR`(나레이션) 대사는 영상 발화(`B5` 대사 줄)에서 분리해 `06_prompt/narration-plan-v1.json`으로 **프로덕션 Wave 2**(`scripts/production_audio_assets.py`) AI 합성에 넘기고(포스트는 `48kHz` 믹싱·덕킹만 담당) 해당 컷 영상은 무음이 아니라 호흡·룸톤·효과음을 `native`로 생성한다. 외부 참조 음성(`REF-CHR-*-voice`/`speech-video`)은 `voice_references` 및 `@Audio`/`@Video` 슬롯으로, 보드 `motion_ref`(`.mp4`/`.mov` 비디오만; `.bvh`/`.fbx`/`.glb` 스켈레톤 모캡은 `previs_v2v` 플레이트 경유)는 `videos` 슬롯·`upload_order('video')`로, 참조 음악(`REF-MUS-*`)은 `music_rhythm_ref`(`excludes: [bgm]`) 및 리듬 지시로 자동 결속한다. `R-ANIM-3D`는 `02_bible/LOOKDEV.json`(`LKD02`/`LKD05`)·`PIN_PILL_ANIM3D_GUARDS`를, `R-ANIM-2D`는 `02_bible/ANIM2D_BIBLE.json`(`ATD02`/`ATD05`, 리미티드 타이밍·3단계 입모양 플랩)·`PIN_PILL_ANIM2D_GUARDS`를 사용한다. `non_silent_enforced=true` 패킷에서 `silent`/`no audio`/`무음 컷` 지시는 `VPC07`로 차단된다. 각 대사는 현재 SCR 원문을 인용하고 화자·위치·전달(**`emotion_tag` + `facial_action` 및 긴장 씬 미소 금지**)을 분리한다. `production_tier == "hybrid_still_i2v"`인 경우 `render_mode != "still_motion"`인 `i2v` 컷에만 `GEN`/`VPR`을 발행하고 `prompt_batch_check.py`로 스틸 컷 포함 전체 타임라인 분할을 대조한다. `audio_path`(`native`/`separate`/`hybrid`, `hybrid_strategy`)별로 B6를 작성하며 전 경로 B1–B8에서 비다이제틱 BGM/OST 생성 지시를 금지한다(`L21`, `diegetic` 예외만 사이드카 `diegetic_music` + `"no background score/BGM"` 병기). `onscreen: false` 세그먼트는 한/영 억제 문구(`L4`), `native`/`hybrid` 발화 컷에 참조 음성이 있으면 사이드카 `voice_references`를 전 패킷 동일 해시로 결속한다(`L22`, `PBG05`). GEN 로컬 시간과 전역 오프셋을 분리하고 분할 시에는 사이드카 `split_from`으로 원컷 `Snn-Cnn`을 가리키되 진행 중인 `Dnnn` 대사 중간 절단을 금지한다(`PBG06`). 한 GEN 안에서 대사가 다음 컷으로 넘어가는 L컷(보드 `lcut:Dnnn>Snn-Cnn`)은 대사가 시작되는 샷의 세그먼트에 한 번만 배정하고, 이어지는 각 샷에는 사이드카 `continues: ["Dnnn"]`로 표기한다(직전 샷이 그 대사를 갖고 보드에 lcut 링크가 있어야 함, `PBG03`; 말속도 `L3`는 마지막으로 이어지는 샷 끝까지로 잰다). 공통 해시를 원장에 핀하고 `prompt_batch_check.py`로 전체 배정을 대조한다.

액션 구간의 B5는 [액션 연출 계약](../docs/design/12-action-direction-contract.md) §7 블록 형식(블록당 카메라 1개·사건 동사 1–2개·결과 상태)으로 압축하고, 길게 쓰는 것은 불변 규칙에 한정한다. 다중 비트·시퀀스 제출문은 필요 시 `prompt_profile: action_timeline`과 `provider_dialect`(`seedance`·`flow_r2v`·`kling` 등) + `refplan` `slot_index`를 지정해 컴파일하며, 단일 참조 슬롯 3인 이상 과밀(`L29`), 한 손 소품 지시 시 반대쪽 손 상태 누락(`L30`, 양손 소품 복제 방지), 공급자별 외부 실사 얼굴 검수·액션 안전 필터 제약을 사전에 반영한다([DES-45](../docs/design/45-action-prompt-compilation-and-slot-dialects.md)).

`render_mode: previs_v2v` 컷의 V2V 프롬프트([DES-35 §5.1](../docs/design/35-previs-v2v-camera-lock-contract.md))는 장소·재질·조명·인물 외형을 승인된 `CHR`/`LOC`/`PRP` 시트에서 가져오고, 카메라 무빙·프레이밍·체형·자세·동작·**방향(facing)**을 원본과 같게 유지하며 다른 인물·사물 추가와 컷 분할을 금지하는 문장을 반드시 넣는다. 이런 컷은 GEN 패킷에 넣지 않는다. **프롬프트를 손으로 쓰지 않는다**: 컷 디렉터리에 [`bundle-input.json`](../docs/design/39-previs-guided-motion-bundle.md#52-번들-입력-bundle-inputjson-video-prompt-engineer가-작성)(피사체의 방향·동작 의도, 외형 문장, 위험 표지)과 그 GEN의 `refplan.json`(컷 패널은 `start_continuity`, 인물·장소·소품은 해당 역할, 플레이트는 `camera_motion`으로 `delivery: reference`)을 쓰고, `../scripts/previs_v2v/pipeline.py --stage bundle`이 이미지 슬롯(≤5)을 고르고 프롬프트를 컴파일·린트한다(멀티호스트 `gflow`/`dreamina`/`newtake`, `--plate-engine bonedry|threejs|blender`, [DES-39](../docs/design/39-previs-guided-motion-bundle.md)·[DES-81](../docs/design/81-previs-multihost-3d-bridge-and-anim3d-production-maturity.md)·[DES-82](../docs/design/82-anim2d-production-maturity-mocap-bvh-and-3d-asset-pre-to-pro-wiring.md)). 이미지는 정적이라 외형만 정하고, 모션은 프리비즈 영상이 정하며, 프롬프트는 둘을 묶는 말이다.

대사 없는 `native` 컷의 B5에는 "nobody speaks" 같은 부정 지시만 쓰지 않고 소리 원인(빗소리·발소리·식기 소리 등)을 긍정 서술한다(`L23`). 접합 관계가 체이닝이면 직전 컷의 `end_state`를 이 GEN의 시작 상태 문장으로 쓰고, 시작 참조는 직전 채택 테이크의 끝 프레임을 기본으로 한다(`start_source`). `Action:` 줄은 관찰 가능한 행동 문장으로 쓴다(`L24`). 붙이는 참조는 `{ref, role, imports, excludes}`로 선언하고 `cp2.references.render_reference_statements()`가 만든 "…에만 쓰고 …는 복사하지 않는다" 문장을 B2에 그대로 넣는다. `excludes`가 빈 참조는 과적용을 부르므로 차단된다(`L25`). 음성을 쓰지 않는 참조는 `audio: strip`이며 목소리 근거로 겸용할 수 없다(`L26`). 직전 컷 꼬리 구간을 이어받을 때는 끝 프레임 1장이 아니라 `attach: prev_tail_video` + `window.from_tail_s >= 3` + `loop_ban`을 쓴다(`L27`).

GEN마다 재료별 전달 방식 계획 `VPR-nn.refplan.json`([템플릿](assets/refplan-template.json))을 함께 낸다: 캐릭터·장소·의상·소품·조명·음성·환경음마다 `reference`(자산 업로드)/`text_anchor`(정본 문장 그대로)/`model_native`(자산 없이 모델 표현, 이유 필수)/`not_applicable` 중 하나를 프리에서 정한다. 슬롯이 모자라면 CHR·LOC·SET은 강등하지 않고 GEN을 컷 경계에서 나누거나 모델·모드를 바꾼다. 사이드카 `references`·`voice_references`와 같은 집합이어야 하며 `scripts/refplan_check.py`(RP0–RP6)를 통과해야 한다([DES-37](../docs/design/37-generation-manifest-and-reference-plan.md)). `MUS`는 항상 `not_applicable`이다. 보드의 2개 이상 컷에 나오는 `PRP`는 `hero` 표시 없이도 `reference`(역할 `prop_state`)여야 하고, 기준 이미지가 없으면 직접 만들지 말고 감독에게 P5 보강을 요청한다(RP4).

프로젝트에 DES-59 `MSC-nn.map.json`이 있으면 `music-score-compile/1` 산출물의 `native_clauses`만 읽는다. B6에 반영할 수 있는 것은 `mode: "diegetic"` 절뿐이며, 사이드카 `diegetic_music`과 `"no background score/BGM"` 병기 규칙을 그대로 지킨다. `post_deferred_cues`와 `mpr_briefs`는 영상 생성 프롬프트로 복사하지 않는다. `texture_experiment`는 명시적 승인이 있어도 v1의 일반 프롬프트 절로 컴파일되지 않으므로, 이를 손으로 비다이제틱 음악 지시로 바꿔 쓰지 않는다([DES-59](../docs/design/59-music-score-map-and-score-audit.md)).

프로젝트에 `sonic-dramaturgy-compile/1`(`04_board/direction/sonic-dramaturgy-compile.json`, `consumable: true`)이 있으면 우선 컷의 `prompt_audio_clause`를 B6 후보로 소비한다([DES-68](../docs/design/68-sonic-dramaturgy-and-listening-qa-contract.md)). 규칙: ① 사람이 쓴 기존 오디오 서술을 덮어쓰지 않고 예산 안에서 병합한다 ② `lead_ms`·`tolerance_ms` 같은 프레임 정밀 타이밍은 모델 사실이 통제를 확인하지 못하므로 프롬프트에 넣지 않는다(`post_brief` 전용) ③ "no speech/no music" 같은 부정 제약은 해당 모델이 부정 명시를 지원한다는 사실이 있을 때만 포함하고, 없으면 긍정 서술만 남긴다 ④ 비다이제틱 BGM 생성 지시 금지는 여기서도 그대로다 — compile 절에 music 제거가 있으면 "음악을 만들라"가 아니라 긍정 물리음 서술로만 반영한다 ⑤ compile이 `consumable: false`이면 아무것도 소비하지 않는다. `CP2_SONIC_DRAMATURGY=off`에서는 compile 자체가 만들어지지 않으므로 기존 출력과 동일하다. ⑥ **attach 시점은 P6 프롬프트 컴파일뿐이다** — `direction_compile attach`는 VPR sidecar에 쓰고 생성 매니페스트(GMF)가 그 해시를 고정하므로, 생성이 시작된 뒤에 attach하면 freeze가 깨진다. 이미 `gen/`이 진행 중인 에피소드에 소급 attach하지 않는다(EP11 파일럿 확인); 그 경우 compile의 `take_expectations`·`post_brief`는 테이크 리뷰와 포스트에서 그대로 소비한다.

광고(`O-AD`)는 [광고 AI 약점 회피](references/ad-ai-avoidance.md)를 프롬프트 단계에 반영한다: 클립 길이=리듬, 얼굴 비노출 구도, 로고·카피는 프롬프트에 쓰지 않고 후합성([DES-40](../docs/design/40-ad-blueprint-contract.md) §6).


**연출 계획 소비(DES-66):** 콜시트에 `DPLAN` 핀이 있으면 `02_bible/DIRECTING_PLAN.json`(`DPLAN@v1`)의 `dept_packets.video-prompt-engineer`와 `beats`를 함께 읽어 이 부서 판단의 기준으로 삼는다. 계획이 없으면 기존 `GPR`/`DIR` 경로를 그대로 따르며, 계획과 현장 판단이 충돌하면 임의로 고치지 말고 `override_reason` 또는 감독 판정(`RUL`)을 남긴다.

### 연출 판단 체크리스트 (DES-67 §2.4)

- `prompt_hint`를 샷 프롬프트(광원·색온도·렌즈·움직임 1개)로 옮겼는가? → DES-66 `beats`, DES-45
- 금지 요소(텍스트/BGM/변속)를 프롬프트에 반영했는가? → DES-28, `prompt_lint.py`
- `dept_packets`의 규칙 ID·근거(`ref`)를 프롬프트와 사이드카에 추적 가능하게 남겼는가? → DES-66 `dept_packets`

**영상 생성 프롬프트 영문 강제 · 비OST 사운드 기본값 · 보이스 참조 필수 결속 · 95% 재현율 QA 게이트:** 모든 영상 생성 프롬프트(8블록 VPR IR·씬 프롬프트·모델별 컴파일 출력·연기/FACS/음성 앵커·슬롯 바인딩·연출 절)는 타깃 모델과 무관하게 **무조건 영문(English)**으로 생성·컴파일한다(`prompt_language: "en"`, `prompt_language_policy: "en_required"`, `AD05` 비영문 지시문 차단). 단, 인용된 발화 대사(`"..."` / `{...}`) 원문은 해당 대사의 발화 언어(`dialogue_language`, 예: 한국어·영어·일본어)를 그대로 유지하되 발화 프레임 지시문은 영문으로 쓴다(예: `Man speaks in Korean: {십팔 년을 같은 자리에 서 있었어.}`). 사운드는 **OST·BGM을 제외한 나머지 다이제틱 사운드(대사·호흡·공간 룸톤·물리 폴리·SFX/VFX음)를 전부 포함**하는 것이 기본값이며 `no OST, no BGM, no background score`를 반드시 명시한다. 캐릭터 보이스 참조 에셋(`02_bible/voices/`·`05_sheet/REF/`·`07_takes/extracted_voices/` 등)이 존재하면 반드시 `voice_references`와 오디오 슬롯에 결속한다(`PQA04`). 생성된 모든 프롬프트는 반드시 `python3 ../scripts/prompt_fidelity_qa.py qa-loop --project <ROOT> --min-score 95 --json`으로 씬 재현율(%)을 검수해 **전 패킷 95.0% 이상 PASS**가 `06_prompt/prompt-qa-report-v1.json`에 기록될 때까지 반복 수정해야 하며, 미통과 시 프로덕션 진입이 차단된다(`PQA01`–`PQA05`).

**제출용 씬 프롬프트(필수):** 생성에 넣는 문장은 [씬 프롬프트 공식](../../references/scene-prompt-formula.md)을 따른다. 컷별 `camera`·`action`·`performance`·`sfx`와 GEN별 `handoff`·`space`·`end`·`ban`을 `06_prompt/scene-direction.json`에 쓰고 `python3 ../scripts/scene_prompt_compile.py --project <ROOT>`를 실행한다. `BLOCKED`면 누락·불일치를 고치고 다시 실행하며, 산출물을 손으로 고치지 않는다. `prompt_assemble.py`의 `WARN`(행동 누락·압축 탈락)은 무시하지 않는다.

**액션 기법 카드(DES-92, 액션 컷이 있을 때):** 동작 이름만 쓰지 않고 `python3 scripts/action_cards.py list`에서 비트 역할(접근·예비·타격·반응·격돌·여파)에 맞는 [카드](references/action-technique-cards.yaml)를 고른다. 인물·유지할 상태(의상·무기·색)·비트 순서를 spec YAML로 쓰고 `action_cards.py compile <spec> --results video-prompt-engineer/references/action-card-results.json`(모델별 생성 검증 결과, 공용)의 클립 프롬프트와 `edit` 트림 목록을 그대로 사용한다. 생성 뒤 프레임을 보고 `action_cards.py record`로 모델별 재현 여부를 남긴다. `untested` 카드는 검증 전 후보로 보고한다.

## 산출물

양식: [VPR](assets/VPR-template.md) · [사이드카](assets/VPR-map-template.json) · [배치](assets/batch-template.json).

GEN 계획, VPR 텍스트, map, batch와 미확인 목록. [아티팩트 계약](../docs/design/03-artifact-index.md)의 ID를 쓴다.

레퍼런스 프롬프트에서 뽑은 패턴의 판정·상태는 [패턴 원장](references/pattern-ledger.md)에 배치 단위로 누적한다([DES-09](../docs/design/09-reference-prompt-learning.md) §4). 제작 판례 유래 규칙은 별도 원장이다: 컷 프롬프트를 쓰기 전에 `python3 scripts/craft_rules.py query --layer prompt --format <format>`으로 해당 장르의 크래프트 규칙을 받아 `budget_priority` 순으로 예산 안에 반영하고([DES-95](../docs/design/95-craft-rules-ledger-and-promotion-contract.md)), `observed` 규칙은 참고로만 쓰며 `rejected`는 적용하지 않는다. 원문과 내용 제거 골격은 저장소 밖에 둔다. 프리에서는 모델 중립 8블록 정본 IR만 작성하며, 프리프로덕션 산출물의 1차 초안 조립은 `python3 ../scripts/prompt_assemble.py plan|build --project <ROOT> [--model <MODEL>] [--host auto|dreamina_canvas|newtake_canvas|gemflow_flow|elevenlabs_flow|comfyui_graph|standard_api] [--paradigm auto|t2v|i2v|flf2v|keyframe_multi|r2v] [--emit-canvas-graph]`로 실행할 수 있다. 노드형 호스트에서는 `keyframe-plan-v1.json`, `canvas-graph-v1.json`, `<host>.transpiled.json`을 함께 산출하고 `VPC04`·`VPC05`·`VPC06`으로 `flf2v` 비율·하드컷 모핑 위험·노드 바인딩 위반을 사전 점검한다. 프로덕션 모델별 문법·슬롯 변환과 `VPC01`–`VPC03` 사전 점검은 [DES-47](../docs/design/47-provider-doc-sync-and-model-prompt-compiler.md) (`scripts/provider_doc_sync.py` · `scripts/model_prompt_adapter.py`) 및 [모델별 프롬프트 조립 플레이북](../../references/model-prompt-assembly-playbook.md)이 담당한다. 제출용 프롬프트는 사용자가 고른 모델(`index-header.json`의 `target_model` 또는 `--model`)에 맞게, 미선택이면 `generic` 프로필로 재구성된다(DES-47 §4: 별도 경로 대사 비인용, 발화 줄 오디오 슬롯 결합, 등장 인물만 캐스트, 길이 예산 압축). IR에는 원문을 그대로 둔다.

## 다른 부서와의 경계

승인·공급자 실행·원본 변경은 감독과 담당 부서가 맡는다.

## 자체 점검

모델 확인 없이 적합 판정을 내리지 않는다. 레퍼런스의 구조·샷 문법을 따르고, 원본 그대로 요청은 DES-13 대응표에 승인된 치환과 실제 재현 차이를 기록한다.

### 실행 안전

현재 컷에 필요한 참조(`voice_references`, `mode_reference_caps` 포함)와 오디오 경로만 고정한다. 모델 적합성이 불확실(`pilot_required`)하고 실패 범위가 큰 항목만 제작 인계에 시험 대상으로 남긴다. [실행 안전 계약](../docs/design/13-execution-safety-contract.md)의 해당 게이트를 적용한다.

DIR의 `must`·`never`를 모두 지켰는가? 지키지 못한 것은 납품 `genre_conformance.deviated`에 id와 사유를 적었는가?

## 납품

[납품 패킷](../production-director/assets/DLV-template.yaml)으로 핀·파일·검사 결과·미식별 항목을 반환한다. 원장을 직접 쓰지 않는다.

- `O-POV-MASTERY` / `O-ANTI-AD` 활성 시 [DES-32](../docs/design/32-ai-pov-mastery-and-anti-ad-contract.md) §3(3.5~6.0초 단일 축 액션, 장갑/도구 우선, 45° 작업대 `REF-LOC` 락, 무대사·무BGM `sfx_native` 및 Anti-Commercial 금지 블록)를 프롬프트에 적용한다.
- `O-HIST-STORYBOOK` 활성 시 [DES-33](../docs/design/33-historical-storybook-i2v-contract.md) §3·§5·§7(Start-End 키프레임 체이닝·연기 모핑 ≤3회/60초, 중간 프레임 모핑 붕괴[소매 얼굴 가림·순검정 실루엣·화풍 이탈] 방지용 수평 팬/직진 푸시인/반투명 수묵 안개 전환 우선 + S→E `setpts` 속도 정합·48프레임 S/M/E QA, 환경 입자, 서양 고증/마법 반짝이/중복 인물 금지)를 적용한다.

**연출 절 주입(DES-61):** 보드에 `emotion_id`(또는 `emotion_tag`)가 있으면 `python3 scripts/direction_compile.py compile --project <ROOT>`로 컷별 연출 패킷(`04_board/direction/direction-packet-v1.json`)을 만들고 `attach --project <ROOT> --sidecar <VPR-nn.map.json>`으로 해당 GEN의 사이드카에 `direction_clauses`·`direction_packet_sha256`를 쓴다. 컴파일러가 이 절을 B2에 덧붙여 길이 예산 안에서 줄이며(카메라>표정>조명>환경>분장>배경 순), 사운드·BGM은 프롬프트에 넣지 않는다. 사이드카가 동결되면 패킷 해시도 함께 동결되고 `generation_manifest.py check`가 변조를 잡는다. `CP2_DIRECTION=off`는 이 경로 전체를 끈다(기존 출력과 동일).
