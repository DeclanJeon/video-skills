# DES-66 — 대본→연출 선택 컴파일러 & 장르 연출 프로파일 (Script-to-Directing Compiler)

- **문서 ID:** `DES-66` · **버전:** `draft-r5` · **작성일:** 2026-12-16
- 상태: `draft`
- **상위/연계 계약:** [DES-18](18-genre-profile-and-routing.md)(GPR·라우팅) · [DES-20](20-genre-direction-rag.md)(GDK/GDC·DIR) · [DES-21](21-genre-reference-corpus-pipeline.md)(코퍼스) · [DES-31](31-narrative-drama-rhythm-contract.md)(내러티브 리듬) · [DES-57](57-emotion-direction-thread-and-previs-grammar-check.md)(emotion_tag/sg_rule) · [DES-58](58-direction-matching-layer.md)(통합 연출 매칭 레이어) · [DES-63](63-previs-pill-character-drift-and-reverse-analysis.md)(역분석) · [DES-65](65-awarded-corpus-frame-reverse-analysis.md)(수상작 프레임 역분석·격차) · [DES-67](67-directing-quality-benchmark-and-gap-gate.md)(격차 게이트) · [DES-03](03-artifact-index.md)(아티팩트·인덱스)
- **적용 부서:** `production-director`(소유·실행), `story-writer`(비트), `cinematographer`, `lighting-director`, `performance-director`, `film-editor`, `sound-designer`, `storyboard-artist`, `video-prompt-engineer`, `costume-designer`, `production-designer`, `assistant-director`, `production-qa`

## 1. 문제

사용자가 **"로맨스 판타지를 만들고 싶다"** 처럼 장르·컨셉만 말하고 대본(또는 아이디어)을 주면, 현재 파이프라인은 다음까지만 한다.

1. `genre_profile.py` → `GPR`(축·값)과 route.
2. `suggest_cards.py` / `catalog_menu.py` → 카드 후보 선택지.
3. `genre_dir.py build` → `DIR/<부서>.json`(지시 묶음 텍스트) + `GPR.json`.

그러나 **"이 대본의 어느 비트에서, 어떤 리듬·샷 크기·카메라·조명·색·연기·사운드·전환을 골라야 하는가"** 를 비트 단위로 결정해 한 장의 계획으로 컴파일하는 계약이 없다.

- `DES-58`은 감정/비트 → 부서별 규칙 ID 매칭표를 제공하지만, **비트를 대본에서 추출**하고 **장르 프로파일의 수치 밴드**와 **코퍼스 근거**를 함께 적용하는 컴파일러가 없다.
- `genre-cards/*.yaml`은 현재 146장이며, 그중 `romance_concept.romance_fantasy.yaml`은 지시 5개뿐이고 전부 `confidence: I`(관행 기반)이며, 리듬·스케일·색·사운드 수치 밴드가 없다. `evidence`도 "공개 연출 상식"이다.
- 기존 수상작 코퍼스 자산과의 관계: `genre-cards/reference_pattern.ai_awarded_short_common.yaml`(D01–D08)과 `genre-kb/tools/describe_awarded_corpus.py`는 VLM 표본 기반의 반복 패턴 카드이고, DES-65의 프레임 스트림 측정(`CR-AWARDED-2026`)은 별도 방법론의 보완 근거다. GDP는 두 근거를 모두 `evidence_refs`로 참조하되 기존 카드 수치를 덮어쓰지 않는다.
- 부서별 `SKILL.md`에는 "무엇을 판단해야 하는가" 체크리스트가 흩어져 있어, 초보 감독(또는 새 세션의 에이전트)이 같은 요청에 매번 다른 연출을 고른다.
- `scripts/stage_bridge.py`의 P1/P3 진입 시 "연출 계획이 장르·대본 비트를 모두 덮었는가"를 강제하는 게이트가 없다(기존 프로젝트를 깨지 않는 조건부 안내·`gate_strict` 승격 규칙은 DES-67 §2.3.4).

## 2. 결정

세 가지를 신설한다: ① **장르 연출 프로파일(GDP)** 데이터 계약, ② **대본→연출 선택 컴파일러** `directing_compiler.py`, ③ **연출 계획 검증기** `check` 서브커맨드 + 게이트 코드 `DC-01..DC-09`, ④ **보드 교차 검증기** `plan_check.py`.

### 2.1 장르 연출 프로파일 (Genre Directing Profile, GDP)

정본 위치: `genre-kb/profiles/<profile_id>.yaml` (스키마 `genre-directing-profile-v1`). GDK 카드(`genre-cards/`)가 "부서별 규칙 문장"이라면, GDP는 **한 장르를 만들 때 감독이 판단해야 하는 축과 수치 밴드·비트 문법**을 한 파일로 요약한 실행 프로파일이다. 카드와 중복 저장하지 않고 `profile.cards`로 참조한다.

```yaml
schema: genre-directing-profile-v1
profile_id: romance_fantasy
title: 로맨스 판타지 (로판)
status: seed                     # seed | evidence_backed | reviewed | deprecated. 초기값은 항상 seed
match:                           # GPR 축·값으로 프로파일 후보를 고른다(축 순서 = 우선순위)
  romance_concept: [romance_fantasy]
  genre: [romance, fantasy]
  format: [micro_drama]          # 실제 GPR format 값. vertical_micro_drama 같은 별칭은 쓰지 않는다
  aspect: [r9_16]                # 실제 GPR aspect 값
emphasis: [costume-designer, production-designer, performance-director, cinematographer, lighting-director]
cards:                           # 프로파일이 참조하는 GDK 카드 ID(전부 해소 가능해야 함)
  - GDC-romance_concept.romance_fantasy
  - GDC-genre.romance
  - GDC-genre.fantasy
  - GDC-reference_pattern.ai_awarded_short_common
caveat: "수상작 20편은 1280×540~1920×804·aspect 1.778~2.388·3.4~7.2분 단편이고 비수상 대조군이 없다. 로판 파일럿2(로판 8 vs 오피스 8)는 가족오류 보정 후 유의한 장르 차이가 없고(최저 p=0.15) 카메라 움직임 판독은 κ=0.60으로 P-14에 따라 후보 근거로 쓰지 않는다. 아래 밴드는 기술적 참고 패턴이며 성공 원인 단정이 아니다."
evidence_refs:
  - CR-AWARDED-2026              # DES-65 corpus-profile (docs/research/evidence/2026-12-16-awarded-corpus/)
  - GAP-REPORT.md#gaps           # DES-65/DES-67 격차 원값
  - DES-31                       # 리듬 하한/상한 교차 검증
  - DES-21:P-14                  # 카메라 움직임 판독 κ<0.70 필드 후보 근거 금지
  - GDC-reference_pattern.ai_awarded_short_common  # 기존 VLM 표본 카드(별도 방법론, 덮어쓰지 않음)
  - PILOT2-ROFAN-VS-OFFICE       # 로판 vs 오피스 파일럿2: 통계적 확정 없음·배경 가설 참고만
  - REF-CORPUS-ROFAN-01..11      # 기존 로판 코퍼스(DES-21 웨이브1) 배경 가설 참고(교차 보정 근거 아님)
bands:                           # 키 = DES-65 corpus_compare.py / DES-67 quality_gap.py 지표명과 동일
  # target = 기술 통계 p50 참고값(목표 강제값 아님), band = corpus-profile.json의 p25–p75 원값(반올림 규칙 없이 기계 복사; 제약 절단 시 constraint에 근거), n = 표본 영상 수
  asl_s: {target: 2.88, band: [2.5175, 3.2], n: 20, source: CR-AWARDED-2026, cohort: awarded_corpus_wide, constraint: "DES-31 상한 3.2 우선(p75 3.4075 절단)"}
  frac_lt_2_5s: {target: 0.608, band: [0.4938, 0.6723], n: 20, source: CR-AWARDED-2026, cohort: awarded_corpus_wide, constraint: "DES-31 하한 0.35 우선(하한 비구속)"}
  cuts_per_min: {target: 20.86, band: [17.5925, 23.8025], n: 20, source: CR-AWARDED-2026, cohort: awarded_corpus_wide}
  hook_first_15s_shots: {target: 6.0, band: [3.75, 8.0], n: 20, source: CR-AWARDED-2026, cohort: awarded_corpus_wide}
  hook_first_15s_asl: {target: 2.93, band: [2.21, 6.275], n: 20, source: CR-AWARDED-2026, cohort: awarded_corpus_wide}
  cu_share: {target: 0.4471, band: [0.3765, 0.5639], n: 20, source: CR-AWARDED-2026, cohort: awarded_corpus_wide, definition: "(size_mix.get('ECU/CU',0)+size_mix.get('MCU',0))/rhythm.shot_count", constraint: "DES-31 하한 0.35 우선(하한 비구속)"}
  mean_luma: {target: 69.2, band: [59.525, 80.6], n: 20, source: CR-AWARDED-2026, cohort: awarded_corpus_wide}
  mean_sat: {target: 98.3, band: [86.3, 105.6], n: 20, source: CR-AWARDED-2026, cohort: awarded_corpus_wide}
  mean_warmth: {target: 0.0489, band: [0.009, 0.0894], n: 20, source: CR-AWARDED-2026, cohort: awarded_corpus_wide}
  mean_motion_diff: {target: 4.46, band: [3.415, 4.7725], n: 20, source: CR-AWARDED-2026, cohort: awarded_corpus_wide}
  static_ratio: {target: 0.3315, band: [0.2457, 0.416], n: 20, source: CR-AWARDED-2026, cohort: awarded_corpus_wide}
  silence_ratio: {target: 0.0585, band: [0.02, 0.1427], n: 20, source: CR-AWARDED-2026, cohort: awarded_corpus_wide}
  dynamic_range_db: {target: 29.35, band: [27.1, 30.75], n: 20, source: CR-AWARDED-2026, cohort: awarded_corpus_wide}
  onset_rate_per_min: {target: 49.1, band: [43.075, 58.5], n: 20, source: CR-AWARDED-2026, cohort: awarded_corpus_wide}
# wpm_over_video는 DES-67 optional_metrics 고정 지표라 bands에서 제외한다(측정됨: corpus n=20 median 50.9·own n=6 81.25, corpus-profile.json·GAP-REPORT 참조).
color_light_notes:
  - text: "장면별 단일 색온도(따뜻한 촉광/벽난로 vs 차가운 궁정 창가)로 감정 전환을 표시"
    confidence: P
    evidence: ["CR-AWARDED-2026:color", "reviews/05_locker__reel-akz.md", "GDC-romance_concept.romance_fantasy.D02"]
  - text: "프로덕션 디자인·의상의 대비색 1쌍을 캐릭터 식별자로 고정"
    confidence: P
    evidence: ["GDC-reference_pattern.ai_awarded_short_common.D06", "reviews/heiress_ep02.md"]
  - text: "장소 이동 시 색팔레트를 분리하되 장면 내부 광원 방향·노출은 유지"
    confidence: P
    evidence: ["CR-AWARDED-2026:color", "reviews/05_locker__reel-akz.md"]
camera_vocab:
  - {name: slow_push_in, confidence: P, evidence: ["GDC-reference_pattern.ai_awarded_short_common.D03", "CR-AWARDED-2026:motion"]}
  - {name: locked_off_hold, confidence: P, evidence: ["GDC-reference_pattern.ai_awarded_short_common.D03", "CR-AWARDED-2026:motion"]}
  - {name: lateral_track, confidence: I, evidence: ["seed:camera_vocab", "DES-21:P-14"]}
  - {name: whip_pan_reveal, confidence: I, evidence: ["seed:camera_vocab", "DES-21:P-14"]}
  - {name: in_camera_seam, confidence: I, evidence: ["seed:camera_vocab", "DES-21:P-14"]}
sound_cues:                      # 청취 불가(리뷰 audio: not listened) → 악기·음색 단정 금지, 측정 가능 단서만
  - {text: "리빌 직전 0.5–1.5초 침묵 구간을 둔다(또는 최소 음량 dip)", confidence: P, evidence: ["CR-AWARDED-2026:audio", "reviews/04_out-of-character__avaren.md"]}
  - {text: "접촉 순간 옷자락·숨·소품 SFX를 강조하되 dB/onset 수치로 검증", confidence: P, evidence: ["CR-AWARDED-2026:audio", "reviews/heiress_ep02.md"]}
  - {text: "구간별 onset_rate_per_min 43.075–58.5 참고; 자사 184.4는 과밀 검토 대상", confidence: P, evidence: ["CR-AWARDED-2026:audio", "GAP-REPORT.md#gaps"]}
  - {text: "silence_ratio 0.02–0.1427·dynamic_range_db 27.1–30.75 밴드 안에서 침묵·다이내믹스를 설계", confidence: P, evidence: ["CR-AWARDED-2026:audio", "GAP-REPORT.md#gaps"]}
subtitle_notes:                  # 자막 세부 규격은 caption-direction 소관으로 위임
  - {text: "자막/캡션은 하단 중앙 1–2행·박스 없는 흰 sans·한·영 병기 사례를 기준으로 검수", confidence: P, evidence: ["reviews/heiress_ep02.md", "GDC-romance_concept.romance_fantasy.D05"], delegated_to: caption-direction}
  - {text: "ASR과 화면 자막을 대조 QC(불일치·오탈자 기록)", confidence: P, evidence: ["reviews/heiress_ep02.md", "reviews/heiress_ep06.md"]}
structure:
  hook: {text: "0–3초: 감정적 균열 또는 신분/관계의 위협을 클로즈업으로 제시", confidence: P, evidence: ["CR-AWARDED-2026:rhythm", "GDC-reference_pattern.ai_awarded_short_common.D02"]}
  escalation: {text: "굴욕→침묵→작은 반격의 반복, 비트마다 판돈 상승", confidence: P, evidence: ["GDC-romance_concept.romance_fantasy.D04", "DES-58"]}
  turn: {text: "정체·마음의 공개는 70–85% 지점(창작 가설 seed; 수상작 코퍼스에서 위치 미측정), 그전에 2회 이상 복선(시선·소품)", confidence: I, origin: creative_hypothesis, evidence: ["seed:structure-turn-70-85", "GDC-romance_concept.romance_fantasy.D04"]}
  button: {text: "마지막 1–2샷은 반응 클로즈업 + 다음 화 질문; 엔딩 빠른 몽타주/타이틀 카드 사례는 타이틀 홀드로 축약", confidence: P, evidence: ["reviews/04_out-of-character__avaren.md", "GDC-reference_pattern.ai_awarded_short_common.D08"]}
beats:                           # 비트 기능별 기본 연출 결정(컴파일러가 대본 비트에 매핑)
  - function: hook
    shot_size: CU
    duration_s: 1.5              # seed 기본값(DES-31/리듬 참고, 수상작 직접 측정값 아님)
    camera: slow_push_in
    light: "motivated window/candle, 3/4 key"
    sound: "low-density bed + room tone"
    performance: "held breath, direct gaze"
    transition: hard_cut
    prompt_hint: "close-up on protagonist, single motivated warm source, shallow depth"
    confidence: P
    evidence: ["CR-AWARDED-2026:rhythm", "GDC-reference_pattern.ai_awarded_short_common.D02"]
    seed: true
  - function: escalation
    shot_size: MCU
    duration_s: 3.0
    camera: lateral_track
    light: "same scene source, rising contrast"
    sound: "room tone + rising onset density"
    performance: "guarded jaw, glance shift"
    transition: cut_on_movement
    prompt_hint: "medium close-up, pressure from blocking, single motivated source"
    confidence: P
    evidence: ["CR-AWARDED-2026:rhythm", "GDC-reference_pattern.ai_awarded_short_common.D02"]
    seed: true
  - function: contact
    shot_size: INSERT
    duration_s: 1.0
    camera: locked_off_hold
    light: "same scene key, practical highlight on hands/prop"
    sound: "touch cloth/hand SFX, music lifts"
    performance: "small precise gesture"
    transition: match_cut
    prompt_hint: "insert close-up of hands or prop, single motivated source"
    confidence: P
    evidence: ["reviews/heiress_ep02.md", "GDC-reference_pattern.ai_awarded_short_common.D02"]
    seed: true
  - function: reveal
    shot_size: MCU
    duration_s: 2.5
    camera: slow_push_in
    light: "key shift to warm or cold single tone"
    sound: "silence before hit, then swell (onset/dB로 검증)"
    transition: cut_on_movement
    confidence: P
    evidence: ["CR-AWARDED-2026:audio", "CR-AWARDED-2026:rhythm"]
    seed: true
  - function: turn
    shot_size: CU
    duration_s: 3.0
    camera: slow_push_in
    light: "motivated key, warm/cool split on face"
    sound: "silence beat then low swell"
    performance: "held gaze, small reaction"
    transition: cut_on_movement
    prompt_hint: "tight close-up, decisive emotional turn, single source contrast"
    confidence: P
    evidence: ["CR-AWARDED-2026:rhythm", "DES-31"]
    seed: true
  - function: button
    shot_size: CU
    duration_s: 1.5
    camera: locked_off_hold
    light: "same scene key, closing falloff"
    sound: "held silence or final low swell"
    performance: "reaction hold, gaze release"
    transition: hard_cut_to_black
    prompt_hint: "reaction close-up, ending hold or quick title card"
    confidence: P
    evidence: ["reviews/04_out-of-character__avaren.md", "DES-31"]
    seed: true
  - function: dual_rhythm
    shot_size: CU
    duration_s: 0.8
    camera: locked_off_hold
    sound: "cut on onset or held silence"
    performance: "micro-expression hold then short reaction beats"
    transition: hard_cut
    confidence: P
    evidence: ["CR-AWARDED-2026:rhythm", "GDC-reference_pattern.ai_awarded_short_common.D08"]
    seed: true
  - function: ecu_insert
    shot_size: ECU
    duration_s: 1.0
    camera: locked_off_hold
    light: "same scene key, reflected practical"
    sound: "cut on onset or held silence"
    performance: "eyes / mouth / hands micro-insert"
    transition: hard_cut
    prompt_hint: "extreme close-up eyes/mouth/hands, shallow DOF"
    confidence: P
    evidence: ["reviews/heiress_ep02.md", "GDC-reference_pattern.ai_awarded_short_common.D02"]
    seed: true
devices: [GDC-device.cold_open, GDC-device.delayed_reveal]   # GDK device 카드 id 참조
directives_extra: []             # 카드 외 추가 지시(선택)
optional_metrics: [wpm_over_video]   # 선택 지표는 밴드 판정 없이 optional_unmeasured로만 기록한다
do_not:                          # 각 항목은 strength: never(금지)로 해석; 기계 검출용 forbids는 선택
  - {text: "180도 축을 예고 없이 뒤집지 않는다", strength: never, confidence: P, evidence: ["GDC-genre.romance.D09", "DES-58"]}
  - {text: "모든 컷에 같은 색보정 LUT를 씌우지 않는다", strength: never, confidence: P, evidence: ["CR-AWARDED-2026:color", "GDC-reference_pattern.ai_awarded_short_common.D06"]}
qa_questions:                    # 감독·QA가 반드시 답하는 판단 질문
  - {text: "시청자는 첫 5초에 무엇을 알아야 하는가? (비밀 보유자·판돈·위협)", confidence: P, evidence: ["CR-AWARDED-2026:rhythm", "GDC-reference_pattern.ai_awarded_short_common.D02"]}
  - {text: "감정 전환마다 색온도/광원이 하나씩 바뀌는가?", confidence: P, evidence: ["CR-AWARDED-2026:color", "GDC-romance_concept.romance_fantasy.D02"]}
  - {text: "정체·감정 공개의 위치가 70–85%인가, 아니면 의도적 반전인가? (70–85%는 창작 가설 seed이며 코퍼스 측정값 아님)", confidence: I, origin: creative_hypothesis, evidence: ["seed:structure-turn-70-85", "GDC-romance_concept.romance_fantasy.D04"]}
  - {text: "침묵이 가장 중요한 곳에 배치됐는가? (최소 1회)", confidence: P, evidence: ["CR-AWARDED-2026:audio", "GDC-reference_pattern.ai_awarded_short_common.D07"]}
  - {text: "샷 크기 교대가 CU/MCU ↔ WS/insert로 이뤄지는가?", confidence: P, evidence: ["CR-AWARDED-2026:scale", "GDC-reference_pattern.ai_awarded_short_common.D02"]}
```

- **match 계약**: `match`의 축·값은 GPR(`genre_profile.py`)과 taxonomy(`taxonomy_v2.py`)에 존재하는 값만 쓴다. `subgenre`는 이 장르 요청의 GPR에 값이 없으므로 쓰지 않는다(`rofan`/`court_romance` 같은 비존재 값을 넣지 않는다). `format`은 `micro_drama`, `aspect`는 `r9_16`을 쓴다.
- **DES-20 원칙과의 관계**: DES-20 §4.6의 "수치는 반드시 `band` + `n`, 단일 목표값 금지"를 그대로 따른다. GDP의 `target`은 p50 기술 통계를 함께 보여 주는 참고값일 뿐 강제 목표가 아니며, 모든 밴드에 `band`·`n`·`source`·`cohort`를 필수로 둔다. 예외적으로 `constraint`가 있는 리듬/스케일 밴드는 DES-31 하한·상한이 우선한다(ASL ≤3.2s, `<2.5s` ≥35%, CU/MCU/ECU ≥35%, 5s 초과 ≤15%, CV ≥0.35, WS ≤30%, static 3연속 금지, DR10, J/L ≥25%). 충돌 시 DC-05가 검사한다.
- **규칙별 confidence/evidence 계약**: `color_light_notes`·`camera_vocab`·`sound_cues`·`subtitle_notes`·`structure`·`beats`·`do_not`·`qa_questions`의 **모든 항목은 객체**이며 `confidence`(O/P/I)와 `evidence`(비어 있지 않은 해소 가능 ID 목록: `CR-AWARDED-2026[:metric]`, `GAP-REPORT.md#gaps`, `GDC-*`, `DES-*`, `reviews/<id>.md`, `seed:<slug>`)를 필수로 가진다. 근거 없는 `O`는 금지하며, `seed:` 근거는 `confidence: I`(또는 `P`)와 함께만 쓴다. `cards`는 별도 목록으로 두고 `evidence_refs`는 카드 외 근거 목록을 둔다. `sound_cues`는 청취 불가(`audio: not listened`)를 전제로 악기·음색 주장을 금지하고 침묵 길이·dynamic_range_db·onset_rate_per_min·mean_db로 검증 가능한 단서만 쓴다. `structure.turn`·`qa_questions`의 `70–85%` 수치는 수상작 코퍼스 측정값이 아니라 `seed:structure-turn-70-85`([CRE] 가설)로 표기한다.
- **`profile_check.py` 계약**: 위치 `genre-kb/tools/profile_check.py`(테스트 `genre-kb/tests/test_profile_check.py`). 검증 항목: ① 스키마 필수 키·타입(위 모든 규칙 객체의 `confidence`∈O/P/I·비어 있지 않은 `evidence` 포함), ② `match` 축·값이 taxonomy/GPR 허용값인지, ③ `band[0] <= target <= band[1]`, ④ 모든 밴드에 `n>=1`·`source`·`cohort` 존재, ⑤ `status: evidence_backed`인 프로파일은 모든 밴드에 `n>=6`·해소 가능 `source`, ⑥ `evidence_refs`·`cards` 참조 존재(아래 해소 표), ⑦ `optional_metrics` 외 미측정 지표를 `bands`에 넣지 않았는지 — 판별 기준은 **DES-65 역분석 측정 가능 지표 고정 목록 15개**(`asl_s`, `frac_lt_2_5s`, `cuts_per_min`, `hook_first_15s_shots`, `hook_first_15s_asl`, `cu_share`, `mean_luma`, `mean_sat`, `mean_warmth`, `mean_motion_diff`, `static_ratio`, `silence_ratio`, `dynamic_range_db`, `onset_rate_per_min`, `wpm_over_video`)와 `optional_metrics=[wpm_over_video]`이며 `bands`의 키가 이 목록 밖이면 error다. ⑧ 비제약 밴드는 `corpus-profile.json`의 p25/p75 원값과 정확히 일치하도록 기계 대조(반올림 규칙 없음; 제약 절단은 `constraint` 필드가 있을 때만 허용). 초기 `romance_fantasy`는 `status: seed`이며 `evidence_backed` 승격은 위 조건 충족 후에만 한다.
- **evidence 해소 표(저장소 루트 기준, 테스트는 옵션으로 픽스처 분리)**:

  | evidence 패턴 | 해소 경로/규칙 | 테스트/오버라이드 |
  |---|---|---|
  | `GDC-<card>[.Dnn]` | `video-preproduction-skills/genre-cards/<card>.yaml` 존재; `.Dnn` 접미사가 있으면 해당 카드 directives의 `id`에 존재 | `--cards-dir DIR` |
  | `CR-AWARDED-2026[:metric]` | `docs/research/evidence/2026-12-16-awarded-corpus/corpus-profile.json` 존재(선택 `:metric`은 `metrics` 키 존재 확인) | `--corpus-profile PATH` |
  | `GAP-REPORT.md#gaps` | `docs/research/evidence/2026-12-16-awarded-corpus/GAP-REPORT.md` 또는 `gap-report-v1.json` 존재 | 위와 같은 evidence 디렉터리 옵션 `--evidence-dir DIR` |
  | `PILOT2-ROFAN-VS-OFFICE` | `docs/research/2026-12-01-genre-corpus-pilot2-rofan-vs-office.md` 존재 | `--evidence-dir` 내 동일 상대 파일 |
  | `REF-CORPUS-ROFAN-01..11` | `REF-CORPUS-ROFAN-\d{2}` 중 01..11만 허용, `docs/research/2026-12-01-genre-corpus-wave1.md` 존재를 배경 근거로 해소 | `--evidence-dir` |
  | `DES-<nn>[:section]` | `video-preproduction-skills/docs/design/<nn>-*.md` 존재 | 저장소 고정 |
  | `reviews/<id>.md` | `--reviews-dir`로 지정된 디렉터리의 `<id>.md` 존재 또는 리포지토리 evidence `reviews-summary.md`에 해당 id 등재 | `--reviews-dir DIR` |
  | `seed:<slug>` | `<slug>` 비어 있지 않고 `confidence`가 I 또는 P인 경우만 허용 | 픽스처 동일 |

  `--all`은 기본 저장소 evidence 경로로 위 표를 검사하고, 테스트는 `--corpus-profile`·`--evidence-dir`·`--reviews-dir`·`--cards-dir`로 임시 픽스처를 주어 저장소 밖 파일 없이 동일 계약을 검증한다. cwd가 `genre-kb`여도 경로는 저장소 루트(`Path(__file__).resolve().parents[2]`) 기준으로 해석한다.
- 새 프로파일 추가: `genre-kb/profiles/<id>.yaml` 작성 → `python3 genre-kb/tools/profile_check.py --all`.
- 프로파일의 수치 밴드는 **목표 강제값이 아니라 "참고 대역(descriptive band)"**이다. 컴파일러가 밴드를 벗어난 값을 제안할 때는 `override_reason`이 필요하다(§2.4).
- `status` 어휘는 `seed | evidence_backed | reviewed | deprecated`만 쓴다(`draft` 값은 만들지 않는다). 초기 상태는 `seed`이며 `evidence_backed`는 측정 근거·`n`·출처가 검증되었다는 뜻이고 인과적 성과 보증이 아니다.

### 2.2 컴파일러 CLI (`directing_compiler.py`)

위치: `video-preproduction-skills/scripts/directing_compiler.py`. 외부 호출 없음·결정적·오프라인.

```
python3 video-preproduction-skills/scripts/directing_compiler.py plan (--script SCR.md | --beats beats.json)
                          [--genre PROFILE_ID|REQUEST]    # 선택(프로파일 ID 또는 자유 요청 문장)
                          [--profile PROFILE_ID]          # 최우선 확정값
                          [--request "로맨스 판타지 90초 세로 드라마"]   # genre_profile.py 호출용
                          [--format micro_drama] [--aspect r9_16] [--duration 90]
                          [--gpr GPR.json] [--out DIRECTING_PLAN.json] [--json]
python3 video-preproduction-skills/scripts/directing_compiler.py check --plan DIRECTING_PLAN.json [--script SCR.md] [--json]
python3 video-preproduction-skills/scripts/directing_compiler.py profiles [--json]
```

- **`--genre`/`--request`/`--profile` 우선순위(결정적)**:

  | `--profile` | `--request` | `--genre` | 동작 |
  |---|---|---|---|
  | 값 | 임의 | 임의 | 해당 `profile_id` 확정 사용(없는 ID → `DC-01`) |
  | 없음 | 값 | 임의 | `genre_profile.build(--request)`로 GPR 생성 후 match 대조; `--genre`는 힌트로만 쓰고 GPR은 `--request` 기준 |
  | 없음 | 없음 | 값이 GDP `profile_id` | 해당 프로파일 확정 사용 |
  | 없음 | 없음 | 자유 문장 | `genre_profile.build(--genre)`로 GPR 생성 후 match 대조 |
  | 없음 | 없음 | 없음 | `DC-01 profile_missing` |

  `--genre`는 따라서 선택이며 수용 기준 명령처럼 `--profile`+`--request` 조합이 유효하다. `--format`/`--aspect`는 GPR format/aspect 값(`micro_drama`, `r9_16`)을 받는다.
- **`--beats` 입력 스키마**: `{"schema":"script-beats-v1","beats":[{id, t_start, t_end|duration_s, function, summary, dialogue_ko|dialogue_en, emotion, evidence}]}` (객체 정본). 맨 배열이나 스키마 불일치는 입력 오류 exit 2. `dialogue_ko`/`dialogue_en`은 선택이며 비어 있지 않으면 plan beat의 `has_dialogue: true`로 전파한다.
- **`profiles` 출력 스키마**: `{"schema":"genre-directing-profiles-v1","profiles":[{"profile_id":"romance_fantasy","title":"…","status":"seed","match":{"romance_concept":["romance_fantasy"],"genre":["romance","fantasy"],"format":["micro_drama"],"aspect":["r9_16"]},"profile_sha256":"…"}],"match_axes":["romance_concept","genre","format","aspect"]}`. `match_axes`는 해당 프로파일의 `match` 축 선언 순서다. 사람용 `--json` 없이도 같은 JSON을 stdout에 출력한다.

**동작 순서 (결정적).**

1. **프로파일 후보 결정**: 위 우선순위 표에 따라 확정한다. 자유 문장 → GPR facets로 `match` 축 대조: 지정 축 중 하나 이상 일치, 우선순위는 `match` 축 선언 순, 동치면 `profile_id` 사전순. 0개면 `DC-01 profile_missing` 실패(질문 목록 출력). 최상위 후보의 match 점수가 다른 후보보다 단독으로 높으면 그 후보를 확정 선택한다. 최상위 점수가 동률인 후보가 2개 이상이면 `open_questions`에 후보를 나열하고 `--profile` 확정을 요구하며 `profile_id` 사전순 top 후보를 기본값으로 선정하되 `ready:false`다.
2. **대본 비트 추출**:
   - `--beats beats.json`이 있으면 위 `script-beats-v1` 객체에서 `beats` 배열을 사용한다.
   - 없으면 `SCR.md` 마크다운에서 헤딩(`#`,`##`), 씬 표기(`SCENE`, `S1`, `[00:00]`), 대사 줄(`-`, `"..."`, `**...**`)을 파싱해 비트를 만든다. 각 비트의 `function` 분류는 결정적 키워드 규칙(예: 첫 1–2비트 → `hook`, 마지막 → `button`, `reveal/정체/드러/폭로` 키워드 → `reveal`, 신체 접촉·시선 교환 → `contact`, 갈등·반박 → `escalation`/`turn`)으로 하고, `confidence`를 기록한다.
   - 비트 수와 시간: `--duration 90`이면 기본 배분은 `hook 3s, escalation n×~8s, turn 6s, button 2s`를 비율로 스케일 조정한다(비트에 `duration_s`가 명시되면 명시값 우선). 배분은 **최대잉여법(Hamilton)**으로 결정한다: 각 비트 가중치 합으로 `duration_s`를 비례 배분 → 0.01초 단위 내림 → 잔여 0.01초 단위를 소수 잔여가 큰 순서, 동률이면 비트 순서대로 배분. 실제 컷 길이는 DES-31/포맷 제약과 프로파일 bands 안에서 배정한다.
   - 비트를 전혀 만들 수 없거나 비트 수 <3이면 `DC-02 beats_unparsed` 실패 + 최소 5개 비트를 요청한다.
3. **비트별 연출 선택** (각 비트에 대해 아래 결정을 순서대로):
   - `emotion_id`/`sg_rule`: 기존 `direction_matrix.py`의 샷 문법·통합 감정 매칭을 호출(import 또는 CLI)하고 비트 function/summary 텍스트로 후보를 고른다. 매칭 결과가 없으면 비트 function 기본 매핑(`hook→EMO-03/SG-07`, 그 외 `EMO-00/SG-00`)을 `confidence: I`, `source: fallback`으로 기록해 `DC-03` 누락을 막는다(결정적).
   - `shot_size`/`camera`/`transition`/`duration_s`/`sound`: ① 프로파일 `beats[function]` 기본값(없는 function은 fallback 매핑 `escalation→turn→contact→hook` 순으로 가장 가까운 기존 beat 사용, 사용한 fallback을 `source`에 기록) → ② DES-31 리듬 제약(드라마·9:16이면 ASL<=3.2s, `<2.5s`>=35%, CU/MCU/ECU>=35%, 5s 초과<=15%, CV>=0.35, WS<=30%, static 3연속 금지, DR10, J/L>=25%) → ③ 프로파일 bands 안에서 비트 수에 맞게 배분. 프로파일 beat에 없는 필드는 **fallback 체인 `escalation→turn→contact→hook`의 동일 필드값**으로 채우고 `source: fallback`을 기록한다. DC-03 필수 5필드(`shot_size`/`camera`/`duration_s`/`sound`/`emotion_id`)은 빈 문자열·null로 출하하지 않으며 끝내 없으면 `DC-03` error다.
   - `light`/`color`: 프로파일 color_light_notes·`light-color-matrix` 규칙 ID(있으면 `light_color_rule`로 참조). 비어 있으면 fallback beat의 동일 필드 또는 `"motivated single source"` 기본값+`source: fallback`.
   - `sound`: 프로파일 sound_cues + `sound-emotion-matrix` ID. GDP `button`·`ecu_insert`에도 `sound` 기본값이 있으므로 fallback 외에는 누락되지 않는다.
   - `performance`: `emotion-direction-matrix` / 프로파일 beats.performance; 없으면 fallback 체인 값.
   - `prompt_hint`: 부서 프롬프트엔지니어가 쓸 원자 단서(문장 1개); 없으면 fallback 체인 값.
   - 모든 결정에 `source`: `profile | card | rule:DES-31 | matrix:DSE-EMO-nn | fallback | override` 와 `confidence`(O/P/I)를 기록한다.
4. **부서 패킷**: `dept_packets`에 13개 부서(`production-director`, `story-writer`, `cinematographer`, `lighting-director`, `performance-director`, `film-editor`, `sound-designer`, `storyboard-artist`, `video-prompt-engineer`, `costume-designer`, `production-designer`, `assistant-director`, `production-qa`) 키를 모두 만들고 각 항목 `{rule, ref, beats:[...]}` 목록을 둔다. `genre_dir.py build`의 `DIR/<dept>.json`과 중복하지 않고 `plan`이 그 index를 참조(`gpr_ref`, `gdk_index_sha` 옵션)한다.
5. **충돌·미결**:
   - 충돌 해소 우선순위: `never`(금지) > `must` > `should` > `may`; 명시 사용자/감독 override > 보드 > 장르 프로파일 > 코퍼스 밴드 > 관행.
   - 해소 못 한 충돌·미확정 축은 `conflicts[]`·`open_questions[]`에 남기고 `ready:false`로 출하한다(진행 전 감독 `RUL` 필요). `ready:true`일 때만 게이트 통과.
   - **"결정적"의 의미**: 같은 입력(스크립트/beats, 프로파일 파일 해시, GPR, 옵션)이면 `generated_at`을 제외한 산출 JSON의 정규화 해시가 항상 같다. `generated_at`은 기록용 타임스탬프이며 동일성 비교·`profile_sha256`·`plan_sha256` 계산에서 제외한다.
   - **실패 시 동작**: `plan` 단계 1–2의 하드 실패(`DC-01`/`DC-02`)에서는 `--out`에 부분 plan을 쓰지 않고, stdout에 `{ok:false, codes:[{code,severity,message}], open_questions:[...]}` JSON을 출력하며 exit 2로 끝난다. `ready:false`는 정상 plan JSON을 쓰되 `open_questions[]`에 이유가 있어야 하며 exit 0, 이후 `check`가 `DC-09`를 낸다.
6. **출력** `DIRECTING_PLAN.json` (스키마 `directing-plan-v1`):

```json
{
  "schema": "directing-plan-v1",
  "generated_at": "2026-12-16T05:30:00",
  "profile_id": "romance_fantasy",
  "profile_sha256": "…",
  "plan_sha256": "…",
  "never_rules": [{"id": "DN-01", "text": "180도 축을 예고 없이 뒤집지 않는다", "strength": "never", "confidence": "P", "evidence": ["GDC-genre.romance.D09"], "forbids": []}],
  "gpr": {"axes": {"romance_concept": {"values": ["romance_fantasy"]}, "format": {"values": ["micro_drama"]}, "genre": {"values": ["romance","fantasy"]}, "aspect": {"values": ["r9_16"]}}, "route": "R-LIVE"},
  "format": {"id": "micro_drama", "aspect": "r9_16", "duration_s": 90},
  "ready": true,
  "rhythm_plan": {
    "asl_s": 2.6, "frac_lt_2_5s": 0.55, "cuts_target": 33,
    "frac_gt_5s": 0.10, "cv": 0.38, "cu_share": 0.45, "ws_share": 0.22,
    "static_streak_max": 2, "dr10_ok": true, "jl_cut_share": 0.27,
    "band_source": "profile.rhythm + DES-31 floor", "override_reason": null
  },
  "beats": [{
     "beat_id": "B01", "beat_ref": "PLT@v1.B01", "t_start": 0.0, "t_end": 3.0, "duration_s": 3.0,
     "function": "hook", "summary": "…", "has_dialogue": false, "emotion_id": "EMO-03", "sg_rule": "SG-07",
     "shot_size": "CU", "camera": "slow_push_in", "light": "motivated 3/4 warm key",
     "color": "warm +0.10, low-key 35 luma", "sound": "low drone, no music beat",
     "performance": "held breath, direct gaze", "transition": "hard_cut",
     "prompt_hint": "close-up, single warm motivated source, shallow DOF",
     "override_reason": null,
     "evidence": ["CR-AWARDED-2026:rhythm", "GDC-romance_concept.romance_fantasy.D03"],
     "source": "profile", "confidence": "P"
  }],
  "dept_packets": {"cinematographer": [{"rule": "…", "ref": "…", "beats": ["B01"]}]},
  "conflicts": [], "open_questions": [], "warnings": []
}
```

- `dept_packets`는 13개 부서 키를 모두 가지며, DC-06이 요구하는 필수 6개 부서(`cinematographer`, `lighting-director`, `performance-director`, `film-editor`, `sound-designer`, `video-prompt-engineer`)는 비어 있지 않은 목록이어야 한다. 나머지 7개 부서 키는 존재하되 해당 지시가 없으면 `[]` 허용.

### 2.3 검증기 `check` + 게이트 코드 `DC-01..DC-09`

`directing_compiler.py check --plan PLAN [--script SCR] [--json]`는 오프라인 검사 후 종료 코드 0(error 없음, warning만 있으면 0)/2(error 있음/입력 오류)와 JSON을 출력한다. 출력 스키마:

```json
{"ok": true, "codes": [{"code": "DC-05", "severity": "error", "message": "…", "beat_id": "B03"}]}
```

`beat_id`는 비트 단위 검사일 때만 포함한다. `plan_sha256`은 `generated_at`과 필드 자체 `plan_sha256`을 제외한 정규화 JSON의 SHA-256이며, plan JSON 최상위 `plan_sha256`과 `check` 출력 `plan_sha256`에 동일하게 기록한다.

| 코드 | 검사 | 차단 |
|---|---|---|
| `DC-01` | 프로파일을 못 찾음 또는 프로파일 스키마 위반 | error |
| `DC-02` | 대본에서 비트를 못 만들었거나 비트 수 < 3 | error |
| `DC-03` | 비트가 하나라도 `shot_size`/`camera`/`duration_s`/`sound`/`emotion_id`를 누락 | error |
| `DC-04` | `abs(sum(beats.duration_s) - format.duration_s) / format.duration_s > 0.05` | error |
| `DC-05` | `rhythm_plan` 또는 비트가 프로파일 밴드를 벗어나거나 DES-31 항목(`asl_s`≤3.2, `frac_lt_2_5s`≥0.35, `frac_gt_5s`≤0.15, `cv`≥0.35, `cu_share`≥0.35, `ws_share`≤0.30, `static_streak_max`≤2, `dr10_ok=true`, `jl_cut_share`≥0.25)을 위반했는데 계획/해당 비트에 `override_reason`이 없음 | error |
| `DC-06` | `dept_packets`에 필수 6개 부서가 없거나 그 목록이 비어 있음(13개 키 자체는 존재) | error |
| `DC-07` | `confidence: O/P`인데 `evidence`가 비어 있음 | warning |
| `DC-08` | `never` 금지 규칙과 충돌하는 지시가 있음 | error |
| `DC-09` | `ready:false`인데 `open_questions`가 비어 있음 | error |

- **`rhythm_plan` 산출식(비트에서 결정적 계산)**: `n = len(beats)`, `d_i = beat.duration_s`라 하면 ① `asl_s = mean(d_i)`, ② `frac_lt_2_5s = count(d_i < 2.5)/n`, ③ `frac_gt_5s = count(d_i > 5.0)/n`, ④ `cv = pstdev(d_i)/mean(d_i)`(모집단 표준편차, `mean==0`이면 0), ⑤ `cu_share = count(shot_size ∈ {ECU,CU,MCU,OTS})/n`, ⑥ `ws_share = count(shot_size ∈ {WS,EWS,WS/EIS})/n`, ⑦ `static_streak_max` = 연속 `camera ∈ {locked_off_hold,static,tripod_lock}` 비트 최대 길이, ⑧ `dr10_ok = all(b.shot_size ∈ {MCU,CU,ECU,OTS} for b in beats if b.has_dialogue)`(대사 메타 없으면 true), ⑨ `jl_cut_share = count(transition ∈ {j_cut,l_cut,jl_cut})/n`, ⑩ `cuts_target = n`(고정). `check`는 `rhythm_plan` 값이 비트에서 재계산한 값과 일치하는지도 검증한다.
- **DC-05 매핑표(이름 동일 밴드만 비교, 나머지는 DES-31 제약만)**:

  | `rhythm_plan` 키 | GDP `bands` 비교 | DES-31 제약 |
  |---|---|---|
  | `asl_s` | `asl_s` 밴드 | ≤3.2 (밴드는 이미 절단) |
  | `frac_lt_2_5s` | `frac_lt_2_5s` 밴드 | ≥0.35 |
  | `cu_share` | `cu_share` 밴드 | ≥0.35 |
  | `frac_gt_5s` | 없음(밴드 없음) | ≤0.15 |
  | `cv` | 없음 | ≥0.35 |
  | `ws_share` | 없음 — GDP `ws_insert_share` 밴드와 **비교 금지** | ≤0.30 |
  | `static_streak_max` | 없음 | ≤2 |
  | `dr10_ok` | 없음 | true |
  | `jl_cut_share` | 없음 | ≥0.25 |
  | `cuts_target` | 없음 | `cuts_target == len(beats)` |

  GDP 밴드가 있는 비트 단위 밴드(`cuts_per_min`, `hook_first_15s_shots`, `hook_first_15s_asl`, color/motion/audio 지표 등)는 `rhythm_plan`에 없으므로 `DC-05`는 `rhythm_plan` 키와 **동일 이름의 GDP 밴드만** 비교하고 나머지는 DES-31 제약만 검사한다. `override_reason`은 `rhythm_plan.override_reason` 또는 해당 `beat.override_reason` 중 하나로 충족한다.
- **`DC-08` `never` 데이터 표현**: GDP `do_not` 각 항목은 `strength: never`로 해석하며 compiler는 이를 plan `never_rules[{id, text, strength:"never", confidence, evidence, forbids}]`에 복사한다. `forbids`는 선택적 구조화 목록 `[{field, values}]`(예: `{field: "camera", values: ["whip_pan_reveal"]}`)이며, `DC-08`은 각 비트의 `field` 값이 `values`에 속하면 error를 낸다. `forbids`가 없는 서술형 금지 규칙은 `never_rules`에 기록만 하고 기계 판정하지 않는다(테스트는 `forbids`가 있는 합성 프로파일로 검출).
- `DC-05`의 `rhythm_plan` 검사는 `directing_compiler.py check`가 계획 JSON 단계에서 수행하는 사전 검사다. 보드 작성 후의 정본 리듬 검사는 기존 `drama_rhythm_lint.py`(P4/QA2, `04_board/index.csv` 대상)가 담당하며, 두 도구는 서로 대체하지 않는다(공식/입력이 다르면 `drama_rhythm_lint.py`가 우선).

### 2.4 밴드 이탈(override) 규칙

- 프로파일 밴드는 **참고 대역**이다. 밴드 또는 DES-31 제약을 벗어나려면 계획(`rhythm_plan.override_reason`) 또는 해당 비트(`beat.override_reason`)에 자유 문장 사유가 있어야 `DC-05`가 통과한다.
- 사용자가 명시한 제약("90초 세로, 대사 위주")은 프로파일보다 우선한다.
- 인과 주장 금지: `evidence`에는 측정 파일·DES·카드 ID만 적는다("이렇게 하면 수상한다" 금지).

### 2.5 보드·아티팩트 연동 (`DPLAN`)

- DES-03 아티팩트 인덱스에 `DPLAN`(= `DIRECTING_PLAN.json`, 소유 `production-director`, 작성 P2 → 소비 P3/P4, 경로 `02_bible/DIRECTING_PLAN.json`, 핀 문법 `DPLAN@v1`)을 추가한다. `cp2/stage_gate.py`의 `PREFIX_STAGE["DPLAN"] = "P2"`로 등록하되 기존 프로젝트 보호를 위해 `_stage_artifacts("P2")`는 `DPLAN` 파일이 있거나 `ledger.json.gate_strict == true`일 때만 검사하고 없으면 통과시킨다(필수화는 `gate_strict: true` 프로젝트만, DES-67 §2.3.4).
- **DPLAN 원장 등록(해시 검증 출처)**: `DPLAN`은 일반 아티팩트처럼 `cp2.ledger.Ledger.register("DPLAN", "02_bible/DIRECTING_PLAN.json", 1, consumes=[...])`로 `ledger.json.artifacts.DPLAN`에 등록한다(기존 `register`가 `path`·`sha256`·`version:1`·`status`를 기록하므로 `DPLAN@v1` 핀 = `artifacts.DPLAN[0]`의 `sha256`). `04_board/index-header.json`은 `DPLAN` 파일이 있으면 `"DPLAN": "DPLAN@v1"` 핀을 기록한다. `plan_check.py`는 `ledger.json.artifacts.DPLAN`의 최신 현재 항목(`status=current`, `path`, `sha256`, `version`)을 조회해 헤더 핀 버전(`DPLAN@vN`)과 실제 plan 파일 `sha256`(plan JSON의 `plan_sha256`이 아닌 파일 바이트 해시)을 대조한다. 원장에 DPLAN 항목이 없고 헤더에도 `DPLAN` 핀이 없으면 skip(exit 0, 경고 없음)이고, 핀은 있는데 원장 등록/파일/해시가 불일치하면 `DC-10`이다.
- 정본 경로는 `python3 video-preproduction-skills/scripts/plan_check.py --project ROOT --plan 02_bible/DIRECTING_PLAN.json [--json]`이며 ① 원장 `DPLAN` 핀·`sha256`·헤더 `DPLAN@vN` 일치, ② board `index.csv` 컷 수와 `rhythm_plan.cuts_target` 일치(±0), ③ board 각 행의 `beats`(`PLT@v.Bnn`)가 plan의 `beat_ref`/`beat_id` 집합으로 해석되는지(**버전 무관 매칭**: `@v\d+`를 제거한 `Bnn`/anchor 기준, 보드와 plan의 버전 핀 차이는 error가 아니라 `warnings[]`), ④ `format.duration_s`와 `runtime_s` 허용오차(±5%)를 교차 검증한다. 문제는 `DC-10`(board_plan_mismatch)로 보고한다.
- **종료 코드**: `plan_check.py`는 0(통과 또는 `DPLAN` skip), 1(`DC-10` 불일치, JSON `{ok:false, codes:[{code:"DC-10",...}]}`), 2(입력/파싱 오류). 다른 `check` 도구(오류 exit 2)와 달리 불일치 전용 1을 쓰는 이유는 보드-계획 교차 검증 전용임을 명시한다.
- 감독 콜시트에는 `DIRECTING_PLAN.json` 경로를 적는다.

## 3. 기존 자산과의 연결

| 자산 | 변경/사용 |
|---|---|
| `genre_profile.py` | 그대로 사용(컴파일러가 import). 프로파일 후보 facet 추출용. `format=micro_drama`, `aspect=r9_16` 확인. |
| `direction_matrix.py` | 그대로 사용(비트 텍스트 → `emotion_id`/`sg_rule` 제안). |
| `genre_dir.py build` | 변경 없음. `DIRECTING_PLAN.json`이 `gpr_ref`로 참조; 감독 콜시트에 plan 경로를 적는다. |
| `scripts/stage_bridge.py` (루트 공용) | `P1`·`P3` `mandatory_commands`에 넣지 않는다. 기존 `conditional_commands`(P0/ANIM)는 advisory emit으로 불변. DES-66/67 전용 조건부 게이트는 **별도 필드 `strict_gate_commands`**에 두어 `advance()`가 `ledger.json.gate_strict`가 `true`일 때만 실행하고 비영향(exit 2 포함)을 단계 완료 차단으로 기록한다(`false`/키 없음이면 `skipped`로 payload·결과에 표시하고 실행하지 않음). `gate_strict=false`이면 `DIRECTING_PLAN.json`이 없어도 `skipped`다. `gate_strict=true`이면 P1만 `skipped`(DPLAN은 P2 소유)이고, P2(`DPLAN` 부재)·P3(`DPLAN` 부재)·ANIM/QA4(strict 필수 산출물 부재)는 fail-closed로 차단한다(DES-67 §2.3.4). `stage_gate`/`LedgerView`는 `gate_strict`를 읽기만 하며 `cp2/ledger.py` 수정은 불필요(기존 `_save`가 최상위 키 보존). 상세는 DES-67 §2.3.4. `qa/test_stage_bridge.py` 회귀 유지(`ANIM mandatory_commands = verify --json` 불변). |
| `SKILL.md` | `S0b` 이후 "장르 연출 프로파일 컴파일" 한 단계를 추가: 대본/요청이 있으면 P1 진입 전 `directing_compiler.py plan` 실행, `ready:false`면 감독 질문 답을 받아 재실행. |
| 부서 SKILL.md (13종) | 13개 부서에 "연출 계획 소비" 1문단과 DES-67 §2.4 판단 체크리스트를 **한 배치에서 통합 편집**한다(DES-66 B6 단일 소유; DES-67은 내용 계약만 제공). |
| `genre-kb/profiles/` | 신규: `_schema.md`, `romance_fantasy.yaml` |
| `genre-kb/tools/profile_check.py`, `genre-kb/tests/test_profile_check.py` | 신규 GDP 검증기 + 테스트(`status: evidence_backed` 출처 존재 검증 포함) |
| `video-preproduction-skills/genre-cards/romance_concept.romance_fantasy.yaml` | 수정(근거·지시 보강; `gdk_build.py --check` 통과) |
| `video-preproduction-skills/docs/design/03-artifact-index.md` | 수정: `DPLAN` 아티팩트 행 추가 |
| `video-preproduction-skills/scripts/cp2/stage_gate.py` | 수정: `DPLAN` 접두사 P2 매핑, 존재 시에만 검사, `gate_strict`는 DES-67 소유 |
| `video-preproduction-skills/scripts/plan_check.py` | 신규: P4 보드 ↔ plan 교차 검증 |
| `video-preproduction-skills/docs/design/STATUS.md` | `python3 scripts/design_doc_status_check.py index`로 갱신 |

## 4. 로맨스 판타지 프로파일 초기 데이터 근거

- **상태**: 초기 파일은 `status: seed`다. `evidence_backed`는 모든 밴드에 `n>=6`·해소 가능한 출처가 있고 `optional_metrics` 외 미측정 지표가 `bands`에 없을 때만 `profile_check.py`를 통과해 승격한다(`draft` 값은 쓰지 않는다).
- **수치 밴드**: DES-65 수상작 코퍼스 20편(1280×540~1920×804, aspect 1.778~2.388 — 16:9 10편 + 2.327~2.388:1 10편, 3.4~7.2분)의 2026-12-16 측정 median/p25–p75(`CR-AWARDED-2026`, `corpus-profile.json`)을 기계 복사하고, `format=wide/16:9 단편`과 목표 `9:16 마이크로드라마(79.5~89.0초)`의 차이를 반영해 DES-31 리듬 하한·상한으로 절단한다. `asl_s` 상한 3.2, `cu_share` 하한 0.35만 제약 절단이며 나머지는 p25–p75 원값(4자리)이다. `wpm_over_video`는 DES-66/67 `optional_metrics` 고정 지표라 `bands`에 넣지 않는다(corpus n=20 median 50.9 [28.48–70.83] vs own n=6 81.25 [72.8–90.15]는 `corpus-profile.json`·`GAP-REPORT.md` 참고값이며, `DQP-08` 밴드 판정은 합성 프로파일 테스트로만 검증한다 — DES-67 §2.2).
- **로판 근거의 한계(파일럿2)**: `docs/research/2026-12-01-genre-corpus-pilot2-rofan-vs-office.md`는 로판 8 vs 오피스 8에서 가족오류 보정 후 유의한 장르 특징이 없다(최저 p=0.15; 후보 3개는 순열 기준 우연 범위). 카메라 움직임 판독은 κ=0.60으로 **P-14에 따라 후보 근거로 쓰지 않는다**. 따라서 `REF-CORPUS-ROFAN-01..11`은 배경 가설 참고(통계적 확정 아님·개별 밴드 수치의 직접 출처 아님)이며, 카메라 이동 관련 `camera_vocab`(`lateral_track`, `whip_pan_reveal`, `in_camera_seam`)은 `confidence: I` + `seed:`/`DES-21:P-14`로만 둔다.
- **연출 규칙**: 기존 `GDC-romance_concept.romance_fantasy`(5개) + `GDC-genre.romance`(9개) + `GDC-genre.fantasy` 지시 + `GDC-reference_pattern.ai_awarded_short_common`(기존 VLM 표본 카드, 수치 덮어쓰지 않음) + 수상작·자사 리뷰에서 반복 관측된 문법으로 채운다. 리뷰 §10 반복 관측 매핑: 장면별 단일 색온도·실용광 키·장소별 색 분리 → `color_light_notes`, 정지 클로즈업 미세표정·접촉 전 긴장 → performance/체크리스트, 눈·입·손 ECU 인서트 → `beats.ecu_insert`, 리빌 전 침묵·onset/dB/다이내믹스 → `sound_cues`, 엔딩 빠른 몽타주/타이틀 카드 → `structure.button`, 이중 리듬(롱홀드+단샷) → `beats.dual_rhythm`, 자막/캡션(리뷰 21/26편) → `subtitle_notes` 및 `caption-direction`/`GDC-romance_concept.romance_fantasy.D05` 위임. 각 규칙은 `confidence`와 `evidence`를 가진다(근거 없는 `O` 금지).
- **카드 수정**: `romance_concept.romance_fantasy.yaml`의 지시 `evidence`에는 `CR-AWARDED-2026`, `GDC-reference_pattern.ai_awarded_short_common.D0n`, `DES-31`처럼 해소 가능한 ID 문자열을 비어 있지 않은 목록으로 넣는다. 수정 후 `python3 video-preproduction-skills/scripts/gdk_build.py --check`가 0 error로 통과해야 한다.
- **판단 질문**: §2.1 `qa_questions`는 `production-director`가 P1 Direction Brief Lock에서 답한다. 답이 비면 `open_questions`로 올라간다.

## 5. 파일별 변경 계획

| 배치 | 대상 파일 | 유형 | 내용 |
|---|---|---|---|
| B1 | 이 문서 `docs/design/66-script-to-directing-compiler.md` | 신규 | 설계 정본 |
| B2 | `genre-kb/profiles/_schema.md`, `genre-kb/profiles/romance_fantasy.yaml` | 신규 | GDP 스키마 + 로판 프로파일(`status: seed`) |
| B3 | `genre-kb/tools/profile_check.py`, `genre-kb/tests/test_profile_check.py` | 신규 | GDP 검증기(밴드 순서·n·source·evidence_backed 출처 검증) + 테스트 |
| B4 | `video-preproduction-skills/scripts/directing_compiler.py`, `video-preproduction-skills/tests/test_directing_compiler.py` | 신규 | `plan`/`check`/`profiles` + 픽스처·결정적 해시 테스트 |
| B5 | `video-preproduction-skills/genre-cards/romance_concept.romance_fantasy.yaml` | 수정 | 지시 추가·근거 보강(`CR-AWARDED-2026`·`GDC-reference_pattern...` 참조, `gdk_build --check` 통과) |
| B6 | `SKILL.md`, 부서 SKILL 13종 | 수정 | 컴파일러 진입 + 13개 부서 "연출 계획 소비" 1문단 + DES-67 §2.4 판단 체크리스트 통합 편집(단일 배치·단일 소유) |
| B7 | `scripts/stage_bridge.py`, `qa/test_stage_bridge.py` | 수정 | 기존 `conditional_commands` advisory 유지, P1/P3 전용 `strict_gate_commands` 추가, `gate_strict: true`만 실행(부재 시 P3/ANIM/QA4 fail-closed, P1만 skip). gate_strict false/키 없음 회귀 + true 차단 + ANIM 불변 테스트 |
| B8 | `video-preproduction-skills/scripts/plan_check.py`, `video-preproduction-skills/tests/test_plan_check.py` | 신규 | 경로 정본. `DPLAN` 원장 등록(`artifacts.DPLAN` sha256)·헤더 핀·`cuts_target`·board beats 버전 무관 매칭·런타임 ±5% 교차 검증(`DC-10` exit 1, 입력 오류 2, skip 0) + 테스트 |
| B9 | `video-preproduction-skills/docs/design/03-artifact-index.md`, `video-preproduction-skills/scripts/cp2/stage_gate.py` | 수정 | `DPLAN` 아티팩트 행/`PREFIX_STAGE` P2 매핑(파일 또는 gate_strict true일 때만 검사). `LedgerView.gate_strict` 읽기는 DES-67 B7 |
| B10 | `video-preproduction-skills/docs/design/STATUS.md` | 수정(자동) | `python3 scripts/design_doc_status_check.py index` |

## 6. 수용 기준

1. `python3 genre-kb/tools/profile_check.py --all`가 0으로 통과한다(`romance_fantasy.yaml` 포함; 규칙별 `confidence`/`evidence`·`cards`·`evidence_refs` 해소, `bands` 원값 대조, `status: evidence_backed` 밴드의 출처 존재·`n>=6` 검증 포함; evidence 해소 표의 경로 규칙과 `--corpus-profile`/`--evidence-dir`/`--reviews-dir`/`--cards-dir` 픽스처 옵션 구현).
2. `python3 video-preproduction-skills/scripts/directing_compiler.py plan --request "로맨스 판타지 90초 세로 드라마" --profile romance_fantasy --script <fixture> --format micro_drama --aspect r9_16 --duration 90 --out plan.json`이 `ready:true` 계획을 만들고 `python3 video-preproduction-skills/scripts/directing_compiler.py check --plan plan.json --json`이 `{ok:true, codes:[]}`·exit 0으로 통과한다. `--genre`는 선택이며 `--profile`> `--request`> `--genre` 우선순위 표를 따른다. 같은 입력 2회 실행 시 `generated_at`·`plan_sha256` 제외 정규화 해시가 같고 plan/check의 `plan_sha256`이 일치한다.
3. 픽스처에서 비트 누락·시간 합 불일치(±5% 초과)·`never` 충돌(`forbids` 구조화 규칙)·`ready:false` 무질문·DES-31 위반 무override를 각각 `DC-03/04/08/09/05`로 검출하고 `check` JSON 스키마(`ok`/`codes[{code,severity,message,beat_id?}]`/`plan_sha256`)와 exit 2를 반환한다. `plan`의 `DC-01/DC-02` 하드 실패는 부분 plan을 쓰지 않고 오류 JSON+exit 2다. GDP `beats` 누락 필드는 fallback 체인으로 채워져 정상 계획이 `DC-03`을 통과한다.
4. `python3 video-preproduction-skills/scripts/directing_compiler.py profiles`가 `genre-directing-profiles-v1` JSON(프로파일 목록·match 축·`profile_sha256`)을 출력하고, CLI `--format`/`--aspect`가 `micro_drama`/`r9_16` 어휘만 사용한다. `--beats`는 `script-beats-v1` 객체만 받는다.
5. 테스트: `python3 -m pytest video-preproduction-skills/tests/test_directing_compiler.py video-preproduction-skills/tests/test_plan_check.py genre-kb/tests/test_profile_check.py -q` 통과(무근거 O·`cards` 누락·`seed:` 근거 confidence 불일치·0값 `size_mix` 키 생략 파생식·`rhythm_plan`/DC-05 매핑·`forbids` never 충돌 픽스처 포함).
6. `SKILL.md`에 컴파일러 호출 단계가 명시되고, **부서 SKILL 13종 전수**에 `DIRECTING_PLAN.json` 소비 문단과 판단 체크리스트 참조가 반영된다(13/13; 기계 검증 스크립트 또는 테스트로 확인). `production-qa/SKILL.md`는 DES-66 B6 체크리스트를 먼저 넣고 DES-67 B9 DQP 절차를 이어서 추가한다(단일 편집 순서).
7. `python3 -m pytest qa/test_stage_bridge.py -q` 통과: 기존 `conditional_commands`(P0/ANIM)는 advisory emit으로 남고, `DIRECTING_PLAN.json`이 없거나 `ledger.json`에 `gate_strict` 키가 없는 프로젝트에서 P1/P3가 깨지지 않고 `strict_gate_commands`는 `skipped`이며 실행되지 않는다. `gate_strict: true`일 때만 `strict_gate_commands` 실패(exit 2 포함)가 단계 완료를 막고 `ANIM mandatory_commands = verify --json` 불변이다.
8. `python3 video-preproduction-skills/scripts/gdk_build.py --check`가 0 error로 통과하고, 수정된 카드 `evidence` 목록이 비어 있지 않으며 ID 형식(`CR-*`/`GDC-*`/`REF-*`/`DES-*`)을 쓴다.
9. `python3 video-preproduction-skills/scripts/plan_check.py`가 원장 `DPLAN@v1` 등록(`artifacts.DPLAN[].sha256`)·헤더 핀·`cuts_target`·보드 `beats` 버전 무관 참조·런타임 ±5% 교차 검증을 수행하고, `DPLAN` 없는 프로젝트는 skip(exit 0), 불일치는 `DC-10` exit 1, 입력 오류는 exit 2를 낸다.
10. `03-artifact-index.md`에 `DPLAN` 행이 있고 `stage_gate.stage_of_artifact("DPLAN") == "P2"`이며 기존 프로젝트의 P2 판정을 깨지 않는다(파일 또는 `gate_strict:true`일 때만 검사, `LedgerView.gate_strict` 읽기).
11. `python3 qa/run_gates.py --quick`와 `python3 scripts/design_doc_status_check.py check`가 통과한다.

## 7. 범위 밖

- 영상·이미지 생성 호출, 유료 API, 외부 전송
- 장르 카드 146장 전면 재작성(로판 관련 카드만 보강)
- 대본 자동 창작(컴파일러는 제공된 대본/비트를 구조화할 뿐)
- 수상 원인 인과 주장

## 8. 한계·위험

- 비트 함수 분류는 결정적 키워드 기반이라 오분류 가능 → `confidence` 기록 + 감독 검토(`qa_questions`)로 보완.
- 수상작 코퍼스는 1280×540~1920×804(16:9 10편 + 2.327~2.388:1 10편), 3.4~7.2분 단편 → 로판 9:16 마이크로드라마 밴드는 DES-31 하한과 수상작 실측 p25–p75로 초기 `status: seed`를 둔다. 기존 로판 코퍼스(`REF-CORPUS-ROFAN-01..11`)는 파일럿2에서 유의성 없음·카메라 κ=0.60(P-14)으로 확인되어 **배경 가설 참고(통계적 확정 아님)**로만 쓰며 "교차 보정" 근거가 아니다.
- 기존 `reference_pattern.ai_awarded_short_common` 카드(VLM 3구간 표본, ASL p50 2.742)와 DES-65 프레임 스트림 측정(ASL p50 2.88)은 방법론이 달라 수치를 합치지 않는다. GDP는 두 근거를 병기하고 기존 카드 수치를 덮어쓰지 않는다.
- 프로파일 수치를 "합격 기준"으로 오용하지 않도록 `check`는 밴드 이탈을 error가 아니라 override 사유 요구로 처리한다.
- 리뷰는 오디오를 청취하지 않았으므로(`audio: not listened`) 악기·음색·편곡 주장은 할 수 없다. GDP `sound_cues`는 침묵 길이·dB·다이내믹스·onset 같은 측정 단서로 제한하고, 구체 악기 서술은 제거했다.
- `stage_bridge` 강제는 `gate_strict` 프로젝트에만 켜므로 기본 상태에서는 안내가 실행되지 않아 감독이 무시할 수 있다(의도된 기존 프로젝트 보호; DES-67 §2.3.4).
