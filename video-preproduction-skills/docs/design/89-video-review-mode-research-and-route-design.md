# DES-89 — 영화·애니메이션 리뷰 모드(`R-REVIEW`) 실측 연구 및 아키텍처 설계

- 문서 ID: `DES-89`
- 상태: `active`
- 작성일: 2026-12-21
- 근거 코퍼스: [영화·애니 리뷰 34개 레퍼런스 실측 코퍼스](../research/2026-12-21-movie-anime-review-30refs-corpus.md) (`flucto` CLI + 익명 공개 메타/고정댓글 + 대표 8편 MP4 음향·컷·콘택트 시트 실측 + 썸네일 34장 그리드)
- 연계 계약: [DES-18 장르 라우팅](18-genre-profile-and-routing.md), [DES-30 리듬·모션·SFX](30-rhythm-dual-format-and-motion-sfx-contract.md), [DES-42 롱폼→쇼츠](42-longform-to-shorts-route.md), [DES-53 내레이션 경로](53-narration-route-contract.md), [DES-56 리믹스 쇼츠](56-remix-shorts-route-contract.md), [DES-76 네이티브 오디오·비무음](76-native-audio-default-voice-extraction-and-non-silent-video-contract.md), [DES-77 순수 포스트 경계](77-multimodal-ai-production-consolidation-and-pure-post-boundary.md), [DES-85 포스트 엔진 브리지](85-stage-boundary-purification-and-postproduction-engine-completion.md)

---

## 1. 현황 진단: 지금 `video-skills`로 영화·애니 리뷰 편집이 가능한가?

**결론: 기반 부품의 약 65%는 이미 구현·검증되어 있으나, 현재 상태 그대로는 불가능(오라우팅 + 핵심 6대 공백 존재)하다.**

### 1.1 즉시 확인된 오라우팅 버그 (실측 프로브)

현재 `video-preproduction-skills/scripts/genre_profile.py`에 리뷰 요청을 넣으면 아래와 같이 **AI 영상 생성 경로로 잘못 라우팅**된다:

| 입력 요청 | 현재 판정 `route` | 문제점 |
|---|---|---|
| `"영화 기생충 결말 해석 리뷰 영상 편집해줘"` | `R-LIVE` (`live_action_ai`) | 기존 영화 클립 편집이 아니라 **실사 AI 단편 생성**으로 보냄 |
| `"진격의 거인 애니메이션 리뷰 영상 만들어줘"` | `R-ANIM-2D` (`two_d_anim`) | 애니 리뷰가 아니라 **AI 2D 애니 제작**으로 보냄 |
| `content_kind.movie_recap` / `video_essay` 명시 시 | `R-NARRATION` ([DES-53](53-narration-route-contract.md)) | `status: "draft"`(`medium_gap=true`), 실행 스크립트·저작권 게이트 없음 |

### 1.2 재사용 가능한 기존 기반 엔진 (~65%)

- **리서치·수집·역분석**: `flucto` CLI(`search`, `md`, `download`, `analyze`) + `scripts/reverse_analyze.py`
- **음성·BGM 확보 (Wave 2)**: `scripts/production_audio_assets.py` (`Typecast` 내레이션 기본 / `Fish Audio` 캐릭터·화자 클론 / `ElevenLabs` + `ace-music` MCP BGM 생성)
- **정본 강제정렬**: `video-postproduction-skills/postproduction/speech_align.py` (`align_script_to_speech`, ASR 오타 0% 정본 대본 매핑 + `MIN_SECONDS` 가드)
- **편집·합성·마스터링 엔진**: `scripts/post_engine_bridge.py` (`assemble_sequence`, `apply_approved_trims`, `speed_ramp`, `smart_reframe_vertical`, `overlay_pip`, `duck_music`, `dialogue_chain`, `normalize_loudness` 2패스 `-14 LUFS`, `upscale_video`, `check_non_silent` `NSV01`–`NSV04`), `motion_inserts.py`(10종 모션 카드), `hybrid_stills.py`(스틸 켄번스 팬/줌), `otio_multitrack.py`(OTIO/EDL/FCPXML v1.10 NLE 내보내기), `caption-direction`(3축 62종 템플릿·프로필·모션)

### 1.3 리뷰 편집 전용으로 누락된 6대 핵심 공백

1. **전용 진입 경로(`R-REVIEW`) 부재**: 영화·애니 리뷰/해석/요약 요청을 AI 생성과 분리해 받아낼 1급 라우트가 없음.
2. **저작권·Content ID 안전 게이트 부재**: `R-LONG-TO-SHORTS`·`R-BRANDED-SHORTS-EDIT`·`R-DUB-LOCALIZE`는 모두 *"사용자 소유 단일 원본(`rights_confirmed`)"*을 전제함. 제3자 IP(영화·애니)의 연속 클립 길이 상한, 원본 BGM/OST 차단, 변형적 비평 비율, 인용 표기·출처 고지를 자동 검사하는 게이트가 없음.
3. **내레이션 우선 멀티-씬 비트 매처 부재**: 확정된 내레이션 문장·타임스탬프(`VOICE_LOCKED`)를 원작 다수 타임코드 구간 `[in_s, out_s]`·프리즈 프레임·모션 카드에 자동 매핑하고, 클립 간 과도한 연속 재생을 인터컷으로 끊는 엔진이 없음.
4. **이중 오디오 트랙(`VO` 해설 ↔ `DX_QUOTE` 원작 대사 인용) 믹서 프리셋 부재**: 평소 원작 클립 오디오를 무음/OST 제거 처리하다가, `1.0–3.0s` 핵심 명대사 인용 구간에서만 내레이션을 쉬고 대사를 살리는 규칙이 없음.
5. **리뷰 특화 3계층 자막 위계·IP 표기 프리셋 부재**: 내레이션(기본) / 키워드 컬러·크기 팝 강조(포인트) / 원작 인용 대사 분리 + 우상단 IP 저작권 표기·스포일러 배지 프리셋이 없음.
6. **리뷰 패키징 키트 생성기 부재**: 썸네일(KR 2줄 훅 vs EN 미니멀 vs JP 박스형), 제목(작품명 은닉 vs 작품명+논제), 설명글(챕터+작품 메타+권리/인용 고지+스포 경고), 고정댓글(작품명/OTT 공개·토론 질문·퍼널), CTA 배치·화법을 한 번에 뽑아주는 도구가 없음.

---

## 2. 국내외 34개 유명 리뷰 레퍼런스 실측 종합 (10대 분석 축)

상세 원자료는 [영화·애니 리뷰 34개 레퍼런스 실측 코퍼스](../research/2026-12-21-movie-anime-review-30refs-corpus.md)에 수록했다.

### 2.1 보이스 톤 · 음량(`LUFS`/`TP`/`LRA`) · 발화 속도 · 무음(호흡)

| 유형 (대표 실측) | Integrated LUFS | True Peak | LRA | 무음 비율 | 발화 밀도 (혼합) | 호흡·톤 특징 |
|---|---:|---:|---:|---:|---:|---|
| **고속 요약·리믹스** (`지무비`, `Gigguk`) | -14.0 ~ -15.6 | +0.5 ~ +1.7* | 5.4 ~ 6.1 LU | **0.0% ~ 0.6%** | KR 3.2~4.2 syl/s(+원작 대사) / EN 187 WPM | 숨 틈 0% 가깝게 컷팅, 텐션 있는 중고역 강조 내레이션 |
| **저압축 TTS/고속 리캡** (`Movie Recaps`, `ミシマ.`) | -18.0 ~ -19.7 | -2.8 ~ -5.9 | **1.7 ~ 2.3 LU** | **0.0%** | EN 228 WPM / JP 7.6 char/s | 다이내믹 레인지 극소(매우 일정한 음량), 감정 기복 절제 |
| **차분한 영화·애니 비평** (`백수골방`, `덕양소`) | -20.2 ~ -21.1 | -1.3 ~ -2.4 | 6.8 ~ 7.0 LU | 6.2% ~ **12.6%** | KR 3.7~4.0 syl/s(+대사) ~ 6.8 syl/s(비평) | 여운을 남기는 의도적 휴지 허용, 중저음 라디오 톤 |
| **정통 에세이 분석** (`Nerdwriter1`, `김러프`) | -12.5 ~ -13.8 | -1.1 ~ +0.4* | 4.6 ~ 5.0 LU | 0.0% ~ 2.3% | EN 122~161 WPM / KR 6.2 syl/s | 논지 전달 중심, 또박또박한 딕션, 분석 키워드 앞에서 반 박자 휴지 |

\* 실측 일부 상업 채널(`+0.4`~`+1.7 dBTP`)은 트루피크 클리핑이 발생하고 있으나, `video-skills` `R-REVIEW` 마스터링 표준은 플랫폼 손실 코덱 왜곡 방지를 위해 **`-14.0 LUFS` (`±1.0 LU`, 비평형 `-16.0 LUFS` 선택 가능), `-1.0 dBTP` 리미터(`alimiter`), `LRA 4.0~7.0 LU`**를 기본값으로 고정한다(`Movie Recaps`식 `LRA 1.7` 로봇 느낌 지양).

### 2.2 영상 흐름 · 프레임 · 컷 리듬 · 클립 슬라이싱 및 스토리라인 연결

- **표준 5막 리뷰 서사 흐름**:
  1. **콜드오픈 훅 (`0–15s`)**: 인사·채널 로고 금지. 원작의 가장 기이한 갈등/반전 한 줄(`REF-01`, `REF-03`, `REF-05`) 또는 도발적 테제 질문(`REF-04`, `REF-08`, `REF-14`, `REF-17`) 직행.
  2. **맥락·스포일러 경고 (`15–45s`)**: 작품 핵심 설정 1~2문장 + 필요 시 스포일러 경계선 선언(`REF-21`, `REF-31` 전반 비스포/후반 스포 분할).
  3. **전개·분석 비트 (`45s–80%`)**:
     - *요약형*: 원작 대사 `DX_QUOTE`(`1.0–2.8s`) → 해설 인과 접속(`"하지만 곧..."`, `"문제는 여기서부터죠"`) → 다음 반전 컷을 **J/L컷**으로 엮어 지루한 이동/설명 씬을 압축.
     - *비평·해설형*: 주장 → 원작 증거 컷(정지/번호 매김/비교) → 연출 해석(왜 이 컷/색/대사가 작동하는가) 반복.
  4. **클라이맥스 / 핵심 통찰 (`80–92%`)**: 가장 강한 감정선·복선 회수·테제 증명.
  5. **평결·여운·CTA (`92–100%`)**: 한 줄 평결 + 댓글 질문/다음 편 예고(또는 작품명·OTT 안내).
- **실측 컷 리듬 (`ASL`)**:
  - 고속 요약·리믹스: **`ASL 1.7~2.3s`**, `<3.5s` 컷 비율 **`83~89%`** (`Gigguk`, `덕양소`, `지무비`)
  - 중속 해설·리캡: **`ASL 3.5~4.8s`** (`Movie Recaps`, `ミシマ.`)
  - 정통 영화 에세이: **`ASL 5.3s`** (`백수골방`, `Nerdwriter1`)
  - 정지화/만화 분석: **`ASL 15~21s+`** (`김러프` — 동일 만화 패널 장기 홀드 + 자막/디졸브 교체)
- **화면비·캔버스**: `16:9` 기본, 영화 에세이는 원작 시네마스코프(`2.35:1`~`2.39:1`) 보존(`REF-07`, `REF-17`), 세로 포스터/만화 컷은 **블러 확대 배경 필러박스**(`REF-11`) 또는 검정 필러박스(`REF-14`) 처리.

### 2.3 저작권 · Content ID 대응 및 공정 이용(Fair Use) 실전 편집 공학 (핵심)

> **중요한 현실 고지 (`[SOURCE_CONFIRMED]`):**
> 국내 대형 영화 `[결말포함]` 요약 채널(`REF-02 고몽`, `REF-03 KIMSISEON`, `REF-05 달빛뮤즈`)은 설명란에 **감독/배급사 사용 허가·협의**를 직접 명시한다. 해외 대표 애니 에세이스트(`REF-26 Super Eyepatch Wolf`)조차 고정댓글에서 *"수익화 제한(Content ID)이 거의 확실히 걸릴 것"*이라고 솔직히 밝힌다. 즉, **기술적 편집 규칙만으로 100% 법적 면책이나 Content ID 완전 무력화를 보장할 수 없다.** `R-REVIEW`는 *"불법 우회 꼼수"*가 아니라 **Content ID 오탐·수익화 차단 위험을 실무적으로 최소화하고, 공정 이용(비평·해설·인용)의 요건을 구조적으로 증명하는 편집 안전장치**를 설계 목표로 삼는다.

34개 레퍼런스 및 8편 콘택트 시트에서 확인된 **실전 7대 인터컷·변형 기법**:

1. **원작 오디오/OST 기본 100% 제거 (`-inf dB`) + 대사 인용 윈도우 분리**: 오디오 핑거프린팅(Content ID)의 최우선 탐지 대상은 **원작 BGM/OST**다. 내레이션 구간에서는 원작 오디오를 완전 차단하고, 자체 `ace-music`/라이선스 프리 BGM을 `-10~-14 dB`로 깐다. 꼭 필요한 명대사(`DX_QUOTE`)만 **`<= 2.8s` 이하**로 열어 두고 `highpass/bandpass` 또는 보컬 분리로 배경 음악 누출을 최소화한다.
2. **연속 원작 클립 길이 상한**: `REF-11 덕양소`는 240초 전 구간 **최대 단일 컷 8.31초(86.8%가 3.5초 미만)**, `REF-01 지무비`는 `p50=1.53s / p90=3.97s`, `REF-24 Gigguk`는 `p50=1.10s / p90=3.93s`. `R-REVIEW`는 기본 **`<= 3.5s` (경고) / `<= 5.0s` (하드 캡, 예외는 명시 `DX_QUOTE`/비평 홀드 사유)**로 제한한다.
3. **클립 사이 인터컷 7종 자동/반자동 삽입** (실측 콘택트 시트 근거):
   - ① **만화/원작 스틸·포스터 켄번스 홀드** (`REF-14` 흑백 만화 패널, `REF-11` 블러 배경 포스터)
   - ② **검정/단색 챕터·훅 텍스트 카드** (`REF-17` `THE CONSEQUENCES`, `REF-29` `1000歳の赤ちゃん`, `REF-24` `TODAY`)
   - ③ **분석 모션 카드·샷 카운터·다중 분할 그리드** (`REF-17` 4×2 번호 매김 8분할 그리드 + 좌상단 샷 카운터)
   - ④ **웹 UI·기사·공식 자료 인용 카드** (`REF-24` 시즌 차트 스크린샷, `REF-07` 각주 포함 아카이브 클립)
   - ⑤ **진행자/아바타/웹캠 컷어웨이** (`REF-24`, `REF-16`, `REF-33`)
   - ⑥ **리액션·밈·컷아웃 마이크로 인서트** (`REF-24` 5종+, `REF-11` 오프닝 밈 훅)
   - ⑦ **스플릿 스크린 비교**(애니 vs 원작, 구작 vs 리메이크, 인물 대조 — `REF-24`)
4. **비연대기적(비선형) 재배치 + 변형적 해설 비중(`>= 65%`)**: 단순 시간순 전편 줄거리 압축(`REF-34 Movie Recaps`)은 원작 대체재로 판정될 위험이 가장 높다. 주제의식·복선·연출 분석 순으로 재구성해 원작 순서와 다르게 배치한다.
5. **저해상도·과도한 좌우반전·두꺼운 스티커 액자 금지**: 원작 미감을 훼손하는 억지 거울반전/확대 꼼수는 시청 지속률을 무너뜨리고 상업 채널 표준(`REF-01/07/11/17/29`)에도 맞지 않는다. 필요한 경우에만 미세 리프레임(<= 5%)과 톤 매칭을 적용한다.
6. **화면 내 권리·인용 표기 (옵션, `REF-07`, `REF-29`)**: 비평·일본식 고찰 모드에서는 우상단 소형 IP 저작권 표기(`© 원작사`) 또는 아카이브 인용 각주(`* 비평·반박을 위해 인용함`)를 지원한다.
7. **설명글 권리·출처·삭제요청 블록 자동 생성** (`REF-29/30/31` JP 표준 + 영문 Section 107 공정 이용 템플릿 — 단, 국내법상 공정 이용 안내문은 면책 보장이 아님을 사용자에게 함께 고지).

### 2.4 자막 설계 및 포인트·강약 위계 (5대 아키타입)

실측 8편에서 명확히 구분된 5가지 자막 아키타입:

| 아키타입 | 대표 채널 | 시각 구조 | 포인트·강약 기법 | 적합 모드 |
|---|---|---|---|---|
| **A. 레터박스 HUD + 포인트 팝** | `REF-01 지무비` | 상하 검정 바 안 작은 흰 산세리프 + 좌상단 작품명`\|` | 결정적 한 단어만 **대형 볼드 이탤릭 레드 팝**(`모두를`) | `review_summary` (다중 작품/영화 요약) |
| **B. 반투명 밀착 박스형** | `REF-11 덕양소` | 풀블리드 위 짙은 회검정 밀착 박스 + 흰 1줄 | 화이트 플래시에서도 가독성 100%, 일정한 정보 밀도 | `review_summary` (밝은 애니) |
| **C. 이중 계층 분리형** | `REF-14 김러프` | 하단 검정 바(작은 내레이션) + 화면 안(큰 외곽선 대사) | **내레이터 vs 원작 대사 시각 분리** 극대화 | `review_critique` (해석·떡밥) |
| **D. 유색 외곽선 코드형** | `REF-29 ミシマ.` | 박스 없는 굵은 흰 글씨 + **씬/감정별 유색 두꺼운 외곽선** | 보라(해설)·청록(눈물)·황금(감정)·검정(독백) 블록 단위 강조 | `review_critique` (JP/애니) |
| **E. 미니멀 / 무자막형** | `REF-07`, `REF-17`, `REF-34`, `REF-24` | 원작 대사 번역/`"..."` 따옴표만, 내레이션 자막 생략 | 영상 자체 몰입감·샷 카운터·챕터 카드가 시선 주도 | `review_critique` (글로벌 에세이) |

### 2.5 화면·오디오 전환 문법

- **음절 비트 하드컷**: 요약·리믹스 기본(`ASL 1.7~2.3s`), 내레이션 문장 끝/강세 음절 직전(`-0.1s`) 컷.
- **J-컷 / L-컷 브리지**: 다음 장면 대사·효과음 또는 내레이션이 화면 전환보다 `0.3~0.8s` 먼저 진입해 뚝뚝 끊기는 편집감을 제거.
- **검정 딥 / 화이트 플래시 + 마이크로 SFX**: 챕터·액트 전환 시 검정 카드(`0.8~1.5s`, `REF-17`, `REF-29`, `REF-07`) + 서브 드롭/임팩트; 반전/충격 순간 화이트 플래시(`REF-11`) + 우시/라이저.
- **프리즈 프레임 + 디졸브**: 떡밥·연출 디테일을 짚어줄 때 스틸 홀드 + 흑백/저채도 디졸브(`REF-14`).

### 2.6 패키징 & 전환 (썸네일 · 제목 · 설명글 · 고정댓글 · CTA)

- **썸네일** (`n=34`):
  - *국내 요약/애니(87.5% 텍스트)*: 하단 1~2줄 굵은 흰색+노랑/라임/시안 강조, 어두운 하단 비네팅, 감정 클로즈업(필요 시 노란 외곽선 테두리).
  - *해외 에세이/리캡(33.3% 무텍스트, Q3 에세이/리캡은 80% 무텍스트)*: 압도적 한 프레임 또는 초미니멀 세리프 제목.
  - *일본 고찰형(3/3 고밀도)*: 상단 배너 + 3분할 비교 박스 + 2색 메탈릭 강조.
- **제목 공식**:
  - *호기심 은닉형(요약)*: `[인물/상황 격차] + [기이한 반전] + (작품명 생략 → 고정댓글 공개)` (중앙값 36~37자, 예: `REF-01`, `REF-05`, `REF-11`).
  - *논제+작품명 검색형(비평/해설)*: `[질문/통찰 훅] | [작품명] 리뷰/해석` 또는 `【작품명】 [구체적 숫자/차이점]解説` (예: `REF-08`, `REF-14`, `REF-15`, `REF-29`).
- **설명글 표준 블록**: ① 2줄 요약/훅 ② 작품 메타(제목·감독/원작·연도·OTT) ③ 스포일러 경고 ④ 챕터 타임스탬프(글로벌/일본/비평 상위 50~75% 채택) ⑤ 권리·인용·삭제요청 연락처 & BGM 크레딧 ⑥ 해시태그 3~5개.
- **고정댓글 5대 템플릿**: (1) 은닉 작품명 + 합법 OTT 링크 (`REF-11/32/03`), (2) 알고리즘/토론 질문 (`REF-30/28`), (3) 관련 영상/시리즈 퍼널 (`REF-01/15`), (4) 데이터 기반 구독 호소/오류 정정 (`REF-14/15`), (5) 후원/스폰서 (`REF-21/24/25/26/27`).
- **구독·좋아요·알림설정 CTA 배치 원칙**:
  - **초반 30초 구걸 금지** (정통 비평·요약 상위 다수가 VO 내 구독 요청 0회).
  - *위치 A (엔딩 가치 연동, `85–95%`)*: 다음 편 떡밥 예고 + `"구독해 두시면 가장 먼저 받아보실 수 있습니다"` (`REF-14`).
  - *위치 B (엔딩 토론 결합, `92–100%`)*: `"여러분의 해석은 어떠신가요? 댓글로 남겨주세요"` + 가벼운 구독·좋아요 1문장 (`REF-15`, `REF-16`).
  - *위치 C (반-구걸 브랜드형)*: 무음 하단 팝업 배너만 띄우거나 `"구독을 강요하지 않습니다"`로 신뢰 확보 (`REF-10`).

---

## 3. 아키텍처 대안 비교 및 권장 설계

| 대안 | 구조 | 장점 | 단점 | 판정 |
|---|---|---|---|---|
| **A안** | 기존 `R-NARRATION`(`DES-53`)에 흡수 | 신규 route 추가 불필요 | 설명 다큐와 영화/애니 IP 리뷰의 **저작권 게이트·원작 대사 인용·패키징** 요구가 섞여 비대화 | 비권장 |
| **B안** | 포스트 단독 스크립트만 추가 | 개발 속도 빠름 | `genre_profile.py` 오라우팅(`R-LIVE`/`R-ANIM-2D`) 미해결, 프리 대본·Wave 2 TTS/BGM과 단절 | 비권장 |
| **C안 (권장)** | **일급 경로 `R-REVIEW` + 3 서브모드(`review_summary` / `review_critique` / `review_shorts`) + 매체 프로파일(`live_film` / `anime`)** | 오라우팅 원천 해결, 기존 `production_audio_assets`·`speech_align`·`post_engine_bridge` 65% 그대로 재사용, **`RFU01`–`RFU10` 저작권 게이트 강제** | 라우트·택소노미·스모크 테스트 1회 배선 필요 | **채택 권장** |

### 3.1 `R-REVIEW` 단계 파이프라인 (AI 영상 생성 P1–P6 생략, Wave 2 AI 음성/BGM만 선택 사용)

```text
[S0] genre_profile.py → route: R-REVIEW
      서브모드: review_summary | review_critique | review_shorts
      매체 프로파일: live_film | anime
        │
[RV0] 소스·권리·스포일러 인테이크 (00_review/review-intake-v1.json)
      - 로컬 원작 영상/예고편/포스터/만화 패널 (경로·해상도·해시·fps)
      - 권리 상태: licensed | press_kit | fair_use_critique | unverified
      - 스포일러 정책: none | partial_split | full_spoiler
      - 옵션: flucto 역분석/자막(.md)으로 씬·대사 후보 인덱싱
        │
[RV1] 대본·훅·인터컷·패키징 기획 (review-script-v1.json)
      - 0–15s 콜드오픈 훅 (인사·로고 금지)
      - 비선형/논제 중심 비트 구조 + DX_QUOTE 원작 대사 후보 (각 <= 2.8s)
      - CTA 전략(end_next_ep | end_discussion | silent_badge | anti_beg)
        │
[RV2] Wave 2 보이스/BGM 확보 & 정본 강제정렬 (VOICE_LOCKED)
      - 내레이션: 사용자 녹음 OR scripts/production_audio_assets.py (Typecast/Fish Audio)
      - BGM: 라이선스 프리 OR ace-music (AP-MUS 승인 후)
      - speech_align.py로 정본 대본 ↔ 실측 타임스탬프 정렬 (ASR 오타 0%)
        │
[RV3] 타임코드 비트 매칭 & 인터컷 주입 (review-edl-v1.json)
      - 각 내레이션 문장 → 원작 [in_s, out_s] 슬라이스 (중복/역순 제어)
      - 상한 초과 컷 자동 분할 + 인터컷(스틸/블러 포스터/챕터 카드/비교 분할/모션 인서트) 주입
      - DX_QUOTE 구간에만 VO 휴지 + 원작 보컬 대역 창 열기
        │
[RV4] 저작권·Content ID 안전 게이트 (scripts/review_fairuse_lint.py)
      - RFU01~RFU10 검증 (fail-closed: 위반 시 렌더 차단 또는 waiver+근거 기록)
        │
[RV5] 렌더링 & NLE 내보내기 (scripts/post_engine_bridge.py 재사용)
      - 1080p 컨폼/업스케일 + 48kHz 스테레오 믹스 (VO -14 LUFS, MX -12dB 덕킹, -1.0 dBTP 리미터)
      - 3계층 리뷰 자막(ASS) + 우상단 IP 표기(옵션)
      - 최종 MP4 + 편집자 미세 조정용 OTIO / FCPXML / CMX 3600 EDL
        │
[RV6] 최종 QA & 패키징 출력 (packaging-pack-v1.json)
      - non_silent_video_gate (NSV01~04) + 콘택트 시트 시각 QA
      - 제목 3안 + 썸네일 스펙(168×94 검증) + 설명글(챕터/권리/스포) + 고정댓글 3안
```

---

## 4. 모듈별 상세 명세

### 4.1 라우팅·택소노미 변경 대상 (구현 승인 후 작업)

- `video-preproduction-skills/concept-benchmark/references/genre-aliases.yaml`: `content_kind.movie_review`, `content_kind.anime_review`, `content_kind.movie_recap`(기존) 별칭 확장 (`영화 리뷰`, `결말 해석`, `애니 리뷰`, `애니 해석`, `떡밥 분석`, `비디오 에세이 리뷰`, `movie review`, `anime review`, `ending explained`).
- `video-preproduction-skills/scripts/genre_profile.py`: `review_edit` 노트 판정 우선순위 추가(AI `R-LIVE`/`R-ANIM-2D`보다 앞, `R-CAPTION-ONLY`/`R-DUB-LOCALIZE` 직후). `question`으로 서브모드(`review_summary` / `review_critique` / `review_shorts`)가 모호할 때만 1회 질문.
- `references/route-registry.json`: `"R-REVIEW"` 추가 (`contract_doc: "docs/design/89-video-review-mode-research-and-route-design.md"`, 구현 전 `draft` → 구현 후 `implemented`).
- `references/folder-taxonomy.json`: `28_리뷰-해설` 버킷 등록(우선순위 `82`, `route: ["R-REVIEW"]`).
- `scripts/stage_bridge.py` & `prompt-guides/`: `R-REVIEW` 단계 체크리스트 및 요청 예시 카드 추가.

### 4.2 신규 CLI `scripts/review_mode.py` 서브커맨드

| 서브커맨드 | 입력 | 출력 | 역할 |
|---|---|---|---|
| `intake` | 소스 MP4/스틸/자막, 권리 상태 | `00_review/review-intake-v1.json` | 해시·fps·해상도·씬 인덱스(`ffprobe` + scene-detect) |
| `script-lint` | `01_script/review-script-v1.json` | 검수 리포트 JSON | 15초 훅·스포 경계·CTA 구걸 금지·비선형성 점검 |
| `align` | 확정 대본 + VO WAV | `02_audio/narration-aligned.json` | `speech_align.py` 호출, `VOICE_LOCKED` 해시 기록 |
| `match-beats` | `narration-aligned.json` + 씬 인덱스 | `03_edit/review-edl-v1.json` | 문장↔클립 슬라이스 + 인터컷 자동 삽입 + `DX_QUOTE` 창 생성 |
| `fairuse-lint` | `review-edl-v1.json` + `review-intake-v1.json` | `04_qa/fairuse-report.json` | `RFU01`–`RFU10` 게이트 판정 |
| `render` | `review-edl-v1.json` (lint PASS) | `05_out/master_1080p.mp4` + `.otio`/`.fcpxml` | `post_engine_bridge` 호출(순수 비생성 로컬 렌더) |
| `package` | 확정 메타 + 썸네일 프레임 | `05_out/packaging-pack-v1.json` | 제목·설명·챕터·권리 고지·고정댓글·썸네일 스펙 |

### 4.3 저작권·Content ID 안전 게이트 (`scripts/review_fairuse_lint.py`, `RFU01`–`RFU10`)

| 코드 | 검사 항목 | `review_summary` | `review_critique` | `review_shorts` | 심각도 |
|---|---|---|---|---|---|
| `RFU01` | 단일 연속 원작 클립 길이 상한 | `<= 3.5s` (하드 `5.0s`) | `<= 5.0s` (분석 홀드 예외 사유 시 `8.0s`) | `<= 2.5s` (하드 `3.5s`) | `BLOCK` |
| `RFU02` | 30초 슬라이딩 윈도우 내 원작 영상 비중 | `<= 70%` | `<= 60%` | `<= 75%` | `WARN` / `>85% BLOCK` |
| `RFU03` | 원작 오디오/OST 차단 여부 | `DX_QUOTE` 외 **100% 뮤트(`-inf dB`)** | 동일 | 동일 | `BLOCK` |
| `RFU04` | 개별 `DX_QUOTE` 대사 인용 길이 | `<= 2.8s` | `<= 3.5s` | `<= 2.0s` | `BLOCK` |
| `RFU05` | 전체 러닝타임 대비 `DX_QUOTE` 누적 합 | `<= 20%` | `<= 15%` | `<= 18%` | `WARN` / `>30% BLOCK` |
| `RFU06` | 변형적 해설(`VO` + 인터컷) 최소 비중 | `>= 60%` | **`>= 70%`** | `>= 65%` | `BLOCK` |
| `RFU07` | 인터컷 다양성(챕터 카드/스틸/모션/비교) | 최소 `2종/5분` | 최소 `3종/5분` | 최소 `2종/60초` | `WARN` |
| `RFU08` | 원작 시간순 연속 동일 구간(리니어 복제) | 3컷 연속 순차+간격 `<5s` 금지 | 동일 | 동일 | `WARN` |
| `RFU09` | 권리·출처·인용 고지 블록 존재 여부 | 설명글 + 인용 표기 필수 | 설명글 + 화면 IP 표기 권장 | 설명글 필수 | `BLOCK` (`licensed` 제외) |
| `RFU10` | 금지 꼼수 탐지(강제 미러링·워터마크 훼손) | 좌우반전/과도 크롭(`>20%`) 차단 | 동일 | 동일 | `BLOCK` |

> **예외 처리:** `rights_status == "licensed"` 또는 `"press_kit"`(실측 증빙 파일 해시 첨부 시)일 경우에만 `RFU01`/`RFU02`/`RFU05`/`RFU08`을 `INFO`로 완화하되, `RFU03`(타사 BGM 핑거프린트)과 `RFU09`(출처·협찬 고지)는 유지한다.

### 4.4 리뷰 오디오 믹싱 & 자막 프로필

- **오디오 4스템 규약 (`48kHz` 스테레오, `DES-77/85` 호환)**:
  - `VO` (해설 내레이션): `-14.0 LUFS` 목표(`critique`는 `-16.0 LUFS`), `dialogue_chain` 적용, `LRA 4.0~7.0 LU`.
  - `DX_QUOTE` (원작 대사 인용 창): `VO` 자동 휴지 구간에만 배치, `highpass=120Hz` + `lowpass=7500Hz` 중심 대역 정돈으로 원작 BGM 저역/고역 누출 억제, 양단 `80ms` 크로스페이드.
  - `MX` (자체/라이선스 BGM): `VO` 발화 중 **`-12 dB` 덕킹**, 휴지/전환 중 `-6 dB` 복귀(마이크로 스웰).
  - `FX` (챕터 붐·우시·강조 팝): `-10 ~ -14 dB`, 마스터 출력 **`alimiter=-1.0 dBTP`**.
- **리뷰 전용 자막 프로필 3종 (`references/review-caption-profiles/`, `video-postproduction-skills/` 33개 스냅샷 불변 유지)**:
  1. `longform-ko-review-hud`: 상하 얇은 검정 레터박스(10%), 하단 흰 산세리프 + 키워드 `레드/옐로우` 볼드 이탤릭 팝 + 좌상단 `작품명 | 챕터` + 우상단 소형 IP 표기 옵션 (`REF-01`/`REF-29` 결합).
  2. `longform-ko-review-dual`: 하단 검정 바(내레이션) + 화면 내부 큰 외곽선 따옴표(원작 대사 분리, `REF-14`형) 또는 씬별 유색 외곽선(`REF-29`형).
  3. `shorts-ko-review-impact`: `9:16` 프레임형/풀프레임, 1줄 밀착 반투명 스크림(`REF-11`형) + 키워드 2색 팝, 모바일 안전영역 준수.

### 4.5 패키징 출력 스키마 (`packaging-pack-v1.json`)

```json
{
  "route": "R-REVIEW",
  "submode": "review_critique",
  "work_meta": {"title": "", "year": 0, "director_or_studio": "", "ott_links": [], "copyright_holder": ""},
  "spoiler_policy": "partial_split",
  "rights_status": "fair_use_critique",
  "titles": [{"formula": "thesis_with_name", "text": ""}, {"formula": "curiosity_withheld", "text": ""}, {"formula": "numeric_detail", "text": ""}],
  "thumbnail_spec": {"style": "kr_2line_hook", "frame_ts_s": 0.0, "lines": [], "accent_color": "#FFD83B", "badge": null},
  "description": {"hook": "", "chapters": [], "work_info": "", "spoiler_notice": "", "fair_use_and_contact": "", "bgm_credits": "", "hashtags": []},
  "pinned_comments": {"title_ott_reveal": "", "discussion_prompt": "", "series_funnel": ""},
  "cta_plan": {"intro_first_30s": "none", "mid_or_end": "end_next_ep", "lines": []}
}
```

---

## 5. 단계별 구현 작업지시서 (사용자 설계 승인 후 착수)

- **Wave 1 — 라우팅·계약 배선**: `genre-aliases.yaml`, `genre_profile.py`, `route-registry.json`, `folder-taxonomy.json`, `stage_bridge.py`, `prompt-guides/`에 `R-REVIEW` 추가 및 라우팅 단위 테스트 통과(`영화 기생충 리뷰`, `진격의 거인 애니 리뷰` 오라우팅 0건).
- **Wave 2 — 공정 이용 안전 게이트 & 비트 매처**: `scripts/review_fairuse_lint.py`(`RFU01`–`RFU10`) + `scripts/review_mode.py`(`intake`, `script-lint`, `align`, `match-beats`, `fairuse-lint`, `package`) + 합성 fixture 회귀 테스트.
- **Wave 3 — 포스트 브리지·자막 프로필·NLE 내보내기**: `caption-direction/profiles/` 리뷰 3종 추가, `post_engine_bridge.py` 경유 `render`(`DX_QUOTE` 대역 창 + `-12 dB` 덕킹 + `-14 LUFS`/`-1.0 dBTP` + OTIO/FCPXML 내보내기) 연동 + `check-acceptance video-postproduction-skills` 스냅샷 갱신.
- **Wave 4 — 실전 E2E 스모크 & 문서 승격**: 공개 예고편/합법 샘플 기반 3분 `review_critique` + 60초 `review_summary` 실전 E2E 통과, 콘택트 시트·오디오·`RFU` 게이트 증거 확보 후 `DES-89` `draft → review → approved → active` 전환.

---

## 승인 기록

| 날짜 | 전환 | 승인자 | 근거 | 비고 |
|---|---|---|---|---|
| 2026-12-21 | (신규) → `draft` | user | 사용자 지시: Flucto 기반 국내외 영화·애니 리뷰 30+ 레퍼런스 분석 및 리뷰 모드 설계 문서 작성 | 34개 레퍼런스·8편 MP4 실측 완료 |
| 2026-12-21 | `draft` → `review` | user | 사용자 지시 "응 해야될 일들을 진행해" 및 Wave 1~4 구현 완료 | `scripts/review_mode.py`, `scripts/review_fairuse_lint.py` 구현 |
| 2026-12-21 | `review` → `approved` | user | 사용자 구현 승인 및 `tests/test_des89_review_mode.py` 7/7 + `prompt-guides/verify.py` 644/644 통과 | 독립 FFmpeg E2E(1080p·쇼츠) 실증 |
| 2026-12-21 | `approved` → `active` | user | `docs/qa/2026-12-21-des89-review-mode-acceptance-report.md` | `00_review/`·`references/review-caption-profiles/` 정합 반영 |
| 2026-12-22 | v2.0 확장 (`active` 유지) | user | 한국 대표 영화리뷰 6채널 Flucto 자막·구조 대조 분석 | 4대 아키타입 `plan-story`, 멀티샷 리프레임, 어절 1줄 자막, 가변 호흡, `RFU11`–`RFU14`·`RSL06`–`RSL09` 추가 |
| 2026-12-22 | v2.1 스토리텔링 기본값 전환 (`active` 유지) | user | 사용자 피드백: 영화 리뷰는 평론가식 감독 인터뷰 에세이가 아니라 실제 영화 스토리 + 장면 매칭 영화 클립 편집 | `kr_story_walkthrough` 기본값, `clip_only_story`(카드 0%), `catalog-scenes` 시각 씬 카탈로그·샷 경계 클램핑, `DX_QUOTE` 음량 정규화 |

---

## 6. v2.0~v2.1 한국 영화리뷰 채널 실측 고도화 (스토리텔링 기본값 · 100% 영화 클립 매칭 · 어절 1줄 자막 · 가변 호흡 · `RFU11`–`RFU14`)

한국 대표 영화리뷰 채널 6곳(`지무비`, `고몽`, `김시선`, `은막의 사유`, `기묘한 케이지`, `리뷰엉이`)의 실측 대본·호흡·저작권 생존 구조를 v1.0 엔진에 반영해 다음 5축을 고도화했다. 정본 매뉴얼은 [한국 영화리뷰 연출·저작권 플레이북](../../../references/korean-movie-review-playbook.md)이다.

1. **스토리 아키타입 (`plan-story`, `review-script-v1.schema.json`)**:
   - **`kr_story_walkthrough`(기본값 — 영화 줄거리·인물·사건 스토리텔링 + `clip_only_story=true` 100% 영화 클립 매칭)**를 1순위 기본값으로 두고, `kr_promo_cliffhanger`(무결말 홍보 유도형 클리프행어, `ending_withheld=true`, `clip_only_story=true`), `kr_ending_thesis`(결말·복선 역전 해석형), `kr_concept_explainer`(현실 개념·배경지식 해설형), `kr_shorts_hook_loop`(쇼츠 반전 루프형, `clip_only_story=true`) 5종을 정식 지원하고 Flucto `.md`의 `[MM:SS]`/`>>` 인용구 자동 추출을 연동했다.
2. **시각 씬 카탈로그 & 씬·컷 연결 연출 (`catalog-scenes`)**:
   - `catalog-scenes`가 검출 씬의 중간 프레임 휘도(`mean_luma`)·대비(`std_luma`)를 측정해 블랙/타이틀 슬레이트를 자동 제외(`usable_story_footage=false`)하고 콘택트 시트(`00_review/scene_catalog_sheet_*.jpg`)와 `00_review/scene-catalog-v1.json`을 생성한다.
   - `match-beats`는 `matched_scenes` 및 `scene_tags` 시맨틱 매칭으로 스토리 문장과 시각 장면을 1:1 결속하고, 샷 경계 안쪽(`0.06s` 안전 마진)으로 클램핑해 인접 블랙 타이틀 카드 유출을 차단한다.
   - `clip_only_story=true` 모드에서는 Pillow 텍스트·인용·그리드 카드를 0%로 차단한다. 비평 모드(`clip_only_story=false`)에서만 `spotlight_freeze`·`grid_montage`·`citation_card` 등을 제한 배치한다.
   - `intake`에서 각 씬의 `act_zone`(`opening`, `setup`, `escalation`, `climax_tail`)을 분류하고, 무결말 홍보형·무스포 모드에서 본편 길이(`>240s`) 소스의 후반 `>85%` 구간(`climax_tail`)을 자동 배제한다.
   - `source_clip`에 `full`(크롭 0%) → `push_in`(중앙 6%) → `tight_cu`(상단 얼굴 가중 11%) 멀티샷 마이크로 리프레임을 순환 적용하며 `dip_to_black`·`j_cut`·`l_cut` 전환 문법을 지원한다.
3. **한국형 1줄 어절 자막 청커 (`chunk_korean_caption_phrases`)**:
   - 기존 글자 수 고정 절단(`txt[i:i+mc][:2]`) 버그를 제거하고 어절·구두점·연결어미 기준으로 끊어 **어절 절단 0%·글자 누락 0%**로 음절+구두점 가중치 비례 타임스탬프를 배분한다. `DX_QUOTE`는 `[화자] “대사”`로 상단 분리 렌더링하며, `partial_split` 스포일러 진입 시 최대 3.5초 `SPOILER_BADGE`를 표시한다.
4. **호흡과 가변 리듬 곡선 및 `DX_QUOTE` 음량 정규화**:
   - `hook`(1.6s, 호흡 0.06s) → `setup`(2.5s, 0.14s) → `escalation`(2.1s, 0.10s) → `climax`(3.1s, 반전 직전 0.26s 숨 고르기) → `outro`(2.7s, 0.18s)와 `(0.78, 1.06, 1.24)` 반-메트로놈 변주, `DX_QUOTE` 전후 호흡 여백(`0.12s`/`0.10s`), `highpass=160,lowpass=4200,afftdn=nf=-22,acompressor` OST 억제 체인 및 목표 `LUFS` 음량 정규화를 적용했다.
5. **다층 저작권·품질 게이트 확장 (`RFU11`–`RFU14` 및 `RSL06`–`RSL09`)**:
   - `clip_only_story=true`일 때 `RFU02`는 비현실적인 정적 카드 강제 대신 평균 원작 컷 길이(`>3.8s` 경고, `>4.8s` 차단)로 점프컷 압축 밀도를 검증하며, `RFU07` 인터컷 카드 다양성 경고는 생략한다.
   - `RFU11`: `promo_cliffhanger`의 `full_spoiler` 및 본편 후반 `>85%` 엔딩 노출 차단.
   - `RFU12`: 연속 5컷 재생시간 표준편차 `<0.08s` 메트로놈 컷 리듬 경고.
   - `RFU13`: 20초 이상 타임라인에서 정적 텍스트 카드(`chapter_card`, `citation_card`) 과다 도배(`>40%` 경고, `>60%` 차단).
   - `RFU14`: 비허가 모드에서 `DX_QUOTE` 연속 대사 이어붙이기(`<1.5s` 간격) 차단.
   - `RSL06`–`RSL09`: 단일 세그먼트 `>180`자 분할 권고, `ending_withheld` 결말 누설 문구 차단, 인과·역접 전환어 부재 경고, 롱폼 스토리·인터컷/대사/씬바인딩 부재 경고.
