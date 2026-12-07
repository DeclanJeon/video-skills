# 작업지시서 — 조합형 4-레이어 장르 연출 시스템 구현 (2026-12-07)

- 설계 정본: [2026-12-07-composable-genre-directing-system-design.md](../superpowers/specs/2026-12-07-composable-genre-directing-system-design.md)
- 마스터 데이터: [genre-master-catalog.xlsx](../../references/genre-master-catalog.xlsx) → [genre-catalog.json](../../references/genre-catalog.json) (`cat-5903258`)
- 목표: 11대분류·138소분류·28화풍·24연출모듈을 `video-skills`의 GDK(`genre-cards`), `gdk_query`, `genre_dir`, `drama_rhythm_lint`, `SKILL.md`에 완전 통합

---

## 전체 진행률 & 완성률 대시보드

| Batch | 작업 항목 | 가중치 | 상태 | 완성률 | 검증 결과 |
|---|---|---:|---|---:|---|
| **B0** | 설계 문서 및 작업지시서 작성 | 10% | 완료 | 10% | spec + work-order 작성 완료 |
| **B1** | Phase 1: 카탈로그 동기화(`catalog_sync.py`·`catalog_menu.py`) + 분류/별칭/키/GDK 배관 확장 | 20% | 완료 | 20% | `catalog_sync --check` OK (`cat-5903258`), `gdk_build` 0 err, 85 passed |
| **B2** | Phase 2: 화풍 카드 28종(`visual_aesthetic.*`) + 연출모듈 카드 24종(`device.*`) 구현 | 30% | 완료 | 30% | +52 cards (누적 114 cards / 470 directives), `gdk_build` 0 err, `test_gdk` 20 passed |
| **B3** | Phase 3: 신규 아키타입 카드 20종 + `drama_rhythm_lint.py` 5종 프로필 구현 | 25% | 완료 | 25% | +20 cards (누적 134 cards / 531 directives, `gdk-fc3d666`), 9 rhythm profiles PASS |
| **B4** | Phase 4: `SKILL.md` 진입 메뉴 연동 + 통합 테스트(`test_composable_directing.py`) + 전수 회귀 검증 | 15% | 완료 | 15% | 통합 10 passed + 기존 134 passed (총 144 passed), `verify.py` 624문장 0 fail |
| **합계** | **전체 프로젝트 완성률** | **100%** | **완료** | **100%** | **전수 게이트 PASS** |

---

## 배치별 세부 체크리스트

### Batch 0 — 설계 & 작업지시서 (10% / 10%)
- [x] `docs/superpowers/specs/2026-12-07-composable-genre-directing-system-design.md` 작성
- [x] `docs/plans/2026-12-07-composable-genre-directing-work-order.md` 작성

### Batch 1 — Phase 1: 배관 및 분류 확장 (20% / 20%)
- [x] `scripts/catalog_sync.py` 작성 및 `references/genre-catalog.json` 생성 (`cat-5903258`)
- [x] `scripts/catalog_menu.py` 작성 (대분류·소분류·화풍·연출모듈·키워드 검색 CLI)
- [x] `video-preproduction-skills/concept-benchmark/references/concept-taxonomy.ext.yaml` 확장 (+67줄: 화풍 27·연출모듈 13·신규 아키타입 27)
- [x] `video-preproduction-skills/concept-benchmark/references/genre-aliases.yaml` 신규 별칭 및 `implies` 추가 (+83줄, 기존 골든·카드 무충돌)
- [x] `video-preproduction-skills/genre-cards/keys.yaml` 신규 키 7개 및 영역 5개 등록
- [x] `video-preproduction-skills/scripts/gdk_query.py` `LAYER`에 `visual_aesthetic: 3`, `device: 5`, `content_kind: 6` 추가
- [x] 검증: `catalog_sync.py --check`, `gdk_build.py --check`, `pytest test_gdk.py test_genre_profile.py` 85 passed

### Batch 2 — Phase 2: 곱셈 레이어 카드 52종 (30% / 30%)
- [x] `video-preproduction-skills/genre-cards/visual_aesthetic.*.yaml` 28종 생성 (`ST-01`~`ST-28`)
- [x] `video-preproduction-skills/genre-cards/device.*.yaml` 24종 생성 (`DM-01`~`DM-24`)
- [x] 검증: `gdk_build.py --check` (114 cards, 470 directives, 0 errors), `test_gdk.py` 20 passed

### Batch 3 — Phase 3: 신규 아키타입 카드 20종 & 리듬 린트 5종 (25% / 25%)
- [x] 신규 발굴 77개 포맷 커버 아키타입 카드 20종 생성 (14 `subgenre.*` + 6 `content_kind.*`)
- [x] `video-preproduction-skills/scripts/drama_rhythm_lint.py` 5종 프로필 추가 (`microdrama_fast`, `doc_essay_slow`, `ambient_sleep`, `analog_horror`, `quiz_loop`) 및 `allow_static_runs` 지원
- [x] 검증: `gdk_build.py --check` (134 cards, 531 directives, `gdk-fc3d666`, 0 errors)

### Batch 4 — Phase 4: 오케스트레이터 연동 & 전수 검증 (15% / 15%)
- [x] `SKILL.md` S0/S0b 진입 메뉴를 `catalog_menu.py` + `genre-catalog.json` + 4-레이어 GDK와 직결
- [x] `video-preproduction-skills/tests/test_composable_directing.py` 작성 (10개 통합 테스트 PASS)
- [x] 전수 검증 완료:
  - `python3 scripts/catalog_sync.py --check` → `ok: true` (`cat-5903258`)
  - `python3 video-preproduction-skills/scripts/gdk_build.py --check` → `134 cards / 531 directives / 0 errors` (`gdk-fc3d666`)
  - `pytest` 5개 테스트 모듈 (`test_composable_directing`, `test_gdk`, `test_genre_profile`, `test_genre_profile_ad`, `test_genre_dir`) → **총 144 passed, 0 failed**
  - `python3 prompt-guides/verify.py` → **624문장 검사, 실패 0**
