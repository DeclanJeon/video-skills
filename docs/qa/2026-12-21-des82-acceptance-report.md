# DES-82 수용 검증 리포트 — `R-ANIM-2D` 정식 승격 · 모션캡쳐(`.bvh`/`.fbx`/`motion_ref`) 종단 배선 · `MDL`/`MOC` & `--plate-engine blender` 통합

- **일자:** 2026-12-21
- **설계 문서:** [DES-82](../../video-preproduction-skills/docs/design/82-anim2d-production-maturity-mocap-bvh-and-3d-asset-pre-to-pro-wiring.md) · [DES-26](../../video-preproduction-skills/docs/design/26-anim-2d-contract.md) (`draft` → `active`) · [DES-03](../../video-preproduction-skills/docs/design/03-artifact-index.md)
- **범위:** Pillar 1(`R-ANIM-2D` 13종 바이블·`ATD01`–`ATD06`·정식 승격) · Pillar 2(`motion_ref` + `.bvh`/`.fbx`/`.glb` 스켈레톤 모캡 종단 배선) · Pillar 3(`MDL`/`MOC` 원장 ID + `pipeline.py --plate-engine blender` + `render-stills`)

## 1. 주요 변경 사항

### Pillar 1 — `R-ANIM-2D` (`DES-26`) 정식 경로 승격
- [anim2d_bible.py](../../video-preproduction-skills/scripts/anim2d_bible.py) — 13종 비-3D `anim_style` 무상표 프리셋, `presets`/`init`/`check` CLI 및 **`ATD01`–`ATD06`**([lint-code-registry.csv](../../references/lint-code-registry.csv) 등록). `ATD06`은 Pillow로 `04_board/panels/*.png` 간 엣지 밀도·평균 채도 편차를 검사한다.
- [genre-crosswalk.yaml](../../references/genre-crosswalk.yaml) — `by_medium_family.anim_2d` 및 13종 `by_anim_style` `prompt_style_lock`·`lookdev_preset` 등록.
- [prompt_assemble.py](../../video-preproduction-skills/scripts/cp2/prompt_assemble.py) — `02_bible/ANIM2D_BIBLE.json` 수집, 스타일별 `[B1]`, 리미티드 타이밍(`on twos`/`on threes`), 대사 컷 단순화 3단계 입 모양 플랩 지시 자동 주입.
- [route-registry.json](../../references/route-registry.json) (`R-ANIM-2D: "implemented"`, `R-MOTION-COMIC`은 `"draft"` 유지), [stage_bridge.py](../../scripts/stage_bridge.py) (`P2`/`P3`/`P4`/`P6`/`QA4`에 `anim2d_bible.py check` 편입), [suggest_cards.py](../../video-preproduction-skills/scripts/suggest_cards.py) (`DRAFT_ROUTES`에서 제거), [SKILL.md](../../SKILL.md), [prompt-guides/README.md](../../prompt-guides/README.md), [anim-2d.md](../../prompt-guides/cards/anim-2d.md), [medium_family.anim_2d.yaml](../../video-preproduction-skills/genre-cards/medium_family.anim_2d.yaml), 부서 스킬 3종([character-designer](../../video-preproduction-skills/character-designer/SKILL.md), [performance-director](../../video-preproduction-skills/performance-director/SKILL.md), [film-editor](../../video-preproduction-skills/film-editor/SKILL.md)).

### Pillar 2 — 모션캡쳐(`Mocap`) 프리→프로덕션 종단 배선
- [index_lint.py](../../video-preproduction-skills/scripts/index_lint.py) — 선택 보드 열 `motion_ref`(`REF`), `mocap`(`MOC`), `model_3d`(`MDL`) 추가(기존 보드 하위 호환).
- [refplanner.py](../../video-preproduction-skills/scripts/cp2/refplanner.py) · [prompt_assemble.py](../../video-preproduction-skills/scripts/cp2/prompt_assemble.py) — 보드 `motion_ref`/`mocap` → `videos` 슬롯 캡, `slot_budget['videos']`, `uploads`(`kind='video'`), `upload_order('video')`, `role='motion_ref'` 자동 결속.
- [extras_schema.py](../../video-preproduction-skills/scripts/previs_v2v/extras_schema.py) · [planner.py](../../video-preproduction-skills/scripts/previs_v2v/planner.py) — `mocap`(`.bvh`/`.glb`/`.fbx` 화이트리스트·경로 순회 차단) 및 `glb_assets` 검증, `mocap` → `M4` 자동 승격.
- [plateforge/src/main.rs](../../video-preproduction-skills/vendor/bonedry/plateforge/src/main.rs) — `load_bvh`/`load_anim` + `clean_mocap` + `retarget` 노출 및 `vendor/bonedry/target/release/plateforge` 재빌드 완료(25.38s).
- [external_3d.py](../../video-preproduction-skills/scripts/previs_v2v/external_3d.py) — Blender `.bvh`(`bpy.ops.import_anim.bvh`)/`.fbx`(`bpy.ops.import_scene.fbx`) 임포트 및 본 캡슐 프록시 가시화.

### Pillar 3 — `MDL`/`MOC` 원장 ID & `--plate-engine blender` 직결
- [ids.py](../../video-preproduction-skills/scripts/cp2/ids.py) · [stage_gate.py](../../video-preproduction-skills/scripts/cp2/stage_gate.py) — `MDL`(`P2`), `MOC`(`P3`) 정식 아티팩트 ID 추가.
- [plate.py](../../video-preproduction-skills/scripts/previs_v2v/plate.py) · [pipeline.py](../../video-preproduction-skills/scripts/previs_v2v/pipeline.py) · [bundle.py](../../video-preproduction-skills/scripts/previs_v2v/bundle.py) — `ENGINES = ("bonedry", "threejs", "blender")`, `auto` 모드에서 `.fbx`/`glb_assets` 감지 시 Blender 선택, `--plate-engine blender`, `preflight()` 선택 항목, `BN10`에서 `mocap`/`glb_assets` 보유 `M4` 컷에 `BLENDER` 허용(`THREEJS`는 계속 차단).
- [external_3d.py](../../video-preproduction-skills/scripts/previs_v2v/external_3d.py) — `render_storyboard_stills()` / `render-stills` CLI 추가(`P4` 시작/중간/끝 PNG 추출).

## 2. 실측 검증 결과

| 검증 항목 | 결과 |
|---|---|
| `tests/test_des82_anim2d_mocap_and_3d_pipeline.py` (실제 `.bvh` 모캡 `1280×720` `24f` **BoneDry `plateforge` + `pipeline.py --plate-engine blender` + `render_storyboard_stills`** 포함) + `test_des81` + `test_des80` + `qa/test_route_registry` + `qa/test_stage_bridge` + `qa/test_stage_gate` + `qa/test_orchestrator_connectivity` | **207 passed** (46.67s) |
| `video-preproduction-skills` (`test_previs_v2v_*`, `test_genre_*`, `test_suggest_cards`, `test_index_lint*`, `test_refplanner*`, `test_prompt_*`) | **374/374 passed** (구 DES-50/draft 단언 3건 갱신 후 재실행 61 passed, 10.60s; `check_skills.py` 20 skills, `findings: []`) |
| `python3 prompt-guides/verify.py` | **641문장 검사, 실패 0** |
| `qa/run_gates.py --quick --only basedpyright-prod basedpyright-post check-skills check-package-prod check-package-post` | **5/5 PASS** (`basedpyright-prod`/`post` `0 errors, 0 warnings, 0 notes`) |
| `plateforge` Release 바이너리 재빌드 (`build_plateforge.sh`) | **Finished in 25.38s** (오류 0) |

## 3. 검증 중 발견·수정한 사항
1. `plateforge/src/main.rs`: `extras_path` 소유권 이동 에러(`E0382`) → `extras_path.as_ref()`로 수정 후 재빌드 통과.
2. `test_previs_v2v_pipeline.py`·`test_previs_v2v_threejs.py`의 구 `DES-50` 단언(`"blender" not in items`)을 `"optional"` 비차단 계약 검증으로 갱신하고, `test_suggest_cards.py`의 draft 가드레일 검증을 `R-MOTION-COMIC` 직접 호출로 갱신.

## 4. 범위 외 및 유의 사항
- `R-MOTION-COMIC`은 기존대로 `"draft"`(`medium_gap=true`) 상태를 유지한다.
- `.fbx` 모캡 임포트는 Blender 전용이며 `BoneDry plateforge`는 `.bvh` 및 애니메이션 `.glb`를 지원한다(`.fbx` 입력 시 명확한 오류로 `--plate-engine blender`를 안내).
- `vendor/bonedry/target/`는 로컬 빌드 산출물(`.gitignore`)이며 `plateforge/src/main.rs`가 저장소에 추적된다.
