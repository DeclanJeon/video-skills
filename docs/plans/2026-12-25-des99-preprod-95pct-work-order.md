# 작업지시서 — DES-99 프리프로덕션 95%+ 고도화

- **연계 설계서:** [DES-99](../../video-preproduction-skills/docs/design/99-preprod-95pct-mastery-metaphor-ensemble-floorplan-and-sheet-annotations.md)
- **작성일:** 2026-12-25
- **원칙:** 기존 `SL00`–`SL18`, `panels_per_page in (1, 2, 4)`, 원본 `SHT-nn.png` 바이트, `QAR-1` 필수 판정(`R1`–`R16`) 100% 하위 호환. 외부 라이브러리·네트워크 추가 0건.

## 작업 단계 (`M1`–`M6`)

| 단계 | 작업 ID | 대상 파일 | 완료 조건 |
|---|---|---|---|
| **M1** | `DES99-M1` | `SYN-template.md`, `PLT-template.md`, `DNT-template.md`, `scripts/story_doc.py`, `scripts/story_lint.py` | `spatial_metaphor`·`self_deception`·`ensemble_threads`·`spatial_rule` 템플릿 추가 및 `SL19`·`SL20` 구현 |
| **M2** | `DES99-M2` | `scripts/floorplan_svg.py` (신규), `assistant-director/assets/CNT-template.md`, `cinematographer/SKILL.md` | `floorplan-v1` 순수 Python SVG 도면 렌더러 + 180° 축 린트(`FP01`)·경계 린트(`FP02`) CLI 완성 |
| **M3** | `DES99-M3` | `scripts/panel_annotations.py` (신규), `storyboard-artist/SKILL.md` | `panel-annotations-v1` 비파괴 SVG 오버레이(`camera_move`/`actor_move`/`gaze_vector`/`vfx_zone`/`aspect_guide`) + `PA01`–`PA03` 검증기 완성 |
| **M4** | `DES99-M4` | `scripts/storyboard_document_inputs.py`, `scripts/storyboard_document.py`, `scripts/render_storyboard_document.py` | `panels_per_page in (1,2,3,4,6)` 확장 + `Rev.NN`/리비전 날짜 + 씬별 평면도 SVG·패널 주석 SVG·5칸 실무 메타 자동 통합 |
| **M5** | `DES99-M5` | `story-writer/SKILL.md`, `docs/design/04-qa1-audience-reaction.md`, `audience-reaction-qa/SKILL.md`, `audience-reaction-qa/assets/QAR-1-template.md` | 절차 `4b`(침묵·비언어 치환 패스) + QA1 선택 루브릭 `R17`(공간 메타포 & 침묵 호흡) 추가 |
| **M6** | `DES99-M6` | `tests/test_des99_preprod_95pct.py` (신규) + 검증·커밋·승격 | `SL19`/`SL20`, `FP01`/`FP02`, `PA01`–`PA03`, 3/6컷 HTML/PDF, 기존 회귀(`test_storyboard_document`, `test_story_*`, `test_qa1_lane_d`) 통과 + `DES-99` `active` 승격 및 `STATUS.md` 갱신 |

## 검증 명령

```bash
python3 -m pytest tests/test_des99_preprod_95pct.py tests/test_storyboard_document.py tests/test_story_*.py tests/test_qa1_lane_d.py tests/test_craft_references.py -q
python3 scripts/design_doc_status_check.py check
```
