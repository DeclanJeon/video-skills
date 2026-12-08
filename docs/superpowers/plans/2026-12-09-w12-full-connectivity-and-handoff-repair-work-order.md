# 작업지시서: `W12` 전체 연결성·인계·게이트 순차 수리 (0% → 100%)

- 설계 정본: [2026-12-09-w12-full-connectivity-and-handoff-repair-design.md](../specs/2026-12-09-w12-full-connectivity-and-handoff-repair-design.md)
- 진행률 트래커: [w12-repair-tracker.csv](../../plans/w12-repair-tracker.csv)

## 배치 실행 규칙

1. **Wave 1 (`W12-01`~`07`) → Wave 2 (`W12-08`~`13`) → Wave 3 (`W12-14`~`18`)** 순서로 실행한다.
2. 각 항목은 지정된 검증 명령이 통과한 뒤에만 `w12-repair-tracker.csv`를 `done,100`으로 갱신한다.
3. Wave 종료마다 누적 완료율(`done / 18 * 100%`)을 산출해 다음 Wave로 넘어간다.
4. `W12-17`(`post-acceptance` 스냅샷 재생성)은 모든 `video-postproduction-skills/` 수정(`W12-13`, `W12-16`)이 끝난 뒤에 1회 실행한다.

| ID | Wave | 심각도 | 작업 | 주요 대상 파일 | 검증 명령 |
|---|---|---|---|---|---|
| `W12-01` | W1 | CRITICAL | 직접 CLI import 크래시 수리 | `previs_v2v/bundle.py`, `motion_kit/forced_captions.py` | `bundle.py check --help`, `forced_captions.py --help` |
| `W12-02` | W1 | CRITICAL | `rhythm-profile-map` 실존 ID + `--genre` + `DR03` 보정 | `rhythm-profile-map.yaml`, `stage_bridge.py`, `drama_rhythm_lint.py` | `pytest qa/test_stage_bridge.py test_drama_rhythm_lint.py` |
| `W12-03` | W1 | CRITICAL | 신설 3개 직행 경로 게이트/플랜/카드 면제 | `stage_gate.py`, `stage_bridge.py`, `suggest_cards.py` | `pytest test_stage_gate.py test_suggest_cards.py` |
| `W12-04` | W1 | CRITICAL | `project_home`·`folder-taxonomy` 76개 차단 해소 | `folder-taxonomy.json`, `project_home.py` | `pytest tests/test_project_home.py` |
| `W12-05` | W1 | HIGH | `anim_style` 브리지·죽은 카드 2장·`genre_profile` 보강 | `genre-aliases.yaml`, `genre_profile.py` | `pytest video-preproduction-skills/tests/ && gdk_build.py --check` |
| `W12-06` | W1 | CRITICAL | `DES-42`/`DES-43` 번호 충돌 해소 | `42-*.md`, `43-*.md`, `SKILL.md`, 4개 부서 `SKILL.md` | `python3 qa/check_md_links.py` |
| `W12-07` | W1 | HIGH | 누락 6개 route 프롬프트 카드 추가 | `prompt-guides/cards/*.md`, `prompt-guides/README.md` | `python3 prompt-guides/verify.py -q` |
| `W12-08` | W2 | CRITICAL | `cp2.Ledger` `production` 네임스페이스 보호 | `cp2/ledger.py` | `pytest video-preproduction-skills/tests/test_ledger.py` |
| `W12-09` | W2 | CRITICAL | `credit-estimate` 게이트별 분리 & `AP-VID` 검증 | `credit_gate.py`, `gmf.py`, `generation_manifest.py` | `pytest test_gmf.py` |
| `W12-10` | W2 | CRITICAL | `hybrid`/`previs` 인계 + VPR 재귀 + `silent`/`MUS-*`/`delivery` | `project_pre_to_pro.py`, `generation_manifest.py` | `pytest qa/ tests/` |
| `W12-11` | W2 | CRITICAL | `stage_bridge`/`journal`/`stage_hook` 경로 통일 & 실연결 | `production_journal.py`, `stage_bridge.py`, `stage_hook.py` | `pytest qa/test_stage_bridge.py` |
| `W12-12` | W2 | HIGH | `check_voice_consistency` ledger 연동 + `revisions`/`gmf` | `check_voice_consistency.py`, `revisions.py`, `gmf.py` | `pytest video-production-skills/tests/ && basedpyright` |
| `W12-13` | W2 | HIGH | Pro→Post `Handoff`/`Intake` 보강 + `project_pro_to_post.py` | `models.py`, `handoff.py`, `intake*.py`, `project_pro_to_post.py` | `basedpyright` + `prod-pytest` |
| `W12-14` | W3 | HIGH | 35개 부서 `SKILL.md` 공용 스크립트 배선 & 경로 수정 | `pre/*/SKILL.md`, `pro/*/SKILL.md` | `check_md_links.py` + `check-skills` + `check-package` |
| `W12-15` | W3 | HIGH | `genre-catalog` C11 + `motion_kit` 프리셋 4종 + DES-30 | `genre-master-catalog.xlsx`, `catalog_sync`, `presets/*.yaml`, `taxonomy.csv` | `catalog_sync.py --check` + `load_style_bible` |
| `W12-16` | W3 | HIGH | `caption-direction` 링크/가드 + `cli_work` `validate-job-session` | `caption-direction/SKILL.md`, `build_ass.py`, `cli_work.py` | `basedpyright postproduction` + `caption-standalone` |
| `W12-17` | W3 | CRITICAL | `video-postproduction-skills` acceptance 스냅샷 재생성 | `qa/implementation/current-test-{results.xml,scope.json}` | `check-acceptance video-postproduction-skills` (52/52) |
| `W12-18` | W3 | CRITICAL | `test_w12_repairs.py` + 전체 게이트 100% + 커밋/기록 | `qa/test_w12_repairs.py`, `w12-repair-tracker.csv`, `enhancement-tracker.csv` | `qa/run_gates.py --quick` (17/17) + `post-acceptance` (52/52) |
