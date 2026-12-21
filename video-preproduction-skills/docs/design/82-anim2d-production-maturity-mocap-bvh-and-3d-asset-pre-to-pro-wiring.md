# DES-82 — `R-ANIM-2D` 프로덕션 성숙도 승격 · 모션캡쳐(`.bvh`/`.fbx`/`motion_ref`) 종단 배선 · `P2`→`P6` 3D 에셋(`MDL-nn`/Blender) 통합

- **문서 ID:** `DES-82` · **버전:** `r1` · **작성일:** 2026-12-21
- 상태: `active`
- **상위/연계 계약:** [DES-26](26-anim-2d-contract.md) · [DES-27](27-anim-3d-contract.md) · [DES-35](35-previs-v2v-camera-lock-contract.md) · [DES-46](46-bonedry-plate-and-complex-motion-contract.md) · [DES-49](49-reference-planner.md) · [DES-60](60-previs-first-class-clip-and-provider-neutral-motion-transfer.md) · [DES-81](81-previs-multihost-3d-bridge-and-anim3d-production-maturity.md)

## 목표

1. **Pillar 1 — `R-ANIM-2D` (`DES-26`) 정식 경로 승격 및 2D 전용 자동화**
   - `video-preproduction-skills/scripts/anim2d_bible.py`: 분류 체계의 13종 비-3D `anim_style` 무상표 프리셋, `presets`/`init`/`check` CLI 및 린트 코드 **`ATD01`–`ATD06`**(`references/lint-code-registry.csv` 등록).
   - `references/genre-crosswalk.yaml`: `by_medium_family.anim_2d` 및 13종 `by_anim_style`의 `prompt_style_lock`·`lookdev_preset` 전파.
   - `video-preproduction-skills/scripts/cp2/prompt_assemble.py`: `02_bible/ANIM2D_BIBLE.json` 수집, 스타일별 `[B1]`, 리미티드 타이밍(`on twos`/`on threes`), 대사 컷 단순화 3단계 입 모양 플랩 지시 자동 주입.
   - `references/route-registry.json` (`R-ANIM-2D: "implemented"`), `scripts/stage_bridge.py` (`medium_gap=false`, `P2`/`P3`/`P4`/`P6`/`QA4` `anim2d_bible.py check`), `suggest_cards.py` (`DRAFT_ROUTES`에서 제거).

2. **Pillar 2 — 모션캡쳐(`Mocap`) 프리→프로덕션 종단 배선**
   - **동작 참조 영상 (`motion_ref`):** `index_lint.py` 선택 보드 열 `motion_ref`(`REF`)·`mocap`(`MOC`)·`model_3d`(`MDL`) 추가, `refplanner.py`의 `videos` 슬롯 캡/`slot_budget['videos']`/`uploads`/`upload_order('video')` 지원, `prompt_assemble.py`의 `motion_ref` 비디오 슬롯 자동 결속.
   - **3D 스켈레톤 모캡 (`.bvh` / `.fbx` / 애니메이션 `.glb`):** `extras_schema.py` 화이트리스트 `mocap` 스키마 및 `M4` 승격, `planner.py` `M4` 자동 에스컬레이션, `vendor/bonedry/plateforge/src/main.rs`의 `load_bvh`/`load_anim` + `clean_mocap` + `retarget` 노출 및 바이너리 재빌드, `external_3d.py` Blender `.bvh`/`.fbx` 임포트 및 본 프록시 가시화.

3. **Pillar 3 — `P2`→`P6` 3D 에셋(`MDL-nn`/`.glb`) & `--plate-engine blender` 직결**
   - `cp2/ids.py` 및 `cp2/stage_gate.py`, `docs/design/03-artifact-index.md`에 `MDL`(`P2`, 3D 메쉬 `.glb`/`.blend`)·`MOC`(`P3`, 스켈레톤 모캡 `.bvh`/`.fbx`/`.glb`) 정식 아티팩트 ID 추가.
   - `plate.py` (`ENGINES = ("bonedry", "threejs", "blender")`), `pipeline.py` (`--plate-engine blender`, `preflight()`), `bundle.py` (`BN10`에서 `mocap`/`glb_assets` 지정 `M4` 컷에 `BLENDER` 허용; `THREEJS`는 계속 차단).
   - `external_3d.py` `render-stills` 서브커맨드 추가(`P4` 스토리보드용 시작/끝 3D 기준 PNG 추출).

## 승인 기록

| 날짜 | 전이 | 승인자 | 근거 | 비고 |
|---|---|---|---|---|
| 2026-12-21 | (신규) → `draft` | agent(agy) | `R-ANIM-2D` 계약 단독 공백, `.bvh`/`.fbx`/`motion_ref` 배선 단절, `MDL`/`MOC` 원장 ID 및 `--plate-engine blender` 통합 필요 확인 | |
| 2026-12-21 | `draft` → `review` | agent(agy) | 3-Pillar 설계 및 `DES-26` 승격 범위 확정 | |
| 2026-12-21 | `review` → `approved` | user | 사용자 승인("좋아 해야될 작업들을 진행하자. 지금 완성률이 더 필요한것들의 완성도를 올리기 위해 어떤 설계가 필요한지 파악해봐") | |
| 2026-12-21 | `approved` → `active` | agent(agy) | 구현, BoneDry/Blender `.bvh` 실측 렌더 및 수용 리포트(`docs/qa/2026-12-21-des82-acceptance-report.md`) 검증 완료 | |
