# 조합형 4-레이어 장르 연출 시스템 및 카탈로그 연동 설계

- 문서 상태: `active` · 작성일: 2026-12-07
- 기반 자산: [장르 마스터 카탈로그](../../../references/genre-master-catalog.xlsx) (11대분류 · 138소분류 · 28화풍 · 24연출모듈)
- 연동 기존 계약: `DES-18`(장르 프로필·라우팅), `DES-19`(장르 분류), `DES-20`(GDK 연출 지시 RAG), `DES-28`(근거 등급), `DES-31/32/33/40`(장르별 리듬·화풍·광고 계약)

---

## 1. 문제 정의와 설계 목표

1. **진입 단계 정확도:** 사용자는 `video-skills` 내부의 13개 경로(`route`)나 `O-HIST-STORYBOOK` 같은 트리거 키워드를 외우지 못한다. 프리프로덕션 진입(`S0`/`S0b`)에서 오케스트레이터가 마스터 카탈로그 기반 선택지를 제시해 정확한 의도를 확정한 뒤, `S0c` 이후부터는 논스톱으로 진행해야 한다.
2. **연출 스펙의 프리프로덕션 고정:** 아날로그 호러, FOOH 거대 CGI, 스테인드글라스 신화, Vox 지도 다큐, 수면 역사, 리미널 스페이스 등 웹 리서치로 발굴한 77개 신규 포맷의 연출 규칙이 말로만 끝나지 않고 `00_brief/DIR/<부서>.json`과 린트(`genre_dir.py lint`, `drama_rhythm_lint.py`)로 기계적 강제되어야 한다.
3. **조합 폭발 방지:** 138개 소분류를 각각 복붙한 138개 통짜 파일로 만들지 않고, **4개 레이어의 조합형 지식베이스(`GDK`)**로 구현해 ~72개 정본 카드로 138개 소분류 + 임의의 교차 조합(*장르 × 화풍 × 연출모듈*)을 전부 커버한다.

---

## 2. 4-레이어 조합형 아키텍처

```text
[사용자 요청]
   ▼
[Block A] S0/S0b 진입 선택기 (genre-master-catalog.xlsx → genre-catalog.json + catalog_menu.py)
   └─ 빠진 축만 선택지 제시: 대분류(11) → 소분류(138) → 화풍(28) / 연출모듈(24) / 플랫폼·길이·종료점
   └─ 확정 시 GPR.json에 축 고정 (이후 S0c → 프리 → 프로 → 포스트 논스톱)
   ▼
[Block B] 4-Layer GDK 연출 지식베이스 (video-preproduction-skills/genre-cards/*.yaml)
   ├─ Layer 1 (층 6): 아키타입 카드 (subgenre.* / content_kind.*, 신규 20종)
   ├─ Layer 2 (층 3): 화풍·매체 카드 (visual_aesthetic.*, 신규 28종)
   ├─ Layer 3 (층 5): 공통 연출모듈 카드 (device.*, 신규 24종)
   └─ Layer 4 (층 2/4/7/8): 플랫폼·길이·장르·형식 카드 (기존 유지)
   ▼
[Block C] 부서별 실행 지시 컴파일 (gdk_query.py + genre_dir.py build)
   └─ 층 우선순위(플랫폼 2 > 매체·화풍 3 > 길이 4 > 연대·연출모듈 5 > 서브장르·소재 6 > 장르 7 > 형식 8)
   └─ 00_brief/DIR/<부서>.json 생성 + 콜시트 핀(DIR-<dept>@kb_version) 배부
   ▼
[Block D] 자동 린트 & QA 게이트
   └─ gdk_build.py --check (스키마·키·분류 무결성)
   └─ genre_dir.py lint (must/never 응답 및 금지어 terms 검출)
   └─ drama_rhythm_lint.py (기존 4종 + 신규 5종 리듬 프로필)
```

---

## 3. 세부 구현 명세

### 3.1 카탈로그 단일 정본 동기화 (`scripts/catalog_sync.py`, `scripts/catalog_menu.py`)
- **원본:** `references/genre-master-catalog.xlsx` (사람이 편집·검토하는 정본).
- **컴파일 산출물:** `references/genre-catalog.json` (오케스트레이터·스크립트가 10ms 내에 읽는 정본 스냅샷).
- **메뉴 조회기 (`scripts/catalog_menu.py`):**
  - `--categories`: 11개 대분류 요약 출력
  - `--category C02`: 해당 대분류의 중/소분류 목록 및 프리 연출 요약 출력
  - `--item C02-06`: 단일 소분류 전체 프리 연출 스펙 출력
  - `--styles` / `--devices`: 28종 화풍 / 24종 연출모듈 조회
  - `--match "<문장>"`: 키워드 기반 상위 후보 소분류 추천

### 3.2 분류(`concept-taxonomy.ext.yaml`) & 별칭(`genre-aliases.yaml`) 확장
- **`visual_aesthetic` (28종):** 기존 6종 유지 + 22종 추가(`korean_minhwa`, `woodblock_ukiyoe`, `western_watercolor`, `stained_glass`, `illuminated_manuscript`, `engraving_linocut`, `risograph_print`, `shadow_puppetry`, `sand_animation`, `papercraft_popup`, `claymation_tactile`, `felt_wool_stopmotion`, `miniature_diorama`, `paint_on_glass`, `rotoscope_art`, `ghibli_pastoral_2d`, `shonen_sakuga_2d`, `webtoon_digital_2d`, `pixar_family_3d`, `xianxia_glossy_3d`, `pixel_art_retro`, `ps1_lowpoly_3d`, `analog_vhs_crt`, `super_8mm_film`, `panavision_1950s`, `dark_fantasy_1980s`, `flat_vector_editorial`, 기존 `east_asian_ink_wash` 포함 총 28종 매칭).
- **`device` (24종 커버):** 기존 27개 유지 + 신규 12개 추가(`delayed_reveal`, `in_camera_i2v`, `screenlife_ui`, `seamless_loop`, `parallax_25d`, `silence_drop`, `anti_metronome`, `hybrid_tier_m`, `freeze_analysis`, `duo_banter`, `engagement_quiz`, `infinite_zoom`).
- **`subgenre` / `content_kind` (신규 20개 아키타입):**
  - `subgenre`: `analog_horror`, `eas_scenario`, `screenlife_film`, `mockumentary`, `epistolary_film`, `retro_80s_dark_fantasy`, `retro_50s_panavision`, `animal_soap_drama`, `folklore_storybook`, `tactile_stage_story`, `faith_bible_shorts`, `storytoon_manga`, `radio_audio_story`, `speculative_nature_doc`, `dark_psychology_essay`, `historical_pov_vlog`, `animal_ai_podcast`, `sleep_ambient_liminal`, `chinese_duanju`, `quiz_loop_shorts`
  - `content_kind`: `vox_cartography`, `magnates_business`, `lemmino_archive`, `disaster_3d_recon`, `medical_case_mystery`, `bodycam_911_analysis`, `map_scale_simulation`, `fooh_viral_cgi`, `macro_fluid_ad`
- **충돌 방지 원칙:** 기존 골든셋(81건) 및 프롬프트 카드(624문장)의 판정 결과를 단 1건도 깨뜨리지 않는 정밀 별칭만 추가한다.

### 3.3 통제 키(`genre-cards/keys.yaml`) & 층 우선순위(`gdk_query.py`) 확장
- **신규 `keys.yaml` 키(7개):**
  - `visual.texture`, `visual.framerate`, `audio.lra_target`, `caption.post_composite`, `loop.seamless`, `fact.disclaimer`, `ui.diegetic_frame`
  - `areas`에 `visual`, `audio`, `loop`, `fact`, `ui` 추가
- **`gdk_query.py` `LAYER` 확장:**
  - `visual_aesthetic: 3` (매체·화풍 층 — 일반 장르 색감을 덮어씀)
  - `device: 5` (연출 기법 층 — 일반 장르 편집/구조보다 우선)
  - `content_kind: 6` (서브장르와 동일 층)

### 3.4 신규 리듬 프로필 (`drama_rhythm_lint.py` 5종 추가)
기존 4종(`short_drama`, `standard_drama`, `pov_mastery`, `historical_storybook`)에 아래 5종을 추가한다.

| 프로필 | 대상 장르군 | ASL 기준 | 특이 규칙 |
|---|---|---|---|
| `microdrama_fast` | 단쥐·재벌 숏드라마·사이다 | `1.2s ~ 2.4s` | `<2.0s >= 40%`, `long_threshold 4.0s`, `min_cv 0.25` |
| `doc_essay_slow` | Lemmino·Fern·에세이 다큐 | `3.2s ~ 6.5s` | 얼굴 CU 면제, `max_ws 0.65`, `min_cv 0.25` |
| `ambient_sleep` | 수면 역사·리미널·공간 앰비언스 | `6.0s ~ 60.0s` | 단컷/CV/J-L컷 강제 면제, `max_ws 0.90` |
| `analog_horror` | 아날로그 호러·EAS·파운드푸티지 | `2.5s ~ 8.0s` | 정지 컷 허용, 얼굴 CU 면제, `min_cv 0.20` |
| `quiz_loop` | 퀴즈·수수께끼·루프 쇼츠 | `1.5s ~ 4.5s` | 얼굴 CU 면제, `min_cv 0.20`, 루프 타이밍 |

### 3.5 근거 등급 운영 (`DES-28 §2`)
- 신규 72개 카드는 `status: active`로 등록하되, 구조/감성 제안은 `should`(confidence `I`), 화풍 붕괴 금지·AI 문자 금지·고증·안전·면책처럼 제작 필수 가드만 `must`/`never` (`basis: production_necessity` + `terms`)로 지정해 `gdk_build.py` 규칙을 100% 준수한다.

---

## 4. 검증 기준 (Done Definition)
1. `python3 scripts/catalog_sync.py --check` → 0 errors (엑셀 ↔ JSON 100% 일치)
2. `python3 video-preproduction-skills/scripts/gdk_build.py --check` → 0 errors (전체 카드 수 +72, 지시 수 증가 확인)
3. `pytest video-preproduction-skills/tests/` → 신규 회귀 테스트 포함 100% PASS
4. `python3 prompt-guides/verify.py` → 624문장 실패 0건 유지
