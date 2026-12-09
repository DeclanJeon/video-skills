# W15 작업지시서 (0% → 100%)

| ID | 작업 | 산출물 | 검증 기준 |
|---|---|---|---|
| `W15-01` | `DES-47` 설계서 · 작업지시서 · `%` 트래커 작성 | `47-*.md`, `w15-repair-tracker.csv` | 파일 생성 확인 (10%) |
| `W15-02` | `provider-doc-registry.yaml` 작성 (8모델 + 3허브 + MCP) | `references/provider-doc-registry.yaml` | YAML 파싱 및 8개 프로바이더 검증 (20%) |
| `W15-03` | 8개 모델 프롬프트 프로필 YAML + 스키마 작성 | `references/prompt-profiles/*.yaml` | 전체 프로필 필수 필드 검증 (30%) |
| `W15-04` | `cp2/prompt_dialects.py` 9개 방언 확장 | `cp2/prompt_dialects.py` | 9개 방언 슬롯 직렬화 + `test_prompt_compile.py` (40%) |
| `W15-05` | `cp2/prompt_compile.py` `compile_for_model` + 호환성/TTL 게이트 | `cp2/prompt_compile.py` | Veo/Seedance/Kling/Sora/Hailuo 등 컴파일 검증 (55%) |
| `W15-06` | `scripts/provider_doc_sync.py` (`list`/`check`/`init-facts`/`record-sync`) | `scripts/provider_doc_sync.py` | TTL 만료 exit 3 + `record-sync` exit 0 (65%) |
| `W15-07` | `scripts/model_prompt_adapter.py` (`compile`/`compare`) | `scripts/model_prompt_adapter.py` | 8개 모델 비교/컴파일 매니페스트 검증 (75%) |
| `W15-08` | `generation_manifest.py` `--model` + `gmf.py` + `stage_bridge.py` + `SKILL.md` | `gmf.py`, `generation_manifest.py`, `stage_bridge.py`, `SKILL.md` | `basedpyright production`, `check_package`, `check_md_links` (85%) |
| `W15-09` | `qa/test_provider_prompt_compiler.py` 회귀 테스트 작성 및 실행 | `qa/test_provider_prompt_compiler.py` | `pytest -q qa/test_provider_prompt_compiler.py` (95%) |
| `W15-10` | `qa/run_gates.py --quick` (17/17) + 트래커 100% + 커밋/세컨드브레인 | `w15-repair-tracker.csv`, `enhancement-tracker.csv` | `17/17 PASS` + `check-acceptance: OK` (100%) |
