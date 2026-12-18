# 31 — 내러티브 드라마 리듬·샷스케일·SRS(Shot-Reverse-Shot) 계약

- 문서 ID: `DES-31` · 상태: `active`
- 적용 대상: `R-LIVE`, `R-HYBRID`, `R-ANIM-2D`, `R-ANIM-3D` 및 내러티브 드라마·스토리 숏폼/롱폼(`production_tier: studio_full | hybrid_still_i2v`, 대사 포함). 모션그래픽·데이터 해설 전용 계약인 [DES-30](30-rhythm-dual-format-and-motion-sfx-contract.md)을 보완한다.
- 연동 검사기: `scripts/drama_rhythm_lint.py --board <04_board/index.csv> [--camera-doc <03_conti/CNT.md>] [--profile short_drama|standard_drama] --json`

---

## 1. 컷 리듬 및 샷 밀도 기준

정적 연극·CCTV식 장시간 투샷(평균 5초 이상)을 금지하고, 호흡·리액션·인서트 컷을 통해 서사 밀도를 확보한다.

| 지표 | `short_drama` (<= 3분, 기본) | `standard_drama` (> 3분) | 판정 |
|---|---|---|---|
| **평균 컷 길이 (`ASL`)** | **`<= 3.2s`** (권장 `2.2–3.0s`) | **`<= 4.0s`** (권장 `2.5–3.5s`) | 초과 시 `DR01` FAIL |
| **2.5초 미만 단컷 비율** | **`>= 35%`** (권장 `>= 40%`) | **`>= 25%`** (권장 `>= 30%`) | 미달 시 `DR02` FAIL |
| **5.0초 초과 장컷 비율** | **`<= 15%`** (`> 25%` FAIL) | **`<= 20%`** (`> 30%` FAIL) | 초과 시 `DR03` WARN/FAIL |
| **길이 변동계수 (`CV`)** | **`>= 0.35`** | **`>= 0.35`** | 미달 시 `DR04` FAIL |

---

## 2. 1컷 1발화(Max-1-Speaker-Per-Shot) & Shot-Reverse-Shot (SRS)

- **정적 투샷 금지 (`DR05`)**: 서로 다른 화자 2명 이상(`len(speakers_onscreen) >= 2`)이 한 컷(`duration > 4.0s`) 안에서 2개 이상의 대사(`Dnnn`)를 주고받는 정적 투샷을 금지한다.
- **필수 분할 패턴**:
  `화자 A 발화 (OTS/MCU)` → `청자 B 리액션 (CU, 1.2–2.0s)` → `화자 B 응수 (OTS/MCU)` 또는 `서사 소품 인서트 (ECU, 1.2–2.0s)`.
- 예외가 필요한 롱테이크(원테이크 추격 등)는 1명 이하 발화 또는 무대사 액션으로 설계한다.

---

## 3. 샷 스케일 쿼터 및 카메라 에너지

| 항목 | 기준 |
|---|---|
| **와이드 비율 (`WS` / `EWS`)** | **`<= 30%`** (권장 `<= 25%`) — 전체 컷의 절반을 풀샷으로 채우지 않는다. |
| **클로즈업 비율 (`CU` / `MCU` / `ECU`)** | **`>= 35%`**, 대화 씬 내 인물 `CU`/`MCU` 최소 **10초당 1회** (`0%` 인간 `CU/MCU` = FAIL). |
| **머리 여백(Headroom) 가드** | 인물 대사·감정 컷에서 머리 상단이나 목 위가 프레임 밖으로 잘리지 않는다 (`QA3`/`QA5` `rlm_headroom_cropped` 즉시 반려). |
| **카메라 무브먼트** | 의도된 정적 공포 홀드(`DES-14`/`DES-15`)가 아닌 한 **연속 3컷 이상 `static` 고정 카메라를 금지**한다 (`slow push-in`, `handheld subtle drift`, `OTS rack-focus`, `whip-tilt` 등 배분). |

### 3.1 감정·발화 카메라 샷 설계 조합표 (Emotion-to-Shot Grammar & `DR10`)

캐릭터가 대사를 말하거나 감정을 표현할 때는 전신 풀샷(`WS`/`MS`)에만 머무르지 않고, **오버 더 숄더(`OTS`)·미디엄 클로즈업(`MCU`)·클로즈업(`CU`)·익스트림 클로즈업(`ECU`)** 을 감정 비트에 맞춰 조합해 화자의 얼굴과 감정 묘사가 화면에 선명히 드러나게 연출한다.

| 감정·발화 비트 | 권장 카메라 샷 설계 조합 | 금지 사항 |
|---|---|---|
| **호통·명령·분노** (`Command / Shout / Anger`) | `OTS MCU`(압박 위계 설정) ↔ `타이트 CU`(입 열림·눈썹·턱 근육) | `WS`/`MS` 전신 단독 호통 금지 |
| **은밀한 위협·속삭임** (`Furtive Warning / Whisper`) | `타이트 OTS MCU`(청자 어깨 전경 + 화자 반측면 발화) → `청자 눈 CU/ECU` | 두 인물 전신 풀샷에서 속삭임 금지 |
| **거짓말·비열한 우월감** (`Deception / Smug Triumph`) | `오프액시스 MCU / 전경 OTS` → `피해자 로우앵글 CU` 또는 `손 ECU` | 원경 정면 화보 구도 금지 |
| **억누른 분노·차가운 결의** (`Suppressed Rage / Cold Resolve`) | `MS 푸시인 → MCU → 타이트 CU → 눈/손 ECU` (단계적 타이트닝) | 동일 샷 사이즈·정면 응시 반복 금지 |
| **패닉·긴급 위기** (`Panic / Crisis`) | `핸드헬드 타이트 MCU/CU`(입 벌린 발화) + 짧은 상대/군중 `OTS` 교차 | 배경 군중 속에 화자가 묻히는 와이드 단독 금지 |
| **차가운 명령·관찰** (`Cold Order / Calculation`) | `오프액시스 MCU/CU`(시선 목표 고정) + `청자 리액션 CU` | 시선 대상 없는 단조로운 정면 컷 연타 금지 |

- **`DR10` (보드 기계 검사):** 모든 온스크린 대사·호통 블록(`Dnnn`, `speakers_onscreen` 비-`NAR` 존재)은 화자의 얼굴·감정을 선명히 비추는 **`MCU`/`CU`/`OTS` 컷을 최소 1컷 이상** 포함해야 한다(`WS`/`MS`만 존재 시 `DR10` FAIL).
- **20종 샷 문법 매트릭스 연동:** 감정·서사 비트별 샷 사이즈·앵글·렌즈·배경/환경 연출·9:16 규칙 정본은 [shot-grammar-matrix.yaml](../../cinematographer/references/shot-grammar-matrix.yaml)([CSV](../../cinematographer/references/shot-grammar-matrix.csv))이며 `scripts/shot_grammar.py match` / `check-board`로 조회·검증한다.
- **`rlm_shot_scale_mismatch` (QA3/QA5 시각 검수):** 보드에서 `MCU`/`CU`/`OTS`로 지정된 대사·감정 컷이 실제 생성된 패널·테이크에서 전신 풀샷(`WS`/전신 투샷)으로 밀려 화자 얼굴·입 모양·감정이 작아지면 즉시 반려(`REVISE`)한다.

---

## 4. J/L-컷 오버랩, 체이닝, 소품 불변성

1. **J/L-컷 전환 예산**: 대화 컷 전환의 **`>= 25%`** 는 대사·호흡이 컷 경계를 `0.2–0.8s` 넘나드는 J/L-컷으로 설계하고 P7에서 `finish_ops.crossfade_join(audio_lead_frames)`로 구현한다.
2. **체이닝 우회 남용 금지 (`DR07`)**: 동일 씬 체이닝 관계(`continuous_action`, `angle_change`, `reaction`, `spatial_move`)에서 `start_source="panel"` + `join_exception` 우회가 전체 체이닝 컷의 **`40%`를 초과하면 FAIL** 처리한다. 기본값은 `prev_tail` / `prev_ref`다.
3. **소품 불변성 (`prop_invariance`)**: 핵심 서사 소품(`PRP-*`)은 첫 등장 컷부터 마지막 컷까지 형태·색·존재 여부가 일관되어야 하며, 안전 필터 폴백 시 `REF-LOC`만으로 대체해 소품·인물을 증발시키는 행위를 금지한다.

## 승인 기록

| 날짜 | 전이 | 승인자 | 근거 | 비고 |
|---|---|---|---|---|
| 2026-12-02 | (신규) → `draft` | legacy(소급) | 최초 작성 커밋 52ef9de | DES-75 §2.4 소급 기록 |
| 2026-12-11 | `draft` → `review` | legacy(소급) | 설계·구현 정합 확인 | DES-75 §2.4 소급 기록 |
| 2026-12-19 | `review` → `approved` | user | 사용자 지시 "남은 작업들을 전부 진행하자"(2026-12-19, 기존 구현 문서 상태·승인 기록 소급 정비) | DES-75 §2.4 소급 |
| 2026-12-11 | `approved` → `active` | legacy(근거 커밋) | 구현 커밋 db22cf8 및 회귀 테스트 확인 | DES-75 §2.4 소급 기록 |
