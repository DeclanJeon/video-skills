# W14 순차 수리 작업지시서 (0% → 100%)

| ID | Wave | 대상 파일 | 검증 기준 |
|---|---|---|---|
| `W14-01` | W1 | `genre-aliases.yaml`, `genre_profile.py`, `route-registry.json` | `"지브리풍 2D 애니"` `visual_aesthetic` 발동, `C06-09`/`C11-06`/`C11-02` 라우팅, `test_genre_profile.py` |
| `W14-02` | W1 | `rhythm-profile-map.yaml`, `stage_bridge.py`, `drama_rhythm_lint.py` | 100% ID `taxonomy_v2` 실존, `test_drama_rhythm_lint.py` + `test_stage_bridge.py` |
| `W14-03` | W1 | `folder-taxonomy.json`, `project_home.py` | 139/139 `new_bucket == 0`, `test_project_home.py` |
| `W14-04` | W1 | `motion-infographic-taxonomy.csv`, `30-*.md`, `SKILL.md`, `genre-master-catalog.xlsx`, `DES-42/43` | `catalog_sync --check`, `check_md_links.py` |
| `W14-05` | W2 | `stage_bridge.py`, `production_journal.py` | `advance()` direct/next 동작, `GEN` `production-state-v1.json`, `test_stage_bridge.py` + `test_stage_plan.py` |
| `W14-06` | W2 | `project_pre_to_pro.py`, `generation_manifest.py`, `upstream.py`, `cp2/ledger.py`, `cp2/credit_gate.py` | `test_project_pre_to_pro.py`, `test_generation_manifest.py`, `test_ledger.py` |
| `W14-07` | W2 | `check_voice_consistency.py`, `revisions.py`, `contracts.py`, `gmf.py` | `basedpyright production`, `video-production-skills/tests/` 전체 통과 |
| `W14-08` | W2 | `project_pro_to_post.py`, `production/cli.py`, `models.py`, `handoff.py`, `intake_models.py`, 4종 스키마 | `IntakeRequest`/`load_intake` E2E 통과, `check_package.py` 2종 OK |
| `W14-09` | W2 | `docs/plans/w14-repair-tracker.csv` | Wave 2 (64.3%) 검증 마감 |
| `W14-10` | W3 | `selector.py`, `compose_kit.py`, `build_ass.py`, `render_caption_pngs.py`, `templates/*.json`, `caption-direction/` 문서 | 190/190 조합 성공, `effectcraft` 미크래시, `caption-standalone` |
| `W14-11` | W3 | `postproduction/cli_work.py`, `postproduction-supervisor/SKILL.md` | `repair-plan`/`repair-splice`/`repair-qa` CLI + `basedpyright postproduction` |
| `W14-12` | W3 | 7개 오펀 스크립트 `SKILL.md`/`references/` 배선 및 경로 통일 | `check_md_links.py`, `check-skills`, `check-package` |
| `W14-13` | W3 | `video-postproduction-skills/qa/implementation/current-test-*` | `check-acceptance video-postproduction-skills: OK` |
| `W14-14` | W3 | `qa/test_w14_repairs.py`, `w14-repair-tracker.csv`, `enhancement-tracker.csv` | `qa/run_gates.py --quick` 17/17 + 커밋 + 세컨드브레인 |
