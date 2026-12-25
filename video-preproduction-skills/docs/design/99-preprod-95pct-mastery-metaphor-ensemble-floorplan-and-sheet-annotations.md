# DES-99 — 프리프로덕션 95%+ 고도화: 공간 메타포·앙상블 아크·2D 탑뷰 동선도·시트 시각 주석·상업 콘티 PDF 규격

- **문서 ID:** `DES-99` · **버전:** `r1` · **작성일:** 2026-12-25
- 상태: `active`
- **근거 벤치마크:** 해리포터 제작 파이프라인(Steve Kloves/Stuart Craig/Dermot Power) · 봉준호 《기생충》 스토리보드 북 & 픽사(Beat Board/Color Script/Animatic) · 《브레이킹 배드》·《기묘한 이야기》 TV 바이블 · 한국 상업 영화/드라마 콘티 시트 실무 규격(세컨드브레인 `20261225-118`)
- **상위/연계 계약:** [DES-04](04-qa1-audience-reaction.md) · [DES-14](14-nonverbal-visual-storytelling-contract.md) · [DES-17](17-episodic-serial-contract.md) · [DES-64](64-animatic-review-gate-contract.md) · [DES-70](70-story-core-and-script-to-directing-handoff.md) · [DES-73](73-visual-progression-transition-grammar-and-directing-preview.md) · [DES-96](96-consistency-loop-gate-contract.md) · [DES-97](97-story-craft-voice-cliche-and-lint-hardening.md) · [DES-98](98-newtake-mediakit-craft-and-control-enhancements.md)
- **적용 부서:** `story-writer`, `production-director`, `cinematographer`, `assistant-director`, `storyboard-artist`, `audience-reaction-qa`, `production-qa`

## 1. 목적 및 목표 완성률

`DES-97`·`DES-98` 적용 이후 `video-skills`의 프리프로덕션(시놉→플롯→대본→콘티→스토리보드 시트)은 엔지니어링 완성률 **92%**, 실제 산출물 체감 완성도 **82.6%**에 도달했다. 본 설계는 **전 구간 시스템 완성률 96%+ · 실전 산출물 체감 90%+**를 목표로, 4대 상업 레퍼런스 대비 남은 6개 공백을 기존 파이프라인과 100% 하위 호환되는 추가형 모듈로 닫는다.

| 구간 | 현재 (DES-97·98 후) | 목표 (DES-99 후) | 핵심 보강 축 |
|---|---:|---:|---|
| 시놉시스 (`SYN`) | 93% / 82% | **97% / 90%** | Pillar 1(공간·사물 메타포) · Pillar 2(자기기만 아크) |
| 플롯 (`PLT`) | 91% / 80% | **96% / 88%** | Pillar 2(앙상블 다중 스레드 교차·수렴 검증) |
| 대본·시나리오 (`SCR`) | 86% / 74% | **93% / 85%** | Pillar 6(대사 삭제→침묵/행동 치환 패스 `4b` · QA1 `R17`) |
| 콘티 (`CNT`+`index.csv`) | 96% / 90% | **98% / 94%** | Pillar 3(씬별 2D 탑뷰 동선·카메라 배치도 + 180° 축 린트 `FP01`) |
| 스토리보드 시트 (`STB`/`SHT`/PDF) | 94% / 87% | **98% / 94%** | Pillar 4(비파괴 SVG 화살표/VFX/화면비 주석) · Pillar 5(A4 가로 3/6컷·리비전·오디오/VFX 헤더) |

---

## 2. 6대 보강 아키텍처

### Pillar 1 — 공간·사물 메타포 설계 (`spatial_metaphor`)
- **벤치마크 근거:** 봉준호 《기생충》의 수직 계단/반지하·저택 기하학, 해리포터 호그와트의 세계관 일관성.
- **문제:** 현재 `SYN`의 `bookends`는 시작·끝 이미지만 대조하며, **공간의 구조(높낮이·문턱·빛/어둠 경계)가 주제를 체현하는 설계**가 없다.
- **스키마 확장 (`SYN` `story_core.spatial_metaphor`, 선택):**
  ```json
  "spatial_metaphor": {
    "motif": "수직 계단과 유리 칸막이",
    "axis": "elevation | threshold | enclosure | light_boundary",
    "high_pole": "본사 30층 통유리 임원실(통제·권력)",
    "low_pole": "지하 1층 서버실(은폐·노동)",
    "turning_prop": "PRP-01 사원증",
    "inversion_scene": "S05"
  }
  ```
- **하류 연동:**
  - `DNT` `visual_progression`에 선택 필드 `spatial_rule` 추가(`SYN`의 `spatial_metaphor` 승계).
  - `story_lint.py` **`SL19` (`info`)**: `spatial_metaphor`가 선언돼 있을 때 `inversion_scene`이 `SCR`에 없거나 `turning_prop`이 `PLT`/`SCR` 어디에도 등장하지 않으면 안내.

### Pillar 2 — 앙상블 다중 스레드 & 장기 자기기만 아크 (`ensemble_threads` · `self_deception`)
- **벤치마크 근거:** 《기묘한 이야기》 4갈래 앙상블 교차·수렴 구조, 《브레이킹 배드》의 시즌 관통 자기기만 붕괴.
- **문제:** `story-structure-profiles.yaml`의 `long`은 서브플롯 최대 1개에 머물러 있고, `protagonist.flaw`는 정적 결함 한 줄이라 **여러 화에 걸쳐 자기합리화가 균열·붕괴하는 궤적**을 추적하지 못한다.
- **스키마 확장:**
  1. `SYN` `story_core.protagonist.self_deception` (선택, `mid`/`long`/`serial` 권장):
     ```json
     "self_deception": {
       "lie_believed": "가족을 위해서라면 규칙을 어겨도 된다",
       "cracks_at": ["EP03", "EP07"],
       "collapse_beat": "B09"
     }
     ```
  2. `PLT` 또는 `series-bible.json` `## ensemble_threads` (선택, `long`/`serial` 3갈래 이상 앙상블용):
     ```markdown
     | 스레드 ID | 중심 인물군 | 독립 목표 | 교차 구간 | 수렴 회차/씬 |
     |---|---|---|---|---|
     | ENS-A | CHR-01, CHR-03 | 실종자 추적 | S02, S04 | S06 |
     | ENS-B | CHR-02 | 은폐 시도 | S03, S05 | S06 |
     | ENS-C | CHR-04 | 진실 목격 | S04 | S06 |
     ```
- **기계 점검 (`story_lint.py` `SL20`, `info`):**
  - `self_deception.collapse_beat`가 `PLT`에 존재하지 않으면 안내.
  - `## ensemble_threads`에 3개 이상 스레드가 선언됐는데 **수렴 회차/씬이 비어 있거나 서로 공통 수렴점이 없으면** "고립 스레드(미수렴)" 안내.

### Pillar 3 — 씬별 2D 탑뷰 평면 동선·카메라 배치도 (`floor_plan` + 180° 축 린트 `FP01`)
- **벤치마크 근거:** 한국 상업 영화·봉준호 콘티의 오버헤드 블로킹 다이어그램.
- **문제:** `spatial-previs.md`와 3D 플레이트는 있지만, **스토리보드 PDF 각 씬 머리에 인쇄되는 2D 탑뷰 동선/카메라 평면도**와 **180° 시선 축(Line of Action) 자동 점검**이 없다.
- **신규 데이터 정본:** `<ROOT>/03_conti/floorplans/Snn.json` (`schema: floorplan-v1`)
  ```json
  {
    "schema": "floorplan-v1",
    "scene": "S01",
    "title": "구형 사무실 · 낮",
    "bounds_m": [8.0, 6.0],
    "axis_line": [[2.0, 3.0], [6.0, 3.0]],
    "fixtures": [
      {"kind": "door", "pos": [0.0, 1.5], "size": [0.9, 0.2], "label": "출입문"},
      {"kind": "table", "pos": [3.5, 2.6], "size": [1.8, 0.8], "label": "책상"}
    ],
    "actors": [
      {"id": "CHR-01", "label": "서연", "start": [2.2, 3.0], "end": [2.2, 3.0], "facing_deg": 0},
      {"id": "CHR-02", "label": "박팀장", "start": [5.8, 3.0], "end": [4.5, 3.0], "facing_deg": 180}
    ],
    "cameras": [
      {"cut": "S01-C01", "pos": [4.0, 4.8], "aim_deg": 270, "fov_deg": 45, "lens_mm": 50},
      {"cut": "S01-C02", "pos": [2.8, 4.5], "aim_deg": 240, "fov_deg": 35, "lens_mm": 85}
    ]
  }
  ```
- **신규 실행 도구:** `video-preproduction-skills/scripts/floorplan_svg.py` (순수 Python 표준 라이브러리, 외부 의존성 0):
  - `render <Snn.json> --out <Snn.svg>`: 흑백 기술 도면 SVG 생성(공간 외곽·문/가구·인물 이동 화살표·카메라 부채꼴 화각·180° 점선 축·렌즈 mm 라벨).
  - `check <Snn.json> --json`:
    - **`FP01` (`warning`)**: `axis_line` 기준 같은 씬 연속 카메라가 **선분 반대편으로 넘어가는데 `axis_cross_reason`이 없으면** 180° 룰 위반 경고.
    - **`FP02` (`warning`)**: 인물/카메라 좌표가 `bounds_m` 밖이면 경계 이탈 경고.
- **PDF 자동 삽입:** `render_storyboard_document.py` 실행 시 `03_conti/floorplans/Snn.json`이 존재하면 해당 씬 첫 패널 앞에 SVG 평면도를 자동 삽입한다.

### Pillar 4 — 스토리보드 시트 비파괴 시각 주석 오버레이 (`panel_annotations`)
- **벤치마크 근거:** 픽사·한국 실무 스토리보드의 카메라 이동·인물 동선·시선·VFX 영역 화살표 및 화면비 가이드 박스.
- **핵심 원칙:** **원본 패널 PNG(영상 생성 모델 입력)는 절대 오염시키지 않는다.** 주석은 사이드카 JSON으로 관리하고, HTML/PDF 렌더링 시 CSS/SVG 레이어로만 얹으며 필요 시 별도 `*-annotated.png` 미리보기만 출력한다.
- **신규 데이터 정본:** `<ROOT>/04_board/annotations.json` (`schema: panel-annotations-v1`)
  ```json
  {
    "schema": "panel-annotations-v1",
    "panels": {
      "S01-C01-START": {
        "aspect_guide": "2.39:1",
        "overlays": [
          {"kind": "camera_move", "from": [0.15, 0.5], "to": [0.45, 0.5], "label": "DOLLY IN"},
          {"kind": "actor_move", "from": [0.75, 0.6], "to": [0.55, 0.6], "label": "CHR-02 접근"},
          {"kind": "gaze_vector", "from": [0.3, 0.35], "to": [0.7, 0.38]},
          {"kind": "vfx_zone", "box": [0.6, 0.1, 0.95, 0.45], "label": "CG 홀로그램"}
        ]
      }
    }
  }
  ```
- **시각 규약:**
  - `camera_move`: 파랑 실선 화살표(`#1D4ED8`)
  - `actor_move`: 빨강 점선 화살표(`#DC2626`)
  - `gaze_vector`: 황색 가는 점선(`#D97706`)
  - `vfx_zone`: 녹색 반투명 빗금 박스(`#15803D`) + 라벨
  - `aspect_guide`: 얇은 레터박스/크롭 가이드 선(`2.39:1` / `1.85:1` / `16:9` / `9:16`)
- **구현 위치:** `scripts/panel_annotations.py` (SVG 오버레이 빌더 + 좌표 `0.0..1.0` 스키마 검증기 `AN01`–`AN03`) → `storyboard_document_inputs.py`의 `sheets_body(..., annotations=...)`에 비파괴 결합.

### Pillar 5 — 한국 상업 콘티 PDF 3/6컷 레이아웃 & 실무 헤더 (`Rev.NN`·오디오·VFX)
- **벤치마크 근거:** 한국 영화(A4 가로 3컷)·드라마(A4 가로 6컷) 실무 콘티 시트 규격.
- **현재 제약:** `storyboard_document_inputs.py:42`가 `panels_per_page not in (1, 2, 4)`로 3컷·6컷을 차단하고, 시트/패널 헤더에 `Rev.NN` 리비전 이력·VFX 태그·오디오 4트랙(`DX`/`SFX`/`AMB`/`BGM`) 구조화 배지가 없다.
- **확장 설계:**
  1. `storyboard_document_inputs.py`: `panels_per_page` 허용값을 **`(1, 2, 3, 4, 6)`**으로 확장(3컷은 A4 가로 상단 3열 영화형, 6컷은 A4 가로 3×2 드라마형 CSS 그리드).
  2. `render_storyboard_document.py`: 선택 옵션 추가 — `--revision "Rev.02"`, `--revision-date "2026-12-25"`, `--floorplans-dir <DIR>`, `--annotations <JSON>`, `--board-index <index.csv>`.
  3. `--board-index`가 주어지면 각 패널 카드 아래에 **`길이(s)` · `샷/무빙` · `대사(DX)` · `효과음(SFX)/배경음(AMB/BGM)` · `VFX`** 5칸 실무 메타 스트립을 자동 렌더링한다.

### Pillar 6 — 침묵·비언어 치환 패스 (`4b`) & QA1 `R17`
- **벤치마크 근거:** 《나의 아저씨》·《브레이킹 배드》의 침묵과 행동 기반 여운.
- **확장 설계:**
  1. `story-writer/SKILL.md` 절차 **`4b` (침묵·비언어 치환 패스, 선택·`short` 이상 권장):** `4a` 대사 폴리싱 이후 전환/클라이맥스 씬에서 **가장 설명적인 대사 1줄을 삭제해 보고, 지문(행동·소품·시선·0.5–2.0s 침묵)으로 뜻이 그대로 전달되면 삭제를 확정**한다.
  2. `DES-04` QA1 레인 D에 **`R17` (공간 메타포 & 침묵 호흡, 선택·`mid`/`long`/`serial`)** 추가: 공간 기하학·소품이 주제를 받쳐 주는가, 대사 과밀 없이 관객이 숨 쉴 여백이 있는가(비차단 심화 평가, 1–5점).

---

## 3. 구현 로드맵 (작업 묶음 초안)

| 단계 | 작업 ID | 대상 파일 | 핵심 산출물 |
|---|---|---|---|
| **M1** | `DES99-M1` | `SYN-template.md`, `PLT-template.md`, `DNT-template.md`, `story_doc.py`, `story_lint.py` | Pillar 1·2 스키마(`spatial_metaphor`, `self_deception`, `ensemble_threads`) + `SL19`·`SL20` |
| **M2** | `DES99-M2` | `scripts/floorplan_svg.py` (신규), `assistant-director/assets/CNT-template.md`, `cinematographer/SKILL.md` | Pillar 3 2D 탑뷰 SVG 렌더러 + 180° 룰 린트 `FP01`/`FP02` |
| **M3** | `DES99-M3` | `scripts/panel_annotations.py` (신규), `storyboard-artist/SKILL.md` | Pillar 4 비파괴 SVG 오버레이(`camera_move`/`actor_move`/`gaze_vector`/`vfx_zone`/`aspect_guide`) + `AN01`–`AN03` |
| **M4** | `DES99-M4` | `scripts/storyboard_document_inputs.py`, `scripts/storyboard_document.py`, `scripts/render_storyboard_document.py` | Pillar 5 A4 가로 3/6컷 그리드 + `Rev.NN` 헤더 + 평면도 SVG·패널 주석·5칸 실무 메타 자동 통합 |
| **M5** | `DES99-M5` | `story-writer/SKILL.md`, `docs/design/04-qa1-audience-reaction.md`, `audience-reaction-qa/assets/QAR-1-template.md` | Pillar 6 절차 `4b`(침묵 치환 패스) + QA1 `R17` |
| **M6** | `DES99-M6` | `tests/test_des99_preprod_95pct.py` (신규) | `SL19`/`SL20`, `floorplan_svg`(`FP01`/`FP02`), `panel_annotations`(`AN01`–`AN03`), 3/6컷 PDF·HTML 렌더, 회귀 검증 |

---

## 4. 하위 호환 및 비목표

- 기존 `SL00`–`SL18`, `panels_per_page in (1, 2, 4)`, 기존 `SHT-nn.png` 바이트, 기존 `QAR-1` 필수 판정(`R1`–`R16`)은 100% 그대로 유지한다.
- **비목표:** 3D CAD/Blender 모델링 대체(평면도는 콘티 소통용 2D 기술 도면), 외부 유료 렌더링/LLM 호출, 원본 패널 PNG 위 직접 픽셀 덮어쓰기(반드시 비파괴 오버레이 원칙 유지).

## 승인 기록

| 날짜 | 전이 | 승인자 | 근거 | 비고 |
|---|---|---|---|---|
| 2026-12-25 | (신규) → `draft` | user | 사용자 지시: "좋아 어떤 것들을 더 보완해야되지? 95% 이상은 올리고 싶거든 설계문서를 만들어봐" | 6대 보강 축(M1–M6) 설계 초안 |
| 2026-12-25 | `draft` → `review` | agent(agy) | M1-M6 구현(SL19/SL20, floorplan_svg FP01/FP02, panel_annotations AN01-03, A4 3/6컷 PDF+Rev+5칸 메타, 4b+R17) 및 pytest 221건 통과, design_doc_status_check 0 error | 자체 검증 |
| 2026-12-25 | `review` → `approved` | user | 사용자 지시: "응 진행해" (작업지시서 작성 및 M1-M6 전체 구현·커밋·active 승격 승인) | 작업지시서 `docs/plans/2026-12-25-des99-preprod-95pct-work-order.md` |
| 2026-12-25 | `approved` → `active` | agent(agy) | 구현 커밋 `3c3436f` 및 pytest 221건 통과 확인 | 정본 활성 |
