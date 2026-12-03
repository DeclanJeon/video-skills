# 33 — 시대·역사·인물 수묵/그림동화 I2V 스토리텔링 계약 (`DES-33`)

- 문서 ID: `DES-33` · 상태: `draft-r1` · 작성일: 2026-12-03
- 적용 대상: `O-HIST-STORYBOOK` 오버레이가 활성화된 `R-LIVE` · `R-HYBRID` · `R-ANIM-2D` 프로젝트
- 연동 검사기: `video-preproduction-skills/scripts/drama_rhythm_lint.py --profile historical_storybook` · `scripts/thumb_benchmark.py validate-cards`
- 근거 벤치마크: [BMK-HIST-01](../../concept-benchmark/references/bmk-hist-storybook-heojun.yaml) (`DgcZdthiKGN` 60.04초 / 16컷 / 19문장 전수 실측)

---

## 1. 근거 등급과 승격 절차 (`DES-28 §2`)

1. 본 계약은 Threads 역사 그림동화 쇼츠 1편의 프레임·오디오·스크립트 전수 해부에서 도출했다.
2. 초기 등급은 **`warn`**이며, 자체 실험(`EXP-*`) 3회 이상 또는 실제 제작 원장 2회 이상 검증 후 `blocking`으로 승격한다.

---

## 2. 화풍 통제: 90% 저채도 수묵담채 + 4색 서사 포인트

AI I2V 연속 생성에서 가장 흔한 실패는 컷마다 색감·질감이 튀는 스타일 드리프트다.

1. **90% 탈채도 베이스:** 배경·건축·군중·의상의 90%를 한지/먹/회색 톤(`#C3C3B5` · `#515349` · `#20251E`)으로 통제한다.
2. **4색 서사 포인트 락:** 권력(적·금 `#8B1E1E`/`#C8A45D`), 고난의 등잔(호박광 `#E7CFA0`), 사면·전환(연분홍 봄꽃), 유산(황금빛 채광) 등 감정·계절 전환에만 최대 4개 포인트 색을 허용한다.
3. **환경 입자 키네틱스:** 정적 홀드 구간에는 재·눈·종이·햇빛 속 먼지 입자를 배치해 24fps 정적 붕괴를 방지한다.

---

## 3. 인카메라 심리스 전환 & 연기 모핑 상한

NLE 하드컷 대신 Start-to-End 키프레임 I2V(`prev_tail`/`prev_ref` 체이닝, `DR07 <= 30%`)로 컷을 잇되 3가지 전환 패밀리를 교차한다.

| 전환 패밀리 | 활용 지점 | 상한/주의 |
|---|---|---|
| **건축 포털 관통** (`Portal Push-In`) | 대문·창문·문틀 통과 → 시대(외경)에서 인물(내면)로 진입 | 시점 축 일치 필수 |
| **서사 소품 전경 와이프** (`Diegetic Foreground Wipe`) | 소매·기둥·실루엣·문설주·한지가 프레임을 쓸며 다음 컷 오픈 | 인물 중복(`rlm_duplicate_actor`) 금지 |
| **매체 일치 모핑** (`Medium-Matched Morph`) | 먹물 번짐·전쟁 연기·눈안개 전환 | **60초당 최대 3회** (남발 시 단조로움) |

---

## 4. `historical_storybook` 리듬 규격 (`drama_rhythm_lint.py --profile historical_storybook`)

원본은 부감·광각(시대/궁궐)과 극단 클로즈업(약주머니·붓·책)을 교차하므로 일반 드라마의 `WS <= 30%`·`얼굴 CU` 강제를 완화·면제한다.

| 지표 | `historical_storybook` 기준 | 비고 |
|---|---|---|
| **평균 컷 길이 (`ASL`)** | **`2.8s ~ 4.8s`** (기준 `3.75s`) | 컷당 충분한 감상 호흡 확보 |
| **장컷 비율 (`>6.5s`)** | **`<= 25%`** (경고 `>15%`) | 과도한 정지 방지 |
| **길이 변동계수 (`CV`)** | **`>= 0.25`** | 서사 완급 유지 |
| **샷 스케일** | **`WS <= 55%`**, **`CU/MCU/ECU >= 25%`** | **인간 얼굴 CU/MCU 강제 면제** |
| **체이닝 우회 (`DR07`)** | **`<= 30%`** | Start-End I2V 체이닝 우선 |

---

## 5. 각본·오디오·고증 가드

1. **지연 제목 공개 + 연도 닻:** 전체 80~90% 지점까지 작품·업적 명칭(제목)을 보류하고, 3~4개 연도 닻 + 3초 서술문/1.4초 단문 펀치를 교차한다.
2. **사료 추정 어미 (`story.historical_fact_guard`):** 미확정 전승은 `"~전해집니다 / ~했다고 하고"`로 단정을 피한다.
3. **`DES-30` 1.5x 과속 면제:** 쇼츠여도 속사포 배속을 쓰지 않고 **`5.0~6.2음절/초`**의 차분한 낭독 + 큰 전환 직전 **`0.28~0.45s` 의도적 정적 4~6회** + `-14 LUFS`(`LRA <= 4 LU`)를 적용한다.
4. **고증·문자·마법 가루 금지:**
   - 동양 사극에 서양 나사 인쇄기·고딕 아치 등 타 문화권 소품 혼입 금지(`rlm_anachronism`).
   - 읽혀야 하는 한글/한자 문서 클로즈업은 AI 문자 생성 대신 **빈 한지/목판만 생성 후 포스트(`motion-compositor`)에서 정본 문자 합성**.
   - `no glowing magic sparkles, no fairy dust` 고정.

---

## 6. 납품 화면비 & 후반 자막·썸네일

- **세로 납품 (`O-PLATFORM:youtube_shorts/ig_reels`):** 그림동화 몰입 유지를 위해 레터박스 대신 **`native_9x16` 풀블리드**를 권장한다.
- **자막 (`caption-direction`):** `shorts-ko-storybook-singleline` / `longform-ko-storybook-singleline` (1줄 15자 이하, 1.0~1.5초 교체, 전환 정점 1초 공백, 연도·숫자·제목 1단어만 고전 금색 `#E7CFA0` 강조).
- **썸네일 (`DES-29`):** `thumbnail-cards/thumb.historical_storybook.yaml`.
