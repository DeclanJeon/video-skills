# 47 — 공급자 문서 동기화 & 모델 맞춤 프롬프트 컴파일러 (`DES-47`)

- 문서 ID: `DES-47` · 상태: `active` (2026-12-09)
- 연결: [DES-07 영상 프롬프트 명세](07-video-prompt-spec.md) · [DES-37 생성 매니페스트](37-generation-manifest-and-reference-plan.md) · [DES-43-MULTISHOT](43-multishot-onetake-and-prompt-compilation.md) · [DES-45 슬롯 방언](45-action-prompt-compilation-and-slot-dialects.md) · [모델 사실 스키마](../../model-facts/_schema.md)

## 1. 목적 및 핵심 문제
프리프로덕션(`P6`)은 감사 가능한 **모델 중립 정본 8블록 IR(`VPR-nn.md` + `.map.json` + `.refplan.json`)**을 작성한다. 그러나 실제 프로덕션(`GEN`)에서 선택하는 영상 모델(`Veo`, `Seedance`, `Kling`, `Runway`, `Sora`, `Hailuo`, `Luma`, `Wan` 등)마다 **블록 순서, 네거티브 지원 여부, 참조 슬롯 토큰, 컨테이너 파라미터 분리(Sora), 인라인 카메라 태그(Hailuo), 길이 퀀텀(`duration_quanta`), 실사 얼굴/무기 정책**이 모두 다르다.

`DES-47`은 매번 추측으로 프롬프트를 손수정하거나 프리프로덕션을 재작업하지 않도록 **3단 파이프라인**을 정의한다:

1. **Provider Doc Sync (`scripts/provider_doc_sync.py` + `references/provider-doc-registry.yaml`)**
   - 3계층 소스 결합:
     - **① 통합 스키마/가격 허브**: `fal.ai`, `Replicate`
     - **② 품질/속도/비용 리더보드**: `Artificial Analysis Video Arena (T2V/I2V)`
     - **③ 업체 공식 프롬프트 가이드**: Google Veo/Flow, BytePlus Seedance/Dreamina, Kling, Runway, OpenAI Sora, MiniMax Hailuo, Luma, Alibaba Wan
     - **④ 로컬 설치 MCP 프로브**: `gflow_list_models`, `dreamina-canvas`
   - TTL(기본 14일) 이내에 검증된 `model-facts/<model>.json` 및 `references/prompt-profiles/<family>.yaml`이 유효하면 즉시 재사용하고, 만료/미검증이면 `check --strict`가 접속해야 할 공식/허브 URL 목록과 추출 체크리스트를 반환한다(`UNVERIFIED` 추측 금지, RR-6).

2. **Compatibility Gate (`cp2.model_facts` + `compile_for_model`)**
   - 선택된 모델의 `max_duration_s`, `duration_quanta`, `aspects`, `native_audio`, `dialogue_languages`, `voice_reference`, `mode_reference_caps`, `external_face_ref_allowed`, `combat_weapon_policy`를 IR/보드와 대조해 생성 전 크레딧 낭비를 차단한다.

3. **Model-Aware Prompt Compiler (`cp2.prompt_compile.compile_for_model` + `scripts/model_prompt_adapter.py`)**
   - 모델 중립 IR(`VPR-nn.md` + `.map.json` + `.refplan.json`) + `references/prompt-profiles/*.yaml` + `cp2/prompt_dialects.py`(9개 방언)를 결합해:
     - 모델별 `block_order` 재배치
     - `negative_prompt_mode`(`separate_field` / `inline_block` / `positive_rewrite`) 처리
     - `strip_container_params_from_prose`(예: Sora의 `16:9`·`10s` 분리) 및 `inline_camera_tags`(예: Hailuo의 `[pan]`/`[zoom]`) 적용
     - `<VPR>.compiled.txt` + `<VPR>.payload.json` + `model-adapter-manifest-v1.json` 생성
     - `generation_manifest.py freeze --model <id>` 실행 시 `target_model`, `model_profile_sha256`, `compiled_sha256`를 `generation-manifest-v1.json`에 동결한다.

4. **Model-Compatible Restructuring (`cp2/prompt_restructure.py`, called by `compile_for_model`)** (2026-12-10)
   - 8블록 IR은 감사 문서라 그대로 보내면 모델이 읽지 못한다(전 대사 인용·B2 레퍼런스 규칙 반복·시리즈 전체 캐스트·보드 컷 전부). 컴파일 시 결정적으로 다음을 적용하며 저자 문장을 새로 만들지 않는다(삭제·병합만):
     1. `cut_audio_path`가 `separate`/`silent`인 줄(내레이션 등)은 인용하지 않고 입을 다문 무음 비트로 바꾼다. 원문은 IR·sidecar에 남아 L2/PBG03은 그대로 통과한다.
     2. 발화 줄마다 화자의 오디오 슬롯을 붙인다(`Name, in the voice of Audio N: "…"`). `voice_references` ↔ refplan `voice_sample` 행으로 결정.
     3. B3 캐스트는 해당 테이크에 등장하는 인물(화자·`shots[].characters`·본문 언급)만 남긴다.
     4. 레퍼런스 사용 규칙은 슬롯 매핑에만 한 번 둔다(B2의 렌더 문장 제거). 슬롯 번호는 매체별(`Image N`/`Video N`/`Audio N`).
     5. **먼저 모델의 프롬프트 상한을 확정한다**(`resolve_prompt_limit`). 순서: ① 프로젝트 모델 사실 `prompt_chars_max`(verified·TTL 내, 실제 호출하는 호스트 기준) → ② `prompt_tokens_max` × 프로필 `chars_per_token`(기본 4.0) → ③ 프로필 `max_prompt_chars_by_model[모델]` / `max_prompt_tokens` / `max_prompt_chars` → ④ 기본 2000자. 프로필 상한의 신뢰도는 `max_prompt_chars_status`(`official`=공식 문서, `verified`=실제 호스트/스키마 실측, `estimate`=추정, `policy`=모델 미선택 정책)와 `max_prompt_chars_source`로만 판단한다. 추정치면 컴파일 경고 + `provider_doc_sync check`가 `fetch_required`와 `prompt_chars_max` 체크리스트를 세운다. 같은 모델도 호스트마다 상한이 다르므로(예: HappyWan은 Runway 25,000자, gentri 미공개) 실제 호스트의 상한을 모델 사실에 기록한다. 호스트 차이를 이유로 새 provider/model ID(예: `happywan@newtake`)를 canonical registry/profile에 고정하지 않는다. prompt length·duration·reference cap·pricing·native audio toggle처럼 endpoint/호스트에 종속된 값은 프로젝트 `model-facts`의 `endpoint`와 facts로 기록하고, `@mention` 칩·웹 UI 업로드 순서·`enableSound` 토글처럼 실행 방식이 다른 값은 prompt profile이 아니라 실행 어댑터/레시피에 둔다.
        - 조사 기준값(2026-12-10): Veo 3.1 1,024토큰, Seedance 권장 영어 1,000단어(하드캡 없음), Kling 2,500자, Runway 1,000자(UTF-16), Sora 2 32,000자(서비스 종료), Hailuo 2,000자, Luma 미공개(추정 2,000), Wan 현행 API 5,000자·2.6 1,500자·2.2 800자(초과분 무경고 절단), HappyWan@gentri 미공개(추정 2,500, Wan 인코더 512토큰 근거).
     6. 확정된 상한(작업 예산은 그보다 작은 `prompt_budget_chars`)에 맞을 때까지 단계 압축한다. 순서(덜 중요한 것부터): `drop_props` → `drop_idle_emotion` → `merge_beats`(`max_beats`개 시간 비트) → `first_sentence` → `digest_beats` → `drop_intent` → `compact_refs` → `face_only_emotion` → `cast_essentials`(얼굴은 이미지가 담당, 인물별 첫 절+의상·표식 절만) → `trim_scene`(B1/B4/B6 첫 문장+규칙 문장) → `drop_face` → `fewer_beats` → `trim_delivery`(대사 지시문을 이름+첫 수식어로) → `fit_sections`.
        - `fit_sections`(최종 배분): 레퍼런스·제외·룩(B1)·엔딩(B8)은 통째로 유지, 타임라인은 예산의 최소 45%(대사 길이보다 작아지지 않음)를 받고, 캐스트·공간·음향은 남은 몫을 길이 비례로 나눠 **쉼표/세미콜론 절 단위**로 줄인다. 금지 문장(no/never/not/music/score)과 B3 공통 규칙(의상 고정·명찰)은 자르지 않으며, 단어 중간 절단·말줄임표는 쓰지 않는다.
        - 대사는 어떤 단계에서도 지우지 않는다. 모든 단계 후에도 `max_prompt_chars`를 넘으면 차단(대사·캐스트·음향 규칙을 IR에서 줄여야 함), 예산만 넘으면 경고.
        - 실측(EP02, HappyWan 2200/2500): 8,982자 → 2,480자, 8,020자 → 2,115자.
   - 해석 규칙: 인용문은 줄 머리에 대기 중인 화자 이름이 있거나 콜론으로 시작할 때만 대사로 보고(`A sign reads "OPEN".`은 동작), 화자 이름으로 대사 ID를 맞춘 뒤 순서로 보충한다. 화자는 `speaker`와 `speakers[]`를 모두 읽고, 등장 판단은 화자·세그먼트/샷 `characters`·`characters_visible`·본문 언급을 합친다(정보가 전혀 없으면 캐스트를 줄이지 않음). 번호 없는 슬롯은 매체별로 따로 센다(이미지 2장+음성 1개 → Audio 1). 인라인 `Shot N (0-5s): ...` 헤더도 읽으며, 샷 안의 동작·대사 순서는 원문 순서를 유지한다.
   - 적용 범위: `max_prompt_chars`가 있는 모든 등록 프로필에 압축이 적용되고, 압축 후에도 넘으면 모든 프로필에서 차단된다(이전에는 경고).
   - 결과 `restructure`(level, steps, cast_dropped, unvoiced_lines, voice_bound)를 반환한다.
   - **모델 미선택 시**: `--model` → `04_board/index-header.json`의 `target_model` → 없으면 `generic` 프로필(`references/prompt-profiles/generic.yaml`: 앞쪽에 레퍼런스·캐스트·음향·제외 규칙, 예산 2000자, 매체별 슬롯 토큰, 인라인 네거티브). `model_prompt_adapter.py compile`과 `generation_manifest.py freeze` 모두 같은 규칙으로 해석하며, 원본 IR을 그대로 동결하는 경로는 더 이상 없다(어댑터 매니페스트가 있으면 그것을 우선).
   - 사용자가 영상 모델을 고르면 `index-header.json`에 `target_model`을 기록해 P6·QA4·freeze가 같은 모델로 재구성되게 한다.

## 2. 범용 조립기·Seedance 2.6·CJK 토큰·사전 경고 확장 (2026-12-20)

- **범용 조립기 (`video-preproduction-skills/scripts/prompt_assemble.py` · `cp2/prompt_assemble.py`)**: `direction-brief.json`, `GPR.json`, `SCR.md`, `CHR`·`WRD`·`LOC`·`ENV`·`CTY`·`SND`·`LOOK`·`DNT`·`WLD`, `DIRECTING_PLAN.json`, `04_board/index.csv`, `direction-packet-v1.json`, `sonic-dramaturgy-compile.json`, `MSC-*.map.json`을 수확해 `L5` 고정 해시가 일치하는 정본 8블록 `VPR-nn.md` + `VPR-nn.map.json` + `batch.json`을 결정론적으로 생성한다(`LOCKED:`/`FREE:` 메타 태그 제거, 대사 `Dnnn` 경계 비절단 GEN 분할, `character_sheet` 격자·이름표 제외 문구 자동 부여).
- **Seedance 2.6 직렬화 (`bytedance_seedance.yaml` · `cp2/prompt_compile.py`)**: `seedance-2.6-flash`·`seedance-2.6`·`star-video2.6-flash`(`20s`, `720p`·`1080p`)를 공식 등록하고, `dialogue_syntax: braced_lang_speaker`(비중국어 대사 언어+화자+`@audioN` `{대사}`), `sfx_syntax: angle_brackets`(`<환경음/효과음>`), 말미 제어 토큰(`no subtitles, no BGM` 또는 완전 무음 시 `B6` 제거 + `no subtitles, no audio`), `@image1`·`@Image 1`(`reference_token_style`) 지원.
- **이중언어 연출·소닉 소비·CJK 토큰 예산**: `direction_compile.py`에 `expression_en`·`light_en`·`extras_en` 영어 형제 절을 추가해 영문 프롬프트 손실을 막고, `prompt_compile.py`가 `side["sonic_audio_clauses"]`(`DES-68`)를 `B6`에 병합한다. 한글·CJK 비중 15% 이상 프롬프트는 `cjk_chars_per_token`(기본 `1.6`)로 토큰 한도를 환산하며, `runway`/`luma`(`separate_only`)는 인용 대사를 무음 비트로 변환하고 `runway` 버즈워드를 제거한다. `alibaba_wan` 분리 네거티브는 `max_negative_prompt_chars: 500`으로 절 단위 절삭한다. `generation_manifest.py freeze`는 `00_brief/GPR.json` 기반 `genre_context`를 `compile_for_model()`에 전달한다.
- **사전 제출 경고 코드 (`prompt_lint.py`)**: `VPC01`(멀티샷 3컷 이상 내 `<1.0s` 초단샷 누락 위험), `VPC02`(단샷 `<=3.0s` 내 카메라 무빙 2개 이상 중복), `VPC03`(`silent`/`no audio` 컷과 `<SFX>`·`{대사}` 모순).
- **조건부 입력 패러다임 라우터 & 캔버스 그래프 IR (2026-12-20 확장)**:
  - `references/host-recipes/` 6종(`dreamina_canvas`, `newtake_canvas`, `gemflow_flow`, `elevenlabs_flow`, `comfyui_graph`, `standard_api`)과 `scripts/paradigm_router.py`로 **입력 패러다임**(`t2v`, `i2v`, `flf2v`, `keyframe_multi`, `r2v`, `video_edit`, `video_extend`)과 **실행 토폴로지**(`flat_call`, `node_canvas`)를 2축 분리한다.
  - `cp2/prompt_compile.py`는 패러다임별 프롬프트 문체(`transition_bridge`, `delta_motion`, `keyframe_sequence`, `multishot_director`, `skin_and_sync`, `continuation_delta`)를 자동 적용하며, `flf2v`에서는 `B3`/`B4` 정적 묘사를 축약·생략하고 시작→끝 전환 궤적 브리지와 공급자별 프레임 파라미터(`dreamina_mode`, `flow_command`, `image_tail`, `first_frame_url`/`last_frame_url`, `keyframes`, `promptImage`)를 채운다.
  - `video-production-skills/production/canvas_graph.py` 및 `scripts/canvas_graph.py`가 `canvas-graph/1` DAG IR(공유 경계 키프레임 노드 중복 제거·`execution_waves` 위상 정렬·충돌/사이클/포트 검증)과 호스트별 실행 계획 변환기를 제공한다.
  - 추가 검증 코드 (`prompt_lint.py`): `VPC04`(`flf2v` 시작/끝 프레임 누락·화면비 불일치·프레임 슬롯 부적격 자산 차단), `VPC05`(`flf2v` 다중 샷·다중 장소 모핑 위험 경고), `VPC06`(`node_canvas` 바인딩 위반: `text_context` 인라인 플레이스홀더 및 엄격 `t2v` 참조 부착 차단).
- **운영 플레이북**: [모델별 영상 프롬프트 조립 플레이북](../../../references/model-prompt-assembly-playbook.md)

## 승인 기록

| 날짜 | 전이 | 승인자 | 근거 | 비고 |
|---|---|---|---|---|
| 2026-12-09 | (신규) → `draft` | legacy(소급) | 최초 작성 커밋 31cbcc0 | DES-75 §2.4 소급 기록 |
| 2026-12-13 | `draft` → `review` | legacy(소급) | 설계·구현 정합 확인 | DES-75 §2.4 소급 기록 |
| 2026-12-19 | `review` → `approved` | user | 사용자 지시 "남은 작업들을 전부 진행하자"(2026-12-19, 기존 구현 문서 상태·승인 기록 소급 정비) | DES-75 §2.4 소급 |
| 2026-12-13 | `approved` → `active` | legacy(근거 커밋) | 구현 커밋 e40fae3 및 회귀 테스트 확인 | DES-75 §2.4 소급 기록 |
