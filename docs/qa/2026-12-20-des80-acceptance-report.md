# DES-80 수용 검증 리포트 — 연출 · 카메라 샷/연속성 · 프리비즈/애니매틱 종단 무결성

- **일자:** 2026-12-20
- **설계 문서:** [DES-80](../../video-preproduction-skills/docs/design/80-directing-camera-continuity-and-previs-integrity.md)
- **범위:** Wave 1(거짓 PASS · 스키마 위반 · 180°/조명/연출 보호) · Wave 2(조립 · 라우팅 · 샷문법 · 캔버스 트랜스파일러) · Wave 3(검증 스크립트 · 핸드오프 · 깨진 링크)

## 1. 주요 수정 파일 (19개 코드/문서 + 신규 테스트 1개)

### Wave 1
- [animatic_gate.py](../../video-preproduction-skills/scripts/cp2/animatic_gate.py) — `qar_matches()`의 `verdict == "PASS"` 검증, `evaluate()`의 `animatic.mp4` 누락 감지(`missing` 기록 및 `exit_code=1`).
- [prompt_restructure.py](../../video-preproduction-skills/scripts/cp2/prompt_restructure.py) — `_META_SKIP`에서 `Axis:`/`Light:` 제거 차단 해제; `Axis:`/`Light:`를 전용 항목(`'axis'`/`'light'`)으로 파싱해 메타 접두어 노출 없이 프로즈를 유지하고, 압축(`trim_scene`/`first_sentence`) 시 `Action:`을 덮어쓰지 않도록 분리; `body_fit()`에서 여유 예산 내 `emotion`/`props` 절 보존.
- [prompt_compile.py](../../video-preproduction-skills/scripts/cp2/prompt_compile.py) — `_format_shots()`·`_format_action_shots()`에서 `Axis:`/`Light:` 내용 보존 및 메타 접두어 제거; `_CAMERA_MOVE_PATTERNS` 방향·별칭·오탐(`Pan right`, `Orbit`, `Zoom in/out` vs `Push/Pull`, `frying pan`/`shakes head` 제외, `static shot`/`locked-off`) 수정; Seedance 연기 동사 보존; Runway/Luma FLF2V·I2V 180° 축 보존; `b2_protected`를 `drop_intent` 이후에도 보존; Kling `camera_control`의 실제 카메라 큐 추출.
- [gen_sidecar.py](../../video-preproduction-skills/scripts/previs_v2v/gen_sidecar.py) — `cp2/references.py` 속성(`camera_motion`, `composition`, `pose`, `identity`, `costume`, `face`) 정렬 및 `slot_index`/`uploads`/`references`/`panel_plan`/`slot_budget` 기록.
- [generation_manifest.py](../../scripts/generation_manifest.py) — `compile_state()`의 `end_frame_source` 우선순위를 `before_side.get("end_frame_source") or "none"`으로 수정.
- [visual_seam_check.py](../../video-production-skills/scripts/visual_seam_check.py) — `_rgb_to_lab_mean()` 픽셀별 sRGB→linear→XYZ→CIE Lab 변환 후 평균(uint8 자동 정규화 포함), `_edge_wobble_score()`에서 `max(std, mean)` 적용으로 균일 점프 검출.

### Wave 2
- [direction_compile.py](../../video-preproduction-skills/scripts/direction_compile.py) — `en-*` 접두어 판정, `proxemics`/`status_shift`/`key_direction` 포함, `inputs_digest()`에 `lighting-technique-matrix.csv`·`emotion-family-map.csv` 추가, 멀티컷 카메라 `Shot N:` 접두어, `never` 예산·언어 필터.
- [paradigm_router.py](../../video-preproduction-skills/scripts/cp2/paradigm_router.py) — `_DIEGETIC_CUE_RE`에서 `screen left/right/...`·`pass` 오탐 제거, `ELS`/`LS`/`MFS` 스케일 추가, `FLF_TRANSITION_RULES` 및 `_has_major_transition()`에 `match_cut_graphic`/`match_cut_action`/`whip_pan`·`transition_out` 반영.
- [shot_grammar.py](../../video-preproduction-skills/scripts/shot_grammar.py) — `_SHOT_ALIASES`·`_SHOT_EQUIV`(`ELS↔EWS`, `LS↔WS`) 및 단어경계 정규화(`"medium shot (focus)"`→`"MS"`, `"CUTAWAY"`≠`"CU"`), `SG01` 별칭 동등성 검사, `SG03` 연속 3컷 `static` 샷 크기 무관 검출.
- [canvas_graph.py](../../video-production-skills/production/canvas_graph.py) — `_normalize_mode()`에 `motion_transfer`/`camera_lock`/`v2v_camera_lock`/`r2v_motion` 추가, `i2v`/`flf2v`에서 비디오 모션 참조 보존, Dreamina `switch` 후보 해소 및 스텝 생성, Newtake `asset`/`keyframe` 생성 및 포트 반영, ComfyUI `video_extend`/`keyframe_*`/`prev_tail` 매핑.
- [prompt_assemble.py](../../video-preproduction-skills/scripts/cp2/prompt_assemble.py) — `direction-brief` `format_style` 우선(폴백 `format`), `DNT` 1~6번 번호 항목 파싱(`_extract_dnt_intent`), `CAM-LGT-LOOK*.md` 글롭 포함, `camera_motion`과 `CAM` 설명 병합, 영문 `B1` `"vertical"` 하드코딩 제거, `dc.attach()` 실패 경고 기록.

### Wave 3
- [target_emotion_check.py](../../video-preproduction-skills/scripts/target_emotion_check.py) — `TE04` 마지막 씬 선택 시 `visual_progression` 섹션 제외.
- [relationship_dynamics_check.py](../../video-preproduction-skills/scripts/relationship_dynamics_check.py) — 3인 이상에서 `subject` 미포함 쌍의 부호 반전 방지.
- [lighting_technique_check.py](../../video-preproduction-skills/scripts/lighting_technique_check.py) — `LT03`에서 `transition_in`/`transition_out`/`join_relation` 확인, `compare_signature()`에 `left`/`right`/`top`/`bottom` 지원.
- [bundle.py](../../video-preproduction-skills/scripts/previs_v2v/bundle.py) — `panel_candidate` 필드 기록.
- [video_contact_sheet.py](../../scripts/video_contact_sheet.py) — `reverse36` 덮어쓰기 방지(`--force`) 및 `ffmpeg` 비정상 종료 검출.
- [animatic_review.py](../../video-preproduction-skills/scripts/animatic_review.py) — `UNFILLED` 정규식 완화(`16:9/24fps` 허용, 단독 `/`·`|`, `TBD`/`TODO`/`PENDING`, `<`/`>`, 공백 차단 유지).
- [storyboard-artist/SKILL.md](../../video-preproduction-skills/storyboard-artist/SKILL.md) · [cinematographer/SKILL.md](../../video-preproduction-skills/cinematographer/SKILL.md) — 상대 경로(`../../scripts/paradigm_router.py`, `../../references/camera-move-catalog.yaml`) 수정.

### 회귀 테스트
- [test_des80_directing_camera_previs.py](../../tests/test_des80_directing_camera_previs.py) — 12개 회귀 테스트 추가.

## 2. 실측 검증 결과

| 검증 항목 | 명령 | 결과 |
|---|---|---|
| 루트 DES 회귀 (`DES-76/78/79/80`) | `pytest tests/test_des80_... test_des79_... test_des78_... test_des76_... -q` | **27 passed** (6.01s) |
| 프리프로덕션 프롬프트 | `pytest tests/test_prompt_compile.py test_prompt_restructure.py test_prompt_universal_assembly.py test_prompt_lint_audio_clarity.py -q` | **57 passed** (0.90s) |
| 프리프로덕션 연출/샷문법/애니매틱/프리비즈 | `pytest tests/test_animatic_review.py test_direction_compile_sonic.py test_shot_grammar.py test_previs_v2v_manifest.py test_previs_v2v_lint.py -q` | **44 passed** (30.91s) |
| 프로덕션 캔버스/패키지 | `pytest tests/test_canvas_graph.py -q && python3 scripts/check_package.py` | **6 passed** (0.16s), `findings: []` |
| 프리프로덕션 스킬 점검 | `python3 scripts/check_skills.py` | `skills: 20, findings: []` |
| 정적 타입 · 패키지 게이트 | `python3 -u qa/run_gates.py --quick --only basedpyright-prod basedpyright-post check-skills check-package-prod check-package-post` | **5/5 PASS** (`basedpyright-prod`/`post` `0 errors, 0 warnings, 0 notes`) |

## 3. 검증 중 발견·수정한 실제 결함
1. `visual_seam_check._rgb_to_lab_mean()`에 `uint8` 배열 전달 시 0~255 미정규화로 `L* = 4670.79`가 나오는 문제 → 정수 dtype 또는 `max > 1.0` 시 자동 `/ 255.0` 적용으로 수정(`~46.7`–`50.0` 범위 정상).
2. `prompt_restructure.py`에서 `Axis:`/`Light:`를 일반 `action` 항목으로 분류해 `first_sentence` 압축 시 실제 `Action:`이 잘리는 문제(`test_des76` 실패) 및 `test_prompt_compile`의 `Axis:`/`Light:` 메타 접두어 미노출 단언 충돌 → `'axis'`/`'light'` 전용 항목 분류 + 접두어 제거 + 압축 시 우선 드롭으로 해결.

## 4. 잔여 리스크 및 범위 외 항목
- `animatic_gate.evaluate()`에서 `animatic.mp4`가 삭제된 뒤 기존 `review.json`의 해시/입력 불일치가 함께 존재할 때 `status`는 `"stale"`로 반환되며(`exit_code=1`), 누락 경로(`missing`)에는 `animatic.mp4`가 명시된다.
- 본 패치는 `docs/qa/2026-12-20-des80-acceptance-report.md` 검증 기준으로 완료되었으며, 외부 유료 API/실제 MCP 런타임 호출은 수행하지 않았다.
