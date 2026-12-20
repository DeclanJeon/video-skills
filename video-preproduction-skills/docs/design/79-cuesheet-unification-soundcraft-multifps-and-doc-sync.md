# DES-79 — Cue-Sheet 단일화, SoundCraft 멀티-FPS·버스 메타, Wave 2 스템 권한 패치 및 레거시 문서 정합

- **문서 ID:** `DES-79` · **버전:** `r1` · **작성일:** 2026-12-20
- 상태: `active`
- **상위/연계 계약:** [DES-38](38-music-prompt-and-gemflow-routing.md) · [DES-68](68-sonic-dramaturgy-and-listening-qa-contract.md) · [DES-77](77-multimodal-ai-production-consolidation-and-pure-post-boundary.md) · [DES-78](78-sound-design-end-to-end-integrity-and-mcp-alignment.md)

## 목표
1. **`cue-sheet` 3중 스키마 단일화:** `post-cuesheet/1`(`cue_sheet_models.py`)에 W8-1 창작 메타 필드(`reference_profile`, `sampled_reference`, `sync_point_s`, `perceptual_peak_s`, `duck_dialogue`, `under_dialogue`) 및 검증 규칙을 선택 필드로 통합하고, `scripts/cue_sheet.py`가 `09_delivery/cue-sheet.json` → `08_post/cue-sheet.json` → `09_delivery/cue-sheet.draft.json` → `<project>/cue-sheet.json` 순으로 모두 판정한다.
2. **Wave 2 스템 `edit-authority.json` 결속 패치:** `scripts/project_pro_to_post.py`는 절대 자가 승인하지 않고, 자동 패킹된 Wave 2 스템을 실제 승인자가 병합할 수 있도록 `09_delivery/edit-authority.stems-patch.json` 패치와 누락 경고를 생성한다.
3. **SoundCraft 멀티-FPS 및 버스 그룹·캐시 고도화:** `sound_native.py`/`soundcraft.py`/`sound_readback.py`가 `23.976`/`24`/`25`/`29.97`/`30`/`50`/`60` fps를 지원하고(샘플 정확성 유지), `DX`/`MX`/`FX`/`AMB` `bus_groups()` 매핑 헬퍼를 제공하며, `compare_waveform()`에서 스템 디코드를 캐시한다.
4. **레거시 문서 정합:** `references/phase-contract.md` 및 `video-postproduction-skills/postproduction-supervisor/SKILL.md`에 남아 있던 `DES-38` 포스트 `gemflow` 단독 문구를 `DES-77`/`DES-78` 정본(`ace-music` 1순위 Wave 2 생성, `gemflow` 레거시 폴백, 포스트 순수 믹스)으로 통일한다.

## 승인 기록

| 날짜 | 전이 | 승인자 | 근거 | 비고 |
|---|---|---|---|---|
| 2026-12-20 | (신규) → `draft` | agent(agy) | DES-78 후속 구조 과제 3건 도출 | |
| 2026-12-20 | `draft` → `review` | agent(agy) | `cue_sheet_models`, `scripts/cue_sheet`, `project_pro_to_post`, `soundcraft*`, `phase-contract` 대조 완료 | |
| 2026-12-20 | `review` → `approved` | user | 사용자 승인("응 진행해") | |
| 2026-12-20 | `approved` → `active` | agent(agy) | 구현 및 검증 완료: `docs/qa/2026-12-20-des79-acceptance-report.md` (`41+34 passed`, `basedpyright-post 0 errors`) | |
