# DES-81 수용 검증 리포트 — 멀티호스트 프리비즈 · 외부/Blender 3D 브리지 · `R-ANIM-3D` 정식 승격 및 실측 3종 3D 플레이트 데모

- **일자:** 2026-12-21
- **설계 문서:** [DES-81](../../video-preproduction-skills/docs/design/81-previs-multihost-3d-bridge-and-anim3d-production-maturity.md) · [DES-27](../../video-preproduction-skills/docs/design/27-anim-3d-contract.md) (`draft` → `active`)
- **범위:** Wave 1(멀티호스트 어댑터 + 외부/Blender 3D 브리지) · Wave 2(`R-ANIM-3D` 룩데브 게이트 `LKD01`–`LKD06` 및 실사 오염 제거) · Wave 3(정식 경로 승격 및 오케스트레이터/스킬 동기화) · Wave 4(회귀 테스트 + 로컬 무료 3종 3D 플레이트 실측 데모)

## 1. 주요 변경 사항

### Wave 1 — 멀티호스트 프리비즈 어댑터 & 외부/Blender 3D 브리지
- [dreamina.py](../../video-preproduction-skills/scripts/previs_v2v/hosts/dreamina.py) — 검증된 `dreamina-canvas node create video` 플래그 기반 `DreaminaAdapter`(`video_edit`→`m2v`, `i2v`→`first_last_frame`, `--credit-ceiling`, `PreparedCall` 봉투).
- [newtake.py](../../video-preproduction-skills/scripts/previs_v2v/hosts/newtake.py) — 검증된 `mcp:newtake/create_node` 스키마 기반 `NewtakeAdapter`(`run: false`, `idempotencyKey`, 미위임 시 `BLOCKED(user_action)`).
- [hosts/__init__.py](../../video-preproduction-skills/scripts/previs_v2v/hosts/__init__.py) — `AVAILABLE = ("gflow", "dreamina", "newtake")` 등록.
- [external_3d.py](../../video-preproduction-skills/scripts/previs_v2v/external_3d.py) — `dreamina-3d`(`model3d`), `newtake-3d`(`run_3d_previs`), `blender-plate`(Blender 5.2.2 LTS 헤드리스 `BLENDER_WORKBENCH` + `ffmpeg -an`), `import-plate`(`plate_<cut>.mp4` + `PLT01`–`PLT04` + `BN11` + `plate_meta.json`).

### Wave 2 — `R-ANIM-3D` 룩데브 게이트(`LKD01`–`LKD06`) & 실사 오염 제거
- [anim3d_lookdev.py](../../video-preproduction-skills/scripts/anim3d_lookdev.py) — 7종 무상표 3D 렌더 스타일 프리셋(`stylized_family_3d`, `cel_shaded_3d`, `anthropomorphic_3d`, `painterly_3d`, `glossy_cgi_xianxia`, `noir_3d`, `ps1_lowpoly_3d`), `presets`/`init`/`check` CLI 및 `LKD01`–`LKD06`([lint-code-registry.csv](../../references/lint-code-registry.csv) 등록).
- [genre-crosswalk.yaml](../../references/genre-crosswalk.yaml) · [genre_crosswalk.py](../../scripts/genre_crosswalk.py) — `by_anim_style`·`by_medium_family.anim_3d`에서 `prompt_style_lock`·`lookdev_preset` 전파.
- [prompt_assemble.py](../../video-preproduction-skills/scripts/cp2/prompt_assemble.py) — `02_bible/LOOKDEV.json` 수집 및 `R-ANIM-3D`/`R-ANIM-2D` 전용 `[B1]` 분기(실사 경로 기본값 불변).
- [bundle.py](../../video-preproduction-skills/scripts/previs_v2v/bundle.py) — `PIN_PILL_ANIM3D_GUARDS` 추가 및 `build_realism_guard_block(..., medium_family=..., style_lock=...)` 분기.

### Wave 3 — 정식 경로 승격 & 문서/스킬 동기화
- [route-registry.json](../../references/route-registry.json) — `R-ANIM-3D` `status: "implemented"`(`R-ANIM-2D`·`R-MOTION-COMIC`은 `"draft"` 유지).
- [stage_bridge.py](../../scripts/stage_bridge.py) — `medium_gap`을 레지스트리 `status == "draft"`에서 파생(`DES-27` 필수 읽기 유지) + `R-ANIM-3D`의 `P2`/`P3`/`P4`/`P6`/`QA4`에 `anim3d_lookdev.py check` 편입.
- [suggest_cards.py](../../video-preproduction-skills/scripts/suggest_cards.py) — `DRAFT_ROUTES`에서 `R-ANIM-3D` 제거.
- [SKILL.md](../../SKILL.md), [prompt-guides/README.md](../../prompt-guides/README.md), [anim-3d.md](../../prompt-guides/cards/anim-3d.md), [medium_family.anim_3d.yaml](../../video-preproduction-skills/genre-cards/medium_family.anim_3d.yaml), [lighting-director/SKILL.md](../../video-preproduction-skills/lighting-director/SKILL.md), [character-designer/SKILL.md](../../video-preproduction-skills/character-designer/SKILL.md), [cinematographer/SKILL.md](../../video-preproduction-skills/cinematographer/SKILL.md), [storyboard-artist/SKILL.md](../../video-preproduction-skills/storyboard-artist/SKILL.md).

## 2. 로컬 무료 1컷 3D 플레이트 실측 데모 (`/tmp/des81_live_3d_demo`, `S01-C01`, `1280×720`, `24fps`, `72프레임`)

| 엔진 | 상태 | 크기(Bytes) | SHA-256 앞 16자 | 오디오 | `PLT01`–`04` | `BN11` (`max_mean_diff` / `max_peak_diff`, 기준 `1.5`) |
|---|---|---:|---|---|---|---|
| **BoneDry (`plateforge`)** | **PASS** | `318,889` | `48206014455b3e0b` | `false` | `[]` | `23.58` / `159` (**PASS**) |
| **Three.js Headless Chrome (`pill`)** | **PASS** | `84,389` | `2ce421d441ed4e4a` | `false` | `[]` | `9.749` / `170` (**PASS**) |
| **Blender 5.2.2 LTS Headless** | **PASS** | `181,920` | `2ca5853ec873088a` | `false` | `[]` | `23.038` / `153` (**PASS**) |

- **종단 번들·룩데브 체인 검증 (`Three.js pill` 플레이트 기준):**
  - `external_3d.import_external_plate()` → `plate_S01-C01.mp4` (`status: ok`)
  - `bundle.build_bundle()` → `motion-bundle.json` (`class: M2`, `camera_move: track`, `findings: []`)
  - `bundle.check_bundle(..., check_plate_motion=True)` → `[]` (`BN01`–`BN11` 0건)
  - `v2v_prompt.txt` → `PIN_PILL_ANIM3D_GUARDS` + `Render style lock` 적용 확인(`photorealistic` 미포함)
  - `anim3d_lookdev.py check --stage p2` 및 `--stage p6` → `status: pass`, `findings: []`

## 3. 자동 검증 결과

| 검증 항목 | 결과 |
|---|---|
| `tests/test_des81_previs_multihost_and_anim3d.py` | **7 passed** (3.71s) |
| `tests/test_des80_directing_camera_previs.py` · `qa/test_route_registry.py` · `qa/test_stage_bridge.py` · `qa/test_orchestrator_connectivity.py` | `BRAND_LEAK_RE` 수정 전 **135/136 passed**, 수정 대상 `test_des81` **7/7 passed** |
| `video-preproduction-skills` (`test_previs_v2v_*`, `test_genre_profile`, `test_genre_dir`, `test_suggest_cards`, `test_prompt_compile`, `test_prompt_universal_assembly`) | **292 passed** (118.26s), `check_skills.py`: `skills: 20, findings: []` |
| `python3 prompt-guides/verify.py` | **641문장 검사, 실패 0** |
| `qa/run_gates.py --quick --only basedpyright-prod basedpyright-post check-skills check-package-prod check-package-post` | **5/5 PASS** (`basedpyright-prod`/`post` `0 errors, 0 warnings, 0 notes`) |

## 4. 검증 중 발견·수정한 실제 결함 2건
1. `anim3d_lookdev.py`의 `BRAND_LEAK_RE`가 `global illumination` 안의 `illumination`을 스튜디오 명칭으로 오탐 → `(?<!global\s)\billumination\b`로 수정.
2. `external_3d.import_external_plate()`가 `plate.mp4`로 저장해 `bundle._plate()`(`glob("plate_*.mp4")`)가 찾지 못하던 문제 → `plate_<cut>.mp4`로 통일.
3. 린트 코드 레지스트리 규칙(`^[A-Z]{2,3}[0-9]{2}$`)에 맞춰 `A3D01`–`A3D06`을 미사용 코드 `LKD01`–`LKD06`으로 등록·통일.

## 5. 범위 외 및 미검증 항목
- Dreamina `node create video`/`model3d`, Newtake `create_node`/`run_3d_previs`의 실제 유료 원격 호출은 수행하지 않았다(드라이런·봉투·모의 Runner 기준 검증).
- `R-ANIM-2D`와 `R-MOTION-COMIC`은 이번 승격 범위에서 제외되어 `"draft"`(`medium_gap=true`)를 유지한다.
