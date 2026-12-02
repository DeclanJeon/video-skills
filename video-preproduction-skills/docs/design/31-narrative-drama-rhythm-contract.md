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

---

## 4. J/L-컷 오버랩, 체이닝, 소품 불변성

1. **J/L-컷 전환 예산**: 대화 컷 전환의 **`>= 25%`** 는 대사·호흡이 컷 경계를 `0.2–0.8s` 넘나드는 J/L-컷으로 설계하고 P7에서 `finish_ops.crossfade_join(audio_lead_frames)`로 구현한다.
2. **체이닝 우회 남용 금지 (`DR07`)**: 동일 씬 체이닝 관계(`continuous_action`, `angle_change`, `reaction`, `spatial_move`)에서 `start_source="panel"` + `join_exception` 우회가 전체 체이닝 컷의 **`40%`를 초과하면 FAIL** 처리한다. 기본값은 `prev_tail` / `prev_ref`다.
3. **소품 불변성 (`prop_invariance`)**: 핵심 서사 소품(`PRP-*`)은 첫 등장 컷부터 마지막 컷까지 형태·색·존재 여부가 일관되어야 하며, 안전 필터 폴백 시 `REF-LOC`만으로 대체해 소품·인물을 증발시키는 행위를 금지한다.
