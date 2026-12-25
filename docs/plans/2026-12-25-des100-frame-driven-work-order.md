# DES-100 작업지시서 — 프레임 주도 러프 프리프로덕션 모드 (`preprod_mode: "frame_driven"`)

- **작성일:** 2026-12-25
- **설계 정본:** [DES-100](../../video-preproduction-skills/docs/design/100-frame-driven-rough-preprod-mode.md)
- **목표:** 기존 `standard` 15단계 모드를 100% 하위 호환 기본값으로 유지하면서, 러프 프리프로덕션(`P0/P1/QA1/P2/P4`) → 프로덕션 `Start/End 프레임 고정 → 프롬프트 보완 → 생성 → QA5` 루프를 지원하는 `preprod_mode: "frame_driven"`을 구현·검증·반영한다.

## 작업 목록

| # | 대상 파일 | 변경 내용 | 완료 기준 |
|---|---|---|---|
| W1 | `video-preproduction-skills/scripts/cp2/stage_gate.py` | `PREPROD_MODES`, `FRAME_DRIVEN_SKIPS`, `preprod_mode(project)` 추가. `frame_driven` 시 `DNT/P3/QA2/P5/QA3/ANIM/QA-A/P6/QA4` 스킵, `P4`에서 `STB*.md` 선택화 및 타임라인 선택 검사, `P4`에 `frame_driven` 일관성 스코프 적용, `evaluate()` 반환에 `preprod_mode` 포함 | `frame_driven` 프로젝트가 `P0..P2+P4` 완료만으로 `pre_complete=True` 반환 |
| W2 | `video-preproduction-skills/scripts/consistency_obligations.py` | `SCOPES`에 `"frame_driven"` 추가 및 `frame_driven(model)` 구현 (`story` + 구조적 `board_coverage`/`refs_resolve` + `refs` 레이어 `ref_file`/`ref_matches`만 필수, 패널·시트·세부 보드 서술 검사 제외) | `consistency_gate.status(root, "frame_driven")` 및 `blockers()` 정상 작동 |
| W3 | `video-preproduction-skills/scripts/index_lint.py` | `preprod_mode == "frame_driven"`일 때 `DNT`/`LOOK` 헤더 선택화, 10-컬럼 러프 보드 프로필(`cut`, `scene`, `beats`, `dialogue_text`, `characters_visible`, `location`, `props`, `panel_scale`, `start_source`, `end_state`) 검증, `IX08`–`IX22` 세부 규칙 컬럼 면제, `dialogue_text` JSON 키 기반 대사 원문(`IX05`/`IX06`) 검증 유지 | 10-컬럼 러프 보드 0 오류 통과, 대사 변조/미등록 핀은 계속 차단 |
| W4 | `scripts/project_pre_to_pro.py` | `frame_driven` 러프 보드에서 선택 `t_start`/`t_end`(균등 러프 산출), 선택 `panels`(`<cut>-P1` 기본 합성), `dialogue_text` 기반 `d_ids` 추출, `DNT`/`LOOK` 선택 해석 지원. `source_map`에 `preprod_mode` 및 `frame_driven_workflow` 기록 | `project_pre_to_pro()` exit 0 및 3개 산출물 정상 생성 |
| W5 | `video-preproduction-skills/scripts/scene_prompt_compile.py`, `scene_production_emit.py`, `cp2/prompt_compile.py` | `frame_refinement_note` 지원(렌더링·사이드카 보존·`_frame_refinement_clause` 주입·`provider_params` 표기), `preprod_mode` 전파, 대사 원문 싱크 유지 | `frame_refinement_note`가 컴파일 프롬프트·사이드카에 반영되고 `standard` 무영향 |
| W6 | `scripts/direction_brief.py`, `scripts/stage_bridge.py`, `SKILL.md`, `video-preproduction-skills/storyboard-artist/SKILL.md`, `video-production-skills/production-supervisor/SKILL.md` | `preprod_mode` CLI/스키마/브리프/브릿지 노출, `GEN` 단계 3단계 프레임 주도 루프 주입, 러프 보드 및 프로덕션 루프 문서화 (`SKILL.md` `QA-LOGIC` 1회 유지) | `direction_brief`, `stage_bridge`, `test_qa1_lane_d` 통과 |
| W7 | `video-preproduction-skills/tests/test_des100_frame_driven_mode.py` + `video-preproduction-skills/CHANGELOG.md` | 전 6개 축 단위·통합 테스트 작성, `pytest`·`design_doc_status_check`·`lint_code_registry`·`check_md_links` 검증, 커밋·`DES-100` `active` 승격·`STATUS.md` 갱신·푸시·세컨드브레인 로그 기록 | 신규·기존 테스트 통과, 거버넌스 0 오류 |
