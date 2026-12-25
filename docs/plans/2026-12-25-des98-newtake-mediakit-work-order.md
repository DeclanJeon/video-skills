# 작업지시서 — DES-98 Newtake 미디어키트 역설계 패턴 통합

- **연계 설계서:** [DES-98](../../video-preproduction-skills/docs/design/98-newtake-mediakit-craft-and-control-enhancements.md)
- **작성일:** 2026-12-25
- **원칙:** 기존 파일/테스트 하위 호환 100% 유지, 추가형(additive) 확장, 모든 신규 수치·관행은 `confidence: I` 표기.

## 작업 단계 및 체크리스트

| 단계 | 작업 ID | 대상 파일 | 완료 조건 |
|---|---|---|---|
| **W1** | `DES98-W1` | `video-preproduction-skills/performance-director/references/emotion-distance-matrix.yaml` | 5×5(`arousal`×`distance`) 매트릭스, 9개 앵커 좌표, 복합 감정·잔존 신호·오디션 큐·코미디 반전 템플릿 스키마 완성 |
| **W2** | `DES98-W2` | `references/flf2v-transition-archetypes.yaml` | 기존 7종 유지 + 5종(`same_pose_relight`, `doorframe_wipe_warp`, `momentum_match_cut`, `axial_center_snap`, `pose_locked_outfit_snap`) 추가 |
| **W3** | `DES98-W3` | `video-preproduction-skills/storyboard-artist/references/multicam-9grid-prompt.md` | 3-블록(참조 누수 방지/순수 3×3/미터+방위각+비매몰·관절 잠금) + `화면 추론 ±3s/5s` + 보드 3열·3단계 게이트 명세 |
| **W4** | `DES98-W4` | `video-preproduction-skills/lighting-director/references/lighting-prop-and-gobo-rules.yaml` | `prop_state_coupling`, `gobo_patterns`, `practical_motivated_rim`, `specialty_setups`, `twilight_continuity_curve` 작성 |
| **W5** | `DES98-W5` | `references/color-palette-cards.yaml`, `references/host-recipes/newtake_canvas.yaml` | 6종 3요소 팔레트 카드(5–6 hex 스와치·`black_floor_behavior`·`wardrobe_shift_note`) + `newtake_canvas.yaml` 선택 확장(`color_palette_spec`, `set_architecture_lock`, `qa_guards`) |
| **W6** | `DES98-W6` | `video-preproduction-skills/concept-benchmark/references/lock-vs-localize-schema.yaml` | `Lock` 5축 vs `Localize` 4축 스키마 및 예시(가로등 → 남산타워 기능 치환) 작성 |
| **W7** | `DES98-W7` | `video-preproduction-skills/story-writer/references/sfx-ad-12s-template.md`, `video-preproduction-skills/production-qa/references/mediakit-qa-guards.md` | 12.3s 무대사 SFX 광고 비트시트·10s 개그 아크 + `MKQ-01..04` QA 가드 작성 |
| **W8** | `DES98-W8` | `SKILL.md` 6개(`performance-director`, `lighting-director`, `storyboard-artist`, `concept-benchmark`, `story-writer`, `production-qa`) + `video-postproduction-skills/color-finisher/references/color-pipeline-looks-and-hdr.md` 링크 | 조건부 로드 문구 연결(기존 섹션 구조 유지) |
| **W8b** | `DES98-W8b` | `video-preproduction-skills/scripts/cp2/paradigm_router.py`, `video-preproduction-skills/scripts/des98_controls.py` | FLF2V 신규 5종 추론·호환성 규칙(`pose_lock_scale_drift`) + 5개 실행 서브커맨드 CLI(`emotion-coord`/`palette`/`lighting-spec`/`build-9grid-prompt`/`check-era-lock`) 구현 |
| **W9** | `DES98-W9` | `video-preproduction-skills/tests/test_des98_mediakit_enhancements.py` | 모든 YAML/MD 스키마·hex 형식·5×5 범위·FLF2V 12종·`SKILL.md` 연결·`MKQ-01..04` 검증 |
| **W10** | `DES98-W10` | 검증·마감 | `pytest` 신규+회귀(DES-91/97/story/canvas), `design_doc_status_check.py check`, 커밋(`DES-98` 승격 시 `STATUS.md` 갱신) |

## 검증 명령

```bash
python3 -m pytest tests/test_des91_flf2v_bridge_and_archetypes.py video-production-skills/tests/test_canvas_graph.py video-preproduction-skills/tests/test_des98_mediakit_enhancements.py video-preproduction-skills/tests/test_story_*.py video-preproduction-skills/tests/test_qa1_lane_d.py video-preproduction-skills/tests/test_craft_references.py -q
python3 scripts/design_doc_status_check.py check
```

## 리스크 및 완화

- **리스크:** `flf2v-transition-archetypes.yaml` 신규 5종 추가 시 기존 컴파일/테스트가 `aliases` 충돌이나 필수 키 누락으로 실패할 수 있음 → 모든 신규 아키타입에 `DES-91` 필수 키(`aliases`, `allow_multi_location`, `recommended_duration_s`, `reference_basis`, `camera_path_en/ko`, `phase_templates_en/ko`, `peak_sfx_en/ko`, `negative_guards`) 완비.
- **리스크:** `newtake_canvas.yaml`에 키를 추가하면 `canvas_graph.py`가 unknown key 오류를 낼 수 있음 → 구현 전 `canvas_graph.py` 로드 검증 및 테스트로 즉시 확인.
