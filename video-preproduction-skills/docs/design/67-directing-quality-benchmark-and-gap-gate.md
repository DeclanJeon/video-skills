# DES-67 — 연출 품질 벤치마크·격차 진단·회귀 게이트 (Quality Gap & Regression Gate)

- **문서 ID:** `DES-67` · **버전:** `draft-r5` · **작성일:** 2026-12-16
- 상태: `draft`
- **상위/연계 계약:** [DES-65](65-awarded-corpus-frame-reverse-analysis.md)(프레임 역분석·격차 데이터) · [DES-66](66-script-to-directing-compiler.md)(대본→연출 컴파일러·GDP) · [DES-31](31-narrative-drama-rhythm-contract.md)(리듬) · [DES-58](58-direction-matching-layer.md)(연출 매칭) · [DES-61](61-direction-realization-loop.md)(관찰자·실현 루프) · [DES-36](36-preproduction-completeness-contract.md)(프리 완결 게이트) · [DES-64](64-animatic-review-gate-contract.md)(ANIM/QA-A) · [DES-03](03-artifact-index.md)(아티팩트·인덱스)
- **적용 부서:** `production-qa`(게이트 소유), `production-director`, `cinematographer`, `lighting-director`, `performance-director`, `film-editor`, `sound-designer`, `video-prompt-engineer`, `storyboard-artist`, `assistant-director`, `production-designer`, `costume-designer`

## 1. 문제

- `direction_observe.py`와 `measure_cut_rhythm.py`는 측정값을 내지만 **"수상작 수준과 비교해 어디가 얼마나 다른가"** 를 판정하지 않는다.
- `heiress-in-uniform` EP02–07(6편)은 측정 가능한 데이터가 있으나, 수상작 20편(총 7,438.082초, 1280×540~1920×804, aspect 1.778~2.388 — 16:9 10편 + 2.327~2.388:1 10편, 203.4~432.8초=3.4~7.2분)과 같은 파이프라인으로 비교한 격차 보고서·회귀 기준이 없다. **6편 median** 기준으로 자사는 `frac_lt_1s` 0.0345(수상작 0.2085), `static_ratio` 0.1185(수상작 0.3315), `cu_only_share` 0.609(수상작 0.270), 정본 `cu_share`(=ECU/CU+MCU) 0.841(수상작 0.447), `onset_rate_per_min` 184.4(수상작 49.1, 약 3.8배), `mean_warmth` +0.115(수상작 +0.049), `ws_insert_share` 0.091(수상작 0.400)로 분포 밖이다. 반면 ASL(2.70 vs 2.88s), `<2.5s`(0.500 vs 0.608), cuts/min(22.24 vs 20.86), `silence_ratio`(0.046 vs 0.059), `mean_db`(-26.1 vs -26.7dB), `dynamic_range_db`(29.8 vs 29.4)는 대역 안이다. **GAP-REPORT 기준 밴드 밖 전체 목록**은 `median_shot_s`, `frac_lt_1s`, `frac_gt_8s`, `cu_only_share`, `cu_share`, `mcu_share`, `ws_insert_share`, `mean_sat`, `mean_warmth`, `mean_colorfulness`, `mean_motion_diff`, `p90_motion_diff`, `static_ratio`, `onset_rate_per_min`, `tempo_bpm_estimate`다. 이 중 **음향 과밀은 `onset_rate_per_min`(184.4 vs 49.1, 약 3.8배)**이며, `tempo_bpm_estimate`(187.5 vs 234.4)는 과밀이 아니라 **저tempo 이탈**로 구분한다.
- EP02 한 편만 보면 ASL 3.61s·`<2.5s` 31.8%·`<1s` 0%·`static_ratio` 0.219·`mean_db` -22.1dB로 6편 median과 다른 개별 사례다. 리포트·결론은 항상 6편 median(`analysis/GAP-REPORT.md`·`corpus-profile.json`)을 인용한다.
- 연출 계획(`DIRECTING_PLAN.json`)이나 완성 영상이 프로파일 대역(profile bands)을 벗어났을 때 QA4/포스트에서 이를 잡는 게이트 코드가 없다.
- 부서별 SKILL에 "무엇을 판단해야 하는가"가 흩어져 있어, 새 세션/신규 장르에서 같은 실수가 반복된다. (예: 수상작은 장면별 단일 색온도·실용광 키·정지 클로즈업 미세표정·접촉 인서트·리빌 전 침묵을 반복하지만, 우리 규칙 어디에도 "판단 질문"으로 고정돼 있지 않다.)

## 2. 결정

### 2.1 격차 진단기 `quality_gap.py`

위치: `scripts/quality_gap.py` (루트 공용). 외부 호출 없음. 입력: `reverse-analysis-v1` JSON 1개 이상(영상/에피소드) 또는 `animatic-analysis-v1`(DES-67 §2.3.2 어댑터 출력), `genre-kb/profiles/<id>.yaml`, 선택 `waivers.json`.

```
python3 scripts/quality_gap.py check (--analysis ANALYSIS.json [--analysis ...] | --analysis-dir DIR [--label corpus|own])
                     --profile genre-kb/profiles/romance_fantasy.yaml
                     [--mode auto|final|animatic] [--waivers waivers.json]
                     [--as-of YYYY-MM-DD] [--project ROOT] [--fail-on warning]
                     [--out quality-gap.json] [--json]
python3 scripts/quality_gap.py report --analysis-dir analysis [--label own]
                      --profile genre-kb/profiles/romance_fantasy.yaml
                      [--out-json quality-gap-v1.json] --out-md GAP-REPORT.md
                      # 기본 --label own(own 6편만 집계). DES-65 corpus_compare에 프로파일 밴드와 DQP 판정을 붙인 형태
```

- **경로 규칙**: `--analysis-dir`은 재귀 탐색하며 `schema`가 `reverse-analysis-v1`/`animatic-analysis-v1`인 파일만 읽고, `--label`을 주면 JSON의 `label` 필드로 필터한다. 모든 디렉터리 로더는 `Path.resolve()` 기준 **중복 제거**로 심링크(`analysis/corpus/*`, `analysis/own/*`) 이중 계산을 막는다(corpus 20 + own 6 유지). 실제 증거처럼 평면 배치면 `--analysis-dir analysis`를 그대로 쓴다. 분리 디렉터리가 필요하면 DES-65 §2.3의 `mkdir -p analysis/corpus analysis/own && ln -sf ...` 또는 조사 폴더 `scripts/summarize_corpus.py`를 먼저 실행한다.
- **복수 입력 집계 규칙**: `own_value`는 단일 analysis면 해당 지표 값, `--analysis` 복수 또는 `--analysis-dir`의 복수 파일이면 각 analysis별 지표 값의 **median**(`statistics.median`)이다. `shot_count==0`/오디오 미측정/ASR 미측정인 analysis는 그 지표 median에서 제외하고, 유효 값이 0개면 unmeasured/optional_unmeasured다. `analysis_ids`는 필터 후 실제 읽은 고유 id 정렬 목록이다.
- **빈 입력(결정적)**: 디렉터리 부재·인자 오류는 exit 2. 읽을 JSON이 0개면 출력 JSON/MD를 생성하고 `analysis_ids:[]`, `analysis_mode`는 `--mode` 값(또는 auto→final), `assessment:"unmeasured"`, 모든 15개 지표는 `unmeasured`(선택 `wpm_over_video`는 `optional_unmeasured`, `cu_only_share` reference_only는 `own_value:null`·summary 제외), `summary` counts를 채운다(14 unmeasured + 1 optional_unmeasured). `findings`는 프로파일에 밴드가 있는 **비선택 14개 지표 각각에 `DQP-09`**(metric=각 지표, severity=warning, message에 "0 analysis — unmeasured")를 내고, MD·JSON 상단에 **"0 analysis — unmeasured, NOT pass"**를 명시한다. 종료 코드는 error가 없어 0이지만 통과를 뜻하지 않으며, `gate_strict=true`에서도 DQP-09는 warning이다.
- **`--mode auto` 정의(결정적)**: 입력 파일의 `schema`를 검사해 **모든 입력이 `animatic-analysis-v1`이면 `animatic`**, 그 외(`reverse-analysis-v1` 포함 또는 혼합)는 `final`로 판정한다. 혼합 시 `analysis_mode:"final"`로 기록하고 animatic 파일의 비측정 지표는 `unmeasured` 처리하며 `warnings`에 혼합 입력 1건을 남긴다. `--mode final|animatic` 명시는 auto 추론을 덮어쓴다.
- 각 지표에 대해 `own_median`(또는 단일 analysis 값) vs 프로파일 `[band_lo, band_hi]`를 비교한다: `within_band | below_band | above_band | unmeasured | optional_unmeasured`.
- 밴드 거리: `distance = 0` (within) 또는 `(band_lo - value)/band_width`(below) / `(value - band_hi)/band_width`(above). `band_width = band_hi - band_lo`; 0이면 `unmeasured`로 처리.
- 출력 스키마 **`quality-gap-v1`**(DES-65 `gap-report-v1`과 별개 이름으로 정본화):
  ```json
  {
    "schema": "quality-gap-v1", "profile_id": "romance_fantasy", "profile_sha256": "…",
    "analysis_ids": ["…"], "analysis_mode": "final", "assessment": "measured", "generated_at": "…",
    "metrics": {
      "<name>": {"family": "rhythm", "own_value": 0.0, "band": [0.0, 0.0], "status": "within_band",
                 "distance": 0.0, "metric_source": "rhythm.asl_s", "optional": false,
                 "reference_only": false, "reason": null}
    },
    "summary": {"below": 0, "above": 0, "within": 0, "unmeasured": 0, "optional_unmeasured": 0},
    "findings": [{"code": "DQP-01", "metric": "asl_s", "severity": "warning", "message": "…"}]
  }
  ```

- **`assessment`·`summary`·`reference_only` 정의**: `assessment`는 `measured | unmeasured`(빈 입력은 `unmeasured`, 그 외 `measured`). `summary`의 5개 카운트는 **고정 15지표만** 집계하고 `reference_only`는 제외한다. 비선택 지표가 프로파일에 밴드가 없으면 `status:"reference_only"`, `reference_only:true`로 기록하고 판정·findings·summary에서 제외한다. `cu_only_share`는 항상 `reference_only:true`(값이 있으면 `metrics`에 기록, summary/findings 제외). 선택 지표 `wpm_over_video`는 밴드가 없거나 ASR 미측정이면 `status:"optional_unmeasured"`, `optional:true`이고 DQP-09를 내지 않는다. **seed 프로파일은 `bands`에 `wpm_over_video`가 없으므로 DQP-08이 발생하지 않는다**(DQP-08 테스트는 `wpm_over_video` 밴드를 가진 합성 프로파일을 사용한다).
- **지표 파생표(고정, DES-66/65와 동일 이름)**

  | 지표 | 파생식(`reverse-analysis-v1`) | 비고 |
  |---|---|---|
  | `asl_s` | `rhythm.asl_s` | |
  | `frac_lt_2_5s` | `rhythm.frac_lt_2_5s` | |
  | `cuts_per_min` | `rhythm.cuts_per_min` | |
  | `hook_first_15s_shots` | `rhythm.hook_first_15s_shots` | |
  | `hook_first_15s_asl` | `rhythm.hook_first_15s_asl` | 고정 목록에 포함(DQP-07) |
  | `cu_share` | `(size_mix.get("ECU/CU",0) + size_mix.get("MCU",0)) / rhythm.shot_count` | DES-31 CU/MCU/ECU 하한과 동일 의미. `shot_count==0`이면 unmeasured. ECU/CU만 값은 `cu_only_share`(reference_only, 밴드 판정 제외). 0값 클래스 키 생략 허용(실측 26편 중 WS/EIS 3·ECU/CU 1·MS 1 생략) → 반드시 `.get(k,0)` |
  | `mean_luma` | `color.mean_luma` | |
  | `mean_sat` | `color.mean_sat` | |
  | `mean_warmth` | `color.mean_warmth` | |
  | `mean_motion_diff` | `motion.mean_diff` | |
  | `static_ratio` | `motion.static_ratio` | |
  | `silence_ratio` | `audio.silence_ratio` | `audio.measured=false`면 unmeasured |
  | `dynamic_range_db` | `audio.dynamic_range_db` | 동 |
  | `onset_rate_per_min` | `audio.onset_rate_per_min` | 동 |
  | `wpm_over_video` | `asr.wpm_over_video` | `asr.segments is null` 또는 키 없음 → `optional_unmeasured` |

- **고정 지표 목록(15개)**: 위 표의 15개(`reference_only`인 `cu_only_share`는 15개에 포함하지 않음). 프로파일에 밴드가 있는 지표만 밴드 판정하고 나머지는 `reference_only`로 metrics에 기록(판정·findings 제외). `size_mix` 0값 키 생략은 정상이며 파생식은 `.get(k,0)`을 쓴다. **선택 지표 목록 고정**: `["wpm_over_video"]`. 선택 지표가 ASR 미측정이거나 프로파일에 밴드가 없으면 `status:"optional_unmeasured"`, `optional:true`이고 **DQP-09를 내지 않는다**. 비선택 지표가 `unmeasured`이면 `DQP-09`다. `--mode animatic`에서는 §2.3.2 표의 `not_applicable_animatic` 지표를 `reason`으로 표시하고 DQP-09 대상에서 제외한다.
- **정직 규칙**: 수상작 코퍼스에는 비수상 대조군이 없다 → 결과는 "참고 대역과의 거리"이며 성공 예측·합격 증명이 아니다. `unmeasured` 지표는 통과로 계산하지 않고 findings에 남긴다(선택 지표 예외).

### 2.2 게이트 코드 `DQP-01..DQP-09`

| 코드 | 조건(waiver 적용 후) | 기본 심각도(`gate_strict=false`) | `gate_strict=true` |
|---|---|---|---|
| `DQP-01` | `asl_s`, `frac_lt_2_5s`, `cuts_per_min` 중 **waiver되지 않은** 지표 2개 이상이 밴드 밖 (hook 2종은 DQP-07 전담으로 제외) | warning | error |
| `DQP-02` | `cu_share`가 밴드 밖 (스케일 교대 문법 이탈) | warning | error |
| `DQP-03` | `silence_ratio`·`dynamic_range_db`·`onset_rate_per_min` 중 waiver되지 않은 지표 1개 이상이 밴드 밖 (사운드 다이내믹스/밀도) | warning | error |
| `DQP-04` | `mean_luma`/`mean_sat`/`mean_warmth`/`mean_motion_diff`/`static_ratio` 중 waiver되지 않은 지표 2개 이상 밴드 밖 | warning | error |
| `DQP-05` | 프로파일 파일이 없거나 스키마 위반 | error | error |
| `DQP-06` | waiver에 `id`/`metric`/`reason`/`approved_by`/`expires_at` 중 누락·빈 값, 만료(`expires_at < as-of`), 알 수 없는 `metric` | error | error |
| `DQP-07` | hook 지표(`hook_first_15s_shots`, `hook_first_15s_asl`)가 밴드 밖 | warning | error |
| `DQP-08` | `wpm_over_video`가 밴드 밖 (대사/내레이션 밀도) | warning | error |
| `DQP-09` | 프로파일에 밴드가 있는 **비선택** 지표가 `unmeasured`(ANIM `not_applicable` 제외) | warning | warning |

- **심각도 규칙은 위 표로 고정한다.** "error 후보" 같은 비결정 표현은 쓰지 않는다. 모든 finding은 `{code, metric, severity, message}`를 포함하고 `severity ∈ {warning,error}`다.
- **중복 보고 금지**: 지표별 finding 코드는 유일하다. hook 지표(`hook_first_15s_shots`, `hook_first_15s_asl`)는 **DQP-07 전담**이며 DQP-01 카운트에서 제외한다. `onset_rate_per_min`은 DQP-03 소관이며 다른 코드에서 중복 보고하지 않는다. waiver가 적용된 지표는 해당 조건에서 제외되고, DQP-01은 남은 미waiver 지표가 2개 이상일 때만, DQP-03은 남은 미waiver 지표가 1개 이상일 때만 발생한다. **DQP-08은 프로파일에 `wpm_over_video` 밴드가 있을 때만** 평가하며, 밴드가 없으면(seed 프로파일) `optional_unmeasured`로 두고 발생하지 않는다.
- 종료 코드: 0 = error 없음, 2 = error 있음(또는 `--fail-on warning` 지정 시 warning이 1개 이상 있으면 2). `--fail-on warning`은 CI/테스트용 옵션으로 기본은 꺼져 있다.
- **waiver 스키마(`waivers.json`)**: `[{id, metric, reason, approved_by, expires_at}]` (JSON 배열). `expires_at`은 ISO 날짜 `YYYY-MM-DD`, 기준일은 `--as-of`(미지정 시 `generated_at`의 날짜). waiver는 `metric`이 정확히 같은 지표에만 적용되어 그 지표를 밴드 이탈 조건에서 제외한다. `DQP-01`/`DQP-04` 같은 다지표 조건은 waiver 적용 후 남은 미waiver 지표 수로 재평가하며, 2개 미만이면 발생하지 않는다. 만료·형식 오류·미등록 metric waiver는 무효이며 `DQP-06` error다.
- **`gate_strict` 원장 스키마**: 프로젝트 루트 `ledger.json`의 **최상위 선택 키** `"gate_strict": false` (boolean, 기본값 `false`). `cp2/ledger.py`는 저장 시 `schema_version`/`artifacts` 외 최상위 키를 보존한다(수정 불필요; 회귀 테스트만). 판정 주체: `production-qa`가 QA4에서 `quality_gap.py check` findings를 검토해 `QAR-4`에 승격 권고를 남기고, `production-director`가 원장에 `gate_strict: true`를 기록한다. `quality_gap.py`·`stage_bridge.py`·`stage_gate.py`는 이 값을 읽기만 한다. `quality_gap.py check`는 `--project ROOT`가 주어지면 `ROOT/ledger.json` 최상위 `gate_strict`를 읽고, `--project`가 없거나 키가 없으면 `false`로 동작한다. `stage_gate.LedgerView`는 `gate_strict: bool` 필드를 추가해 raw JSON 재읽기 없이 읽는다. 키가 없는 기존 프로젝트는 `false`로 동작한다(`ledger-schema.md`에 문서화).
- **DES-61과의 관계**: `DQP-*`는 DES-61의 `dir_*`(실현 관찰 vs 기대 비교)와 별개로 **코퍼스/프로파일 대역 비교**다. DES-61 원칙 2("보정 전(D6 전)에는 모든 기계 불일치가 warning이며 reject하지 않는다")와 `direction_compare.py`의 `no reject` 불변식은 그대로 유지한다. DQP도 보정 전 기본 warning이며, `gate_strict: true` 프로젝트에서만 error로 승격한다. 승격 근거(D6 보정·waiver·사용자 승인)는 DES-61 L5/D6 절차를 따르고, `direction_compare.py`는 수정하지 않는다.

### 2.3 QA 단계 통합

#### 2.3.1 P1/P3 (연출 계획)

`python3 video-preproduction-skills/scripts/directing_compiler.py check --plan 02_bible/DIRECTING_PLAN.json --json` 통과(`DC-*`), 보드 작성 전 `python3 video-preproduction-skills/scripts/plan_check.py --project ROOT --plan 02_bible/DIRECTING_PLAN.json`로 원장 `DPLAN@v1` 등록·`sha256`·헤더 핀·`cuts_target`·보드 `beats`(버전 무관 `Bnn` 매칭)·런타임을 교차 검증한다(DES-66 §2.5; exit 0/1/2). `DPLAN` 아티팩트 ID/경로/단계는 DES-03에 등록한다.

#### 2.3.2 ANIM/QA-A (가편집본)

기존 `animatic_review.py`의 4축(`story_flow`/`rhythm`/`emotion_fit`/`legibility`)은 유지하고, `animatic_review.py export-analysis --project ROOT --version N --out 06_animatic/vNN/animatic-analysis.json`이 `animatic-analysis-v1`을 생성한다. `quality_gap.py check --mode animatic`의 리듬 예측 결과는 `review-sheet.json`/QAR-A 참고용 `reference`로 첨부하되, DES-64 §4.2 원칙대로 컷 판정을 자동 `pass`로 채우지 않는다. ANIM→quality_gap 지표 계산 규칙은 아래 표로 고정한다.

| 지표 | ANIM 계산 | 처리 |
|---|---|---|
| `asl_s`, `frac_lt_2_5s`, `cuts_per_min`, `hook_first_15s_shots`, `hook_first_15s_asl` | `build.json.cuts[]`의 `t_start_s`/`t_end_s`에서 동일 공식으로 계산(훅=시작<15초 컷) | measured, 밴드 판정 |
| `cu_share` | 보드/가편집본에 신뢰할 샷 크기 프록시 없음 | `unmeasured` + `reason:"not_applicable_animatic"` (DQP-09 제외) |
| `mean_luma`, `mean_sat`, `mean_warmth`, `mean_motion_diff`, `static_ratio` | 패널 정지 이미지 기반 가편집본이라 최종 영상 색·모션 통계가 아님 | `not_applicable_animatic` |
| `silence_ratio`, `dynamic_range_db`, `onset_rate_per_min` | 가편집본은 무음(`audio_mode:"silent"`) | `not_applicable_animatic` |
| `wpm_over_video` | ASR 없음 | `optional_unmeasured` |

- **`animatic-analysis-v1` 스키마(전체 필드 고정)**: `{schema:"animatic-analysis-v1", analysis_mode:"animatic", source_build, rhythm:{shot_count, asl_s, median_s, p10_s, p90_s, max_s, frac_lt_1s, frac_lt_2_5s, frac_lt_4s, frac_gt_8s, cuts_per_min, hook_first_15s_shots, hook_first_15s_asl}, cuts:[{cut,t_start_s,t_end_s}], available_metrics:[…5개…], unmeasured_reason:{<metric>:"not_applicable_animatic"}}`. export는 `build.json.cuts[]`의 `t_start_s`/`t_end_s`에서 `rhythm` 13개 필드를 모두 채운다. `available_metrics`는 정확히 `["asl_s","frac_lt_2_5s","cuts_per_min","hook_first_15s_shots","hook_first_15s_asl"]` 5개다. `unmeasured_reason`은 `not_applicable_animatic` 9개(`cu_share`, `mean_luma`, `mean_sat`, `mean_warmth`, `mean_motion_diff`, `static_ratio`, `silence_ratio`, `dynamic_range_db`, `onset_rate_per_min`)에 각각 설정하고, 비선택 14개 = measured 5 + `not_applicable_animatic` 9이며 `wpm_over_video`는 `optional_unmeasured`다. `pack`의 quality_gap 리듬 예측 첨부는 advisory이며 프로파일/quality_gap 미존재 시 경고 없이 skip한다.

#### 2.3.3 QA4/포스트

최종 MP4 또는 렌더 프록시에 `reverse_analyze.py` + `quality_gap.py check`를 실행해 `quality-gap.json`(`quality-gap-v1`)을 남긴다. `production-qa`는 `DQP-*` findings를 QA5 리포트에 복사하고 waiver를 확인한다. `production-qa`는 QA4에서 `gate_strict` 승격을 권고할 수 있고, 감독이 원장에 기록한다.

#### 2.3.4 stage_bridge

`P3`, `ANIM`, `QA4` 단계 스펙에 `directing_compiler.py check` / `quality_gap.py check` 안내 명령을 **문서 포인터 + 별도 필드 `strict_gate_commands`**로 추가한다(`mandatory_commands`에 넣지 않는다; DES-64 §6의 `ANIM` `mandatory_commands = verify --json` 불변). **기존 `conditional_commands`(P0 `video_contact_sheet.py`, ANIM `animatic_review.py build/pack`)는 advisory emit으로 그대로 유지하고 자동 실행하지 않는다.** `advance()`는 `ledger.json.gate_strict`를 읽어 `gate_strict == true`일 때만 `strict_gate_commands`를 실행하며, 해당 명령 실패(exit 2 포함)는 `all_passed:false`·`advanced:false`로 단계 완료를 막는다. `gate_strict`가 `false`이거나 키가 없으면 `strict_gate_commands`는 실행하지 않고 payload/결과에 `skipped`(reason `gate_strict=false`)로만 표시한다. **산출물 부재 규칙(fail-closed)**: `gate_strict=true`이면 각 단계가 소유한 필수 산출물이 없을 때 `skipped`가 아니라 **차단**한다 — P2(`stage_gate`)는 `DPLAN` 부재 시 차단하고, P3(`DPLAN`)·ANIM(`06_animatic/<v>/animatic-analysis.json`, 프로젝트 프로파일)·QA4(`DPLAN`, `GAP_ANALYSIS_DIR`)의 `strict_gate_commands`는 플레이스홀더가 해소되지 않으면 `status:"failed"`, `reason:"artifact absent: …"`, `missing:[…]`로 기록해 `all_passed:false`·`advanced:false`로 단계 완료를 막는다. 예외는 P1뿐이다: `DPLAN`은 P2 소유 산출물이므로 P1에서는 부재 시 `skipped(artifact absent, owned by P2)`로 남긴다. `gate_strict=false`/키 없음이면 기존 프로젝트 보호를 위해 모든 strict 명령이 `skipped(gate_strict=false)`다. 기존 프로젝트·`qa/test_stage_bridge.py` 회귀를 깨지 않는다.
   - `stage_gate.py`의 `LedgerView`는 `ledger.json.gate_strict`(기본 false, bool)를 필드로 읽어 `DPLAN`/`quality-gap` 필수 여부를 판정하고, 키가 없으면 기존 동작을 유지한다. `cp2/ledger.py`는 수정하지 않는다(기존 `_save`가 최상위 키 보존).

### 2.4 부서별 연출 판단 체크리스트 (13개 부서 공통 계약)

각 부서 `SKILL.md`에 아래 표의 해당 행을 1문단 + 체크리스트로 반영한다(편집 배치는 DES-66 B6 단일 소유, 13종 전수). 각 항목은 "판단 질문 → 참조 도구/문서" 형태를 유지한다.

| 부서 | 대본·장르에서 반드시 판단할 것 | 참조 |
|---|---|---|
| production-director | 프로파일 선택, 비트 추출, 판단 질문(`qa_questions`) 답변, `DPLAN` 핀, `gate_strict` 기록 | DES-66 §2.1·2.2, `directing_compiler.py`, `plan_check.py` |
| story-writer | 훅 이미지(0–3초), 비트 기능(hook/escalation/turn/reveal/button), 리빌 위치 70–85%(창작 가설 seed, 코퍼스 미측정), 버튼 | DES-66, DES-17, `story-writer/references/hook-ending-matrix.csv` |
| cinematographer | 샷 크기 교대(CU/MCU ↔ WS/insert), 카메라 어휘 선택(P-14: 미검증 이동은 `I`), 180도 축 유지, 오버/인서트 타이밍, 눈·입·손 ECU 인서트 | `references/camera-move-catalog.yaml`, DES-31, DES-58, DES-66 `beats` |
| lighting-director | 장면별 단일 동기 광원·색온도, 키/필 비, 감정 전환 시 광원 변화, 저조도 명도 밴드, 장소별 색 분리 | `lighting-director/references/light-color-matrix.csv`, DES-66 color_light |
| performance-director | 정지 클로즈업 미세표정 유지 시간, 시선 축, 접촉 전 긴장, 대사 뒤 반응 컷, 이중 리듬(롱홀드+단샷) 연기 강도 | `performance-director/references/emotion-direction-matrix.csv`, DES-57 |
| film-editor | ASL·`<2.5s` 비율·훅 컷 수·전환 유형, 리빌 전 호흡, 최장 샷 위치, 이중 리듬, 엔딩 빠른 몽타주/타이틀 카드, 자막 타이밍·위치 QC | DES-31, DES-65 rhythm, `measure_cut_rhythm.py`, DES-66 `subtitle_notes` |
| sound-designer | 침묵 지점≥1, 리빌 전 0.5–1.5초 정적, 접촉 SFX, 음악 진입/이탈, `silence_ratio`·`dynamic_range_db`·`onset_rate_per_min` 수치(악기·음색 단정 금지) | `sound-designer/references/sound-emotion-matrix.csv`, DES-66 `sound_cues`, GAP-REPORT |
| storyboard-artist | 비트별 샷 크기·카메라·전환을 보드 컬럼(`emotion_id`,`sg_rule`,`sound_rule`,`light_color_rule`)과 `DPLAN@v1` 핀으로 고정 | DES-57/58, `index-template.csv`, DES-66 §2.5 |
| video-prompt-engineer | `prompt_hint` → 샷 프롬프트(광원·색온도·렌즈·움직임 1개), 금지 요소(텍스트/BGM/변속) | DES-28, DES-45, `prompt_lint.py` |
| costume-designer | 캐릭터별 의상 대비색 1쌍 고정, 장면 간 의상 연속성, 접촉 장면 소매/장갑 처리, 분장 연속성 | `costume-designer/references/makeup-continuity-matrix.csv`, DES-58, DES-66 color_light |
| production-designer | 장소별 실용광원 배치, 캐릭터 접근 공간(좁은 복도·창가·문간), 전경 깊이 요소 | DES-66, `production-designer/references/environment-extras-matrix.csv` |
| assistant-director | 비트별 목표 길이 합 = 포맷 길이, 군중/엑스트라 최소화, 촬영 순서 | DES-66 §2.2 step 2·4 |
| production-qa | `directing_compiler.py check`·`plan_check.py`·`quality_gap.py check` findings 처리, waiver 사유 확인, `gate_strict` 승격 권고, 리뷰 §11 자사 6편 median 기준선 정합 검증 | DES-67 §2.2·2.3·2.4, DES-61 |

- **자막/캡션 위임 경계**: 자막/캡션 세부 규격(하단 중앙 1–2행, 박스 없는 흰 sans, 한·영 병기, 가독성·타이밍)은 기존 `caption-direction` 및 `GDC-romance_concept.romance_fantasy.D05` 소관이며, 본 표의 film-editor/production-qa는 QC 참조만 한다. 리뷰 §10 반복 관측(자막/캡션 21/26편, 사운드 onset/dB/다이내믹스 다수, 엔딩 몽타주/타이틀 카드 다수, 이중 리듬)은 DES-66 GDP(`subtitle_notes`/`sound_cues`/`structure`/`beats.dual_rhythm`)와 위 체크리스트에 매핑했다.

### 2.5 회귀 기준선과 증거 보관

- **증거 소유·순서(단일)**: ① DES-65 B7이 측정·리뷰·`corpus-profile.json`·`gap-report-v1.json`·`GAP-REPORT.md`·`reviews-summary.md`(조사 폴더 `REVIEWS_SUMMARY.md`의 소문자 정본명)·연구 보고서 `docs/research/2026-12-16-higgsfield-awarded-corpus-reverse-analysis.md`를 생성한다. ② DES-67 B4가 그것을 소비해 `python3 scripts/quality_gap.py report --analysis-dir /home/declan/Documents/Media_Studio/50_기획-조사/2026-12-16-awarded-corpus-to-video-skills/analysis --label own --profile genre-kb/profiles/romance_fantasy.yaml --out-json docs/research/evidence/2026-12-16-awarded-corpus/quality-gap-v1.json --out-md docs/research/evidence/2026-12-16-awarded-corpus/GAP-REPORT.md`로 **`GAP-REPORT.md`를 갱신**한다. `report`의 `--label` 기본값은 `own`이며 own 6편만 집계·`analysis_ids`에 기록한다(26편 혼합 방지). **병합 규칙(기계적·멱등)**: `quality_gap.py report`는 `<!-- DES-67:DQP:BEGIN -->`와 `<!-- DES-67:DQP:END -->` 사이의 블록만 생성·교체하고 마커 밖 DES-65 섹션은 바이트 단위로 보존한다. 마커가 없으면 파일 끝에 1회 추가, 마커가 중복·불일치하거나 END가 BEGIN보다 앞서면 오류(exit 2, 파일 미변경). 연속 2회 실행 시 `generated_at` 제외 블록 해시가 동일해야 한다. **재생성 순서는 반드시 `corpus_compare` → `quality_gap report`이며, `corpus_compare.py`는 기존 DQP 마커 블록 1쌍을 보존해 재실행 시에도 DQP 블록이 소실되지 않는다(마커 불정상이면 exit 2, 파일 미변경).** 연구 보고서·리뷰를 다시 만들지 않는다. 연구 보고서는 DES-65 정본을 소비해 DQP 요약을 추가할 수 있다.
- **보존/삭제 규율(DES-65 §2.6 표 단일 정본과 동일)**: 보존 = `analysis/*.json`·`*.md`, `sheets/*.jpg`+`sheets/*.json` manifest(`reverse-sheet-manifest-v1`, 10+26, 영상당 1쌍), `reviews/*.md`, `logs/*`, 저장소 요약(`corpus-profile.json`, `gap-report-v1.json`, `quality-gap-v1.json`, `GAP-REPORT.md`, `reviews-summary.md`). 즉시 삭제 = WAV/PCM, 추출 원본 프레임 이미지, `va_*`/`sheet_*` temp(`finally`). "프레임 이미지는 삭제"는 **원본 추출 프레임**을 뜻하며 리뷰용 컨택트 시트 JPEG는 보존 대상이다. 검증: `find {study}/tmp -maxdepth 1 -type f` 결과 없음(`va_*`/`sheet_*` 잔여 없음).
- `tests/test_quality_gap.py`: 합성 분석 JSON·`animatic-analysis-v1`·`wpm_over_video` 밴드를 가진 합성 프로파일로 `DQP-01..09` 각각 검출(특히 `onset_rate_per_min` → DQP-03, hook 2종 → DQP-07 단독, DQP-08은 밴드 있는 합성 프로파일에서만·seed 프로파일에서는 미발생) + waiver(부분 waiver 재평가·만료) + `unmeasured`가 통과로 처리되지 않음 + `optional_unmeasured`가 DQP-09를 내지 않음 + `reference_only`(`cu_only_share`) summary 제외 + `--project ROOT`의 `ledger.json.gate_strict` false/키 없음→false/true 승격 + `--fail-on warning` + 빈 입력 결정적 `assessment:"unmeasured"`·DQP-09 14건 + `--mode auto`(all-animatic→animatic, 그 외→final) + resolved path dedupe(심링크 6편) + `report --label own`이 own 6편만 집계 + `GAP-REPORT` 마커 병합 멱등성·`corpus_compare` 재실행 시 마커 보존 검증.
- **증거 디렉터리 규약**: `docs/research/evidence/2026-12-16-awarded-corpus/`는 `docs/research/` 평면 보고서와 병존하는 하위 증거 디렉터리다. 연구 보고서는 `docs/research/_TEMPLATE-corpus-report.md`의 필수 칸(표본 n, 편향·한계, 재현 명령)을 채운다. 구 `reference_pattern.ai_awarded_short_common` 카드의 `analysis root: /home/declan/brain/...`는 기존 VLM 표본 분석 위치이고, 이번 증거는 작업 폴더(`50_기획-조사/2026-12-16-awarded-corpus-to-video-skills/analysis/`)의 프레임 스트림 JSON에서 재현한다(섞어 쓰지 않는다).

## 3. 파일별 변경 계획

| 배치 | 대상 파일 | 유형 | 내용 |
|---|---|---|---|
| B1 | 이 문서 `docs/design/67-directing-quality-benchmark-and-gap-gate.md` | 신규 | 설계 정본 |
| B2 | `scripts/quality_gap.py` | 신규 | `check`/`report`, `quality-gap-v1`(`assessment` 포함), `DQP-01..09`, waiver, `--mode animatic`, `--project`/`--fail-on warning`, resolved path dedupe, `report --label own` 기본·DQP 마커 병합 멱등 |
| B3 | `tests/test_quality_gap.py` | 신규 | 합성 픽스처로 DQP 코드(onset DQP-03, hook DQP-07 단독, DQP-08 밴드 합성 프로파일)·waiver·unmeasured/optional_unmeasured/reference_only·animatic·빈 입력·auto·dedupe·`--project` gate_strict·`report --label own`·GAP-REPORT 마커 병합 멱등·corpus_compare 마커 보존 검증 |
| B4 | `docs/research/evidence/2026-12-16-awarded-corpus/quality-gap-v1.json`, `GAP-REPORT.md` | 신규(갱신) | DES-65 B7 산출 소비 후 `quality_gap.py report --label own`로 GAP-REPORT DQP 마커 갱신(중복 생성 없음, DES-65 본문 보존) |
| B5 | (없음 — DES-66 B6으로 통합) | — | 부서 SKILL 13종 편집은 DES-66 B6 단일 배치(13종 전수). `production-qa/SKILL.md`는 DES-66 B6 체크리스트 → DES-67 B9 DQP 절차 순서로 단일 편집 |
| B6 | `scripts/stage_bridge.py`, `qa/test_stage_bridge.py` | 수정 | 기존 `conditional_commands`는 advisory 유지, P3/ANIM/QA4 전용 `strict_gate_commands` 추가, `gate_strict: true`일 때만 실행하며 P3/ANIM/QA4는 산출물 부재 시 fail-closed 차단(P1만 skip). `gate_strict=false`는 skip. false/키 없음·true 차단·ANIM `verify --json` 불변 회귀 테스트 |
| B7 | `video-preproduction-skills/production-ledger/references/ledger-schema.md`, `video-preproduction-skills/scripts/cp2/stage_gate.py` | 수정 | 최상위 `gate_strict` boolean(기본 false)·보존 문서화, `LedgerView.gate_strict` 읽기 및 기존 프로젝트 동작 불변. `cp2/ledger.py` 수정 불필요 |
| B8 | `video-preproduction-skills/scripts/animatic_review.py`, `video-preproduction-skills/tests/test_animatic_review.py` | 수정 | `export-analysis`(`animatic-analysis-v1`, rhythm 13필드·available_metrics 5·unmeasured_reason 9) + `pack`에서 quality_gap 리듬 예측 advisory 첨부(프로파일/quality_gap 미존재 시 skip, 자동 pass 금지) |
| B9 | `video-preproduction-skills/production-qa/SKILL.md` | 수정 | DES-66 B6 이후 DQP findings·waiver 처리·`gate_strict` 승격 권고 절차 추가(단일 편집 순서) |
| B10 | `video-preproduction-skills/docs/design/STATUS.md` | 수정(자동) | `python3 scripts/design_doc_status_check.py index` |

## 4. 수용 기준

1. `python3 scripts/quality_gap.py check --analysis <fixture> --profile genre-kb/profiles/romance_fantasy.yaml --json`이 `quality-gap-v1`(`assessment` 포함)을 출력하고, 밴드 밖 지표에 `below_band`/`above_band`, 누락 비선택 지표에 `DQP-09`, 선택 지표(`wpm_over_video`) 미측정/무밴드에 `optional_unmeasured`를 낸다(후자는 DQP-09 아님). 빈 입력은 출력 생성 후 exit 0이되 `assessment:"unmeasured"`·비선택 14개 DQP-09·MD/JSON "NOT pass" 명시, 디렉터리 부재는 exit 2. `--mode auto`는 전부 animatic일 때만 animatic, 그 외 final로 결정적 분류한다. `--analysis-dir analysis`는 resolved path dedupe로 own 6편(심링크 중복 없이)을 읽는다.
2. waiver가 없을 때 `DQP-01/02/03/04/07/08`가 조건에 맞게 발생한다(단위 테스트에서 각 코드 별도 검증; `onset_rate_per_min`은 `DQP-03`, hook 2종은 `DQP-07` 단독이며 `DQP-01`은 `asl_s`/`frac_lt_2_5s`/`cuts_per_min`만 카운트, `DQP-08`은 `wpm_over_video` 밴드를 가진 합성 프로파일로 검증하고 seed 프로파일에서는 미발생). waiver가 1개 지표를 덮으면 `DQP-01`/`DQP-03`/`DQP-04`는 남은 미waiver 지표 수·존재로 재평가되고 동일 지표가 다른 코드로 중복 보고되지 않는다.
3. 사유·지표·승인자·만료일 없는 waiver와 만료 waiver는 `DQP-06` error, 프로파일 부재/스키마 위반은 `DQP-05` error다. `--project ROOT`로 `ledger.json` 최상위 `gate_strict`를 읽어(미지정/키 없음은 false) `gate_strict=false`에서 DQP-01..04/07/08은 warning, `gate_strict=true`에서 error로 출력된다. `--fail-on warning`은 warning 존재 시 exit 2, 기본은 warning만 있으면 exit 0이다.
4. `python3 -m pytest tests/test_quality_gap.py video-preproduction-skills/tests/test_animatic_review.py -q` 통과.
5. `python3 -m pytest qa/test_stage_bridge.py -q` 통과: 기존 `conditional_commands`(P0/ANIM)는 advisory emit으로 불변이고, `DIRECTING_PLAN.json`/`gate_strict`가 없는 기존 프로젝트에서 P3/ANIM/QA4가 차단되지 않고 `strict_gate_commands`가 `skipped`로 남으며, `gate_strict: true`에서만 `strict_gate_commands` 실패(exit 2 포함)가 단계 완료를 차단한다. `ANIM` `mandatory_commands`는 DES-64대로 `verify --json`만이다.
6. 부서 SKILL **13종 전수**에 "연출 판단 체크리스트"와 `DIRECTING_PLAN.json`/`quality_gap.py` 참조가 추가된다(13/13). `production-qa/SKILL.md`는 DES-66 B6 체크리스트 뒤에 DES-67 B9 DQP 절차를 이어서 추가한다.
7. 연구 보고서 `docs/research/2026-12-16-higgsfield-awarded-corpus-reverse-analysis.md`에 6편 median vs 20편 측정값·방법 한계(대조군 없음·표본 편향·1280×540~1920×804/1.778~2.388:1·기존 VLM 방법과 비교 불가)·리뷰 기반 전이 규칙·`_TEMPLATE-corpus-report.md` 필수 칸·재현 명령이 포함된다. 리뷰 26편의 §11 기준선이 자사 6편 median(ASL 2.70s·`<2.5s` 0.500·22.24 cuts/min·`cu_share` 0.841)과 정합하고 EP02 단일 값 인용에는 정정 배너가 있는지 `review-check`로 검증한다. 저장소 증거는 `reviews-summary.md` 정본명으로 저장한다. `GAP-REPORT.md`는 DES-65 B7 → DES-67 B4(`report --label own`) 순서로만 갱신되며 `DES-67:DQP` 마커 2회 실행 멱등성·corpus_compare 재실행 시 마커 보존을 통과한다.
8. `animatic_review.py export-analysis`가 `animatic-analysis-v1`(`rhythm` 13필드·`available_metrics` 5개·`unmeasured_reason` 9개 `not_applicable_animatic`)을 만들고 `quality_gap.py check --mode animatic`이 5개 리듬 지표만 판정하며 나머지 비선택 9개는 `not_applicable_animatic`으로 DQP-09를 내지 않고 `wpm_over_video`는 `optional_unmeasured`다. `pack` 첨부는 advisory이며 프로파일/quality_gap 미존재 시 skip하고 컷 판정을 자동 pass로 채우지 않는다.
9. `ledger.json`에 `gate_strict` 키가 없는 기존 프로젝트는 `false`로 동작하고, 키가 있어도 원장 저장 시 보존된다(`cp2/ledger.py` 수정 불필요). `stage_gate.LedgerView.gate_strict`가 값을 읽고, `stage_gate.stage_of_artifact("DPLAN") == "P2"`이며 `_stage_artifacts("P2")`는 DPLAN 파일 또는 `gate_strict:true`일 때만 검사한다.
10. DES-65/66의 acceptance와 함께 `qa/run_gates.py --quick`, `design_doc_status_check.py check`, `qa/check_md_links.py`가 통과한다.
11. `GAP-REPORT.md`에 `<!-- DES-67:DQP:BEGIN -->`/`END` 마커 블록이 1쌍만 존재하고, `quality_gap.py report` 2회 실행 시 마커 밖 바이트와 `generated_at` 제외 블록 해시가 동일하다(멱등). `sheets/*.json` manifest가 26/26 존재하며 `frame_count==36`·`timestamps_s`가 10+26·`algorithm` `reverse36-v1` 접두·`source_analysis` 존재한다.

## 5. 범위 밖

- 수상작 코퍼스로 생성 모델 학습·파인튜닝
- 비수상 대조군 수집(권리·접근 이슈)
- 자동 영상 생성·업로드
- 영상 품질의 인과적 보증
- `direction_compare.py`의 reject 금지 원칙 변경(DES-61 유지)

## 6. 한계

- 밴드 기반 판정은 창작을 평균으로 끌어내릴 위험이 있다 → `override_reason`·waiver와 "참고 대역" 명시로 완화한다.
- 얼굴 검출 기반 샷 크기 프록시는 캐릭터가 작게 나오는 와이드·군중·동물 장면에서 오차가 있다 → 리뷰 시각 검토(`[OBS]`)와 병기한다. `size_mix` 0값 키 생략(실측 26편 중 WS/EIS 3·ECU/CU 1·MS 1)은 정상이며 소비자는 `.get(k,0)`을 쓴다.
- 수상작 20편은 1280×540~1920×804(16:9 10편 + 2.327~2.388:1 10편), 203.4~432.8초(3.4~7.2분) 단편이며 자사는 1080×1920 9:16 마이크로드라마(79.5~89.0초)다 → 격차는 방향성 참고이며 자동 불합격 기준이 아니다. 6편 자사 median 기준으로 ASL·`<2.5s`·컷 밀도·침묵·평균 음압·dynamic_range는 대역 안이고, 밴드 밖은 위 전체 목록과 같다(음향은 `onset_rate_per_min` 과밀과 `tempo_bpm_estimate` 저tempo 이탈을 구분).
- 기존 `reference_pattern.ai_awarded_short_common` 카드(ASL p50 2.742, VLM 3구간 표본)와 DES-65 프레임 스트림(ASL p50 2.88, 20편)은 방법론이 달라 수치를 직접 비교하거나 합치지 않는다.
- `gate_strict` 승격은 DES-61 D6 보정·사용자 승인 전에는 기본 warning이며, QA4 판정과 원장 기록 주체를 분리한다.
