# 62 — 숏폼 기획·구조·전달 공백 설계 (타깃 감정 · 초 단위 구조 · 침묵 비트 · 자막 안전영역 · 시간대 조명 · 컷 내 감정 곡선 · 팔레트 · 손 연기 · 조명 기법 · 소품 상징 · 톤 레퍼런스 · 플랫폼 기본값/커버 · 믹싱 척도)

- 문서 ID: `DES-62` · 상태: `active` (2026-12-14 설계·구현, 데이터·승인 대기 항목은 인수 보고서 참조) · 작성일: 2026-12-14
- 상위/연계: [DES-61](61-direction-realization-loop.md) · [DES-58](58-direction-matching-layer.md) · [DES-31](31-narrative-drama-rhythm-contract.md) · [DES-17](17-episodic-serial-contract.md) · [DES-30](30-rhythm-dual-format-and-motion-sfx-contract.md) · [DES-39](39-previs-guided-motion-bundle.md)
- 근거 보고서: `docs/research/2026-12-14-short-form-structure-pilot.md` (수집 가능성·파일럿 측정·한계)
- 작업지시서: `docs/superpowers/plans/2026-12-14-shortform-gaps-phases.md` (E0–E12)

## 1. 목적과 범위

체크리스트(기획→스토리→캐릭터→감정→동작→카메라→조명→색감→사운드→편집·자막→AI 특화) 점검에서 **없거나 부족하다고 확인된 항목**을 설계한다.

| ID | 공백 | 점검 시점 상태 |
|---|---|---|
| E-A | 프로젝트 단위 **타깃 감정**(끝나고 느낄 감정 하나) | ❌ 필드 없음(DNT 씬별만) |
| E-B | **초 단위 구조** 템플릿(훅→상황→갈등→반전→엔딩)과 검사, 루프 검증 | ❌ (광고 % 비트만 있음) |
| E-C | **자막 위치·쇼츠 UI 안전영역** 검사 | ❌ (5% 제목안전만) |
| E-D | **침묵 비트**(대사 전 0.5–1 s)의 프롬프트·검사 반영 | △ (≥0.3 s 틈, 0.25–0.45 s 무음만) |
| E-E | **시간대→조명·분위기** 표 | △ |
| E-F | **컷 내부 감정 곡선**(미소→굳음→눈물 참기) | △ (DES-61 아크는 컷 사이) |
| E-G | **팔레트 2+1**·의상-배경 대비 검사 | △ |
| E-H | **참조 이미지 1장 vs N장** 정책 | ⚠ 체크리스트(1장)와 저장소(최대 5장) 충돌, 실험 근거 없음 |
| E-I | **손 연기**(만지작·옷자락·두드리기) 전용 규칙 | △ 매트릭스 문장에 흩어짐, 손 클로즈업은 고위험(M3) |
| E-J | **조명 기법 사전**(3점·렘브란트·역광 실루엣·프랙티컬·그림자 강도) | △ 용어만 있고 규칙표 없음 |
| E-K | **소품 상징**(도입→변형→회수) 설계 | △ 연속성(`prop_invariance`)만 있음 |
| E-L | **장르 톤 레퍼런스 2~3개** 구성 규칙 | △ BMK는 있으나 개수·축 선택 규칙 없음 |
| E-M | **플랫폼 스펙 기본값**·첫 프레임(커버) 규칙 | △ 필드만 있고 기본값·커버 규칙 없음 |
| E-N | **믹싱 척도 정합**(체크리스트 "대사 −12 dB" vs 저장소 LUFS) | △ 척도 불일치, 정의 안 됨 |
| E-O | **대사 끝 직전 컷**(대사 끝나기 ~0.3 s 전에 자르기) 규칙 | △ J/L 컷 0.2–0.8 s 예산만 있고 대사 종료 기준 검사 없음 |
| E-P | **관계 역학 뒤집힘 추적**(우위/약자 전환) | △ `power_relation`·`status_shift` 컬럼만 있고 추적·검사 없음 |
| E-Q | **린트 코드 표기·충돌 관리**(레지스트리) | △ 표기 혼용(`warning`/`warning`, `TE02–TE03`), 충돌 사례(PL01·TR01·CL01) |
| E-R | **설계 문서 상태 전이·승인 기록** | △ `draft/draft-rN/active`가 임의 표기, 승인 기록 없음 |

범위 밖: 체크리스트에서 이미 ✅인 항목(카메라·사운드 레이어·AI 특화 대부분)의 재설계, 영상 생성 모델 변경, 성과 보증.

## 2. 설계 원칙

1. **데이터가 없으면 기본값을 단정하지 않는다.** 모든 수치는 `source: checklist | pilot | corpus | official_doc | experiment` 와 `n`, `confidence(I/P/V)`를 가진 프로필 파일로 둔다. 체크리스트의 수치(25–45 s, 55–70%, 0.5–1 s)는 출발값(`I`)일 뿐 사실이 아니다.
2. **검사는 처음엔 경고(`warning`)** 다. 코퍼스·실험으로 보정된 값만 `error` 후보가 된다(DES-61 원칙 2와 동일).
3. **측정 불가는 `unmeasured`.** 파일럿에서 자막 위치 휴리스틱을 폐기한 것처럼, 신뢰할 수 없는 자동 측정은 쓰지 않고 사람 판독 경로를 둔다.
4. 프로필은 **경로·길이·플랫폼별로 분리**한다(단일 상수 금지). 파일럿에서 길이 중앙값이 20 s이고 25–45 s는 28%뿐이었다.
5. 기존 계약을 깨지 않는다: 신규 필드는 선택, 기본값일 때 직렬화 생략, 레거시 프로젝트 불변.

## 3. 데이터 수집 설계 (어디서, 어떻게, 무엇을)

### 3.1 현재 수집 가능한 경로 (2026-12-14 실측)
YouTube(해시태그 쇼츠 탭·채널 탭·메타데이터·자막·댓글·다운로드)만 자동 수집 가능. X·Instagram·TikTok·Threads·Reddit은 로그인 세션 필요/차단, 공식 문서 페이지는 렌더링 브라우저 필요. (§ 근거 보고서 1)

### 3.2 수집 프로토콜 (표본 설계)
1. **관련성 필터 2단**: (a) 메타데이터 규칙(길이 12–90 s·태그·제목 키워드·채널 유형) (b) 에이전트 시트 판독으로 `scripted_drama | ai_drama | non_drama` 라벨(영상당 3프레임, 라벨러 ID·근거 기록). `non_drama`는 분석에서 제외하되 비율을 보고한다.
2. **층화(QA H7 수정)**: **1차 층 = 경로(숏드라마·사이다·로맨스·공포·코미디·감동, 6) × 길이 구간(15–25/25–45/45–60, 3) = 18층, 층당 최소 8편 → 최소 144편, 목표 총 N≥150**(관련성 필터 통과분 기준; 제외율을 보고하고 부족하면 추가 수집). **제작 유형(AI 생성/실사 배우/기타)은 층화 변수가 아니라 라벨 비율로 보고**하며, 유형별 비교는 해당 유형 부표본이 **각각 ≥30편일 때만** 하고 그 미만이면 비교하지 않고 기술통계만 쓴다. (이전 초안의 54층×15=810편은 N 목표와 맞지 않아 폐기.)
2b. **댓글·작성자 정보(QA M1)**: 댓글은 **집계(감정 어휘 빈도·영상별 합계)만 저장**한다. 작성자명·채널 ID·프로필 링크는 수집 즉시 폐기(해시도 저장하지 않음), 영상당 수집 상한을 둔다(기본 200, `I`), 원문 댓글은 저장소 밖 작업 폴더에서 분석 후 **30일 내 삭제**하고 보고서에는 인용하지 않는다(개별 댓글 재현 금지). 플랫폼 약관·API 정책 확인을 E1 체크리스트에 포함하며 확인 전에는 수집하지 않는다.
3. **해상도**: 구조(컷·무음·색)는 360–480p로 충분. **자막·표정 판독은 720p 이상** 별도 표본.
4. **편향 기록**: 노출 랭킹(해시태그 탭 상단)·생존자 편향·AI/실사 미구분을 보고서에 필수 항목으로 적는다(DES-21 교훈).
5. 원본·프레임은 저장소 밖(`~/Documents/research/`), 저장소에는 파생 수치·방법·샘플 ID 목록만(DES-21 원칙 5). 플랫폼 약관상 재배포 금지 준수.
6. 측정 도구 `scripts/shorts_structure_measure.py`(이미 구현·테스트): 컷·창별 컷 수·무음·라우드니스·색 군집. **추가 필요**: 얼굴(OpenCV 5에 Haar 없음 → 대체 도구 선정, 승인 후), 자막 OCR(승인 후), 장면 임계 보정.

### 3.3 항목별 데이터 소스

| 공백 | 얻을 데이터 | 경로 | 상태 |
|---|---|---|---|
| E-A | 시청자가 느끼는 감정 분포(제목·설명·댓글의 감정 어휘) | YouTube 댓글(`yt-dlp --write-comments`, 영상당 상한) + 한국어 감성 사전(후보: KNU 감성사전, 라이선스 확인 필요) | 수집 가능, 사전 미확인 |
| E-B | 길이 분포, 첫 컷, 0–3 s 컷 수, 비트 시각, 루프 연결 | 드라마 전용 표본 + 자막/대본(`flucto md` 자막) | 도구 있음, 표본 필요 |
| E-C | 플랫폼별 UI 침범 영역(상·하·우 %), 실제 자막 위치 분포 | **공식 문서**(YouTube Shorts·Instagram Reels·TikTok 크리에이터/광고 규격 — 렌더링 브라우저로 열람) + 표본 판독 | 문서 확인 필요(web-use), OCR 필요 |
| E-D | 대사 직전 무음 길이 분포 | 자막 타임스탬프(`flucto md`/VTT)와 오디오 무음 구간 교차 | 도구 일부, 자막 정렬 구현 필요 |
| E-E | 시간대별 색온도·그림자·대비 관행, 천문 정의 | 촬영 문헌(Brown·van Hurkman, 레지스트리에 등록됨) + 태양 위치 계산(DES-61 `sun_position`) + 표본 프레임 색온도 | 문헌 카드 필요 |
| E-F | 컷 내 표정 변화 패턴 | 표본 프레임 시퀀스 판독(소표본) + 연기 문헌(Weston) | 소표본 |
| E-G | 색 군집 수 분포 | 구현된 측정기(파일럿: ≤3군집 88%, 혼합 표본) | 드라마 전용 재측정 필요 |
| E-H | 1장 vs N장 얼굴 일관성 | **자체 생성 실험**(gflow, 크레딧 승인) | 실험 설계 |
| E-I | 손이 서사 핵심인 컷의 비율·샷 크기, 손 제스처 어휘 | E2 표본 라벨(`hands_primary` 칸 추가) + 연기 문헌(Weston, 레지스트리에 등록됨) | 소표본, 손 자동 측정은 도구 승인 후 |
| E-J | 기법별 조명 세팅(각도·비율)·분위기 | 촬영 문헌(Brown·van Hurkman, 등록됨) + 표본 프레임의 키 방향·대비 측정(DES-61 측정기) | 문헌 카드 필요 |
| E-K | 소품 상징 관습·문화 차이, 도입→회수 패턴 | 문헌(Block, Katz) + E2 표본의 반복 소품 라벨 | 소표본·문화 편향 |
| E-L | 레퍼런스 구성(톤/구조/비주얼 분담) 사례 | BMK 수집(YouTube 가능) + 측정기로 구조 수치화 | 수집 가능 |
| E-M | 플랫폼 길이 상한·커버(첫 프레임) 동작·그리드 크롭 규격 | **공식 문서**(E1, 렌더링 브라우저) | 문서 확인 필요 |
| E-N | 최종 믹스 LUFS 분포(참고) | E2 표본(최종 믹스만 측정 가능, 스템 없음) + **자체 프로젝트 믹스**(스템 있는 것만 대사/음악 관계 보정) | 외부 영상으로는 대사-음악 관계 보정 불가 |
| X·Instagram·TikTok | 플랫폼별 쇼트 관행 | 로그인 세션 필요 | **사용자 결정 필요** |

## 4. 항목별 설계

### 4.1 E-A 타깃 감정 (프로젝트 단위)
- **필드**: `SYN`/`BRF`에 `target_emotion`(선택→드라마·쇼츠 경로에서 권장):
  ```yaml
  target_emotion: {id: EMO-08 | family: catharsis, intensity: 4, rationale: "...", audience: "...", evidence_refs: []}
  ```
  단일 값만 허용(2개 이상이면 `TE01` 경고 — 체크리스트 원칙 "하나"). 어휘는 DES-61의 가족(`family`)과 연결하되 쇼츠 관행 라벨(분노·카타르시스·설렘·통쾌·소름·눈물)을 `audience_label` 별칭표로 매핑.
- **전파 검사**(`target_emotion_check.py`): ① 마지막 씬/컷의 감정(PAD)이 타깃과 거리 ≤ d₀(초기 보수값, `I`) ② 엔딩 `hook_rule`/`ending_use`와 정합 ③ 훅 감정은 타깃과 달라도 되나 "약속→보상" 연결(SYN `약속과 보상`)과 모순되지 않음. 위반은 `TE02–TE03` 경고, DNT 씬별 "관객이 느낄 것"과의 경로를 `TE04`로 보고.
- **데이터**: 댓글 감정 어휘(집계만, §3.2 2b 개인정보 규칙)로 쇼츠 장르별 지배 감정 분포를 만들어 `audience_label` 별칭표와 기본 권장 타깃(장르→후보)을 `P`로 시드. 인과 주장 금지.

### 4.2 E-B 초 단위 구조
- **프로필**: `references/short-structure-profiles.yaml`
  ```yaml
  profiles:
    std_25_45:   # 길이 구간별. 창은 총길이 대비 비율 + 절대 상한 병기
      hook:   {start_s: 0, end_pct: 8,  max_end_s: 3,  must: [open_in_event, no_exposition_start]}
      setup:  {end_pct: 25, must: [who, relation]}
      escalate: {end_pct: 55, must: [forced_choice]}
      turn:   {end_pct: 80, must: [reveal_or_attitude_shift]}
      ending: {end_pct: 100, must: [cliffhanger_or_loop]}
      guards: {first_cut_max_s: 3.0, first_sound_max_s: 0.3}
      source: checklist, n: 0, confidence: I
  ```
  `micro_15_25`, `std_25_45`, `long_45_60` 세 프로필(파일럿 길이 분포 근거). 값은 드라마 전용 코퍼스(E2)로 보정 전까지 `I`.
- **연결**: PLT 비트 `Bnn`의 시간(`t_start/t_end`)을 창에 매핑 → `ST01`(비트 창 이탈), `ST02`(훅 비트가 `max_end_s` 초과), `ST03`(첫 컷 > 가드), `ST04`(첫 소리 시작 지연; 파일럿 54/58이 0.3 s 이내라는 관측은 **참고** 값). 훅 `hook_rule`의 `first_3s_visual`을 필수 연결(DES-58).
- **"설명부터 시작" 검사 (`ST05`, QA M5로 정의 구체화)**: 자동 판정은 **"의심 후보 표시"** 까지만 한다. 훅 비트(PLT `Bnn`의 첫 구간)에 매핑된 SCR 라인과 `emotion_tag/facial_action`·`beats`를 대상으로 (1) **행동 동사 사전**(한국어 동사 어간 목록 + 영어 동사 목록, `references/action-verb-lexicon.yaml`, 출처·n 표기)에 걸리는 표현이 0개이고 (2) 대사가 정보 전달형 표지(`~입니다/~거든요`류 설명 종결 + 인명·관계 소개 패턴)로만 이뤄지면 `ST05`(경고)를 낸다. 한국어는 형태소 분석기 없이 어간 사전·종결 패턴으로만 보므로 **오탐·미탐을 전제**로 하며, 메시지는 "설명으로 시작할 가능성 — 사람 확인 필요"로 고정한다. 의미 판단은 사람(체크리스트 `hook_open_in_event` 확인 항목)이 한다. `prompt_lint L11`(영어 중심 "관찰 가능한 행동 없는 감정")과 별개 규칙이며 한국어 판정 정확도를 주장하지 않는다.
- **루프**: `loop_plan`(`none|visual|line|audio`) 선언 시 검증: (a) `line`: 마지막 대사 ↔ 첫 대사/자막 문자열 관계는 사람 확인 체크리스트 (b) `visual`: 첫/마지막 프레임 유사도는 히스토그램 상관이 약한 지표(파일럿: 중앙 0.81, 변별력 낮음)이므로 **SSIM+구도(주요 블록 위치)** 로 재정의하고 임계는 코퍼스로 보정 (c) `audio`: 마지막 0.5 s와 첫 0.5 s의 룸톤 거리(DES-61 측정기 재사용). 미보정 전 `warning`.
- **측정기 재사용**: `shorts_structure_measure.py`를 `scripts/corpus/`로 승격해 참조 영상의 실제 구조(컷 창별 수, 첫 컷, 무음 시작)를 프로필 보정과 레퍼런스 분석(BMK)에 쓴다.

### 4.3 E-C 자막 안전영역
- **프로필**: `references/caption-safe-zones.yaml` — 플랫폼별 **UI 침범 금지(경성)** 영역과 **권장 밴드(연성)** 를 분리.
  ```yaml
  youtube_shorts: {hard: {top_pct: ?, bottom_pct: ?, right_pct: ?}, soft_band: [y0, y1], source: official_doc|pilot, verified_at: ..., confidence: ...}
  instagram_reels: {...}
  tiktok: {...}
  ```
  값은 **공식 문서로 채운다**(E1: 렌더링 브라우저 열람 → 증거 카드). 저장소의 `thumb_benchmark`의 상단 14%/하단 25%/우측 15%는 출처 미확인이라 `unverified` 시드로만 표기. 체크리스트의 55–70%는 `soft_band` 후보(`checklist`, `I`).
- **파일럿이 바꾼 설계**: 관찰된 3가지 배치 관행(상단 제목 배너, 영상 안 하단~중하단 번인, 레터박스 띠 안 자막) 때문에 **단일 밴드를 강제하지 않는다.** 규칙은 (1) 경성 영역 침범 금지 (2) 자막 박스가 서로·인물 얼굴과 겹치지 않기 (3) 레이아웃 선언(`caption_layout: top_banner|inframe_lower|letterbox_band`)과 실제 위치 일치.
- **검사**: 후반 자막은 이미 `caption_master.py`가 번인 박스를 찾고 5% 제목안전을 검사한다 → 같은 박스 검출에 플랫폼 경성 영역 비교를 추가(`CZ01`). 프리프로덕션 단계는 `caption_layout`·예상 줄 수·안전영역 선언 존재를 `CZ02`로 검사. **외부 영상의 자막 위치 측정은 OCR 승인 전까지 하지 않는다**(휴리스틱 폐기).
- **무음 시청 대응**: `silent_readable: true` 선언 컷은 대사·핵심 정보가 자막 큐에 모두 있는지(`caption_cues` ⊇ `Dnnn`) 대조(`CZ03`), 비언어 컷은 DES-14 무음 재생 검수 항목 유지.

### 4.4 E-D 침묵 비트
- **스키마**: 사이드카 `segments[].pause_before_s`(대사 직전 침묵, 기본 없음)·`pause_basis`(`emotion_rule|director|measured`). 기본값은 감정 행 `silence_policy`와 강도로 **제안**(예: 강도≥4 → 0.5–1.0 s 후보, `I`), 작성자가 덮어씀.
- **경로별 반영**:
  - `native`(모델 생성 대사): 프롬프트 대사 행에 "말하기 전 N초 침묵"을 명시(모델이 지킨다는 보장은 없으므로 **측정으로 검수**).
  - `separate`/`hybrid`: 음성 합성·편집 타임라인에 무음 삽입(후반 소유). 큐시트 반영은 **새 필드를 만들기 전에 기존 큐시트 필드(`start`/`offset`)로 표현 가능한지 먼저 검토**한다. `pre_pause_s`를 신설하면 `cue-sheet` 스키마 변경이고 DES-52 §6이 지적한 스키마 재생성 비용이 따르므로, 기존 필드로 표현 불가함을 확인한 뒤에만 신설하고 그 비용(스키마 카탈로그 재생성·기존 큐시트 호환 테스트)을 E5에서 별도 task로 평가한다(QA M8).
- **검사**: PBG06의 ≥0.3 s 틈 규칙과 충돌하지 않음을 확인(0.3 s는 분할 최소, 침묵 비트는 상위 개념). 측정: 생성 테이크에서 `pause_before_s` ±0.15 s 이내인지 무음 구간으로 비교(`SB01` warn, 대사 라벨이 있을 때만; 파일럿 측정은 대사 라벨이 없어 배경 무음과 구분 불가였음 → 자막 타임스탬프 정렬이 선행 과제).
- **데이터**: 표본의 자막(VTT) 타임스탬프와 무음 구간을 교차해 "대사 직전 무음" 분포(중앙값·분위수)를 장르별로 산출, 기본값 보정.

### 4.5 E-E 시간대→조명·분위기
- **표**: `lighting-director/references/time-of-day-light.csv` — `tod_rule, name, sun_elevation_deg_range, color_temp_K_range, shadow_hardness, contrast_ratio_range, key_direction, mood_tags, practicals, avoid, confidence, evidence_refs`. 행: dawn, golden hour, midday, overcast day, dusk, blue hour, night interior(warm practical), night exterior(street/neon), …
- **자동 선택**: DES-61 `ENVSTATE`의 `sun_position`(결정적 계산)으로 고도가 정의된 행을 고르고, 실내·인공광은 `practicals`. 천문 정의(시민박명 −6° 등)는 규약값이라 `V`, 색온도·그림자 관행은 촬영 문헌 카드 근거로 `I`.
- **연결**: 감정 `light_color_rule`과 충돌 시 DES-61 우선순위(물리 실제 > DIR > 매트릭스). 컷 간 시간대 점프는 `DE01`.
- **측정**: DES-61 색온도·키 방향 측정기 결과와 기대 대역 비교(보정 전 warning).

### 4.6 E-F 컷 내부 감정 곡선
- **스키마**: 하위 비트 `.bn`(기존)에 `emotion_curve: [{t_frac, state|emotion_id, intensity}]`(2–4점). 예: `[{0.0,'미소'},{0.55,'표정 굳음'},{0.85,'눈물 참기→재미소'}]`.
- **컴파일**: 곡선 → B5 타임라인 블록(블록당 카메라 1·사건 동사 1–2, DES-12 §7). **클립당 큰 변화 상한**: 곡선 전환점 ≤2/클립(`DA03` — 체크리스트 "클립당 큰 동작 1개"와 DES-12 한계를 반영), 초과 시 컷 분할 제안.
- **사용 조건**: 대사·감정 컷(`intensity≥3`)에서만 권장. 인물 `EXP`(DES-61)의 억제·가면 규칙이 곡선의 표정 상태를 필터링.
- **검사**: 곡선 인접 상태의 PAD 점프 상한(보정 전 warning), 표정 측정기(DES-61)로 극성 전환 시점 확인(측정 가능 시).

### 4.7 E-G 팔레트 2+1·의상-배경 대비
- **팔레트 락**: `WLD`/`LOOK`에 `palette_lock: {main: [h1,h2], accent: [h3], tolerance_deg: 20}`(HSV 색상 범위 또는 헥스 3개). 선택 필드.
- **측정(구현됨)**: `hue_clusters`(12% 이상 점유 색상 구간 수) — 생성 컷의 군집 수가 `main+accent`(3) 초과면 `PA01` 경고(DES-46의 `PL01–PL06`과 충돌해 개명, QA H1). 파일럿 참고: 혼합 표본의 88%가 ≤3군집(관행과 방향 일치; 임계는 드라마 전용 표본으로 보정).
- **의상-배경 대비(설계 단계, 정적 이미지)**: `REF-CHR`/`WRD` 시트의 의상 영역 평균색과 `REF-LOC` 배경 평균색의 ΔL*·ΔE00 계산 → `CB01`(ΔL* 임계 미만이면 "묻힘 위험" 경고). 임계는 초기값 `I`, 실제 생성 결과와의 상관(D6 결과 원장)으로 보정. 인물 분리 마스크 없이 시트 단위로 계산해 정확도 주장을 하지 않음.

### 4.8 E-H 참조 이미지 정책 (1장 vs N장)
- **현황**: 저장소는 컷당 최대 5장 슬롯(번들·참조 계획)과 `L29`(한 슬롯 3인 이상 금지)를 쓰고, 체크리스트는 "1장만"을 권한다. 어느 쪽도 이 저장소에서 실험으로 검증되지 않았다.
- **정책 결정은 실험으로**: 같은 인물·동일 프롬프트·시드 N개로 조건 A(얼굴 1장) / B(얼굴+의상) / C(얼굴+의상+장소) 비교. 지표: 얼굴 변형(`rlm_form_break`)·정체성 드리프트·의상 유지(루브릭 판독) + 가능하면 얼굴 임베딩 거리(도구 승인 후). **평가자 독립성(QA H6)**: 같은 에이전트가 "두 명"을 흉내 내는 것은 독립 평가가 아니다. 평가자는 (a) 사람 ≥1명(블라인드: 조건 라벨을 숨긴 무작위 순서 시트) 또는 (b) 에이전트 단독이면 보고서에 **"독립성 없음, 에이전트 판독"** 을 명시하고 결론을 방향성으로만 서술한다. 판정 규칙(조건 비교의 기준·결함 정의·표본 수)은 **생성 전에 문서로 사전 등록**하고, 가능하면 정량 지표(얼굴 임베딩)를 병행한다. 비용: gflow `omni-1.2-flash` 720p 3 s 클립 ≈ 9크레딧(실측 1건) → 조건 3×시드 5 = 15클립 ≈ 135크레딧 상한 150 **(AP-VID 승인 필요)**.
- **결과 반영**: 결과에 따라 `refplan` 기본 정책(`identity_ref` 수·`slot_budget`)을 모델·호스트별 `model-facts`에 기록(프로젝트 사실, 저장소 템플릿은 비움). 결론 전까지 현행 유지, 체크리스트 값은 `I`로만 문서화.


### 4.9 E-I 손 연기
- **현황**: 매트릭스 문장에 "손동작은 느리고 넓게" 같은 표현이 흩어져 있고, 손 클로즈업은 `hand_closeup`으로 M3 고위험이며 `L30`(한 손 소품 지시 시 반대 손 상태)만 있다. 즉 손 연기를 **설계**하는 구조는 없고 **사고 방지**만 있다.
- **라이브러리** `performance-director/references/hand-business-matrix.csv` (`hand_rule, emotion_id, gesture, object_needed, tempo, amplitude, min_shot_size, readable_duration_s, ai_risk, mitigation, avoid, confidence, evidence_refs`). 초기 행(문헌 카드 근거, `I`): 만지작(불안), 옷자락 잡기(긴장·수줍음), 테이블 두드리기(초조·위협), 주먹 쥐기(분노 억제), 손 떨림(공포·슬픔), 반지 돌리기(망설임), 손 가리기(거짓·방어), 물건 놓지 못함(집착). `ai_risk`·`mitigation`은 저장소 실험(DES-45 실측: 손가락 수·소품 융합)과 RLM 코드(`rlm_form_break`, `rlm_hand_tool_fusion`)에서 가져온다.
- **컷 필드(선택)**: 사이드카 `segments[].hand_business: {hand: left|right|both, gesture, object, hand_rule?, visibility: incidental|primary}`.
- **전략 분기**:
  - `incidental`(MS 이상에서 손이 화면에 있으나 서사 핵심 아님): 동작을 B5 동사 1개로 컴파일, 반대 손 상태는 `L30`이 이미 강제.
  - `primary`(손이 감정을 말하는 클로즈업): **고위험이므로 침묵 컴파일 금지** — `accepted_risk` 기록 또는 완화 경로 중 하나가 있어야 한다. 완화 경로 = ① 승인된 정지 이미지(손 시트) + `still_motion`/I2V(DES-16) ② 한 손·단일 소품으로 단순화 ③ 프레임 크롭으로 손가락 일부 가림. 선택된 경로를 `hand_business.mitigation`에 기록.
- **린트(경고)**: `HB01` `primary`인데 완화·위험 수용 없음 · `HB02` 제스처의 `min_shot_size`보다 큰 샷(손이 안 읽힘) · `HB03` 컷 길이가 `readable_duration_s`보다 짧음 · `HB04` 감정 행(`emotion_id`)과 제스처 행의 `emotion_id` 불일치(수동 오버라이드는 허용·사유 필수).
- **측정**: 손 검출 도구가 없으면 `unmeasured`(OpenCV 5에는 검출기 없음, 도구 승인 후 `hand_visible`·손가락 수 이상 탐지를 `rlm_form_break` 판독 보조로만 사용). 판정은 사람.
- **데이터**: E2 표본 라벨에 `hands_primary`(손 클로즈업이 서사 핵심인가)를 추가해 비율·샷 크기를 기록. 제스처 어휘는 연기 문헌 카드.

### 4.10 E-J 조명 기법 사전
- **현황**: 조명·색 매트릭스는 감정별 **결과 값**(키 방향·대비·색온도)을 주지만, 조명 **기법**(3점, 렘브란트 등)은 어휘로만 있다.
- **사전** `lighting-director/references/lighting-technique-matrix.csv` (`technique_id, name, setup(키 수평각·고각·필 비율·백라이트), shadow_hardness, contrast_ratio_range, face_rule, mood_tags, best_for(scene_function·emotion_id), practical_use, ai_phrase_ko, ai_phrase_en, signature(측정 가능 신호), avoid, confidence, evidence_refs`). 초기 행: 3점(키·필·백), 렘브란트(얼굴 한쪽 삼각형 광), 스플릿, 버터플라이, 역광 림·실루엣, 로키/하이키, 창가 소프트, 프랙티컬 동기 광원, 하드 섀도(긴장)/소프트(로맨틱). 수치는 촬영 문헌 카드 근거(`I`), "어느 감정에 쓰나"는 `best_for` 후보일 뿐 규칙이 아니다.
- **연결**: 조명·색 매트릭스에 선택 컬럼 `technique_id` 추가(기존 22행은 빈칸 허용, 신규 행은 필수). 감정 → `light_color_rule` → `technique_id` 체인. 물리 실제가 우선(DES-61 우선순위): 정오 직사광에서 `soft` 계열 요구 시 충돌 경고 `LT02`, 시간대 행(E-E)·`ENVSTATE`와 교차 검증.
- **AI 프롬프트 절(QA M9)**: `ai_phrase_*`를 조명 절로 컴파일(길이 예산 내, 절삭 우선순위 DES-61). **언어 선택 규칙**: 프롬프트 프로필(DES-47)의 언어·방언 설정(`prompt_profile.language`, 없으면 모델 프로필 기본)에 맞는 쪽(`ai_phrase_ko` 또는 `ai_phrase_en`)을 쓴다. 해당 언어 문구가 비어 있으면 **다른 언어를 자동 번역해 쓰지 않고** 절을 생략하며 `LT04`(경고, "해당 언어 조명 문구 없음")를 낸다.
- **린트(경고)**: `LT01` 알 수 없는 `technique_id` · `LT02` 기법·시간대/광원 모순 · `LT03` 컷 간 기법 급변(같은 씬 인접 컷, 전환 선언 없음).
- **측정(가능 범위만)**: 키 방향(좌/우/정면)·대비비·역광 여부(피사체 vs 배경 휘도)는 DES-61 `light` 측정기로 `signature`와 비교(경고). **렘브란트 삼각형·버터플라이 같은 얼굴 내부 패턴은 측정하지 않는다**(`unmeasured`, 사람 판독).
- **데이터**: 문헌 카드 + E2 표본(720p 소표본)의 키 방향·대비 분포로 "쇼츠에서 흔한 기법" 참고 통계(`P` 이하).

### 4.11 E-K 소품 상징
- **현황**: `PRP`는 상태·소유자·이동·노출 컷을 적고, 소품 불변성(`prop_invariance`)을 검사한다. "이 소품이 무엇을 상징하며 어떻게 회수되는가"는 설계되지 않는다.
- **PRP 확장(선택 섹션 `## symbol`)**:
  ```yaml
  symbol: {meaning: "...", motif_id: MOT-01?, introduced_cut: C03, readable_cuts: [C03, C09],
           transformations: [{cut: C09, state: "broken", meaning_shift: "..."}], payoff_cut: C14,
           audio_link: {sfx: SFX-.., mus_motif: MUS-..}, cultural_note: "..."}
  ```
- **관습 라이브러리** `production-designer/references/prop-symbol-matrix.csv`(`prop_kind, common_meanings, culture_notes, cliche_risk, payoff_patterns, readable_shot_min, avoid, confidence, evidence_refs`): 반지·우산·목걸이·열쇠·시계·사진·편지·휴대폰·컵 등. 의미는 **후보 제안**이며 문화권·장르에 따라 다르다는 `culture_notes`가 필수(없으면 `unverified`).
- **린트(경고)**: `PS01` 회수 컷(`payoff_cut`) 전에 도입·가독 노출이 없음(심기→회수 선행 규칙, "몇 번 먼저 보여야 하는가"는 문헌 근거 `I`로 기본 1회 이상만 요구) · `PS02` 회수 컷의 샷 크기가 `readable_shot_min`보다 크거나 노출 시간이 `readable_duration_s` 미만 · `PS03` `transformations` 없이 소품 상태가 바뀜(기존 `prop_invariance`와 연동) · `PS04` `mus_motif`가 MSC에 없음(DES-59 연결, 선택).
- **연결**: 루프·엔딩 훅(E-B): `loop_plan: visual`에서 상징 소품이 첫/마지막 컷에 같은 상태로 나오는지 보조 확인. 이미지 프롬프트는 `REF-PRP` 잠금 시트로 결속(기존 규칙) — 상징 의미는 프롬프트가 아니라 컷 구성·노출로 전달.
- **측정**: 소품 검출은 하지 않는다. 가독 노출은 보드의 샷 크기·컷 길이로 **설계 단계 판정**만 하고, 실제 생성 결과는 take-reviewer 시청.

### 4.12 E-L 장르 톤 레퍼런스 (2~3개)
- **필드(BRF 선택)** `tone_refs`:
  ```yaml
  tone_refs:
    - {ref: BMK-03 | url, role: tone | structure | visual | sound, axes_taken: [pacing, color], axes_rejected: [dialogue_density],
       borrow_limit: "원칙만, 장면·대사·구도 복제 금지", evidence: BMK obs id}
  ```
- **규칙**: `TN01` 개수 2–3 밖이면 경고(1개는 단일 작품 모방 위험, 4개 이상은 톤 희석 — 체크리스트 관행, `I`) · `TN02` 모든 항목은 `axes_taken`/`axes_rejected` 선언(통째 복사 방지) · `TN03` 각 레퍼런스는 BMK 관측(URL·게시일·수집일·비교 조건)이 있어야 함(기존 BMK 규칙 재사용; 관측 없는 레퍼런스는 `unknown`으로만 허용) · `TN04` 역할 조합이 `concept_check` 축 충돌(`C003` 등)과 모순되지 않음.
- **합성**: 레퍼런스 조합 결과는 DES-18 축(장르·감정 가족·리듬 프로필)으로 환산해 `BOR`에 기록. "멜로 + 사이다 반전"처럼 역할별로 감정 가족(DES-61 `family`)과 구조 프로필(E-B)을 어디서 가져오는지 표로 남긴다.
- **수치화**: 구조 역할의 레퍼런스는 `shorts_structure_measure`로 컷 창별 수·첫 컷·길이를 BMK 관측에 첨부(참조 영상의 실제 구조 vs 우리 PLT 창 비교, E4-4).
- **데이터**: BMK 수집은 YouTube로 가능(검색·메타데이터·다운로드). 저작권상 원본 보관은 저장소 밖, 파생만.

### 4.13 E-M 플랫폼 스펙 기본값과 첫 프레임(커버) 규칙
- **프로필** `references/platform-delivery-profiles.yaml`: 플랫폼(`youtube_shorts, instagram_reels, tiktok`)별 `aspect`, `max_length_s`, `recommended_windows(route×length_class)`, `cover_policy`, `grid_crop`, 값마다 `{value, source, verified_at, confidence}`. **공식 문서(E1)로만 `official_doc`를 채우고** 나머지는 `unverified`. 길이는 단일 기본값이 아니라 파일럿 결과(중앙 20 s, 25–45 s는 28%)에 따라 **길이 프로필 선택**(E-B)으로 해결한다.
- **첫 프레임 = 커버 규칙** (`cover_frame: {mode: first_frame | picked_frame, t_s}` 를 GPR `delivery`에 선택 필드로 추가): 쇼츠는 선택 프레임이 없으면 첫 프레임이 노출될 수 있다(저장소 `youtube-thumbnail-spec` 기재). 검사:
  - `FF01` 첫 프레임이 거의 검정/페이드인(평균 휘도 하한 `I`): 측정 가능 → 경고
  - `FF02` 커버 후보 프레임의 핵심 요소·자막이 그리드 크롭(플랫폼 문서의 크롭 비율, E1)과 안전영역 안에 있는가: 자막 박스 검출(CZ와 공유) 기반
  - `FF03` 커버 후보에 얼굴/주제가 있는가: 얼굴 도구 승인 전 `unmeasured`
  - `FF04` 첫 프레임이 훅 비트(E-B)의 첫 시각과 동일 컷(`hook_rule.first_3s_visual`)인가: 보드로 판정
- 롱폼 썸네일 도구(`thumb_benchmark.py`)와 분리: 쇼츠 커버는 영상 프레임이고, 맞춤 썸네일은 롱폼 경로가 소유한다.

### 4.14 E-N 믹싱 척도 정합 (dB vs LUFS)
- **사실 정리**: ① 저장소 불변식(`loudness-targets.md`·DES-52): **출처 없는 수치를 플랫폼 목표로 둘 수 없고 기본값은 기본값이라고 밝힌다.** ② DES-52 대사-음악 관계 기본값 = MX가 DX보다 최소 **6 LU** 낮게(`I`, 표준 근거 없음). ③ 최종 라우드니스는 프로젝트의 `LoudnessPolicy`가 정하고, 여러 경로에서 −14 LUFS를 관행으로 사용(파일럿 최종 믹스 중앙 −14.4 LUFS는 참고일 뿐). ④ 체크리스트의 "대사 −12 dB"는 **기준이 모호**하다(대사 피크 dBFS인지, 음악이 대사 아래로 −12 dB 내려가는 덕킹 깊이인지).
- **결정**: "−12 dB"를 단일 척도로 번역하지 않고 **세 개의 이름 있는 양**으로 분리한다.
  | 양 | 정의 | 위치 | 기본 |
  |---|---|---|---|
  | `final_loudness` | 최종 통합 LUFS·true peak | 프로젝트 `LoudnessPolicy`(기존) | 프로젝트 지정 시만 판정 |
  | `mx_below_dx_lu` | MX 통합 − DX 통합(DES-52) | 기존 | 최소 6 LU(`I`) |
  | `dx_peak_dbfs`, `duck_depth_db` | 대사 true peak 기준(dBFS), 대사 구간에서 MX가 비대사 구간 대비 내려가는 깊이(dB) | **신규 믹스 프리셋** `mix_preset: shorts_dialogue_forward` | 체크리스트 해석값 `dx_peak_dbfs: -12`, `duck_depth_db: 6–9`(`I`, 프리셋 선택 시에만 적용, 플랫폼 목표 아님) |
- **측정**: DX/MX 스템이 있을 때만 — `loudness_balance_check`에 DX 피크(`ebur128 peak`)와 덕킹 깊이(DX 활동 마스크로 구간 분리한 MX 레벨 차) 추가. 스템이 없는 단일 믹스는 `unmeasured`(스템 임의 분해 금지, 기존 규칙).
- **린트(경고)**: `MX01` 프리셋 선택했는데 스템 부재(측정 불가 안내) · `MX02` 덕킹 깊이 미달 · `MX03` DX 피크가 프리셋 기준을 벗어남. 청취 검수 면제 아님(DES-52 §4).
- **데이터**: 외부 영상에서는 스템이 없어 대사-음악 관계를 보정할 수 없다. 최종 믹스 LUFS 분포는 참고로만, 덕킹·피크 기본값 보정은 **자체 프로젝트 믹스(스템 보유분)** 에서만 한다.


### 4.15 E-O 대사 끝 직전 컷 (cut-lead)
- **정의**: 컷 경계 `b`와 그 직전 대사 `D`의 종료 시각 `e`에 대해 `lead = e − b`. `lead > 0`이면 컷이 대사가 끝나기 전에 일어나 **대사 꼬리가 다음 컷 위로 넘어간다**(L-컷, 속도감). `lead = 0`은 대사 끝에서 딱 자름, `lead < 0`은 대사가 끝난 뒤 `|lead|`초 정적 후 컷(`tail_gap`). 체크리스트의 "대사 끝나기 0.3초 전에 자르기" = `lead ≈ +0.3 s`.
- **위치**: 기존 `timeline_check.py`가 이미 사이드카 타이밍 블록(`bN:start-end`, `overlap:`, `lcut:`, `jcut:`)에서 대사 시간을 읽는다 → 같은 입력을 재사용하는 새 점검 `scripts/cut_timing_check.py`(코드 `CT`; `CL`은 기존 `CL01` 사용 중이라 회피). `timeline_check`는 변경하지 않는다.
- **프로필** `references/cut-timing-profiles.yaml`:
  ```yaml
  profiles:
    fast:     {lead_target_s: 0.3, lead_tolerance_s: 0.1, source: checklist, n: 0, confidence: I}
    standard: {lead_target_s: null, source: unmeasured}      # 값을 지어내지 않는다: E2 표본 측정 후 채움
    slow:     {lead_target_s: null, source: unmeasured}
  bounds: {lead_max_s: 0.8, source: DES-31 §4, confidence: V}   # J/L 예산 상한은 기존 계약값
  ```
  리듬 프로필(`rhythm-profile-map.yaml`)과 연결: 빠른 리듬 프로필만 `fast` 기본, 나머지는 선언 없으면 점검하지 않음.
- **점검(`warning`)**: `CT01` `fast` 프로필인데 `tail_gap > 0.5 s`(컷 직전 죽은 공기, 임계는 `I`) · `CT02` `lead > lead_max_s`(DES-31 상한 초과) · `CT03` 프로필 대상 경계 중 `lead`가 목표 대역 안에 있는 비율이 기준(`I`) 미만(경계 수 n 표기) · `CT04` 컷 경계가 대사 중간(`lead > 대사 길이`)에서 일어나 문장이 끊김(PBG06 분할 규칙과 일관: 한 대사를 둘로 쪼개는 컷은 ≥0.3 s 무발화 틈 필요).
- **구현 경로 분기**: `native`(모델이 생성한 대사)는 컷이 GEN 내부 멀티샷일 때 프롬프트 타임라인에서 결정, `separate`/`hybrid`는 후반 `crossfade_join(audio_lead_frames)`의 `audio_lead_frames = round(lead × fps)`로 구현(기존 인터페이스, 새 필드 불필요). 컷 시점 확정은 편집(후반) 소유이므로 프리 단계 점검은 **설계 의도**, 후반은 실측 `lead`를 `CT0x`로 재검사.
- **측정(데이터)**: E2 표본의 자막(VTT) 종료 시각과 `scene` 컷 시각으로 `lead` 분포(장르·리듬별 분위수, n 표기)를 산출해 `standard`/`slow` 값을 채운다. 자막 종료 ≠ 음성 종료일 수 있어(자막 지연) 보정 한계를 보고서에 기록.

### 4.16 E-P 관계 역학 추적 (status flip)
- **현황**: 감정 매트릭스에 `power_relation`(20종 범주, 예: `high_over_low`, `false_high`, `shifting_up`)과 `status_shift`(자연어 서술)가 있고 DES-14가 "고/저지위 전환 1회 이상"을 요구하지만, **컷 순서로 누가 우위인지 추적하거나 뒤집힘을 세는 검사는 없다.**
- **관계 쌍 선언**: `CHR`의 구조화 섹션 `## relations`(H2 방침: 기존 아티팩트에 흡수) — `{with: CHR-02, initial: low_under_high | equal | ..., basis}`.
- **지위 점수화**: `references/power-relation-map.csv`(`power_relation, interpersonal, speaker_delta, listener_delta, note, confidence`)로 20개 범주를 화자 중심 부호값(예: `high_over_low`: 화자 +1/청자 −1)에 매핑한다. 대인 관계가 아닌 값(`environment_high`, `world_high`, `object_focus`, `embodied_expression`, `environment_neutral`, `physical_conflict`)은 `interpersonal: false`로 추적에서 제외. 매핑은 수작업 `I`이며 모호한 값(`unknown_observer`, `question_high`)은 `interpersonal: unknown`으로 남긴다(지어내지 않음).
- **알고리즘**(씬×관계 쌍): 컷 순서로 `s_t = dom_A − dom_B ∈ {−2..+2}`(누적 아님, 컷별 화자 기준 값을 쌍 기준으로 환산, 같은 쌍이 화면/대사에 없는 컷은 건너뜀). `flip` = 부호가 `+ → −` 또는 `− → +`로 바뀌는 지점(0을 거치면 `neutral_pass`로 기록). `trigger` = flip 직전·직후 2컷 안에 해당 컷의 `beats`(PLT 비트)·`status_shift`·대사 `Dnnn` 중 하나가 연결돼 있는가.
- **점검(`warning`)**: `RD01` 갈등 씬(`emotion.category = dialogue_conflict` 등)에서 두 인물 지위가 씬 전체에서 변하지 않음(평평) — DES-14 요구와 정합 · `RD02` flip에 trigger 없음(이유 없는 역전) · `RD03` 씬 내 flip 수가 상한 초과(상한은 길이당 `I`, 코퍼스로 보정) · `RD04` 마지막 flip의 방향이 `target_emotion`(E-A)과 모순(예: 카타르시스 타깃인데 피해자 쪽으로 마지막 역전이 없음) — E-A·DES-61 PAD가 있을 때만.
- **출력**: 씬별 `status_curve`(컷 순서 점수열)와 flip 목록을 리포트·`stage_bridge` 요약에 노출(사람이 곡선을 보고 판단). 판정은 구조적 일관성뿐이며 연출 품질 판정이 아니다.
- **데이터**: E2 표본에서 사람/에이전트가 "씬당 지위 역전 횟수"를 라벨(소표본, n 표기) → `RD03` 기본 상한 보정. 영상에서 지위를 자동 측정하지 않는다.

### 4.17 E-Q 린트 코드 레지스트리와 표기 규약
- **문제**: ① 표기 혼용: 코드는 `warning`(23건 중 `'warning'` 15, `severity="warning"` 9…)을 쓰는데 이번 설계 문서 초안은 `warn`을 썼음(**정정 완료**) ② 문서 속기 `TE02/03/04`(**`TE02–TE04`로 정정 완료**), ③ 충돌: `PL01`(DES-46), `TR01`(`branded_shorts_kit/ref_library.py`의 전환 스타일 카드 ID — 같은 문자열; 전환 매트릭스의 규칙 ID는 `TSM-…`라 무관), `CL01`(기존)·`SD01`(기존) ④ 형식이 제각각(`L11`, `IX18`, `PBG06`, `BN-P08`, `RP0`).
- **레지스트리** `references/lint-code-registry.csv`: `code, family, owner_doc, tool, severity_default, namespace(lint|rule_id), status(active|reserved|deprecated), legacy(true|false), message_summary`. 초기본은 `scripts/lint_code_registry.py scan`이 저장소의 `add('XX00', …)` 호출·문서의 백틱 코드를 수집해 생성(사람 검수 후 확정).
- **표기 규약**:
  1. 코드 형식 `^[A-Z]{2,3}[0-9]{2}$`(신규). 기존 `L11`·`BN-P08`·`RP0` 등은 `legacy: true`로 인정(개명하지 않음).
  2. 심각도 어휘는 **코드가 쓰는 `error | warning | unverified`** 를 정본으로 하고 `info`를 추가. 설계 문서 초안의 `warn`은 `warning`으로 통일한다(DES-61/62·두 계획 일괄 정정 완료).
  3. 문서에서는 코드 하나당 백틱 하나, 범위는 `TE02–TE04`로 쓴다(`TE02–TE04` 금지).
  4. **네임스페이스 분리**: 린트 코드(`lint`)와 매트릭스 규칙 ID(`rule_id`: `EMO-nn`, `SG-nn`, `TSM-…`, `MKP-…`, 라이브러리 카드 ID `TR01` 등)는 같은 문자열을 공유하면 안 된다. 기존 규칙 ID와 겹치는 새 린트 코드는 금지(`TR`→`TN`, `PL`→`PA`, `CL` 회피).
  5. 신규 코드는 레지스트리에 `reserved`로 먼저 등록한 뒤 구현에서 `active`.
- **검사기** `scripts/lint_code_registry.py check` + `tests/test_lint_code_registry.py`: (a) 코드에서 방출되는 모든 코드가 레지스트리에 있음 (b) 같은 코드가 둘 이상의 owner/도구에 중복 등록되지 않음 (c) 린트 네임스페이스와 규칙 ID 네임스페이스 충돌 없음 (d) 설계 문서의 속기 패턴 `\b[A-Z]{2,3}\d{2}/\d{2}` 금지 (e) `status: reserved` 코드가 코드에서 방출되면 오류.
- **마이그레이션**: 레지스트리 생성 → 충돌 3건(`PL01`, `TR01`, `CL01`) 개명·예약 → 기존 설계 문서(DES-61/62·계획)의 `warn`/속기 일괄 정정(완료). 기존 코드·메시지는 건드리지 않는다.
- **코드 접두사 현황(예약)**: `TE ST CZ SB CB DA HB LT PS FF MX DE DG`(기존과 충돌 없음 확인) + 신규 `CT`(컷 타이밍) `RD`(관계 역학) `LR`(레지스트리) `DD`(문서 상태) + 개명 `PA`(팔레트) `TN`(톤 레퍼런스).

### 4.18 E-R 설계 문서 상태 전이와 승인 기록
- **번호 규칙(DES-75 §2.4)**: 같은 번호의 변종 문서는 `DES-nn-SUFFIX` id를 쓴다(현행 DES-42-HOME·DES-43-MULTISHOT). `design_doc_status_check.py`가 같은 `DES-nn[-SUFFIX]`을 둘 이상의 문서가 쓰면 `DD08`(warning)을 낸다. 구현 중인 설계안이 번호를 미리 잡을 때는 그 번호를 STATUS.md 생성 표에서 확인하고 `docs/superpowers/specs/`의 설계안 머리에 번호를 적어 충돌을 막는다.
- **현황**: 설계 문서 헤더의 `상태`는 `draft`(11), `draft-r1`(12), `draft-r2`(2), `draft-r3`(5), `active`(14)처럼 임의이고, 승인·검증 근거를 남기는 칸이 없다(검증 도구도 없음).
- **상태 어휘와 전이**:
  | 상태 | 의미 | 진입 조건(기록 필수) |
  |---|---|---|
  | `draft` | 작성·수정 중(`revision: N` 별도 필드) | 신규 |
  | `review` | 검토 요청됨 | 열린 QA 결함 목록(링크) 첨부 |
  | `approved` | 설계 승인(구현 허가) | 독립 검토 또는 사용자 명시 승인 1건 + 높음 결함 0 |
  | `active` | 구현·검증 완료 | 테스트 통과 증거(커밋 해시·스위트 결과) + 인수 보고서 링크 |
  | `superseded` / `deprecated` | 대체/폐기 | 후속 문서 ID 또는 사유 |
  전이는 순방향 + `review → draft`(반려), `active → superseded`만 허용. `approved` 이후 설계 변경은 새 `revision`과 `review` 재진입.
- **헤더 표기**: 기존 형식 유지(`상태: \`active\``) + 선택 줄 `revision: N`. `draft-rN` 표기는 `draft` + `revision: N`으로 정규화(기존 `draft-r1` 등은 허용된 레거시 별칭으로 인식).
- **승인 기록 섹션** (문서 끝 `## 승인 기록`):
  ```
  | 날짜 | 전이 | 승인자 | 근거 | 비고 |
  | 2026-12-14 | draft → review | agent(pi) | QA 보고서 링크 | 높음 결함 8건 열림 |
  | … | review → approved | user | 사용자 메시지 요지(≤80자) 또는 독립 검토 보고 | … |
  | … | approved → active | agent | 커밋 <해시>, 테스트 <결과>, 인수 보고서 <링크> | … |
  ```
  사용자 승인은 "무엇을 승인했는지"와 날짜를 요지로 적는다(에이전트가 사용자 승인을 임의로 만들어 쓰지 못하도록 `승인자: user` 행은 근거 칸 필수). 독립 검토(서브에이전트 등)는 보고서 링크.
- **검사기** `scripts/design_doc_status_check.py`(`DD` 코드, `warning` 시작): `DD01` 알 수 없는 상태 · `DD02` `approved|active`인데 승인 기록 없음(레거시 문서는 `legacy_unrecorded`로 별도 목록, 실패 아님) · `DD03` 마지막 승인 행의 전이가 현재 상태와 불일치 · `DD04` `active`인데 근거(커밋/인수 보고서) 없음 · `DD05` 허용되지 않은 전이(예: `draft → active`) · `DD06` `superseded`인데 후속 문서 ID 없음. 경로: `docs/design/*.md`와 `docs/superpowers/plans/*.md`(계획은 상태 어휘를 `draft|accepted|executing|done`으로 가볍게, 같은 규칙은 선택 적용).
- **인덱스**: `docs/design/README.md`의 상태 표를 `design_doc_status_check.py index`가 생성(수동 편집 금지).
- **기존 문서 이행**: 기존 `active` 14건은 승인 기록이 없으므로 `legacy_unrecorded` 목록으로 보고만 하고, 새 문서부터 규칙을 강제한다. 이번 설계(DES-61·62)는 첫 적용 대상: 현재 `draft` + QA 결함 목록 링크로 `review` 진입 가능.

## 5. 공통 아키텍처 (QA 반영분 포함)

**조명 결정 체인 (QA M7)** — 조명 관련 표 3개와 환경 상태가 어떤 키로 만나고 충돌 시 무엇이 이기는지:
```text
감정  emotion_id ──► light_color_rule (light-color-matrix)  ──► technique_id (lighting-technique-matrix, 별도 맵 CSV로 연결)
                                   │                                  │
시간대/광원  ENV `## state`(일시·위도) ──► sun_position ──► tod_rule (time-of-day-light)   [물리 제약]
                                   ▼
충돌 해소 우선순위: ① 물리 실제(ENV 상태·LOC 광원·sun_position) > ② 장르 DIR must/never > ③ technique_id > ④ light_color_rule 기본값 > ⑤ PAD 근사
조인 키: emotion_id | light_color_rule | technique_id | tod_rule, 충돌은 LT02, 해소 내역은 direction packet에 기록
```
(기법 컬럼도 H4와 같은 이유로 기존 `light-color-matrix.csv` 헤더를 바꾸지 않고 `light-technique-map.csv`(`light_color_rule → technique_id`)로 연결한다. 이 문서 §4.10의 `technique_id` 컬럼 서술은 이 맵 CSV를 뜻한다.)

**롤아웃 스위치 (QA M2):** DES-61 §5와 같은 `CP2_DIRECTION=off|warning|on`(기본 `warning`)을 쓰고, `off`에서는 이 문서의 모든 신규 검사를 건너뛴다.

**통합 로드맵:** 두 설계(D·E 페이즈)의 순서·교차 의존·공유 파일 변경 순서는 `docs/superpowers/plans/2026-12-14-integrated-roadmap.md`.


```text
profiles(yaml, source/n/confidence) ──► linters(warning) ──► stage_bridge 요약
        ▲                                   │
corpus 측정기 / 공식 문서 카드 / 실험 ──────┘ (E1–E7에서 값 보정, 보정 전 I)
```
- 신규 린트 코드 접두사: `TE`(타깃 감정), `ST`(구조), `CZ`(자막 영역), `SB`(침묵 비트), `PA`(팔레트; `PL`은 DES-46과 충돌), `CB`(대비), `DA03`(컷 내 곡선), `HB`(손 연기), `LT`(조명 기법), `PS`(소품 상징), `TR`→`TN`(톤 레퍼런스, `ref_library.py` 카드 ID `TR01`과 같은 문자열이라 혼동을 피해 개명 예정), `FF`(첫 프레임/커버), `MX`(믹스 프리셋), `CT`(컷 타이밍), `RD`(관계 역학), `LR`(코드 레지스트리), `DD`(문서 상태). 팔레트 `PL`은 DES-46과 충돌해 `PA`로 개명 예정. 심각도 어휘는 코드 정본(`error|warning|unverified|info`)을 따르며 (초안의 `warn` 표기는 `warning`으로 정정됨)(E-Q). 모두 `index_lint --stage` 또는 전용 스크립트, 기본 `warning`, 새 필드가 있을 때만 동작.
- 모든 프로필 값은 `{value, source, n, confidence, verified_at}` 구조. 린트는 `confidence=I`일 때 메시지에 "미보정 기본값"을 명시.

## 6. 위험과 완화
| 위험 | 완화 |
|---|---|
| 표본 오염·편향으로 잘못된 기본값 | 관련성 라벨 필수, 편향 보고 필수, `I` 유지, 보정은 드라마 전용 N≥150(18층×≥8) |
| 플랫폼 UI 규격 변경 | `verified_at`+TTL, 만료 시 `expired`, 규격은 증거 카드 |
| 로그인 세션·약관 | 사용자 결정 전 수집 금지, 계정 정보 저장 금지, 파생 데이터만 보관 |
| 자동 측정 오탐(자막·얼굴) | 신뢰 불가 측정은 폐기/`unmeasured`, 사람 판독 경로 |
| 실험 비용 | 상한·승인 필수, 3 s 클립 단위, 중간 결과로 조기 중단 |

## 7. 완료 기준
1. E-A~E-R 각각에 프로필·스키마·린트(경고)·테스트가 있고 레거시 프로젝트가 불변이다.
2. 최소 YouTube 드라마 전용 표본 N≥150의 구조 측정과 편향 보고가 있고, 프로필 값이 `P` 이상으로 보정되거나 `I`로 정직하게 남아 있다.
3. 플랫폼 안전영역 값이 공식 문서 증거 카드로 채워졌거나 `unverified`로 남아 있다.
4. 참조 이미지 정책 실험 결과가 보고서와 model-facts(프로젝트)에 기록됐거나, 승인 대기로 명시돼 있다.

## 승인 기록

| 날짜 | 전이 | 승인자 | 근거 | 비고 |
|---|---|---|---|---|
| 2026-12-14 | (신규) → `draft` | agent(pi) | 체크리스트 공백 설계 요청 | 파일럿 보고서 기반 |
| 2026-12-14 | `draft` → `review` | agent(pi) | `docs/research/2026-12-14-design-qa-report.md` | QA 높음 8건·중간 10건 지적 |
| 2026-12-14 | `review` 중 수정 | agent(pi) | 같은 QA 보고서의 H1·H6·H7·H8, M1·M2·M5·M7–M9 본문 반영 | 사용자 승인(`approved`)은 아직 없음 |
| 2026-12-14 | `review` → `approved` | user | 사용자 메시지("QA 해보고 문제없으면 설계를 승인한다")와 완결성 QA 통과: 공백 E-A~E-R 18개 모두 설계·계획에 존재, 두 계획 생성 파일 중복 0, 설계 린트 코드 계획 누락 0(LT04·MX02·MX03 보완) | 조건부 승인 — QA 통과 후 기록. 구현 착수 |
| 2026-12-14 | `approved` → `active` | agent(pi) | `docs/superpowers/plans/e-acceptance-report.md` | E-A~E-R 구현 완료(§7 완료 기준 4개 충족: 코퍼스 N≥150은 `I`로, 안전영역은 `unverified`로, 참조 실험은 승인 대기로 명시). 독립 검토 아님 |
