# W15 설계서 — DES-47 공급자 문서 동기화 & 모델 맞춤 프롬프트 컴파일러

- **기준 커밋:** `d04aedf`
- **설계 정본:** [DES-47](../../../video-preproduction-skills/docs/design/47-provider-doc-sync-and-model-prompt-compiler.md)
- **제약:**
  - `video-postproduction-skills/` 미수정 (52/52 acceptance 스냅샷 무결성 유지)
  - `model-facts/_schema.md`(RR-6) 준수: 미검증 사실을 임의로 `verified`로 하드코딩 금지
  - `video-production-skills/*/SKILL.md` 내부 루트 경로는 백틱(`)으로만 표기(`check_package.py` 경계 유지)

## 산출물 및 아키텍처
1. `references/provider-doc-registry.yaml`: 8대 영상 모델 패밀리 + 3대 허브(`fal.ai`, `Replicate`, `Artificial Analysis`) + 로컬 MCP 프로브 레지스트리
2. `references/prompt-profiles/{_schema,google_veo,bytedance_seedance,kling,runway,openai_sora,minimax_hailuo,luma,alibaba_wan}.yaml`: 모델별 블록 순서·네거티브 모드·방언·카메라/컨테이너 규칙
3. `video-preproduction-skills/scripts/cp2/prompt_dialects.py`: 9개 방언(`generic`, `seedance`, `flow_r2v`, `kling`, `runway`, `sora`, `hailuo`, `luma`, `wan`)
4. `video-preproduction-skills/scripts/cp2/prompt_compile.py`: `compile_for_model()` + Compatibility Gate + TTL Freshness 판정
5. `scripts/provider_doc_sync.py`: `list`, `check`, `init-facts`, `record-sync` CLI
6. `scripts/model_prompt_adapter.py`: `compile`, `compare` CLI
7. `scripts/generation_manifest.py` + `production/gmf.py` + `scripts/stage_bridge.py` + `SKILL.md` 배선
8. `qa/test_provider_prompt_compiler.py` + `qa/run_gates.py --quick` (17/17 PASS)
