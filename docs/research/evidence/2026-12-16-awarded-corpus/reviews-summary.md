# REVIEWS_SUMMARY — awarded corpus + own series (visual reverse-analysis)

- reviews: 26 (corpus 20 + own 6: `heiress_ep02–07`). 원문 전체는 조사 작업 폴더 `reviews/*.md`에 보관한다.
- 각 리뷰는 36프레임 타임스탬프 컨택트 시트 + 측정 수치 기반, [OBS]/[INF]/[CRE] 구분.
- 오디오는 청취하지 않았고 측정 수치만 사용(리뷰별 Coverage 참조).
- 커버리지 정본: 영상당 36프레임 = 0.0–4.5s 0.5s 간격 10프레임 + 5.0s~duration-0.2 균등 26프레임(5.0s 중복 없음). 프레임 사이 구간은 미시청, 오디오는 미청취(측정치만), 전사는 ASR JSON 참조.
- §11 기준선 정본(자사 6편 `heiress_ep02–07` median): ASL 2.70s, `<2.5s` 0.500, cuts/min 22.24, `cu_share`(ECU/CU+MCU) 0.841, `cu_only_share` 0.609, `silence_ratio` 0.046, `onset_rate_per_min` 184.4. EP02 단일 값(ASL ~3.6s·`<2.5s` ~32%·22샷/80s)은 비교 기준선이 아니며, 26편 모두 §11 정정 배너로 6편 median 기준선을 명시한다.
- 비수상 대조군 없음: 아래 전이 규칙은 관찰 문법 기록이며 성공 요인·인과 단정이 아니다. 신뢰도 O/P/I는 각 리뷰 §10 표기를 따른다.

## 영상별 핵심 (Top craft lessons 1–3줄 + 전이 규칙 수)

### 01_anthropy__kasheev — ANTHROPY (Contest winner 1st place) — reverse-analysis review
- Coverage: **frames seen (QA2 canonical):** 36프레임 — 0.0–4.5s 0.5s 간격 10프레임 + 5.0s~duration-0.2 균등 26프레임(5.0s 중복 없음). [OBS] / **unseen intervals:** 위 36개 타임스탬프 사이 전 구간; 연속 재생·오디오 청취는 하지 않음. [OBS] / **audio: not listened (metrics only)** — 오디오 수치는 analysis JSON 기준. [OBS] / **transcript:** ASR은 analysis JSON `asr` 및 본문 참조(미측정이면 `model:null, segments:null`). [OBS]
- Lessons: > [QA2 정직성 주석] 비수상 대조군이 없으므로 아래 'award-level' 표현은 성공 요인·인과 단정이 아니라 관찰 문법 기록이다. [OBS]/[INF] | 1. [OBS] 이중 리듬: median 2.08s에 8% >8s, 15% <1s — 균일 나열 아님. | 2. [OBS] ECU/CU 58%+insert 20%의 얼굴-사물 교대. | 3. [OBS] 27.5s/25.3s 롱홀드로 정지 표정 연기를 편집이 신뢰.
- Transferable rules (12):
  - 1. 오프닝 5초는 대사·자막 없이 3–4샷 톤 앵커(공간→신체 극CU)로 시작하라. **P** [OBS: 0–5s 3샷, 첫 자막 22.09s]
  - 2. 컷 길이를 이중 분포로 설계하라: median ~2s, <1s 약 15%, >8s 약 8%. **O** [OBS]
  - 3. 8–28초 홀드 ECU를 감정 비트마다 1개 이상 두고 카메라를 거의 고정하라(pan<0.1). **O** [OBS: 27.5/25.3/19.0s]
  - 4. 극CU와 사물 insert를 약 3:1로 교대시켜 호흡을 끊어라. **P** [OBS: 58% vs 20%]
  - 5. 키라이트를 화면 내 실용광(모니터·램프·발광 패널·창)으로 정하고 luma 30–40, dark 45% 내외로 두라. **P** [OBS/INF]
  - 6. 주인공 의상에 버건디/레드 1색을 고정하고 환경은 teal/blue로 통일하라. **P** [OBS]
  - 7. 빠른 구간은 0.3–1.0s 컷 5–7연타와 pan 3–4.8 whip으로 처리하라. **P** [OBS: #121–127, #61/#80/#124]
  - 8. 클라이맥스 직전 2–3초 근암흑(luma<5)·근무음(<-60dB) 비트를 넣어라. **P** [OBS: #118]
  - 9. 라우드니스를 오프닝 -40dB→클라이맥스 -16dB로 올리고 onset 35/min·tempo 230대 리듬을 유지하라. **P** [OBS]
  - 10. 자막은 흰 sans-serif 하단 중앙 1줄, 박스 없이, 대사 일부만 얹어라. **P** [OBS: 11/36장]
  - 11. 16:9에서는 문간·복도 깊이와 전경 블러로 2인 관계를 한 샷에 담아라. **I** [OBS: 380.96s, 398.05s]
  - 12. 최종 10초는 0.3–0.9s 7샷 플러리와 상승 motion으로 닫아라. **P** [OBS: #121–127]

### 02_googly__machinamachina — Googly — Contest winner / - / creator machinamachina — reverse-analysis review
- Coverage: **frames seen (QA2 canonical):** 36프레임 — 0.0–4.5s 0.5s 간격 10프레임 + 5.0s~duration-0.2 균등 26프레임(5.0s 중복 없음). [OBS] / **unseen intervals:** 위 36개 타임스탬프 사이 전 구간; 연속 재생·오디오 청취는 하지 않음. [OBS] / **audio: not listened (metrics only)** — 오디오 수치는 analysis JSON 기준. [OBS] / **transcript:** ASR은 analysis JSON `asr` 및 본문 참조(미측정이면 `model:null, segments:null`). [OBS]
- Lessons: > [QA2 정직성 주석] 비수상 대조군이 없으므로 아래 'award-level' 표현은 성공 요인·인과 단정이 아니라 관찰 문법 기록이다. [OBS]/[INF] | [OBS] 하나의 모티프(googly eyes)를 모든 오브젝트에 반복해 컨셉을 즉시 인지시킴. | [OBS] 45% static·25s hold와 ultra-short burst 대비로 리듬 파동 형성. | [OBS] warm 팔레트 유지 후 space에서 cool 반전 → 시각적 클라이맥스.
- Transferable rules (12):
  - 1. 오프닝 첫 컷은 캐릭터 눈 ECU로 1.5–3s 홀드하라. (O; [OBS] 0–3s)
  - 2. 타이틀은 3–5s에 배경 위 script로 얹어 톤을 먼저 선언하라. (O; [OBS] 3.5–5.0s)
  - 3. 주인공을 오브젝트로 확장하고 insert 비중을 60–70%까지 올려라. (P; [OBS] 72.4%)
  - 4. 오브젝트 CU는 eye-level·얕은 DOF·중앙 구도로 촬영하라. (O; [OBS] frames)
  - 5. long take(6–25s)는 감정 비트 2회 이내로 절제해 배치하라. (O; [OBS] max 25.75s)
  - 6. 30초 컷 밀도를 4→16→3→11처럼 파동 설계하라. (O; [OBS] rhythm)
  - 7. 빠른 구간은 0.3–0.8s ultra-short cut만으로 몰아라. (O; [OBS] 255–259s)
  - 8. act 전환에 2–3s black/dark beat를 넣어라. (P; [OBS] luma 0.5·8.9)
  - 9. golden-hour warm 팔레트 후 cool/dark 반전으로 클라이맥스하라. (O; [OBS] warm/luma)
  - 10. 피사체를 중앙에 두어 2.336:1 촬영분의 9:16 크롭을 확보하라. (I; [OBS] centered frames)
  - 11. 오프닝 -30dB → 클라이맥스 -14dB → 브릿지 -36dB → 피날레 -11dB 곡선을 설계하라. (O; [OBS] dB curve)
  - 12. 대사 없이도 76 onsets/min·156 BPM 음악 bed로 서사를 밀어라. (P; [OBS] audio metrics)

### 03_and-first-place-and-200-000-goes-to__shestak — And first place and $200,000 goes to… — Contest winner / - / creator shestak — reverse-analysis review
- Coverage: **frames seen (QA2 canonical):** 36프레임 — 0.0–4.5s 0.5s 간격 10프레임 + 5.0s~duration-0.2 균등 26프레임(5.0s 중복 없음). [OBS] / **unseen intervals:** 위 36개 타임스탬프 사이 전 구간; 연속 재생·오디오 청취는 하지 않음. [OBS] / **audio: not listened (metrics only)** — 오디오 수치는 analysis JSON 기준. [OBS] / **transcript:** ASR은 analysis JSON `asr` 및 본문 참조(미측정이면 `model:null, segments:null`). [OBS]
- Lessons: > [QA2 정직성 주석] 비수상 대조군이 없으므로 아래 'award-level' 표현은 성공 요인·인과 단정이 아니라 관찰 문법 기록이다. [OBS]/[INF] | 1. [OBS] 그린 고채도 쇼 ↔ 저채도 실내의 색온도·채도 이분법을 컷마다 교대. | 2. [OBS] ASL 3.13s지만 분포는 양극단(<1s 34% + >8s 10%) — 균일 템포가 아닌 호흡 설계. | 3. [OBS] 27s·15.7s 롱테이크와 0.33s insert 폭발의 대비가 리듬을 만든다.
- Transferable rules (12):
  - 1. 훅 5초 내 밝은 고채도 와이드 → 어두운 인물 → 고채도 CU의 3컷 대비를 배치하라. (O)
  - 2. 고채도 웜 ↔ 저채도 쿨의 2팔레트를 교대하고, 컷 시 채도·색온도를 함께 점프시켜라. (O)
  - 3. 컷 길이를 양극화하라: <1s 30%↑, >8s 10% 내외를 섞어라. (O)
  - 4. 30초 블록별 컷 밀도표를 고속↔저속 교대로 미리 설계하라. (O)
  - 5. 얼굴 CU와 NOFACE insert를 7:3으로 배분하고 insert마다 정보/농담 1개를 담아라. (O)
  - 6. WS는 오프닝·엔딩·로케이션 확립에만 5% 이하로 사용하라. (P)
  - 7. 기본 카메라는 고정/저속 드리프트, 고속 무브는 몽타주 전환에만 써라. (O)
  - 8. 10초+ 롱테이크에서는 motion ≤2.5로 낮추고 미세 표정·손 제스처로 연기하라. (P)
  - 9. 정적 구간은 loudness 저하, 몽타주 구간은 onset/loudness 상승으로 시청각 리듬을 동기화하라. (O)
  - 10. 대사가 부족하면 소품에 legible text를 넣어 서사를 대체하라. (P)
  - 11. 해소는 반대 톤의 자연광 와이드 1컷으로 배치하라. (P)
  - 12. 종료는 빠른 태그 컷 + 잔향 이미지로 닫아라. (I)

### 04_out-of-character__avaren — OUT OF CHARACTER — Audience Choice / - / creator avaren — reverse-analysis review
- Coverage: **frames seen (QA2 canonical):** 36프레임 — 0.0–4.5s 0.5s 간격 10프레임 + 5.0s~duration-0.2 균등 26프레임(5.0s 중복 없음). [OBS] / **unseen intervals:** 위 36개 타임스탬프 사이 전 구간; 연속 재생·오디오 청취는 하지 않음. [OBS] / **audio: not listened (metrics only)** — 오디오 수치는 analysis JSON 기준. [OBS] / **transcript:** ASR은 analysis JSON `asr` 및 본문 참조(미측정이면 `model:null, segments:null`). [OBS]
- Lessons: > [QA2 정직성 주석] 비수상 대조군이 없으므로 아래 'award-level' 표현은 성공 요인·인과 단정이 아니라 관찰 문법 기록이다. [OBS]/[INF] | [CRE] 수상급 차별점: ① 2.336:1 프레임을 7분 내내 유지하며 장르별 색·세트를 급변시켜도 통일감 유지, ② MCU+ 59.4%의 얼굴 연기 밀도, ③ static 33.6%·롱테이크 호흡과 0.3–1s 컷의 대비, ④ 실물 질감(진흙·물·분장·의상·세트)의 생산디자인, ⑤ 침묵 15.2%+다이내믹 27.8dB의 사운드 설계, ⑥ 손그림 타이틀과 고속 코다. | [INF] 일반 AI 숏폼 대비 장소·장르를 매 컷 새로 발명하기보다, 한 프레임의 물리적 디테일과 배우 중심 연출을 누적한 점이 차별적.
- Transferable rules (11):
  - 1. 첫 5초는 얼굴보다 지면·질감·실루엣으로 열고, 2초 안에 운동량을 넣어라. (P, [OBS])
  - 2. 감정·대사는 2.5~6초 고정/미세 이동, 액션·전환은 0.3~1.0초 컷으로 박아라. (P, [OBS])
  - 3. MCU+ 비중을 약 60%로 유지하고, 클로즈업마다 eyeline·손·고개 연기를 심어라. (P, [OBS])
  - 4. 장면마다 색온도·조명을 바꿔 장르를 표시하되 중간 노출·블랙 레벨은 통일하라. (P, [OBS])
  - 5. 세트·의상·소품·분장으로 장르를 한 프레임에서 읽히게 하라. (P, [OBS]/[INF])
  - 6. 와이드에서는 전경 차폐·좌우 2샷·원근을, 9:16에서는 전경/후경 수직 레이어를 써라. (P, [OBS]/[INF])
  - 7. 롱테이크 1~2회와 블랙/타이틀 홀드로 챕터를 만들고, 엔딩은 1초 이하 몽타주로 닫아라. (P, [OBS])
  - 8. 사운드는 25~30dB 다이내믹과 15% 내외 침묵을 허용하되 onset 40회/분 이상을 유지하라. (P, [OBS])
  - 9. 장편은 ASL 하나보다 p10/p90 분포로 리듬을 설계하라(ASL 3.4s, p10 .88/p90 6.25 참조). (P, [OBS])
  - 10. 동일 배우를 여러 장르·의상에 배치해 연기 범위를 쇼케이스하라. (P, [OBS]/[INF])
  - 11. 타이틀은 본문과 다른 손맛 그래픽으로 만들고, 자막 없는 프레임의 정보 전달력을 먼저 검증하라. (I, [OBS])

### 05_locker__reel-akz — Locker — Audience Choice / - / creator reel_akz — reverse-analysis review
- Coverage: **frames seen (QA2 canonical):** 36프레임 — 0.0–4.5s 0.5s 간격 10프레임 + 5.0s~duration-0.2 균등 26프레임(5.0s 중복 없음). [OBS] / **unseen intervals:** 위 36개 타임스탬프 사이 전 구간; 연속 재생·오디오 청취는 하지 않음. [OBS] / **audio: not listened (metrics only)** — 오디오 수치는 analysis JSON 기준. [OBS] / **transcript:** ASR은 analysis JSON `asr` 및 본문 참조(미측정이면 `model:null, segments:null`). [OBS]
- Lessons: > [QA2 정직성 주석] 비수상 대조군이 없으므로 아래 'award-level' 표현은 성공 요인·인과 단정이 아니라 관찰 문법 기록이다. [OBS]/[INF] | [OBS]/[INF] 수상급 요소: (1) 훅이 대사 없이 0.35–0.74s 사물 몽타주 9컷으로 렌더 퀄리티와 세계를 동시에 판다. (2) 7분 내내 공간별 색이 기능적으로 분리돼 있어 "장소 이동=감정 이동"이 즉시 읽힌다. (3) 15.08s·10.05s·9.49s 장기 홀드 4%(>8s)를 감정 정점에만 배치. (4) 훅 펀치(32.4 diff)와 후반 정적(41.6% static)의 대비. (5) 엔딩 30초 2컷 + -10dB 음악 스웰의 확실한 마무리. 평범한 AI 숏과의 차이는 "컷 수"가 아니라 카메라가 거의 안 움직이는 대신 미장센·DOF·조명·소품 텍스처가 프레임을 채우는 밀도다 [INF].
- Transferable rules (12):
  - 1. 훅 0–5초를 0.4–0.7s 인서트 6–9컷으로 만들고, 사물→공간→숫자(시간) 순으로 배열하라. (O, [OBS] cuts=9 @energy_5s[0])
  - 2. 첫 1초 안에 주인공 얼굴(MCU/CU)을 1컷 이상 넣어 정체성을 고정하라. (P, [OBS] @00:00.5)
  - 3. 1막 CU 60%↑ → 2막 MS/WS 확대 → 3막 CU 회귀의 3막 스케일 곡선을 쓰라. (P, [OBS] thirds cu-like 64/23.5/40.5%)
  - 4. 카메라는 정적으로 두고(static 40%+) 피사체·빛·포커스로 움직임을 만들어라. (O, [OBS] static 41.6%)
  - 5. 감정 전환·액션 비트에만 0.5–0.9s 고모션(휩/스냅) 펀치를 배치하라. (P, [OBS] 샷2 32.43, 샷54 25.64)
  - 6. 장소별 색을 하드 분리하고(제도=청록 저채도/온기=호박색), 전환 비트는 단색 네온 또는 백색 과노출 1컷으로 처리하라. (P, [OBS] @01:51.9 luma 174.5·sat 29.9)
  - 7. 장식 인서트(top-down 음식·소품 ECU)를 전체 샷의 15–20%로 유지하라. (P, [OBS] insert 16%)
  - 8. 얼굴 리액션 홀드를 1.5–3s로 주고, 총 샷의 50%↑를 2.5s 미만으로 유지하라. (P, [OBS] <2.5s 52%, median 2.23s)
  - 9. 클라이맥스/엔딩에만 8–15s 롱테이크를 1–2컷 배치하고, 그 앞뒤 컷 밀도를 낮춰라. (P, [OBS] 15.08s @119.21s, 마지막 30s 2컷)
  - 10. 페이드·디졸브는 luma를 단조 상승/하강시키는 연속 프레임으로 설계하라(컷으로 오인되지 않게). (I, [OBS] 0.44s×5 luma 21→85)
  - 11. 오프닝 5초는 사운드 이벤트를 고밀도로, 이후 대사 구간은 -25~-30dB대로 낮추고, 엔딩에서 -10dB대 스웰을 써라. (P, [OBS] -25.0 → -35 → -10.9dB)
  - 12. 자막은 하단 중앙 단일 스타일·배경 박스 없음·1–2줄로 통일하고, 대사가 없어도 시간/장소 정보를 화면 텍스트나 소품으로 대체하라. (P, [OBS] @06:16.2/@06:33.1/@07:09.9)

### 06_little-boy__tambv — Little Boy — World Concept / world_concept / creator tambv — reverse-analysis review
- Coverage: **frames seen (QA2 canonical):** 36프레임 — 0.0–4.5s 0.5s 간격 10프레임 + 5.0s~duration-0.2 균등 26프레임(5.0s 중복 없음). [OBS] / **unseen intervals:** 위 36개 타임스탬프 사이 전 구간; 연속 재생·오디오 청취는 하지 않음. [OBS] / **audio: not listened (metrics only)** — 오디오 수치는 analysis JSON 기준. [OBS] / **transcript:** ASR은 analysis JSON `asr` 및 본문 참조(미측정이면 `model:null, segments:null`). [OBS]
- Lessons: > [QA2 정직성 주석] 비수상 대조군이 없으므로 아래 'award-level' 표현은 성공 요인·인과 단정이 아니라 관찰 문법 기록이다. [OBS]/[INF] | 1. [OBS] 첫 27초를 단일 롱테이크로 버팀 — "1~3초 컷 나열"을 정면 거부. | 2. [OBS] 무얼굴 인서트 40.6% — 세계를 얼굴이 아닌 오브제/공간으로 증명. | 3. [OBS] luma 101→45→80 계단 + dark 34% — 조명만으로 구조 생성.
- Transferable rules (12):
  - 1. 첫 15초는 단일 앵글 롱테이크로 열고, 컷 대신 프레임 내 진입 사건 2비트를 배치하라. [OBS: 0–5s 동일 앵글, shot1 26.83s] (O)
  - 2. 첫 컷은 20초 이후로 미뤄라. [OBS metric: 26.83s까지 1 shot] (P)
  - 3. 앵글을 지면·허리 이하로 내리고 전경 하단에 오브제를 놓아 3단 depth를 만들어라. [OBS @0.00–5.00] (P)
  - 4. 얼굴 포함 숏을 50% 이하, 무얼굴/인서트를 40% 내외로 확보하라. [OBS 68/133 vs 54/133] (O)
  - 5. ASL 2~3초를 기본으로 하되 >8s 롱홀드 4%와 0.3–0.9s 버스트 클러스터를 대비시켜라. [OBS metric] (O)
  - 6. 카메라를 25% 이상 사실상 정지로 두고 모션 예산은 whip-pan 전환·임팩트 2~3비트에만 집중하라. [OBS static 25%, pan 20.88/3.77] (P)
  - 7. 막별 luma를 100→45→80처럼 계단식 설계하고 어두운 프레임을 30% 이상 유지하라. [OBS metric] (P)
  - 8. 키광을 창·문·손전등 실광에 모티베이션하고 역광 실루엣 숏을 반복 삽입하라. [OBS @106.03, 192.62, 207.06, 235.92] (P)
  - 9. 시대·장소를 아이코닉 소품 3종 이하로 즉시 고정하라. [OBS @62.73, 134.89, 250.35] (P)
  - 10. 설명 대사를 줄이고 커트어웨이 세트·공간·오브제 인서트로 세계관을 제시하라. [OBS @48.30] (P)
  - 11. 자막은 흰색 산세리프·하단 좌측·박스 없음·1행 완결 문장으로 통일하라. [OBS 6프레임] (P)
  - 12. 클라이맥스 후 클로즈 얼굴 위 타이틀 + 불티/블랙 엔드카드로 닫고, 그 전에 ASL을 3.97→2.09로 가속하라. [OBS metric, @351.38, @365.82] (P)

### 07_seventh__luchy1 — Seventh — World Concept / world_concept / creator luchy1 — reverse-analysis review
- Coverage: **frames seen (QA2 canonical):** 36프레임 — 0.0–4.5s 0.5s 간격 10프레임 + 5.0s~duration-0.2 균등 26프레임(5.0s 중복 없음). [OBS] / **unseen intervals:** 위 36개 타임스탬프 사이 전 구간; 연속 재생·오디오 청취는 하지 않음. [OBS] / **audio: not listened (metrics only)** — 오디오 수치는 analysis JSON 기준. [OBS] / **transcript:** ASR은 analysis JSON `asr` 및 본문 참조(미측정이면 `model:null, segments:null`). [OBS]
- Lessons: > [QA2 정직성 주석] 비수상 대조군이 없으므로 아래 'award-level' 표현은 성공 요인·인과 단정이 아니라 관찰 문법 기록이다. [OBS]/[INF] | [OBS] >8s 롱테이크 22.8%와 <2.5s 72.2%의 이중 리듬은 균일한 AI식 컷과 다름. [CRE] | [OBS] NOFACE 45.0%·WS/EIS 3.0%로 세계·스케일을 보강, 얼굴 CU/MCU 42.0%로 제한. [CRE] | [OBS] 13.08s 블랙 인용 카드(-52.2 dB) 뒤 -11 dB대 클라이맥스—과감한 완급. [CRE]
- Transferable rules (12):
  - 1. [CRE] 오프닝은 1샷 롱테이크로 작은 인물·광원·부정 공간을 먼저 보여줘라. (O / [OBS] 0–7.71s)
  - 2. [CRE] 롱테이크와 <2.5s 컷을 의도적으로 이분화하라. (O / [OBS] 22.8% vs 72.2%)
  - 3. [CRE] 인서트·환경 샷을 40% 이상 확보하라. (P / [OBS] NOFACE 45.0%)
  - 4. [CRE] 웜 실전광과 쿨 환경광을 대비하고 색 앵커를 반복하라. (P / [OBS] dark 33.5%, 붉은 스카프)
  - 5. [CRE] 감정 비트는 얼굴 CU 전에 매크로 인서트로 준비하라. (P / [OBS] 273.93s)
  - 6. [CRE] 대립은 프로필 2샷과 시선 교차로 고정하라. (P / [OBS] 68.28/147.38/210.65/226.47s)
  - 7. [CRE] 중반 화이트아웃 설경 뒤 후반 로우키로 복귀하라. (P / [OBS] luma 58.9→86.2→61.9)
  - 8. [CRE] 3막에 10초+ 텍스트 카드를 넣고 전후 음량을 대비하라. (P / [OBS] 13.08s, -52.2→-11 dB)
  - 9. [CRE] 클라이맥스는 0.3–0.9s 고모션 컷으로 압축하라. (P / [OBS] 384–399s)
  - 10. [CRE] 얼굴 없는 샷은 빛·안개·눈·소품으로 질감을 보완하라. (P / [INF] 45% NOFACE)
  - 11. [CRE] 조용한 베드와 30dB대 다이내믹으로 오디오를 설계하라. (P / [OBS] mean -30.7 dB, dynamic 32.6)
  - 12. [CRE] 대사 자막 대신 한 장의 인용 카드로 주제를 명시하라. (I / [OBS] ASR 없음, 368.85s)

### 08_deserta__andreatrias — DESERTA — World Concept / world_concept / creator andreatrias — reverse-analysis review
- Coverage: **frames seen (QA2 canonical):** 36프레임 — 0.0–4.5s 0.5s 간격 10프레임 + 5.0s~duration-0.2 균등 26프레임(5.0s 중복 없음). [OBS] / **unseen intervals:** 위 36개 타임스탬프 사이 전 구간; 연속 재생·오디오 청취는 하지 않음. [OBS] / **audio: not listened (metrics only)** — 오디오 수치는 analysis JSON 기준. [OBS] / **transcript:** ASR은 analysis JSON `asr` 및 본문 참조(미측정이면 `model:null, segments:null`). [OBS]
- Lessons: > [QA2 정직성 주석] 비수상 대조군이 없으므로 아래 'award-level' 표현은 성공 요인·인과 단정이 아니라 관찰 문법 기록이다. [OBS]/[INF] | [OBS] 1) 팔레트·소재·인물 코스튬이 전편 단일 시스템 — AI 특유의 질감 불일치가 관찰 프레임에서 보이지 않음. | [OBS] 2) 리듬 예산이 수치로 설계됨: 30% <1s + 5% ~4s + 24컷 피크 + 2컷 크레딧. | [OBS] 3) 노출/스케일 아크: luma 124→103, CU-like 44%→28%, motion 7.6→9.0.
- Transferable rules (11):
  - 1. 첫 5초를 단일 연속 샷으로 유지하며 공간·조명·타이틀을 한 번에 확립하고, 화이트아웃(0.5–0.9s)으로 종료하라. [OBS shot1 4.5s, shot2 luma 224.3] **O**
  - 2. 훅 ASL을 본편 ASL의 ±5% 이내로 맞춰라(1.74 vs 1.80). [OBS] **O**
  - 3. 무인물/인서트 컷 비중을 35–45%로 설계해 얼굴 클로즈업을 희소 자원으로 만들어라. [OBS 48/118=40.7%] **P**
  - 4. 3.5s 이상 롱테이크는 와이드·환경 컷에만 허용하고, 1.5s 이하 컷 사이에 끼워 대비시켜라. [OBS shot44 5.6s, p90 3.26] **P**
  - 5. 30초 블록 컷 수를 12–18로 유지하되 중반에 22–24컷 피크 1개를 배치하라. [OBS 24 cuts @120–150s] **P**
  - 6. 카메라 움직임은 60% 이상 정적으로 두고, 0.3s 내외 고diff 컷으로 임펄스를 만들어라. [OBS static 37%, diff p50 1.62, shot15 47.4] **P**
  - 7. 장 전환은 페이드 대신 풀화이트(0.5–0.9s) 또는 풀블랙(0.8s, 필요 시 5–6s) 카드로 절단하라. [OBS] **O**
  - 8. luma와 CU 비중을 서사 진행에 따라 단조 감소/증가시켜 3막 아크를 수치로 설계하라. [OBS 124→103, 43.6→27.5%] **P**
  - 9. 오디오는 정적 1% 이하, 온셋 90/min·tempo 130대의 연속 리듬을 유지하고 2s 이상 침묵은 엔드카드에만 쓰라. [OBS] **P**
  - 10. 타이틀·크레딧·자막을 하나의 그래픽 시스템(자간 넓은 대문자, 타일 그리드, 하단 소형 자막)으로 고정하라. [OBS] **P**
  - 11. 감정 클로징은 face_ratio 0.7 이상 ECU 3.5–4.5s 단 1컷으로 배치하라. [OBS shot107 4.23s, 0.80] **I**

### 09_10-000-hours__anime-revised — 10,000 hours — Art Direction / art_direction / creator anime-revised — reverse-analysis review
- Coverage: **frames seen (QA2 canonical):** 36프레임 — 0.0–4.5s 0.5s 간격 10프레임 + 5.0s~duration-0.2 균등 26프레임(5.0s 중복 없음). [OBS] / **unseen intervals:** 위 36개 타임스탬프 사이 전 구간; 연속 재생·오디오 청취는 하지 않음. [OBS] / **audio: not listened (metrics only)** — 오디오 수치는 analysis JSON 기준. [OBS] / **transcript:** ASR은 analysis JSON `asr` 및 본문 참조(미측정이면 `model:null, segments:null`). [OBS]
- Lessons: > [QA2 정직성 주석] 비수상 대조군이 없으므로 아래 'award-level' 표현은 성공 요인·인과 단정이 아니라 관찰 문법 기록이다. [OBS]/[INF] | [OBS] 캐릭터 일관성: 동일 소년·고양이 마스코트가 36프레임 전반에 걸쳐 의상·헤어·체형 변형 없이 유지(@00:03.0s → @07:12.6s 구간 전반). | [OBS] 공간/소품 반복과 조명 변주로 "같은 세계" 인식(@01:47.6s 방 → @04:55.8s 붉은 문 → @06:21.3s 계단). | [OBS] 컷당 정보량을 낮춤: MCU+2-shot 대화, insert로 감정 이완, CU는 스페어링(cu_like 7.6%).
- Transferable rules (12):
  - 1. 훅 첫 4–5초를 "임팩트 ECU → 정지 인서트" 2샷 대비로 설계하라. [OBS shot1 motion 12.36 ↔ shot2 0.78] — O
  - 2. 샷 사이즈를 MCU 30% / insert 23% / MS 23% / WS 15% / CU 8%로 배분하고 CU는 결정적 순간에만 써라. [OBS size_mix] — O
  - 3. 전체 러닝타임의 약 50%를 정지에 가깝게 두고, 무빙은 클라이맥스 5~10%에 집중시켜라. [OBS static 49.5%, high_motion 5.9%] — O
  - 4. 씬당 동기 광원을 하나만 정하고(모니터·전구·네온·문틈) 그 색으로 공간을 지배시켜라. [OBS 팔레트 시프트] — P
  - 5. 로케이션 3–4개와 캐릭터 2종을 고정 자산으로 재사용하고 조명·시간대만 바꿔라. [OBS 반복 모티프] — P
  - 6. 대화는 2-shot과 좌우 분할로 처리하고, 마스코트/조연은 고정 제스처 1개로 정체성을 부여하라. [OBS 검지 포즈 3회 반복] — P
  - 7. 중반 20–30% 구간을 장테이크(8–16s)와 저레벨 사운드로 비워라. [OBS 120–150s 4컷, shot43 16.43s, 210–300s -36~-42dB] — P
  - 8. 엔딩 마지막 8–10초는 0.3–0.9s 플래시 몽타주 + 급격한 사운드 상승 후 암전으로 닫아라. [OBS shot126–132, diff 17.28, db -11.6] — P
  - 9. 자막은 하단 1행·단문·구어체로, 대사가 없는 컷을 전체의 3분의 1 이상 남겨라. [OBS 자막 부재 프레임 다수] — I
  - 10. 3막 웜 시프트(중립/쿨 → 웜)로 감정 해소를 색으로 신호하라. [OBS warm -0.031 → +0.030] — I
  - 11. 전신 액션은 챕터당 1–2컷으로 제한하고 나머지는 시선·손·소품의 마이크로 연기로 처리하라. [OBS] — I
  - 12. 씬 경계마다 암전·저정보 프레임을 1컷 삽입해 챕터를 구분하라. [OBS luma 5.8 프레임, 종반 8.27s 저조도 WS] — I

### 10_you-re-here-i-m-not__davidacfilm — You're Here - I'm Not — Art Direction / art_direction / creator davidacfilm — reverse-analysis review
- Coverage: **frames seen (QA2 canonical):** 36프레임 — 0.0–4.5s 0.5s 간격 10프레임 + 5.0s~duration-0.2 균등 26프레임(5.0s 중복 없음). [OBS] / **unseen intervals:** 위 36개 타임스탬프 사이 전 구간; 연속 재생·오디오 청취는 하지 않음. [OBS] / **audio: not listened (metrics only)** — 오디오 수치는 analysis JSON 기준. [OBS] / **transcript:** ASR은 analysis JSON `asr` 및 본문 참조(미측정이면 `model:null, segments:null`). [OBS]
- Lessons: > [QA2 정직성 주석] 비수상 대조군이 없으므로 아래 'award-level' 표현은 성공 요인·인과 단정이 아니라 관찰 문법 기록이다. [OBS]/[INF] | [OBS] 인서트 33.5% + 로봇 눈 CU로 얼굴 의존 최소화 → [INF] 캐릭터 일관성 리스크를 미학으로 전환. | [OBS] 3막 색 온도 아크(108/+0.138 → 69.6/+0.007 → 87.4/+0.141) → [CRE] 조명 설계가 서사를 대신함. | [OBS] 정지 카메라(static 23%) + 1s 미만 컷 모션 스파이크 → [INF] "느린 카메라, 빠른 컷" 리듬.
- Transferable rules (12):
  - 1. 훅 첫 5초에 공간 insert 2컷 + 텍스트 insert 1컷을 배치하라. (confidence O · [OBS] shot1–3 NOFACE/insert @00:00–00:05s)
  - 2. 오브젝트 인서트를 전체 샷의 25–35%로 확보하라. (O · [OBS] 60/179=33.5%)
  - 3. 3막 색 온도를 warm→cool→warm으로 분절하고 t2 luma를 20–30% 낮춰라. (O · [OBS] 108.0/69.6/87.4, warm +0.138/+0.007/+0.141)
  - 4. 매 샷에 동기광원 1개(램프·창·노을)를 화면 안에 보이게 두라. (P · [INF] @00:02.0s, @02:37.59s, @02:03.68s)
  - 5. 카메라는 정지(pan<0.5)로 두고 1s 미만 컷에만 모션을 몰아주라. (P · [OBS] static 23%, @00:35.12s motion 17.63)
  - 6. 감정 비트를 비인간 캐릭터의 눈 ECU 1컷으로 대체하라. (P · [OBS] @06:34.95s)
  - 7. 액트 전환에 10–13s 어두운 와이드 홀드 1컷을 넣어라. (P · [OBS] 12.67s @04:27.21s, 12.21s @06:37.29s)
  - 8. 편집 곡선은 도입 18컷/30s → 중반 8–13 → 클라이맥스 15–17컷으로 설계하라. (P · [OBS] pace_cuts_per_30s)
  - 9. 마지막 5초에 7–8컷·diff 18↑·음량 급상승을 응집하고 마지막 1초는 −50dB로 끊어라. (P · [OBS] energy@425, 마지막 샷 −50.2dB)
  - 10. 프레임 자막을 기본 배제하고 2.39:1 스코프 구도를 채택하라(세로 시리즈는 별도 검증). (P · [OBS] 자막 미관찰, 1280×548)
  - 11. 무음 비중 15–20%를 유지하되 loudness 곡선에 최소 1회 −50dB 침강 구간을 만들어라. (P · [OBS] silence 18.1%, @02:20–02:40s −51dB)
  - 12. 장면마다 재사용 모티프 소품(사진·화분·가방)을 1개씩 심어라. (P · [OBS] @05:44.09s, @03:11.50s, @02:20.63s)

### 11_cardboard-kingdom__swannyoann — Cardboard Kingdom — Art Direction / art_direction / creator swannyoann — reverse-analysis review
- Coverage: **frames seen (QA2 canonical):** 36프레임 — 0.0–4.5s 0.5s 간격 10프레임 + 5.0s~duration-0.2 균등 26프레임(5.0s 중복 없음). [OBS] / **unseen intervals:** 위 36개 타임스탬프 사이 전 구간; 연속 재생·오디오 청취는 하지 않음. [OBS] / **audio: not listened (metrics only)** — 오디오 수치는 analysis JSON 기준. [OBS] / **transcript:** ASR은 analysis JSON `asr` 및 본문 참조(미측정이면 `model:null, segments:null`). [OBS]
- Lessons: > [QA2 정직성 주석] 비수상 대조군이 없으므로 아래 'award-level' 표현은 성공 요인·인과 단정이 아니라 관찰 문법 기록이다. [OBS]/[INF] | **물성의 증거 샷**: 가면 엣지·판지 그림·검·페인팅을 반복 삽입 [OBS] → 매끈한 AI 렌더를 공예 흔적으로 반박. | **장면별 조명 팔레트 전환**(warmth −0.27~+0.45) [OBS] — 로케이션·시간대 인지 조명. | **이봉형 리듬**(0.3–0.8s + 6–18s 홀드)과 **17.88s 롱홀드 클라이맥스** [OBS] — 빠름만이 아니라 정지에 시간을 지불.
- Transferable rules (12):
  - 1. 오프닝 5초는 저조도 고정 롱테이크 1컷, 4.9초에 밝은 소품 인서트(0.8–1.0s)로 톤 반전하라. (O / [OBS] 4.96s luma 32.9→123.2)
  - 2. 컷 리듬을 균일화하지 말고 30초 창 컷 수를 6~28 범위의 파도로 설계하라. (P / [OBS] pace array)
  - 3. 0.3–0.8s 서브컷과 4–7s 홀드를 번갈아 배치해 이봉형 분포를 만들어라. (O / [OBS] <1s 21.5%, p90 5.28)
  - 4. 얼굴 CU 전에 손·가면·판지 등 제작 소품 인서트를 최소 1컷 끼워라. (O / [OBS] 037.75, 135.98, 250.59)
  - 5. 씬마다 모티베이티드 광원을 명시하라(블루아워 가로등/노을 백라이트/텅스텐+실용등). (O / [OBS] 185.10, 103.24, 234.22)
  - 6. 역광·헤이즈·모션블러로 공기 밀도와 스케일을 만들어라. (I / [OBS] 086.86, 348.83)
  - 7. 재질 프롬프트에 "페인트 번짐·골판지 결·손글씨·테이프 자국"을 반드시 넣어라. (P / [OBS] 037.75, 266.97, 365.20)
  - 8. 전환(가면 착용·탈착)을 10초+ 단일 동작 롱홀드로 찍어라. (O / [OBS] 17.88s shot 95)
  - 9. 로우앵글·탑다운·상향의 극단 시점을 에너지 피크에 배치하라. (P / [OBS] 070.49, 201.47, 381.58)
  - 10. 클라이맥스 뒤 1.5–2초 암전(또는 무음 비트)을 넣고 로고 카드로 닫아라. (O / [OBS] 354.00s luma 0.6 db −76.8, 393.88s)
  - 11. 엔딩 마지막 3초는 0.25–0.4초 컷 6~8개로 가속하라. (O / [OBS] 410.33–412.67 8컷)
  - 12. 라우드니스 곡선에 중반 −35dB 이하 밸리 1회, 최종 10초 −11dB 피크를 배치하라. (P / [OBS] loudness curve)

### 12_are-you-okay-sweetheart__issproduction — Are You Okay, Sweetheart? — Storytelling / storytelling / creator issproduction — reverse-analysis review
- Coverage: **frames seen (QA2 canonical):** 36프레임 — 0.0–4.5s 0.5s 간격 10프레임 + 5.0s~duration-0.2 균등 26프레임(5.0s 중복 없음). [OBS] / **unseen intervals:** 위 36개 타임스탬프 사이 전 구간; 연속 재생·오디오 청취는 하지 않음. [OBS] / **audio: not listened (metrics only)** — 오디오 수치는 analysis JSON 기준. [OBS] / **transcript:** ASR은 analysis JSON `asr` 및 본문 참조(미측정이면 `model:null, segments:null`). [OBS]
- Lessons: > [QA2 정직성 주석] 비수상 대조군이 없으므로 아래 'award-level' 표현은 성공 요인·인과 단정이 아니라 관찰 문법 기록이다. [OBS]/[INF] | 1. [OBS] 얼굴 CU 23샷 + insert 28% 혼합 → 세로 숏폼 밀도를 16:9에서 재현. [INF] 원경 위주 AI 숏과 대조. | 2. [OBS] 7.71s 고정 오프닝 CU, 첫 30초 5컷. [INF] 컷으로 시작하지 않는 자신감. | 3. [OBS] 다크 19%, luma<2 9구간이 챕터 경계. [INF] 암전을 편집 펀치로 사용.
- Transferable rules (12):
  - 1. 오프닝은 컷이 아니라 5–8초 고정 CU의 3비트 표정 변화로 시작하라. — P [OBS: 샷1 7.71s·motion 1.33, 첫 15s ASL 5.96s]
  - 2. 얼굴 CU/ECU를 전체 샷의 25–30%로 유지하라. — P [OBS: ECU/CU 28/100, face_ratio≥0.2 23샷]
  - 3. 무얼굴 insert·공간 샷을 25% 이상 확보해 리듬을 끊어라. — P [OBS: insert 28]
  - 4. 지배색 1개(문·벽)를 배경 실루엣으로 반복하라. — P [OBS: 빨간 칸막이 5개 표본, sat 118.7]
  - 5. luma<2 암전(0.5–1.5s)을 챕터 전환으로 4–9회 배치하라. — P [OBS: 9샷, dark 19%]
  - 6. 전반 고정(pan≤0.3, static 33%), 후반에만 휩·핸드헬드를 쓰라. — P [OBS: motion 6.18→13.0, 샷26 pan 2.93]
  - 7. 장르 전환은 컷이 아니라 노출·채도로 표시하라. — P [OBS: 클럽 luma 29–33/sat 148–172 vs 거리 luma 96–118/sat 58–103]
  - 8. 사운드 클라이맥스는 최후 20초에 12–15 dB 상승으로 몰아넣어라. — P [OBS: 평균 −25.4 vs 엔딩 −9~−11 dB]
  - 9. 컷 밀도를 비단조로 설계하라(저속→피크→저점→폭발). — O [OBS: 30초당 5,10,9,9,9,11,7,5,8,7,11,9]
  - 10. 자막 없이 이해시키려면 소품 반전 1개와 의상 대비를 고정하라. — P [OBS: 장총 형상 소품, 분홍 가디건 vs 은색 탑]
  - 11. 엔딩은 0.25–0.9s 샷 폭주 + 1회의 긴 다크 와이드로 호흡을 끊어라. — P [OBS: 샷85–100 16샷/16.44s, 샷92 8.17s]
  - 12. 5분 이상 롱폼은 세트 1개·공간 4개 이하로 제한하라. — I [INF: 화장실/클럽/거리/전장, 342.77s]

### 13_not-a-christmas-movie__mjay-ia — Not a Christmas Movie — Storytelling / storytelling / creator mjay_ia — reverse-analysis review
- Coverage: **frames seen (QA2 canonical):** 36프레임 — 0.0–4.5s 0.5s 간격 10프레임 + 5.0s~duration-0.2 균등 26프레임(5.0s 중복 없음). [OBS] / **unseen intervals:** 위 36개 타임스탬프 사이 전 구간; 연속 재생·오디오 청취는 하지 않음. [OBS] / **audio: not listened (metrics only)** — 오디오 수치는 analysis JSON 기준. [OBS] / **transcript:** ASR은 analysis JSON `asr` 및 본문 참조(미측정이면 `model:null, segments:null`). [OBS]
- Lessons: > [QA2 정직성 주석] 비수상 대조군이 없으므로 아래 'award-level' 표현은 성공 요인·인과 단정이 아니라 관찰 문법 기록이다. [OBS]/[INF] | 1. 카메라 절제: static 13%, pan 대부분 <0.7 — AI 쇼츠식 상시 push/zoom과 대조 [OBS]/[INF]. | 2. 템포 분산 설계: 28.6s·29.0s 홀드와 0.25s 컷의 공존(p10 0.46/p90 5.15) [OBS]. | 3. 수치로 설계된 3막: 42샷/luma 81.5 → ASL 5.52/CU 65% → ASL 2.05/motion 10.31 [OBS].
- Transferable rules (12):
  - 1. 첫 8–15s는 "정보 결핍 + 시선"으로 설계하라: 주인공 뒷모습·역광 실루엣 + 밝은 배경 2면 구도로 질문을 만들고 첫 컷을 늦춰라. — P [OBS 0–5s, 샷1 28.58s]
  - 2. 샷 길이 분산을 벌려라: 최소 1개의 >8s 홀드와 25–30%의 <1s 컷을 같은 에피소드에 배치. — P [OBS]
  - 3. 3분할 아크를 배분하라: 1/3 밝고 빠른 설정, 2/3 느린 CU 클러스터(ASL 2배), 3/3 어둡고 빠른 해결. — P [OBS thirds]
  - 4. 전체 샷의 25–30%를 "얼굴 없는 인서트"(손·소품·공간·오버헤드)로 채워라. — P [OBS 31%]
  - 5. 조명은 화면 속 실광원으로 동기 부여하고, bright 0%·dark 10–15%를 유지해라. — P [OBS]
  - 6. 카메라 무빙을 기본값으로 두지 마라: 대부분 pan <0.7, 움직임은 블로킹·군중으로. — P [OBS]
  - 7. 와이드·원샷 식별용 단일 시그니처 코스튬을 반복하라. — I [OBS]
  - 8. 장소를 소품 5–8개로 즉시 식별 가능하게 하라. — P [OBS]
  - 9. 내레이션성 자막은 1줄·하단 중앙으로 통일하고 대사 샷에만 띄워라. — I [OBS]
  - 10. 지속 음악 + 대사 결합을 쓰되, 타이틀·전환에서 20dB 이상 낙차 후 최대 음량 피날레를 설계하라. — P [OBS −37→−11dB]
  - 11. 타이틀·검정 홀드는 길게(8–10s) 두고, 그 뒤 음량을 최대로 되돌려라. — P [OBS 샷91 10s]
  - 12. 크레딧 직전 0.25–1.0s 몽타주 8샷 내외로 리듬을 닫아라. — P [OBS 샷102–109]

### 14_the-shoulder-s-story__transformingapple-pure — The Shoulder's Story — Storytelling / storytelling / creator transformingapple_pure — reverse-analysis review
- Coverage: **frames seen (QA2 canonical):** 36프레임 — 0.0–4.5s 0.5s 간격 10프레임 + 5.0s~duration-0.2 균등 26프레임(5.0s 중복 없음). [OBS] / **unseen intervals:** 위 36개 타임스탬프 사이 전 구간; 연속 재생·오디오 청취는 하지 않음. [OBS] / **audio: not listened (metrics only)** — 오디오 수치는 analysis JSON 기준. [OBS] / **transcript:** ASR은 analysis JSON `asr` 및 본문 참조(미측정이면 `model:null, segments:null`). [OBS]
- Lessons: > [QA2 정직성 주석] 비수상 대조군이 없으므로 아래 'award-level' 표현은 성공 요인·인과 단정이 아니라 관찰 문법 기록이다. [OBS]/[INF] | 1. CU 0%에서 감정 성립: 2.39:1 MCU + 얕은 심도 + 신체 접촉으로 클로즈업을 대체 [OBS face_ratio ≤0.0985] | 2. 전 샷에 반복 술어(어깨/손)를 부여해 대사 없이 응집 [OBS 7개 프레임] | 3. 이분 리듬 구조(본체 ASL 5.39s → 종반 0.46s×9) [OBS]
- Transferable rules (12):
  - 1. 첫 샷은 단일 구도로 5–7초 유지하고 창측 역광·얕은 심도·근접 신체 접촉을 넣어라. — O, [OBS shot 1 6.83s, luma 136.7]
  - 2. 모든 샷에 반복 신체 모티프(어깨/손)를 최소 1개 배치하라. — O, [OBS @020.86, @028.78, @076.35, @139.77]
  - 3. 클로즈업이 불필요하면 MCU로 대체하고 얼굴 면적을 10% 이하로 두라. — P, [OBS face_ratio max 0.0985, cu_like 0%]
  - 4. 카메라는 고정하고, 무브는 고운동 샷(4% 이하)에만 허용하라. — O, [OBS static 38.5%, high_motion 4%]
  - 5. 샷 대비를 감정 상태에 따라 22–75 범위로 변조하라. — P, [OBS 22.6 vs 74.7]
  - 6. 3막에서 웜톤을 +0.07 올리고 마지막 4초에 0.25–0.5s 몽타주 9컷을 배치하라. — O, [OBS warm +0.075, shots 38–46]
  - 7. 오디오를 -40dB로 시작해 30초 내 -25dB, 종반 -10dB로 올려라. — O, [OBS loudness curve, per-shot dB]
  - 8. 엔딩 8초 블랙 카드에 저자성 문구를 넣어라. — O, [OBS @187.34 luma 1.4]
  - 9. 한·영 2행 자막을 하단 중앙 소형으로 통일하라. — O, [OBS @076.35 등]
  - 10. 리듬 지표 보고 시 종반 몽타주를 분리해 ASL을 재계산하라. — O, [OBS 46샷 중 9샷이 4.11s]
  - 11. 무음은 5–7% 이하로 유지하되 카드 구간에 의도적 정적을 배치하라. — P, [OBS 5.7%, shot 36 -43.1dB]
  - 12. 2.39:1 OTS 구도를 9:16에 그대로 복사하지 말고 전경 어깨를 수직 프레임에 재배치하라. — I, [INF]

### 15_who-am-i__h8888m — WHO AM I? — Wild Card / wild_card / creator h8888m — reverse-analysis review
- Coverage: **frames seen (QA2 canonical):** 36프레임 — 0.0–4.5s 0.5s 간격 10프레임 + 5.0s~duration-0.2 균등 26프레임(5.0s 중복 없음). [OBS] / **unseen intervals:** 위 36개 타임스탬프 사이 전 구간; 연속 재생·오디오 청취는 하지 않음. [OBS] / **audio: not listened (metrics only)** — 오디오 수치는 analysis JSON 기준. [OBS] / **transcript:** ASR은 analysis JSON `asr` 및 본문 참조(미측정이면 `model:null, segments:null`). [OBS]
- Lessons: > [QA2 정직성 주석] 비수상 대조군이 없으므로 아래 'award-level' 표현은 성공 요인·인과 단정이 아니라 관찰 문법 기록이다. [OBS]/[INF] | [OBS] 한 문장으로 설명되는 기이한 캐릭터(연기 머리+노란 블레이저)를 99샷 내내 유지 → AI 연속성을 실루엣·의상·색으로 고정. [CRE] | [OBS] 목재 오피스·녹색 의자 세트 재사용으로 100초 이상 대화 커버. | [OBS] 장르 혼합(상담 스케치+디스코 뮤지컬+영화사 트레일러 엔딩)과 타이틀 카드 챕터 표기.
- Transferable rules (12):
  - 1. 오프닝 5초는 역광 실루엣 1개+질문형 자막 1줄로 시작하라. (O, [OBS] 0–5s)
  - 2. 캐릭터의 비정상 요소 하나를 색·실루엣으로 전 샷에 고정하라. (O, [OBS] 21.43·152.90·300.80)
  - 3. 특수 얼굴 캐릭터는 "얼굴 검출 실패 컷"을 따로 집계해 CU 비중을 보정하라. (P, [INF])
  - 4. 대화 씬은 카메라를 고정하고 블로킹으로 프레이밍을 바꿔라. (P, [OBS] 103.6→120.0)
  - 5. 30초당 컷 수를 2~3컷(느린 막)과 15~17컷(몽타주)으로 의도적으로 진동시켜라. (O, [OBS] pace array)
  - 6. 0.25–0.6s 초단샷과 휩 팬은 뮤지컬/몽타주 피크에만 몰아라. (O, [OBS] 205–208, 403–416)
  - 7. 막 전환은 2–4초 검정 홀드로 끊어라. (P, [OBS] 38.92, 212.0)
  - 8. 세트는 1~2개로 재사용하고 소품·의상·조명으로 장르를 바꿔라. (O, [OBS] 54.30 vs 185.77)
  - 9. 대사 bed는 -30dB 이하로 낮추고 피날레는 -10dB까지 올려 35dB 다이내믹을 써라. (P, [OBS])
  - 10. 자막은 하단 중앙 단일 색/서체, 타이틀 카드만 다른 서체로 구분하라. (O, [OBS])
  - 11. 얼굴 대신 소품 인서트(캔 202.20, 클립보드 366.53)로 정보를 전달하라. (P)
  - 12. 엔딩 30초는 17컷+타이틀 카드로 예고편처럼 압축하라. (P, [OBS]).

### 16_hit-by-history__sergeysoboleff — Hit by history — Wild Card / wild_card / creator sergeysoboleff — reverse-analysis review
- Coverage: **frames seen (QA2 canonical):** 36프레임 — 0.0–4.5s 0.5s 간격 10프레임 + 5.0s~duration-0.2 균등 26프레임(5.0s 중복 없음). [OBS] / **unseen intervals:** 위 36개 타임스탬프 사이 전 구간; 연속 재생·오디오 청취는 하지 않음. [OBS] / **audio: not listened (metrics only)** — 오디오 수치는 analysis JSON 기준. [OBS] / **transcript:** ASR은 analysis JSON `asr` 및 본문 참조(미측정이면 `model:null, segments:null`). [OBS]
- Lessons: > [QA2 정직성 주석] 비수상 대조군이 없으므로 아래 'award-level' 표현은 성공 요인·인과 단정이 아니라 관찰 문법 기록이다. [OBS]/[INF] | 1. 오프닝 9초 단일 2-shot으로 인물·코미디·상황을 먼저 심음(첫 15초 ASL 7.22s) — 평범한 AI 단편의 "스펙터클 오프닝 몽타주"와 정반대. [OBS+INF] | 2. 시간대별 색 팔레트를 3개 구역으로 명확히 분리(웜 -0.13 → +0.20, sat 55 ↔ 185) — 세계 전환이 컷만이 아니라 색으로 읽힘. [OBS] | 3. 비인물 인서트 23.8%(38샷)로 소재·의상·무기·조명 디테일을 채워 "제작비"를 시각적으로 증명. [OBS+CRE]
- Transferable rules (12):
  - 1. 오프닝 첫 샷은 2.5초 안에 자르지 말고 최소 6–9초 단일 2-shot으로 인물 관계를 먼저 제시하라. [OBS] (O)
  - 2. 세계/시간대 전환은 컷과 함께 팔레트(warmth·sat·luma)를 최소 0.15·30pt 단위로 점프시켜 표식화하라. [OBS] (O)
  - 3. 전체 샷의 20–25%는 얼굴 없는 인서트(소품·무기·의상·조명)로 확보하라. [OBS] (O)
  - 4. ASL은 평저 2.5–2.8s에 두되 액트 전환마다 8–12s 롱테이크를 1–2개 끼워 브레이크를 만들라. [OBS] (P)
  - 5. 클라이맥스는 15–20초 창에서 ASL 1.0–1.3s, 0.4–0.6s 플래시 컷을 섞어 밀도로 표현하라. [OBS] (P)
  - 6. WS는 10% 이하로 아끼고 규모 선언이 필요한 액트 턴에만 쓰라. [OBS] (P)
  - 7. 사일런스를 5% 이하로 두고 연속 사운드 베드 위에 온셋 40/min 이상의 리듬을 얹어라. [OBS] (P)
  - 8. 피날레는 라우드니스 램프(-14→-9dB) 후 최종 샷 -40dB 이하로 하드 드롭시켜라. [OBS] (P)
  - 9. CU 연기는 렌즈 직시·입 벌림·과장 몸동작으로 실루엣을 명확히 하라. [OBS] (O)
  - 10. 전경 어깨/후경 인물 레이어로 대화 샷에 깊이를 만들라. [OBS] (P)
  - 11. 미드샷 의존을 줄이고 CU/ECU와 인서트 사이를 오가라(MCU 비중 25% 이하). [OBS] (P)
  - 12. 폭력·고어는 클로즈업 순간에만 짧게 쓰고 과도한 지속 노출을 피하라. [INF] (I)

### 17_hands-are-funny-little-things__lindohabie — Hands Are Funny Little Things — Wild Card / wild_card / creator lindohabie — reverse-analysis review
- Coverage: **frames seen (QA2 canonical):** 36프레임 — 0.0–4.5s 0.5s 간격 10프레임 + 5.0s~duration-0.2 균등 26프레임(5.0s 중복 없음). [OBS] / **unseen intervals:** 위 36개 타임스탬프 사이 전 구간; 연속 재생·오디오 청취는 하지 않음. [OBS] / **audio: not listened (metrics only)** — 오디오 수치는 analysis JSON 기준. [OBS] / **transcript:** ASR은 analysis JSON `asr` 및 본문 참조(미측정이면 `model:null, segments:null`). [OBS]
- Lessons: > [QA2 정직성 주석] 비수상 대조군이 없으므로 아래 'award-level' 표현은 성공 요인·인과 단정이 아니라 관찰 문법 기록이다. [OBS]/[INF] | 단일 광원 오브젝트로 열고 8.5s 버팀 → '만들어진 장면'이 아닌 '벌어지는 사건'으로 체감. [OBS]/[INF] | 14–19s 태블로 5개 이상(16.46/17.12/18.83/14.54/14.29s) 보유 → AI 숏의 반복감을 깨는 스케일 변화. [OBS] | 얼굴 CU 43% : 비인물 삽입 45% 균형 → 대사 없이도 감정선 유지. [OBS]
- Transferable rules (12):
  - 1. 훅은 8.5s 이내 무대사 단일 인서트로 열고 암부 첫 프레임에서 프랙티컬을 점화하라. (O, [OBS] 샷1 luma 38.0)
  - 2. 키라이트를 화면 내 광원(램프·스크린·불)으로 동기화하고 필 라이트를 금지하라. (P, bright 0%)
  - 3. 3막 컷 밀도를 41/19/56샷(ASL 3.52/8.05/2.41)으로 중반 이완·후반 가속 설계하라. (P)
  - 4. 15–19s 컷 없는 태블로를 장당 1회 이상 배치하고 그 안에서만 느린 카메라 이동을 허용하라. (P)
  - 5. 40–50s마다 0.3–1.0s·고모션(9–46) 버스트 5–8샷을 꽂아 리듬 피크를 만들라. (P, 138–144s)
  - 6. 삽입 컷을 전체의 40% 이상 유지하고 인물 CU와 교차 배치하라. (P, 52/116)
  - 7. 발광 스크린 앞에 전경 실루엣을 두어 액자 속 액자 대칭을 쓰라. (P, 73.3s)
  - 8. 3막에서 색온도를 한 번 뒤집어 시간 경과를 표시하라. (P, sat 43.8@381s)
  - 9. 자막은 하단 중앙 1–2행·저대비 흰색으로 하단 10% 이내에만 두라. (O)
  - 10. −40dB대 침묵 1회와 −8dB 피날레를 사운드 설계에 명시하라. (P)
  - 11. 반전 전 오프닝 소품을 최소 1회 재등장시켜 회수하라(329.6s). (I)
  - 12. 세로 9:16은 광원 중심 수직 구도로 재블로킹하고 와이드 전용 2열 구도는 버려라. (I)

### 18_hold-your-horses__myrzakhan — Hold Your Horses — Character Performance / character_performance / creator myrzakhan — reverse-analysis review
- Coverage: **frames seen (QA2 canonical):** 36프레임 — 0.0–4.5s 0.5s 간격 10프레임 + 5.0s~duration-0.2 균등 26프레임(5.0s 중복 없음). [OBS] / **unseen intervals:** 위 36개 타임스탬프 사이 전 구간; 연속 재생·오디오 청취는 하지 않음. [OBS] / **audio: not listened (metrics only)** — 오디오 수치는 analysis JSON 기준. [OBS] / **transcript:** ASR은 analysis JSON `asr` 및 본문 참조(미측정이면 `model:null, segments:null`). [OBS]
- Lessons: > [QA2 정직성 주석] 비수상 대조군이 없으므로 아래 'award-level' 표현은 성공 요인·인과 단정이 아니라 관찰 문법 기록이다. [OBS]/[INF] | 1. [OBS] 정지 프레임 28.7% + 3–4s 록오프 홀드 4회 ⇒ 카메라를 흘리지 않고 개그를 붙잡음(일반 AI 숏은 매 컷 드리프트). | 2. [OBS] 건초 소파 마스터 세트 재등장(002.0/079.2/227.7) + 동일 의상 ⇒ 지속성을 복귀 에셋으로 확보. | 3. [OBS] 인서트 35% / WS 2.5% ⇒ 스케일을 라이브액션 커버리지처럼 설계.
- Transferable rules (12):
  - 1. 1.2s 미만 촉각 인서트 3컷 후 3s 이상 읽히는 태블로 1컷을 홀드하라. — O [OBS shots 1–4: 0.5/0.71/0.5/3.29s]
  - 2. 2.5s 이상 코미디·감정 비트는 카메라를 록하라. — P [OBS static 28.7%; pan ≥1.0은 5/119컷]
  - 3. act마다 luma 또는 sat 이탈 1개, 베이스는 warm +0.10 유지하라. — P [OBS thirds +0.117/+0.129/+0.093; s59 sat 189.2; s105 luma 190.1]
  - 4. 마스터 세트 1개와 리드별 의상 토큰 1개를 재사용하라. — P [OBS 소파 세트 002.0/079.2/227.7]
  - 5. 스케일을 insert 35%→CU 27%→MCU 18%→MS 17%→WS 2.5%로 섞고 CU는 1/3 이하로 묶어라. — P [OBS size_mix]
  - 6. 투샷은 active 1/reactive 1로 세우고 씬당 1회 전경 블러로 프레임을 깨라. — P [OBS 002.0/047.4/185.3]
  - 7. 개그 뒤 3–4s 준무음 리액션을 씬 평균보다 10–20dB 낮게 배치하라. — P [OBS s27 −51.9 vs s28 −36.8]
  - 8. 마지막 act는 컷 추가가 아니라 샷 길이 2배로 전환하라. — P [OBS 1.81s→4.17s]
  - 9. 엔딩은 타이틀 → 소형 텍스트 카드 → 브랜드 카드 → 5s 이내 스팅어로 설계하라. — P [OBS 238.3/248.9/259.5; 7 cuts 265–270s]
  - 10. 캐릭터는 대사 이전에 가발/의상 토큰으로 정의하고 끝까지 동일하게 유지하라. — P [OBS 005.0/015.6 검은 가발; 142.8 리본]
  - 11. 8s 이상 "롱테이크"는 디졸브 병합 여부를 확인한 뒤에만 주장하라. — P [OBS shot 88이 142.8과 153.4 포함]
  - 12. "CU 편중" 통계 보고 전에 비인간 캐릭터의 안면 proxy를 감사하라. — P [OBS shot 4 MS가 ECU/CU로 표기]

### 19_spare-change__vumster — Spare Change — Character Performance / character_performance / creator vumster — reverse-analysis review
- Coverage: **frames seen (QA2 canonical):** 36프레임 — 0.0–4.5s 0.5s 간격 10프레임 + 5.0s~duration-0.2 균등 26프레임(5.0s 중복 없음). [OBS] / **unseen intervals:** 위 36개 타임스탬프 사이 전 구간; 연속 재생·오디오 청취는 하지 않음. [OBS] / **audio: not listened (metrics only)** — 오디오 수치는 analysis JSON 기준. [OBS] / **transcript:** ASR은 analysis JSON `asr` 및 본문 참조(미측정이면 `model:null, segments:null`). [OBS]
- Lessons: > [QA2 정직성 주석] 비수상 대조군이 없으므로 아래 'award-level' 표현은 성공 요인·인과 단정이 아니라 관찰 문법 기록이다. [OBS]/[INF] | 1. [OBS] 첫 5s를 사물/환경 컷(빗자루·바닥·버스)으로 채워 세계관을 먼저 구축. | 2. [OBS] 2D 회화풍 배경+과장 표정의 일관된 캐릭터 디자인(노란 눈 여성, 파란 유니폼 남성). | 3. [OBS] ASL 2.45s의 짧은 컷 다수 + 15.29s long take + 3.4% >8s 컷으로 호흡 확보.
- Transferable rules (12):
  - 1. 오프닝 1초를 black으로 소비하지 말고 첫 1.5s 안에 사물 인서트를 배치하라 — O [OBS 0.0–1.12s black]
  - 2. 첫 5s를 "사물→공간→인물" 3컷 이내로 설계하라 — O [OBS 컷1–3]
  - 3. ECU/CU+MCU 55~60%, 인서트 20~25%로 유지하라 — P [OBS 56.8% / 26.7%]
  - 4. 팔레트를 teal+red 2색으로 고정하고 소품 색으로 감정을 표시하라 — P [OBS sat 101, 장면별 warm 변동]
  - 5. 정적 컷을 40% 이상 두고 큰 팬/휩은 1~2회만 허용하라 — P [OBS static 41.9%, pan>2 컷95·173]
  - 6. ASL 2.4~2.7s, p90 5s 이내로 편집하되 8s+ long take를 3%가량 남겨라 — O [OBS ASL 2.45, p90 5.02]
  - 7. 클라이맥스에 0.25~0.7s 컷 몽타주를 연속 배치하라 — O [OBS 165.9–173.8s]
  - 8. 사운드에 침묵 15~20%와 30dB+ 다이내믹을 확보하라 — P [OBS silence 16.6%, dynamic 34.8]
  - 9. 컷마다 "정지→표정 변화→과장 제스처" 3단 연기를 설계하라 — I [OBS 표정 프레임]
  - 10. 인서트 소품(카드/동전 등)을 후반 감정 회수용으로 미리 심어라 — I [OBS @278.1, @295.2]
  - 11. 전환은 하드컷으로 통일하고 dissolve/wipe를 쓰지 마라 — P [OBS 176 컷 경계]
  - 12. 워터마크/자막을 핵심 영역에서 제거하고 캡션은 하단 안전영역에만 둬라 — I [OBS 워터마크 우상단만]

### 20_flores-la-candela__seeyousoonx — FLORES LA CANDELA — Character Performance / character_performance / creator seeyousoonx — reverse-analysis review
- Coverage: **frames seen (QA2 canonical):** 36프레임 — 0.0–4.5s 0.5s 간격 10프레임 + 5.0s~duration-0.2 균등 26프레임(5.0s 중복 없음). [OBS] / **unseen intervals:** 위 36개 타임스탬프 사이 전 구간; 연속 재생·오디오 청취는 하지 않음. [OBS] / **audio: not listened (metrics only)** — 오디오 수치는 analysis JSON 기준. [OBS] / **transcript:** ASR은 analysis JSON `asr` 및 본문 참조(미측정이면 `model:null, segments:null`). [OBS]
- Lessons: > [QA2 정직성 주석] 비수상 대조군이 없으므로 아래 'award-level' 표현은 성공 요인·인과 단정이 아니라 관찰 문법 기록이다. [OBS]/[INF] | 1. [OBS] 소품·로케이션 밀도가 극단적으로 높다(꽃 양동이, 제단, 자수 리본, lace, 촛불, 램프) — 빈 배경컷이 사실상 없음. | 2. [OBS] 색 정체성이 단일 모티프(푸른 수레국화)로 고정되고, 그것이 insert·배경·창가에 반복 등장. | 3. [OBS] 샷당 길이를 아끼고(static 77%) 감정 정보는 insert CU로 공급 → 롱테이크에서도 정보 밀도 유지.
- Transferable rules (12):
  - 1. 모티프 오브젝트 1종을 정해 전편 색 기준으로 고정하고 5~10회 insert로 반복하라. — Confidence O, [OBS] size_mix insert 28/84.
  - 2. 카메라는 기본 고정(정적 70%+), 무빙은 클라이맥스 1~2개 구간에만 몰아라. — Confidence O, [OBS] static 77%, thirds motion 1.0→6.11.
  - 3. 컷 길이를 4~8s로 두되 p10 0.8s의 <1s 쇼트를 클라이맥스 버스트(4s 내 5~8샷)에만 배치하라. — Confidence O, [OBS] <1s 17%, 370.1–374.2s 8샷.
  - 4. 0.5~0.85s 흑색 플래시 컷으로 섹션 전환을 표시하라. — Confidence P, [OBS] luma 0.6 샷 5개.
  - 5. 인물의 눈을 가리거나(선글라스) 얼굴을 프레임 밖으로 두고 손·이마·소매로 감정을 연기하라. — Confidence P, [OBS] @211.65/196.90/285.47s.
  - 6. 장면별로 노출 키를 바꿔라: 저조도(luma 10~30)와 고키(luma 100+)를 교차. — Confidence O, [OBS] #76 9.7 vs #71 104.0.
  - 7. 역광 문간·창가·촛불·램프처럼 광원을 화면 안에 노출하라. — Confidence O, [OBS] @241.18/255.94/314.99s.
  - 8. 배경에 인프레임 텍스트(간판·리본)를 넣어 별도 설명 자막을 줄여라. — Confidence P, [OBS] @167.38/344.51s.
  - 9. 오프닝은 사운드 페이드인(+4s)으로 시작하고, 엔딩 직전 10s 이상 저음량 침묵을 배치하라. — Confidence P, [OBS] 라우드니스 곡선 -69→-22.9 / -40.8.
  - 10. 인물 배치는 좌석–입석, 문간 경계, 전경 shoulder 블로킹으로 만들고 카메라 추적을 금하라. — Confidence P, [OBS] @314.99/137.85/285.47s.
  - 11. 자막은 하단 중앙 흰 sans 1~2행, 최대 6~8단어로 유지하라. — Confidence P, [OBS] @108.33/285.47s.
  - 12. 내레이션/대사 비중을 voice-band 0.5 근처로 두고 영상만으로 감정이 이해되는지 먼저 검증하라. — Confidence I, [INF] voice-band 0.489, ASR 부재로 내용 미검증.

### heiress_ep02 — heiress_ep02 (our series heiress-in-uniform, baseline episode) — reverse-analysis review
- Coverage: **frames seen (QA2 canonical):** 36프레임 — 0.0–4.5s 0.5s 간격 10프레임 + 5.0s~duration-0.2 균등 26프레임(5.0s 중복 없음). [OBS] / **unseen intervals:** 위 36개 타임스탬프 사이 전 구간; 연속 재생·오디오 청취는 하지 않음. [OBS] / **audio: not listened (metrics only)** — 오디오 수치는 analysis JSON 기준. [OBS] / **transcript:** ASR은 analysis JSON `asr` 및 본문 참조(미측정이면 `model:null, segments:null`). [OBS]
- Lessons: > [QA2 정직성 주석] 비수상 대조군이 없으므로 아래 'award-level' 표현은 성공 요인·인과 단정이 아니라 관찰 문법 기록이다. [OBS]/[INF] | [OBS] 36프레임 전반에서 waitress/blonde/남성진의 의상·배경이 일관 — 다인물·동일공간 연속성이 강점. [INF] 일반 AI 숏에서 흔한 배경·의상 드리프트를 억제. | [OBS] MS 3샷으로 지리·군중을 확보하고 CU 54.5%로 감정을 밀어붙임. [INF] 공간 앵커와 감정 밀도의 균형. | [OBS] static 21.9%, pan≤0.47; high motion은 인물/군중. [INF] 절제된 카메라가 연기·blocking을 살림.
- Transferable rules (11):
  - 1. 첫 5초에 명령하는 손과 무릎 꿇는 몸을 같은 프레임/연속 컷으로 배치하라. (O; [OBS] @0.0–5.0, hook ASL 2.6s)
  - 2. 9:16에서 키 높낮이를 권력선으로 쓰고, 무릎 인물은 하단 중앙에 고정하라. (P; [OBS] @5.0/@22.83/@37.69; [INF] 수직 위계)
  - 3. CU+MCU를 80% 전후로 쓰되 MS 3샷 내외로 공간·군중을 확보하라. (O; [OBS] 54.5%+27.3%, MS 13.6%)
  - 4. 카메라 팬·틸트는 0.5 이하로 절제하고 에너지는 인물·군중에 맡겨라. (P; [OBS] pan≤0.47 except shot22, static 21.9%; [INF] subject-driven motion)
  - 5. 손·행주 insert를 1.5s 안팎으로 끼워 대사→반응의 호흡을 환기하라. (O; [OBS] @19.86/@49.58, shot16 1.54s)
  - 6. 후반 30초 샷 수를 1/3로 줄이고 마지막 8–10초는 CU/ECU 홀드로 두라. (O; [OBS] [10,9,3], shot22 10.38s)
  - 7. 웜 골드 베이스에 레드 1색을 권력·갈등 액센트로 배치하라. (P; [OBS] warmth +0.117, red dress @0.0–3.0)
  - 8. 종결부에서 luma·sat·motion을 함께 낮추고 타이틀 카드로 닫아라. (O; [OBS] luma 82.2→53.8, sat 61.9, motion 3.08, @76.33)
  - 9. 자막은 하단 중앙 이중언어 2행으로 통일하고 ASR·화면 자막을 대조 QC하라. (O; [OBS] @0.5–3.0, @22.83 mismatch; coverage 69.2%)
  - 10. 무음 2% 이하로 채우되 후반 피크 뒤 페이드 아웃하라. (O; [OBS] silence 1.5%, energy -15.8dB@70s→-35.2dB@75s)
  - 11. 22샷/80초는 9/9/4 배분, <2.5s 31.8%로 구현하라. (O; [OBS] thirds 9/9/4, <2.5s 31.8%)

### heiress_ep03 — heiress_ep03 (our series heiress-in-uniform, baseline episode) — reverse-analysis review
- Coverage: **frames seen (QA2 canonical):** 36프레임 — 0.0–4.5s 0.5s 간격 10프레임 + 5.0s~duration-0.2 균등 26프레임(5.0s 중복 없음). [OBS] / **unseen intervals:** 위 36개 타임스탬프 사이 전 구간; 연속 재생·오디오 청취는 하지 않음. [OBS] / **audio: not listened (metrics only)** — 오디오 수치는 analysis JSON 기준. [OBS] / **transcript:** ASR은 analysis JSON `asr` 및 본문 참조(미측정이면 `model:null, segments:null`). [OBS]
- Lessons: > [QA2 정직성 주석] 비수상 대조군이 없으므로 아래 'award-level' 표현은 성공 요인·인과 단정이 아니라 관찰 문법 기록이다. [OBS]/[INF] | [OBS] 30샷 전 구간에서 의상·조명 색온도가 유지(웜 볼룸 warmth +0.05~+0.26, 쿨 코리도어 luma 24–38) → 캐릭터/공간 일관성이 흔들리지 않음. | [OBS] insert 4샷(와인 붓기, 카드, 도어/타이틀)로 얼굴 없는 컷을 리듬에 배치 → "얼굴만 클로즈업" 단조로움 회피. | [OBS] 샷 크기 70% CU인데도 WS(35.30s) 1컷으로 공간 이해를 제공 → 스케일 변주가 1컷으로 성립.
- Transferable rules (12):
  - 1. 5초 훅에 샷 2개 이하, 컬러 포인트 1개(레드 드레스류)를 두고 2개국어 자막을 0.5s 내 노출하라. [OBS: 샷1 3.67s+샷2 1.79s, @00:01.0s] (O)
  - 2. CU/ECU 비중을 전체 샷의 60–70%로 고정하고 MCU는 10–15%만 써라. [OBS: 70%/13%] (O)
  - 3. 얼굴 없는 insert를 4샷 내외로 계획해 대사 샷 사이에 1.5–2s로 끼워 넣어라. [OBS: 샷5 1.83s·19 0.71s·24 2.17s·29 1.92s] (P)
  - 4. 카메라는 기본 고정(정적 비율 30–35%)으로 두고, 무브는 1.5s 이하 강조 샷에만 허용하라. [OBS: static 33.4%, 고모션 3.7%] (P)
  - 5. 공간(볼룸/코리도어)별로 색온도와 luma를 분리하고, 3막에 걸쳐 luma를 단계적으로 낮춰라. [OBS: +0.167→+0.09, 56.5→38.6] (P)
  - 6. 배경 실광원(샹들리에·촛대·스콘)을 항상 프레임에 남겨 조명 동기를 시각화하라. [OBS @00:02.0s] (P)
  - 7. 샷 길이는 2–3s 교환 → 4–5s 감정 → 1s 펀치로 3단 변주하고, 30초당 컷 수를 12→11→7로 감속하라. [OBS: pace_cuts_per_30s] (P)
  - 8. ASL 2.5–2.8s, <2.5s 비율 45–55%, >8s 샷 0%를 리듬 스펙으로 고정하라. [OBS: ASL 2.7, 50%, 0%] (O)
  - 9. 무음 비율은 5% 이하, 마지막 3–4초만 완전 무음으로 떨어뜨려 타이틀을 얹어라. [OBS: silence 4.7%, 윈도우 80s db −57.3] (P)
  - 10. 영문+한글 2단 자막을 하단 중앙에 고정하고, 발화 커버리지 75–85%로 대사 밀도를 유지하라. [OBS: 0.797, @00:19.0s] (P)
  - 11. 블로킹으로 권력 관계를 표시하라 — 앉기/서기, 후반의 기울이기(lean-in) 2샷. [OBS @00:41.36s] (I)
  - 12. 엔딩은 액션 봉합 대신 타이틀 카드 3–4s로 여운을 남겨라(오프닝 카드 생략). [OBS @01:17.72s, 샷30 4.2s] (P)

### heiress_ep04 — heiress_ep04 (our series heiress-in-uniform, baseline episode) — reverse-analysis review
- Coverage: **frames seen (QA2 canonical):** 36프레임 — 0.0–4.5s 0.5s 간격 10프레임 + 5.0s~duration-0.2 균등 26프레임(5.0s 중복 없음). [OBS] / **unseen intervals:** 위 36개 타임스탬프 사이 전 구간; 연속 재생·오디오 청취는 하지 않음. [OBS] / **audio: not listened (metrics only)** — 오디오 수치는 analysis JSON 기준. [OBS] / **transcript:** ASR은 analysis JSON `asr` 및 본문 참조(미측정이면 `model:null, segments:null`). [OBS]
- Lessons: > [QA2 정직성 주석] 비수상 대조군이 없으므로 아래 'award-level' 표현은 성공 요인·인과 단정이 아니라 관찰 문법 기록이다. [OBS]/[INF] | [OBS] ① 0.38–0.46s 후크 프래그먼트 3연타(샷2/5/6) — 평균 2.47s 안에서도 극단적 단컷을 섞음. | [OBS] ② 61% CU 비중 + 얼굴 없는 인서트 3개(문·수갑·손)로 “얼굴 없는 증거”를 삽입. | [OBS] ③ 배경 인물을 거의 모든 로비 프레임에 배치(@00:00.0·03.0·18.41·45.22 군중) — 빈 세트 회피.
- Transferable rules (12):
  - 1. 후크 첫 5초에 0.3–0.5s 프래그먼트를 최소 2개 넣고, 6컷/5초를 상한 목표로 삼아라. (O) [OBS: shots 2/5/6 = 0.38/0.38/0.46s]
  - 2. 오프닝 1.8초는 공간 컨텍스트를 담은 MS(인물 얼굴 3% 내외)로 시작하고, 2초 뒤 CU로 점프하라. (P) [OBS: 샷1 face_ratio 0.025 → 샷3 0.178]
  - 3. 전체 샷의 55–65%를 CU/ECU로, 광폭은 3샷 이내로 제한하라 — 광폭은 공간 증명용으로만. (O) [OBS: ECU/CU 61%, WS 1]
  - 4. 얼굴 없는 물증 인서트(손/문/도구)를 2–3개 삽입하고 각 1.5–2초 이내로 유지하라. (P) [OBS: 샷19 1.83s, @00:05.0·41.87·72.04]
  - 5. 카메라는 기본 고정+미세 드리프트로 두고, 큰 팬/휩은 2개 이하의 전환 지점에만 쓰라. (P) [OBS: static 8%, 평시 pan ≤0.4]
  - 6. 로비=골드(웜 +0.12 이상), 수사/증거 공간=저채도 냉색(warm≈0, luma≈36)으로 색온도를 공간별 고정하라. (O) [OBS: 샷1 +0.207/luma85 → 샷7 −0.004/luma36]
  - 7. 의상 색은 적대자=채도 높은 단색, 주인공=무채색 유니폼으로 코드화하라. (P) [OBS: 붉은 드레스 vs 흰/검정]
  - 8. 3막 ASL을 (빠름–느림–빠름)으로 설계하고, 대사·정보 구간에만 4.5–5.3s 롱홀드 3개를 배치하라. (P) [OBS: 2.2/3.27/2.21, max 5.25s]
  - 9. 자막은 영문 흰색+키워드 노란 강조 1줄, 한국어 소형 1줄, 하단 중앙으로 통일하라. (O) [OBS: @00:00.0·25.11·58.63]
  - 10. 사운드는 대사 사이에 −30dB 이하 밸리를 2회 이상 의도적으로 만들고, 마무리는 −60dB 이하 감쇠+검정 2–4초로 호흡을 남겨라. (P) [OBS: 25s −34.2, 70s −35.0, 80s −63.4, 샷36 luma 0.8]
  - 11. 모든 로비/홀 프레임에 배경 인물 2인 이상을 배치해 공간이 살아있게 하라. (P) [OBS: @00:00.0·03.0·18.41·45.22]
  - 12. 격한 연기는 조연/적대자에, 건조한 반응 연기는 주인공에 배정해 립싱크·표정 리스크를 분산하라. (I) [INF]

### heiress_ep05 — heiress_ep05 (our series heiress-in-uniform, baseline episode) — reverse-analysis review
- Coverage: **frames seen (QA2 canonical):** 36프레임 — 0.0–4.5s 0.5s 간격 10프레임 + 5.0s~duration-0.2 균등 26프레임(5.0s 중복 없음). [OBS] / **unseen intervals:** 위 36개 타임스탬프 사이 전 구간; 연속 재생·오디오 청취는 하지 않음. [OBS] / **audio: not listened (metrics only)** — 오디오 수치는 analysis JSON 기준. [OBS] / **transcript:** ASR은 analysis JSON `asr` 및 본문 참조(미측정이면 `model:null, segments:null`). [OBS]
- Lessons: > [QA2 정직성 주석] 비수상 대조군이 없으므로 아래 'award-level' 표현은 성공 요인·인과 단정이 아니라 관찰 문법 기록이다. [OBS]/[INF] | 오프닝 1프레임에 인물 4–5명+공간+색(빨강)을 동시에 제시 [OBS 0.00s] [CRE: 세계·관계 압축]. | 슬로우 푸시인으로 설명 대사를 대면 추궁처럼 [OBS 0.5–3.5s] [CRE]. | 증거 인서트(모니터·문서)로 서술을 시각화 [OBS 28.46, 78.74] [CRE].
- Transferable rules (12):
  - 1. 오프닝 첫 프레임에 공간·핵심 인물 3–5명·액션컬러 1개를 동시 배치하라. (O, [OBS] 0.00s)
  - 2. 훅 0–5s는 8샷·ASL 2.0s 내외로 구성하라. (P, [OBS] hook 8/2.02)
  - 3. 첫 2–3초는 슬로우 푸시인으로 단일 인물 CU까지 접근하라. (P, [OBS] 0.5–3.5s, motion 6.49/pan 0.07)
  - 4. 대사는 OTS 2샷과 1인 CU를 교차시켜라. (P, [OBS] 4.50, 8.35)
  - 5. 핵심 증거는 모니터/문서 인서트 1–1.5s로 끼워 넣어라. (P, [OBS] 28.46, 78.74; shot31 1.33s)
  - 6. 전체 ASL 2.5–3.0s, <2.5s 비중 50–55%를 목표로 하라. (P, [OBS] 2.7/54.5%)
  - 7. 30초 블록 컷 수를 13→12→8처럼 감속시켜라. (P, [OBS] pace)
  - 8. 후반 luma를 80→68로 낮추고 마지막 6s는 페이드로 닫아라. (P, [OBS] thirds/ shot33)
  - 9. 단일 고채도 액션컬러를 캐릭터에 고정하라. (O, [OBS] sat 최대 130.1)
  - 10. 대사 자막은 EN+KR 2단으로 하단 중앙에, 대사 구간에만 표시하라. (O, [OBS] 0.50s~)
  - 11. 감정 정점에서 face_ratio 0.7 이상 ECU로 밀어라. (P, [OBS] 0.7101)
  - 12. 엔딩은 저음량(−59dB대)·정지·타이틀 카드로 여운을 남겨라. (P, [OBS] shot33, 85.45s)

### heiress_ep06 — heiress_ep06 (our series heiress-in-uniform, baseline episode) — reverse-analysis review
- Coverage: **frames seen (QA2 canonical):** 36프레임 — 0.0–4.5s 0.5s 간격 10프레임 + 5.0s~duration-0.2 균등 26프레임(5.0s 중복 없음). [OBS] / **unseen intervals:** 위 36개 타임스탬프 사이 전 구간; 연속 재생·오디오 청취는 하지 않음. [OBS] / **audio: not listened (metrics only)** — 오디오 수치는 analysis JSON 기준. [OBS] / **transcript:** ASR은 analysis JSON `asr` 및 본문 참조(미측정이면 `model:null, segments:null`). [OBS]
- Lessons: > [QA2 정직성 주석] 비수상 대조군이 없으므로 아래 'award-level' 표현은 성공 요인·인과 단정이 아니라 관찰 문법 기록이다. [OBS]/[INF] | [OBS] 훅이 3.79s 단일 push-in → 컷 나열 오프닝 대신 압박 누적. | [OBS] CU 64%여도 매 10초 안에 와이드/OTS/뒷모습 등장(@05:00·25:11·55:28·65:34·72:04). | [OBS] motivated practical + 웜/쿨 분리 + 배경 블랙 (dark 15%, bright 0%).
- Transferable rules (12):
  - 1. 훅 첫 4초는 컷 없이 느린 push-in으로 거리 침범을 누적하라. (O, [OBS] s1 3.79s, 0.00–03:50 타이트닝)
  - 2. 훅 종료 직후 와이드로 후퇴해 관계 전도를 하라. (P, [OBS] @05:00 MS)
  - 3. CU 60% 이상일 때 10초마다 최소 1회 MS/OTS/뒷모습을 넣어라. (O, [OBS] ECU/CU 18/28 + @05:00·25:11·55:28·65:34·72:04)
  - 4. 조명은 화면 안 practical에서 출발시키고 배경은 블랙으로 떨어뜨려라. (P, [OBS] @00:50–03:50, contrast 37.2·dark 15%)
  - 5. 실내 웜 vs 외부·복도 쿨 색온도 대비를 유지하라. (P, [OBS] warmth +0.028, @25:11 sat 161.3)
  - 6. 정보형 삽입을 1초 내외로 2개 이상, 밝게 강조해 넣어라. (P, [OBS] s16 luma 104.7·1.0s, @21:78)
  - 7. 급한 두부/핸드헬드 모션은 감정 반전 비트에만 써라. (P, [OBS] s7·s11·s22 11.5+ vs mean 5.2)
  - 8. 30초 컷 밀도를 12→9→7처럼 감속시켜라. (P, [OBS] pace_cuts_per_30s)
  - 9. 컷 없는 홀드를 최소 1회 넣어 리듬에 구멍을 내라. (P, [OBS] energy_5s 50s·80s cuts 0)
  - 10. 전환은 하드컷 + 시간/장소 텍스트 카드로 처리하라. (O, [OBS] @55:28)
  - 11. 엔딩은 10초 이상 롱 테이크로 타이틀까지 끌고 오디오는 −90dB까지 떨어뜨려라. (O, [OBS] s28 12.17s·pan 1.64·db −45.9, 85s −90dB)
  - 12. 자막은 영문 주/한글 보조 2단 고정, 강조 단어만 타이포 그래픽으로 분리하라. (O, [OBS] @11:70 `FINE`)

### heiress_ep07 — heiress_ep07 (our series heiress-in-uniform, baseline episode) — reverse-analysis review
- Coverage: **frames seen (QA2 canonical):** 36프레임 — 0.0–4.5s 0.5s 간격 10프레임 + 5.0s~duration-0.2 균등 26프레임(5.0s 중복 없음). [OBS] / **unseen intervals:** 위 36개 타임스탬프 사이 전 구간; 연속 재생·오디오 청취는 하지 않음. [OBS] / **audio: not listened (metrics only)** — 오디오 수치는 analysis JSON 기준. [OBS] / **transcript:** ASR은 analysis JSON `asr` 및 본문 참조(미측정이면 `model:null, segments:null`). [OBS]
- Lessons: > [QA2 정직성 주석] 비수상 대조군이 없으므로 아래 'award-level' 표현은 성공 요인·인과 단정이 아니라 관찰 문법 기록이다. [OBS]/[INF] | [OBS] 6초 내 전제·관계·모욕·미소 완성(ASR 0–6s, 샷 1–3). [CRE] 훅은 설정 설명이 아니라 한 문장 권력 역전. | [OBS] ECU/CU 58%로 감정 가독성 확보, 스케일 래더로 전환 대체. | [OBS] 조명 이분(luma 35–47 대 84–99)으로 신분 지도 수치화.
- Transferable rules (12):
  - 1. 오프닝 5초를 "권력 역전 대사 1문장 + MS→2S→ECU 3단 상승"으로 설계하라. (O)
  - 2. 훅은 3컷 이내, ASL 2.2s 이하로 압축하라. (O)
  - 3. CU/ECU 비중을 55–60%로 유지하고 MCU는 반응·이동에만 쓰라. (O)
  - 4. 1.2s 미만 샷을 금지하고 샷 하한을 1.2s로 고정하라. (O)
  - 5. 대화 샷은 락오프(pan < 0.2), 카메라 이동은 장소 전환 샷에만(pan 1.0–1.6) 배치하라. (O)
  - 6. 비트마다 "얼굴 1 + 손/몸 1" 제스처를 결합하라. (P)
  - 7. 조명을 신분표로 설계하라: 따뜻한 공간(luma 80+, warm ≥ +0.10) vs 기관 공간(luma 33–47, warm ≤ +0.06). (O)
  - 8. 플롯 정보는 대사 대신 판독 가능한 소품 텍스트 1샷(1.8–2.0s)으로 전달하라. (P)
  - 9. 의상 앵커 1개(apron 등)를 전 샷에 유지하라. (O)
  - 10. 후반으로 갈수록 컷을 줄이고 마지막 비트는 5–9s로 늘려라(14→11→8). (O)
  - 11. 에피소드당 1회, 결의 대사에만 정면 ECU 직접 응시를 허용하라. (P)
  - 12. 엔딩은 무대사·자막 제거 후 타이틀+차화 예고로 4–9s 눌러라(오디오 -90dB 정지). (O)

## 전체 전이 규칙 수: 309