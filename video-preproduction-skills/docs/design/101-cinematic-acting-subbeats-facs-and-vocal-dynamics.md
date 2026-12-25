# DES-101 — 고밀도 시네마틱 연기 컴파일: 컷 내부 서브비트 감정 궤적 · FACS AU 이중 표기 · 리스너 침묵 리액션 · 보컬 다이내믹스

- **문서 ID:** `DES-101` · **버전:** `r1` · **작성일:** 2026-12-25
- 상태: `active`
- **상위/연계 계약:** [DES-14](14-nonverbal-visual-storytelling-contract.md) · [DES-47](47-provider-doc-sync-and-model-prompt-compiler.md) · [DES-62](62-shortform-planning-structure-and-delivery-gaps.md) · [DES-68](68-sonic-dramaturgy-and-listening-qa-contract.md) · [DES-92](92-emotion-action-weave-and-expression-anchor-contract.md) · [DES-98](98-newtake-mediakit-craft-and-control-enhancements.md) · [DES-100](100-frame-driven-rough-preprod-mode.md)
- **적용 부서:** `performance-director`, `sound-designer`, `production-director`, `production-supervisor`

---

## 1. 목적 및 배경

AI 영상 모델(Seedance 2.0/2.6, Kling 3.0/4.0, Veo 3.1, Wan 2.7/3.0 등)은 추상적 감정 형용사("화난 표정", "슬프게 말한다")만 주면 과장된 무대 연기(오버액팅), 처음부터 끝까지 일정한 고함, 불필요한 카메라 환형 회전(orbit), 오프스크린 화자의 대사를 침묵하는 인물의 입에 립싱크하는 결함을 빈번히 일으킨다.

반면 실전 최상급 시네마틱 프롬프트(예: 20~30초 멀티샷 네이티브 대사 드라마)는 다음 4가지 구조적 밀도로 "AI 티가 사라진 영화 연기"를 끌어낸다:
1. **긴 컷 내부의 2~5초 서브비트 감정 변곡 (`acting_sub_beats`)** — 단일 컷 안에서도 감정이 단계적으로 붕괴·전환되는 초 단위 궤적.
2. **자연어 근육 묘사 + Ekman FACS AU 코드 이중 표기 (`facs_acting`)** — `emotion-facs-map.csv`의 미세 표정과 `AU4`/`AU7`/`AU9`/`AU20`/`AU25`/`AU26` 코드를 결합해 근육 단위로 정확히 제어(내부 ID `EMO-nn`은 프롬프트에 노출하지 않아 `L8`/`IX17` 안전).
3. **오프스크린 L-Cut 대사 중 침묵하는 리스너 3단계 리액션 (`listener_reaction`)** — 화면 밖 화자의 음성이 흐르는 동안 화면 안 청자의 침묵·침 삼킴·동공 반사광·시선 회피를 단계별로 고정하고 오립싱크를 차단.
4. **보컬 다이내믹스·비언어 호흡·과장 억제 가드 (`vocal_dynamics` · `acting_restraints`)** — 단어별 강세, 문장 사이 짧은 흡기, 컷 끝 홀드(`tail_hold_s`), 과장·조기 눈물·환형 카메라·미용 보정 금지 규칙을 모델별 부정어 문법(`separate_field`/`positive_rewrite`/tail control)에 맞춰 자동 배선.

동시에 모델마다 최대 생성 길이(8~10초 단클립 vs 15~30초 멀티샷 롱클립)와 글자수 한도(Runway 1,000자 vs Seedance/Kling 5,000~25,000자)가 다르므로, **동일한 모델 중립 연기 IR을 모델 길이·글자수 제약에 맞춰 자동 어댑테이션(단클립 자동 분할 계획 `split_plan` + 컴팩트 모드)**한다.

---

## 2. 아키텍처 및 데이터 스키마 (`cp2/cinematic_acting.py`)

모든 필드는 **선택(opt-in)**이며, 사이드카에 해당 키가 없으면 기존 컴파일 출력은 1바이트도 변하지 않는다.

### 2.1 `acting_sub_beats` (컷 내부 2~5초 서브비트 감정 궤적)
사이드카 최상위 `acting_sub_beats` 또는 `shots[].acting_sub_beats`:
```json
[
  {
    "t": [3.7, 6.5],
    "phase": "anger_counterattack",
    "emotion_id": "EMO-04",
    "physical_action": "몸을 앞으로 기울이고 턱을 내민다",
    "facial_muscle": "눈썹을 강하게 내리고 콧등을 찡그리며 윗입술을 들어 치아를 드러낸다",
    "facs_au": ["AU4", "AU5", "AU9", "AU10", "AU20"],
    "gaze": "상대 눈을 직시",
    "vocal_dynamics": {"pace": "fast", "volume": "sharp_high", "emphasis": ["my life"], "breath": "이 사이로 밀어내는 첫 문장"},
    "hold_restrain": "아직 울지 않는다"
  }
]
```
- `emotion_id`가 주어지면 `emotion-facs-map.csv`에서 근육 묘사·시선·호흡·금지사항을 자동 보강하되, `EMO-nn` ID 문자열 자체는 프롬프트에 절대 출력하지 않는다(`IX17`/`L8` 준수).
- `facs_au`는 `AU1`–`AU27` 코드 목록 또는 `"AU4+AU7+AU23"` 문자열을 모두 허용한다.
- **모델 길이별 자동 어댑테이션 (`plan_model_splits`):**
  - `sub_beats`의 총 구간이 모델의 `max_duration_s`(예: Veo 8초, Kling 10초)를 초과하면, `compile_for_model()`이 `provider_params["acting_split_plan"]`에 `<= max_duration_s` 단위의 연속 분할 클립 계획(`start_source="prev_tail"`, `carry_au`, `carry_state`, 해당 구간 서브비트 목록)을 자동 산출하고 경고에 알린다.
  - 현재 클립의 `[t0, t1]` 창에 해당하는 서브비트만 로컬 타임라인으로 렌더링하며, `runway` 등 초단문 방언(`max_prompt_chars <= 1200`)에서는 AU 부가 주석을 자동 축약한다.

### 2.2 `facs_acting` (FACS 이중 표기 단독/보조 제어)
```json
{
  "emotion_id": "EMO-04",
  "au_codes": ["AU4", "AU7", "AU23"],
  "end_au_codes": ["AU25", "AU26"],
  "include_au_codes": true,
  "suppress_overacting": true
}
```
- `emotion-facs-map.csv`의 `facial_microaction_ko`/`en`, `gaze_rule`, `breath_rule`, `physiology_rule`, `negative_constraints`를 자동 로드한다.
- `au_codes` → `end_au_codes`가 함께 주어지면 시작 근육 상태와 컷 말미 전환 근육 상태(예: `AU4 눈썹 하압·AU7 눈꺼풀 조임·AU23 입술 조임 → 말미 AU25 입술 벌어짐·AU26 턱 벌림`)를 자연어+AU 코드 이중 표기로 컴파일한다.

### 2.3 `listener_reaction` (오프스크린 L-Cut 리스너 침묵 연기 3단계)
```json
{
  "listener": "남자",
  "offscreen_speaker": "여자",
  "offscreen_direction": "right",
  "silent_constraint": "전 구간 무발화, 입을 움직여 대사를 따라하지 않는다, 울지 않는다",
  "stages": [
    {"t": [23.0, 25.0], "state": "방어", "detail": "입을 살짝 벌려 반박하려다 멈춤, 미간 긴장 유지"},
    {"t": [25.0, 27.0], "state": "동요", "detail": "아래 눈꺼풀 긴장, 눈 표면 습기 반사광, 억제된 침 삼킴"},
    {"t": [27.0, 29.0], "state": "시선회피", "detail": "처음으로 우상단으로 시선 회피, 턱 살짝 들고 코로 천천히 호기"}
  ]
}
```
- 화면 밖 음성의 방향(`offscreen_direction`)과 화면 안 청자의 **무발화·오립싱크 금지 잠금**, 그리고 초 단위 2~4단계 침묵 반응 궤적을 `B5` 타임라인과 `B6` 오디오 블록에 동시에 반영한다.

### 2.4 `vocal_dynamics` & `acting_restraints` (보컬 다이내믹스 & 과장 억제 가드)
- **`vocal_dynamics`** (`audio_path in ("native", "hybrid")`일 때 `B6`에 주입):
  - `arc`: 감정 보컬 궤적(예: `"분노 반격 → 희생 자증 → 꿈 추궁 → 목소리 균열 → 눈물 고백; 전 구간 같은 강도로 소리 지르지 않는다"`)
  - `word_emphasis`: `[{"phrase": "my life", "style": "강세"}, {"phrase": "What about me", "style": "더 작고 느리게, 직전 짧은 흡기"}]`
  - `nonverbal_audio`: `["실제 환기 호흡", "침 삼킴", "비강 떨림", "울먹임 — 과도한 노이즈 제거 금지"]`
  - `tail_hold_s`: 말미 정지 홀드 초(예: `0.3` → `"마지막 표정 0.3초 유지 후 페이드 없이 하드컷"`)
- **`acting_restraints`** (`B7`에 주입 → 모델별 `separate_field`/`positive_rewrite`/inline 자동 변환):
  - 프리셋 `"intimate_drama"` | `"restrained_grief"` | `"quiet_tension"` + 개별 플래그/문자열:
    - `no_stage_overacting`, `no_constant_screaming`, `no_orbit_camera`, `no_early_tears`, `no_celebrity_likeness`, `no_beauty_smoothing`, `no_mouth_lip_glitches`

---

## 3. 파이프라인 배선

1. **`video-preproduction-skills/scripts/cp2/cinematic_acting.py` (신규):**
   - `load_facs_map()`, `format_au_list()`, `compile_acting_blocks(side, *, is_ko, dialect, max_duration_s, max_prompt_chars)` → `{"b2_clause", "b5_clause", "b6_clause", "b7_negatives", "split_plan", "warnings", "active"}`
   - `plan_model_splits(sub_beats, max_duration_s)` — 5~10초 단클립 모델용 자동 분할 계획 생성기
   - `validate(side)` — 시간 증가·범위·FACS 코드 형식 검증
2. **`video-preproduction-skills/scripts/cp2/prompt_compile.py`:**
   - `compile_prompt()` 및 `compile_for_model()`에서 `cinematic_acting.compile_acting_blocks()` 호출:
     - `b2_clause` → `b2_protected_parts`
     - `b5_clause` → `b5_text` (서브비트 타임라인·리스너 침묵 3단계)
     - `b6_clause` → `b6_raw` (네이티브/하이브리드 오디오 시 보컬 궤적·강세·호흡)
     - `b7_negatives` → `b7_raw` (모델별 `separate_field`/`positive_rewrite`/tail 제어로 자동 변환!)
     - `provider_params["cinematic_acting_applied"] = True` 및 초과 시 `provider_params["acting_split_plan"]` 기록
3. **`video-preproduction-skills/scripts/scene_prompt_compile.py` & `scene_production_emit.py`:**
   - `scene-direction.json`의 `cuts`/`gens`에 적힌 `acting_sub_beats`, `facs_acting`, `listener_reaction`, `vocal_dynamics`, `acting_restraints`를 `clip` → `build_sidecar()` 및 `[ACTING & VOCAL]` 렌더링 블록으로 보존·전달.
4. **스킬 문서:**
   - `video-preproduction-skills/performance-director/SKILL.md`: DES-101 4대 연기 밀도 제어 지침 추가.
   - `video-production-skills/production-supervisor/SKILL.md`: 프로덕션 2단계(`frame_refinement_note`) 시 필요 시 `acting_sub_beats`·`facs_acting`·`listener_reaction`·`vocal_dynamics` 활용 안내.

---

## 4. 하위 호환 및 검증 기준

- 신규 키가 없는 기존 모든 사이드카·VPR·프로젝트는 출력 100% 불변.
- 신규 린트 코드를 추가하지 않으므로 `lint-code-registry.csv` 충돌 없음.
- 프롬프트 출력 문자열에 `EMO-nn`/`S01-C01`/`D001` 등 `INTERNAL_ID`(`L8`)가 절대 포함되지 않음.
- 단위/통합 테스트(`tests/test_des101_cinematic_acting.py`):
  1. `standard` 무변경 회귀 검증.
  2. `acting_sub_beats` 30초 롱클립(Seedance) 전체 타임라인 vs 8초 단클립(Veo) `acting_split_plan` 자동 분할 + `positive_rewrite` 변환 검증.
  3. `facs_acting` `emotion-facs-map.csv` 연동(`EMO-04` → 자연어 + `AU4`..`AU26`, `EMO-04` 미노출 `INTERNAL_ID` 통과) 검증.
  4. `listener_reaction` 3단계 오프스크린 무발화 잠금 검증.
  5. `vocal_dynamics` + `acting_restraints`가 `separate_field`(Kling), `positive_rewrite`(Veo), inline(Seedance)에 각 모델 문법대로 정확히 컴파일됨을 검증.
  6. `scene_production_emit.build_sidecar()` 보존 및 `Runway` 1,000자 컴팩트 모드 검증.

## 승인 기록

| 날짜 | 전이 | 승인자 | 근거 | 비고 |
|---|---|---|---|---|
| 2026-12-25 | (신규) → `draft` | user | 사용자 지시: 30초 멀티샷 시네마틱 연기 프롬프트 패턴(서브비트·FACS AU·리스너 리액션·보컬 다이내믹스) 반영 승인("응") | 4대 연기 밀도 + 모델 길이별 자동 어댑테이션 설계 초안 |
| 2026-12-25 | `draft` → `review` | agent(agy) | W1–W5 구현 및 pytest 50건 통과, `design_doc_status_check`·`lint_code_registry`·`check_md_links` 0 error | 자체 검증 |
| 2026-12-25 | `review` → `approved` | user | 사용자 지시("응"): 설계·구현·테스트·반영 일괄 승인 | 작업지시서 `docs/plans/2026-12-25-des101-cinematic-acting-work-order.md` |
| 2026-12-25 | `approved` → `active` | agent(agy) | 구현 커밋 `aa047b1` 및 pytest 50건 통과 확인 | 정본 활성 |
