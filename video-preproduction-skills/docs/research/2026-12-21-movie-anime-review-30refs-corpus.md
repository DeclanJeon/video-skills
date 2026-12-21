# 영화·애니메이션 리뷰 영상 34개 레퍼런스 실측 코퍼스 (`DES-89` 근거 자료)

- 작성일: 2026-12-21
- 수집 도구: `flucto` CLI (`search`, `md`, `download`, `yt-dlp` v2026.11.24 익명 공개 메타·고정댓글 조회), `ffmpeg` n8.1.3 (`ebur128`, `silencedetect`, `select=gt(scene,0.28)`), Pillow 콘택트 시트 + 로컬 에이전트 시각 판독
- 관련 설계 문서: [DES-89 영화·애니 리뷰 모드 설계](../design/89-video-review-mode-research-and-route-design.md)
- 윤리·권리 준수: 익명 공개 정보만 수집(로그인·쿠키·DRM·우회 없음). 다운로드한 임시 MP4·썸네일·시트는 분석 완료 후 `/tmp/flucto_review_research`에서 전량 삭제하고 저장소에 커밋하지 않음.

## 0. 근거 표기 및 한계

- **`[OBS]`**: `ffprobe` / `ffmpeg ebur128` / `silencedetect` / `scene-detect` / 콘택트 시트·썸네일 픽셀에서 직접 관측·계측한 값.
- **`[SOURCE_CONFIRMED]`**: `flucto md` 자막 마크다운 및 익명 공개 메타데이터(제목·설명·챕터·고정댓글) 원문에서 확인한 값.
- **`[INF]`**: 위 관측을 종합한 연출·편집·저작권 대응 구조의 추론.
- **수집 한계 (정직한 기록)**:
  1. 총 36개 후보를 조회했으나 `6OK9B-D5ono`(자막 없음) 및 `VaD_0OP3-eU`(검색 오탐 어린이 동요) 2건을 제외해 **유효 34개 고유 채널**을 최종 코퍼스로 확정했다.
  2. 익명 YouTube 검색으로 한국어 `<= 90s` 리뷰 쇼츠(`#shorts`) 중 자막이 제공되는 정식 리뷰 영상을 확보하지 못해, 본 코퍼스는 **롱폼 8~40분 리뷰·해설·요약 34편**의 실측치다. 쇼츠 리뷰 서브모드(`review_shorts`)의 길이·배속·컷 기준은 본 코퍼스의 요약 채널(`ASL 1.7~2.3s`, `sil=0%`)과 기존 [짜집기 쇼츠 절차](../../../references/remix-shorts-flucto.md) / [DES-30](../design/30-rhythm-dual-format-and-motion-sfx-contract.md) 실측 규칙을 교차 결합(`[INF]`)한다.
  3. 한국어 요약형 채널(`지무비`, `고몽`, `KIMSISEON`, `달빛뮤즈`, `덕양소`, `나롱이네`)은 자막 마크다운 안에 원작 영어/일본어 대사(`>>`)와 한국어 내레이션이 혼재한다. 따라서 전체 러닝타임 대비 한글 음절률(`syl/s`)은 **내레이션 비중을 반영한 혼합 수치**이며, 순수 내레이션만 추출할 경우 실제 발화 속도는 더 빠르다.
  4. `flucto info` CLI는 `id`/`title`/`thumbnail`/`duration`/`uploader`/`view_count` 6개 필드만 반환하므로, `description`·`chapters`·`is_pinned` 고정댓글은 `flucto` 번들 `yt-dlp --skip-download --dump-single-json --get-comments --extractor-args "youtube:max_comments=8,8,0,0"`(무쿠키 익명 공개 조회)으로 보완했다.

---

## 1. 분면별 요약 통계 (`[SOURCE_CONFIRMED]`)

| 분면 | 편수 | 길이 중앙값 (최소–최대) | 제목 길이 중앙값 | 챕터/타임스탬프 | 권리·인용 고지 | 스포일러 경고 | BGM 크레딧 | 고정댓글 비율 | VO 내 CTA 비율* |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `Q1_KR_MOVIE` (국내 영화 요약·비평) | 10 | 22:14 (8:27–40:14) | 36.5자 | 30.0% | 20.0% | 0.0% | 10.0% | 60.0% | 60.0% |
| `Q2_KR_ANIME` (국내 애니 리뷰·해석) | 6 | 13:10 (8:02–25:00) | 37.0자 | 16.7% | 0.0% | 0.0% | 50.0% | 66.7% | 66.7% |
| `Q3_EN_MOVIE` (해외 영화 리뷰·에세이·요약) | 10 | 11:46 (8:07–21:32) | 41.5자 | 50.0% | 0.0% | 0.0% | 20.0% | 10.0% | 50.0% |
| `Q4_GLOBAL_ANIME` (해외·일본 애니·영화 해설) | 8 | 23:59 (9:01–38:12) | 41.5자 | 75.0% | 37.5% | 25.0% | 37.5% | 75.0% | 87.5% |

\* `VO 내 CTA 비율`은 정규식 1차 검출치이며, 스폰서 멘트·작품 대사 속 `"구독"`/`"subscribe"` 오탐을 정성 판독으로 분리한 실제 구걸/유도 CTA 분포는 §4에 별도 정리했다.

### 언어별 혼합 발화 밀도 분포 (`[SOURCE_CONFIRMED]`)

| 언어 | 표본 수 | 단위 | 최소 | p25 | 중앙값 | p75 | 최대 | 해석 (`[INF]`) |
|---|---:|---|---:|---:|---:|---:|---:|---|
| 한국어 (`ko`) | 16 | 한글 음절/초 (`syl/s`, 전체 러닝타임 기준) | 1.93 | 3.68 | **4.71** | 6.42 | 6.91 | 원작 대사 비중 큰 요약형(1.9–4.2) vs 연속 비평형(6.0–6.9)으로 **양극화** |
| 영어 (`en`) | 15 | 단어/분 (`WPM`) | 121.6 | 149.1 | **183.0** | 201.8 | 227.9 | 정적 에세이(122–161) vs 리뷰/리캡(183–228) |
| 일본어 (`ja`) | 3 | 문자/초 (`char/s`) | 5.93 | 5.93 | **7.02** | 7.59 | 7.59 | 고밀도 고속 해설(5.9–7.6) |

---

## 2. 34개 레퍼런스 마스터 목록 (`[SOURCE_CONFIRMED]`)

| ID | 분면 | 채널 | 제목 (원문 링크) | 길이 | 조회수 | 발화 밀도 | 설명글 표지 | 고정댓글 요약 |
|---|---|---|---|---:|---:|---:|---|---|
| REF-01 | `Q1_KR_MOVIE` | 지무비 : G Movie | [매일 동양인 인종차별하며 체크인 거부하던 호텔 직원이, 오늘은 자산 10조 동양인 대부](https://www.youtube.com/watch?v=hDlqFcfNAA0) | 22:37 | 6,864,179 | 4.2 syl/s | 챕터 | 고정: 43번째 G리는 시리즈, 영화 드라마 속 ≪G렸던 사이다 장면들≫ 였습니다. ------------… |
| REF-02 | `Q1_KR_MOVIE` | 고몽 | [한국 최고의 논란작 더 강력해진 박화영2가 돌아왔다 ㄷㄷㄷ [어른들은몰라요]](https://www.youtube.com/watch?v=CAw2FPXpAcM) | 11:38 | 5,890,665 | 3.19 syl/s | 권리/인용 | 고정: 난 삼삼한 남자 고몽 넌? +5/6 vod 출시… |
| REF-03 | `Q1_KR_MOVIE` | KIMSISEON | [은밀한 스튜어디스가.. 냄새.변.태를 만났는데.. 연기 미쳤다...몰입도 2000% 누](https://www.youtube.com/watch?v=xni8DzbMuFw) | 22:18 | 5,027,395 | 4.17 syl/s | 권리/인용/BGM | 고정: 《뉴 노멀》 보러가기 유튜브 👉 https://youtu.be/xEMUirK08P0 그 외 👉 ht… |
| REF-04 | `Q1_KR_MOVIE` | B tv 이동진의 파이아키아 | [완벽한 사랑은 어떻게 공포가 되었나 [옵세션] 리뷰](https://www.youtube.com/watch?v=et0wbqt6swQ) | 40:14 | 1,015,566 | 6.84 syl/s | - | 고정: OTT 저렴하게 보는 법부터 자막 2개 쓰는 법까지! 👉호준 매니저가 상세히 알려주는 OTT 꿀팁 … |
| REF-05 | `Q1_KR_MOVIE` | 달빛뮤즈 | [생활의 달인에서 살인의 달인이 되어버린 착한 여자](https://www.youtube.com/watch?v=Z7wLPR6wUew) | 26:03 | 2,150,392 | 3.39 syl/s | - | 고정: ★ 영상에서 말씀드리지 못한 영화 정보가 궁금하시면 http://bit.ly/2GSCTWe 여기를 … |
| REF-06 | `Q1_KR_MOVIE` | 리뷰엉이: Owl's Review | [영화 빅쇼트로 정말 쉽게 설명하는 서브프라임 모기지 사태](https://www.youtube.com/watch?v=aLFbFLepUjM) | 10:43 | 1,085,662 | 4.17 syl/s | - | 고정: 리뷰엉이님 대박.. 이거 보고 서브 프라임 모기지 사태가 이해됐어요! 전설로만 듣던 그런 이야기였는… |
| REF-07 | `Q1_KR_MOVIE` | 백수골방 | [어른이 되면 꼭 다시 봐야하는 영화 : 포레스트 검프](https://www.youtube.com/watch?v=5BTu0Th-jhA) | 8:27 | 394,987 | 3.95 syl/s | - | - |
| REF-08 | `Q1_KR_MOVIE` | 발없는새 | [내가 불안하다고 했지? \| [어벤져스: 둠스데이] 리뷰](https://www.youtube.com/watch?v=0hhNuH4ykmU) | 11:54 | 184,226 | 6.66 syl/s | 챕터 | - |
| REF-09 | `Q1_KR_MOVIE` | 천재이승국 GeniusSKLee | [초보자 주목! '듄 파트 2' 보기 전에 알면 딱 좋은 스토리 맥락과 주요 설정들](https://www.youtube.com/watch?v=HDqASzEeRfg) | 22:10 | 1,085,086 | 6.42 syl/s | 챕터 | - |
| REF-10 | `Q1_KR_MOVIE` | 거의없다 | [이해하지 못하고 욕망하는데 사랑은 [가능]한 것인가 \| 넷플릭스 가능한 사랑(Poss](https://www.youtube.com/watch?v=EaLxsmesrBE) | 35:33 | 340,457 | 6.91 syl/s | - | - |
| REF-11 | `Q2_KR_ANIME` | 덕양소 | [마음을 읽을 수 있는 능력이 생겼는데 직장 동료가 날 좋아하는 것 같다](https://www.youtube.com/watch?v=Lck35FJGo7E) | 9:33 | 1,905,967 | 3.68 syl/s | BGM | 고정: BL애니메이션 입니다!!!! 애니제목➡30살까지 동정이면 마법사가 될 수 있대 보러가기➡https:… |
| REF-12 | `Q2_KR_ANIME` | 진돌 | [이 정도 애니는 알아야 무시당하지 않아](https://www.youtube.com/watch?v=tMU3JQlN5uI) | 20:07 | 794,826 | 5.37 syl/s | - | - |
| REF-13 | `Q2_KR_ANIME` | 유장마 | [끝내주는 작화로 그려낸 미녀(자칭)의 여행기! 마녀의 여행 리뷰](https://www.youtube.com/watch?v=PQ3UIoNCWss) | 9:21 | 152,396 | 5.23 syl/s | - | - |
| REF-14 | `Q2_KR_ANIME` | 김러프 | [1화의 이 장면이 결말이었던 진격의 거인 해석](https://www.youtube.com/watch?v=h2cA3VQehaw) | 8:02 | 473,030 | 6.2 syl/s | - | 고정: 시청자분들 중 구독 안하신 분들이 99%라고 합니다.. 흥미로운 영상들 위주로 만들어볼테니 구독해주… |
| REF-15 | `Q2_KR_ANIME` | Jisik Manager | [이게 TV판인가, 극장판인가? 프리렌의 이름이 가진 의미 [장송의 프리렌]](https://www.youtube.com/watch?v=OZdj9sfD91M) | 16:47 | 318,961 | 5.97 syl/s | 챕터/BGM/OTT | 고정: 1. 자전거탄비행기님, 커피 한잔 후원, 진심으로 감사드립니다!! 2. 원작은 액션 외에는 다 잡은… |
| REF-16 | `Q3_EN_MOVIE` | Jeremy Jahns | [Avengers: Doomsday - Movie Review](https://www.youtube.com/watch?v=rS-MpDztZPE) | 9:01 | 3,180,696 | 200.1 WPM | OTT | - |
| REF-17 | `Q3_EN_MOVIE` | Nerdwriter1 | [Parasite's Perfect Montage](https://www.youtube.com/watch?v=ma1rD2OP85c) | 8:07 | 6,767,752 | 121.6 WPM | BGM | - |
| REF-18 | `Q3_EN_MOVIE` | Every Frame a Painti | [Jackie Chan - How to Do Action Comedy](https://www.youtube.com/watch?v=Z1PCtIaM_GQ) | 9:04 | 25,428,036 | 161.1 WPM | BGM | - |
| REF-19 | `Q3_EN_MOVIE` | Accented Cinema | [The References in Kung Fu Hustle \| Video Essay](https://www.youtube.com/watch?v=ixeHttmdsZY) | 15:43 | 1,907,883 | 145.3 WPM | 챕터 | - |
| REF-20 | `Q3_EN_MOVIE` | Filmento | [Artemis Fowl — How to Insult the Audience \| Ana](https://www.youtube.com/watch?v=x9H07U0BhAQ) | 19:20 | 1,973,209 | 177.7 WPM | 챕터/OTT | - |
| REF-21 | `Q3_EN_MOVIE` | ScreenCrush | [Avengers: Doomsday: Post-Credits Scene and ENDIN](https://www.youtube.com/watch?v=qhntxsTrLvU) | 21:32 | 2,591,039 | 218.7 WPM | - | 고정: Jump into the Doom Strike event NOW: https://bit.ly/scr… |
| REF-22 | `Q3_EN_MOVIE` | Fantastic Captain | [In 2029, Survived Mankind Arrived On A New Plane](https://www.youtube.com/watch?v=0Gxqvf-fq74) | 12:02 | 314,565 | 201.8 WPM | 챕터 | - |
| REF-23 | `Q3_EN_MOVIE` | The Closer Look | [How Tarantino Writes A Scene](https://www.youtube.com/watch?v=XATONsyKml0) | 17:11 | 3,699,573 | 182.6 WPM | 챕터 | - |
| REF-24 | `Q4_GLOBAL_ANIME` | Gigguk | [Fall Anime 2026 In A Nutshell](https://www.youtube.com/watch?v=F4szP1PPx-U) | 27:14 | 2,028,755 | 186.7 WPM | 챕터 | 고정: Sword x Staff’s collab with That Time I Got Reincarnate… |
| REF-25 | `Q4_GLOBAL_ANIME` | Mother's Basement | [HOTTEST TRASH Anime of Fall 2024](https://www.youtube.com/watch?v=6ZGjWcySCBM) | 35:53 | 823,050 | 165.0 WPM | 챕터 | 고정: Check out Rocket Money for free: https://RocketMoney.co… |
| REF-26 | `Q4_GLOBAL_ANIME` | Super Eyepatch Wol | [The Manga That Breaks People](https://www.youtube.com/watch?v=hVYzc2Xpup0) | 23:56 | 6,438,612 | 149.1 WPM | 챕터/BGM | 고정: Yo yo thanks for watching the video ~~ this is nearly d… |
| REF-27 | `Q4_GLOBAL_ANIME` | Scamboli Reviews | [2017 Wasn't Ready for This Anime](https://www.youtube.com/watch?v=JzRQf_rp8Kw) | 9:01 | 3,569,958 | 183.0 WPM | 챕터 | 고정: Go to https://nordvpn.com/scamboli or use code scamboli… |
| REF-28 | `Q4_GLOBAL_ANIME` | Replay Value | [The Secret Sauce That Makes Apothecary Diarie](https://www.youtube.com/watch?v=x10dY5e3mpo) | 12:40 | 372,665 | 203.1 WPM | 챕터/BGM | 고정: If you feel like you don't have anything to add to the … |
| REF-29 | `Q4_GLOBAL_ANIME` | ミシマ. | [【葬送のフリーレン】たった2秒の原作改変がヤバい？涙のシーンを改変した本当の理由..原作では描か](https://www.youtube.com/watch?v=7sjcRD8vjDY) | 12:15 | 1,599,221 | 7.59 char/s | 권리/인용 | - |
| REF-30 | `Q4_GLOBAL_ANIME` | やまちゃん。 | [【進撃の巨人 特別編】もはや芸術やろ...！！最終139話で回収された全伏線20選を徹底考察！！](https://www.youtube.com/watch?v=-nkVRdfoPTI) | 38:12 | 3,073,521 | 7.02 char/s | 권리/인용/스포/BGM | 고정: 最終話の伏線回収で1番好きなのは？… |
| REF-31 | `Q4_GLOBAL_ANIME` | ネタリカ【映画紹介・レビュー】 | [【感想・考察】映画『教皇選挙』解説レビュー：SSS級ミステリー・サスペンス、一級品のエンタメ映画](https://www.youtube.com/watch?v=-sec25Gov6M) | 24:03 | 163,219 | 5.93 char/s | 챕터/권리/인용/스포 | - |
| REF-32 | `Q2_KR_ANIME` | 나롱이네 | [세상 달달한 커플들의 이야기 담은 레전드 로맨스 코미디 애니메이션 [애니리뷰/쿠키있음🍪](https://www.youtube.com/watch?v=zYg6vXN7hzk) | 25:00 | 473,327 | 1.93 syl/s | BGM | 고정: 애니이름 : 무지개빛 데이즈 애니 보는 곳 : https://laftel.net/item/41153… |
| REF-33 | `Q3_EN_MOVIE` | Chris Stuckmann | [Dune - Movie Review](https://www.youtube.com/watch?v=3OKpECsviu0) | 8:30 | 1,388,623 | 193.4 WPM | 챕터 | - |
| REF-34 | `Q3_EN_MOVIE` | Movie Recaps | [Drilling on Mars Unleashes an Ancient Virus That](https://www.youtube.com/watch?v=99Q0SMZiDyw) | 11:29 | 993,685 | 227.9 WPM | - | - |

---

## 3. 대표 8개 샘플 MP4 음향·컷 리듬 실측 (`[OBS]`)

측정 구간: 오디오 `ebur128`·`silencedetect(-38dB, >=0.25s)` 첫 360초, 컷 검출 `select=gt(scene,0.28)` 첫 240초(0.25초 미만 플래시 병합).

| ID | 분면 | 채널 | 해상도 / FPS | Integrated LUFS | True Peak | LRA | 무음 비율 | 컷 수(240s) | 분당 컷 | ASL 평균 | p50 / p90 | 최대 컷 | `<3.5s` 비율 |
|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| REF-01 | `Q1_KR_MOVIE` | 지무비 : G Movie | 854×480 / 29.97fps | -15.6 LUFS | +1.7 dBTP | 5.4 LU | **0.0%** | 103 | 25.9/m | **2.29s** | 1.53s / 3.97s | 32.97s | **83.5%** |
| REF-07 | `Q1_KR_MOVIE` | 백수골방 | 640×272 / 23.976fps | -20.2 LUFS | -1.3 dBTP | 7.0 LU | **12.56%** | 45 | 11.0/m | **5.32s** | 3.13s / 13.26s | 29.49s | 51.1% |
| REF-11 | `Q2_KR_ANIME` | 덕양소 | 854×480 / 29.97fps | -21.1 LUFS | -2.4 dBTP | 6.8 LU | 6.22% | 106 | 26.6/m | **2.23s** | 1.92s / 3.64s | **8.31s** | **86.8%** |
| REF-14 | `Q2_KR_ANIME` | 김러프 | 854×480 / 29.97fps | -12.5 LUFS | +0.4 dBTP | 4.6 LU | **0.0%** | 11 | 2.6/m | **21.07s*** | 15.55s / 54.09s | 64.06s | 36.4% |
| REF-17 | `Q3_EN_MOVIE` | Nerdwriter1 | 854×358 / 24.0fps | -13.8 LUFS | -1.1 dBTP | 5.0 LU | 2.33% | 44 | 11.0/m | **5.35s** | 4.46s / 10.83s | 15.50s | 31.8% |
| REF-34 | `Q3_EN_MOVIE` | Movie Recaps | 854×480 / 29.97fps | -18.0 LUFS | -5.9 dBTP | **1.7 LU** | **0.0%** | 68 | 16.8/m | **3.53s** | 2.29s / 5.74s | 47.81s | **72.1%** |
| REF-24 | `Q4_GLOBAL_ANIME` | Gigguk | 854×480 / 30.0fps | -14.0 LUFS | +0.5 dBTP | 6.1 LU | 0.56% | 141 | **35.1/m** | **1.70s** | 1.10s / 3.93s | 12.80s | **89.4%** |
| REF-29 | `Q4_GLOBAL_ANIME` | ミシマ. | 854×480 / 30.0fps | -19.7 LUFS | -2.8 dBTP | **2.3 LU** | **0.0%** | 49 | 12.3/m | **4.79s** | 4.30s / 8.13s | 11.17s | 28.6% |

\* `REF-14 김러프`의 `ASL=21.07s`는 콘택트 시트 판독 결과, 씬 검출 오탐이 아니라 **동일 흑백 만화 패널·정지 키프레임 장기 홀드(최대 35s+) + 크로스 디졸브 + 고정 하단 검정 자막 바**를 쓰는 정지화 에세이 문법 때문임이 시각 확인되었다.

### 콘택트 시트 시각 판독 요약 (`[OBS]`, 8장 완독)

| ID | 채널 | 캔버스·프레이밍 | 자막 구조·포인트·강약 | 클립 사이 삽입(인터컷)·변형 기법 |
|---|---|---|---|---|
| REF-01 | 지무비 | 풀폭 + 상하 얇은 검정 레터박스 HUD 바 | 하단 바 흰 산세리프. `18:12`에 대형 볼드 이탤릭 **`모두를` 레드 컬러 팝** 강조. 좌상단 작품/챕터 `\|` 라벨, 우상단 시리즈 워터마크 | 검정 로고 인트로, 작품명 골드 타이틀 오버레이, 다수 작품 앤솔로지 교차 편집 |
| REF-07 | 백수골방 | 2.35:1 자연 시네마스코프 클린 풀블리드 | 희소 자막(8/24 프레임), 흰 얇은 산세리프 + 원작 대사 `"..."` 따옴표. 컬러 팝·배경박스·워터마크 없음 | 세피아 아카이브 인용 + 하단 각주 **`* 반박을 하기 위해 해당 해설을 인용합니다`**, 검정 딥 전환(`07:24`) |
| REF-11 | 덕양소 | 16:9 풀블리드 + 세로 포스터 **블러 확대 배경 필러박스** | 24/24 상시 단일줄 흰 산세리프 + **반투명 짙은 회검정 밀착 박스**(화이트 플래시 위에서도 가독성 100%). 컬러 팝·화자 구분 없음 | 오프닝 만화/밈 훅(황금 방사선 배경), 화이트 플래시 전환, 엔딩 공식 포스터 2종 |
| REF-14 | 김러프 | 전 프레임 고정 두꺼운 검정 하단 바(~12–15%) | **이중 계층 자막**: ① 하단 검정 바 = 작은 내레이션, ② 화면 내부 = 더 큰 흰 외곽선 원작 대사 인용 | 흑백 만화 패널 장기 홀드·재사용 키프레임, 암전 휴지(`02:57`), 고명암 디졸브 |
| REF-17 | Nerdwriter1 | 2.39:1 클린 풀블리드 | 내레이터 자막 **없음**. 원작 한국어 대사 번역 소형 흰 자막만. 좌상단 세리프 **샷 카운터(`4`, `14`, `26`, `27`, `36`)** | **4×2 8분할 번호 매긴 몽타주 그리드**(`04:10`), 검정 챕터 카드(`THE CONSEQUENCES`), 스폰서/구독 엔드카드 |
| REF-34 | Movie Recaps | 16:9 클린 풀블리드 | 자막 **0/24(전무)**. 우하단 반투명 `© Movie Recaps` | 인터컷 전무(100% 원작 시간순 컷 편집, `LRA=1.7 LU` 평탄 압축 내레이션) |
| REF-24 | Gigguk | 16:9 혼합 캔버스(애니+웹캠+웹UI+50:50 분할) | 내레이터 자막 **없음**. 좌하단 평문 작품명 라벨(`AOASHI 2`). 검정 비트 카드 대형 세리프 | **최대 리믹스 밀도**: 검정 텍스트 카드, 시즌 차트 웹 UI, 스톡 실사, 진행자 웹캠, 50:50 스플릿 스크린, 밈·얼굴 컷아웃 합성 5종+ |
| REF-29 | ミシマ. | 16:9 풀블리드 애니(22/24) + 검정 챕터 카드 2장 | **박스 없는 굵은 흰 산세리프 + 장면/무드별 두꺼운 유색 외곽선**(보라=해설, 초록=마법/회상, 황금=감정, 청록=눈물, 검정=도입/독백). 우상단 **원작 IP 저작권 표기**(`©...製作委員会`) 상시 노출 | 검정 볼드 텍스트 훅/전환 카드(`00:01`, `07:10`), 짧은 정지 홀드(4–7초) |

---

## 4. 썸네일 그리드(34장) 실측 비교 (`[OBS]`)

| 지표 | 국내 (`thumbs_grid_kr.jpg`, n=16) | 해외·일본 (`thumbs_grid_global.jpg`, n=18) |
|---|---:|---:|
| 무텍스트(헤드라인 없음) | 2/16 (12.5% — REF-03, 07) | **6/18 (33.3%)** (EN 에세이·리캡 4/5가 무텍스트!) |
| 명시적 헤드라인 오버레이 | **14/16 (87.5%)** | 11/18 (61.1%) |
| 진행자/평론가 얼굴 노출 | 2/16 (REF-04, 12) | 2/18 (REF-16, 33) |
| 분할/콜라주/합성 | 2/16 | **7/18** (JP 3/3 + EN 리뷰어/Gigguk) |
| 노란색 외곽 프레임 테두리 | 2/16 (REF-05, 10) | 1/18 (REF-31 일본) — **영미권 0%** |
| 화살표·빨간 동그라미·별점 | 없음(`100만` 태그·채널마크만) | `↑` 1건(REF-29), `SC` 배지 1건(REF-21) |

- **Q1 국내 영화**: 요약형(REF-01/02/05/06)은 흰색+노랑/라임 2색 굵은 외곽선 + 상황형 말풍선/밈 콜아웃; 비평형(REF-04/07/08/09/10)은 어두운 하단 비네팅 + 1~2줄 명제 훅 또는 무텍스트 스틸.
- **Q2 국내 애니**: 밝은 파스텔·캐릭터 감정 클로즈업 중심, 하단 1줄 요약 또는 인용구(`“ 다녀와, 에렌 ”`).
- **Q3 해외 영화**: 양극화 — 블록버스터 리뷰어(진행자 50:50 분할 + `FAILURE`/`ENDING EXPLAINED`) vs 비디오 에세이·리캡(무텍스트 또는 초미니멀 세리프).
- **Q4 해외/일본**: EN 애니는 그래픽 아트성/밈 콜라주 중심; **JP 3편은 상단 배너+3분할 박스+메탈릭 2색 외곽선 등 텍스트 밀도 최상위**.

---

## 5. 권리·공정이용 고지 & 고정댓글 & CTA 원문 패턴 (`[SOURCE_CONFIRMED]`)

1. **저작권 고지 현실 (3가지 실전 유형)**:
   - **국내 대형 영화 요약형 = 허가·협업 명시**: `REF-02 고몽`("이환 감독님께 저작권 사용허가를 받은 자발적 리뷰영상"), `REF-03 KIMSISEON`("저작권사로부터 영화클립 사용을 허가받았으며"), `REF-05 달빛뮤즈`("본 영상은 배급사와 협의된 영상입니다").
   - **일본 해설·고찰형 = 구조화된 인용(`引用`)·권리귀속·삭제요청 연락처**: `REF-29 ミシマ.`, `REF-30 やまちゃん。`, `REF-31 ネタリカ` — 설명란에 출처, `著作権は著作権者様に帰属`, 문제 시 권리자 연락 창구 명시.
   - **해외 비디오 에세이 = Content ID 수익화 리스크 현실 고지**: `REF-26 Super Eyepatch Wolf` 고정댓글 원문 — *"this is nearly definitely going to run into some monetization trouble, so if you want to kick me over a buck or two on Patreon..."*
2. **고정댓글 5대 아키타입**:
   - **작품명·합법 OTT 공개형** (`REF-11 덕양소`, `REF-32 나롱이네`, `REF-03 KIMSISEON`): 제목에서 작품명을 숨겨 클릭을 만든 뒤 고정댓글로 `작품명 + Laftel/Heavenly/OTT 링크` 공개.
   - **알고리즘·토론 질문형** (`REF-30 やまちゃん。`, `REF-28 Replay Value`, `REF-03 숨은 그림 찾기 1/2/3`).
   - **시리즈·연관 영상 퍼널형** (`REF-01 지무비`, `REF-15 Jisik Manager`, `REF-04 이동진 파이아키아`).
   - **데이터 기반 구독 요청·오류 정정형** (`REF-14 김러프`: `"구독 안하신 분들이 99%"`, `REF-15`: 폰트 한자 반전 정정).
   - **스폰서·후원 헤지형** (`REF-21`, `REF-24`, `REF-25`, `REF-26`, `REF-27`).
3. **구독·좋아요·알림설정 CTA 실측**:
   - 정통 비평·요약 상위권 다수(`REF-02`, `REF-06`, `REF-07`, `REF-08`, `REF-13`, `REF-17`, `REF-18`, `REF-20`, `REF-32`, `REF-34`)는 **초반 30초 구걸 CTA 없음**.
   - **가치 연동 다음 편 예고형** (`REF-14 김러프`, 89.6%): `"다음 편에서 상세하게 다뤄보도록 할 테니 구독해 두시면 빠르게 영상을 접하실 수..."`
   - **반(反)-구걸 신뢰형** (`REF-10 거의없다`, 98.8%): `"추천과 구독을 강요하지 않습니다."`
   - **전통 아웃트로형** (`REF-15 Jisik Manager`, 90.5%): `"영상이 좋으셨다면 구독과 좋아요 부탁드립니다."`
   - **초반 1문장+알림 종형** (`REF-21 ScreenCrush`): `"please subscribe, smash that bell for alerts."`
   - **댓글·커뮤니티 유도형** (`REF-16`, `REF-21`, `REF-28`).
