# DES-102 — 대본→연기 자동 설계 브레인: 5대 이중언어 연기·보컬·절제 DB, 자동 플래너 및 모델별 프롬프트 적합성 QA

- **문서 ID:** `DES-102` · **버전:** `r2` · **작성일:** 2026-12-26
- 상태: `active`
- **상위/연계 계약:** [DES-14](14-nonverbal-visual-storytelling-contract.md) · [DES-47](47-provider-doc-sync-and-model-prompt-compiler.md) · [DES-62](62-shortform-planning-structure-and-delivery-gaps.md) · [DES-68](68-sonic-dramaturgy-and-listening-qa-contract.md) · [DES-92](92-emotion-action-weave-and-expression-anchor-contract.md) · [DES-93](93-model-cards-and-daily-sync.md) · [DES-98](98-newtake-mediakit-craft-and-control-enhancements.md) · [DES-100](100-frame-driven-rough-preprod-mode.md) · [DES-101](101-cinematic-acting-subbeats-facs-and-vocal-dynamics.md)
- **적용 부서:** `performance-director`, `cinematographer`, `sound-designer`, `production-director`, `production-supervisor`, `production-qa`

---

## 1. 목적 및 사전 QA 감사 결과

`DES-101`은 사이드카에 고밀도 연기 구조(`acting_sub_beats`, `facs_acting`, `listener_reaction`, `vocal_dynamics`, `acting_restraints`)가 들어왔을 때 이를 프롬프트로 컴파일하는 **엔진 슬롯**을 구축했다. 그러나 에이전트가 대본(`SCR.md`)만 받고 타깃 영상 모델에 맞춰 영화급 프롬프트를 **스스로 설계·컴파일**하는 관점에서 코드베이스를 전수 QA 감사한 결과, 아래 **12개(원천 DB/플래너 6건 + 모델별 프롬프트 적합성 결함 6건)**의 실측 공백이 확인되었다.

### 1.1 실측 QA 감사 결함표 (모델별 프롬프트 적합성 관점)

| # | 영역 | 실측된 결함 / 공백 | 실제 영향 |
|---|---|---|---|
| **Q1** | FACS DB 커버리지 | `emotion-direction-matrix.csv`는 34종(`EMO-01`–`34`)인데 `emotion-facs-map.csv`는 **6종(`17.6%`)**만 존재(`EMO-04/05/09/11/18/25`). 강도별 단계(억제/균열/붕괴) 없음 | 28개 감정에서 AU·근육 조회 실패 → 에이전트 즉흥 작문·일관성 붕괴 |
| **Q2** | 감정 전이·리스너·보컬·절제 DB | 단발 감정만 있고 **씬 감정 붕괴 아크**, **오프스크린 리스너 침묵 반응**, **네이티브 보컬 다이내믹스**, **정적 드라마 카메라 절제 프리셋** DB가 전무 | 긴 대화·감정 씬에서 평탄한 고함·오버액팅·환형 카메라·오립싱크 발생 |
| **Q3** | `max_duration_s` 키 불일치 버그 | `cp2/prompt_compile.py`는 `model_profile.get('max_duration_s')`만 읽지만, `references/prompt-profiles/*.yaml` 전부는 **`advisory_max_duration_s` / `advisory_max_duration_s_by_model`** 사용. `hosts.yaml`(Newtake `seedance_2_6_flash=30s`, `happy_wan=45s`)도 미반영 | 실제 YAML 프로파일 사용 시 8초 Veo / 10초 Kling에서 `acting_split_plan` 미발동 |
| **Q4** | `positive_rewrite` 연기 가드 증발 버그 | `cp2/prompt_compile.py` `_rewrite_negative_to_positive()`가 9개 일반 화질 키워드만 인식해 **Veo·Flow·Runway·Hailuo·Luma** 컴파일 시 DES-101 연기 억제 가드(`no overacting`, `no early tears`, `no orbit`, `no silent listener lip-sync`, `no beauty smoothing`, `no abnormal teeth`)가 전부 소실됨 | Veo/Runway/Hailuo에서 과장 연기·조기 눈물·환형 카메라·오립싱크 방어 실패 |
| **Q5** | 모델별 프롬프트 언어 정책 미반영 | `google_veo.yaml`은 **영문 전용(`English prompts only`, 1,024토큰, CJK 1.6x 패널티)**인데 한국어 연기 문장을 그대로 넣어 토큰 60% 낭비 및 지시 추종력 저하. `kling26`(`zh/en`), `animation_studio`(`ja/en`), `omni`(`en` 권장) 언어 정책도 컴파일 전 자동 분기 부재 | Veo/Runway/Omni에서 한국어 근육 묘사가 잘리거나 무시됨 |
| **Q6** | 모델 카드(70+) vs 프롬프트 프로파일(10) 드리프트 | `families.yaml`에는 `kling-4.0`(16,000자), `magi-2`(15,000자, >6s 타임코드 리스크), `muse-video-2.0`(32,000자, 액션 약점), `grok-video-v1.5`(`<IMAGE_0>` 0-based 태그!), `minimax-h3`(7,000자)가 있으나 대응 `prompt-profiles/*.yaml`이 없어 `generic.yaml`로 폴백. `prompt_dialects.py`의 Grok 태그(`@Image 1`)와 `families.yaml`(`<IMAGE_0>`)도 불일치 | 최신 4.x/롱클립/Grok 모델에서 잘못된 태그·글자수·길이 제한으로 컴파일 |
| **Q7** | 대본→연기 자동 브레인 및 밀도/모델적합 QA 부재 | `SCR.md` + `speech-timing` + `target_model`에서 2~5초 서브비트·OTS/L-Cut/ECU 샷 구성·DB 조회를 자동 조립하는 플래너와, 프롬프트 제출 전 **연기 밀도 + 모델 적합성**을 함께 검사하는 게이트 부재 | 사용자가 매번 수동 JSON을 작성해야 저밀도 평탄 프롬프트를 피할 수 있음 |

---

## 2. 5대 이중언어(`ko` + `en`) 원천 DB 설계

모든 DB는 **한국어(`_ko`)와 영어(`_en`)를 동시 수록**해, Seedance/Wan3/Kling3+(한국어·영어·중국어)와 Veo/Runway/Omni/Luma(영문 필수·권장) 모두에서 번역 손실 없이 즉시 컴파일할 수 있게 한다.

### DB-1. 전종 FACS AU + 3단계 강도 근육 DB (`performance-director/references/emotion-facs-map.csv` 확장)
- **범위:** 기존 6행 → **`EMO-01`~`EMO-34` 34종 전종** + 핵심 갈등/슬픔/공포/충격 감정 12종에 대해 **강도 3단계(`Lv1_suppressed` / `Lv2_fracture` / `Lv3_collapse`)** 행 추가(총 58행 내외).
- **확장 컬럼(하위 호환 유지):** 기존 12개 컬럼은 그대로 유지하고 뒤에 선택 컬럼 추가:
  - `stage_tier`: `base | suppressed | fracture | collapse`
  - `tear_policy`: `forbidden | welling_only | slow_spill | unrestricted`
  - `mouth_jaw_rule_ko`, `mouth_jaw_rule_en`
- **불변 규칙:** `evidence_refs`는 반드시 `knowledge-source-registry.csv`에 등록된 ID만 사용(`test_emotion_facs_map.py` 100% 통과).

### DB-2. 씬 감정 전이 아크 레시피 DB (`performance-director/references/emotion-arc-recipes.yaml` 신규)
- **범위:** 실전 드라마·영화 핵심 씬 아키타입 **12종**:
  1. `suppressed_to_eruption` (억압 후 단발 폭발 — 예: Fences Shot 1)
  2. `anger_to_tearful_collapse` (분노 반격 → 자증 → 균열 → 첫 파열 → 자조적 고백 → 눈물 붕괴 — 예: Fences Shot 2+4)
  3. `betrayal_discovery` (평온 → 미세 이상 → 동결 → 침묵 분노)
  4. `interrogation_squeeze` (냉정 방어 → 동요 → 말실수 → 침묵 굴복)
  5. `silent_reconciliation` (경계 → 머뭇거림 → 미세 완화 → 눈맞춤 인정)
  6. `grief_delayed_break` (무표정 부인 → 소품 접촉 → 호흡 끊김 → 늦은 눈물)
  7. `status_reversal_takeover` (굴욕 수용 → 정보 포착 → 시선 고정 → 지위 역전)
  8. `lie_unraveling` (거만한 여유 → 미세 시선 흔들림 → 침 삼킴 → 방어적 과잉설명)
  9. `secret_whisper_threat` (일상 가면 → 거리 좁힘 → 낮은 위협 → 즉시 원위치)
  10. `dread_offscreen_approach` (정적 청취 → 얕은 호흡 → 오프스크린 시선 → 경직)
  11. `comic_deadpan_snap` (진지한 기대 → 1박자 정지 → 미세 어이없음 → 시선 고정)
  12. `cliffhanger_unfinished_turn` (안도 착각 → 새 단서 진입 → 표정 미완 정지)
- **레시피 항목:** `id`, `scene_types`, `trigger_cues`(대본 키워드·구두점 신호), `recommended_shot_pattern`(`OTS`/`CU`/`L-CUT_LISTENER`/`ECU`), `stages[]`(`t_share`, `phase`, `emotion_id`, `stage_tier`, `facs_au`, `physical_ko`/`en`, `gaze_ko`/`en`, `tear_policy`, `hold_restrain_ko`/`en`).

### DB-3. 리스너(청자) 침묵 반응 사전 (`performance-director/references/listener-reaction-catalog.yaml` 신규)
- **범위:** 오프스크린 대사(L-Cut) 또는 상대 독백 중 화면 안 침묵 인물의 **3단계 미세 반응 8종**:
  - `defense_to_shame_aversion` (방어/반박 멈춤 → 눈 습기·침 삼킴 → 첫 우상단 시선 회피·코 호기, 울음 금지)
  - `stoic_to_micro_crack` (무표정 고정 → 턱 근육 한 번 굳음 → 눈깜빡임 지연)
  - `listening_to_suspicion` (고개 끄덕임 → 동작 정지 → 입가 좁아지며 시선 고정)
  - `guilt_avoidance` (짧은 직시 → 시선 하향 → 어깨 말림·호흡 정지)
  - `empathy_welling` (긴장 경청 → 눈매 완화 → 미세한 턱 떨림)
  - `smug_to_alarm` (비웃음 유지 → 미소 멈춤 → 동공 확대)
  - `fear_freeze` (숨 죽임 → 목·어깨 경직 → 오프스크린 방향 확인)
  - `patience_snapping` (입술 누름 → 콧망울 확장 → 몸 몇 cm 전진)
- **포함 메타:** `lcut_cut_in_trigger` (어느 지점에서 화자→청자로 자를지), `cut_back_trigger` (어느 단어 직후 화자 ECU로 돌아갈지), `no_lipsync_lock_ko`/`en`.

### DB-4. 보컬 다이내믹스·발성·호흡 사전 (`sound-designer/references/vocal-delivery-lexicon.yaml` 신규)
- **범위:**
  - **음색 앵커 프리셋 8종** (중년 저음 거친 톤, 성숙 사아한 중음, 젊은 긴장 빠른 톤, 냉정한 저음 평탄 톤 등, `ko`/`en`).
  - **감정별 보컬 다이내믹스 규칙** (`pace_curve`, `volume_curve`, `punctuation_rules`: `?` 연속 추궁 시 1차 날카롭게→2차 낮추기, `—` 대시 절단 시 숨 끊김+즉시 하드컷, `!` 첫 어절 이 사이로 밀어내기).
  - **비언어 음성 질감 토큰** (`natural_breath_intake`, `suppressed_swallow`, `nasal_tremor`, `vocal_crack`, `no_over_denoising`, `tail_hold_s: 0.3`).

### DB-5. 절제형 시네마틱 카메라·연출 억제 프리셋 (`cinematographer/references/cinematic-restraint-presets.yaml` 신규)
- **범위:** 씬 성격별 카메라·편집 절제 프리셋 **6종**:
  - `intimate_porch_drama` (85mm 극얕은 심도, OTS 전경 어깨 1/5, 미세 핸드헬드 호흡+임계점 극미세 푸시인, 환형/승강/급줌 금지, 180도 좌/우 축 + 오프스크린 음원 방향 일치, 페이드 없는 하드컷)
  - `interrogation_table` (50mm/85mm 고정 삼각대, 대칭 축, 느린 크립 줌)
  - `quiet_grief_close` (85mm–100mm 고정 ECU, 0.3–0.5s 말미 정지 홀드)
  - `tense_thriller_stalk` (35mm–50mm 깊은 층위, 오프스크린 여백 60%, 카메라 과회전 금지)
  - `documentary_realism` (35mm 자연광 핸드헬드, 미용 보정·상업 조명 금지)
  - `restrained_comedy_two_shot` (고정 투샷/싱글, 1박자 데드팬 정지)

---

## 3. 모델별 프롬프트 적합성 통합 수리 (QA 결함 Q3–Q6 해결)

### 3.1 단일 모델 스펙 해석기 (`cp2/model_fit.py` 신규)
`references/prompt-profiles/*.yaml`, `references/model-cards/cards/*.json`, `references/model-cards/families.yaml`, `references/model-cards/hosts.yaml` 4곳에 흩어진 제원을 **한 곳에서 결정론적으로 병합**한다:
- **우선순위:** `hosts.yaml[host][model]` > `model_facts` > `model-cards/cards/<id>.json` > `prompt-profiles/*.yaml` (`advisory_max_duration_s_by_model` → `advisory_max_duration_s`) > `families.yaml`.
- **반환 스펙 (`ModelFitSpec`):**
  - `target_model`, `host`, `dialect`, `family`
  - `max_duration_s` (예: Veo 3.1=`8`, Kling 3.0=`10`, Seedance 2.6(Dreamina)=`20`, Seedance 2.6 Flash(Newtake)=`30`, HappyWan(Newtake)=`45`)
  - `max_prompt_chars`, `prompt_budget_chars`, `max_prompt_tokens`, `cjk_chars_per_token`
  - `prompt_language_policy`: `en_required` (Veo/Flow/Runway/Luma/Omni) | `zh_en` (Kling 2.6) | `ja_en` (Animation Studio) | `multilingual_ko_en_zh` (Seedance 2.5/2.6, Kling 3+/4+, Wan 3, HappyWan)
  - `supports_multishot_timeline`, `max_shots`, `dialogue_syntax`, `sfx_syntax`, `negative_prompt_mode`, `tag_syntax`, `tag_base` (`0` for Grok `<IMAGE_0>`, `1` for others)
  - `long_take_risk_s` (예: Magi `6s`, Muse `17s`), `action_weakness` (예: Muse `true`)

### 3.2 `cp2/prompt_compile.py` & `prompt_dialects.py` 결함 수리
1. **`max_duration_s` 정상 해석 (Q3):** `compile_for_model()`이 `model_fit.resolve_fit(target_model, model_profile=..., model_facts=..., host=...)`에서 실제 `max_duration_s`를 받아 `cinematic_acting.compile_acting_blocks()`로 전달 → Veo(8s)·Kling(10s)에서 `acting_split_plan`이 100% 정상 작동.
2. **`_rewrite_negative_to_positive()` 전면 확장 (Q4):** 연기·카메라·피부·립싱크·리스너·눈물 7대 부정 가드를 Veo/Runway/Hailuo/Luma용 긍정 문장으로 누락 없이 변환.
3. **모델 언어 정책 자동 전환 (Q5):** `prompt_language_policy == "en_required"`(Veo/Runway/Omni/Luma)일 때 `cinematic_acting.compile_acting_blocks(..., is_ko=False)`로 자동 전환해 5대 DB의 영어(`_en`) 근육·FACS·보컬·카메라 절을 주입(단, 대사 인용문 원문은 그대로 유지).
4. **신규/누락 프롬프트 프로파일 보강 & 태그 동기화 (Q6):**
   - `kling.yaml`에 `kling-4.0`, `kling-4.0-flash`, `kling-4.5-preview` (`max_prompt_chars: 16000`, `advisory_max_duration_s: 15`) 반영.
   - `references/prompt-profiles/`에 `grok.yaml` (`<IMAGE_0>` 0-based 태그 동기화), `magi_muse.yaml` (`magi-2`, `muse-video-2.0`) 추가.
   - `prompt_dialects.py`의 Grok 태그를 `families.yaml`과 일치시켜 드리프트 제거 + `qa/test_model_profile_sync.py` 자동 동기화 검증 테스트 추가.

---

## 4. 대본→연기 자동 설계 브레인 (`scripts/acting_planner.py` 신규)

### 4.1 입력과 출력
- **CLI:**
  ```bash
  python3 video-preproduction-skills/scripts/acting_planner.py plan \
    --project <ROOT> --model <MODEL_ID> [--host <HOST>] [--scene S01] \
    [--recipe auto|<recipe_id>] [--restraint auto|<preset_id>] [--write] [--json]
  ```
- **입력:** `01_story/SCR.md`(대사 `Dnnn`·`speech-timing`·지문) + `02_bible/CHR-*.md` + `04_board/index.csv`(있으면) + 타깃 `model_id`/`host`.
- **결정론적 설계 파이프라인:**
  1. **모델 스펙 조회 (`model_fit.resolve_fit`):** 타깃 모델의 `max_duration_s`, `prompt_language_policy`, `max_prompt_chars`, `supports_multishot_timeline` 확보.
  2. **대본 분석 & 레시피 매칭:** 화자 수(1인 독백 vs 2인 대면 vs 다인), 발화 길이, 구두점 밀도(`?`/`!`/`—`), 감정 단서를 분석해 `emotion-arc-recipes.yaml`·`cinematic-restraint-presets.yaml`에서 최적 레시피와 절제 프리셋 자동 선택.
  3. **샷 & 2~5초 서브비트 자동 분할:**
     - 긴 대사 블록(`>6s`)을 문장·구두점·`speech-timing` 경계로 2~5초 서브비트(`acting_sub_beats`)로 분할하고, 각 서브비트에 `emotion-facs-map.csv`의 강도별 `AU` + 근육 묘사(`ko`/`en`) + `tear_policy` 배정.
     - 2인 대화에서 한쪽 발화가 `>10s` 이어지거나 대시(`—`)·강한 키워드가 나오면 자동으로 **L-Cut 오프스크린 리스너 침묵 반응 컷(`listener_reaction`, 3단계)**과 **붕괴 ECU 하드컷**을 배치하고 180도 좌/우 축을 고정.
  4. **모델 길이 어댑테이션:**
     - 총 씬 길이 `<= model.max_duration_s` (예: 30초 Seedance 2.6 Flash on Newtake, 45초 HappyWan) → 단일 멀티샷 롱클립 프롬프트 패킷(`GEN-01`)으로 조립.
     - 총 씬 길이 `> model.max_duration_s` (예: 8초 Veo 3.1, 10초 Kling 3.0) → 대사(`Dnnn`) 중간을 자르지 않는 경계에서 자동 클립 분할(`GEN-01`, `GEN-02`, ...) + `start_source="prev_tail"` + `carry_au`/`carry_emotion` 연속성 앵커 자동 삽입.
  5. **출력:** `06_prompt/acting-plan-v1.json` (단일 씬 또는 `--all-scenes` 전체 씬 + `02_bible/CHR-*.md` 외형·음색 자동 매핑) — `cp2/prompt_assemble.py`·`scene_prompt_compile.py`가 자동 소비해 바로 `cp2/prompt_compile.py`로 컴파일한다.
  6. **시네마틱 한 끗 4종 자동 주입 (`r2`):**
     - `word_triggers`: `"eighteen years"`·`"my life"`·`"laugh—"`·`"good?"` 등 특정 발화/청취 단어에 동작·흡기·하드컷을 직접 결속.
     - `shot_continuity_anchors` (`match_shot` / `closer_than_shot`): 복귀 샷(Shot 3)의 선행 샷(Shot 1) 방향·초점·조명 동일성 재앵커링 + 클라이맥스 샷(Shot 4)의 점진적 클로즈업 압박.
     - `core_mandate`: 도입부 반명제("A가 아니라 B") + 프롬프트 맨 마지막 줄 `핵심 요구` 수미상관 앵커(롱프롬프트 주의력 분산 방지).
     - `spatial_identity_lock`: 인물 간 물리 거리(`1m`) + 180° 좌우 축 + 5축 외형 불변(`face`/`age`/`wardrobe`/`hairstyle`/`standing_position`) 잠금.

---

## 5. 연기 밀도 + 모델 적합성 통합 QA 린터 (`cp2/acting_density_lint.py` 신규)

`references/lint-code-registry.csv`에 전용 접두사 **`AD`** (`AD01`–`AD08`, 기존 레지스트리 충돌 없음 확인 필수)로 정식 등록한다.

| 코드 | 등급 | 검사 대상 | 탐지 조건 |
|---|---|---|---|
| `AD01` | `warning` | 롱테이크 평탄화 | 감정/대화 컷 길이 `>= 8s`인데 `acting_sub_beats`·`emotion_curve` 변곡이 0개 |
| `AD02` | `warning` | 추상 감정 형용사만 사용 | `"화난 표정"`/`"angry face"` 등 추상 감정어만 있고 근육·시선·호흡·`AU` 구체 서술이 전무 |
| `AD03` | `warning` | 2인 대화 180° 축/리스너 잠금 누락 | 2인 이상 대면 씬인데 좌/우 공간 축 선언이 없거나 오프스크린 대사에 리스너 무발화 잠금 누락 |
| `AD04` | `warning` | 과장 억제 가드 누락 | 고강도(`intensity >= 4`) 드라마 컷에 `acting_restraints` 또는 과장/고함/환형 카메라/미용 보정 억제 부재 |
| `AD05` | `error` | 모델 언어 정책 불일치 | `en_required` 모델(Veo/Runway/Omni/Luma) 컴파일 본문에 CJK 비율 `>= 15%`(대사 인용문 제외) |
| `AD06` | `error` | 모델 최대 길이 초과 미분할 | `acting_sub_beats` 총 구간 > 모델 `max_duration_s`인데 `acting_split_plan` 없이 단일 제출 시도 |
| `AD07` | `warning` | `positive_rewrite` 가드 누락 | `positive_rewrite` 모델에 `acting_restraints`가 있는데 재작성 결과(`negative_rewrite_notes`)에 연기·카메라 절제 문장이 0건 |
| `AD08` | `error` | 내부 ID 노출 (`L8` 연동) | 컴파일된 연기 절에 `EMO-nn`/`S01-C01`/`D001` 등 `INTERNAL_ID`가 포함됨 |

---

## 6. 구현 로드맵 (단계별 작업 묶음)

| 단계 | 작업 ID | 핵심 산출물 | 검증 기준 |
|---|---|---|---|
| **M1** | `DES102-M1` | 5대 이중언어 DB 구축 (`emotion-facs-map.csv` 34종+3단계 확장, `emotion-arc-recipes.yaml`, `listener-reaction-catalog.yaml`, `vocal-delivery-lexicon.yaml`, `cinematic-restraint-presets.yaml`) | `test_emotion_facs_map.py` 통과 + 전 DB 스키마·이중언어(`ko`/`en`) 검증 |
| **M2** | `DES102-M2` | 모델 적합성 통합 수리 (`cp2/model_fit.py`, `prompt_compile.py` Q3/Q4/Q5 수리, `kling.yaml` 4.x·`grok.yaml`·`magi_muse.yaml` 보강, `prompt_dialects.py` Grok 동기화, `qa/test_model_profile_sync.py`) | Veo/Kling/Seedance/Runway/Grok/Magi 전 모델 스펙·언어·`positive_rewrite`·`max_duration_s` 통과 |
| **M3** | `DES102-M3` | `scripts/acting_planner.py` 구현 (`SCR.md` + `model_id` → 서브비트·L-Cut 리스너·ECU·모델별 자동 분할 패킷 생성) | 30초 Fences형 대본 입력 시 Seedance(30s 1클립) vs Veo(8s 영문 다중클립) vs Kling(10s 분리네거티브 다중클립) 자동 산출 |
| **M4** | `DES102-M4` | `cp2/acting_density_lint.py` (`AD01`–`AD08`) 구현 + `references/lint-code-registry.csv` 등록 + `prompt_lint.py` / `stage_bridge.py` / 스킬 문서 배선 | `lint_code_registry.py check` 0 error, `test_des102_acting_dbs_and_model_fit.py` 전 통과 |

---

## 7. 하위 호환 및 비목표

- **하위 호환:** 기존 `standard` / `frame_driven` 프로젝트, 기존 `emotion-facs-map.csv` 12개 컬럼, 기존 `prompt_compile.py` 무옵션 호출 출력은 100% 유지한다. `AD01`–`AD04`·`AD07`은 경고(advisory)로 시작하고, 명백한 모델 위반(`AD05`·`AD06`·`AD08`)만 차단한다.
- **비목표:** 외부 유료 LLM 호출로 대본을 재창작하지 않는다(`acting_planner.py`는 100% 오프라인 결정론적 DB 조회·구조 분할·모델 적합화 엔진이며, 창작적 세부 다듬기는 오케스트레이터/감독 에이전트가 DB 초안 위에서 수행한다).

## 승인 기록

| 날짜 | 전이 | 승인자 | 근거 | 비고 |
|---|---|---|---|---|
| 2026-12-26 | (신규) → `draft` | user | 사용자 지시: "그래 설계문서를 만들자. 그리고 QA해서 더 넣어야 되는것들을 찾아라 결국 영상 모델에 맞게 프롬프트를 설계해야되는 거잖아" | 5대 이중언어 DB + Q3~Q6 모델 적합성 수리 + 자동 플래너 + AD01–AD08 린터 설계 |
| 2026-12-26 | `draft` → `review` | agent(agy) | M1–M4 구현 및 신규·영향 테스트(pre 109 + qa 23) 통과, `design_doc_status_check`·`lint_code_registry`·`check_md_links` 0 error | 자체 검증 |
| 2026-12-26 | `review` → `approved` | user | 사용자 지시("응 진행해줘"): M1–M4 일괄 구현·검증·반영 승인 | 작업지시서 `docs/plans/2026-12-26-des102-acting-dbs-and-model-fit-work-order.md` |
| 2026-12-26 | `approved` → `active` | agent(agy) | 구현 커밋 `c3279e4` 및 테스트·거버넌스 검증 통과 확인 | 정본 활성 |
