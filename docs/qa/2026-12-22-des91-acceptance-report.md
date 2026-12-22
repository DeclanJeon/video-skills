# `DES-91` Acceptance Report — FLF2V 브리지 컴파일 고도화 & FrameAtlas 전환 아키타입

- 일자: `2026-12-22`
- 대상 설계: [91-flf2v-bridge-compilation-and-frameatlas-archetypes.md](../../video-preproduction-skills/docs/design/91-flf2v-bridge-compilation-and-frameatlas-archetypes.md)
- 참조 카탈로그: [flf2v-transition-archetypes.yaml](../../references/flf2v-transition-archetypes.yaml) (`api.frameatlas.ponslink.com`, `catalogVersion: cb0de52685c7`)

## 변경 파일

- 신규: `references/flf2v-transition-archetypes.yaml` (7종 전환 아키타입 카탈로그)
- 신규: `video-preproduction-skills/docs/design/91-flf2v-bridge-compilation-and-frameatlas-archetypes.md`
- 신규: `tests/test_des91_flf2v_bridge_and_archetypes.py`
- 수정: `video-preproduction-skills/scripts/cp2/paradigm_router.py` (`infer_transition_archetype`, `check_flf2v_pair_compatibility`, `shared_boundaries` 트림·호환성 메타데이터)
- 수정: `video-preproduction-skills/scripts/cp2/prompt_assemble.py` (`start_state`/`end_state`/`mid_beats`/`frame_transitions`/`transition_archetype`/`recommended_head_trim_frames` 보존 + `sub_packets` `flf2v_chain` 팬아웃)
- 수정: `video-preproduction-skills/scripts/cp2/prompt_compile.py` (오프닝 슬롯 앵커, 3막 시간 분할 브리지, `B4` 광원/질감/렌즈 보존, `B6` 정점 SFX 동기화, 안티모프 부정 가드, Kling `flf2v` 자동 `camera_control` 억제)
- 수정: `video-preproduction-skills/scripts/prompt_lint.py` (`VPC05` 아키타입 인식, `VPC08`, `VPC09`)
- 수정: `video-production-skills/production/canvas_graph.py` (`transition_archetype`, `recommended_head_trim_frames`, `next_head_trim_frames` 전달)
- 수정: `SKILL.md` (`references/flf2v-transition-archetypes.yaml` 및 `DES-91` 링크 배선)
- 수정: `references/lint-code-registry.csv` (`VPC08`, `VPC09` 등록)

## 검증 결과

| 검증 | 결과 |
|---|---|
| `qa/test_orchestrator_connectivity.py::test_no_orphan_root_references_and_schemas` + `DES-91`/`DES-90`/패러다임/조립/컴파일/린트 통합 suite | **82 passed in 8.46s** |
| `video-production-skills/tests/test_canvas_graph.py` | **6 passed in 0.06s** |
| `basedpyright production/canvas_graph.py` | **0 errors, 0 warnings, 0 notes** |
| `python3 scripts/design_doc_status_check.py check` | **OK: 0 error(s); legacy_unrecorded=0** |
| `python3 scripts/lint_code_registry.py check` | **OK: 0 error(s)** |
| `qa/check_md_links.py` | `references/flf2v-transition-archetypes.yaml`·`91-flf2v-*.md` 2건이 미추적(`??`) 상태라서 flagged됨(실파일 존재 확인, `git add` 시 해소) |

## QA 재검증 패치 내역

1. `SKILL.md`에 `references/flf2v-transition-archetypes.yaml`·`DES-91` 링크 배선(`test_no_orphan_root_references_and_schemas` PASS).
2. `cp2/prompt_compile.py`: `_ensure_tail_controls()` 쉼표 누락 수정(`no BGM, no black frames`), 타이트 예산용 `compact=True` 3막 브리지 및 하드 리밋(`prompt_limit['chars']`) 안전 트림 추가(`runway-gen4.5 <= 1000` 보장).
3. `cp2/prompt_assemble.py`: `flf2v` 조립 시 `B5` 오프닝/안착 문구 및 `B2` 안티모프 가드 주입(`fixed_block_hash` 불변 유지, 조립 직후 `VPC08` 0건).
4. `scripts/prompt_lint.py`: `VPC08` 정규식을 `settl(?:e|es|ing)` 및 `(?:no|zero)\s+black\s+frames`까지 인식하도록 보정.

## 결론

`P0`(브리지 데이터 배선 복구·`sub_packets` 팬아웃·경계 트림 전달), `P1`(FrameAtlas 6대 요소 컴파일 내재화·Kling 충돌 방지·Runway 1,000자 하드 리밋 보장), `P2`(`VPC05` 강화·`VPC08`/`VPC09` 등록·조립 직후 린트 정합) 모두 회귀 없이 통과했다.
