# DES-80 — 연출 · 카메라 샷/연속성 · 프리비즈/애니매틱 종단 무결성 패치

- **문서 ID:** `DES-80` · **버전:** `r1` · **작성일:** 2026-12-20
- 상태: `active`
- **상위/연계 계약:** [DES-47](47-provider-doc-sync-and-model-prompt-compiler.md) · [DES-60](60-previs-first-class-clip-and-provider-neutral-motion-transfer.md) · [DES-61](61-direction-realization-loop.md) · [DES-64](64-animatic-review-gate-contract.md) · [DES-79](79-cuesheet-unification-soundcraft-multifps-and-doc-sync.md)

## 목표
1. **Wave 1 — 거짓 PASS · 스키마 위반 · 180°/조명/연출 삭제 차단**
   - `animatic_gate.py`: `missing` 비어 있지 않으면 실패 처리, `mp4.is_file()` 검증, `QAR-A` `verdict == "PASS"` 검증.
   - `prompt_restructure.py` / `prompt_compile.py`: `Axis:`/`Light:` 보존, `drop_intent`에서 연출·침묵·감정곡선·손연기 보호, `_CAMERA_MOVE_PATTERNS` 방향·별칭·오탐(`Pan right`, `orbit`, `frying pan`, `shake head`, `static hold`, `dolly` vs `zoom`) 수정, Kling `camera_control` 실제 카메라 추출, Seedance 연기 동사 보존, `emotion_curve` `EMO-nn` 노출 방지, Runway/Luma FLF2V/I2V 180° 축 보존.
   - `gen_sidecar.py` / `generation_manifest.py`: `cp2/references.py` 속성(`camera_motion`) 정렬 및 `slot_budget`/`slot_index`/`uploads`/`panel_plan` 생성, `_previs_gens()` 검증, `compile_state()` `end_frame_source` 우선순위 수정.
   - `visual_seam_check.py`: `_edge_wobble_score()` 균일 플리커(`max(diffs)` + `std`) 수정 및 픽셀별 sRGB→Lab 변환 후 평균(최대 22.68 ΔE 오차 제거).
2. **Wave 2 — 조립 · 라우팅 · 샷문법 · 캔버스 트랜스파일러 정합**
   - `prompt_assemble.py`: `direction-brief` `format_style`, `DNT` 1~6번 파싱, `CAM-LGT-LOOK*.md`, `camera_motion`과 `CAM` 병합, 영문 `"vertical"` 하드코딩 제거, `dc.attach` 예외 경고 기록.
   - `direction_compile.py`: `en-*` 접두어, `light_en` `key_direction` 포함, `expression_en`/`extras_en` 누락 필드 복구, `never` 예산·언어 정합, `inputs_digest`에 `lighting-technique-matrix.csv` 추가.
   - `paradigm_router.py`: `_is_diegetic_insert` `"screen left"`/`"pass"` 오탐 제거, `ELS`/`LS`/`MFS`·`transition_out`·`match_cut_graphic` 반영.
   - `shot_grammar.py`: `_normalize_shot` 단어경계 매칭 + 별칭, `SG-01` 별칭 검사, 연속 3컷 `static` 샷 크기 무관 검출.
   - `canvas_graph.py`: ComfyUI `keyframe`/`prev_tail`/`video_extend`, Dreamina `switch` 노드, Newtake `asset`/`keyframe`, `i2v`/`flf2v` 비디오 모션 참조 보존, 미지 모션 모드 처리.
3. **Wave 3 — 검증 스크립트 · 핸드오프 · 문서 정리**
   - `target_emotion_check.py`(`visual_progression` 제외), `relationship_dynamics_check.py`(3인+ 지위 부호), `lighting_technique_check.py`(`transition_in`/`out`), `previs_v2v/bundle.py`(`panel_candidate`), `video_contact_sheet.py`(`reverse36` 에러·덮어쓰기 차단), `animatic_review.py`(`UNFILLED` 정규식 완화), `storyboard-artist/SKILL.md`·`cinematographer/SKILL.md` 깨진 경로 수정.

## 승인 기록

| 날짜 | 전이 | 승인자 | 근거 | 비고 |
|---|---|---|---|---|
| 2026-12-20 | (신규) → `draft` | agent(agy) | 연출·카메라·프리비즈 3축 전수 QA 결함 도출 | |
| 2026-12-20 | `draft` → `review` | agent(agy) | 재현 검증 완료된 3-Wave 패치 범위 확정 | |
| 2026-12-20 | `review` → `approved` | user | 사용자 승인("응 패치 작업을 진행하자.") | |
| 2026-12-20 | `approved` → `active` | agent(agy) | Wave 1~3 구현 및 수용 리포트(`docs/qa/2026-12-20-des80-acceptance-report.md`) 검증 완료 | |
