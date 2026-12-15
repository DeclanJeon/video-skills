# <TITLE / creator> — reverse-analysis review

<!-- DES-65 L3 리뷰 템플릿. `review-check`가 아래 커버리지 4필드(영문/한국어 토큰), 36프레임=10+26, [OBS]/[INF]/[CRE] 태그, §10 전이 규칙 1–12개(각 정확히 1개 O/P/I 신뢰도), §11 자사 6편 median 기준선을 검사한다. -->

## Coverage
- **frames seen:** 36프레임 — 0.0–4.5s 0.5s 간격 10프레임 + 5.0s~duration-0.2 균등 26프레임(10+26, 중복 없음). [OBS]
- **unseen intervals:** 36개 타임스탬프 사이 전 구간; 연속 재생·오디오 청취는 하지 않음. [OBS]
- **audio: not listened (metrics only)** — 오디오 수치는 analysis JSON 기준. [OBS]
- **transcript:** ASR은 analysis JSON `asr` 및 본문 참조(미측정이면 `model:null, segments:null`). [OBS]
- 한국어 별칭도 허용된다: `프레임 확인`, `미확인 구간`, `오디오 미청취`, `전사`.
- metadata: <creator/공식 카테고리/파일 출처 — 미확인이면 unknown> [OBS]

## 1. Hook (0–5s)
- [OBS] <열람 프레임 #NNNN @ MM:SS.ss 기반 관찰>
- [INF] <화면 구도·그림자에서 유추한 추정>

## 2. Shot grammar & scale mix (with numbers)
- [OBS] <ASL·median·p10/p90·max·컷 비율·size_mix 수치>

## 3. Camera movement & motion
- [OBS] <motion mean/p90/static 비율, 주요 컷 pan 수치>

## 4. Lighting & color
- [OBS] <luma/sat/warmth·장면별 색온도 분리>

## 5. Production design, composition & depth
- [OBS] <장소·깊이·전경 요소·의상색>

## 6. Performance & blocking
- [OBS] <정지 클로즈업 미세표정·접촉 전 긴장·시선>

## 7. Editing rhythm, transitions & structure
- [OBS] <30초당 컷 수·롱홀드·엔딩 몽타주/타이틀 카드>

## 8. Sound & subtitle treatment (from metrics)
- [OBS] <silence_ratio·mean dB·dynamic_range·onset_rate·자막 위치/개수>

## 9. Top craft lessons (observed grammar, not causal proof)
> 비수상 대조군이 없으므로 수상 요인·성공 인과를 단정하지 않는다. [OBS]/[INF]

1. [OBS] <관찰 문법>
2. [INF] <우리 작품 적용 가설>

## 10. Transferable rules for video-skills (numbered, imperative, confidence O/P/I)
<!-- 전이 규칙은 1–12개(최대 12개). 각 줄은 정확히 하나의 신뢰도 마커(O/P/I)를 가져야 한다. 허용 예: `**O**`, `(P, [OBS])`, `(O / [OBS])`, `(O · [OBS])`, `— Confidence P`, `Confidence I`, `(P)`, `P; [OBS]`. [OBS]/[INF]/[CRE] 태그 자체의 O/I는 신뢰도로 세지 않는다. -->
1. <명령형 규칙 1> **P** [OBS: <근거 프레임/수치>]
2. <명령형 규칙 2> **O** [OBS: <근거>]
3. <명령형 규칙 3> **I** [INF: <근거>]
4. <명령형 규칙 4> (P, [OBS])
5. <명령형 규칙 5> (O · [OBS/INF])
6. <명령형 규칙 6> — Confidence P
7. <명령형 규칙 7> Confidence I
8. <명령형 규칙 8> (P) [CRE]
9. <명령형 규칙 9> P; [OBS]
10. <명령형 규칙 10> (O / [INF])
11. <명령형 규칙 11> (I) [INF]
12. <명령형 규칙 12> **O** [OBS]

## 11. Gap notes vs our 6-episode median baseline
> **§11 기준선 정본:** 자사 6편(`heiress_ep02–07`) median = ASL **2.70**s, `<2.5s` **0.500**, cuts/min **22.24**, `cu_share`(ECU/CU+MCU) **0.841**, `cu_only_share` 0.609, silence_ratio 0.046, onset_rate/min 184.4. [OBS]
- [OBS] <코퍼스 수치와 6편 median의 차이·포맷/길이 비교 한계>
- [INF] <이식 가능한 문법과 불가능한 부분>
- [CRE] <우리 9:16/포맷 적응 제안>
- **EP02 단정 금지:** EP02 단일 회차 값(ASL ~3.6s, 22샷/80s 등)은 비교 기준선이 아니다. 과거 기록을 인용할 때는 반드시 정정 배너(예: `[정정: 정본 기준선은 자사 6편 median, EP02 단일 값 아님]`)를 붙인다.
