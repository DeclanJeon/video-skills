# 한국 영화리뷰 연출·편집·자막·호흡·저작권 실전 플레이북 (`R-REVIEW` v2.0)

- 근거 자료: `flucto` CLI 실측 코퍼스([DES-89 34개 레퍼런스](../video-preproduction-skills/docs/research/2026-12-21-movie-anime-review-30refs-corpus.md)) + 한국 대표 영화리뷰 6채널(`지무비`, `고몽`, `김시선`, `은막의 사유`, `기묘한 케이지`, `리뷰엉이`) 대본·타임스탬프·자막·호흡 교차 분석 (2026-12-21~22)
- 실행 엔진: [`scripts/review_mode.py`](../scripts/review_mode.py) · 안전 게이트: [`scripts/review_fairuse_lint.py`](../scripts/review_fairuse_lint.py)
- 관련 스키마: [`review-script-v1.schema.json`](schemas/review-script-v1.schema.json) · [`review-edl-v1.schema.json`](schemas/review-edl-v1.schema.json)

---

## §1. 한국형 영화리뷰 5대 스토리텔링 아키타입

한국 영화리뷰의 핵심은 평론가식 감독 인터뷰 에세이가 아니라 **시청자가 영화의 실제 내용(인물·사건·갈등·반전·결말)을 명확히 이해하도록 스토리로 들려주고, 그 이야기에 정확히 맞는 영화 클립으로 편집하는 것**이다.

| 아키타입 (`archetype`) | 대표 채널 결 | 기본 서브모드 / 스포일러 / 카드 사용 | 핵심 서사 공식 |
|---|---|---|---|
| **`kr_story_walkthrough` (기본값)** | `지무비`, `고몽`, `달빛뮤즈`, `킹무비` | `review_summary` / `full_spoiler` / **`clip_only_story=true` (카드 0%)** | **도입 위기 사건 → 인물·배경 설정 → `DX_QUOTE` 배우 육성 → 사건 고조·추격 → 반전·진실 → 결말·여운** (모든 세그먼트가 시각적으로 검증된 영화 클립에 1:1 매칭됨) |
| `kr_promo_cliffhanger` | `김시선`, `지무비` (신작·OTT 홍보 유도형) | `review_summary` / `none` (`ending_withheld=true`, `clip_only_story=true`) | **중반 위기 In-Medias-Res 직투입 → 단일 주인공 시점 고정 → `[VO 상황 라벨] ↔ [DX_QUOTE 배우 육성] ↔ [VO 속마음 번역]` 핑퐁 → 82~90% 클라이맥스 직전 절단 + 합법 OTT/극장 유도** (시장 대체성 0%) |
| `kr_ending_thesis` | `은막의 사유`, `기묘한 케이지`, `백수골방`, `이동진` | `review_critique` / `partial_split` / `clip_only_story=false` | **오독 역전 테제 → 2문장 배경+스포 경계 → 비선형 단서 1·2·3 역추적(초반↔엔딩·감독 GV 대조) → 의미 역전 회수 → 토론 질문** (비평이 주 `>=70%`, 인용이 종) |
| `kr_concept_explainer` | `리뷰엉이`, `천재이승국` | `review_critique` / `none` / `clip_only_story=false` | **일상 비유·질문 도입 → 영화 장면을 개념 설명의 시각 사례로 매핑 → 현실 개념 이해 → 작품 재해석** |
| `kr_shorts_hook_loop` | 쇼츠·릴스 45~60초 | `review_shorts` / `partial_split` / **`clip_only_story=true`** | **0~3초 충격 질문 → 단서 3연타(`ASL 1.3~1.9s`) → 반전 회수 → 첫 문장 수미상관 루프** |

### 지무비형 리듬·그래픽 보강 (2026-12-23 실측)
- 실측 지무비 컷: 평균 3.29s·중앙값 2.17s(2s 미만 48%). `kr_story_walkthrough` 롱폼도 완결 씬을 유지하되 `hook 3.2s / setup 3.8s / escalation 3.6s / climax 4.4s / outro 4.2s` 목표로 당긴다(기존 4.6~6.2s는 정체감).
- 허용 그래픽(클립 위 오버레이·카드): ① 연도 타임라인/날짜·장소 스탬프(`overlay.kind=date_stamp|location_stamp`) ② 핵심 문구 큰 글씨+빨강 키워드(`overlay.kind=emphasis`, `highlight`) ③ 엔딩 작품명·개봉일 `title_card`. 플롯을 대신하는 텍스트 카드 도배는 여전히 금지(RFU13).
- 오프닝 첫 3~5초는 인사·풍경 설명이 아니라 **사건·수치·장소**로 직행하고 첫 클립은 그 사건이 보이는 클립으로 둔다.
- 엔딩은 풍경으로 흐리지 말고 `title_card`(작품명·개봉일/태그라인)로 닫는다. 출처·삭제요청 고지는 유지.
- 분석 문서: [`jimuvi-style-analysis-2026-12-23.md`](jimuvi-style-analysis-2026-12-23.md).

### 표준 5막 비트 비율 (`phase`)
1. `hook` (`0~10%`): 인사·채널 로고·구독 구걸 금지. 위기 장면 또는 인지 역전 한 문장 직행.
2. `setup` (`10~25%`): 핵심 갈등 설정 2~3문장 + 필요 시 스포일러 경계선 선언.
3. `escalation` (`25~68%`): 실황 중계식 **`VO ↔ DX_QUOTE` 핑퐁** 또는 단서 1·2·3 비선형 교차 배치.
4. `climax` (`68~88%`): 반전·핵심 통찰 회수(`kr_promo_cliffhanger`는 클라이맥스 직전 `climax_cutoff`로 절단).
5. `outro` (`88~100%`): 한 줄 평결 + 시청자 해석 질문 1개(구독·알림 CTA는 이 구간에만 1문장으로 제한).

### 한국어 인과·역접 전환어 (평면적 사건 나열 방지)
- 전환 트리거(`RSL08`): `그런데`, `하지만`, `문제는`, `사실`, `반면`, `결국`, `바로 그 순간`, `여기서`, `왜냐하면`, `이유는`, `한편`, `그제야`, `오히려`, `?`(의문형 훅).
- **`VO` ↔ `DX_QUOTE` 핑퐁 예시**:
  - `VO` (상황 압축): *“남자가 문을 잠그는 순간, 점검원의 말투가 완전히 바뀝니다.”*
  - `DX_QUOTE` (배우 육성 `1.2~2.2s`): *`[점검원] “혼자 사세요?”`*
  - `VO` (속마음·서브텍스트 번역): *“평범한 안부처럼 들리지만, 사실상 탈출구를 확인하는 질문이죠.”*

---

## §2. 씬·컷 연결 연출 문법 (100% 영화 클립 매칭 · 카드 도배 제거)

기존 슬라이드쇼식 정적 카드 남발(매 2번째 컷마다 회색 텍스트 카드 삽입) 및 무작위 셔플 컷 배치를 폐기하고, 한국 상업 리뷰 채널의 몰입형 스토리텔링 연결 문법을 적용한다.

0. **`catalog-scenes` 시각 씬 카탈로그 + 시맨틱 클립 매칭 (`clip_only_story=true`)**:
   - `catalog-scenes`가 검출된 모든 씬의 중간 프레임 휘도(`mean_luma`)·대비(`std_luma`)를 측정해 블랙/타이틀 슬레이트를 자동 제외(`usable_story_footage=false`)하고 콘택트 시트(`00_review/scene_catalog_sheet_*.jpg`)와 `00_review/scene-catalog-v1.json`을 생성한다.
   - `kr_story_walkthrough`·`kr_promo_cliffhanger`·`kr_shorts_hook_loop`에서는 **Pillow 텍스트/인용/그리드 카드를 0%로 차단**하고, 각 대본 세그먼트의 `matched_scenes` 또는 `scene_tags`로 **실제 이야기와 일치하는 영화 클립만** 매칭한다.
   - 모든 `source_clip` 서브컷은 샷 경계 안쪽(`0.06s` 안전 마진)으로 **엄격히 클램핑**되어 예고편의 인접 검은 타이틀 카드로 넘어가지 않는다.
1. **`act_zone` 의미 기반 씬 매칭**:
   - `intake` 단계에서 모든 씬에 상대 위치 구간(`opening` `0~20%`, `setup` `20~45%`, `escalation` `45~85%`, `climax_tail` `85~100%`)을 부여한다.
   - `promo_cliffhanger` 또는 `spoiler_policy="none"` 모드에서 본편 길이(`>240s`) 소스의 `climax_tail`(`>85%`) 씬은 풀에서 자동 제외해 엔딩 유출(`RFU11`)을 원천 차단한다.
   - 직전 `source_clip`과 동일 소스의 연속 구간(`0 <= gap < 5.0s`)은 건너뛰어 비선형 재배치(`RFU08`)를 강제한다.
2. **단일 문장 내 멀티-샷 마이크로 리프레임 (`full` → `push_in` → `tight_cu`)**:
   - 긴 한 문장을 읽을 때도 화면이 정체되거나 연속 동일 핑거프린트로 잡히지 않도록, 영화 화면 자체에서 샷 스케일을 변화시킨다:
     - `full`: 크롭 손실 `0%` (원본 WS/MS)
     - `push_in`: 중앙 확대 크롭 `6%` (MCU 리듬 전환)
     - `tight_cu`: 인물 얼굴 상단 가중 타이트 크롭 `11%` (감정 강조, `RFU10` 20% 한도 내 안전)
3. **비평 전용 시각 인터컷 (`clip_only_story=false` 모드에서만 3~4개 원작 클립마다 1회)**:
   - 텍스트 카드 도배(`RFU13`) 대신 `spotlight_freeze`(원작 컬러 중심부 유지 + 외곽 라디얼 감광 + 골드 단서 콜아웃 필), `still_ken_burns`(포스터 켄번스), `blur_poster`(블러 확대 배경 필러박스), `grid_montage`(2×2 번호 매김 비교 그리드), `citation_card`(감독 GV/기사 인용 카드)를 배치한다.
4. **전환 문법 (`transition_in`)**:
   - `dip_to_black`: 챕터 카드 진입 및 `climax` 첫 컷 (`0.22s` 페이드인).
   - `j_cut` (`audio_lead_s=0.14`): `DX_QUOTE` 진입 시 배우 육성·분위기가 컷 직전에 먼저 치고 들어오는 연결.
   - `l_cut` (`audio_trail_s=0.12`): `DX_QUOTE` 직후 해설 목소리가 잔향 위로 복귀하는 연결.
   - `hard_cut`: 일반 비트·리프레임 전환 기본값.

---

## §3. 한국형 3계층 자막 설계

글자 수 고정 슬라이싱(`text[i:i+mc][:2]`)은 한국어 어절을 반토막 내고 뒷문장을 유실시킨다. `R-REVIEW` v2.0은 **어절·연결어미 가중치 청킹(`chunk_korean_caption_phrases`)**으로 글자 누락 0%·어절 절단 0%를 보장한다.

| 계층 | 위치 / 스타일 | 규칙 |
|---|---|---|
| **1계층: 내레이션 (`VO`)** | 하단 레터박스/밀착 바 (`longform-ko-review-hud` / `longform-ko-review-dual` / `shorts-ko-review-impact`) | 한 호흡 **1줄 `14~22자`**(최대 `24자`). 문장부호·연결어미(`~는데`, `~지만`, `~순간`, `~결국`, `~이유는`, `~때문에`)에서 우선 분리하고 음절+구두점 가중치 비례 타임스탬프 배분. 키워드 1~2개만 레드/옐로우 팝 강조. |
| **2계층: 원작 대사 (`DX_QUOTE`)** | 화면 내부 상단 분리 (`DX_QUOTE`, 흰색+두꺼운 외곽선) | 내레이터와 시각적으로 완전 분리. 화자가 있으면 `[범석] “대사”`, 없으면 `“대사”` 표기. |
| **3계층: HUD·권리·스포 배지** | 좌상단 `REVIEW_HUD` / 우상단 `IP_CREDIT` / 상단 중앙 `SPOILER_BADGE` | 작품명·챕터·샷 번호, 소형 `© 원작사`, `partial_split` 스포일러 진입 시 3.5초 `⚠ 여기서부터 결말 스포일러 주의` 배지 노출. |

---

## §4. 호흡과 리듬 곡선 (반-메트로놈)

등간격(예: 모든 컷 `2.8s`) 메트로놈 편집은 시청 지속률을 떨어뜨리고 기계적 양산물로 보이게 만든다.

| 구간 (`phase`) | `kr_story_walkthrough` 롱폼 (`clip_only_story`) | 비평·요약 기본 / 쇼츠 | 진입 호흡 (`pause_before_s`) | 마무리 호흡 (`pause_after_s`) | 연출 의도 |
|---|---:|---:|---:|---:|---|
| `hook` | **`3.2s`** | `1.6s` / `1.3s` | `0.00s` | `0.55s` (롱폼 스토리) | 사건·공간·분위기를 이해할 수 있게 온전한 장면 노출 |
| `setup` | **`3.8s`** | `2.5s` / `1.8s` | `0.08s` | `0.65s` (롱폼 스토리) | 인물·관계·상황을 눈으로 소화할 여유 |
| `escalation` | **`3.6s`** | `2.1s` / `1.6s` | `0.08s` | `0.60s` (롱폼 스토리) | 액션·추격의 동작 완결을 자르지 않고 보여줌 |
| `climax` | **`4.4s`** | `3.1s` / `2.1s` | **`0.45s`** | **`0.85s`** (롱폼 스토리) | 반전 직전 정적과 표정·감정 이입 홀드 |
| `outro` | **`4.2s`** | `2.7s` / `1.8s` | `0.15s` | **`1.10s`** (롱폼 스토리) | 결말 여운 롱테이크 |

- **스토리 롱폼 완결 씬 원칙**: `kr_story_walkthrough` 롱폼은 예고편식 `<2.5s` 플래시 컷팅을 금지하고 **`ASL 4.2~6.0s`** 범위로 동작과 감정이 완결된 클립(`full` 구도 기본, 컷마다 줌 점프 금지)을 끝까지 보여준 뒤 전환한다. `RFU02`는 30초 이상 `clip_only_story` 롱폼에서 평균 컷 길이 `<2.6s` 과속 편집과 `>9.5s` 무편집 덤프(`>12.0s BLOCK`)를 함께 경고한다.

- **반-메트로놈 변주 승수**: 같은 구간 안에서도 `(0.78, 1.06, 1.24)` 패턴을 순환 곱해 `RFU12`(연속 5컷 표준편차 `<0.08s`) 경고를 회피한다.
- **`DX_QUOTE` 호흡**: 대사 인용 직전 `0.12s`, 직후 `0.10s`의 미세 호흡 여백을 확보해 해설과 배우 육성이 충돌하지 않게 한다.
- **오디오 4스템 규약 (`48kHz` 스테레오)**: `VO` (`-14.0 LUFS` 요약·쇼츠 / `-16.0 LUFS` 비평), `DX_QUOTE` (`highpass=160,lowpass=4200,afftdn=nf=-22,acompressor` + 양단 `80ms` 페이드), `MX` (`VO` 발화 중 `-12 dB` 사이드체인 덕킹 / 휴지 `-6 dB` 스웰), 마스터 리미터 `-1.0 dBTP`.

---

## §5. 저작권·Content ID 4트랙 운영 및 자동 게이트

> **현실 고지**: 국내 대형 영화 `[결말포함]` 요약 채널(`고몽`, `김시선`, `달빛뮤즈`)은 설명란에 **감독·배급사 사용 허가·협의**를 명시한다. `R-REVIEW`의 `RFU01`–`RFU14` 게이트는 **불법 우회 꼼수가 아니라**, 오탐·수익화 차단 위험과 원작 대체성을 구조적으로 낮추고 비평·홍보 목적을 입증하는 안전장치다. 기술적 편집 규칙만으로 100% 법적 면책이나 Content ID 완전 해제를 보장하지 않는다.
>
> `RFU` 임계값(초·비율)은 **이 스킬이 정한 보수적 자체 기준**이며 법령이나 YouTube 규정의 수치가 아니다. 사용자에게는 "자체 검사에서 차단"으로 보고한다. 통과가 안전을 보장하지 않고, 차단이 곧 불법이라는 뜻도 아니다.

### 4대 권리 트랙 (`rights_status`)
1. **`press_kit`**: 배급사 공식 예고편·메이킹·스틸·보도자료 기반 (저작권 증빙 해시 첨부 시 `RFU` 캡 선택 완화, 타사 OST 뮤트 `RFU03` 및 출처 고지 `RFU09` 유지).
2. **`promo_cliffhanger`**: 신작·OTT 무결말 홍보 유도형. `full_spoiler` 및 본편 `>85%` 엔딩 구간 사용을 **`RFU11`·`RSL07`로 하드 차단**해 원작 시장 대체성을 0%로 억제.
3. **`fair_use_critique`**: 결말 해석·비평·에세이형. 해설+인터컷 비중 `>=70%`, 원작 오디오 100% 차단(`DX_QUOTE`만 허용), 비선형 재배치, 권리·삭제요청 연락처 필수.
4. **`licensed`**: 서면 허가·협의 완료(증빙 파일 `sha256` 필수). 단, `RFU03`(타사 BGM 차단)과 `RFU10`(강제 거울반전 등 금지 꼼수 차단)은 여전히 강제.

### 자동 검증 코드 (`RFU01`–`RFU14` / `RSL00`–`RSL09`)
- **대본 린트 (`RSL`)**: `RSL00`(빈 대본), `RSL01`(인사말 오프닝), `RSL02`(초반 구독 구걸 차단), `RSL03`(`DX_QUOTE` 길이 초과), `RSL04`(발화 속도 과속 `>9.0 syl/s`), `RSL05`(전체 스포 경고 누락), `RSL06`(단일 세그먼트 180자 초과 분할 권고), `RSL07`(무결말 홍보형 결말 누설 차단), `RSL08`(인과·역접 전환어 부재 경고), `RSL09`(롱폼 `DX_QUOTE`·인터컷 전무 오디오북화 경고).
- **타임라인·공정이용 린트 (`RFU`)**: `RFU01`(연속 원작 컷 캡), `RFU02`(비평 모드: 30초 롤링 원작 비율 / `clip_only_story` 모드: 평균 원작 컷 길이 `<=3.8s` 경고·`<=4.8s` 차단으로 점프컷 압축 검증), `RFU03`(원작 OST 뮤트 강제), `RFU04`(`DX_QUOTE` 길이·대역필터·VO 휴지), `RFU05`(`DX_QUOTE` 총 비율), `RFU06`(변형적 해설+인터컷 최소 비중), `RFU07`(비평 모드 인터컷 다양성; `clip_only_story` 생략), `RFU08`(원작 시간순 연속 복제 차단), `RFU09`(권리·출처·삭제요청 고지), `RFU10`(강제 거울반전·`>20%` 크롭·비자연 배속 차단), `RFU11`(홍보형 결말·`>85%` 엔딩 노출 차단), `RFU12`(등간격 메트로놈 컷 경고), `RFU13`(정적 텍스트 카드 과다 도배 가드), `RFU14`(`DX_QUOTE` `<1.5s` 연속 대사 이어붙이기 차단).

---

## §6. 실행 명령 빠른 참조

```bash
python3 scripts/review_mode.py intake --project <ROOT> --source <MOVIE_CLIP> --rights-status press_kit --submode review_summary --archetype kr_story_walkthrough --spoiler-policy full_spoiler --work-title "<제목>"
python3 scripts/review_mode.py catalog-scenes --project <ROOT>
python3 scripts/review_mode.py plan-story --project <ROOT> --archetype kr_story_walkthrough --transcript-md <FLUCTO_MD>
python3 scripts/review_mode.py script-lint --project <ROOT>
python3 scripts/review_mode.py align --project <ROOT> --vo <VO_WAV>
python3 scripts/review_mode.py match-beats --project <ROOT> --bgm <BGM_WAV>
python3 scripts/review_fairuse_lint.py <ROOT>/03_edit/review-edl-v1.json --intake <ROOT>/00_review/review-intake-v1.json --out <ROOT>/04_qa/fairuse-report.json
python3 scripts/review_mode.py approve --project <ROOT> --approved-by "<이름>"
python3 scripts/review_mode.py render --project <ROOT>
python3 scripts/review_mode.py package --project <ROOT>
```

---

## §7. 구절 단위 편집 (`scripts/review_phrase_cut.py`, 2026-12-24)

지무비 리듬에 맞출 때는 `match-beats` 대신 구절 편집기를 쓴다: 나레이션 구절 1개 = 컷 1개, 구절 시작 시각은 TTS 단어 타임스탬프.
- 목표(지무비 1편 실측): 첫 30초 16~19컷, 중앙값 1.6~1.9s, 2s 미만 약 53%, -16 LUFS. 이 목표는 §4의 롱폼 완결 씬 목표보다 우선한다(지무비 모드 한정).
- 게시용(기본): 원음 대사 블록 5.5s 이하, 연달아 배치 금지(편집기가 거부), 대역필터 적용. 긴 장면은 §8.
- 원본 샷 길이보다 긴 컷을 지정하면 다음 샷·검은 화면으로 넘어간다. 렌더 후 컷별 캡처 시트로 확인한다.
- QA는 점수가 아니라 원본과 같은 방법으로 잰 컷 통계·캡처 시트로 한다. 기록: [`jimuvi-qa-cycles-hope-2026-12-23.md`](jimuvi-qa-cycles-hope-2026-12-23.md)
- `review_mode.py phrase-render --beats beats.json`: RFU 게이트 내장(BLOCK이면 master 삭제). `shots_map`(샷 경계 고정), `crop`(구워진 자막 제거, 0.81 = 19% 이내), `timeline`(연도 카드).
- 소재 수집: 공식 채널 예고편·공개 클립만(flucto search). 메이킹·인터뷰는 촬영 현장이 섞이므로 스토리 컷에 쓰지 않는다. 대사 타이밍은 잘라낸 구간을 Whisper `--word_timestamps`로 확인한다.
- 구성: 첫 사건 시간순(원음 섞기) → 감독·제목 공개(타임라인) → 제목 뜻·관전 포인트·평.
- 게시용 원음 비율: 원음 40~45% + 나레이션 55% 안팎이 게이트 상한(대사 총 48% 차단). 2026-12-24 cycle8 실측: 원음 40% / 나레이션 56%.

---

## §8. 장면 주도 구성 (`"style": "scene_led"`, 2026-12-25)

**적용 시점**: 영화 장면이 이야기를 끌고 가야 할 때(리뷰를 "재미있게", 원음 비중 확대, 나레이션 40% 안팎 요청). 2026-12-25 cycle11에서 사용자가 이 구성을 채택했다. 지무비 모드 §7의 편집기를 그대로 쓴다.

### 대본 규칙
1. **장면이 주인공**: `dx` 블록 하나 = 말이 오가는 한 상황 전체(cycle11 4~23s). 앞뒤의 대사 없는 구간은 잘라낸다.
2. **나레이션은 다리**: 블록 사이마다 2~4구절로 누가·무엇이 걸렸는지·다음에 무슨 일이 나는지를 말하고, 마지막 구절은 다음 장면을 여는 질문이나 예고로 끝낸다. 장면이 이미 보여준 것은 건너뛴다.
3. **비율**: 원음 60% / 나레이션 38~40%(cycle11 실측 201.6s, 블록 12개). 렌더 출력의 `original_ratio`·`narration_ratio`로 확인한다.
4. 나레이션이 특정 그림에 기대면 그 샷 앞에 `!`를 붙인다(`"!B@30.0"`): 중복이어도 유지되고, 구절이 병합될 때도 남는다.
5. 구성 순서는 사건 시간순 → 감독·제목 → 결말은 남겨둔 채 마무리.

### 설정
```json
{"style": "scene_led", "review_only": true, "tempo": 1.12,
 "sources": {...}, "shots_map": {"F": [[0.0, 4.2]]}, "same_scene": ["F", "B"],
 "exclude": {"SRC-02": [[-1, 9]]}, "ambient": [["F", 12, 15.8]],
 "beats": [{"vo": "첫 구절 / *강조* 구절", "shots": ["SRC-01@43.4", "!SRC-03@4.2"]},
           {"dx": "F@46.6-70.0", "subs": [[46.9, 48.4, "", "이거 칼빈이잖아"]]}]}
```
- 편집기가 렌더 전에 `review_scene_led.prepare`를 실행한다: 짧은 구절 병합, 이미 나온 그림(다른 예고편의 같은 그림 포함) 교체. 실제 쓰인 샷은 `beats.resolved.json`.
- `same_scene`: 한 장면을 통째로 담은 소스. 그림이 서로 비슷해 시간 간격으로만 중복을 본다.
- `exclude`: 교체 후보에서 뺄 샷 시작 구간(로고, 타이틀 카드, 촬영 현장).
- `ambient`: 대사·음악이 없는 구간을 나레이션 아래 -34dB로 깐다.

### 게시 경계
긴 장면은 게시용 검사(§5)를 통과하지 못하므로 `review_only: true`로 렌더한다. 결과는 `REVIEW_ONLY_NOT_FOR_UPLOAD.mp4`이고 `fairuse-report.json`에 차단 항목이 남는다. 게시는 사용자가 권리 상황을 확인하고 결정한다(허가·협찬, 또는 비공개 업로드로 Content ID 결과 확인 후 본인 책임).

### 완료 기준
- 모든 `dx` 구간을 잘라 Whisper로 받아쓰고 `subs`와 대조했다.
- `dx` 구간 음량이 -16~-20dB, `loudnorm` 결과 -16 LUFS 안팎.
- 2.6s 간격 캡처 시트를 전부 보고 나레이션 문장과 그림이 맞는지 확인했다.
- `WARN reused footage`와 `missing`(교체할 샷 없음) 수를 보고했다.
- 귀로 듣지 못한 항목은 미확인으로 보고했다.
