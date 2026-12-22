# 91 — FLF2V 브리지 컴파일 고도화 및 FrameAtlas 전환 아키타입 계약 (`DES-91`)

- 문서 ID: `DES-91` · 상태: `active` (2026-12-22)
- 적용: 첫 프레임·끝 프레임(`flf2v`) 및 멀티 키프레임(`keyframe_multi`) 연결 연출·프롬프트 컴파일·캔버스 실행·사전 린트 전반.
- 연계: [DES-45](45-action-prompt-compilation-and-slot-dialects.md)(방언 슬롯 매핑), [DES-47](47-provider-doc-sync-and-model-prompt-compiler.md)(패러다임 라우팅), [DES-90](90-action-frame-pack-and-microcut-choreography.md)(다중 키프레임 체인·`_build_keyframe_bridge_block`).
- 소유: `video-prompt`, `storyboard-artist`, `production-director`, `production-qa`.

## 1. 감사 배경 및 해결한 결함

`video-skills`(`4bde071`) 전수 감사와 실시간 `api.frameatlas.ponslink.com`(`catalogVersion: cb0de52685c7`) FLF2V 레퍼런스 12건 대조에서 다음 단절·공백이 확인됐다.

1. **`P0` 배선 단절 (`prompt_assemble.py` → `prompt_compile.py`)**: `side['start_state']`, `side['end_state']`, `side['mid_beats']`, `side['frame_transitions']`, `sub_packets`, `recommended_head_trim_frames`가 일반 조립 경로의 `VPR.map.json`에 복사되지 않아 `_build_keyframe_bridge_block()`이 빈 문자열을 반환하고 1줄 일반 상투문으로 폴백됨.
2. **`P0` 멀티키프레임 `sub_packets` 미팬아웃 및 경계 트림 누락**: 3패널 이상 `flf2v_chain`의 `sub_packets`와 `shared_next_panel` 경계 트림(`recommended_head_trim_frames=8`)이 `GEN` 패킷·`batch.json`·`canvas_graph.py`로 전달되지 않음.
3. **`P1` FrameAtlas 실측 FLF2V 6대 요소 공백**: 오프닝 슬롯 앵커 선언(`@image1` / `@image2`), `duration_s` 비례 3막 시간 분할 브리지(`0–30%` / `30–70%` / `70–100%`), 전환 아키타입 카탈로그, 안티모프 부정 가드(`no black frames`, `no jump cuts`, `no unintended cuts`, `no morphing pop`), 전환 정점(`t_mid`) 마이크로 SFX 동기화, `B4` 비축 광원·질감·렌즈 보존.
4. **`P1` Kling `flf2v` `camera_control` 충돌**: 시작/끝 프레임이 이미 카메라 궤적을 고정하는데도 `shot_cams` 기반 `camera_control`이 자동 주입됨.
5. **`P2` 린트·호환성 게이트 부재**: `start_frame` ↔ `end_frame` 샷 스케일 급변/인물 수/조명 변경 및 `duration_s` 대비 물리 변화량 정합성을 검사하는 게이트가 없음.

## 2. 구현 요약

### 2.1 전환 아키타입 카탈로그 ([flf2v-transition-archetypes.yaml](../../../references/flf2v-transition-archetypes.yaml))
실측 FrameAtlas 레퍼런스(`Pool Party Top-Down`, `Ivory Lace Desert Gallop`, `Golden Flower Field Drone`, `Angel Warrior Hero Pose`, `Ink Stroke World Morphing Animation`, `Nano Banana + Seedance 2.5 High School First Love Film`, `Seamless Outfit Changes Through a Pixel Field`, `Whip Pan`, `Flying Kick Transition to a Midnight Motorcycle`, `Rack Focus`, `Pass-through objects — Physical Moves`, `Six Rooms · shot 01`)에서 7종 전환 아키타입을 추출했다.
- `seamless_bridge`, `pass_through`, `whip_pan`, `rack_focus`, `orbit_reveal`, `match_cut_impact`, `occlusion_transition`
- 각 항목은 `allow_multi_location`, `recommended_duration_s`, `phase_templates_en/ko`(`departure`/`midpoint`/`arrival`), `peak_sfx_en/ko`, `negative_guards`를 제공한다.

### 2.2 `cp2/paradigm_router.py`
- `infer_transition_archetype(row)`: 보드 행의 `transition_archetype`/`transition_rule`/`camera_motion`/`notes`에서 정본 아키타입을 추론.
- `check_flf2v_pair_compatibility(...)`: `scale_jump(>=4)`, `aspect_mismatch`, `character_count_mismatch`, `lighting_shift_unbridged`, `duration_too_short(<2.0s)`, `duration_too_long_unanchored(>8.0s)` 점검.
- `shared_boundaries` 및 `flf2v` 결정에 `transition_archetype`, `flf2v_compatibility`, `next_head_trim_frames: 8` 기록.

### 2.3 `cp2/prompt_assemble.py` & `production/canvas_graph.py`
- `_build_gen_packet`: `transition_archetype`, `flf2v_compatibility`, `mid_beats`, `frame_transitions`, `sub_packets`, `recommended_head_trim_frames`, `next_head_trim_frames`, `pair_index`, `start_state`, `end_state`를 `VPR.map.json`에 보존.
- `assemble_project_prompts`: 3패널 이상 `flf2v_chain`의 `sub_packets`를 개별 `flf2v` `GEN` 패킷으로 팬아웃하고 `batch.json`과 `canvas_graph.py`의 `video_gen.params`에 `transition_archetype`/`recommended_head_trim_frames`/`next_head_trim_frames`를 전달.

### 2.4 `cp2/prompt_compile.py`
- `_build_keyframe_bridge_block(..., dialect=...)`: 오프닝 슬롯 앵커(`@image1`/`@image2`, `<<<image_1>>>`/`<<<image_2>>>`, `[Image 1]`/`[Image 2]`), 명시적 `frame_transitions`/`mid_beats` 또는 `duration_s` 비례 3막 브리지(`0–30%`/`30–70%`/`70–100%`) 자동 합성, 안착(`landing`) 상태 고정.
- `B4` 필터 화이트리스트 확장: `lighting`/`light direction`/`color temperature`/`exposure`/`texture`/`material`/`lens`/`focal`/`scale`/`proportion`(한글 대응 포함) 보존.
- `B6` 전환 정점(`t_mid`) 마이크로 SFX 자동 동기화(Seedance는 `<...>` 꺾쇠 형식 적용).
- `B7`/`negative_prompt`/`negative_rewrite_notes`: 모델 `negative_prompt_mode`에 맞춰 `no black frames`, `no jump cuts`, `no unintended cuts`, `no morphing pop`(또는 긍정 연속 테이크 문구) 자동 주입.
- Kling `flf2v`에서 명시적 `side['camera_control']`이 없는 경우 자동 `camera_control` 주입을 생략하고 `camera_control_omitted_reason="flf2v_frames_lock_trajectory"` 기록.

### 2.5 `prompt_lint.py` (`VPC05` 강화 + `VPC08`, `VPC09`)
- `VPC05`: 다중 샷/다중 장소 `flf2v`에서 허용 아키타입(`pass_through`, `whip_pan`, `match_cut_impact`, `occlusion_transition`) 명시 여부에 따라 메시지 구분.
- `VPC08` (`warning`): `flf2v` 프롬프트의 오프닝 프레임 앵커, 안착 비트, 안티모프/연속 테이크 가드 누락 점검.
- `VPC09` (`warning`): `flf2v` 지속시간 극단(`0<d<2.0s`, `d>8.0s`+`mid_beats` 부재) 및 `flf2v_compatibility` 이슈 표면화.

## 승인 기록

| 날짜 | 전이 | 승인자 | 근거 | 비고 |
|---|---|---|---|---|
| 2026-12-22 | (신규) → `draft` | user | 사용자 지시: "좋아 보강작업을 진행하자." (FLF2V 감사 결과 `P0`+`P1`+`P2` 전면 보강) | FrameAtlas 실측 레퍼런스 기반 |
| 2026-12-22 | `draft` → `review` | impl | `flf2v-transition-archetypes.yaml`, `paradigm_router.py`, `prompt_assemble.py`, `prompt_compile.py`, `prompt_lint.py`, `canvas_graph.py` 반영 및 `tests/test_des91_flf2v_bridge_and_archetypes.py` 작성 | 검증 게이트 실행 전 |
| 2026-12-22 | `review` → `approved` | user | 사용자 보강 승인 및 `test_des91_flf2v_bridge_and_archetypes.py` / 회귀 테스트 통과 | [2026-12-22-des91-acceptance-report.md](../../../docs/qa/2026-12-22-des91-acceptance-report.md) |
| 2026-12-22 | `approved` → `active` | user | [2026-12-22-des91-acceptance-report.md](../../../docs/qa/2026-12-22-des91-acceptance-report.md) | 커밋 전 게이트 검증 |
