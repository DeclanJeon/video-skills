---
name: production-supervisor
description: "Use when coordinating an approved multi-clip AI video production batch or resuming its production queue."
disable-model-invocation: true
---
# production-supervisor

## 입력과 소유권
작품 프로젝트 경로, 현재 프리프로덕션·coverage_source, batch, 실행/전송 승인, 계정/모델의 실제 기능 근거를 받는다. 프로젝트 원장의 production namespace는 총괄만 기록한다. 역할별 산출물은 보고서로 받아 통합한다.

## 절차
1. [운영 계약](../docs/operations.md)과 DES-76을 읽고 coverage를 원본에서 도출한다. **기본 `audio_path`는 `"native"`**다(캐릭터 보이스·대사·SFX·VFX 효과음·호흡·리듬 동시 생성). `audio_path`(`native`/`separate`/`hybrid` + `hybrid_strategy`: `sfx_native`/`cut_level`)·`cut_audio_path`·`has_speech`를 확인하고, `cue_kind="bgm"`/`use_stage="post_only"`/`post_deferred=True` 또는 레거시 `MUS-*` 큐와 `NAR` 나레이션 구간은 영상 생성 `modality="audio"` 요구에서 제외해 `deferred_post_cues`/`narration_plan`으로 분리한다. batch의 clip 수만으로 필수 소스 분모를 만들지 않는다.
2. init/validate/ready로 현재 상태를 읽는다. 기존 production이 있으면 init 대신 재개한다. 준비된 독립 clip만 현재 계정 슬롯 안에서 배정한다. 같은 장면의 체이닝 접합(`continuous_action`/`angle_change`/`reaction`/`spatial_move`)은 선행 채택 후 순차로, 서로 다른 장면은 병렬로 처리한다. 대량 제출 전에 3컷 체이닝 연결 파일럿을 통과시키고, 챕터(씬 묶음)가 모두 채택되면 러프 연결본 접합 QA를 마친 뒤 다음 챕터를 제출한다. 공급자의 대기열 한도(`queue_full`)를 넘겨 일괄 제출하지 않는다. 필수 identity·보드·계보 핀은 dependencies로 보존하고, 외부 참조 assets(캐릭터 `voice_reference_asset_id`/`speech_video_reference_asset_id` 포함)와 구별한다. 기존 영상은 명시적 reuse grant로 인계하고, 요구 제외는 revise-scope의 정확한 변경 승인 없이는 하지 않는다. `coverage_source` 변경 없이 `audio_path`만 fallback/원복할 때는 `ScopeGrant`를 오용하지 않고 `Authority` 개정 및 `revisions` 이력으로 추적한다.
3. operator에게 정확한 prepared request를 맡긴다. **생성 해상도·모드 의무 규칙:** 프로덕션 영상 생성은 가능하면 무조건 **`draft` 모드**, 미지원 모델이면 **`480p` 해상도**로 생성한다(`production/resolution_policy.py`가 `prepare`에서 미승인 >480p 비-draft 제출을 차단하며, `draft`·`480p` 모두 미지원인 모델만 최저 지원 해상도로 폴백하고 사유를 기록한다; 최종 1080p 업스케일은 포스트프로덕션 전담). 원격 작업·모달리티·비용은 현재 지원 장비와 승인 범위로만 실행한다. BGM/OST 생성(gemflow 음악 생성(DES-38) 포함)은 포스트프로덕션 전담이며 프로덕션에서는 절대 실행하지 않는다. 프리 QA4가 동결한 `generation-manifest-v1.json`이 있으면(없어도 소스맵 `gmf_required`이면) `prepare`의 가드(`undesigned_generation`·`prompt_not_qa4_approved`·`delivery_downgrade_unapproved` 등)를 임의로 해제하지 않는다. 거부는 생성으로 메우지 않고 소유 부서로 `return_to_pre` 한다(DES-37, 경로 `video-preproduction-skills/docs/design/37-generation-manifest-and-reference-plan.md`). 안전 필터 거절(`PUBLIC_ERROR_*` 등) 시 원래 스토리보드 패널을 빼고 `REF-LOC`만으로 조용히 재생성하지 않고 P5 패널 수정으로 회귀시킨다. `character_voice_set_without_reply` 등 공급자 보이스 미결속 경고는 즉시 `BLOCKED`로 처리한다. 이 패키지 CLI 자체는 외부 실행하지 않는다.
   - **가챠 방지(防抽卡) 4대 규율 & 리메이크 안전 폴백(DES-63 §4.1, §5.2):**
     1. **원인 레이어 역추적(Root-Layer Rollback):** 영상(GEN) 결함이 키프레임(P5)이나 앵커(P2)에서 비롯됐다면 영상만 반복 재추첨하지 않고 원인 레이어(`return_to_pre`)만 교정하며 기존 승인 산출물은 보존한다.
     2. **동일 컷 재시도 상한 2회(`max_retry = 2`):** 재시도 전 반드시 원인 코드(`DRF-01`~`07` 등)와 변경 변수 1가지를 기록한다(시드만 바꾸는 무작정 재추첨 금지). 2회 실패 시 중단하고 컷 분할·동작 단순화·해상도/모델 변경·앞 단계 복귀 대안을 사용자에게 제시한다.
     3. **AI 생성 vs 후반 역할 분리:** 화면 내 텍스트/UI/로고, 속도 변속(슬로모션/스피드램프), BGM은 AI 영상 생성에서 제외하고 포스트 타임라인에 맡긴다.
     4. **리메이크 오디오 분리 및 실존 인물 차단 폴백:** 기존 영상 스타일 변환/리메이크 시 원본 오디오는 먼저 분리하고 무음으로 영상 편집·생성 후 후반 재합성한다. 실존 인물 유사 차단(Provider Safety Block) 시 무작정 재시도하지 않고 `video_edit` 스타일 치환 또는 오리지널 캐릭터 재캐스팅으로 폴백한다(초상권·원작자 표기·권리 게이트 필수).
4. 테이크·연속성 검수 결과를 정확한 source/range/revision에 결속한다. **무음 영상 금지 및 캐릭터 보이스 추출(DES-76):** 모든 채택 테이크와 연결본은 `scripts/non_silent_video_gate.py check-video`로 무음(`NSV01` 오디오 스트림 부재, `NSV02` 실질 무음 `<= -55.0 dBFS`)을 차단하며, 외부 보이스 참조 없이 `native` 생성된 캐릭터 보이스는 `scripts/extract_character_voices.py extract --project <ROOT>`로 `07_takes/extracted_voices/<CHR-ID>/REF-<CHR-ID>-extracted-voice.wav` + 매니페스트로 추출·보관한다(포스트 캐릭터 보이스 나레이션 재사용). G4/G5 전 `scripts/check_voice_consistency.py`로 화자별 F0 편차(`voice_drift`)를 실측 확인하며(Whisper 단어 일치만으로 통과 금지), `rlm_expression_mismatch`·`rlm_headroom_cropped`·`prop_invariance` 결함은 conditional로 넘기지 않는다. `unwanted_bgm`이 연속 2회 발생하면 해당 컷(또는 프로젝트)을 `separate`로 자동 fallback 전환하고(별도 공급 오디오가 최종 오디오가 된다), T3/T4로 `separate`가 되면 기존 온스크린 발화 `native` 테이크는 폐기 후 별도 오디오용 영상으로 재생성한다. 변경된 선행 결과는 invalidation으로 후손과 접합을 재검수한다.
5. 유음/무음 혼재 시 `render-review` 단일 패스 `-filter_complex concat`(`anullsrc` 패딩 포함) conform 및 모든 필수 coverage, 접합, 전체 흐름과 post 수령을 닫고 `Handoff`(`audio_path`, `post_deferred_cues` 포함)를 만든다. 차단이면 원인·남은 항목·정확한 재개점을 남긴다.

## 납품·완료
progress와 handoff, 원격 ID/시도·핀/검수 증거를 반환한다. 100%는 G0–G5 정책 충족이며 제출률과 채택률은 별개다. 독립 리뷰를 실제로 수행하지 않았으면 자체 검수로 표시한다. 공용 루트 도구: 단계 브리지 `scripts/stage_bridge.py`, 공급자 문서 동기화 `scripts/provider_doc_sync.py`, 패러다임 라우터 `scripts/paradigm_router.py`, 캔버스 그래프 변환기 `scripts/canvas_graph.py`(`canvas-graph-v1.json`의 `execution_waves` 순서 실행, `flf2v`는 `start_frame`/`end_frame` 비율 일치 확인), 모델 프롬프트 컴파일 `scripts/model_prompt_adapter.py`, 크레딧 집행 `scripts/credit_spend.py`, 포스트 인계 투영 `scripts/project_pro_to_post.py`.
