# DES-102 작업지시서 — 5대 이중언어 연기·보컬·절제 DB, 대본→연기 자동 플래너, 모델 적합성 통합 수리 및 밀도 린터

- **작성일:** 2026-12-26
- **설계 정본:** [DES-102](../../video-preproduction-skills/docs/design/102-acting-knowledge-dbs-auto-planner-and-model-fit-qa.md)

## 단계별 작업표

| 단계 | 대상 파일 | 작업 내용 | 완료 기준 |
|---|---|---|---|
| **M1** | `emotion-facs-map.csv`(34종+3단계 확장), `emotion-arc-recipes.yaml`(12종), `listener-reaction-catalog.yaml`(8종), `vocal-delivery-lexicon.yaml`, `cinematic-restraint-presets.yaml`(6종) | 5대 한/영 이중언어(`ko`/`en`) 원천 DB 구축(`emotion-facs-map.csv` 12열 스키마 및 등록 근거 ID 준수) | `test_emotion_facs_map.py` 통과 + 34/34 감정 커버 |
| **M2** | `cp2/model_fit.py`(신규), `cp2/prompt_compile.py`, `cp2/cinematic_acting.py`, `cp2/prompt_dialects.py`, `references/prompt-profiles/{kling,grok,magi_muse}.yaml`, `references/provider-doc-registry.yaml` | Q3(`advisory_max_duration_s`+`hosts.yaml` 병합), Q4(`_rewrite_negative_to_positive` 연기 가드 전면 확장), Q5(`en_required` 영문 자동 전환), Q6(Kling 4.x·Grok `<IMAGE_0>`·Magi/Muse 보강 및 동기화) | Veo/Kling/Seedance/Runway/Grok/Magi 전 모델 적합성 통과 |
| **M3** | `video-preproduction-skills/scripts/acting_planner.py`(신규) | `SCR.md` + `speech-timing` + `model_id`/`host` → 2~5초 서브비트·OTS/L-Cut 리스너/ECU·DB 조회·모델 길이별 자동 분할(`acting-plan-v1.json`) | 30초 Fences형 대본 입력 시 Seedance(30s 1클립) / Veo(8s 영문 다중클립) / Kling(10s 분리네거티브 다중클립) 자동 산출 |
| **M4** | `cp2/acting_density_lint.py`(신규), `references/lint-code-registry.csv`(`AD01`–`AD08`), `performance-director/SKILL.md`, `production-supervisor/SKILL.md`, `CHANGELOG.md`, `tests/test_des102_acting_dbs_and_model_fit.py`, `qa/test_model_profile_sync.py` | 연기 밀도 + 모델 적합성 린터(`AD01`–`AD08`) 등록·구현, 통합 테스트, 거버넌스 검증, 커밋·`DES-102` `active` 승격·푸시·세컨드브레인 로그 | 신규·기존 테스트 전부 통과, `lint_code_registry`·`design_doc_status_check`·`check_md_links` 0 error |
