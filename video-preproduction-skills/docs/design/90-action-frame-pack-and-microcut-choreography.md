# 90 — 고밀도 `8 / 16 / 32-프레임` 액션 키프레임 팩 & 마이크로컷 연출 계약 (`DES-90`)

- 문서 ID: `DES-90` · 상태: `active` (2026-12-22)
- 적용: 추격·파쿠르·근접 격투·기갑(메카) 교전·변신 결전·압박 인터컷처럼 **물리적 운동 에너지와 타격 리듬이 핵심인 시퀀스**.
- 연계: [DES-12](12-action-direction-contract.md)(액션 샷 팔레트 `AL01..AL13`), [DES-45](45-action-prompt-compilation-and-slot-dialects.md)(액션 타임라인 컴파일), [DES-49](49-reference-planner.md)(레퍼런스 슬롯 플래너), [DES-64](64-animatic-review-gate-contract.md)(애니매틱 검수), 교훈 `2026-12-06-AI-액션-클립-연결은-raw-join보다-중복-액션-EDL이-중요`.
- 소유: `production-director`, `assistant-director`, `storyboard-artist`, `film-editor`, `video-prompt`, `production-qa`.

## 1. 배경 및 해결하려는 문제

단일 키프레임(`P1`) 1장으로 4~10초 AI 액션 클립을 생성해 그대로 이어 붙이면 다음 결함이 반복됐다:
1. **느리고 붕 뜬 움직임**: 예비동작·도약·접점·반동 포즈 없이 AI가 임의로 중간을 채우며 슬로우모션처럼 처짐.
2. **스탠스 리셋**: 앞 클립 끝의 돌진과 다음 클립 첫 프레임의 대기 자세가 충돌(`raw join` 한계).
3. **패널 슬롯 기아**: `image_cap=5` 모델에서 인물·의상·배경 `required=4` + `reserve=1` 조합 시 **액션 포즈 패널이 0장** 업로드됨.
4. **멀티 패널 애니매틱 미반영**: `04_board/index.csv`에 `P1;P2;P3;P4`를 넣어도 `build_animatic.py`·`animatic_review.py`가 첫 패널(`P1`)만 길게 재생해 사쿠가 리듬 검수가 불가능함.

## 2. 2축 `8 / 16 / 32-프레임` 액션 연출 체계

### 축 1 — 프리프로덕션 연속 키프레임 팩 (`action_pack_tier`)

| 티어 | 키프레임 수 | 권장 용도 | 권장 보드 분배 | 권장 `hold_frames` 리듬 (`24fps`) |
|---|---|---|---|---|
| **`8`** | `8`장 | 기습 회피, 벽면 파쇄, 짧은 압박 인터컷 | `4컷 × 2포즈(P1;P2)` 또는 `2컷 × 4포즈` | `8f(0.333s)` / `16f(0.667s)` / `32f(1.333s)` |
| **`16`** | `16`장 | 추격전, 파쿠르 탈출, 2라운드 교전 | `8컷 × 2포즈(P1;P2)` 또는 `4컷 × 4포즈` | 빠른 컷(`<=16f`) `>=50%`, 타격 ECU(`8f`) `>=20%` |
| **`32`** | `32`장 | 변신/장갑 도킹 + 4페이즈 보스/메카 결전 + 락온 + 피니셔 | `16컷 × 2포즈(P1;P2)` 또는 `8컷 × 4포즈` | `32f → 8f → 8f → 32f` 완급 및 `8f` 히트스톱 |

모든 키프레임은 아래 생체역학/연출 필드를 기록한다:
- `phase`: `anticipation` | `launch` | `approach` | `impact_ecu` | `recoil` | `spatial_move` | `lock_on` | `finisher`
- `hold_frames`: `{8, 16, 32, 48}` (`24fps` 기준 `0.333s`, `0.667s`, `1.333s`, `2.000s`)
- `zone`, `screen_dir`, `shot_size`, `angle`, `camera_move`, `threat_in_frame`, `cause_chain`
- `kinetic_cue`: 실사 액션에서는 피부 변형 스미어 대신 **방향성 모션블러, 금속 스파크, 빗물 비산, 벽돌 파편, 유압 증기**로 기술한다.

### 축 2 — 서브비트 `GEN` 패킷화 + 레퍼런스 우선순위 + `24fps` 충격 EDL

1. **액션 서브비트 `GEN` 분할**: 동일 공간 존(`zone`)의 연속 포즈 `2~6`장(`4~10s`)을 하나의 짧은 액션 `GEN`으로 묶어 모델의 방향성 드리프트를 차단한다.
2. **레퍼런스 슬롯 기아 방지(`action_keyframe_priority`)**: `cp2/refplanner.py`는 `action_keyframe_priority=true` 또는 보드 `segment=action`/`action_pack` 행이 있고 `image_cap>=4`일 때, `reserve=0` 조정 및(여전히 부족 시) 포즈 패널에 배경이 이미 베이크된 `location_ref` 최대 1개를 후순위화해 **`>=2`장의 연속 액션 포즈 패널** 업로드를 보장한다.
3. **속도·중복 액션 EDL 규칙**:
   - 액션 `VPR`은 `speed_policy: "no_slow_motion"`(`No slow motion, real high-speed kinetic motion blur`)을 명시한다(명시 `hit_stop` 구간 제외).
   - 포스트프로덕션(`08_post`)은 `action_frame_pack.py export-edl`이 생성한 `action-impact-edl-v1` JSON(`timeline_in_frame`, `timeline_out_frame`, `hold_frames`, `recommended_source_head_trim_frames=8`, `hit_stop_frames`)을 기준으로 체인 클립 앞 `8f` 내외의 대기·자세 리셋 구간을 제거하고 `8f/16f/32f` 그리드로 타격 컷을 맞춘다.

## 3. 자동 검증 규칙 (`action_frame_pack.py` · `AFP01..AFP08`)

| 코드 | 규칙 |
|---|---|
| `AFP01` | 각 팩의 `tier`는 `{8, 16, 32}`이며 `len(frames) == tier` |
| `AFP02` | 모든 프레임 `hold_frames ∈ {8, 16, 32, 48}`, 빠른 프레임(`<=16f`) `>=50%`, `8f` 충격 프레임 `>=20%` |
| `AFP03` | 필수 인과 단계(`anticipation`, `launch`, `impact_ecu`, `recoil`) 전부 포함 + `macro`/`ecu` 비율 `>=20%` |
| `AFP04` | 연속 두 프레임의 `(shot_size, angle, camera_move)` 동일 금지 |
| `AFP05` | 유효한 `cut`/`panel`/`gen` 식별자 매핑 및 `GEN`당 `2..6` 프레임 범위 |
| `AFP06` | `speed_policy`(`no_slow_motion` 등) 및 전 프레임 비어 있지 않은 `kinetic_cue` |
| `AFP07` | `--check-images` 지정 시 `05_sheet/IMG/<panel>.png` 실파일 존재 |
| `AFP08` | `--project`에 `04_board/index.csv` 존재 시 패널 순서 일치 및 컷 길이 `±0.15s` 정합 |

## 4. 멀티 패널 사쿠가 애니매틱 & 드라마 리듬 프로필

- `build_animatic.py`와 `animatic_review.py`는 `panels`가 `P1;P2;...;PK`일 때 `cut["frames"]`를 `K`개 패널로 정밀 분배해 순차 렌더·연결한다(기존 단일 패널 컷과 100% 하위 호환).
- `drama_rhythm_lint.py`에 하이브리드 액션 드라마용 `action_drama` 프로필(`ASL <= 2.6s`, `<2.0s >= 45%`, `CV >= 0.30`)을 제공한다.

## 5. 3D 프리비즈 모션 연출 결합 (`BoneDry` `plateforge` · `DES-35/39/46/60`)

정적 `8 / 16 / 32-프레임` 키프레임만으로는 연속 카메라 궤적·다중 인물 체급(`2.8m` 기갑 vs `1.63m` 인간 vs 사족 로봇)·180° 공간 축이 컷 사이에서 흔들릴 수 있다. 따라서 `M2`/`M4` 복합 공간 모션이 포함된 액션 `GEN`은 다음 **3자 역할 분담**([DES-39](39-previs-guided-motion-bundle.md) §1)을 따른다.

| 소유 | 정하는 것 | 정본 산출물 |
|---|---|---|
| **정적 키프레임** (`codex-imagen`) | 인물/기갑 외형·조명·질감·피크 포즈·타격 접점 | `05_sheet/IMG/Snn-Cnn-P1.png` (`8/16/32f` 팩) |
| **3D 프리비즈 모션 플레이트** (`BoneDry` `plateforge`) | 연속 3D 카메라 궤적(`orbit`, `Dutch wall-run`, `crane`, `low dolly`), 체급 스케일, 이동 방향 블로킹 | `CAM-nn@v1` → `04_board/previs/plates/plate_CAM-nn.mp4` (`1280×720`, `24fps`, 무음 `-an`) |
| **프롬프트** (`[B2]` + `[B5]`) | 두 입력 결합 + **회색 프록시 누수 방지(Grey-Proxy Leak Guard)** | `VPR-nn.md` (`camera_motion, action, pose`만 참조; 회색 마네킹·체커 바닥 재현 금지) |

- **실행 CLI**: `python3 video-preproduction-skills/scripts/action_frame_pack.py render-previs --specs-dir <dir> --out-dir <dir> [--engine bonedry|auto] [--max-clip-s 15.0] [--json]`
  - `camera-spatial-1.0` 스펙(`spatial_spec.validate`)과 `<stem>.extras.json`(`extras_schema.validate_extras`)을 검증하고, `plateforge`로 `1280×720` `24fps` 무음 MP4 플레이트, `PV03` 해시 출처 파일(`plate_<shot_id>.meta.json`), 3프레임(`start/mid/end`) 시각 QA 스트립(`<shot_id>_strip.png`)을 생성한다.
- **보드·프롬프트 결속**: 해당 액션 컷에 `camera=CAM-nn@v1`, `motion_ref=REF-CAM-nn-plate@v1`(`role: "camera_motion"`, `videos` 슬롯 1)을 결속한다(`r2v` 비디오 참조 지원 모델에서는 `Image 1..N` + `Video 1`, `video_edit` 호스트에서는 `previs_v2v` 번들).

## 6. 다중 키프레임 자동 분해 & 구간별 브리지 프롬프팅 (`compile-packets`)

`8 / 16 / 32-프레임` 팩을 단일 생성 호출에 그대로 넣거나 `cut_panels[:4]`로 단순 절단하면 중간 핵심 동작(`impact_ecu`·`recoil`)이 소실되고 하드컷 구간이 억지 모핑된다. 이를 막기 위해 아래 4단계를 정식 배선했다.

1. **하드컷 자동 격리 (`_is_hard_cut_boundary`)**: 인접 프레임의 `zone`이 달라지거나 샷 크기 간격이 `>=4` 랭크(예: `macro ↔ ws`) 점프하면 `flf2v`로 잇지 않고 독립 **`i2v` 마이크로컷**으로 분리한다.
2. **연속 구간 패킷화 (`action_frame_pack.py compile-packets`)**:
   - `--mode flf2v_chain`: 연속 액션 스팬을 겹치는 **`flf2v` 쌍(`F_i → F_{i+1}`)**으로 자동 분해하고 `pair_index > 1`에 `recommended_head_trim_frames=8`을 부여한다.
   - `--mode keyframe_multi --max-keyframes 4`: 첫/끝 프레임 + 생체역학 변곡점(`impact_ecu` > `launch`/`finisher` > `recoil`/`anticipation`) 우선 4장만 앵커링하고, 슬롯에서 빠진 중간 포즈는 버리지 않고 **`mid_beats`** 텍스트 델타로 접어 넣는다.
3. **구조화 브리지 프롬프트 (`cp2/prompt_compile.py`)**: `flf2v`/`keyframe_multi` 컴파일 시 단순 1줄 프리픽스 대신 `_build_keyframe_bridge_block()`으로 **`Start State` → `t0–t1s [K1->K2] (cam / kinetic_cue)` → `Mid-beat` → `End State`** 블록을 생성한다.
4. **변곡점 점수 가중 (`cp2/refplanner.py` · `cp2/paradigm_router.py`)**: `panel_scores(..., frame_phases=...)`와 `_anchor_keyframes()`가 제한된 슬롯 안에서 타격·도약·피니셔 프레임을 우선 보존한다.

## 승인 기록

| 날짜 | 전이 | 승인자 | 근거 | 비고 |
|---|---|---|---|---|
| 2026-12-22 | (신규) → `draft` | user | 사용자 지시: "8프레임 16프레임 32프레임 형식으로 ... video-skills에 그렇게 업데이트 해놓고 작업을 진행해야 돼" | `EP02 v2` 프리프로덕션 업그레이드 선행 적용 |
| 2026-12-22 | `draft` → `review` | impl | `video-preproduction-skills/scripts/action_frame_pack.py` 및 `tests/test_des90_action_frame_pack.py` 구현 완료 | 커밋 전 게이트 검증 |
| 2026-12-22 | `review` → `approved` | user | 사용자 커밋·푸시 지시 및 `tests/test_des90_action_frame_pack.py` 7/7 통과 | [2026-12-22-des90-acceptance-report.md](../../../docs/qa/2026-12-22-des90-acceptance-report.md) |
| 2026-12-22 | `approved` → `active` | user | [2026-12-22-des90-acceptance-report.md](../../../docs/qa/2026-12-22-des90-acceptance-report.md) | `main` 반영 전 검증 완료 |
