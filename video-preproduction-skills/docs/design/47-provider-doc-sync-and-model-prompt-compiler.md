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
