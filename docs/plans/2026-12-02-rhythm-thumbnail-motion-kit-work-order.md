# 작업지시서: `video-skills` 썸네일 아키타입 · 리듬 우선 듀얼 포맷 · 모듈형 `motion_kit` 구축

- 작성일: 2026-12-02
- 대상 저장소: `/home/declan/Documents/Projects/Products/04_Skills/Skills-and-Automation/video-skills`
- 목표:
  1. **불변 가드(Hard Invariants)** 와 **장르 가변 문법(Adaptive Grammars)** 을 분리해, AI 특유의 균등·로봇 템포 없이 장르별 리듬과 모션↔SFX 결합을 구현한다.
  2. `flucto` CLI 기반 50~100장 썸네일 코퍼스 학습 + 2~3개 변주 슬롯(Slot A/B/C) 아키타입 카드 + `168×94` 모바일 QA 게이트를 정본화한다.
  3. 특정 캐릭터/보이스 하드코딩 없이 동적 SSOT 바인딩을 유지하면서, 재사용 가능한 `scripts/thumb_benchmark.py` 및 `scripts/motion_kit/` 엔진을 구축한다.

---

## Phase 1: 설계 정본 (`DES-29`, `DES-30`), 장르/썸네일 카드, 스킬 문서 통합
- [x] `video-preproduction-skills/docs/design/29-thumbnail-corpus-and-archetype-contract.md` (`DES-29`) 작성
- [x] `video-preproduction-skills/docs/design/30-rhythm-dual-format-and-motion-sfx-contract.md` (`DES-30`) 작성
- [x] `video-preproduction-skills/genre-cards/keys.yaml` 확장 (`thumbnail` area, `edit.rhythm_variance`, `platform.funnel_pair`, `sound.motion_sfx`, `thumbnail.archetype`)
- [x] `video-preproduction-skills/genre-cards/format.explainer.yaml` 및 `format.short_doc.yaml` 보강 + `format.emotional_essay.yaml` 신규 작성
- [x] `video-preproduction-skills/thumbnail-cards/` 생성 및 3종 카드(`thumb.kr_ai_money_explainer.yaml`, `thumb.investigative_docu.yaml`, `thumb.emotional_essay.yaml`) 작성
- [x] `references/youtube-thumbnail-spec.md`, `references/code-motion-pipeline.md`, `references/motion-graphics-and-broll-qa.md`, `SKILL.md` 통합 연결
- [x] 검증: `python3 video-preproduction-skills/scripts/gdk_build.py --check` (0 errors) 및 `pytest video-preproduction-skills/tests/test_genre_dir.py video-preproduction-skills/tests/test_genre_profile.py -q` 통과

## Phase 2: 썸네일 벤치마크 수집 & 모바일 QA CLI (`scripts/thumb_benchmark.py`)
- [x] `scripts/thumb_benchmark.py` 구현 (`collect`, `sheet`, `qa`, `validate-cards`)
- [x] `tests/test_thumb_benchmark.py` 작성 및 단위 테스트
- [x] 검증: `python3 scripts/thumb_benchmark.py validate-cards`, 실제 `longform_thumb_16x9_v4.jpg` 대상 `qa` 스모크 실행, `pytest tests/test_thumb_benchmark.py -q` 통과

## Phase 3: 테마 교체형 `scripts/motion_kit/` 엔진, 리듬 린터, 강제정렬 자막, 통합 검증
- [x] `scripts/motion_kit/__init__.py`
- [x] `scripts/motion_kit/motion_sfx_grammar.yaml` (모션 기법 ↔ 장르별 SFX 매핑 + 밀도 예산)
- [x] `scripts/motion_kit/presets/` 3종 프리셋 (`ai_tech_explainer.yaml`, `investigative_docu.yaml`, `cultural_essay.yaml`)
- [x] `scripts/motion_kit/style_loader.py` (StyleBible 로더, 이징, 이모지 가드, Pillow 12+ 멀티라인 안전 렌더러)
- [x] `scripts/motion_kit/rhythm_linter.py` (반-메트로놈 컷 편차, 비트 다양성, 호흡/침묵, SFX 밀도 린터)
- [x] `scripts/motion_kit/sfx_engine.py` (장르별 48kHz 스테레오 절차적 SFX 합성 + NaN 클릭 방지 + 밀도 예산 적용)
- [x] `scripts/motion_kit/forced_captions.py` (범용 원고 기반 음향 에너지 강제정렬 자막/ASS 생성 + 이모지 가드)
- [x] `tests/test_motion_kit.py` 작성 및 전체 통합 검증 (`gdk_build.py --check`, `validate-cards`, `pytest`)
- [x] `git status --short` 확인 및 Second Brain 작업 기록 (`log_agent_run.py --build`)

## Phase 4: 전수 점검 누락 보완 패치
- [x] `DES-29` / `DES-30` 문서 번호 충돌 해소 및 전 파일 링크 일괄 갱신
- [x] `video-preproduction-skills/scripts/genre_profile.py`에 `R-CODE-MOTION` · `O-FUNNEL-PAIR` 자동 라우팅 연결
- [x] `scripts/motion_kit/primitives.py` 시각 프리미티브 승격 (StyleBible 기반 무가림 인셋·RGBA 카드·SIMD 글로우·단일 HUD·WAV 파형)
- [x] `scripts/motion_kit/sfx_engine.py`에 `extract_silence_windows` · `build_bgm_silence_filter` FFmpeg 무음 덕킹 필터 추가
- [x] `postproduction-qa/SKILL.md`, `03-artifact-index.md`, `genre_dir.py`(`recommended_kits`), `tests/test_motion_kit.py` 통합 연결 및 검증 통과
