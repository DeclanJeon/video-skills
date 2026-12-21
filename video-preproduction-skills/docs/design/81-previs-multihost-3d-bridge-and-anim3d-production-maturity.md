# DES-81 — 멀티호스트 프리비즈 어댑터 · 외부/Blender 3D 브리지 · `R-ANIM-3D` 프로덕션 성숙도 승격

- **문서 ID:** `DES-81` · **버전:** `r1` · **작성일:** 2026-12-21
- 상태: `active`
- **상위/연계 계약:** [DES-27](27-anim-3d-contract.md) · [DES-35](35-previs-v2v-camera-lock-contract.md) · [DES-46](46-bonedry-plate-and-complex-motion-contract.md) · [DES-50](50-threejs-plate-fallback-and-viewer.md) · [DES-60](60-previs-first-class-clip-and-provider-neutral-motion-transfer.md) · [DES-63](63-previs-pill-character-drift-and-reverse-analysis.md) · [DES-80](80-directing-camera-continuity-and-previs-integrity.md)

## 목표

1. **Wave 1 — 멀티호스트 `MotionTransferAdapter` 및 외부/Blender 3D 브리지**
   - `video-preproduction-skills/scripts/previs_v2v/hosts/dreamina.py`: 검증된 `dreamina-canvas node create video` 플래그 기반 `DreaminaAdapter`(`video_edit`→`m2v`, `i2v`→`first_last_frame`) 추가. 유료 제출은 항상 `PreparedCall`(`submitted=False`) / `--credit-ceiling` 승인 경로를 따른다.
   - `video-preproduction-skills/scripts/previs_v2v/hosts/newtake.py`: 검증된 Newtake MCP `create_node` 스키마 기반 `NewtakeAdapter` 추가. 서브프로세스 환경에서 직접 호출하지 않고 `mcp:newtake/create_node` 봉투를 생성하며 미위임 실행 시 `BLOCKED(user_action)`으로 멈춘다.
   - `video-preproduction-skills/scripts/previs_v2v/hosts/__init__.py`: `AVAILABLE = ("gflow", "dreamina", "newtake")` 등록.
   - `video-preproduction-skills/scripts/previs_v2v/external_3d.py`: `dreamina-3d`(`dreamina-canvas node create model3d`), `newtake-3d`(`mcp:newtake/run_3d_previs`), `blender-plate`(Blender 5.x 헤드리스 Z-up 플레이트 렌더 + `ffmpeg -an` 무음 mux), `import-plate`(`PLT01`–`PLT04` + `BN11` + `plate_meta.json`) CLI·라이브러리 구현.

2. **Wave 2 — `R-ANIM-3D` 룩데브 게이트(`LKD01`–`LKD06`) 및 실사 오염 제거**
   - `video-preproduction-skills/scripts/anim3d_lookdev.py`: 7종 무상표 3D 렌더 스타일 프리셋(`stylized_family_3d`, `cel_shaded_3d`, `anthropomorphic_3d`, `painterly_3d`, `glossy_cgi_xianxia`, `noir_3d`, `ps1_lowpoly_3d`), `presets`/`init`/`check` CLI 및 `LKD01`–`LKD06` 검사 구현(`references/lint-code-registry.csv` 등록).
   - `references/genre-crosswalk.yaml` 및 `scripts/genre_crosswalk.py`: `by_anim_style`·`by_medium_family.anim_3d`에서 `prompt_style_lock`·`lookdev_preset`을 전파해 `prompt_compile.py`의 `b2_protected`에 고정 유지.
   - `video-preproduction-skills/scripts/cp2/prompt_assemble.py`: `02_bible/LOOKDEV.json` 수집 및 매체별 `[B1]` 분기(`R-ANIM-3D`·`R-ANIM-2D`에서 `live-action`/`film grain`/`realistic skin texture` 제거, 실사 기본 경로 바이트 단위 유지).
   - `video-preproduction-skills/scripts/previs_v2v/bundle.py`: `PIN_PILL_ANIM3D_GUARDS` 추가 및 `build_realism_guard_block(..., medium_family=..., style_lock=...)` 매체 분기(실사 경로 기본값 불변).

3. **Wave 3 — `R-ANIM-3D` 정식 경로 승격 및 오케스트레이터·부서 스킬 연동**
   - `references/route-registry.json`: `R-ANIM-3D` `status: "implemented"` 승격(`R-ANIM-2D`·`R-MOTION-COMIC`은 `"draft"` 유지).
   - `scripts/stage_bridge.py`: `medium_gap`을 레지스트리 `status == "draft"`에서 파생하도록 전환하고(`DES-27` 필수 읽기는 유지), `R-ANIM-3D`의 `P2`/`P3`/`P4`/`P6`/`QA4`에 `anim3d_lookdev.py check`를 필수 명령으로 편입.
   - `video-preproduction-skills/scripts/suggest_cards.py`: `DRAFT_ROUTES`에서 `R-ANIM-3D` 제거.
   - `SKILL.md`, `prompt-guides/README.md`, `prompt-guides/cards/anim-3d.md`, `video-preproduction-skills/genre-cards/medium_family.anim_3d.yaml`, 부서 스킬(`lighting-director`, `character-designer`, `cinematographer`, `storyboard-artist`) 동기화.

4. **Wave 4 — 회귀 테스트 및 로컬 무료 1컷 3D 플레이트 실측 스모크 데모**
   - `tests/test_des81_previs_multihost_and_anim3d.py` 작성.
   - 임시 디렉터리(`/tmp/des81_live_3d_demo`)에서 BoneDry(`plateforge`), Three.js(`pill`), Blender 5.2.2 LTS 헤드리스 3종으로 실제 1컷 `plate.mp4` 렌더 → `ffprobe`·`PLT01`–`PLT04`·`BN11`·`build_bundle`·`gen_sidecar`·`anim3d_lookdev.py check --strict` 실측 검증 결과를 수용 리포트에 기록한다.

## 승인 기록

| 날짜 | 전이 | 승인자 | 근거 | 비고 |
|---|---|---|---|---|
| 2026-12-21 | (신규) → `draft` | agent(agy) | 프리비즈/3D 완성도 점검에서 단일 호스트(`gflow`)·외부 3D 미배선·`R-ANIM-3D` 실사 오염/계약 단독 공백 확인 | |
| 2026-12-21 | `draft` → `review` | agent(agy) | `DES-81` 4-Wave 범위 및 `DES-27` 승격 조건 확정 | |
| 2026-12-21 | `review` → `approved` | user | 사용자 승인("응 진행해줘 그리고 3D 애니메이션 제작 부분의 로직의 완성도를 올리는 작업도 진행하자.") | |
| 2026-12-21 | `approved` → `active` | agent(agy) | Wave 1~4 구현, 로컬 3종 3D 플레이트 실측 데모 및 수용 리포트(`docs/qa/2026-12-21-des81-acceptance-report.md`) 검증 완료 | |
