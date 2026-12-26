# DES-100 — 프레임 주도 러프 프리프로덕션 모드 (`preprod_mode: "frame_driven"`)

- **문서 ID:** `DES-100` · **버전:** `r3` · **작성일:** 2026-12-25
- 상태: `active`
- **상위/연계 계약:** [DES-03](03-artifact-index.md) · [DES-36](36-preproduction-completeness-contract.md) · [DES-47](47-provider-doc-sync-and-model-prompt-compiler.md) · [DES-63](63-previs-pill-character-drift-and-reverse-analysis.md) · [DES-91](91-flf2v-bridge-compilation-and-frameatlas-archetypes.md) · [DES-96](96-consistency-loop-gate-contract.md) · [DES-98](98-newtake-mediakit-craft-and-control-enhancements.md)
- **적용 부서:** `production-director`, `storyboard-artist`, `production-supervisor`, `production-qa`

---

## 1. 목적 및 배경

기존 `video-skills` 표준 모드(`preprod_mode: "standard"`)는 15단계 풀 게이트(`P0 → P1 → QA1 → P2 → DNT → P3 → P4 → QA2 → P5 → QA3 → P5B_VOICE → ANIM → QA-A → P6 → QA4`)를 거쳐 씬·컷·패널·애니매틱·프롬프트를 프리프로덕션에서 완전히 동결한 뒤 프로덕션에 진입한다. 이 방식은 대규모 시리즈·외주 납품·복잡한 앙상블 프로젝트에서는 강력하지만, **실전 AI 영상 제작의 핵심 워크플로우**인:

> **"스토리(`P1`)와 캐릭터/장소/소품 기준 에셋(`P2`)만 단단히 잠그고, 씬·컷은 러프 보드(`P4`)로 빠르게 잡은 뒤, 프로덕션에서 각 컷의 시작/끝 참조 프레임을 먼저 생성·고정하고 그 실제 이미지를 보면서 프롬프트를 보완해 영상을 생성하는 방식"**

을 강제 풀 게이트로 가로막아, 프로덕션 진입 전에 불필요한 중간 단계(`DNT`, `P3`, `QA2`, `P5`, `QA3`, `ANIM`, `QA-A`, `P6`, `QA4`)와 25개 이상의 세부 보드 컬럼을 채워야 하는 병목이 있었다.

`DES-100`은 기존 `standard` 모드를 기본값으로 **100% 하위 호환 유지**하면서, 선택형 **`preprod_mode: "frame_driven"`** 모드를 도입해 프리→프로 경계를 실전 AI 제작 흐름에 맞게 경량화한다.

---

## 2. 모드 선언 및 해석 규칙

### 2.1 허용 값 및 신규/구 프로젝트 기본값 (`r4`)
- `standard` (**신규 AI 영상 제작 기본값 · 정밀 설계 + 선택적 Start/End 프레임 잠금 & `prev_tail` 체이닝**): 정밀 프리프로덕션(대본·페르소나·보이스·전 에셋·정밀 보드·연기/FACS·95%+ 프롬프트 재현율 QA)으로 일관성을 100% 확보한 뒤, 프로덕션에서는 필요한 컷만 시작/끝 키프레임을 선별 잠금(`frame_lock.py` `FD01`–`FD04`)하고 연속 컷은 직전 채택 클립의 선명한 마지막 프레임(`tail_extract.py` → `prev_tail`)으로 자동 체이닝한다. `project_home.py create`, `direction_brief.py init`, `genre_dir.py build`가 별도 러프 지시가 없으면 자동으로 `"standard"`를 기록한다.
- `frame_driven` (**선택형 초고속/러프 프리 모드**): `P0/P1/QA1/P2/P4` 경량 러프 프리 → 프로덕션 프레임 주도 3단계 루프 모드. 아래 조건에서 선택된다(`cp2/stage_gate.py` `resolve_default_preprod_mode()`):
  1. 명시적 `--preprod-mode frame_driven` 지정
  2. 요청 문구에 러프/초고속 키워드 포함(`러프로`, `러프 프리`, `러프 보드`, `초고속 테스트`, `rough preprod`, `frame_driven` 등) — 단 프리 전용 경로(`R-ANIMATIC`, `R-STILLS`, `R-WEBTOON-SHORTS`)와 `scope="pre"`는 항상 `standard` 유지

### 2.2 단일 진실 원천 (우선순위)
`cp2/stage_gate.py`의 `preprod_mode(project)` 함수가 아래 순서로 최초 선언 값을 읽는다:
1. `00_brief/index.json` → `"preprod_mode"`
2. `00_brief/direction-brief.json` → `"preprod_mode"`
3. `04_board/index-header.json` → `"preprod_mode"`
4. `project_home.json` → `"preprod_mode"`

하위 호환을 위해 어느 파일에도 키가 없으면 `"standard"`를 반환한다.

---

## 3. 단계 게이트 계약 (`stage_gate.py`)

`preprod_mode == "frame_driven"`일 때 스킵되는 단계:
```python
FRAME_DRIVEN_SKIPS = ("DNT", "P3", "QA2", "P5", "QA3", "ANIM", "QA-A", "P6", "QA4")
```

### 3.1 유지되는 필수 프리프로덕션 단계
| 단계 | 역할 | 잠금 대상 (불변) |
|---|---|---|
| `P0` | 브리프·벤치마크·GPR | 프로젝트 방향·화면비·목적 |
| `P1` | `SYN` / `PLT` / `SCR` | 서사 구조·비트·대사 원문(`Dnnn`)·`speech-timing` |
| `QA1` | 스토리·반응 검수 (`QAR-1`) + 일관성 `story` | 시놉↔플롯↔대본 정합성 100% |
| `P2` | `WLD` / `CHR` / `LOC` / `PRP` / `SND` + 기준 시트 이미지 | 인물·장소·소품 외형 및 앵커 SSOT |
| `P4` | 러프 보드 (`04_board/index.csv` + `index-header.json`, `STB*.md` 선택) + 일관성 `frame_driven` | 컷 순서·등장인물·장소·소품·대사 배정·`end_state` |
| `P5B_VOICE` | (조건부) 보이스 클론이 필요한 경우에만 유지 | 캐릭터 보이스 참조 |

- 위 필수 단계가 완료되고 `ledger.json`에 등록되면 `stage_gate.evaluate(project)["pre_complete"]`가 `True`가 되어 `project_pre_to_pro.py` 진입이 허용된다.
- `P4`에서 `STB*.md`는 선택(있으면 수집·해시 검증, 없어도 `04_board/index.csv` + `index-header.json`만으로 통과).
- `P4` 타임라인 검사(`_timeline_findings`)는 `frame_driven`에서 행에 `t_start`/`t_end`가 모두 채워진 경우에만 `TL01`–`TL04`를 실행한다(러프 보드에서 시간 미확정 허용).

---

## 4. 일관성 루프 범위 축소 (`consistency_obligations.py` · `consistency_gate.py`)

기존 `SCOPES = ("story", "board", "images")`에 **`"frame_driven"`** 스코프를 추가한다.

- **포함(필수):**
  - `story` 레이어 전체 (`story_structure`, `syn_in_plt`, `plt_in_scr`, `scr_grounded`)
  - `board` 구조적 불변 계약 (`board_coverage:index`, `refs_resolve:<cut>`, `board_coverage:<cut>`, `board_coverage:<scene>`, `board_coverage:<Dnnn>`)
  - `assets` 최소 바이블 존재 (`asset_used:bible`)
  - `refs` 레이어 전체 (`ref_file:<CHR>`, `ref_file:<ref>/<path>`, `ref_matches:<ref>/<path>`) — P2 기준 시트 이미지가 바이블과 일치하는지 검증
- **이연(프로덕션 프레임 잠금 이후 또는 미강제):**
  - `action_in_board`, `continuity`, `cut_grounded`, `cut_refs_complete`, `cut_assets`, `persona`, `doc_consistent`, `panel_file`, `panel_identity..panel_framing`, `panel_continuity`, `panel_defects`, `sheet_coverage`, `prompt_matches`
- `stage_gate.py`는 `preprod_mode == "frame_driven"`일 때 `QA1`에서는 `story` 스코프를, `P4`에서는 `frame_driven` 스코프를 적용한다(`consistency/contract.json`이 있는 프로젝트에만 작동).

---

## 5. 러프 보드 10-컬럼 프로필 (`index_lint.py`)

`preprod_mode == "frame_driven"`일 때 `index_lint.py`는 경량 러프 보드 규칙을 적용한다.

### 5.1 헤더 완화 (`04_board/index-header.json`)
- 필수 단일 핀: `BRF`, `BOR`, `SYN`, `PLT`, `SCR`, `WLD`, `SND` (`DNT`, `LOOK`은 선택)
- 필수 메타: `runtime_s`, `aspect`, `fps`, `audio_path`

### 5.2 러프 보드 10개 핵심 열 (`ROUGH_BOARD_REQUIRED`)
1. `cut` (고유 컷 ID `Snn-Cnn`)
2. `scene` (`SCR@vN` 씬 참조)
3. `beats` (`PLT@vN#Bnn` 비트 참조)
4. `dialogue_text` (대사 JSON `{"D001": "..."}` 또는 빈 값/`{}` — 대사 원문 불변 검증 `IX05`/`IX06` 유지; 별도 `dialogue` 열이 없어도 `dialogue_text` 키에서 `Dnnn`을 추출해 검증)
5. `characters_visible` (`CHR-*@vN` 또는 `none`)
6. `location` (`LOC-*@vN` / `SET-*@vN` / `ENV-*@vN`)
7. `props` (`PRP-*@vN` 또는 `none`)
8. `panel_scale` (러프 샷 규모: 예 `WS`, `MS`, `MCU`, `CU`, `ECU`)
9. `start_source` (`panel` | `prev_tail` | `prev_ref` | `ref_frame` | `flf2v`)
10. `end_state` (자연어 한 줄 또는 JSON 객체 — 컷 종료 시 불변 상태 앵커)

- **제외되는 세부 검사:** `camera`, `lighting`, `look`, `performance`, `wardrobe`, `ambience`, `sfx`, `music`, `vfx`, `continuity`, `scene_note`, `transition_in`, `transition_out`, `panels`, `speakers_onscreen`, `speakers_offscreen`, `voice`, `voice_ref`, `sheet`, `gen`, `audio_prompt`는 미필수이며, `IX08`–`IX22` 세부 규칙 컬럼 검사(`direction_matrix`, `check_join_contract` 5키 JSON 강제, `voice_ref` 강제)는 `frame_driven`에서 비활성화한다.
- 단, 사용자가 러프 보드에 세부 참조 열을 명시적으로 적었을 때는 해당 참조 문법(`IX02`/`IX03`/`IX07`)만 검증한다.

---

## 6. 프로덕션 인계 및 컷별 3단계 루프 (`project_pre_to_pro.py` · `production-supervisor`)

### 6.1 `project_pre_to_pro.py` 인계 지원
- `preprod_mode == "frame_driven"`일 때:
  - `t_start`/`t_end`가 비어 있으면 `header["runtime_s"] / len(rows)`로 러프 구간 자동 산출.
  - `panels`가 비어 있으면 `[f"{cut}-P1"]` 기본 패널 슬롯 생성.
  - `dialogue` 열이 비어 있어도 `dialogue_text` JSON의 `Dnnn` 키를 추출해 `Speech` 요구사항으로 투영.
  - `production-source-map-v1.json`에 `"preprod_mode": "frame_driven"`과 `"frame_driven_workflow"` 블록(루프 순서·불변 잠금 항목·보완 가능 항목)을 기록.
  - `06_prompt/VPR*.md`가 아직 없으면 `gmf_required`는 `False`로 유지되어 프로덕션 내부 프레임→프롬프트 루프를 막지 않는다.

### 6.2 프로덕션 컷별 3단계 실행 루프 (`production-supervisor/SKILL.md`)
1. **Start/End 프레임 생성·고정:** `P2` 캐릭터·장소·소품 기준 시트와 러프 보드(`panel_scale`, `start_source`, `end_state`)를 바탕으로 각 컷의 시작 프레임(필요 시 끝 프레임)을 생성·검수해 고정한다(`start_frame`, `end_frame` 화면비 일치 필수).
2. **확정 프레임 기반 프롬프트 보완·컴파일:** 실제 고정된 시작·끝 프레임을 보고 카메라 워크·동선·조명·전환 브리지를 `frame_refinement_note`로 보완해 `scene_prompt_compile.py` / `cp2/prompt_compile.py`(`DES-91` FLF2V + `DES-98`)로 컴파일하고 `prompt_lint.py`를 통과시킨다. **대사 원문(`Dnnn`), 등장인물(`characters_visible`), 핵심 소품(`props`), `end_state`는 불변**이다.
3. **영상 생성·QA5:** 모델별 `draft`/`480p` 해상도 정책 준수 생성 → `non_silent_video_gate.py`(`NSV01`–`NSV04`) + 연속성·음성 QA5 검증.

---

## 7. 프롬프트 보완 계약 (`frame_refinement_note`)

- **위치:**
  - `06_prompt/scene-direction.json`의 `cuts.<CUT>.frame_refinement_note` 또는 `gens.<GEN>.frame_refinement_note`
  - 컴파일된 `sidecar` JSON의 최상위 `"frame_refinement_note"` (문자열, 문자열 리스트, 또는 `{"camera", "blocking", "lighting", "motion_bridge", "note"}` 딕셔너리)
  - `sidecar` 최상위 `"preprod_mode": "frame_driven"` (해당 시)
- **컴파일 동작:**
  - `scene_prompt_compile.py`: `cuts`/`gens`의 `frame_refinement_note`를 프롬프트 렌더링(`[FRAME REFINEMENT]`)과 `clip` → `scene_production_emit.build_sidecar()`로 전달한다. `verify_sync()`는 대사 원문(`Dnnn`)과 컷 커버리지를 그대로 100% 강제한다.
  - `cp2/prompt_compile.py`: `_frame_refinement_clause(side, is_ko)`가 `frame_refinement_note`를 `b2_protected_parts`(및 `compile_prompt()` 헤더)에 안전하게 주입하고, `provider_params["frame_refinement_applied"] = True`와 `provider_params["preprod_mode"] = "frame_driven"`을 기록한다.
- **불변 경계:** `frame_refinement_note`는 확정 프레임에 맞춘 시각·카메라·조명·동선 보완만 허용하며, `SCR` 대사 원문(`Dnnn`), 등장인물, 핵심 소품, `end_state`를 변경할 수 없다.

---

## 8. 사용자 인터페이스 및 하위 호환성

- `scripts/direction_brief.py`: `skeleton()`에 `"preprod_mode": "standard"` 추가, `init --preprod-mode standard|frame_driven` 옵션 지원. 기존 브리프 파일에 `preprod_mode`가 없어도 경고·오류 없이 통과.
- `scripts/stage_bridge.py`: `_gate_summary()`, `build_plan()`, `build_bridge_payload()`에 `preprod_mode` 노출. `frame_driven`의 `GEN` 단계에는 3단계 루프 지침과 `DES-100` 참조 자동 첨부.
- 루트 `SKILL.md`: S0b/단계 경계에 `preprod_mode: standard(기본) | frame_driven` 안내 추가(`QA-LOGIC` 단일 언급 제약 유지).
- **하위 호환성:** `preprod_mode` 미지정 프로젝트는 100% 기존 `standard` 동작과 동일하며, 신규 린트 코드를 추가하지 않아 `lint-code-registry.csv` 충돌이 없다.

---

## 9. 검증 기준

1. `standard`(미지정) 프로젝트: `stage_gate`, `consistency_gate`, `index_lint`, `project_pre_to_pro`, `scene_prompt_compile`, `cp2/prompt_compile`, `direction_brief`, `stage_bridge` 동작 변화 0건.
2. `frame_driven` 프로젝트:
   - `P0 → P1 → QA1 → P2 → P4(러프 보드)` 완료 + 원장 등록만으로 `stage_gate.evaluate()["pre_complete"] is True`.
   - `consistency_gate` `frame_driven` 스코프가 `story` + `refs_resolve` + `ref_file`/`ref_matches`만 필수로 검사하고 `action_in_board`/`panel_framing`/`sheet_coverage`를 차단하지 않음.
   - `index_lint`가 10-컬럼 러프 보드를 0건 오류로 통과시키되, 대사 원문 불일치(`IX06`)나 미등록 에셋(`IX02`)은 계속 차단함.
   - `project_pre_to_pro.py`가 러프 보드에서 `production-input-v1.json`, `production-coverage-v1.json`, `production-source-map-v1.json`(`preprod_mode: "frame_driven"`)을 성공적으로 생성함.
   - `cp2/prompt_compile.py`와 `scene_prompt_compile.py`가 `frame_refinement_note`를 프롬프트와 `sidecar`에 반영하고 대사 원문 싱크를 유지함.
   - `direction_brief.py`와 `stage_bridge.py`가 `preprod_mode`를 일관되게 전달함.

## 승인 기록

| 날짜 | 전이 | 승인자 | 근거 | 비고 |
|---|---|---|---|---|
| 2026-12-25 | (신규) → `draft` | user | 사용자 지시: "그러면 현재 video-skills에서 수정해야될 부분들은 어떤거지?" → "응 진행해줘" | `preprod_mode: "frame_driven"` 6대 수정 축 설계 초안 |
| 2026-12-25 | `draft` → `review` | agent(agy) | W1–W7 구현 및 pytest 327건(pre 205 + qa 122) 통과, `design_doc_status_check`·`lint_code_registry`·`check_md_links` 0 error | 자체 검증 |
| 2026-12-25 | `review` → `approved` | user | 사용자 지시: "응 진행해줘" (DES-100 설계·구현·테스트·반영 승인) | 작업지시서 `docs/plans/2026-12-25-des100-frame-driven-work-order.md` |
| 2026-12-25 | `approved` → `active` | agent(agy) | 구현 커밋 `a8463dd` 및 pytest 327건 통과 확인 | 정본 활성 |
| 2026-12-26 | `active` (`r3`) | agent(agy) | `rough_board_anchors.py` 자동 산출(`start_source`/`end_state`) + `project_pre_to_pro.py` 자동 보충 + `production/frame_lock.py`(`FD01`–`FD04` SHA 잠금 하드 게이트) `prepare_request()` 연결 | 사용자 비개입 자동화 완료 |
