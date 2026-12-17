# DES-68 — 소리 드라마투르기·컷 사운드 카드·청취 QA 계약 (Sonic Dramaturgy & Listening QA)

- **문서 ID:** `DES-68` · **버전:** `active-r1` · **작성일:** 2026-12-17
- 상태: `active`
- **상위/연계 계약:** [DES-03](03-artifact-index.md)(SND·보드 인덱스) · [DES-11](11-sound-sourcing-integration.md)(사운드 소싱·use_stage) · [DES-14](14-nonverbal-visual-storytelling-contract.md)(비언어·침묵) · [DES-22](22-voice-music-vfx-design-contract.md)(보이스·음악 설계) · [DES-30](30-rhythm-dual-format-and-motion-sfx-contract.md)(반-메트로놈 리듬·SFX 밀도) · [DES-31](31-narrative-drama-rhythm-contract.md)(내러티브 리듬·J/L 컷) · [DES-38](38-music-prompt-and-gemflow-routing.md)(MPR) · [DES-51](51-music-video-beat-sync-contract.md)(뮤직비디오 비트 동기) · [DES-52](52-loudness-stem-balance-measurement.md)(DX/MX 측정) · [DES-58](58-direction-matching-layer.md)(감정→사운드 규칙) · [DES-59](59-music-score-map-and-score-audit.md)(MSC 음악 지도) · [DES-61](61-direction-realization-loop.md)(공간 음향·폴리·관측 루프) · [DES-66](66-script-to-directing-compiler.md)(DPLAN) · [DES-67](67-directing-quality-benchmark-and-gap-gate.md)(품질 격차 게이트)
- **적용 부서:** `sound-designer`(소유), `production-director`, `production-designer`, `performance-director`, `video-prompt-engineer`, `film-editor`, `sound-editor-mixer`, `take-reviewer`, `production-qa`

## 1. 문제

현재 `video-skills`는 사운드의 **정확성**은 강하다. SND/MSC/CueSheet, 네이티브·분리 오디오 경로, 큐 커버리지, seam/loudness/ducking 측정, 전구간 청취 요구가 있다. 그러나 사용자가 말하는 “영상에 영혼을 넣는 소리”는 정확성만으로 나오지 않는다. 씬/컷/테이크에서 **관객의 귀가 무엇을 먼저 듣고, 무엇이 사라지고, 어떤 호흡·톤·공간감·강약·리듬으로 감정이 움직이는가**를 설계하는 중간층이 약하다.

### 1.1 이미 있는 것

- SND 템플릿에는 이미 큐별 기능·감정·질감, 전경/배경·거리, 덕킹/J-L 의도, 무음 사유 칸이 있다.
- `sound-emotion-matrix.csv`는 감정/강도를 AMB·SFX·침묵 정책·음악 밀도·덕킹·J/L 힌트로 연결한다(DES-58).
- `LOC-nn ## acoustic`와 폴리 맵은 공간 음향과 물리음을 컴파일하도록 설계돼 있다(DES-61 §4.6–4.7).
- MSC는 음악의 진입/퇴장, 싱크 포인트, 강도 곡선, 침묵, 덕킹, native/post 실행 모드를 정의한다(DES-59).
- 포스트는 native 클립 처리, 룸톤/크로스페이드, 큐 배치, DX/MX 균형, seam/drone/loudness 측정과 청취 검수를 수행한다.

즉 이 설계는 “사운드 기능이 없다”는 문제를 다루지 않는다. 다루는 문제는 **기능들이 하나의 청취 연출로 통합되지 않는다**는 점이다.

### 1.2 EP09에서 관측된 구체적 공백

`heiress-in-uniform` EP09는 최종적으로 좋은 사운드 결과를 만들었지만, 그 판단 대부분은 프리프로덕션 설계가 아니라 포스트 작업자의 즉흥적 craft에서 나왔다.

- 최종 포스트는 네이티브 폴리 보존, 순수 룸톤 채집, 테이크별 loudness matching, L-cut 잔향 브리지, 음악 dropout, ending riser, sidechain ducking을 수행했다.
- 그러나 프리의 `SND.md`는 `AMB/SFX/VOC/MUS` 큐 목록과 넓은 시간대만 적고, 관객의 청취 초점·청취 POV·레이어 우선순위·강도 곡선·사운드-컷 타이밍·테이크 채택 기준을 명시하지 않았다.
- `LOC-15/16`은 시각 특징과 조명만 있고 `## acoustic` 블록이 없었다.
- 보드의 여러 컷은 `ambience`/`sfx`에 `none(native 생성 음향에 포함)`이라는 자연어를 썼다. 사람은 이해하지만 기계는 어떤 SND 큐가 어떤 역할인지 해석할 수 없다.
- `audio_cue_coverage.py`는 실제 EP09 `SND.md`의 5열 형식이 템플릿의 10열 형식과 달라 자동 커버리지 검사를 수행하지 못했고, 수동 청취가 이를 대체했다.
- 최종 QA는 음압·이음새·드론·큐 존재는 검증했지만, “지팡이 두 번이 권위의 포인트로 들리는가”, “정적이 공포인가 단순한 빈틈인가”, “소리만 들어도 장면이 읽히는가” 같은 의도 대비 결과를 구조화해 남기지 않았다.

EP09는 실패 사례가 아니라 **좋은 결과가 시스템이 아니라 개별 실행자의 판단에 의존했다는 증거**다. 이 판단을 재사용 가능한 계약으로 옮겨야 한다.

### 1.3 현재 측정의 한계

`silence_ratio`, `dynamic_range_db`, `onset_rate_per_min`, LUFS, ducking headroom, seam distance는 필요한 기술 지표다. 그러나 이 값들은 소리의 감정적 의미를 자동으로 알려주지 않는다. 같은 1초의 침묵도 리빌 전 압박이면 성공이고, 대사 전달이 끊기는 구멍이면 실패다. 따라서 기술 측정과 별도로 **의도-결과 의미 청취 기록**이 필요하다. 반대로 의미 청취는 측정값 없이 주관만으로 남아서도 안 된다.

## 2. 결정

새 `audio-skills` 하네스를 만들지 않는다. 실행 소유권·파이프라인 상태·원장·게이트는 계속 `video-skills`가 갖는다. 대신 기존 `SND.md` 안에 **`## sonic-dramaturgy` 구조화 블록**을 추가하고, 이 블록을 프리프로덕션 설계·생성 프롬프트·테이크 리뷰·포스트 실행·최종 청취 QA가 공유하게 한다.

### 2.1 소유권 경계

| 영역 | 정본/소유 | DES-68 후 역할 |
|---|---|---|
| 감정 → 기본 사운드 후보 | `sound-emotion-matrix.csv` / sound-designer | 초기 후보. 그대로 쓰지 않고 씬 기능에 맞게 조정한다 |
| 공간의 물리 음향 | `LOC-nn ## acoustic` / production-designer + sound-designer | 잔향·룸톤·마이크 거리의 물리 기준. 계속 여기 둔다 |
| 큐 인벤토리·권리·소스·use_stage | `SND.md` 기존 섹션 / sound-designer | `AMB/SFX/VOC/MUS`의 존재와 권리·경로 정본. 변경하지 않는다 |
| 음악의 정확한 진입/퇴장·싱크 | `MSC-nn` / sound-designer | 음악 전용 지도. DES-68은 음악의 서사적 역할과 dropout 의도만 참조하며 MSC를 대체하지 않는다 |
| 뮤직비디오 비트 싱크 | DES-51 beat grid / film-editor·sound-editor-mixer | 음악-편집 싱크 정본. DES-68은 대사·폴리·공간음의 서사 역할만 다룬다 |
| 모션그래픽 리듬·SFX 밀도 | DES-30 `RHYTHM_SHEET` / film-editor·sound-designer | 정보형 영상의 전역 리듬과 모션 SFX 팔레트 정본. DES-68은 내러티브 씬의 청취 의미만 다룬다 |
| 전체 연출 선택 | `DPLAN` / production-director | 비트 기능과 부서별 큰 선택. 사운드 세부 청취 설계는 SND가 소유한다 |
| 라인의 연기 의도 | `SCR`·performance-director | 표면/진심·행동 의도의 입력. sound-designer는 이것을 호흡·휴지·거리감·청취 강도로 번역한다 |
| **관객의 귀가 경험할 씬/컷 설계** | **`SND.md ## sonic-dramaturgy`** / sound-designer | 청취 POV, sonic focus, sonic motif, 레이어 우선순위, 침묵 기능, 강약·리듬, 테이크 수용 기준 |
| 생성 프롬프트 | VPR/APR / video-prompt-engineer·sound-designer | DES-68 compile 결과의 압축 절만 소비한다. 사람이 쓴 원문을 덮어쓰지 않는다 |
| 테이크 채택 | take-reviewer | 기술 오디오 검수 외에 `sound_performance` 루브릭을 적는다 |
| 실제 배치·믹싱 | sound-editor-mixer | SND의 sonic dramaturgy를 실행하고, 의도와 다르게 바꾼 경우 사유를 기록한다 |
| 최종 의미 QA | `listening-report-v1` + production-qa | 기술 측정과 별도로 의도 대비 청취 결과를 구조화한다 |

규칙:

1. `MUS`/BGM/OST는 계속 전 경로 `post_only`다. DES-68은 이 불변식을 바꾸지 않는다.
2. `MSC`가 있는 경우 음악의 정확한 진입·퇴장·테마·싱크는 MSC가 정본이다. sonic dramaturgy는 “이 컷에서 음악이 왜 비거나 들어오는가”만 설명한다.
3. `LOC ## acoustic`이 있는 경우 공간 물리값은 그것이 정본이다. sonic dramaturgy는 그 물리값을 바탕으로 청취 POV와 포커스를 정한다.
4. 별도 `SNDSC`/`AUDIO` 접두사나 새 원장 아티팩트를 만들지 않는다. 파편화를 막기 위해 `SND.md` 안의 블록으로 둔다.
5. DES-30이 적용되는 정보형·모션그래픽 프로젝트에서는 전역 컷 리듬과 모션 SFX 밀도를 DES-30이 계속 소유한다. DES-68 카드는 내러티브 씬이나 실사 폴리가 있는 경우에만 추가한다.
6. DES-51 뮤직비디오 경로에서는 비트 그리드가 음악-편집 싱크를 소유한다. sonic dramaturgy는 가사·폴리·침묵의 서사적 의미만 보조한다.

### 2.2 적용 범위

| 프로젝트/경로 | 적용 수준 |
|---|---|
| 대사 드라마·비언어 드라마 | 기본 적용. 우선 컷 카드와 listening report를 warning으로 시작하고 strict 승격 후 필수 |
| 하이브리드/native 사운드가 중요한 실사 숏폼 | 기본 적용. 특히 `acoustic_event`, `silence`, `rhythmic_anchor` 컷 |
| 나레이션 설명형 | 경량 적용. hook/turn/end, 목소리 호흡·휴지, 침묵 포인트만 작성 |
| 뮤직비디오 | 선택 적용. 음악 싱크는 DES-51이 소유하고 sonic dramaturgy는 비음악 레이어에 한정 |
| 모션그래픽·정보형 | 선택 적용. DES-30 `RHYTHM_SHEET`가 우선이며 실사/내러티브 폴리가 있을 때만 사용 |
| 스틸/슬라이드쇼 | 선택 적용. 공간음·음악·내레이션 호흡이 중심일 때만 사용 |

CLI의 `--route` 값은 `narrative-drama|nonverbal-drama|narration-explain|music-video|motion-graphics|slideshow|other|unknown`이다. 이 값은 `SD01`의 필요성과 커버리지 기대치를 결정할 뿐, 프로젝트 형식 자체를 바꾸지 않는다.

### 2.3 `sonic-dramaturgy-v1` 블록

`SND.md`에 다음 형식의 fenced JSON 블록을 둔다. 위치는 큐 인벤토리 뒤, 포스트 인계 앞을 기본으로 한다. 예시는 EP09 지팡이 시퀀스에서 축약한 것이다. 파서는 정확한 H2 `## sonic-dramaturgy`부터 다음 H2 전까지의 첫 JSON fenced code block만 읽는다. JSON에는 주석과 trailing comma를 두지 않고, 같은 구역에 추가 JSON fence를 두지 않는다.

````markdown
## sonic-dramaturgy

```json
{
  "schema": "sonic-dramaturgy-v1",
  "status": "confirmed",
  "scene_arcs": [
    {
      "scene": "S01",
      "span_s": [0.0, 90.0],
      "sonic_thesis": "사교적 웅성임이 점차 빠지고 물리적 권위만 남는다",
      "audience_experience": "처음에는 군중 속에 있다가, 폭로 장면에서 귀가 마이크 목소리에 붙고, 에블린 등장에서는 홀 전체의 정적을 듣는다",
      "dynamics_curve": [
        {"t": 0.0, "level": 0.55},
        {"t": 15.0, "level": 0.30},
        {"t": 61.6, "level": 0.15},
        {"t": 68.2, "level": 0.85},
        {"t": 80.0, "level": 0.35}
      ],
      "density_curve": [
        {"t": 0.0, "density": "medium", "trend": "stable"},
        {"t": 15.0, "density": "sparse", "trend": "falling"},
        {"t": 61.6, "density": "near_empty", "trend": "stable"},
        {"t": 70.3, "density": "medium", "trend": "rising"}
      ],
      "silence_plan": [
        {"range_s": [61.6, 63.4], "function": "pressure_reveal", "must_preserve": true}
      ],
      "music_intent": {"msc_ref": "MSC-01", "role": "pressure_then_absent", "dropout_ranges_s": [[61.6, 69.2]], "note": "정확한 진입/퇴장은 MSC 정본"}
    }
  ],
  "sonic_motifs": [
    {
      "motif_id": "SOM-01",
      "name": "ebony_cane_authority",
      "subject": "CHR-08",
      "sound": "ebony cane striking polished marble",
      "meaning": "authority returning into the room",
      "introduced_in": "S01-C26",
      "recurrence_rule": "use only when Evelyn's presence changes power",
      "avoid": ["generic walking rhythm", "comic exaggeration"]
    }
  ],
  "cut_sound_cards": [
    {
      "cut": "S01-C26",
      "priority_reasons": ["reveal", "silence", "acoustic_event", "rhythmic_anchor"],
      "dramatic_function": "authority_return",
      "auditory_pov": {
        "mode": "character",
        "subject": "CHR-01",
        "secondary": [{"mode": "objective", "subject": "LOC-16"}],
        "note": "다나가 듣는 홀을 기준으로 하되 객관적 홀 잔향도 들림"
      },
      "sonic_focus": "SFX-04",
      "motif_refs": ["SOM-01"],
      "layers": {
        "foreground": [{"cue": "SFX-04", "function": "impact_authority"}],
        "midground": [{"cue": "AMB-02", "function": "crowd_hush_and_breath"}],
        "background": [{"cue": "AMB-02", "function": "marble_hall_tail"}]
      },
      "must_hear": [
        {"event": "cane_tap_1", "approx_t_s": 68.2, "quality": "crisp dry attack with marble reflection"},
        {"event": "cane_tap_2", "approx_t_s": 68.9, "quality": "slightly firmer than tap 1"}
      ],
      "must_remove": [
        {"layer": "music", "range_s": [61.6, 69.2], "reason": "지팡이 타격이 홀을 지배해야 한다"}
      ],
      "silence": {"type": "pressure", "target_s": [1.2, 2.0], "before_event": "cane_tap_1"},
      "dynamics": {"before": 0.35, "impact": 0.85, "after": 0.20},
      "rhythm": {
        "relation_to_cut": "sound_leads_image",
        "lead_ms": [150, 300],
        "sync_events": [{"sound": "cane_tap_1", "visual": "cane_contact", "tolerance_ms": 45}]
      },
      "space": {"loc": "LOC-16", "rt60_class": "hall", "surface": "polished marble", "distance": "medium_far"},
      "transition": {"in": "hard_cut", "out": "hold", "jl_role": "none"},
      "take_acceptance": [
        "if native cane impacts are present, two distinct impacts are audible",
        "no speech or generated music masks the physical impacts",
        "native marble tail, when present, sounds like a large hard hall rather than a bathroom or cave"
      ],
      "post_acceptance": [
        "two distinct cane impacts are audible in the final mix",
        "crowd reaction reads as held breath or gasp, not cheering"
      ],
      "post_notes": ["preserve accurate native foley when present", "fill holes with clean hall room tone, not synthetic noise"]
    }
  ],
  "voice_moments": [
    {
      "dialogue": "D002",
      "cuts": ["S01-C03", "S01-C04", "S01-C05"],
      "surface": "calm",
      "truth": "memorized humiliation becoming a threat",
      "breath": {"before_line": "short controlled inhale", "audible": false},
      "pause_after": "I counted every face",
      "pitch_direction": "level",
      "proximity": "close",
      "pace": "slower_than_neutral",
      "take_acceptance": ["no upward pleading inflection", "the pause is audible but not melodramatic"]
    }
  ]
}
```
````

### 2.4 스키마 계약

#### 2.4.1 최상위 필드

| 필드 | 필수 | 의미 |
|---|---|---|
| `schema` | ● | 항상 `sonic-dramaturgy-v1` |
| `status` | ● | `draft|confirmed`. `draft`는 작성/검토 중이며 compile 결과는 `consumable:false`다. `confirmed`는 sound-designer가 자체 점검을 끝냈다는 뜻이며 원장 승인·단계 게이트와 별개다 |
| `scene_arcs` | ● | 씬 단위 청취 곡선. 우선 컷이 있는 씬에는 최소 1개 필요 |
| `sonic_motifs` | ○ | 반복되는 비음악 소리 모티프. 음악 모티프는 MSC/MUS 설계가 소유한다 |
| `cut_sound_cards` | ● | 우선 컷의 상세 카드. 비우선 컷은 비어 있거나 sparse할 수 있다 |
| `voice_moments` | ○ | 라인 단위 호흡·휴지·거리감·피치 방향. 전역 목소리는 기존 보이스 바이블이 소유 |

#### 2.4.2 씬 아크 필드

- 필수: `scene`, `span_s`, `sonic_thesis`.
- 선택: `audience_experience`, `dynamics_curve`, `density_curve`, `silence_plan`, `music_intent`.
- 같은 `scene`을 둔 아크를 중복해서 두지 않는다. 씬 안에서 국면이 나뉘면 하나의 아크 안에 곡선 점과 `silence_plan`을 여러 개 둔다.
- `dynamics_curve`는 시간순 정렬된 0–1 상대 청감 강도 점이며 소비자는 **선형 보간**한다.
- `density_curve`는 범주형이므로 보간하지 않고 다음 점까지 **계단식 유지**한다. `density`는 `near_empty|sparse|medium|dense`, `trend`는 `rising|falling|stable`이다.
- `silence_plan[].function`은 `pressure_reveal|breath|emptiness|shock_aftermath|transition|other`다. `other`면 설명이 필요하다.
- `music_intent.role`은 사람이 읽는 서사 역할 설명이다. 기계 비교는 `dropout_ranges_s`와 컷 카드의 `must_remove.layer="music"` 범위로만 하고, 자유문 `role`/`note`를 MSC와 직접 비교하지 않는다.
- 모든 `*_s` 시간값은 기본적으로 프로젝트 타임라인 초다. 컷 내부 상대시간이 필요하면 필드명을 `*_in_cut_s`로 분명히 한다. picture lock 전에는 정밀한 척하는 시간을 억지로 적지 않고 `approx` 값 또는 범위를 쓴다. picture lock 후 실제 밀리초 타이밍은 최종 타임라인/cue placement가 정본이며, sonic dramaturgy의 절대 시간은 의도 추적용이다. 포스트와 listening report는 절대 시간 일치보다 컷 ID·사건 순서·컷 내 상대 위치를 우선 비교한다.
- `sonic_motifs[].motif_id`는 `SOM-nn` 형식의 **블록 내부 식별자**다. 새 아티팩트 접두사는 아니지만 참조 해소와 lint를 위해 DES-03의 내부 ID 규칙에 등록한다.

#### 2.4.3 컷 카드 필드

- 필수: `cut`, `priority_reasons`, `dramatic_function`, `auditory_pov`, `sonic_focus`.
- 선택: `motif_refs`, `layers`, `must_hear`, `must_remove`, `silence`, `dynamics`, `rhythm`, `space`, `transition`, `take_acceptance`, `post_acceptance`, `post_notes`.
- 우선 컷 카드는 `must_hear`, `must_remove`, `silence`, `rhythm`, `take_acceptance`, `post_acceptance`, `post_notes` 중 최소 하나를 더 가져야 한다. 이름만 있는 빈 카드는 설계가 아니다.
- `priority_reasons`는 `hook|reveal|turn|button|silence|music_drop|acoustic_change|acoustic_event|emotional_peak|contact|subtext_voice|rhythmic_anchor`이다.
- `auditory_pov.mode`는 `character|objective|audience|object|offscreen`이다. `subject`는 `character`일 때 `CHR-nn`, `objective`일 때 `LOC-nn` 또는 씬, `object`일 때 `PRP-nn`을 쓴다. `audience`는 subject가 없어도 된다. 보조 청취 위치가 있으면 `secondary[]`로 적고 주 POV와 혼합 문장으로만 쓰지 않는다.
- `sonic_focus`는 SND 큐 ID(`AMB-nn`/`SFX-nn`/`VOC-nn`/`MUS-nn`) 또는 `silence`여야 한다. 여러 개를 나열하지 않는다. 복수 초점이 필요하면 컷을 나누거나 우선순위를 `layers`에 적는다.
- `must_hear`는 관객이 실제로 들어야 하는 관측 가능한 사건이다. 추상어 단독(“긴장감 있게”)은 금지하고 물리적 단서(“지팡이 두 번”, “숨 삼킴”, “발소리 멈춤”)를 적는다.
- `must_remove`는 해당 구간에서 없어야 하거나 뒤로 물러나야 하는 레이어다. `music`, `speech`, `crowd`, `room_tone`, `sfx` 또는 큐 ID를 쓴다.
- `silence.target_s`는 완전 무음이 아니라 의도된 청취 정적 또는 최소 밀도 구간의 목표 길이다. 완전 무음이면 `type: "dead_silence"`와 사유를 명시한다.
- `dynamics.before/impact/after`는 충격형 컷에서만 쓰는 0–1 상대값이다. 충격형이 아니면 생략하고 scene arc의 곡선을 상속한다. LUFS가 아니다.
- `rhythm.relation_to_cut`는 `sound_leads_image|image_leads_sound|synced|independent|unknown`이다. J/L 컷 여부는 `transition.jl_role`에 적는다.
- `take_acceptance`는 생성 테이크/네이티브 오디오 단계에서 평가할 조건이다. `post_only` 큐가 테이크에 들어 있어야 한다고 요구하지 않는다. 네이티브에 우연히 좋은 폴리가 있을 수 있으면 `if native ...`처럼 조건부로 적는다.
- `post_acceptance`는 최종 믹스에서 반드시 들려야 하는 조건이다. compile의 `post_brief`와 listening report가 이를 소비한다. sonic focus가 `post_only` 큐이거나 침묵/음악 dropout이 핵심인 우선 컷에서는 최소 1개를 권장한다.
- `voice_moments`는 performance-director의 연기 의도를 소리 실행 조건으로 번역한 것이다. 대사 의미·행동 자체는 SCR/performance가 정본이다.
- 스테레오 패닝·폭·세부 depth는 v1에서 별도 수치 스키마로 강제하지 않는다. 내러티브적으로 중요한 오프스크린 방향·근원 거리·공간 이동은 `auditory_pov`, `must_hear.quality`, `post_notes`에 적고, 일반적인 믹스 배치는 sound-editor-mixer의 실행 판단으로 남긴다.

#### 2.4.4 상속 규칙

- 씬 아크는 기본 맥락이고, 컷 카드가 같은 축을 명시하면 컷 카드가 우선한다.
- 비우선 컷은 씬 아크만 상속한다. 컴파일러는 상속된 값을 새 사실처럼 숨기지 않고 `inherited_from: "scene_arc"`를 붙인다.
- 상세 카드에서 `dynamics`, `silence`, `rhythm`을 생략하면 씬 아크 값을 쓸 수 있다. 그러나 `sonic_focus`, `auditory_pov`, `take_acceptance`는 상속하지 않는다. 이 셋은 컷별 판단이다.
- 상속 값과 컷 값이 충돌하면 오류가 아니라 **컷 값 우선**이다. 다만 MSC의 음악 타이밍과 충돌하는 경우는 `SD13`이다.
- 씬의 `music_intent.dropout_ranges_s`와 겹치는 컷은 음악 부재를 상속한다. 컷 카드가 같은 범위를 `must_remove.music`으로 반복해도 오류는 아니지만, compile은 중복을 하나의 effective range로 합치고 출처를 남긴다. 카드가 더 넓은 제거 범위를 요구하면 카드 값을 추가 범위로 본다.
- 씬의 `silence_plan`과 겹치는 컷이 카드에 `silence`를 생략하면, compile은 그 겹침 구간을 해당 컷의 상속된 침묵 의도로 변환한다. 카드에 `silence`가 있으면 카드의 기능과 목표 길이가 우선한다.

### 2.5 커버리지 규칙 — 모든 컷에 두지 않는다

작성 부담과 프롬프트 과밀을 막기 위해 상세 `cut_sound_cards`는 우선 컷에만 둔다. 우선 컷은 다음 중 하나다.

1. 첫 3초 hook
2. `reveal`, `turn`, `button` 비트
3. 의도적 침묵 또는 음악 dropout이 있는 컷
4. 장소/공간 음향이 바뀌는 컷
5. 접촉·충격·중요한 물리음이 서사 포인트인 컷
6. 감정 피크 또는 대사 subtext가 중요한 컷
7. 사운드가 컷 전환을 이끄는 rhythmic anchor

우선 컷 추론 입력은 순서대로 다음이다.

1. DPLAN `beats[].function` — `reveal`, `turn`, `button`, `contact`, `ecu_insert` 등 명시된 기능
2. 보드 시간·장소·`transition`/`lcut` 표기 — 첫 3초, LOC 변화, 사운드 리드 전환
3. MSC/silence 정보 — 음악 dropout 또는 무음 구간과 겹치는 컷
4. sound-designer의 수동 `priority_reasons`

자동 추론은 후보일 뿐이며 sound-designer가 확정한다. 추론 근거는 compile 출력의 `priority_evidence`에 남긴다. 우선 컷인데 카드가 없으면 `SD03`이다.

`sound-emotion-matrix.csv`는 상세 카드가 없는 컷의 기본 후보를 계속 제공한다. 상세 카드가 매트릭스 기본값과 다르면 오류가 아니라 **의도된 override**로 보고 compile 출력에 `matrix_override` 근거를 남긴다. 카드가 없는 컷까지 매트릭스 기본값을 sonic dramaturgy의 confirmed 설계처럼 승격하지는 않는다.

### 2.6 검증기·컴파일러 `sonic_dramaturgy.py`

신규 도구 위치는 `video-preproduction-skills/scripts/sonic_dramaturgy.py`다. 읽기/검증/초안/컴파일/보고만 한다. 음악 생성, TTS, 영상 생성, 믹싱을 직접 실행하지 않는다.

```text
python3 video-preproduction-skills/scripts/sonic_dramaturgy.py draft --project <ROOT> --out 04_board/direction/sonic-dramaturgy-draft.json
python3 video-preproduction-skills/scripts/sonic_dramaturgy.py validate --project <ROOT> [--snd 02_bible/SND.md] [--board 04_board/index.csv] [--msc 02_bible/MSC-01.md] [--route narrative-drama] [--strict] [--json]
python3 video-preproduction-skills/scripts/sonic_dramaturgy.py compile --project <ROOT> [--snd 02_bible/SND.md] [--board 04_board/index.csv] [--msc 02_bible/MSC-01.md] --out 04_board/direction/sonic-dramaturgy-compile.json
python3 video-preproduction-skills/scripts/sonic_dramaturgy.py report --project <ROOT> [--snd 02_bible/SND.md] --listening post/qa/listening-report-v1.json [--media post/final.mp4] [--json]
```

- `draft`는 보드·DPLAN·MSC·LOC acoustic·기존 SND 큐를 읽어 **병합용 초안**을 만든다. 초안은 `status:"draft"`, `consumable:false`이며 SND에 자동 삽입하지 않는다. sound-designer가 검토해 `SND.md ## sonic-dramaturgy`로 옮긴다.
- `--project`는 LOC acoustic·DPLAN·MSC·프로젝트 경로 추론에 필요하다. `--snd`/`--board`를 생략하면 프로젝트 표준 위치를 찾는다. `--msc`가 없으면 `music_intent.msc_ref`로 프로젝트 안에서 찾고, 그래도 없으면 `SD13`을 통과로 간주하지 않고 `not_evaluated`로 보고한다. `--route`를 생략하면 프로젝트 계약/보드 형식에서 추론하고, 추론 실패 시 `unknown`으로 둔다.
- `validate`는 schema·참조·커버리지·모순·MSC 충돌·보드 표기를 검사한다. error가 있으면 exit 2, warning만 있으면 exit 0이다. `--strict`는 warning 중 strict 규칙을 error로 승격한다.
- `compile`은 `sonic-dramaturgy-compile/1`을 만든다. `status:"draft"`이거나 error가 있으면 `consumable:false`다. warning은 기록하되 consumable을 막지 않는다. strict error가 있으면 compile을 만들지 않는다.
- `report`는 listening report coverage와 stale을 검사한다. semantic verdict의 참거짓을 기계가 결정하지 않는다.

`compile` 출력 예:

```json
{
  "schema": "sonic-dramaturgy-compile/1",
  "tool_version": "sonic_dramaturgy.py/1",
  "consumable": true,
  "source_snd_sha256": "...",
  "board_sha256": "...",
  "inputs_sha256": "...",
  "cuts": [
    {
      "cut": "S01-C26",
      "priority_reasons": ["reveal", "silence"],
      "priority_evidence": ["manual", "MSC silence overlap"],
      "prompt_audio_clause": "two crisp ebony cane taps on polished marble; crowd holds breath",
      "negative_constraints": ["no speech", "no music"],
      "prompt_clause_notes": [],
      "take_expectations": {"sound_performance": {"focus_ref": "SFX-04", "must_hear": ["cane_tap_1", "cane_tap_2"]}},
      "post_brief": {"focus": "SFX-04", "silence_before_s": [1.2, 2.0], "must_remove": ["music"], "post_acceptance": ["two distinct cane impacts are audible in the final mix"], "transition": "hard_cut"},
      "inherited": {"density": "scene_arc"}
    }
  ],
  "warnings": []
}
```

`inputs_sha256`는 입력 파일별 sha256, route, strict 여부, `tool_version`을 정렬된 canonical JSON으로 직렬화해 다시 해시한 값이다. 이 값이 없거나 현재 입력과 다르면 compile은 stale(`SD14`)이다.

`prompt_audio_clause`는 생성 입력에 들어갈 수 있는 짧고 모델이 실행 가능한 서술이다. 긍정 서술만 담는다. 부정 제약(`no speech`, `no music`, `no crowd noise`)은 절 본문에 섞지 않고 컷별 `negative_constraints[]` 별도 필드로 분리해, 소비자가 모델 사실이 부정 제약을 지원하는지 확인한 뒤에만 붙인다. 원문 VPR/APR을 직접 덮어쓰지 않고 DES-61 `direction_compile.py`/기존 프롬프트 컴파일러가 예산 안에서 소비한다. `post_brief`는 포스트가 읽는 상세 인계다. `MUS`의 세부 타이밍은 MSC compile이 정본이며, sonic compile은 음악 역할과 제거 의도만 중복 요약한다.

절 생성 안전화(16회차 검토 P0): `MUS` 큐와 `use_stage=post_only|design_only` 큐의 묘사는 초점·전경 어느 쪽이든 `prompt_audio_clause`에 들어가지 않는다(초점이 MUS/post_only면 절은 `must_hear`·침묵 서술만 남고, 제외 사유는 `prompt_clause_notes`와 compile `warnings`에 남으며, 묘사 원문은 `post_brief.focus_description`이 보관한다). 필드 차단만으로는 자유문에 섞인 음악 묘사가 새므로 금지 어휘 검사를 병행한다: 명백한 음악 어휘(music/score/orchestral/악기명/음악·오케스트라 등)가 든 절 조각은 통째로 떨어뜨리고 경고를 남기며, 경계 어휘(beat/tempo/노래 등)는 경고만 남기고 유지한다. 다이제틱 악기 묘사도 떨어지므로 경고로 알리고 설계는 `must_hear`/`post_brief`에 남긴다. 조건절은 명백한 메타 조건(`if native`, `(if present)`, `when native audio exists`)만 제거하고, 남은 모호한 조건절은 경고+재작성 유도로 둔다(정규식을 일반 조건절 파서로 키우지 않는다). `must_hear.quality`도 같은 정제·검사를 받는다.

compile 완성(P1): `post_brief`는 초점 묘사·`use_stage`, 카드가 참조한 motif(이름·소리·의미·recurrence·avoid), 해당 컷의 `voice_moments`, 카드 제거 범위와 씬 dropout 겹침을 합친 `effective_music_removal`(출처 포함)을 싣는다. 상속은 플래그만이 아니라 `inherited_effective` 실값으로 싣는다: dynamics는 컷 중간점 선형 보간, density는 계단식 유지, silence는 씬 `silence_plan`과 컷의 겹침 구간. 포스트가 SND 원문을 다시 읽지 않아도 되게 하는 것이 목적이며, 카드 값이 있는 축은 상속하지 않는다. 소비자의 stale 판정은 SND 해시만이 아니라 `board_sha256`까지 대조한다(보드만 바뀌어도 옛 절을 소비하지 않는다).

모델이 프레임 정확한 오디오 타이밍을 통제할 수 없다면 `lead_ms`와 `tolerance_ms`는 생성 프롬프트에서 제외하고 `post_brief`에만 남긴다. 이 판단은 `model_facts`가 없으면 보수적으로 “통제 불가”로 본다.

`voice_moments`는 컷과 대사 ID로 compile된다. `separate` VO/더빙 경로에서는 APR/보이스 지시 패킷의 라인 단위 지시로 소비하고, `native` 대사 경로에서는 모델 사실이 prosody/감정 연기 통제를 지원할 때만 짧은 performance 절로 넣는다. 지원 여부가 불명확하면 생성 프롬프트에 넣지 않고 take-review `breath_voice`와 포스트 대체/보정 인계로만 남긴다. 이 규칙은 TTS·음성 클로닝 실행 방식을 바꾸지 않는다.

### 2.7 검증 코드 `SD01–SD15`

| 코드 | 의미 | warning 단계 | strict/완료 단계 |
|---|---|---|---|
| `SD01` | `## sonic-dramaturgy` 블록이 없거나 JSON/schema가 깨짐. 최상위/필수 키 누락 포함 | warning(드라마 경로) / info(기타) | error |
| `SD02` | `cut`, `cue`, `LOC`, `dialogue`, `scene`, `motif` 참조 또는 voice moment의 `pause_after` 텍스트 앵커가 해소되지 않음 | error | error |
| `SD03` | 우선 컷에 상세 카드가 없음 | warning | error |
| `SD04` | 같은 큐/레이어가 `foreground`와 `must_remove`에 동시에 있는 등 내부 모순 | error | error |
| `SD05` | dynamics/density 곡선 시간 역전, 0–1 범위 위반, 타임라인 밖 시간, 잘못된 enum(`status` 포함), 중복 scene arc/cut card, confirmed인데 카드/아크 배열이 빔(draft는 warning) | error | error |
| `SD06` | 의도적 침묵이 대사 구간과 겹치는데 예외/덕킹 설명이 없음 | warning | error |
| `SD07` | `lead_ms`/sync tolerance가 컷 길이 또는 모델 통제 가능성과 충돌 | warning | warning(사람 판단 필요) |
| `SD08` | 대사 subtext가 중요한 우선 컷인데 `voice_moments`가 없음 | warning | warning |
| `SD09` | 공간 중심 카드인데 참조 `LOC ## acoustic`가 없음 | warning | error 또는 RUL waiver |
| `SD10` | 보드 `ambience`/`sfx`가 유효한 큐 핀도 아니고 `none(사유)`도 아님. `none(native 생성 음향에 포함)`처럼 소리 존재를 암시하는 자유문 포함 | warning | error |
| `SD11` | `listening-report-v1`이 없거나 우선 컷/씬 아크 coverage가 부족 | warning | error |
| `SD12` | listening report의 `fail`/`conditional`이 fixed/waived/RUL 없이 open으로 남음 | error | error |
| `SD13` | sonic dramaturgy의 기계 판독 가능한 음악 dropout/제거/침묵 범위가 MSC compile과 모순 | warning | error |
| `SD14` | compile 또는 listening report가 현재 SND/board/media hash와 맞지 않음 | warning | error |
| `SD15` | SND 큐 표가 canonical 10열이 아니라 legacy 5열로 읽힘. 커버리지는 제한적으로 복구하되 신규 작성은 canonical 권장 | warning | error |
| `SD16` | listening report 구조 정합성 위반: verdict/reviewer enum, summary 재계산 불일치, `blocking_failures` 양방향 불일치(미기재·잔존), `intended_focus`↔카드 불일치, `post_acceptance` 1:1 불일치, `sound_only` verdict/`prior_context` 누락·모순, `media.sha256` 누락, 전부 unverified | error | error |

커맨드별 코드 소유는 다음과 같다. `validate`/`compile`은 `SD01–SD10`, `SD13`, `SD15`를 주로 검사한다. `report`는 `SD11`, `SD12`, `SD14`, `SD16`을 검사한다. compile freshness를 compile 소비자가 검사하는 경우에도 `SD14`를 쓴다. 같은 문제를 여러 커맨드가 중복 보고하지 않도록 게이트는 최신 커맨드 결과 하나만 소비한다.

초기값은 `warning` 중심이다. 기존 프로젝트를 깨지 않기 위해 `CP2_SONIC_DRAMATURGY=off|warning|on`(기본 `warning`)을 둔다. `off`에서는 컴파일러가 아무 출력도 만들지 않고 기존 프롬프트/게이트 결과가 byte-identical해야 한다. `on` strict 승격은 최소 1개 실제 프로젝트 회귀와 사용자 승인 후에만 한다.

`SD10`의 경계: 보드 문법 자체는 기존 `index_lint`가 소유한다. `sonic_dramaturgy.py`는 사운드 의미를 해석할 수 있는지를 검사한다. 구현에서는 중복 보고를 피하기 위해 `index_lint`가 같은 입력을 검사할 때 `SD10`을 한 번만 출력하거나, 한쪽이 다른 쪽의 normalized result를 소비한다.

### 2.8 SND 큐 표 정규화

EP09처럼 이미 작성된 5열 SND를 전부 손으로 다시 쓰게 하지 않는다. 대신 `sonic_dramaturgy.py`와 `audio_cue_coverage.py`가 공유하는 cue normalizer를 둔다.

- canonical: 현재 SND 템플릿의 10열 표
- legacy: `큐ID | 종류 | 구간·컷 | 용도·연출 | 경로/상태` 5열 표

legacy 표는 `cue_id`, `kind`, `cut_or_range`, `description`, `path_status`만 복구한다. `required`, 권리, source in/out, 덕킹 의도 같은 세부 정보는 없으므로 완전한 canonical로 승격하지 않는다. 이 경우 `SD15`를 warning으로 남긴다. `--strict`에서는 error이므로, 기존 프로젝트는 strict를 켜기 전에 canonical 표로 옮기거나 명시적 waiver를 둔다. 이 규칙은 기존 프로젝트를 읽기 위한 호환층이지 새로운 권장 형식이 아니다.

### 2.9 보드 큐 표기 정리

보드의 `ambience`/`sfx`/`music`은 SND 큐 핀 또는 `none(사유)`이어야 한다. `none(native 생성 음향에 포함)`은 소리가 없다는 뜻인지, 네이티브 소리가 있다는 뜻인지, 어떤 큐인지 알 수 없으므로 strict에서 `SD10`이다.

- 실제로 설계된 소리가 있으면 `AMB-01`, `SFX-04` 같은 큐 핀을 쓴다.
- 설계하지 않은 부수 소리만 있는 비우선 컷은 `none(incidental_unspecified)`를 허용한다. 단, 우선 컷에서는 허용하지 않는다.
- 완전 침묵은 `none(silent_intent)`로 적고 SND에 침묵 사유와 공간층을 남긴다.
- `MUS`는 계속 `MUS-nn` 또는 버전 핀이 있는 `MUS-nn@vN(post_only)` 형식, 혹은 `none(no BGM — 사유)`다.

이 규칙은 새 큐를 억지로 만들라는 뜻이 아니다. “소리가 있다/없다/설계 대상이다”를 기계가 구분하게 하기 위함이다.

### 2.10 테이크 리뷰 `sound_performance`

`take-reviewer`는 기존 기술 검수(`unwanted_audio`, `unwanted_bgm`, voice drift, 실청취)를 유지하고, `native`/`hybrid` 오디오가 있는 우선 컷에 한해 다음 하위 판정을 review JSON에 추가한다.

| 필드 | 질문 | 값 |
|---|---|---|
| `event_accuracy` | 화면의 물리 사건과 소리 사건이 맞는가 | `pass|conditional|fail|unverified|na` |
| `microtiming` | 소리가 사건보다 빠른/늦은 관계가 의도와 맞는가 | `pass|conditional|fail|unmeasured|na` |
| `acoustic_perspective` | 공간 크기·거리·잔향이 LOC/shot size와 맞는가 | `pass|conditional|fail|unverified|na` |
| `breath_voice` | 숨·발성·톤이 라인/감정 의도를 지원하는가 | `pass|conditional|fail|unverified|na` |
| `focus_match` | 가장 중요한 소리가 실제로 전경에 있는가 | `pass|partial|fail|unverified|na` |
| `native_usability` | 네이티브 오디오를 포스트에서 살릴 가치가 있는가 | `usable|partial|unusable|na` |

초기에는 advisory다. 다만 SND의 `status: confirmed` 카드가 명시한 `take_acceptance`이고, 모델 사실상 해당 오디오 통제가 가능하며, 실패가 포스트 수리 불가능한 필수 사건이면 take-reviewer가 reject/conditional 권고 근거로 쓸 수 있다. 측정기가 없거나 들을 수 없는 경우는 `unverified`이며 합격이 아니다.

`sonic-dramaturgy-compile.json`이 없거나 `consumable:false`면 이 루브릭은 적용하지 않고 `not_applicable_no_compile`로 남긴다. 리뷰어가 임의로 카드 내용을 만들어 채우지 않는다.

### 2.11 포스트 `listening-report-v1`

최종 믹스/마스터에 대해 `post/qa/listening-report-v1.json`을 둔다. 이 파일은 사람/에이전트의 실제 청취 판단을 구조화한다. 측정기는 보조 증거를 붙일 수 있지만 semantic verdict를 자동으로 pass하지 않는다.

```json
{
  "schema": "listening-report-v1",
  "media": {"path": "post/ep09_final_1080.mp4", "sha256": "...", "duration_s": 94.292},
  "reviewer": {"type": "self_agent", "independent": false, "listened_ranges_s": [[0.0, 94.292]], "playback_contexts": ["headphones"]},
  "scene_entries": [
    {
      "scene": "S01",
      "arc_verdict": "pass",
      "dynamics_verdict": "pass",
      "sound_only": {
        "performed": true,
        "prior_context": true,
        "verdict": "pass",
        "understood_events": ["crowded gala", "door opening", "cane authority"],
        "missed_events": [],
        "notes": "소리만으로 권위 진입과 공간 변화가 읽힘"
      }
    }
  ],
  "entries": [
    {
      "cut": "S01-C26",
      "intended_focus": "SFX-04",
      "observed_focus": "SFX-04",
      "focus_match": "pass",
      "silence": {"intended": "pressure before cane_tap_1", "observed_s": 1.6, "verdict": "pass"},
      "rhythm": {"intended_relation": "sound_leads_image", "observed_lead_ms": 220, "verdict": "pass"},
      "space": {"verdict": "pass", "note": "large hard marble hall; no bathroom-like short reflections"},
      "voice": {"verdict": "na"},
      "dynamics": {"intended": {"before": 0.35, "impact": 0.85, "after": 0.20}, "verdict": "pass"},
      "post_acceptance_results": [
        {"condition": "two distinct cane impacts are audible in the final mix", "verdict": "pass"},
        {"condition": "crowd reaction reads as held breath or gasp, not cheering", "verdict": "pass"}
      ],
      "technical_refs": ["post/qa/audio-seam.json", "post/qa/loudness-balance.json"],
      "notes": "second tap slightly stronger; supports authority"
    }
  ],
  "summary": {
    "cut_entries": {"pass": 1, "partial": 0, "fail": 0, "conditional": 0, "unverified": 0},
    "scene_entries": {"pass": 1, "partial": 0, "fail": 0, "conditional": 0, "unverified": 0},
    "sound_only": {"performed": 1, "not_performed": 0, "required_missing": 0}
  },
  "blocking_failures": []
}
```

#### 2.11.1 리포트 스키마 최소 계약

- 최상위 필수: `schema`, `media`, `reviewer`, `scene_entries`, `entries`, `summary`, `blocking_failures`.
- `media` 필수: `path`, `sha256`, `duration_s`.
- `reviewer` 필수: `type`, `independent`, `listened_ranges_s`. `playback_contexts`는 선택.
- `scene_entries[]` 필수: `scene`, `arc_verdict`, `sound_only`. `sound_only`에는 `performed`, `verdict`, `prior_context`를 둔다. `dynamics_verdict`는 scene arc에 dynamics가 있으면 필요하다.
- `entries[]` 필수: `cut`, `intended_focus`, `observed_focus`, `focus_match`. `silence`, `rhythm`, `space`, `voice`, `dynamics`는 SND 카드에 해당 설계가 있을 때 필요하다. 카드에 `post_acceptance`가 있으면 각 조건을 `post_acceptance_results[]`로 남긴다.
- verdict 값은 `pass|partial|conditional|fail|unverified|na`다. 의미는 다음과 같다: `pass`=의도가 들림, `partial`=일부만 들리지만 완료 판단은 가능, `conditional`=지정된 수정 또는 감독 판단이 필요, `fail`=의도가 들리지 않거나 반대로 들림, `unverified`=듣지 못했거나 증거 부족, `na`=해당 설계가 없음. `focus_match`는 `pass|partial|fail|unverified|na`만 쓴다.
- 어떤 entry든 `fail` 또는 `conditional`이면 `resolution`이 필요하다: `{"status":"open|fixed|waived", "ref":"RUL-... 또는 QA 경로", "owner":"...", "note":"..."}`. `open`인 항목은 `blocking_failures[]`에 `{target, verdict, reason, resolution_status}`로 복사한다.
- `summary`는 entries와 scene_entries를 각각 집계한다. 기계는 summary를 재계산해 불일치를 검사할 수 있지만, summary 숫자만으로 semantic pass를 만들지 않는다.

필수 규칙:

1. `reviewer.type`은 `self_agent|independent_agent|human_user`다. self review는 숨기지 않고 명시한다.
2. `listened_ranges_s`가 전체 타임라인을 덮지 못하면 미청취 구간은 `unverified`다.
3. `focus_match`, `silence`, `space`, `voice`, `rhythm`, `arc_verdict`, `sound_only` verdict는 청취자가 적는다. LUFS/onset/seam 통과만으로 채우지 않는다.
4. `sound_only`는 화면을 보지 않고 들었을 때 사건·공간·감정 방향이 읽히는지 적는다. `silence`, `acoustic_event`, 비언어 서사 우선 컷이 있는 씬에서는 필수다. 대사 설명형처럼 해당하지 않으면 `performed:false`와 사유를 적는다. 리뷰어가 이미 영상이나 의도를 알고 들었다면 `prior_context:true`를 적는다. self-agent의 sound-only 판정은 독립 관객 테스트와 동일하지 않다.
5. `fail`/`conditional`은 수정 작업 또는 감독 판정(`RUL`)으로 닫는다. 열린 채 완료 보고하지 않는다.
6. 이 보고는 `audio_cue_coverage.py`, `audio_seam_check.py`, `loudness_balance_check.py`를 대체하지 않고 함께 둔다.
7. `playback_contexts`는 선택이다. 폰 스피커/이어폰/모니터 중 실제 들은 환경만 적고, 듣지 않은 환경을 통과로 적지 않는다.

`sonic_dramaturgy.py report`는 최소한 현재 media sha256 일치, 전체 청취 범위, 우선 컷 엔트리, 씬 아크 엔트리, 필수 sound-only 수행 여부, 열린 fail/conditional을 검사한다. 판단 내용의 옳고 그름은 production-qa와 감독이 본다.

구조 정합성(`SD16`, 16회차 검토 P0): 기계는 verdict의 참거짓이 아니라 기록의 완전성·자기일관성을 본다. verdict enum(`focus_match`는 conditional 없음), `reviewer.type` enum, `media.sha256` 필수, `intended_focus`가 카드 `sonic_focus`와 일치, `observed_focus`는 큐 ID 또는 `silence`/`none`(pass인데 관측이 의도와 다르면 모순), `post_acceptance_results`가 카드 조건과 1:1, `sound_only`의 verdict·`prior_context` 필수(수행했는데 verdict 없음/`na`, 미수행인데 pass는 모순), `summary` 재계산 대조, `blocking_failures`와 열린 fail/conditional의 양방향 대조(미기재와 해소 후 잔존 모두 error)를 검사한다. 일부 unverified는 warning으로 표면화하되, 주요 verdict가 전부 unverified면 완료 주장을 할 수 없다(error). 보드가 없으면 참조 검사는 통과가 아니라 `not_evaluated`로 명시하고, confirmed 설계는 보드 없이 검증할 수 없어 error다(draft는 warning).

### 2.12 성공 사례의 레시피화

EP09에서 검증된 실행 판단은 개별 세션 기억에 두지 않고 포스트 참조로 승격한다. 신규 참조 `video-postproduction-skills/sound-editor-mixer/references/native-first-sound-recipes.md`에는 최소한 다음 레시피를 둔다.

1. Whisper 오인식으로 네이티브 오디오를 음소거하기 전 직접 청취 확인
2. 깨끗한 네이티브 공기 구간 채집 시 +14 dB 청취로 반복 호흡/발소리 여부 검증
3. 컷 이음새를 실제 공간 잔향/L-cut tail로 연결하는 조건과 금지 조건
4. 리빌·폭로 전 음악 dropout과 물리음만 남기는 절차
5. 대사/VO 아래 군중·음악 ducking과 dialogue headroom 측정 연결
6. synthetic white noise/sine-wave 대체 금지와 실제 폴리/스톡/네이티브 소스 우선 순서
7. 캐릭터/장소의 비음악 sonic motif를 반복 사용하되 일상 폴리로 희석하지 않는 방법

이 문서는 실행 요령이고, 씬/컷 의도는 계속 SND가 소유한다.

### 2.13 결과 학습 연결

`focus_match`, `sound_only`, `native_usability`, `fail` 사유는 DES-61 결과 원장에 관측 요약으로 적재할 수 있다. 그러나 이 데이터는 청취 판단이므로 자동 승격하지 않는다. 같은 실패가 반복되면 sound-emotion-matrix나 레시피를 수정하되, 승격은 기존 DES-61/DES-67의 근거 규칙을 따른다.

## 3. 파일별 변경 계획

| 배치 | 대상 파일 | 유형 | 내용 |
|---|---|---|---|
| B1 | 이 문서 `docs/design/68-sonic-dramaturgy-and-listening-qa-contract.md` | 신규 | 설계 정본 |
| B2 | `video-preproduction-skills/sound-designer/assets/SND-template.md` | 수정 | `## sonic-dramaturgy` 블록, 최소 필드, 우선 컷 작성 규칙, 예시 추가. 기존 큐/권리 표는 유지 |
| B3 | `video-preproduction-skills/sound-designer/references/sonic-dramaturgy.md` | 신규 | 청취 POV, sonic focus, sonic motif, foreground/mid/background, 침묵 기능, 강약 곡선, 사운드-컷 리듬, 공간 폭/근원거리/오프스크린 방향, 라인 단위 voice moments의 craft 레퍼런스 |
| B4 | `video-preproduction-skills/scripts/sonic_dramaturgy.py`, `video-preproduction-skills/tests/test_sonic_dramaturgy.py` | 신규 | draft/validate/compile/report, `SD01–SD15`, `sonic-dramaturgy-v1`, `sonic-dramaturgy-compile/1`, listening coverage 검사 |
| B5 | `video-preproduction-skills/sound-designer/SKILL.md`, `video-preproduction-skills/production-designer/SKILL.md`, `video-preproduction-skills/production-designer/assets/LOC-template.md`, `video-preproduction-skills/production-director/SKILL.md`, `video-preproduction-skills/performance-director/SKILL.md`, `video-preproduction-skills/film-editor/SKILL.md`, `video-preproduction-skills/video-prompt-engineer/SKILL.md` | 수정 | SND 블록 작성, LOC acoustic 연계·우선 컷 권장 조건, DPLAN 비트/연기 의도/전환 의도와 sonic 카드의 입력·출력 관계, compile 절 소비 및 프롬프트 예산 규칙 |
| B6 | `video-production-skills/take-reviewer/SKILL.md` | 수정 | `sound_performance` 루브릭과 advisory/strict 조건 추가 |
| B7 | `video-postproduction-skills/sound-editor-mixer/SKILL.md`, `video-postproduction-skills/sound-editor-mixer/references/native-first-sound-recipes.md`, `video-postproduction-skills/sound-editor-mixer/assets/listening-report-template.json` | 수정/신규 | sonic dramaturgy 소비, listening report 작성, EP09 성공 레시피화 |
| B8 | `video-preproduction-skills/production-qa/SKILL.md`, `video-preproduction-skills/docs/design/03-artifact-index.md` | 수정 | QA2/QA5/포스트 QA에서 SD 코드·listening report 확인, SND 블록과 보드 표기 규칙 반영, `SOM-nn`을 sonic motif의 블록 내부 ID로 등록 |
| B9 | `video-preproduction-skills/scripts/index_lint.py` 및 관련 테스트 | 수정 | `none(native 생성 음향에 포함)` 류 비기계 판독 값을 `SD10` 연계 경고/strict error로 판정. 기존 `none(사유)`는 유지 |
| B10 | `video-production-skills/scripts/audio_cue_coverage.py` 및 관련 테스트 | 수정 | canonical 10열/legacy 5열 SND 큐 표를 공통 normalizer로 읽고 legacy는 `SD15` warning을 남김 |
| B11 | `video-preproduction-skills/scripts/direction_compile.py`, `qa/test_stage_bridge.py` 관련 연계 | 수정(선택) | `sonic-dramaturgy-compile/1`을 방향 패킷/프롬프트 절 후보로 소비. `off` 시 byte-identical 회귀 |
| B12 | `references/lint-code-registry.csv`, `qa/test_lint_code_registry.py` | 수정 | `SD01–SD15` 등록 및 충돌 검사 |
| B13 | `video-preproduction-skills/docs/design/STATUS.md` | 수정(자동) | `python3 scripts/design_doc_status_check.py index` |

## 4. 수용 기준

1. SND 템플릿이 기존 큐/권리/소스 표를 깨지 않고 `## sonic-dramaturgy` JSON 블록을 포함한다. 기존 문서의 필수 큐와 `use_stage` 규칙은 변하지 않는다.
2. 합성 fixture에서 `sonic_dramaturgy.py validate/compile/report`가 합쳐서 `SD01–SD15`를 조건별로 검출하고, 참조가 맞는 정상 fixture는 error 없이 통과한다.
3. `draft`가 보드/DPLAN/MSC/LOC를 읽어 `consumable:false` 초안을 만들고 SND를 자동 수정하지 않는다. sound-designer가 확인해 넣기 전에는 compile 소비가 불가능하다.
4. 우선 컷만 상세 카드를 요구하고 비우선 컷은 scene arc를 상속한다. 모든 컷에 상세 카드를 강제하지 않는다. 상속 값은 compile 출력에서 `inherited`로 표시된다.
5. compile 출력이 prompt용 짧은 절과 post용 상세 브리프를 분리한다. `MUS`의 정확한 타이밍은 계속 MSC compile이 소유하고, 비다이제틱 BGM은 generation input으로 승격되지 않는다.
6. 모델 사실이 오디오 미세 타이밍 통제를 확인하지 못하면 `lead_ms`/`tolerance_ms`는 prompt 절에서 빠지고 post brief에만 남는다.
7. `CP2_SONIC_DRAMATURGY=off`에서 기존 프롬프트 컴파일/보드 lint/게이트 출력이 byte-identical하다. `warning`에서는 새 SD 경고만 추가된다.
8. 보드 fixture에서 `none(native 생성 음향에 포함)`이 `SD10`으로 검출되고, 유효한 `AMB-01`/`none(incidental_unspecified)`/`none(silent_intent)`는 구분된다.
9. legacy 5열 SND fixture를 `audio_cue_coverage.py`가 제한적으로 읽고 `SD15`를 남긴다. 신규 strict fixture에서는 legacy 표가 error다.
10. take-reviewer가 기술 청취와 별도로 `sound_performance`를 기록하고, 측정 불가는 `unverified|unmeasured`로 남긴다. 자동 측정값이 semantic pass를 만들지 않는다.
11. `listening-report-v1` fixture가 전체 청취 범위·media sha256·우선 컷 coverage·씬 아크 coverage·필수 sound-only 여부를 검증하고, 열린 `fail/conditional`이 있으면 완료로 보고되지 않는다.
12. EP09 구조를 본뜬 무권리 합성 fixture에서 기존 5열 SND를 그대로 둘 때 `SD01`/`SD10`/`SD15`가 나오고, sonic dramaturgy 블록을 추가한 수정 fixture에서 지팡이 장면의 focus·silence·motif·조건부 take acceptance·post acceptance가 compile된다.
13. `python3 -m pytest video-preproduction-skills/tests/test_sonic_dramaturgy.py qa/test_stage_bridge.py -q`, `python3 scripts/design_doc_status_check.py check`, `python3 qa/check_md_links.py`가 통과한다.

## 5. 범위 밖

- 별도 `audio-skills` 실행 하네스, 오케스트레이터, 원장 생성
- TTS/음성 클로닝/음악 생성/스톡 다운로드 실행 방식 변경
- 비다이제틱 BGM의 `post_only` 원칙 변경
- 감정의 정답이나 음악적 취향의 자동 판정
- 모든 컷에 동일한 상세 사운드 카드 강제
- LUFS/onset/seam 측정으로 “영혼 있는 소리”를 자동 판정하는 일
- 사람 또는 에이전트의 전구간 실청취 대체
- DES-30 모션그래픽 리듬이나 DES-51 음악 비트 싱크의 정본 교체

## 6. 한계와 위험

| 위험 | 완화 |
|---|---|
| 작성 부담이 커져 SND 작성이 느려짐 | 우선 컷만 상세 카드, 나머지는 scene arc 상속. `draft`로 초안 생성. 비우선 컷은 sparse 허용 |
| 생성 프롬프트가 길어져 모델 품질 하락 | compile은 짧은 `prompt_audio_clause`만 출력하고 DES-61 예산/우선순위 안에서 소비. 상세 내용은 포스트 브리프로 보냄 |
| dynamics 0–1 수치가 의사정밀도가 됨 | 상대적 청감 강도라고 명시하고 LUFS와 분리. 측정보다는 의도 비교용으로만 사용 |
| AI 네이티브 오디오가 의도대로 생성되지 않음 | take rubric은 초기 advisory. 미세 타이밍은 모델 사실이 확인될 때만 프롬프트에 넣고 아니면 포스트로 인계 |
| MSC/DPLAN/SND 책임 중복 | 소유권 표를 고정하고, 음악 타이밍은 MSC, 부서 선택은 DPLAN, 청취 경험은 SND로 제한. 충돌은 `SD13` |
| 정보형·뮤직비디오 프로젝트에 과적용 | 적용 범위 표를 두고 DES-30/DES-51 정본을 우선한다 |
| 또 다른 Markdown 표 형식 드리프트 | sonic dramaturgy는 JSON 블록으로 검증하고, SND 큐 표는 canonical/legacy normalizer로 흡수한다 |
| self listening을 독립 QA로 착각 | `reviewer.type`과 `independent`를 필수로 기록. 최종 사용자 청취 승인은 별도로 유지 |
| 의미 판단을 측정기가 대체 | `technical_refs`는 보조 증거로만 두고 semantic verdict는 청취자가 기록. 측정 불가는 `unverified` |
| sonic motif를 남발해 클리셰가 됨 | motif는 의미와 재등장 조건을 적고, 카드에 `motif_refs`가 있을 때만 사용한다 |

## 승인 기록

| 날짜 | 전이 | 승인자 | 근거 | 비고 |
|---|---|---|---|---|
| 2026-12-17 | (신규) → `draft` | agent(devin) | 사용자 요청: audio-skills 분리 여부 검토 결과와 EP09 증거를 바탕으로 video-skills 내부 소리 연출 설계 문서 작성 | 초안. 자체 QA 후 `draft-r2`로 보완. [QA 보고](../qa/2026-12-17-des68-sonic-dramaturgy-qa.md) |
| 2026-12-17 | `draft` → `review` | agent(devin) | 자체 QA 통과: 문서 내 JSON 3개 파싱, `design_doc_status_check` 0 error, `check_md_links` 0 broken, doc_check 신규 오류 없음. [QA 보고](../qa/2026-12-17-des68-sonic-dramaturgy-qa.md) | |
| 2026-12-17 | `review` → `approved` | user | 구현 완료 보고(수용 기준 커맨드 107 passed, 프리 1555+프로덕션 266+포스트 648 passed, byte-identical 회귀 확인) 후 사용자 지시 "남은 작업들을 진행해"로 승격 승인 | |
| 2026-12-17 | `approved` → `active` | user | 구현 커밋 b7bc415: sonic_dramaturgy.py·SND 템플릿 블록·craft 레퍼런스·9개 SKILL/템플릿 연계·take/post/QA 계산 배선·B11 direction_compile 소비 완료 | |
