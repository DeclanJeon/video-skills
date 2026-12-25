# 92 — 표정·감정·액션 정밀 매칭 아키텍처 및 감정 앵커 계약 (`DES-92-EAW`)

- 문서 ID: `DES-92-EAW` · 상태: `draft` (2026-12-22)
- 적용: 내러티브 드라마·추격·위기·전투·파트너 보호가 있는 AI 영상 프리프로덕션/프로덕션 프롬프트와 QA3/애니매틱 검수.
- 연계: [DES-57](57-emotion-direction-thread-and-previs-grammar-check.md), [DES-58](58-direction-matching-layer.md), [DES-61](61-direction-realization-loop.md), [DES-63](63-previs-pill-character-drift-and-reverse-analysis.md), [DES-64](64-animatic-review-gate-contract.md), [DES-90](90-action-frame-pack-and-microcut-choreography.md), [DES-91](91-flf2v-bridge-compilation-and-frameatlas-archetypes.md), `nonverbal-communication` 스킬.
- 소유: `performance-director`, `storyboard-artist`, `image-prompt-engineer`, `video-prompt`, `production-qa`, `production-director`.

## 1. 확정된 사용자 결정과 범위

2026-12-22 `agy --conversation=c1d759b2-ef58-4eab-b8ba-ee5108506d92`의 최종 권고에서 사용자는 추천 조합 **`1안 + A안`**을 승인했다.

1. **1안 — `video-skills` 엔진 먼저 업그레이드 후 `EP02` 리빌드**: 아래 4모듈(`표정 4종 감정 앵커`, `FACS/생리 래칫 IPR·VPR 통합 컴파일`, `파트너 보호 물리 잠금`, `연속 호흡 통합 & 감정 QA 게이트`)을 먼저 스킬 엔진에 구현하고 검증한 뒤, 그 파이프라인으로 `EP02` 문제 컷을 리빌드한다.
2. **A안 — 현실 스릴러·보호 중심 호흡**: `EP02 S02~S03`의 `0.33초` 파편 하드컷을 걷어내고 `2.5~3.5초` 연속 핸드헬드 호흡으로 합쳐 서연의 공포·거친 호흡·주머니 속 제로 보호에 몰입시키며, `S04` 기갑 전투는 `1.2~2.5초` 타격 + 서연 긴장 리액션(`OTS/CU`) 교차로 재편한다.

이 문서는 1단계 엔진 설계와 2단계 `EP02` 적용 작업의 단일 정본이다. 구현은 이 문서의 스키마·코드·완료 기준을 빠짐없이 따라야 한다.

## 2. 문제 증거 — 왜 프롬프트 미세조정으로는 안 되는가

`EP02 v5` 독립 시각 검수와 코드 대조에서 확인된 결함은 개별 이미지 실수가 아니라 파이프라인 구조 결함이다.

1. **그림 자체가 대본 감정과 정반대다.**
   - `S03-C14-P1.png`: 하운드가 벽을 부순 직후·오열 고백 직전인데 평화롭게 스마트폰을 보며 미소 짓는 얼굴이다.
   - `S02-C10/C13`(추격 회피), `S03-C04`(제로 기력 방전), `S04-C22`(약점 스캔)에서도 입 다문 광고 모델 표정 또는 카메라 정면 응시가 반복된다.
2. **파트너 아기 쥐 `CHR-09`(제로) 보호가 증발했다.**
   - 추격전 `S02-C07~C20` 14컷 동안 `characters_visible`에서 `CHR-09`가 `0/14`다.
   - 후드집업이 망토처럼 열리고 양팔을 벌리는 파쿠르 포즈는 주머니 속 10cm 아기 쥐를 튕겨 나가게 한다.
   - 숨어 있어야 할 제로가 `S02-C06/C22`에서는 골목 허공에 떠 있다.
3. **`0.33~0.67초` 정지화 하드컷이 공간 연속성을 깬다.**
   - 15초 추격을 16개 별개 이미지로 쪼개 매 0.3~0.6초마다 골목 폭·카메라 축·자세가 리셋된다.
   - `S03-C13~S04-C05` 24초 동안 코앞의 하운드가 화면에서 증발한다.
4. **얼굴 참조 슬롯이 감정과 무관한 평온 미소 앵커로 오염된다.**
   - 컴파일된 `VPR-08.happywan.compiled.txt`는 `Image 1`(미소 짓는 기본 캐릭터 시트)에 `take face`, 키프레임에는 `ignore face`를 지시한다.
   - 따라서 패널 프롬프트만 고쳐도 영상 생성기는 기본 평온 얼굴을 계속 덮어쓴다.
5. **감정 데이터가 비어 있어도 게이트를 통과한다.**
   - `EP02` `04_board/index.csv`의 `emotion_id`, `makeup_rule`, `state_in`, `state_out`는 `0/96` 공란이다.
   - 기존 `direction_gate.py`는 대사 컷에 `emotion_id` 또는 추상 `emotion_tag`만 있어도 통과시키고, QA3는 `identity/continuity/framing/legibility/unwanted_text`만 요구해 감정 진실성을 검사하지 않는다.

## 3. 설계 원칙 — 사투리 보이스 엔진과 같은 4모듈 구조

사투리 TTS가 추상적인 `경상도 화남` 대신 골든 앵커 음원·동적 F0 곡선·어미 규칙·호흡/템포 QA로 분해했듯, 시각 감정도 추상 형용사(`다급`, `박진감`)를 그대로 쓰지 않고 4개 독립 채널로 분해한다.

### Module A — 캐릭터 감정 골든 앵커 팩 (`Expression Golden Anchors`)

주연·반복 등장 인물은 평온 시트 1장만 쓰지 않고 최소 4종 감정 기준 얼굴/상체 레퍼런스를 생성·승인·고정한다.

| 상태 ID | 용도 | 필수 관찰 요소 | 금지 |
|---|---|---|---|
| `calm` | 일상·설명·정적 대화 | 기본 정체성, 힘 빠진 턱, 자연 시선 | 과도한 미소·광고 포즈 |
| `panic_fear` | 추격·생명 위협·시간 압박 | AU1+2+4+5+20+26 계열, 위협 곁눈질, 얕은 호흡, 땀 | 미소(AU12), 렌즈 정면 응시, 룩북 포즈 |
| `tearful_cry` | 오열·고백·관계 붕괴 | 충혈, 눈물 경로, 입술 떨림, 코/윗입술 긴장 | 패션 눈물, 즉시 깨끗한 피부 |
| `fierce_resolve` | 각성·결의·반격 | 고정 시선, 턱선/입술 압력, 눈썹 하강, 통제된 호흡 | 갑작스러운 영웅 미소, 승리 포즈 |

스키마는 기존 `gallery.json`의 `golden_anchors[]`를 확장한다. 기존 `angle/lighting/sim_to_canon/sha256` 외에 다음을 허용한다.

```json
{"path": "anchors/panic_fear.png", "emotion_state": "panic_fear", "emotion_family": "fear", "emotion_id": "EMO-05", "sha256": "<hex>", "approved_by": "user"}
```

- `emotion_state`는 `calm|panic_fear|tearful_cry|fierce_resolve` 또는 프로젝트 확장 slug를 쓴다.
- `emotion_id`는 DES-58 `emotion-direction-matrix.csv`의 정확한 ID다.
- `gallery_check.py`는 기존 경로/해시 무결성 규칙을 유지하고, 반복 인물의 감정 앵커 커버리지를 보고한다. 엔진 첫 도입 시 기존 프로젝트를 깨지 않기 위해 커버리지 부재는 경고로 시작하되, strict 프로젝트는 차단한다.
- 앵커 생성은 유료/외부 이미지 실행이 아니라 **프리프로덕션의 승인된 REF 생성 절차**를 따른다. 이 문서는 자동 생성 권한을 주지 않는다.

### Module B — FACS 얼굴 근육 분해 + 생리 누적 래칫 (`FACS + Physiological Ratchet`)

`(emotion_id, intensity 1..5)`를 추상 형용사가 아니라 얼굴 4부위·시선·생리 상태로 강제 컴파일한다.

새 정본 CSV: `video-preproduction-skills/performance-director/references/emotion-facs-map.csv`

| 컬럼 | 의미 |
|---|---|
| `emotion_id` | DES-58 정확한 감정 ID |
| `intensity_min`, `intensity_max` | 적용 강도 범위 |
| `facs_au` | 보조 AU 목록(예: `AU1+AU2+AU4+AU5+AU20+AU26`) |
| `facial_microaction_ko` | 한국어 관찰 서술(눈썹 안쪽 상승·미간 수축·윗눈꺼풀 확장 등) |
| `facial_microaction_en` | 영어 생성 프롬프트용 서술 |
| `gaze_rule` | 시선 규칙(예: 위협 방향 곁눈질 ↔ 보호 대상 확인; 렌즈 응시 금지) |
| `breath_rule` | 호흡 규칙(얕은 가쁜 호흡, 흡기 정지 등) |
| `physiology_rule` | 땀·충혈·머리 헝클어짐 등 누적 상태 |
| `negative_constraints` | `no smile`, `no direct camera gaze`, `no lookbook pose` 등 |
| `evidence_refs`, `confidence` | DES-58 근거 카드/신뢰도 체계 |

`direction_compile.py`는 감정 행이 해석되면 기존 `expression` 절 외에 `facs_expression`/`facs_expression_en` 절을 추가하고 `negative_constraints`를 `never`에 병합한다. 절 우선순위는 카메라 다음, 조명보다 앞이다. 예산 초과 시 `extras`부터 버리고 감정·보호 절을 먼저 지운 채 넘기지 않는다.

생리 래칫은 역행 금지다. 같은 씬의 연속 행동 체인에서 `sweat_level`, `hair_disorder`, `breathlessness`, `eye_redness`는 명시적 회복 이벤트 없이 감소하지 않는다. 보드 `end_state` JSON에는 선택 키를 허용한다.

```json
{"position":"골목 벽","posture":"벽에 몰림","gaze":"뒤쪽 하운드","hands":"왼손 주머니 보호","props":"PRP-05","physiology":{"sweat_level":2,"hair_disorder":1,"breathlessness":3}}
```

`emotion_action_lint.py`는 이 값이 있는 연속 체인에서 감소하면 `EAL04`를 낸다. 값이 없는 레거시 컷은 추정하지 않는다.

피사체 종속성은 보드 선택 컬럼 `facs_subject_scope`로 선언한다. 값은 `human|mixed|nonhuman`이며 빈 값은 레거시 호환을 위해 `human`으로 간주한다. `nonhuman` 컷에서는 인간 얼굴 근육·눈물·메이크업 규칙을 생성 프롬프트에 넣지 않고, 감정 matrix가 암묵적으로 선택한 인간형 shot-grammar도 사용하지 않는다. 대신 보드의 중립적 `shot_size`/`camera_motion`만 `board-camera` 절로 전달한다. 사람이 명시적으로 `sg_rule`을 고정한 경우는 사람 판단으로 간주해 유지한다. `mixed` 컷은 인간 리액션 소유자를 `characters_visible` 앞쪽에 둔다. 현재 컴파일러는 종속 캐릭터 ontology를 추론하지 않으므로, richer species schema가 들어오기 전까지 이 ordering과 scope 선언이 계약이다.

### Module C — 서브텍스트·파트너 보호 물리 잠금 (`Attachment & Action-Verb Lock`)

감정은 얼굴 표정만이 아니라 물리적 행동·저항·보호 대상으로 고정한다. 씬 단위 잠금은 프로젝트 로컬 정본 `04_board/direction/scene-locks.json`에 둔다.

```json
{
  "schema": "scene-lock-v1",
  "locks": [
    {
      "scene": "S02",
      "characters": ["CHR-01"],
      "protected_partner": "CHR-09",
      "partner_visibility": "concealed_allowed",
      "physical_lock": "후드집업은 가슴 중간까지 잠겨 있고, 왼손은 항상 왼쪽 주머니 속 아기 쥐를 감싸 쥐며 한 손만 자유롭다.",
      "physical_lock_en": "hoodie zipped to mid-chest; her left hand constantly shields the infant mouse inside the left pocket, leaving only one free hand",
      "resistance": "추격 속도와 벽·상자·비탈이 자유로운 파쿠르를 방해한다.",
      "forbidden_motion": ["parkour flourish", "open fluttering hoodie", "both arms spread wide", "direct camera gaze", "smile"],
      "threat_visibility": "위협 실루엣·그림자·파편 중 하나가 같은 프레임 또는 직접 원인 컷에 남는다",
      "reaction_requirement": {"character": "CHR-01", "window": 3, "markers": ["OTS", "CU", "reaction", "guard"]},
      "applies_to": {"segments": ["action", "crisis"], "cut_ranges": ["S02-C07..S02-C20", "S03-C01..S03-C14"]}
    }
  ]
}
```

`direction_compile.py`는 보드 행의 씬/컷/세그먼트가 잠금과 일치하면 `physical_lock`/`physical_lock_en` 절과 `forbidden_motion`을 컷 패킷에 넣는다. 이 절은 캐릭터 기본 앵커보다 우선한다. `partner_visibility=required`면 `emotion_action_lint.py`가 보호 대상 누락을 `EAL03` 차단으로 본다. `concealed_allowed`여도 손·주머니·몸짓에 보호 행동이 보드/패널 프롬프트에 있어야 한다.

### Module D — 액션-감정 호흡 연결기 (`Action-Reaction Weave & State Bridge`)

`DES-90`의 `8/16/32f`는 **한 연속 샷 안의 키프레임/타격 프레임**이지 별개 정지 이미지 하드컷을 정당화하는 규칙이 아니다. 추격·위기 시퀀스에서 생존·보호 감정이 핵심이면 다음 규칙을 적용한다.

1. **연속 궤적 통합**: 대사 없는 추격/도주 체인에서 `1.5초` 미만 컷이 3개 이상 연속되고 같은 씬·같은 공간·같은 인물을 `continuous_action/spatial_move/reaction`으로 잇는 경우 `EAL01`을 낸다. 기본 해결책은 `2.0~3.5초` 연속 트래킹 샷으로 묶는 것이다.
2. **콜-리스폰스 3박자**: `[위협의 공격] → [주인공의 겁먹은 얼굴 + 보호 행동 + 위협 잔존 증거] → [물리적 결과]`가 연결돼야 한다. 위협이 2개 연속 컷에서 완전히 증발하면 `EAL05` 경고/차단 후보다.
3. **상태 브리지**: 연속 체인 컷 `N`의 `end_state`는 컷 `N+1`의 시작 자세·손 위치·지퍼·보호 행동과 모순되지 않아야 한다. 명시적 `join_exception`이 없는 리셋은 차단 후보다.
4. **리액션 의무**: 기갑/액션 클라이맥스도 타격만 나열하지 않고 주인공 `OTS/CU` 긴장 리액션을 일정 비율 이상 유지한다. 씬 잠금의 `reaction_requirement`가 대상 인물·window·marker를 선언하고, 연속 액션 window 안에 선언된 리액션 증거가 없으면 `EAL06` 경고를 낸다. 초기값은 액션 3컷당 1개 이상이다.

## 4. 엔진 통합 지점

### 4.1 보드 메타데이터 필수화 — `emotion_action_lint.py`

새 스크립트 `video-preproduction-skills/scripts/emotion_action_lint.py`는 읽기 전용 JSON/텍스트 리포트를 낸다. 모드는 `CP2_EMOTION_ACTION=off|warning|on`(기본 `warning`)이며 `on`에서 error는 종료 1이다.

| 코드 | 기본 심각도 | 규칙 |
|---|---|---|
| `EAL01` | warning | `1.5s` 미만 무성 연속 추격/액션 컷 3개 이상 — 연속 트래킹 샷 통합 권고 |
| `EAL02` | error in `on` | `segment=action/crisis` 또는 위협/추격 키워드 컷에 정확한 `emotion_id`가 없거나 `emotion_tag` 근사 신뢰도가 low |
| `EAL03` | error in `on` | 씬 잠금의 `protected_partner`가 요구 visibility/보호 행동 없이 누락 |
| `EAL04` | error in `on` | 생리 래칫 수치가 연속 체인에서 근거 없이 감소 |
| `EAL05` | warning | 위협 잔존 증거가 연속 액션 체인에서 장시간 증발 |
| `EAL06` | warning | `reaction_requirement` window 안에 선언된 주인공 OTS/CU/보호 리액션 증거가 없음 |

`EAL02`를 위해 `direction_matrix.py`의 자연어 감정 제안은 `박진감`, `절박`, `추격`, `오열` 등 한국어 현장 태그 동의어를 보강한다. 정확한 `emotion_id`가 없는 컷은 자동으로 실패시키지 않고 `approximated`를 표시하되, strict 모드의 위기/액션 컷은 사람이 ID를 확정해야 한다.

### 4.2 방향 패킷 컴파일 — `direction_compile.py`

- 입력 다이제스트에 `emotion-facs-map.csv`와 `scene-locks.json`을 포함한다. 변경되면 `DG02` stale이 된다.
- `compile_cut()`은 다음을 추가한다.
  - `clauses.facs_expression`, `clauses.facs_expression_en`
  - `clauses.physical_lock`, `clauses.physical_lock_en`
  - `never[]`에 FACS/잠금 negative constraints 병합
  - `emotion.family`, `emotion.intensity`, `emotion.facs_rule` 메타데이터
  - `facs_subject_scope=nonhuman`에서는 인간형 `expression/facs/makeup` 절과 감정 matrix 암묵 카메라를 억제하고 중립적 `board-camera` 절을 사용한다
- `render_for_cuts()` 우선순위는 `camera > facs/expression > physical_lock > light > environment > makeup > extras` 순으로 조정한다. 기존 `expression` 절은 유지하고 FACS가 이를 더 구체화한다.
- 출력은 여전히 파생 데이터이며 사람이 쓴 VPR 원문을 직접 수정하지 않는다. 사이드카 첨부·GMF 해시 경계는 DES-61/37 그대로다.

### 4.3 이미지 프롬프트(IPR) 주입 — `image-prompt-engineer`

`image-prompt-engineer/SKILL.md`의 필수 절차를 강화한다.

- 패널 프롬프트는 `direction-packet-v1.json`의 `facs_expression`, `physical_lock`, `makeup`, `environment` 절을 참고해야 한다.
- 공포/위기 `intensity >= 3` 패널에서 `미소`, `직접 카메라 응시`, `lookbook pose`는 hard negative다.
- 패널은 단일 순간이므로 `시작→정점→정착` 전체를 한 장에 넣지 않고 현재 패널 순간의 정점 상태만 쓴다.
- 프롬프트 자동 생성 스크립트가 없는 현재 구조에서는 이 규칙이 부서 필수 입력이다. 후속 자동화는 `direction_packet`을 소비하는 `IPR` 생성기를 추가할 수 있다.

### 4.4 감정 앵커 참조 선택 — `cp2/refplanner.py`

기존 플래너는 인물당 첫 `identity_ref`를 고른다. 이제 다음 우선순위로 고른다.

1. 컷들의 지배 감정과 정확히 같은 `emotion_id`를 가진 앵커
2. 같은 `emotion_family` 또는 `emotion_state`를 가진 앵커
3. 기본 `identity_ref`(기존 동작 폴백)

카탈로그 자산은 선택 필드 `emotion_id`, `emotion_family`, `emotion_state`, `anchor_state`를 가질 수 있다. 플래너 출력은 선택된 앵커에 이 필드를 보존하고 `planner.notes`에 `emotion_anchor:<CHR>:<state>`를 남긴다. 감정이 크게 다른 컷들이 한 GEN에 섞이면 앵커 하나로 덮지 말고 GEN 분할을 권고하는 노트를 남긴다.

### 4.5 QA3 감정 진실성 — `check_sheet_evidence.py`

QA3 검수 축에 여섯 번째 필수 항목 `emotional_truth`를 추가한다.

- 위기/공포/슬픔/결의 컷에서 감정과 반대되는 미소·뷰티 포즈·직접 렌즈 응시가 없는가?
- 보호 대상이 있으면 손·주머니·품·시선 중 하나로 보호 행동이 읽히는가?
- 위협의 원인이 컷 또는 직접 원인 컷에 실루엣/그림자/파편/반응으로 남는가?
- 생리 상태(땀·충혈·머리 헝클어짐)가 직전 컷과 모순되게 리셋되지 않는가?

스펙의 `review.checks.emotional_truth`가 없으면 `recorded_pass`가 될 수 없다. 사람 관찰 기록이며 자동 비전 인증으로 오인하지 않는다.

### 4.6 애니매틱/브리지 경고 — `stage_bridge.py`

`stage_bridge.py`는 `emotion_action_lint` 결과를 `direction_gate`처럼 읽기 전용으로 표면화한다. 초기에는 경고, `CP2_EMOTION_ACTION=on`에서는 strict findings로 승격한다. 기존 프로젝트는 `04_board/direction/emotion-action-waiver.json`의 사유·승인자로 면제할 수 있다.

## 5. `EP02` 적용 작업 정본 (엔진 완료 후 순서)

아래는 승인된 `1안 + A안`의 `EP02` 적용 체크리스트다. 어느 항목도 생략하지 않고, 유료 영상/음악 생성은 기존 `AP-VID`/`AP-MUS` 승인 전까지 실행하지 않는다.

1. **보드 메타데이터 복구**
   - `S01~S05` 96컷의 `emotion_tag`를 사람 검토 후 정확한 `emotion_id`로 확정한다.
   - 추격/위기 구간은 `EMO-05`, `EMO-18`, `EMO-09`, `EMO-11`, `EMO-04` 등을 기계 근사가 아니라 컷별 의도로 배정한다.
   - `makeup_rule`, `sound_rule`, `light_color_rule`은 감정 행의 기본 연결값을 채우고 필요한 예외만 기록한다. `facs_subject_scope`는 인간/혼합/비인간 피사체를 명시해 기계·야수 컷에 인간 FACS가 새지 않게 한다.
2. **씬 잠금 작성**
   - `04_board/direction/scene-locks.json`에 `S02~S03` 서연+제로 보호 잠금과 `S04` 은랑자 전투/서연 리액션 잠금을 작성한다.
   - 후드 지퍼, 왼손 보호, 파쿠르 금지, 제로 concealed 허용 여부, 하운드 잔존 증거를 명시한다.
3. **감정 앵커 생성·승인**
   - `CHR-01` 서연의 `calm/panic_fear/tearful_cry/fierce_resolve` 4종 앵커를 승인된 이미지 절차로 생성·검수한다.
   - 필요 시 `CHR-15` 은랑자와 `CHR-09` 제로의 상태 앵커도 추가한다.
   - `gallery.json`에 SHA-256과 승인자를 기록하고 reference catalog에 `emotion_state/emotion_family/emotion_id`를 태깅한다.
4. **컷 통합 설계(A안)**
   - `S02~S03` 무성 추격 파편을 `2.5~3.5초` 연속 핸드헬드 트래킹 샷으로 통합한다.
   - 각 통합 샷은 `start keyframe → continuous action → end keyframe`과 콜-리스폰스 3박자를 가진다.
   - `S04`는 `1.2~2.5초` 기갑 타격 + 서연 `OTS/CU` 긴장 리액션을 교차한다.
   - 러닝타임 `212.0s`와 대사 타이밍을 깨지 않도록 컷 경계/대사 `Dnnn`은 `index_lint`와 `speech-timing` 검사로 고정한다.
5. **불량 패널 교체**
   - 최소 교체 후보: `S02-C10`, `S02-C13`, `S03-C04`, `S03-C14`, `S04-C22` 및 새 통합 샷에 필요한 시작/끝 패널.
   - 패널 프롬프트는 FACS/물리 잠금/생리 누적/하드 네거티브를 포함하고, 시트는 최대 8셀 규칙으로 재조립한다.
6. **참조 계획·프롬프트 재컴파일**
   - `direction_compile compile` → `prompt_assemble build` → `refplan_check` → `prompt_batch_check` 순서로 재생성한다.
   - `identity_ref`가 감정 앵커로 선택됐는지, 패널 참조가 `ignore face`로 감정을 지우지 않는지 확인한다.
7. **애니매틱 vNext 및 QA**
   - 새 `06_animatic/vNN/animatic.mp4`를 만들고 컷별 `story_flow/rhythm/emotion_fit/legibility` 검수를 기록한다.
   - QA3 spec에 `emotional_truth`를 포함해 실제 시트를 다시 검수한다.
   - `emotion_action_lint`, `direction_gate`, `index_lint`, `animatic_review verify`, `generation_manifest check`를 실행한다.
8. **GMF/크레딧 재고지**
   - 컷·패널·참조가 바뀌면 GMF를 재동결하고 `credit_estimate`를 새로 고지한다.
   - 기존 `AP-VID`/`AP-MUS`는 새 basis 해시와 다르면 재승인 없이 유료 생성하지 않는다.

## 6. 비목표·금지

- 이 설계는 `AP-VID`/`AP-MUS` 유료 비디오/음악 생성을 승인하지 않는다.
- `EP02`의 대본 캐논(`SCR.md`)을 임의로 바꾸지 않는다. 컷 설계 변경이 대사·타이밍과 충돌하면 사람 검토를 거친다.
- 자동 비전 모델이 없는 상태에서 QA3를 “AI가 감정을 인증했다”고 주장하지 않는다. `emotional_truth`는 사람/독립 검수 기록이다.
- `DES-90` 프레임 팩을 폐기하지 않는다. 다만 그 프레임을 별개 하드컷으로 오용한 구조를 교정한다.
- 외부 이미지/영상 생성을 자동 반복 재시도하지 않는다. 불확실/타임아웃 작업은 기존 출력과 실행을 대조한 뒤 사용자 승인 하에 진행한다.

## 7. 테스트·완료 기준

### 엔진 완료 기준

1. `emotion-facs-map.csv`가 `direction_matrix` 검증을 통과하고 최소 `EMO-04/05/09/11/18/25`를 커버한다.
2. `direction_compile` 테스트가 FACS 절·물리 잠금 절·negative 병합·inputs digest stale을 증명한다.
3. `refplanner` 테스트가 `panic_fear` 앵커를 기본 calm 앵커보다 우선 선택하고, 메타데이터 없는 카탈로그에서는 기존 결과를 유지함을 증명한다.
4. `emotion_action_lint` 테스트가 `EAL01..EAL06` 각각의 양성/음성 fixture를 증명하고, `gallery_check`가 반복 인물의 4종 감정 앵커 커버리지를 warning/strict로 구분함을 증명한다.
5. `check_sheet_evidence` 테스트가 `emotional_truth` 누락 시 `recorded_pass` 불가, 포함 시 통과를 증명한다.
6. `python3 qa/run_gates.py --quick`가 통과한다. 실패가 있으면 원인과 기존 실패 여부를 구분해 보고한다.

### `EP02` 적용 완료 기준

1. 96컷 중 위기/액션/대사 컷의 정확한 `emotion_id`가 채워지고 `EAL02` error가 0건이다.
2. `S02~S03` 보호 잠금이 모든 해당 컷의 패킷에 컴파일되고 `EAL03`이 0건이다.
3. 불량 패널 교체 후 QA3 `emotional_truth`가 포함된 `recorded_pass`를 얻는다.
4. 새 애니매틱이 빌드되고 `animatic_review verify`가 `exit 0`이다.
5. `AP-VID`/`AP-MUS` 유료 생성 전 새 크레딧 고지와 사용자 재승인이 있다.

## 승인 기록

| 날짜 | 전이 | 승인자 | 근거 | 비고 |
|---|---|---|---|---|
| 2026-12-22 | (신규) → `draft` | user | `agy` 세션 권고의 추천 조합 `1안 + A안`을 사용자가 “니 추천안으로 진행하면 된다”로 승인 | 엔진 우선, 유료 생성 금지 유지 |

### 2026-12-22 엔진 검증 메모

- DES-92 직접 영향 테스트는 통과했다: preproduction 대상 묶음 **91 passed**, root/gallery/direction 대상 묶음 **44 passed**.
- quiet host에서 `python3 qa/run_gates.py --quick`를 재측정해 **15/17**을 확인했다. `prod`/type/docs/package/render-evidence 계열은 모두 통과했고, 실패는 preexisting previs/V2V 4건과 root orphan script/`plateforge` 2건이다. DES-92가 의도적으로 추가한 메타데이터/negative 절을 legacy 테스트가 고정하지 않았던 계약 드리프트 3건과 파일럿에서 발견한 species/camera leakage·리액션 비율 공백은 커밋 `e038843`으로 해소했다. 이후 `EAL06` 마커가 `CU`/`OTS`를 부분문자열로 오탐하던 문제를 커밋 `02ce1f6`에서 토큰 경계 매칭으로 수정하고 회귀 테스트 2건으로 고정했다.
- 따라서 설계 상태는 아직 `draft`를 유지한다. 엔진 회귀는 해소됐지만 EP02의 실제 패널/애니매틱/QA3 `emotional_truth` 재검수가 끝나지 않았기 때문이다. QA3 probe는 `qa/QA3-spec.json`(sha256 `d580d44a9da9666e3b2b1995e110b0bcd2cc28bcb38b4f200edeecd568b37f44`)에 `emotional_truth: FAIL`·`blocked`로 기록됐고, 지적 패널은 `S02-C10-P1`, `S02-C13-P1`, `S03-C14-P1`, `S04-C22-P1`이다.
- EP02 적용 전 실제 스키마 호환 결함 두 건(`--json` 플래그, `none(silent_action)`/`join_relation` 해석)을 수정했고 회귀 테스트로 고정했다.
- FACS 맵의 `SRC-EKMAN-FACS` 인용은 원문 미열람 상태라 제거하고, 내부 DES-61 가설+열람된 craft source 근거로 낮췄다.

### 2026-12-22 EP02 메타데이터 파일럿 기록

EP02(`/home/declan/Documents/Media_Studio/10_시리즈/myeonggyeong-12seal/s1/ep02`)에 엔진을 비파괴적으로 적용했다. 보드는 `04_board/index.pre-des92-backup.csv`로 먼저 백업했고, 대본 `SCR.md`와 기존 이미지/영상 자산은 수정하지 않았다.

- 정확한 `emotion_id`는 96/96컷에 사람 검토형 dominant emotion으로 채워졌다. 원래 `emotion_tag`는 뉘앙스 감사용으로 유지했다.
- `sound_rule`, `light_color_rule`, `makeup_rule`은 정확한 감정 행의 matrix 기본값으로 96/96컷 채워졌다.
- `S02~S03` 서연+제로 보호 잠금, 위협 잔존 잠금, `S04` 서연 리액션/전투 위협 잠금이 `04_board/direction/scene-locks.json`에 작성됐다.
- 서연이 보이는 보호 구간 22컷의 `end_state.hands`에 왼손/주머니 보호와 오른손 제한을 명시했다. 특히 `S03-C04`는 제로 추락 직후 받쳐 보호하는 손 상태로 정리했다.
- strict 린트(`CP2_EMOTION_ACTION=on`)는 exit 0이다. `EAL02/EAL03/EAL04/EAL05`는 0건이고 남은 7건은 재편이 필요한 `EAL01` microcut 경고 6건과 `EAL06` 리액션 비율 경고 1건(`S04-C12`)이다.
- `facs_subject_scope`는 96/96컷에 채워졌다(`human` 29, `mixed` 19, `nonhuman` 48). 재컴파일된 direction packet은 exact emotion 96/96, 관련 인물 컷 27개의 `physical_lock` 절, human/mixed 범위 48개의 `makeup` 절을 포함한다. machine-only 컷은 인간 FACS/메이크업 없이 중립적 `board-camera` 절을 받는다. 대표 검증 컷은 `S02-C07`, `S02-C10`, `S03-C14`, `S04-C13`, `S04-C22`다.
- 파일럿 중 실제 EP02 포맷 호환 결함 두 가지를 발견해 엔진에 회귀 테스트와 함께 반영했다: `dialogue=none(silent_action)` 해석, `join_relation` 읽기. 또한 scene-lock JSON은 설계 정본대로 `cut_ranges: ["S02-C07..S02-C20"]` 문자열과 `forbidden_motion` 배열을 사용해야 한다.
- 후속 리빌드 단위·교체 패널·필요 앵커·게이트는 EP02 `qa/des92-ep02-rebuild-plan.json`에 기록됐다. 파일럿 시점 해시는 board `526bafffddd69f8cd491508ac05234db68ed6b9174f1dc77f6c1d0476f53a561`, scene-locks `022f3963c0dbe0a3462d36c5c6b85c0d7bb2aa711a6ab4fc7f37811fa1b7a8dc`, direction packet `a974a75e01d822b5a36110b2b06a05cc1380068805b77105e34cddf9315478c1`, rebuild plan `de40e1d4c2b9821633576d49e20bfce76a7b040f8e627c1c7f210567c4b2d3c4`다. 유료 생성은 여전히 중지 상태다.
