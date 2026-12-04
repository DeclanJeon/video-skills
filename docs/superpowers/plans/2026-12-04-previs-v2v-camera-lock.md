# previs_v2v 카메라 락 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `render_mode: previs_v2v` 컷 모드를 린트·배치 검사·파이프라인 도구·QA·스킬 문서에 추가해, 3D 플레이트 → Flow V2V로 카메라를 고정한 컷을 만들 수 있게 한다.

**Architecture:** 기존 `render_mode`(`i2v`/`still_motion`) 체계를 세 번째 값으로 확장한다. 컷 단위 도구는 새 패키지 `video-preproduction-skills/scripts/previs_v2v/`에 모은다(DES-16의 `build_hybrid_clips.py`와 같은 위치 관행). 외부 호출(blender, gflow, colab, ffmpeg)은 모두 주입 가능한 runner 뒤에 두어 테스트가 외부 서비스·크레딧 없이 돈다.

**Tech Stack:** Python 3.10+, pytest(`pythonpath = scripts`), OpenCV(`cv2`, 카메라 지표 한정), ffmpeg/ffprobe, Blender 5.x(헤드리스), gflow CLI(`video edit`), 선택적 Colab CLI.

**Spec:** `video-preproduction-skills/docs/design/35-previs-v2v-camera-lock-contract.md` (DES-35, 승인됨) · 근거 `docs/superpowers/specs/2026-12-04-previs-v2v-camera-lock-design.md` §8 · 스파이크 스크립트 `docs/research/2026-12-04-previs-v2v-spike/`

## Global Constraints

- 모델명 하드코딩 금지. `gflow models --json`(`{"video":{"models":[{name,aliases,ref_cap,max_duration,durations,retires_on}]}}`)에서 `retires_on`이 null인 `omni*` 모델을 고른다. (DES-35 §5 PV3)
- `previs_v2v` 허용 tier는 `studio_full`·`hybrid_still_i2v`만. `silent_animatic` 금지. (§1, PV02)
- `previs_ref` 형식 `CAM-NN@vN`(예 `CAM-03@v2`). `render_mode == previs_v2v`일 때만 필수인 **선택 열**이며 새 필수 CSV 열을 만들지 않는다. (§3, PV01)
- 카메라 일치 자동 판정 임계값(잠정): 주축 누적 상관 ≥ 0.98 **그리고** 총 이동량 편차 ≤ 25% → `auto_pass`, 미달 → `REVIEW`, 대응점 비율 < 0.6 또는 시차 무빙 → `auto_na`. 자동 지표만으로 `PASS` 금지. (§6, PV07)
- gflow 운영: 컷 순차 제출·컷 사이 약 10분(기본 600초), `Flow UI selector drift`는 120초 후 **1회** 재시도, `waf-rejection`은 즉시 재시도 금지(`BLOCKED(cooldown)`), 제3자 동의 창을 에이전트가 수락하지 않는다. (§7)
- 쿠키·토큰·OAuth 파일을 출력·기록하지 않는다. (§7)
- 기존 `studio_full`·DES-16 동작과 해시·스키마 호환을 깨지 않는다. 기준선: `cd video-preproduction-skills && python3 -m pytest -q` 전부 통과.
- 새 코드는 외부 서비스·크레딧 없이 테스트 가능해야 한다. gflow·blender·colab 실호출 테스트는 만들지 않는다(수동 스모크는 Task 9).

## Review Focus

1. `render_mode`가 `previs_v2v`인데 `production_tier`가 생략된 헤더 → 기본 `studio_full`로 취급해 **허용**되어야 한다(DES-16과 같은 기본값 규칙). (Task 1)
2. `previs_v2v` 컷이 GEN 패킷에 들어간 배치 → 차단(별도 클립이므로). 반대로 `previs_v2v` 컷만 있고 패킷이 없는 보드는 `PBG01`로 실패하지 않아야 한다. (Task 2)
3. 같은 컷을 두 번 `waf-rejection`으로 제출하는 흐름에서 재시도 루프가 돌지 않고 즉시 `BLOCKED(cooldown)`을 반환. (Task 5)
4. 평행 이동이 거의 없는 플레이트(정지 카메라)의 카메라 지표: 0으로 나누기 없이 `auto_na`. (Task 4)
5. 매니페스트의 `camera_qa.verdict == "PASS"`인데 `visual_evidence` 경로가 없거나 파일이 존재하지 않음 → 검증 실패. (Task 3)

---

## 파일 구조

| 파일 | 책임 |
|---|---|
| `scripts/index_lint.py` (수정) | `previs_v2v` 모드·tier 게이팅·`previs_ref` 검증 |
| `scripts/cp2/prompt_batch.py` (수정) | `previs_v2v` 컷을 패킷 밖 클립으로 취급 |
| `scripts/previs_v2v/__init__.py` | 패키지 |
| `scripts/previs_v2v/manifest.py` | 매니페스트 스키마 상수·`build_manifest`·`validate_manifest`·`sha256_file` |
| `scripts/previs_v2v/camera_match.py` | 궤적 추출·비교·판정·비교 이미지 |
| `scripts/previs_v2v/plate.py` | 플레이트 렌더 래퍼·ffprobe 검증(R2/PV04) |
| `scripts/previs_v2v/gflow_runner.py` | 모델 해석·명령 생성·제출·오류 분류·재시도 정책 |
| `scripts/previs_v2v/pipeline.py` | PV0–PV5 단계 함수와 CLI(`run_cut`) |
| `scripts/previs_v2v/assets/mannequin_rig.py` | Blender 내부에서 import하는 마네킹 리그(방향 표지 포함) |
| `scripts/preflight.py` (루트, 수정) | `--mode previs_v2v` |
| `scripts/stage_bridge.py` (루트, 수정) | P6에 `previs_v2v` 명령·게이트 |
| `tests/test_previs_v2v_*.py` (신규, 전처리 tests) | 각 모듈 테스트 |
| `qa/test_stage_bridge.py`, `qa/test_preflight.py` (수정) | 브릿지·프리플라이트 테스트 |
| 스킬·문서 (수정) | Task 8 참조 |

모든 경로는 별도 표기가 없으면 `video-preproduction-skills/` 기준. 루트는 `video-skills/`.

---

### Task 1: 인덱스 린트 — `previs_v2v` 모드

**Files:**
- Modify: `scripts/index_lint.py` (`RENDER_MODES` 22행, 컷 루프 281–300행 부근, 필수 필드 계산, 하이브리드 카운트 354행 부근)
- Test: `tests/test_previs_v2v_lint.py`

**Interfaces:**
- Consumes: `index_lint.lint_project(project: Path, stage: str) -> list[dict]`, `tests/test_hybrid_tier.py`의 `_make_base_project(tmp_path)` 헬퍼(import해서 재사용, 보드 행은 CSV로 수정).
- Produces: `RENDER_MODES = ('i2v', 'still_motion', 'previs_v2v')`; 새 코드 `IX16`(`previs_ref` 누락/형식 오류); `render_mode == 'previs_v2v'`는 `IX12`로 `silent_animatic` 금지.

- [ ] **Step 1: 실패하는 테스트** — `test_previs_v2v_requires_previs_ref`(previs_v2v 컷에 `previs_ref` 비면 `IX16`), `test_previs_ref_format`(`CAM-3@v2`, `CAM-03` → `IX16`; `CAM-03@v2` 통과), `test_previs_v2v_forbidden_in_silent_animatic`(`IX12`), `test_previs_v2v_allowed_when_tier_omitted`(헤더에 `production_tier` 없어도 오류 없음, Review Focus 1), `test_previs_v2v_not_required_gen_at_prompt_stage`(`--stage prompt`에서 `gen` 비어도 `IX01` 없음), `test_previs_v2v_counts_toward_neither_hybrid_side`(hybrid tier에서 i2v 1 + still 1 + previs 1이면 통과, previs만 있으면 기존 `IX12`).
- [ ] **Step 2: 실행해 실패 확인** — `cd video-preproduction-skills && python3 -m pytest tests/test_previs_v2v_lint.py -q` → FAIL(`invalid render_mode: previs_v2v`).
- [ ] **Step 3: 구현** — `RENDER_MODES`에 값 추가; 컷 루프에서 tier 게이팅(`effective_tier == 'silent_animatic'`이면 `IX12`), `previs_ref` 정규식 `CAM-[0-9]{2}@v[1-9][0-9]*`로 검증(`IX16`), `stage == 'prompt'`일 때 `previs_v2v`는 `gen` 요구에서 제외, `i2v_count`/`still_count`에는 넣지 않는다.
- [ ] **Step 4: 통과 확인 + 회귀** — 신규 파일과 `tests/test_index_lint.py tests/test_hybrid_tier.py` 모두 PASS.
- [ ] **Step 5: 커밋** — `feat(lint): index_lint previs_v2v 렌더 모드 (DES-35 PV01/PV02)`.

### Task 2: 프롬프트 배치 — 패킷 밖 클립 취급

**Files:**
- Modify: `scripts/cp2/prompt_batch.py` (44, 115–116, 143행의 `still_motion` 분기)
- Test: `tests/test_previs_v2v_prompt_batch.py`

**Interfaces:**
- Consumes: `check_batch(...)`(기존 시그니처 유지).
- Produces: 모듈 상수 `NON_PACKET_MODES = ('still_motion', 'previs_v2v')`. 이 모드의 컷은 GEN 패킷에 나타나면 `PBG02`, 타임라인 분할(빈틈·겹침 없음)에는 `still_motion`과 동일하게 포함. 오류 메시지는 `f'{mode} cut must not appear in GEN packet'`.

- [ ] **Step 1: 실패하는 테스트** — `test_previs_v2v_cut_in_packet_is_rejected`(`PBG02`, 메시지에 `previs_v2v`), `test_board_with_only_previs_v2v_and_no_packets_passes`(Review Focus 2: `PBG01` 없음), `test_previs_and_i2v_partition_covers_runtime`(i2v 패킷 + previs 컷 구간 합이 `[0, runtime_s]`), 기존 `still_motion` 메시지 불변 회귀 1건.
- [ ] **Step 2: 실패 확인** — pytest 해당 파일 → FAIL.
- [ ] **Step 3: 구현** — `has_still`을 `NON_PACKET_MODES` 기반 `has_non_packet`으로 일반화하고, `i2v_rows`/`still_rows`를 모드 집합으로 분리하되 기존 `still_motion` 동작과 메시지를 그대로 유지한다.
- [ ] **Step 4: 통과 + 회귀** — `tests/test_prompt_batch.py tests/test_hybrid_tier.py` 포함 PASS.
- [ ] **Step 5: 커밋** — `feat(prompt-batch): previs_v2v 컷을 GEN 패킷 밖 클립으로 처리`.

### Task 3: 매니페스트 스키마

**Files:**
- Create: `scripts/previs_v2v/__init__.py`, `scripts/previs_v2v/manifest.py`
- Test: `tests/test_previs_v2v_manifest.py`

**Interfaces:**
- Produces:
  - `SCHEMA = "previs-v2v-1"`
  - `sha256_file(path: Path) -> str`
  - `build_manifest(*, cut: str, previs_ref: str, spec_path: Path, plate_path: Path, plate_meta: dict, v2v: dict, camera_qa: dict, fallback_from: str | None = None, limits: list[str] | None = None) -> dict` — 파일 해시를 채운다. 키는 DES-35 §10 그대로.
  - `validate_manifest(m: dict, *, base: Path) -> list[dict]` — 각 항목 `{"code": "PVMxx", "message": str}`. 규칙: 스키마·필수 키(`PVM01`), `audio_stripped` 가 true가 아니면 `PVM02`, `camera_qa.verdict == "PASS"`인데 `visual_evidence` 미지정이거나 `base` 기준 파일이 없으면 `PVM03`(PV07, Review Focus 5), `auto == "auto_pass"`만으로 `PASS` 선언해도 증거 없으면 `PVM03`, `fallback_from`이 있는데 `v2v.attempts` 가 없으면 `PVM04`(PV09), 플레이트·출력 파일 해시 불일치 `PVM05`.

- [ ] **Step 1: 실패하는 테스트** — 위 코드 5종을 각각 하나씩 유발하는 `test_validate_pvm01…05`, `test_build_manifest_roundtrip_validates_clean`(임시 파일 생성 후 build → validate 결과 빈 리스트), `test_pass_with_existing_evidence_is_clean`.
- [ ] **Step 2: 실패 확인** — `ModuleNotFoundError`.
- [ ] **Step 3: 구현** — 표준 라이브러리만 사용. 비밀·절대경로 홈 디렉터리를 매니페스트에 쓰지 않도록 경로는 `base` 기준 상대 경로로 저장.
- [ ] **Step 4: 통과 확인**.
- [ ] **Step 5: 커밋** — `feat(previs_v2v): 매니페스트 스키마와 검증`.

### Task 4: 카메라 일치 측정기

**Files:**
- Create: `scripts/previs_v2v/camera_match.py` (스파이크 `docs/research/2026-12-04-previs-v2v-spike/camcmp.py` 승격)
- Test: `tests/test_previs_v2v_camera_match.py` (`pytest.importorskip("cv2")`)

**Interfaces:**
- Produces:
  - `camera_trajectory(video: Path, *, step: int = 4, max_frames: int = 120) -> dict` — `{"logscale": list, "rot": list, "tx": list, "ty": list, "inlier_mean": float}` (4프레임 간격 누적).
  - `compare(plate: Path, v2v: Path, *, step: int = 4) -> dict` — 채널별 `{plate_total, v2v_total, corr (None 허용), rmse_over_range}`와 `inlier_mean`.
  - `judge(metrics: dict, *, parallax: bool = False) -> str` — `"auto_pass" | "REVIEW" | "auto_na"`. `parallax=True`이거나 plate `inlier_mean < 0.6`이거나 모든 채널 plate 범위가 0 근처면 `auto_na`(Review Focus 4). 주축은 plate 총변화(절댓값, 이동 픽셀은 해상도로 정규화)가 가장 큰 채널.
  - `side_by_side(plate: Path, v2v: Path, out_png: Path, *, frames: tuple[int, ...] | None = None) -> Path` — 시작·중간·끝 프레임, 위 플레이트 아래 V2V.

- [ ] **Step 1: 실패하는 테스트** — 합성 영상(질감 노이즈 이미지를 선형 이동·확대한 프레임을 ffmpeg 또는 cv2.VideoWriter로 생성)으로: `test_identical_videos_auto_pass`, `test_scaled_motion_within_25pct_auto_pass`(이동량 1.2배), `test_motion_off_by_50pct_review`, `test_static_camera_is_auto_na_without_error`, `test_parallax_flag_forces_auto_na`, `test_side_by_side_writes_png_with_three_columns`(출력 PNG 너비 = 열 3개 × 대표 너비).
- [ ] **Step 2: 실패 확인**.
- [ ] **Step 3: 구현** — 스파이크의 ORB+RANSAC 유사변환 누적 방식을 유지하되 `corr`가 계산 불가하면 `None`. 임계값은 모듈 상수 `CORR_MIN = 0.98`, `RANGE_DEV_MAX = 0.25`, `INLIER_MIN = 0.6`로 노출한다.
- [ ] **Step 4: 통과 확인**.
- [ ] **Step 5: 커밋** — `feat(previs_v2v): 카메라 일치 측정기 (자동 보조 판정)`.

### Task 5: gflow V2V 실행기

**Files:**
- Create: `scripts/previs_v2v/gflow_runner.py`
- Test: `tests/test_previs_v2v_gflow_runner.py`

**Interfaces:**
- Produces:
  - `resolve_model(models_json: dict, *, clip_s: float, ref_count: int = 0) -> str` — `retires_on is None`·`omni` 접두·`max_duration ≥ clip_s`·`ref_cap ≥ ref_count`인 모델명(alias 아닌 `--model` 가능 별칭 1개 포함)을 반환, 없으면 `NoModelError`.
  - `build_edit_command(plate: Path, prompt: str, *, model: str, aspect: str, out_file: Path, refs: list[Path] = (), max_credits: int, resolution: str = "720p") -> list[str]` — `["gflow","video","edit",…,"--max-credits",str(max_credits),"--json"]`. `--no-max-credits`는 쓰지 않는다. refs > 5이면 `ValueError`.
  - `classify(result: dict, stderr: str = "") -> str` — `"ok" | "selector_drift" | "waf" | "consent" | "profile_locked" | "other"`. 실측 문자열 매핑: `waf-rejection`/`UNUSUAL_ACTIVITY` → `waf`, `media-upload-rejected`/`consent` → `consent`, `profile-locked` → `profile_locked`, `selector drift` → `selector_drift`.
  - `submit(cmd, *, runner, sleeper, drift_wait_s: int = 120) -> SubmitResult` — `SubmitResult(status: str, attempts: int, result: dict, blocked: str | None)`. `selector_drift`이면 `sleeper(drift_wait_s)` 후 **1회**만 재시도. `waf` → 즉시 `status="BLOCKED"`, `blocked="cooldown"`, 재시도 없음(Review Focus 3). `consent` → `blocked="user_action"`. `profile_locked` → `blocked="lock"`.
  - `spacing_wait(prev_submit_ts: float | None, now: float, gap_s: int = 600) -> float` — 남은 대기 초(0 이상).

- [ ] **Step 1: 실패하는 테스트** — `models_json`은 스파이크 실측 구조 사용: `test_resolve_model_skips_retiring_and_picks_omni_1_2_flash`, `test_resolve_model_rejects_when_clip_too_long`(16초 요청), `test_build_edit_command_includes_max_credits_and_never_no_max`, `test_refs_over_five_raises`, `test_classify_*`(4종 실측 JSON/문구), `test_submit_retries_selector_drift_once_then_ok`(runner 호출 2회, sleeper가 120 인자로 1회), `test_submit_second_drift_returns_other_not_third_call`, `test_waf_blocks_immediately_without_retry`(runner 1회, sleeper 0회), `test_spacing_wait`.
- [ ] **Step 2: 실패 확인**.
- [ ] **Step 3: 구현** — `runner`는 `Callable[[list[str]], tuple[int, str, str]]`(returncode, stdout, stderr), `sleeper`는 `Callable[[float], None]`. 실제 기본 runner는 `subprocess.run`을 감싸되 환경변수 `GFLOW_CLI_LEASE_WAIT_SECONDS`를 설정한다(기본 1500). 출력·로그에서 쿠키·토큰 필드를 제거한다.
- [ ] **Step 4: 통과 확인**.
- [ ] **Step 5: 커밋** — `feat(previs_v2v): gflow V2V 실행기 (모델 해석·오류 분류·재시도 정책)`.

### Task 6: 플레이트 렌더 래퍼와 마네킹 리그

**Files:**
- Create: `scripts/previs_v2v/plate.py`, `scripts/previs_v2v/assets/mannequin_rig.py`
- Test: `tests/test_previs_v2v_plate.py`, `tests/test_previs_v2v_mannequin.py`

**Interfaces:**
- Consumes: `spatial_spec.validate(p)`(기존, `scripts/spatial_spec.py`).
- Produces:
  - `PlateSpec` dataclass: `fps: int`, `frames: int`, `width: int`, `height: int`.
  - `probe_video(path: Path, *, runner) -> PlateSpec` — ffprobe 결과 파싱.
  - `check_plate(path: Path, target: PlateSpec, *, max_clip_s: float, runner) -> list[dict]` — `{"code": "PLT01"…}`: fps·화면비 불일치 `PLT01`, 길이 > `max_clip_s` `PLT02`, 해상도 < 1280×720 `PLT03`, 오디오 스트림 존재 `PLT04`(R2, R6).
  - `render_plate(spec_path: Path, out_dir: Path, *, runner, host: str = "local") -> Path` — `blender --background --factory-startup --python <build_previs.py> -- --spec … --output … --mode sequence` 후 PNG 시퀀스를 ffmpeg로 `plate_<cut>.mp4`(H.264, yuv420p, 무음)로 인코딩. `host="colab-T4"`는 이번 범위에서 `NotImplementedError("remote render is a later task")`로 명확히 거절한다(DES-35 §13 결정 3: 선택 사항).
  - `assets/mannequin_rig.py`: `build_mannequin(*, facing_deg: float = 0.0, height: float = 1.75) -> bpy.types.Object` — 루트 empty 반환, 자식 중 이름이 `FACING_MARKER`인 메시를 포함(코 돌기, 로컬 −Y 전방), 관절 empty는 `shoulder_L/R, elbow_L/R, hip_L/R, knee_L/R` 이름 고정. 스파이크 `docs/research/2026-12-04-previs-v2v-spike/person.py`의 수정된 치수(원통 `depth=2`)를 계승.

- [ ] **Step 1: 실패하는 테스트** — `test_check_plate_flags_each_code`(합성 `PlateSpec`와 가짜 runner로 PLT01–04 각각), `test_render_plate_invokes_blender_then_ffmpeg_in_order`(가짜 runner가 호출 인자 기록: 첫 호출에 `--mode sequence`, 둘째 호출에 `-an` 포함), `test_render_plate_colab_not_implemented`, `test_mannequin_has_facing_marker_in_front`(`blender` 실행 파일이 있을 때만: 헤드리스로 리그를 만들고 `FACING_MARKER`가 존재하며 월드 −Y 방향으로 루트 중심보다 앞에 있음을 JSON으로 출력해 검증, 없으면 skip).
- [ ] **Step 2: 실패 확인**.
- [ ] **Step 3: 구현** — 외부 호출은 모두 `runner`로. Blender 어댑터 경로는 환경변수 `BLENDER_PREVIS_SCRIPT` 또는 `~/.local/share/contents-production-skills/blender-previsualization/scripts/build_previs.py` 순으로 찾고 없으면 `BLOCKED` 의미의 `PlateRenderUnavailable`을 던진다.
- [ ] **Step 4: 통과 확인**.
- [ ] **Step 5: 커밋** — `feat(previs_v2v): 플레이트 렌더 래퍼·검증과 마네킹 리그`.

### Task 7: 컷 파이프라인 CLI

**Files:**
- Create: `scripts/previs_v2v/pipeline.py`
- Test: `tests/test_previs_v2v_pipeline.py`

**Interfaces:**
- Consumes: Task 3 `build_manifest`/`validate_manifest`, Task 4 `compare`/`judge`/`side_by_side`, Task 5 `resolve_model`/`build_edit_command`/`submit`/`spacing_wait`, Task 6 `check_plate`/`render_plate`.
- Produces:
  - `preflight(env: dict) -> list[dict]` — PV0 항목(`blender`, `gflow`, `opencv`, `ffmpeg`)을 `{"item", "status": "ok|missing|manual", "detail"}`로. Flow 업로드 동의는 오프라인 검증 불가이므로 항상 `manual`(수동 확인 필요)로 표시한다.
  - `run_cut(project: Path, cut: str, *, stage: str, runners: Runners, now, sleeper) -> dict` — `stage ∈ {"plate","v2v","qa","handoff","all"}`. 상태는 `04_board/previs/<cut>/` 아래 파일(`plate_<cut>.mp4`, `v2v_<cut>.mp4`, `compare.png`, `previs-v2v-manifest.json`)로 이어 진행(재개 가능). 반환 `{"stage": str, "status": "ok|BLOCKED|FAIL", "blocked": str|None, "manifest": str|None}`.
  - `strip_audio(src: Path, dst: Path, *, runner) -> Path` — `ffmpeg -an -c:v copy`.
  - `main(argv) -> int` — `--project --cut --stage --json`; `BLOCKED`는 종료 코드 3.
  - 폴백: `qa` 판정이 `FAIL`이면 `status="FAIL"`, 매니페스트에 `fallback_from`을 쓰지 **않고**(감독이 결정) 다음 폴백 안내를 `next_action`에 담는다(§6.1). 사용자가 `--fallback previs_i2v`를 명시했을 때만 `fallback_from: "previs_v2v"`로 기록(PV09).

- [ ] **Step 1: 실패하는 테스트** — 가짜 runners로: `test_stage_plate_creates_plate_and_checks_it`, `test_stage_v2v_waits_for_spacing_between_cuts`(직전 제출 시각 파일을 읽어 `sleeper`가 남은 초로 호출), `test_stage_v2v_waf_returns_blocked_cooldown_exit_code_3`, `test_stage_qa_never_pass_without_visual_evidence_file`(`visual_evidence` 미제공이면 `REVIEW`로 끝나고 `PASS` 아님), `test_stage_qa_pass_when_evidence_supplied_and_auto_pass`, `test_handoff_strips_audio_and_writes_valid_manifest`(`validate_manifest` 결과 빈 리스트), `test_resume_skips_existing_plate`.
- [ ] **Step 2: 실패 확인**.
- [ ] **Step 3: 구현** — 시각 검수는 사람이 하므로 `qa` 단계는 `--visual-evidence <png> --visual-verdict PASS|REVIEW|FAIL` 인자를 받아 기록만 하고, 둘 다 없으면 `compare.png`를 생성하고 `REVIEW` + "비교 이미지를 열어 확인하라"를 반환한다. 판정서에 비교 이미지 경로를 남긴다.
- [ ] **Step 4: 통과 확인**.
- [ ] **Step 5: 커밋** — `feat(previs_v2v): 컷 파이프라인 CLI (PV0–PV5)`.

### Task 8: 프리플라이트·스테이지 브릿지·스킬 문서

**Files:**
- Modify: `scripts/preflight.py`(루트, `MODE_REQUIREMENTS`·`check_environment`), `scripts/stage_bridge.py`(P6 `mandatory_commands`/`exit_gates`), `SKILL.md`(루트, 컷 단위 기법 한 줄), `references/phase-contract.md`(경계 한 단락), `video-preproduction-skills/production-director/SKILL.md`, `…/cinematographer/SKILL.md`, `…/storyboard-artist/references/spatial-previs.md`, `…/video-prompt-engineer/SKILL.md`, `references/prerequisites.md`
- Test: `qa/test_preflight.py`, `qa/test_stage_bridge.py` (기존 파일에 케이스 추가)

**Interfaces:**
- Produces: `preflight --mode previs_v2v`가 요구하는 키 `("python3","ffmpeg","ffprobe","blender","gflow","opencv")`(colab은 선택이라 요구하지 않고 보고만). P6 브릿지가 `previs_v2v` 컷이 있는 프로젝트에서 `python3 {pre}/scripts/previs_v2v/pipeline.py --project {project_str} --cut <CUT> --stage all --json` 명령과 게이트 "previs_v2v 컷은 매니페스트 검증과 시각 검수 증거 통과"를 노출한다(해당 컷이 없으면 기존 출력과 동일).

- [ ] **Step 1: 실패하는 테스트** — `test_preflight_previs_v2v_mode_requires_blender_gflow_opencv`(가짜 `which`/모듈로 누락 시 `ok: false`), `test_stage_bridge_p6_unchanged_without_previs_cuts`, `test_stage_bridge_p6_lists_previs_command_when_cut_present`.
- [ ] **Step 2: 실패 확인**.
- [ ] **Step 3: 구현** — 스킬 문서 수정은 DES-35를 링크하고 다음만 쓴다: 감독(컷 모드 지정 기준·승인 범위), 촬영감독(`CAM-nn` 명세 저장·`previs_ref`), 스토리보드(플레이트 요구 R1–R8 요약과 방향 표지·소품 대비), 프롬프트 엔지니어(V2V 프롬프트 필수 문장, §5.1). 오케스트레이터 `SKILL.md`는 "새 route 아님, 컷 단위 기법" 한 줄과 DES-35 링크. 기존 문서 길이 한도·설명 예산 검사(`check_skills.py`, `qa` 링크 검사)를 깨지 않는다.
- [ ] **Step 4: 통과 + 문서 게이트** — `python3 qa/check_md_links.py`(링크), `cd video-preproduction-skills && python3 scripts/check_skills.py`, 관련 pytest PASS.
- [ ] **Step 5: 커밋** — `feat(previs_v2v): preflight·stage_bridge·스킬 문서 연결`.

### Task 9: 통합 검증과 수동 스모크

**Files:**
- Modify: `docs/superpowers/specs/2026-12-04-previs-v2v-camera-lock-design.md`(§10 구현 결과 기록), `video-preproduction-skills/docs/design/35-previs-v2v-camera-lock-contract.md`(상태를 `active`로, 변경 이력 한 줄)

- [ ] **Step 1: 전체 빠른 게이트** — 루트에서 `python3 qa/run_gates.py --tier quick`(또는 레포 관행 명령)을 실행해 모두 통과. 기준선 대비 신규 실패 0.
- [ ] **Step 2: 수동 스모크(크레딧 사용, 사용자 승인 후 1컷)** — 마네킹 리그로 5초 `walk` 컷 플레이트를 `pipeline.py --stage plate`로 만들고, `--stage v2v --max-credits 100`으로 제출, `--stage qa`로 비교 이미지 생성, 사람이 비교 이미지를 열어 판정 후 `--stage handoff`. 매니페스트가 `validate_manifest`를 통과해야 한다. 이 단계는 자동 테스트가 아니며 결과(크레딧·시간·판정)를 설계 기록 §10에 기록한다.
- [ ] **Step 3: 문서 갱신·커밋** — DES-35 상태를 `active`로 바꾸고 §13 미결 항목(임계값 재측정)에 스모크 결과를 반영. 커밋 `docs: DES-35 활성화와 구현 결과 기록`.

---

## Self-Review

- **스펙 커버리지:** §1 활성화 → T1·T8, §2 PV01–PV02 → T1, PV03 → T6(렌더 입력은 명세만 받는다), PV04·R2 → T6, PV05·R4 → T6(마네킹 방향 표지)·T8(프롬프트 문장), PV06·R5 → T8(문서), PV07 → T3·T7, PV08 → T5(동의 대리 금지·상한), PV09 → T3·T7, §3 `previs_ref` → T1, §4 R1–R8 → T6·T8, §5 PV0–PV5 → T7(Colab 원격 렌더는 DES-35 §13 결정 3에 따라 선택 사항이라 제외, 명확한 거절), §6 QA → T4·T7, §7 운영 → T5, §10 매니페스트 → T3, §11 변경 대상 → T1·T2·T3–T8. 갭: §11의 "`CAM-nn` 명세 저장 위치"는 문서(T8)로만 다룬다(코드 불필요).
- **스텝 스캔:** 구현 본문 없이 시그니처·코드·임계값·실측 문자열을 명시했다. "TBD" 없음.
- **타입 일관성:** `Runners`(T7)는 T5 `runner`, T6 `runner`와 같은 `Callable[[list[str]], tuple[int,str,str]]`를 묶는다. 매니페스트 키 이름은 DES-35 §10과 T3·T7이 같은 문자열을 쓴다. `NON_PACKET_MODES`는 T2에서 정의, 다른 곳에서 쓰지 않는다.
- **Review Focus:** 5개 모두 소유 태스크 테스트에 연결됨(1→T1, 2→T2, 3→T5, 4→T4, 5→T3).
- **비율:** 스펙 약 200줄 대비 계획 약 150줄, 코드 본문 없음.
