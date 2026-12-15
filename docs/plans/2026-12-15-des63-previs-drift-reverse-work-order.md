# 작업지시서 — 2026-12-15 DES-63 프리프로덕션 집중 질문 · Pill/Pin 프리비즈 · 가챠 방지 · 캐릭터 드리프트/통합 수리 · 근거 기반 역분석

설계 정본: `video-preproduction-skills/docs/design/63-previs-pill-character-drift-and-reverse-analysis.md` (`v5`, `active`)
진행률 = 완료 항목 수 / 전체 항목 수.

## 항목

| ID | 배치 | 작업 | 산출물 | 검증 | 상태 |
|---|---|---|---|---|---|
| V-01 | B0 | 작업지시서 작성 및 베이스라인 `--quick` 게이트 확인 | 이 파일 | `qa/run_gates.py --quick` 17/17 통과 | [x] |
| V-10 | B1 | `references/camera-move-catalog.yaml` 신설 (6대 패밀리 36종 모델 중립 카메라 어휘) | `references/camera-move-catalog.yaml` | `test_des63_auto_triggers.py` 통과 | [x] |
| V-11 | B1 | `references/vertical-layout-vocabulary.yaml` 신설 (4대 그룹 16종 세로 레이아웃 어휘 + `DES-62` 세이프존 매핑) | `references/vertical-layout-vocabulary.yaml` | `test_des63_auto_triggers.py` 통과 | [x] |
| V-12 | B1 | `references/backend-registry.yaml` (`voicestudio` 제외 사유 명시) + `references/motion-infographic-backlog-triage.md` (`MG-14b` 3D 리라이팅 백로그 등록) | `references/backend-registry.yaml`, `references/motion-infographic-backlog-triage.md` | YAML 파싱 + `md-links` 0 broken | [x] |
| V-20 | B2 | `previs_v2v/threejs/scene.js` + `frame_script.py` 확장 (`standin_mode: pin|pill|mannequin|empty_set`, Z-up 기하 스펙, 색 페어·단색 소품·무채색 세트 가드, 단독 호출 `mannequin` 하위 호환) | `video-preproduction-skills/scripts/previs_v2v/{threejs/scene.js,frame_script.py}` | `pre-pytest` 1452 passed | [x] |
| V-21 | B2 | `previs_v2v/planner.py` + `bundle.py` + `gen_sidecar.py` 확장 (`M1`–`M2`→`pin`/`pill` + `hand_prop`/`pose`→`mannequin` 예외 가드, `sketch_sheet` + `PV-SKETCH-DRIFT`, `BN11` 3프레임 무동작 검출, 3대 실사 치환 가드) | `video-preproduction-skills/scripts/previs_v2v/{planner.py,bundle.py,gen_sidecar.py}` | `BN01`–`BN11` + `lint-code-registry` 정합 통과 | [x] |
| V-30 | B3 | `prompt_lint.py`에 오탐 가드 포함 `L31`(동상어)·`L32`(CU/ECU 하체 모순)·`L33`(동일 언어 `#anchor` 의역) 추가 (기본 `warning`) + `references/lint-code-registry.csv` 등록 | `video-preproduction-skills/scripts/prompt_lint.py`, `references/lint-code-registry.csv` | `test_des63_previs_and_lint.py` + `test_lint_code_registry.py` 통과 | [x] |
| V-31 | B3 | `character-designer/SKILL.md` + `assets/CHR-template.md` + `production-designer/SKILL.md` 업데이트 (주체별 앵커, Canon 불변, 개별 Turnaround, Detail Plates, `LOCKED`/`FREE`, Lighting Stress Test, `gallery.json`, 듀얼 룩 PK) | `video-preproduction-skills/{character-designer,production-designer}/*` | `check-skills` + `md-links` OK | [x] |
| V-32 | B3 | `production-supervisor/SKILL.md`, `take-reviewer/SKILL.md`, `continuity-reviewer/SKILL.md`, `video-postproduction-skills/references/take-repair.md` 업데이트 (가챠 방지 4대 규율·리메이크 오디오 분리/안전 차단 폴백·`DRF-01`~`07`·`take-repair.md` §5 시각 수리 통합) + post acceptance scope 갱신 | `video-production-skills/*/SKILL.md`, `video-postproduction-skills/references/take-repair.md`, `video-postproduction-skills/qa/implementation/current-test-scope.json` | `check-package-prod` · `check-package-post` · `check_acceptance` ok=true | [x] |
| V-40 | B4 | `scripts/video_contact_sheet.py` 신설 (`ffmpeg`+`ffprobe`+`Pillow` PTS 각인 컨택트 시트 + `manifest.json` + 비어 있지 않은 폴더 덮어쓰기 차단) | `scripts/video_contact_sheet.py` | `tests/test_video_contact_sheet.py` 통과 | [x] |
| V-41 | B4 | `concept-benchmark/SKILL.md`, `scripts/stage_bridge.py`, `scripts/genre_crosswalk.py`, `SKILL.md` 업데이트 (`[OBS]`/`[INF]`/`[CRE]`, `S0` `exit_gates` `Direction Brief Lock`, P0 `conditional_commands` `video_contact_sheet.py`, `vertical_layout_vocab` 드라마 제외 분기, `S0b` 7대 축 + 참고 레퍼런스 확인) | `video-preproduction-skills/concept-benchmark/SKILL.md`, `scripts/{stage_bridge,genre_crosswalk}.py`, `SKILL.md` | `test_stage_bridge.py` · `test_des63_auto_triggers.py` · `check-skills` OK | [x] |
| V-50 | B5 | 단위·통합 회귀 테스트 작성 (`tests/test_des63_auto_triggers.py`, `tests/test_video_contact_sheet.py`, `video-preproduction-skills/tests/test_des63_previs_and_lint.py`), `DES-63` `active` 승격 및 `STATUS.md` 갱신 | 테스트 파일 + `STATUS.md` + `DES-63` | 전 20/20 게이트 검증 완료(`--quick` 17/17 + `caption-pytest` 293 + `post-pytest` 622 + `post-acceptance` ok=true) | [x] |
| V-99 | B5 | 전체 게이트 최종 100% 통과 확인 및 진행률 100% 마감 | 이 파일 | `13/13 (100%)` | [x] |

## 진행률

완료: 13 / 13 항목 (100%)

## 차단 기록

(없음)
