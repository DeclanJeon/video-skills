# DES-104 — 입체 캐릭터 페르소나 · 프로바이더 공용 보이스 디자인 · 에피소드 전수 에셋 감사 · 범용 연재 떡밥/꼬리물기 서사 엔진

- **문서 ID:** `DES-104` · **버전:** `r1` · **작성일:** 2026-12-26
- 상태: `active`
- **상위/연계 계약:** [DES-17](17-episodic-serial-contract.md) · [DES-22](22-voice-music-vfx-design-contract.md) · [DES-63](63-previs-pill-character-drift-and-reverse-analysis.md) · [DES-70](70-story-core-and-script-to-directing-handoff.md) · [DES-72](72-story-structure-profiles-and-craft-references.md) · [DES-76](76-native-audio-default-voice-extraction-and-non-silent-video-contract.md) · [DES-97](97-story-craft-voice-cliche-and-lint-hardening.md) · [DES-99](99-preprod-95pct-mastery-metaphor-ensemble-floorplan-and-sheet-annotations.md) · [DES-100](100-frame-driven-rough-preprod-mode.md) · [DES-102](102-acting-knowledge-dbs-auto-planner-and-model-fit-qa.md) · [DES-103](103-three-checkpoint-autonomy-and-end-to-end-wiring.md)
- **적용 부서:** `story-writer`, `character-designer`, `sound-designer`, `production-director`, `production-qa`, `video-skills`(오케스트레이터)

---

## 1. 목적 및 해결 과제

기존 `video-skills`는 단일 회차의 비트·갈등(`DES-70`/`97`/`99`), 연기·FACS(`DES-101`/`102`), 러프 프레임 주도 제작 및 3대 체크포인트 자율 주행(`DES-100`/`103`)까지 고도화되었으나, **시청자가 다음 회차를 손꼽아 기다리며 정주행하게 만드는 4대 핵심 제작 축**에 구조적 공백이 남아 있다.

1. **입체 캐릭터 & 관계 케미스트리 공백:** 겉모습/위장(Mask) vs 본질(True Self), 내부 모순적 집착(현실적 생존 목표 vs 참지 못하는 호기심/전문성), 부모·혈통 비밀 계보, 권력·매력·지식의 비대칭 관계 진화를 구조화하는 스키마와 검증기가 없다.
2. **프로바이더 공용 보이스 디자인 공백:** `voice-design.md`가 사람용 마크다운 표에 머물러 있어, ElevenLabs(`creative_design_voice`)·Fish Audio·Typecast·영상 모델 Native(Seedance/Veo/Kling) 등 **어떤 보이스/영상 프로바이더가 받아도 동일한 목소리를 그대로 생성할 수 있는 정규 명세 + 컴파일러**가 없다.
3. **에피소드별 에셋 전수 추출·상속·검수 공백:** 각 화 대본(`epNN/01_story/SCR.md`)에 등장하는 인물·외형 변형(분장/민낯/의상)·장소·핵심 소품을 자동 추출해 `00_season_bible` 상속분과 `epNN` 신규분을 분리하고, 100% 생성·기준 이미지·시각 QA 통과를 자동 확인하는 감사기가 없다.
4. **범용 연재 떡밥·점진 회수·꼬리 물기 알고리즘 공백:** 사극·추리·판타지·로맨스·스릴러·SF·웹드라마 등 **장르 불문**으로 ① 다층 떡밥 시간지평(단기/중기/장기) + 점진 단서(`clue_beats`) 스케줄링 ② 개별 사건 → 상위 음모 수렴 DAG ③ 인과적 꼬리 물기(`payoff → unintended_fallout → next_ep_hook`) ④ 4자 지식 비대칭(시청자/주인공/상대역/흑막)과 호기심 밀도 곡선을 결정론적으로 설계·채점하는 엔진이 없다.

---

## 2. 축 1 — 입체 캐릭터 페르소나 & 관계 케미 엔진 (`CP01`–`CP04`)

### 2.1 `CHR-nn.md` 확장 구조화 블록 (`## persona-architecture`, JSON)
기존 `## anchor`(외형 불변, B3 원문 복사)는 건드리지 않고, 주·조연 캐릭터에 아래 구조화 JSON 섹션을 추가한다(하위 호환: 구 `CHR` 문서 미존재 시 info/warning만).

```json
{
  "surface_mask": {
    "public_role": "평범하고 눈에 띄지 않는 하녀/실무자",
    "concealment_method": "의도적으로 주근깨 분장·무표정으로 미모와 실력을 숨김",
    "survival_goal": "2년만 조용히 버티고 원래 일상으로 돌아가기"
  },
  "true_core": {
    "hidden_capabilities": ["독극물·약초 감별", "현장 미세 단서 추리", "독 내성"],
    "irresistible_obsession": "희귀 독과 풀리지 않는 이상 현상을 보면 생존 목표를 잊고 끼어듦",
    "blind_spot": "타인의 호의·로맨스 신호 및 정치적 파장을 과소평가함"
  },
  "internal_paradox": {
    "pole_a": "조용히 살아남고 싶은 현실주의",
    "pole_b": "진실·독·호기심을 못 참는 탐구 본능",
    "story_ignition_rule": "매 화 사건은 pole_b가 pole_a를 뚫고 튀어나오면서 시작된다"
  },
  "lineage_secrets": [
    {
      "id": "LIN-01",
      "fact": "친부는 궁의 핵심 군사·장기 고수, 친모는 그를 이기는 바둑 고수",
      "audience_reveal_ep": "EP04",
      "protagonist_knows": true,
      "partner_knows_ep": "EP08",
      "foreshadow_id": "FS-L01"
    }
  ],
  "state_variants": [
    {"variant_id": "disguised_daily", "label": "주근깨 분장·하녀복", "ref_image": "02_bible/refs/CHR-01-disguised.png", "default": true},
    {"variant_id": "true_face_banquet", "label": "분장 제거 민낯·예복", "ref_image": "02_bible/refs/CHR-01-trueface.png", "trigger_ep": "EP05"}
  ],
  "chemistry_tracks": [
    {
      "partner": "CHR-02",
      "asymmetry_hook": "상대의 절대적 미모·지위가 주인공에게만 전혀 안 통함",
      "stages": [
        {"ep_range": "EP01-EP02", "stage": "suspicion_and_curiosity", "temperature": 2},
        {"ep_range": "EP03-EP05", "stage": "reluctant_accomplices", "temperature": 4},
        {"ep_range": "EP06-EP09", "stage": "protective_trust", "temperature": 7},
        {"ep_range": "EP10-EP12", "stage": "unspoken_devotion_under_crisis", "temperature": 9}
      ]
    }
  ]
}
```

### 2.2 캐릭터 페르소나 린트 규칙 (`character_persona_lint.py`, `CP01`–`CP04`)
| 코드 | 심각도 | 검사 내용 |
|---|---|---|
| `CP01` | warning | 주연(`protagonist`/`deuteragonist`)에 `surface_mask` 또는 `true_core`·`internal_paradox`가 누락되어 평면 캐릭터로 작성됨 |
| `CP02` | warning | `state_variants`(변장/민낯/부상/변신 등)가 선언됐으나 해당 변형의 `ref_image` 경로가 누락되거나 파일이 없음 |
| `CP03` | warning | `lineage_secrets`가 `series-narrative-graph.json`의 `foreshadow` ID와 연결되지 않아 사문화됨 |
| `CP04` | warning | 2인 이상 주연 시리즈인데 `chemistry_tracks`에 비대칭 역학(`asymmetry_hook`) 또는 2단계 이상 온도 진화(`temperature` 변화)가 없음 |

---

## 3. 축 2 — 프로바이더 공용 보이스 디자인 명세 & 컴파일러 (`VD01`–`VD04`)

### 3.1 정규 보이스 디자인 파일 (`02_bible/voices/VOC-nn.voice-design.json`)
어떤 보이스/영상 프로바이더가 읽더라도 동일한 음색·연령감·질감·리듬·감정 변조를 재현할 수 있도록 단일 진실 원천(SSOT) JSON을 정의한다.

```json
{
  "format": "voice-design/1",
  "voc_id": "VOC-01",
  "character_ref": "CHR-01@v1",
  "language": "ko",
  "accent_dialect": "표준 서울어, 사극톤 과장 없는 건조하고 명료한 어조",
  "demographics": {"gender_presentation": "female", "apparent_age_range": "17-20"},
  "acoustics": {
    "register": "low_mezzo_alto",
    "f0_hz_range": [195, 245],
    "timbre_tags": ["dry", "crisp", "lightly_husky", "unhurried"],
    "resonance": "chest_forward_neutral",
    "breathiness": "low",
    "roughness": "subtle"
  },
  "delivery": {
    "baseline_wpm_ko": 250,
    "baseline_wpm_en": 145,
    "cadence": "짧고 단정적인 평서문, 감탄사 절제, 독백 시 살짝 빨라짐",
    "sentence_ending_habit": "끝음을 올리지 않고 담담히 내려 닫음",
    "nonverbal_quirks": ["흥미로운 독을 볼 때만 미세한 들숨과 낮은 코웃음", "귀찮을 때 짧게 끊는 한숨"]
  },
  "emotion_modulation": {
    "baseline_guarded": {"pitch_shift": "0st", "pace": "steady", "volume": "soft_mid"},
    "obsessed_curiosity": {"pitch_shift": "+1.5st", "pace": "fast_clipped", "volume": "bright_mid"},
    "crisis_deduction": {"pitch_shift": "-1st", "pace": "sharp_deliberate", "volume": "firm"},
    "forbidden_ceiling": "히스테릭한 고음 비명, 애교 섞인 과장된 콧소리 금지"
  },
  "prohibitions": ["실존 성우·배우 모방 금지", "과도한 애니풍 고음 금지"],
  "audition_lines": {
    "neutral": "이 가루는 백분이 아니라 연분입니다. 아이가 들이마신 순간 이미 늦었어요.",
    "obsessed": "잠깐, 이 미세한 쓴맛… 서역산 투구꽃 뿌리를 저온에서 우려낸 건가?",
    "crisis": "지금 그 찻잔을 내려놓지 않으면, 오늘 밤 후궁 전체가 뒤집힐 겁니다."
  },
  "provider_seed_assets": {
    "elevenlabs_voice_id": null,
    "fish_audio_ref_id": null,
    "typecast_actor_id": null,
    "extracted_wav_path": null
  }
}
```

### 3.2 프로바이더별 컴파일러 (`video-preproduction-skills/scripts/voice_design_compiler.py`)
단일 `VOC-nn.voice-design.json`에서 4대 프로바이더용 입력을 결정론적으로 컴파일한다:
1. **`elevenlabs`**: `creative_design_voice` 규격(`voice_description`: 영문 20–1000자 음향·질감·연령·리듬·억양 묘사, `sample_text`: 100자 이상 대표 시험 대사 3종 합본)
2. **`fish_audio`**: 레퍼런스 클론/TTS용 `reference_script` + 감정/호흡 태그 + 목표 `F0` 메타
3. **`typecast`**: `actor_query`(성별·연령·음역·톤 필터), `emotion_preset` 매핑, `tempo`/`pitch` 안전 범위(`pitch != -3` 준수)
4. **`native_video` (`seedance`/`veo`/`kling`)**: 영상 모델 B3/B6에 바로 주입되는 한/영 보컬 앵커 문장(기존 `acting_planner.py`의 `_load_character_profiles()`가 `VOC-nn.voice-design.json`을 최우선 읽도록 연동!)

### 3.3 보이스 디자인 린트 (`VD01`–`VD04`)
| 코드 | 심각도 | 검사 내용 |
|---|---|---|
| `VD01` | error | 대사 있는 `CHR-nn`에 대응하는 `VOC-nn.voice-design.json` 누락 또는 필수 음향 필드(`f0_hz_range`, `timbre_tags`, `apparent_age_range`) 누락 |
| `VD02` | warning | `audition_lines`(neutral/peak/crisis 3종) 누락 또는 ElevenLabs 최소 길이(100자) 미달 |
| `VD03` | warning | 같은 씬에 등장하는 두 주연 `VOC`의 `f0_hz_range` 중심값이 `<= 25Hz`로 겹치고 `timbre_tags` 차별화가 부족함(화자 구별성 위험) |
| `VD04` | error | `prohibitions`에 실존 인물·성우 모방 금지 누락 또는 `voice_description`에 실존 배우/성우 이름 포함 |

---

## 4. 축 3 — 에피소드별 에셋 전수 추출 · 시즌 상속 · 자동 검수 (`EA01`–`EA05`)

### 4.1 에피소드 에셋 감사기 (`video-preproduction-skills/scripts/episode_asset_audit.py`)
1. **자동 추출 (`scan`):** `epNN/01_story/SCR.md` + `PLT.md` + `CHR-*.md#persona-architecture`에서 해당 화에 실제로 등장·언급되는 모든 엔티티를 전수 추출한다:
   - 등장인물(`CHR-*`) 및 그 화에 등장하는 **외형 상태 변형(`state_variants`: 분장/민낯/예복/부상)**
   - 씬 헤더 및 지문의 모든 장소(`LOC-*`)
   - 대사·지문에서 반복/결정적 역할을 하는 핵심 소품(`PRP-*`, 예: 서신, 독약병, 바둑판, 비녀)
   - 대사 화자별 보이스 명세(`VOC-*.voice-design.json`)
2. **시즌 상속 vs 에피소드 신규 분리 (`reconcile`):**
   - `10_시리즈/<series>/s<N>/00_season_bible/`이 존재하면 고정 `CHR`/`LOC`/`PRP`/`VOC`와 승인된 기준 이미지를 자동 상속(`inherited_from: "00_season_bible"`).
   - `epNN`에 처음 등장하는 신규 인물·장소·소품·변장 변형만 `epNN/02_bible/` 신규 생성 큐(`missing_to_create`)로 자동 산출하고 `bible-inventory.json`을 자동 동기화한다.
3. **100% 검수 게이트 (`audit`, `CP-PRE` 연동):**
   - 모든 추출 엔티티에 대해 ① 바이블 `.md` 존재 ② 기준 이미지(`.png`) 존재 + 최소 해상도(`>=512px`) ③ `consistency_gate` `ref_matches` 또는 `face_gate` 통과 ④ `VOC` 보이스 명세 존재를 전수 검사하고 결과를 `CP-PRE` 체크포인트 카드(`scripts/checkpoint_report.py --phase pre`)에 직결한다.

### 4.2 에피소드 에셋 감사 린트 (`EA01`–`EA05`)
| 코드 | 심각도 | 검사 내용 |
|---|---|---|
| `EA01` | error | `SCR.md`에 등장하는 화자·장소·핵심 소품이 `bible-inventory.json` 및 `02_bible/`에 누락됨 |
| `EA02` | error | `bible-inventory.json` 등록 에셋 중 기준 이미지(`02_bible/refs/` 또는 `00_season_bible/refs/`)가 없는 항목 존재 |
| `EA03` | warning | 해당 에피소드 `trigger_ep`에 해당하는 `CHR` `state_variants`(분장 해제/변신 등) 전용 기준 이미지 누락 |
| `EA04` | warning | `00_season_bible`의 고정 에셋 SHA가 `epNN` 상속본과 불일치(시즌 일관성 드리프트) |
| `EA05` | warning | 에셋 기준 이미지는 존재하나 시각 QA(`ref_matches` / `face_gate`) 통과 기록이 없음 |

---

## 5. 축 4 — 범용 연재 떡밥 · 점진 회수 · 꼬리 물기 서사 알고리즘 (`NA01`–`NA10`)

장르를 가리지 않고 **어떤 드라마·추리·판타지·로맨스·스릴러·SF 대본이라도 중독성 있는 연재 구조로 설계·검증**할 수 있도록 5대 범용 법칙을 데이터 구조(`series-narrative-graph.json`)와 결정론적 알고리즘(`video-preproduction-skills/scripts/narrative_arc_engine.py`)으로 구현한다.

### 5.1 5대 범용 서사 알고리즘

1. **3계층 떡밥 시간지평 (Multi-Horizon Foreshadowing Ledger)**
   - 모든 떡밥은 3개 시간지평 중 하나를 가진다:
     - `short` (1–2화 내 회수: 즉각적 카타르시스·지능/능력 입증)
     - `mid` (3–5화 내 회수: 중간 반전·소규모 사건의 진짜 배후·관계 전환)
     - `long` (6–12화/시즌 말 회수: 주인공 출생·신분 비밀·파트너 정체·거대 내전/음모)
   - **점진 단서 스케줄러 (`clue_beats`):** `mid`/`long` 떡밥은 심어두고 방치하면 시청자가 잊는다. 알고리즘은 **장기 떡밥이 `>= 2`화 연속으로 `clue_beats`(새로운 단서/오독/근접 발각) 없이 방치되면 `NA02` 경고를 발생**시킨다.

2. **마이크로 사건 → 매크로 음모 수렴 DAG (Case-to-Conspiracy Graph)**
   - 각 에피소드는 자기 완결적 사건(`micro_case`, 예: 황제 아이 사망 원인 규명)을 풀지만, 그 사건 노드에는 반드시 `feeds_macro_arc` 엣지(어떤 상위 음모/내전/비밀 노드로 수렴하는지)와 `extracted_clue`가 연결되어야 한다.
   - 독립 필러 화가 연속 `>= 2`화 이상 상위 아크와 단절되면 `NA04` 경고를 낸다.

3. **인과적 꼬리 물기 공식 (Domino Hook Algorithm)**
   - 단순한 “다음 화에 계속!”이 아니라 매 화 결말은 3박자 인과 사슬을 형성한다:
     `ep[N].case_resolution (해소·카타르시스)`
     `→ ep[N].unintended_fallout (해결 과정에서 생긴 발각·대가·새 지위/적의 주목)`
     `→ ep[N+1].inciting_trigger (다음 화의 더 큰 사건 촉발)`
   - 예시: *아이 사망 원인 파악(해소) → 익명 서신 남기다 환관에게 발각(부작용) → 환관 시녀로 스카우트(새 지위 + 다음 화 발단)*.
   - `ep[N].unintended_fallout`과 `ep[N+1].inciting_trigger`가 인과적으로 연결(`causal_link_id`)되지 않으면 `NA05` 경고를 낸다.

4. **호기심 밀도 곡선 (Curiosity Pressure Band, `2 <= active_open_questions <= 4`)**
   - 매 화 종료 시점에 시청자 머릿속에 동시에 살아 있는 미해결 질문(`short` + `mid` + `long`) 수를 계산한다:
     - `0~1개` → 긴장 이완·이탈 위험 (`NA06`: curiosity starvation)
     - `2~4개` → **최적 정주행 구간** (1개 풀면 1~2개 새 의문이 생김)
     - `5개 이상` → 피로·산만·회수 불능 위험 (`NA07`: mystery overload)

5. **4자 정보 비대칭 & 관계 온도 동시 진화 (Information Asymmetry & Chemistry Matrix)**
   - 각 비밀(`secret_id`)마다 4주체(`audience`, `protagonist`, `partner`, `antagonist`)의 인지 상태(`unknown | suspected | partial | known`)를 에피소드별로 추적한다.
   - 매 화 최소 1개 이상의 **인지 상태 전이(예: `audience`만 먼저 알게 됨 = 극적 아이러니, 또는 `partner`가 `unknown → suspected`로 이동)** + 주연 관계 온도(`chemistry_tracks`) 변화가 있어야 `NA08`/`NA09`를 통과한다.

### 5.2 정규 스키마 (`00_season_bible/series-narrative-graph.json` 또는 `<ROOT>/series-narrative-graph.json`)
```json
{
  "format": "series-narrative-graph/1",
  "doc": "DES-104",
  "series_title": "예시 시리즈",
  "planned_episodes": 12,
  "macro_arcs": [
    {"id": "ARC-01", "title": "후궁 연쇄 음모와 내전", "climax_ep": "EP11"},
    {"id": "ARC-02", "title": "주인공 혈통과 파트너의 진짜 신분", "climax_ep": "EP10"}
  ],
  "foreshadows": [
    {
      "id": "FS-L01",
      "horizon": "long",
      "summary": "주인공의 부모 혈통(군사·바둑 고수)과 독 내성의 기원",
      "planted_ep": "EP01",
      "clue_beats": [
        {"ep": "EP03", "clue": "장기/바둑 비유로 적의 수를 단번에 읽음"},
        {"ep": "EP05", "clue": "고위 군사가 주인공의 손버릇을 보고 얼어붙음"},
        {"ep": "EP07", "clue": "친모의 기보와 동일한 수가 사건 현장에 등장"}
      ],
      "payoff_ep": "EP09",
      "feeds_macro_arc": "ARC-02"
    }
  ],
  "episodes": [
    {
      "ep": "EP01",
      "micro_case": "황제의 아이 연쇄 사망 원인 규명",
      "case_resolution": "백분 속 수은/납 독성 간파 후 익명 경고 서신 작성",
      "unintended_fallout": "서신을 남기는 장면을 미남 환관에게 들켜 시녀로 스카우트됨",
      "next_ep_trigger_id": "TRIG-EP02",
      "feeds_macro_arc": "ARC-01",
      "opened_questions": ["Q-01", "Q-L01"],
      "answered_questions": ["Q-00"],
      "knowledge_shifts": [
        {"secret_id": "SEC-PARTNER-ID", "actor": "audience", "from": "unknown", "to": "suspected"},
        {"secret_id": "SEC-PROTAG-SKILL", "actor": "partner", "from": "unknown", "to": "suspected"}
      ],
      "chemistry_delta": {"pair": "CHR-01:CHR-02", "temperature": 2}
    }
  ]
}
```

### 5.3 연재 서사 엔진 린트 & 채점 코드 (`NA01`–`NA10`)
| 코드 | 심각도 | 검사 내용 |
|---|---|---|
| `NA01` | error | `series-narrative-graph.json` 스키마 오류 또는 에피소드 순서/중복 오류 |
| `NA02` | warning | `mid`/`long` 떡밥이 `>= 2`화 연속으로 `clue_beats` 진전 없이 방치됨 |
| `NA03` | warning | `planted_ep` 이후 회수(`payoff_ep`)가 없거나, 심지 않은 떡밥을 회수함 |
| `NA04` | warning | 연속 `>= 2`화 동안 `micro_case`가 어떤 `macro_arcs`와도 연결되지 않음(필러 정체) |
| `NA05` | warning | `ep[N].unintended_fallout` → `ep[N+1].inciting_trigger` 인과 꼬리 물기 단절 |
| `NA06` | warning | 회차 종료 시 활성 미해결 질문 `< 2`개(호기심 기근 — 다음 화 볼 이유 부족) |
| `NA07` | warning | 회차 종료 시 활성 미해결 질문 `> 4`개(떡밥 과부하 — 산만·회수 불가 위험) |
| `NA08` | warning | 2화 연속으로 4자 지식 비대칭(`knowledge_shifts`) 전이 0건 |
| `NA09` | warning | 3화 연속으로 주연 `chemistry_delta` 온도 변화 0건(관계 정체) |
| `NA10` | info | 종합 정주행 지수(`binge_score`, 0–100) 산출 및 취약 회차 리포트 |

---

## 6. 기존 파이프라인 통합 지점 (`DES-100..103` 연계)

1. **`story-writer` (`P1`)**: 단편은 `CP01`–`CP04` + `VD01`–`VD04` + `EA01`–`EA05` 적용, 연재(`>= 2`화)는 `narrative_arc_engine.py scaffold|check|score`로 `series-narrative-graph.json`을 먼저 잠근 뒤 각 화 `SYN`/`PLT`/`SCR`을 작성한다.
2. **`character-designer` (`P2`)**: `CHR-nn.md`에 `## persona-architecture` JSON을 기록하고 `character_persona_lint.py`로 검증한다.
3. **`sound-designer` (`P2`)**: `02_bible/voices/VOC-nn.voice-design.json` 작성 → `voice_design_compiler.py compile --provider all`로 ElevenLabs/Fish Audio/Typecast/Native 4종 명세 자동 산출 → `acting_planner.py`가 보컬 음색·감정 폭을 자동 상속한다.
4. **`CP-PRE` 체크포인트 (`checkpoint_report.py`, `DES-103`)**: 프리 종료 단일 검수 카드에 `CP`/`VD`/`EA`/`NA` 검증 점수와 `binge_score`, 에피소드 누락 에셋 `0건` 여부를 자동 포함해 사용자에게 한 번에 보여 준다.

---

## 승인 기록

| 날짜 | 전이 | 승인자 | 근거 | 비고 |
|---|---|---|---|---|
| 2026-12-26 | `(신규)` → `draft` | user | 사용자 지시: 입체 캐릭터·페르소나, 프로바이더 공용 보이스 디자인, 에피소드 에셋 전수 검수, 범용 연재 떡밥·꼬리물기 서사 알고리즘을 설계문서에 기록하고 작업지시서 및 할 일 리스트 작성 | `DES-104` 초안 (`CP01`–`CP04`, `VD01`–`VD04`, `EA01`–`EA05`, `NA01`–`NA10`) |
| 2026-12-26 | `draft` → `review` | agent(agy) | W1–W6 구현 완료 및 궁중 미스터리·현대 SF 스릴러 2장르 시뮬레이션 테스트 통과 | 자체 검증 |
| 2026-12-26 | `review` → `approved` | user | 사용자 지시: "좋아 구현 작업을 진행하자." | W1–W7 구현 승인 |
| 2026-12-26 | `approved` → `active` | agent(agy) | 인수 보고서 `docs/qa/2026-12-26-des104-acceptance-report.md` 및 전체 테스트·거버넌스 0 error 통과 | 정본 활성 |
