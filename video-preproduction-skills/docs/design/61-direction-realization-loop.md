# 61 — 연출 실현 폐루프 (Direction Realization Loop)

- 문서 ID: `DES-61` · 상태: `active` (2026-12-14 설계·구현, 2026-12-15 실제 생성 파일럿 2컷 완료: 인수 보고서 `docs/superpowers/plans/d7-acceptance-report.md`, 라벨 데이터 전까지 모든 규칙은 `I`) · 작성일: 2026-12-14
- 상위/연계: [DES-58](58-direction-matching-layer.md) · [DES-57](57-emotion-direction-thread-and-previs-grammar-check.md) · [DES-59](59-music-score-map-and-score-audit.md) · [DES-52](52-loudness-stem-balance-measurement.md) · [DES-48](48-continuity-seam-and-jump-cut-mitigation.md) · [DES-21](21-genre-reference-corpus-pipeline.md) · [DES-20](20-genre-direction-rag.md) · [DES-14](14-nonverbal-visual-storytelling-contract.md)
- 작업지시서: `docs/superpowers/plans/2026-12-14-direction-realization-loop-phases.md` (D0–D7)

## 1. 문제 (2026-12-14 코드 조사로 확인된 사실)

DES-58은 감정·조명·분장·배경 인물·사운드·전환·훅의 **지식(CSV 7종)** 을 만들었다. 그러나 그 지식은 파이프라인에서 닫힌 고리를 이루지 못한다.

| # | 결함 | 증거 |
|---|---|---|
| G1 | **소비 없음.** `emotion_id`·`sound_rule`·`light_color_rule`·`makeup_rule`·`extras_rule`은 `index_lint.py`(ID 존재 검사)와 `direction_matrix.py`에서만 쓰인다. `compile-cut` 패킷은 사람이 CLI로 부를 때만 존재하고 프롬프트 컴파일·GMF·production·post 어디도 읽지 않는다 | `rg emotion_id/sound_rule/light_color_rule --glob '*.py'` |
| G2 | **선택 사항.** 컬럼이 비면 검사가 전혀 돌지 않는다. 감정 레이어를 통째로 건너뛰어도 통과한다 | `index_lint.py` `DIRECTION_FIELDS` 분기 |
| G3 | **폐루프 없음.** 지시한 감정·조명·사운드가 생성물에 구현됐는지 기계가 재는 것은 previs 기하(`emotion_check`)뿐이다. 나머지는 사람 시청(RLM 코드) | take-reviewer SKILL, `realism-defects.md` |
| G4 | **사운드 이원화.** `sound-emotion-matrix`와 `score_map`(MSC)이 연결돼 있지 않다 | `score_map.py`의 `sound_rule`/`emotion_id` 참조 0건 |
| G5 | **감정 어휘 편향.** 22행이 shot-grammar SG-01~22에 1:1 결속, 권력관계·복수 드라마 중심. 코미디·경이·혐오·호러식 공포·향수·자부심·질투·죄책감·감사 없음. 강도 2–5(1 없음), 감정 아크·혼합 감정 구조 없음 | `emotion-direction-matrix.csv` 22행 |
| G6 | **인물·환경 상태 구조 부재.** 인물별 감정 반응 기준선 필드 없음, 날씨·시간대·젖음·조명 방향의 컷 간 상태 추적 없음, 공간 음향(잔향) 설계 없음 | `character-designer`·`world-designer` SKILL, 매트릭스 구성 |
| G7 | **근거 등급 전부 `I`.** 모든 행이 관행 기반(`confidence: I`), 효과 검증 0 | 매트릭스 CSV 전수 |

## 2. 결정

> 지식을 더 쌓기 전에 **고리부터 닫는다**: *의도 → 컴파일 → 생성 입력 → 측정 → 비교 → 학습*.
> 새 지식은 출처 있는 증거 카드로만 들어오고, 가설(`I`)은 측정 데이터가 쌓여야만 `P`·`V`로 승격한다.

여섯 층으로 나눈다. 각 층은 독립 테스트 가능하고, 앞 층이 없어도 기존 동작은 바뀌지 않는다(옵트인 → 경로별 필수화).

```text
L0 증거 수집   출처 카드(evidence card) + 라이선스 경계        D0
L1 스키마 v2   감정 가족·PAD 맵(별도 CSV)·강도1·혼합·아크, 인물 EXP(CHR 섹션), 환경 상태(ENV 섹션), 공간음향(LOC 섹션)   D1·D2
L2 컴파일러    direction_compile: 컷 → 부서별 "연출 절(clause)" → VPR/IPR/MSC/그레이드 의도   D3
L3 측정기      take-observations: 표정·조명방향·색·사운드·룸톤·군중 측정   D4
L4 비교·리뷰   expectations vs observations → 불일치 코드(advisory→보정 후 gate)   D5
L5 학습       outcome ledger → I→P→V 승격(순열·FWER, DES-21 재사용)   D6
```

원칙:
1. **측정할 수 없는 규칙은 `unmeasured`로 표시하고 사람 검수로 남긴다.** 측정 가능한 것만 기계 판정으로 올린다(정직한 경계).
2. **임계값은 추정하지 않는다.** 보정 전(D6 전)에는 모든 기계 불일치가 `warning`이며 reject하지 않는다.
3. **물리적 실제 > 사용자 DIR `must` > 매트릭스 기본값.** (기존 lighting-director 규칙의 일반화)
4. **출처 원문을 복사하지 않는다.** 결정 규칙·수치·페이지 메모와 링크만(기존 `knowledge-source-registry` 경계).
5. 비용·외부 호출·데이터셋 내려받기는 기존 승인 게이트(G-DL, G-VIS, AP-VID)를 따른다.

## 3. L0 — 자료 출처와 수집 방법 (D0)

### 3.1 수집 단위: 증거 카드
기존 `knowledge-source-registry.csv`(출처 25행)는 **출처 목록**일 뿐 결정 규칙 단위가 아니다. 새로 `references/evidence-cards/<domain>/<SRC>-<nn>.yaml`을 둔다.

```yaml
card_id: EV-AFFECT-0007
source_id: SRC-RUSSELL-CIRCUMPLEX        # registry 행
claim: "정서는 valence×arousal 평면에 배치할 수 있다"      # 원문이 아닌 요약
kind: model | measured_range | craft_rule | case          # 근거 종류
parameters: {valence: [-1,1], arousal: [-1,1]}
locator: "p.1161 Fig.1"                                    # 페이지/절/타임코드 메모
transfer_risk: "자기보고·서구 표본. 영상 연출 규칙으로 직접 환산하지 않는다"
license_boundary: "원문 복사 금지, 요약+링크"
status: unverified | read | cross_checked
```

### 3.2 출처 후보 (영역별)
> **주의:** 아래는 실무·학계에서 알려진 문헌·데이터셋 *후보*이며, 제가 이번 설계에서 URL·라이선스·접근 조건을 확인하지 않았다. 레지스트리에 `access: unverified`, `last_checked` 공란으로 들어가고, **D0에서 접근·라이선스를 확인한 뒤에만** 카드를 만든다(미확인 항목을 근거로 규칙을 만들지 않는다).

| 영역 | 출처 후보 | 가져올 것 (결정 규칙 단위) | 한계 |
|---|---|---|---|
| 감정 분류 | Cowen & Keltner(2017, PNAS) 27 정서 범주; Plutchik 감정환; Russell(1980) circumplex; Mehrabian PAD | 감정 가족 목록, valence/arousal/dominance 좌표 | 자기보고·서구 표본. 영상 연출 효과 아님 |
| 표정 | Ekman & Friesen FACS(액션 유닛); Jack 외(2012) 표정의 문화 차이; Matsumoto 표시 규칙 | 감정별 AU 조합, 문화권별 강조 차이 | 연기 표정 ≠ 자연 표정 |
| 신체·거리 | Hall *The Hidden Dimension*(근접학); Laban 노력 요소(무게·시간·공간·흐름) | 사회적 거리 구간, 동작 질감 어휘 | 문화 편차 |
| 감정 조절(인물 기준선) | Gross(1998) 정서 조절 과정 모형(억제·재평가); 표시 규칙(Ekman & Friesen 1969) | 인물별 `regulation_style`·누출(leak) 채널 | 심리모형, 연출 직접 근거 아님 |
| 영화 감정 데이터 | LIRIS-ACCEDE, MediaEval Predicting Media Affect | 영상 클립별 valence/arousal 주석 → 측정기 보정 | 라이선스·접근 확인 필수, 장르 편향 |
| 경이·공포 | Keltner & Haidt(2003) awe; Carroll *Philosophy of Horror* | 경이(압도적 규모+조절 필요), 공포/혐오 구분 근거 | 이론서, 수치 없음 |
| 사운드 연출 | Chion *Audio-Vision*; Murch "Dense Clarity–Clear Density"; 이미 등록된 Sonnenschein·Farnell·Viers | 소리-화면 관계(동기·반진술), 레이어 밀도 규칙 | 서술형, 수치화는 우리가 정의 |
| 음악-정서 | Juslin & Laukka(2003), Juslin & Västfjäll(2008) | 템포·모드·음색 ↔ valence/arousal 경향 | 청취 실험 기반, 서구 |
| 음원·IR | Freesound CC0 부분집합(기존 `media-source-registry`), FSD50K, OpenAIR 임펄스 응답, EchoThief | 공간 잔향 IR, 폴리 소스 | 항목별 라이선스 검증 필수(`media-source-registry` 스키마 사용) |
| 조명·색 | 이미 등록된 Brown·van Hurkman; Albers *Interaction of Color*; Valdez & Mehrabian(1994) 색-정서 | 색온도·대비 관행, 색-정서 경향 | 효과 크기 작고 문화 의존 → 최대 `P` |
| 환경·군중 | Hall; Whyte *Social Life of Small Urban Spaces*; Gehl *Life Between Buildings* | 군중 밀도·동선·시선 관습 | 도시 관찰 연구 → 영상 환산은 가설(`I`) |
| 시간·광원 계산 | NOAA/Meeus 태양 위치 알고리즘(결정적 계산) | 일시·위도 → 태양 방위·고도 → 키 방향·색온도 대역 | 수학적으로 정확, 색온도 대역표는 Brown 등으로 채움 |
| 장르·문화 관습 | **자체 코퍼스**(DES-21: flucto + 비전 판독 + 순열 검정), 기존 `culture_style.*` 카드 | 코미디·호러·경이·향수 장르의 판별 특징, 한국/일본/서구 관습 차이 | 표본 크기·생존자 편향(DES-21 교훈) |
| **자체 결과 데이터** | take-reviewer 판정, `production_journal`(DES-44), 채널 분석(`SRC-YT-ANALYTICS-SELF`) | 의도 vs 실제 결과 쌍 — `V` 승격의 유일한 근거 | 표본 축적 필요 |

### 3.3 수집 절차 (D0)
1. 후보를 `knowledge-source-registry.csv`에 `access=unverified`로 추가 → 접근 가능성·라이선스를 **사람이 확인**하고 `last_checked`·`license_boundary` 기입(음원·IR은 `media-source-registry.csv` 스키마).
2. 책·논문: 읽고 **카드로 요약**(claim·parameters·locator·transfer_risk). 원문 복사 금지. 카드 1장당 규칙 1개.
3. 데이터셋: 내려받기는 **G-DL 승인** 뒤. 파생(좌표·통계)만 저장소에 두고 원본은 `~/Documents/research/`(DES-21 원칙 5).
4. 자체 코퍼스: DES-21 파이프라인(웨이브)으로 코미디·호러·경이·향수·한국/일본/서구 연기 관습 표본(장르당 15편+, 상위·하위·사람 제작 층화)을 판독·집계. n이 작으면 판별 특징을 `P` 이하로 둔다.
5. 카드 → 매트릭스 행 승격 규칙: 행의 `evidence_refs`에 카드 ID, `confidence`는 출처 종류로 시작(`model`/`craft_rule`=`I`, 코퍼스 반복=`P`), **`V`는 L5 결과로만**.

## 4. L1 — 스키마 v2 (D1·D2)

### 4.1 감정 가족·PAD 맵 (`emotion-family-map.csv`, 기존 CSV 헤더 불변) — QA H4 반영
- **왜 별도 파일인가**: `direction_matrix.validate`는 각 CSV의 헤더가 `MATRIX_SPECS[...]["fields"]`와 **완전히 같아야** 통과한다(`headers != spec["fields"]`). 기존 감정·조명·사운드 등 7개 CSV에 컬럼을 추가하면 검증기·템플릿·테스트·SKILL이 한꺼번에 깨진다. 그래서 **기존 CSV 헤더는 건드리지 않고**, 새 속성은 `emotion_id`를 조인 키로 가진 별도 파일에 둔다.
- **새 파일** `performance-director/references/emotion-family-map.csv` (`emotion_id, family, pad_v, pad_a, pad_d, intensity_levels, blend_with, culture_notes, family_evidence, confidence, evidence_refs`):

| 컬럼 | 의미 |
|---|---|
| `family` | 감정 가족: `anger, fear, sadness, joy, awe, disgust, shame_guilt, pride, love_longing, humor, calm, neutral` |
| `pad_v, pad_a, pad_d` | Mehrabian PAD 좌표(−1~1). 연속 파라미터 매핑과 최근접 검색의 키 |
| `intensity_levels` | 허용 강도(`1..5`, 1=미세·표정 한 채널) |
| `blend_with` | 자주 섞이는 감정 ID(예: 향수=슬픔+설렘) |
| `culture_notes` | 문화권별 표정·거리 차이 메모(근거 카드 ID 필수) |
| `family_evidence` | 가족 분류 근거 카드 |

- **검증기 확장**: `direction_matrix.py`에 `family_map` 섹션(헤더 완전 일치 + 조인 검사)을 **추가**한다: 모든 `emotion_id`가 맵에 정확히 1행, 맵에 고아 없음, `family`·PAD 범위·`family_evidence`(D0 카드 ID) 검증. 기존 7개 섹션의 스펙과 동작은 변경하지 않는다.
- **새 감정 행은 기존 CSV에 같은 헤더로 추가(append-only)**: 유머(상황·아이러니·슬랩스틱 타이밍), 경이(규모·정적·느린 푸시), 호러 공포(예기·정적·부재), 혐오, 향수, 자부심, 질투, 죄책감·후회, 감사, 그리고 기존 행의 **강도 1** 변형(`intensity=1` 행). 각 새 행은 매트릭스 6종의 연결 규칙(sound/light/makeup/extras/transition/hook)이 **모두** 있어야 `validate`를 통과한다(고아 행 금지). 기존 22행의 바이트는 테스트로 고정한다.

### 4.2 연속 파라미터 매핑 (규칙이 없는 감정·혼합 감정의 대체 경로)
행이 정확히 없을 때 침묵 실패 대신 PAD 좌표로 근사한다. 초기 매핑 함수는 **가설(`I`)** 이며 `references/pad-mappings.yaml`에 수치와 근거 카드 ID를 둔다.

```text
arousal    → contrast_ratio ↑, cut_rate ↑, music tempo ↑, motion energy ↑, SFX density ↑
valence    → color_temp warm↔cool, saturation, music mode(major/minor 경향), 미소/찡그림 방향
dominance  → camera height/angle(low=강함), shot size(tight=압박/친밀), 인물 거리(proxemics), 화면 점유율
```
알고리즘: `nearest_rows(pad, k=2)` → 거리 가중 평균으로 수치 파라미터(contrast, tempo band, density) 보간, 범주형(규칙 ID)은 최근접 행의 것을 채택하고 `approximated: true`와 사용한 행·거리를 기록. 근사 결과는 항상 `warning`으로 표시해 사람이 확인하게 한다.

### 4.3 감정 아크 (컷 간 변화)
- 보드에 `emotion_id`가 연속될 때 컷 순서로 강도·PAD 곡선을 만든다.
- 규칙: `|Δintensity| ≥ 2` 또는 valence 부호 반전인데 `transition_rule`이 없으면 `DA01` 경고(DES-48 "감정 톤 급변" 행으로 연결).
- 씬 단위 `arc_shape`(`rise|fall|wave|plateau|snap`)를 선택 필드로 두고, 곡선과 불일치하면 `DA02` 경고.

### 4.4 인물 표현 프로필 `EXP-nn` (character-designer 소유)
CHR 바이블에 구조화 섹션 `## expression-profile`(JSON 코드블록)을 추가한다.

```json
{
  "baseline_pad": {"v": -0.1, "a": 0.2, "d": 0.4},
  "regulation_style": "suppress",          // suppress | reappraise | amplify | mask
  "display_context": {"public": "mask", "private": "leak", "superior": "suppress"},
  "tells": [{"channel": "jaw", "trigger": "anger", "amplitude": 0.3}],
  "onset_s": 0.4, "decay_s": 1.5,
  "forbidden_expressions": ["broad_smile_in_threat"]
}
```
컴파일 규칙: 감정 행의 `facial_action`/`body_action`에 `regulation_style`을 적용한다 — `suppress`면 지배 표현의 진폭을 낮추고 `tells` 채널에만 누출을 남긴다; `mask`면 `display_context`의 표면 표정+누출 1채널; `amplify`는 그대로. `forbidden_expressions`는 `never` 절로 승격한다. 기존 `typology_mode`(MBTI/에니어그램) 렌즈는 유지하되 EXP 필드의 입력 참고로만 쓴다.

### 4.5 환경 상태 — 기존 `ENV-nn` 아티팩트의 `## state` 섹션 (QA H2 반영)
`ENV-nn`(시간·계절·날씨·시정, production-designer, P2)은 이미 원장 접두사·단계(`stage_gate.PREFIX_STAGE`)·템플릿(`ENV-template.md`)이 있다. 상태를 독립 JSON(`04_board/envstate/`)으로 따로 두면 미등록 경고·낡음(stale) 감지·"원장은 감독만 쓴다" 경계를 우회하므로, **`ENV-nn` 문서 안의 `## state` JSON 블록**으로 둔다. 컷은 이미 `location` 컬럼(`LOC/SET/ENV` 핀)으로 ENV를 참조하고 씬은 `scene` 컬럼으로 묶인다. 블록 내용:

```json
{"scene": "S01", "date": "2026-10-03", "local_time": "17:40", "latitude": 37.5,
 "weather": {"state": "overcast", "since_local": "16:00"},
 "wetness": {"surface": "wet", "dry_after_min": 90, "last_rain_local": "16:30"},
 "practicals": [{"id": "desk_lamp", "on": true}],
 "crowd": {"density_curve": [[0, 0.2], [30, 0.6]]},
 "sun": null}
```
- `sun`은 `sun_position.py`(Meeus 결정적 계산)가 일시·위도로 방위·고도를 채우고 `key_direction`·색온도 대역 후보를 만든다(대역표는 D0 카드 `EV-LIGHT-*`).
- 컷 간 검사: 같은 씬 인접 컷의 **ENV 핀이 같거나 다른 ENV의 `## state`가** `weather`·`wetness`·`practicals`·태양 방위를 바꾸면 `transition`/시간경과 선언이 없을 때 `DE01` 경고. 젖음은 `dry_after_min`로 시간 경과와 모순 검사(`DE02`).
- 컴파일: 상태 → 환경 절("overcast, wet pavement, no hard shadows"), 사운드에는 우천·젖은 노면 보행 폴리 힌트.

### 4.6 공간 음향 — 기존 `LOC-nn` 아티팩트의 `## acoustic` 섹션 (QA H2 반영)
`LOC-nn`(장소, production-designer·sound-designer 협업)의 구조화 섹션 `## acoustic`에 둔다(독립 파일·신규 접두사 없음). 항목: `rt60_class(dry<0.3s | room 0.3–0.8s | hall>1.2s)`, `noise_floor_layer`(룸톤 ID), `ir_candidate`(OpenAIR/EchoThief 항목, 라이선스 검증된 것만), `interior|exterior`, `speaker_distance_to_mic`. 컷의 샷 크기에서 마이크 거리 추정(클로즈=가까움)해 직접음/잔향 비율 힌트를 만든다. 컷 경계에서 `acoustic_profile`이 바뀌면 전환 매트릭스 "룸톤/공간음 단절" 규칙으로 연결한다.

### 4.7 폴리 맵
`sidecar.shots[].segments[]`의 동작(걷기·문·접촉·소품)을 `foley_cues[]`(`t_offset`, `surface`, `weight`, `source_id`)로 컴파일한다(`separate`/`hybrid` 경로 전용; `native`는 모델 생성음 검수만). 소스는 `media-source-registry`의 SFX 항목(라이선스 확인분).

## 5. L2 — 컴파일러 (D3)

`scripts/direction_compile.py` (기존 `direction_matrix.compile_cut`을 확장·재사용):

```text
compile(project) -> 04_board/direction/direction-packet-v1.json  (컷별)
  입력: 보드 행(emotion_id|emotion_tag|blend|arc), EXP(인물), ENVSTATE, ACOUSTIC, DIR(장르 must/never), 모델 프로필
  처리(컷마다, 순서 고정):
    1. emotion row 해석: 정확한 emotion_id → 없으면 emotion_tag로 suggest → 없으면 PAD 근사(4.2) [approximated 표시]
    2. EXP 적용(4.4): 인물별 표현 절
    3. 부서 절 생성: camera(sg_rule) · light(light_color_rule+ENVSTATE sun) · makeup · extras · sound(sound_rule+ACOUSTIC+foley) · transition
    4. 충돌 해소: 물리 실제(ENVSTATE/LOC) > DIR must/never > 매트릭스 기본값 > PAD 근사. 해소 내역 기록
    5. 프롬프트 예산 배분: 프로필 `max_prompt_chars`에서 감정 절에 상한(기본 25%), 우선순위 camera>expression>light>env>makeup
    6. 출력: clauses{dept: {text, source_rule, evidence_refs, confidence, approximated}} + expectations(5절 참조)
```
주입 지점(모두 **기존 파일에 절을 덧붙이는 방식**, 사람이 쓴 VPR 원문은 건드리지 않음):
- VPR 사이드카에 `direction_clauses`·`direction_packet_sha256` 필드 → `cp2/prompt_compile.py`가 B-블록(표정·조명·환경·사운드 행)에 컴파일. **GMF 스키마(`GmfGen`)는 변경하지 않는다(QA H3):** `GmfGen`은 선택 필드를 `null`로 직렬화하므로 필드를 추가하면 재동결 시 매니페스트 바이트가 바뀐다. 대신 사이드카는 이미 `map_sha256`으로 동결되므로 `direction_packet_sha256`이 사이드카 안에 있으면 자동으로 동결되고, `verify_gmf`가 **패킷 파일의 실제 해시를 사이드카 값과 추가로 대조**한다(DES-37 원칙: 승인된 바이트만 전송).
- 이미지 프롬프트(IPR): 조명·분장·환경 절.
- `score_map.py`: `sound_rule` → MSC 초안(`draft-from-direction`): `music_function/density/ducking/silence` → `MUS` 큐 필드 초안. **초안은 sound-designer 확정 전 `status: draft`**(DES-60 spec_draft와 같은 경계).
- 후반(QA H5): `grade-intent-v1.json`(`color_temp`, `palette_role`, `contrast_ratio`, `saturation`)은 **메인 후반 경로에서는 `postproduction`의 브리프 선택 필드 `grade_intent`로 전달**하고, 색 변경은 `EditAuthority.allowed_changes`에 색 항목이 있을 때만 적용한다(권한이 없으면 무시하고 "권한 없음"으로 보고). `scripts/color_grade.py`는 리믹스·광고·코드모션 등 이 도구를 이미 쓰는 **라우트 한정**으로만 `grade-intent`를 타깃으로 읽는다.

게이트(경로별 필수화, 신규 `scripts/direction_gate.py`, `stage_bridge` 연동):
| 경로 | 요구 |
|---|---|
| 대사 드라마(`R-LIVE`·`R-HYBRID`) | 대사 컷은 `emotion_id`(또는 승인된 `emotion_tag` 근사) 필수 → 없으면 `DG01` strict |
| 쇼츠·나레이션·스틸 | 권장(경고) |
| 기타·레거시 | 변경 없음 |

**롤아웃 스위치(QA M2):** 기존 `CP2_STAGE_LOCK`·`CP2_GMF_LOCK`과 같은 패턴으로 `CP2_DIRECTION=off|warning|on`(기본 `warning`)을 둔다. `off`는 이 설계의 모든 컴파일·검사를 건너뛰며 기존 출력이 byte-identical이어야 한다(회귀 테스트). 경로별 활성: 처음엔 모든 경로 `warning`, 대사 드라마만 `DG01`을 `on`(strict)으로 올리는 것은 D6 보정·사용자 승인 뒤.

**`DG01` 이행·면제(QA M4):** 기존 프로젝트를 깨지 않도록 `stage_gate`의 waiver 메커니즘을 쓴다. strict 도입 시점 이전에 시작한 프로젝트는 자동으로 waiver 대상(`legacy_before: <날짜>`)이며, 이후 프로젝트의 면제는 사유와 감독 승인을 waiver 기록에 남긴다.

**낡음(stale) 추적(QA M3):** `ENV/LOC/CHR` 등의 변경은 이미 `ledger.json` 해시(`project_pre_to_pro.input_hashes`)와 DES-36 stale 판정이 잡는다. 추가로 `04_board/direction/direction-packet-v1.json` 자체를 `input_hashes`에 넣고, 패킷은 사이드카 해시(위)로 동결한다. 입력(보드·ENV·LOC·CHR·DIR)이 패킷 생성 이후 바뀌면 패킷의 `inputs_sha256`이 어긋나 `DG02`(패킷 낡음)로 재컴파일을 요구한다.

## 6. L3 — 측정기 (D4): `scripts/direction_observe.py`

각 측정기는 `take-observations-v1.json`에 `{metric, value, unit, method, confidence_of_measure, frames_used}`를 쓴다. **측정 불가·실패는 `unmeasured`** 로 남기고 값을 지어내지 않는다.

| 대상 | 방법 (후보 도구) | 산출 | 알려진 한계 |
|---|---|---|---|
| 표정 극성·강도 | 얼굴 랜드마크/블렌드셰이프(MediaPipe Face Landmarker 등, 도구 설치·라이선스 D0 확인) → 미소(`mouthSmile`)·눈썹 내림(`browDown`) 등을 FACS AU 근사 점수로 환산 | 프레임별 극성·강도 곡선, 정지(frozen) 판정(분산 임계) | 비정면·가림·애니풍에서 실패 → `unmeasured`. 실사 편향 |
| 표정 정지 | 블렌드셰이프 분산/시간 미분 | `rlm_expression_frozen` 근거 수치 | 임계값은 D6 보정 전 advisory |
| 키 라이트 방향 | 얼굴 영역 좌우·상하 평균 휘도 기울기 | `key_side(left/right/front/back)` + 신뢰도 | 얼굴이 없으면 장면 휘도 기울기로 대체(신뢰도 낮음) |
| 색온도·팔레트·채도·대비 | 기존 `color_grade.py measure`(meanY·temp) 확장: 중립 영역 추정, 휘도 히스토그램 백분위 대비비 | `temp_K_est`, `contrast_ratio_est`, `palette_hist` | 회색세계 가정 오차. 상대 비교(인접 컷) 중심으로 사용 |
| 사운드 정서 신호 | ffmpeg `ebur128`(기존 DES-52) + librosa류 특징(RMS, 스펙트럼 센트로이드, 온셋 밀도, 템포 추정) | `arousal_proxy`, `brightness_proxy`, `dialogue_headroom_lu` | 텍스처·음색의 valence는 약한 신호 → 극성은 **단독 판정 금지**, 템포·밀도만 arousal 근사 |
| 룸톤 연속 | 컷 경계 ±N초 무음/저에너지 구간의 스펙트럼 포락 거리 | `roomtone_distance` | 대사 겹침 구간 제외 |
| 군중 밀도 | (선택) 사람 검출 개수/프레임 | `person_count_curve` | 무거움·선택 항목, D4 말미 |
| 음악-감정 일치 | 위 `arousal_proxy` vs 기대 `sound_rule.music_density` 대역 | 대역 이탈 여부 | 기대 대역 수치는 D6에서 보정 |

**테스트·CI 전략(QA M6):** 선택 의존성(MediaPipe·librosa 등)은 설치돼 있지 않아도 스위트가 통과해야 한다. 규약: ① 합성 fixture 생성기(`tests/fixtures/direction/`, ffmpeg로 알려진 값 생성)를 모든 측정기가 공유 ② 도구 의존 테스트는 `@pytest.mark.requires_<tool>`로 표시하고 도구가 없으면 skip하되 ③ **도구 부재 시 `unmeasured` 경로 테스트는 항상 실행** ④ 실영상 회귀는 라이선스가 확인된 소형 샘플(저장소 밖 경로, 환경변수로 지정)에서만 선택 실행.

## 7. L4 — 기대값·비교·리뷰 (D5)

컴파일러가 컷마다 `take-expectations-v1.json`을 함께 만든다.

```json
{"cut": "S01-C03", "emotion_id": "EMO-04", "intensity": 3, "expect": {
  "expression": {"polarity": "negative", "amplitude": [0.2, 0.6], "frozen": false},
  "light": {"key_side": "left", "temp_K": [3200, 4200], "contrast_ratio": [3, 6]},
  "sound": {"arousal_proxy": [0.3, 0.7], "dialogue_headroom_lu_min": 6},
  "env": {"weather": "overcast", "wetness": "wet"}},
 "tolerance_basis": "uncalibrated"}
```
비교기 `direction_compare.py`: 관측 vs 기대 → 불일치 코드

| 코드 | 의미 | 초기 등급 |
|---|---|---|
| `dir_expression_polarity` | 표정 극성이 기대와 반대 | warn → 기존 `rlm_expression_mismatch`와 매핑(보정 뒤 reject 후보) |
| `dir_expression_frozen` | 정지 | warn |
| `dir_light_side` | 키 방향 기대와 반대 | warn → `rlm_light_flip`와 매핑 |
| `dir_temp_band` | 색온도 대역 이탈 | warn |
| `dir_sound_arousal` | 사운드 활성도 대역 이탈 | warn |
| `dir_env_state` | 날씨·젖음 불일치(프레임 검증은 사람) | info |
| `dir_unmeasured` | 측정 불가 | info(사람 확인 필요) |

take-reviewer는 불일치 목록을 **체크리스트로 받되 판정은 사람/에이전트 시청이 한다**(코드 PASS ≠ 연출 합격). `dir_*`는 `reported_defects`에 자동 기입되지 않고, 리뷰어가 확인한 경우에만 기존 RLM 코드로 승격한다.

## 8. L5 — 학습·승격 (D6)

- **결과 원장** `outcome-ledger.jsonl`: `{rule_ids, emotion_id, observed metrics, expected, reviewer_verdict, reported_defects, regenerations, (선택) channel metrics}` — take-reviewer 판정·`production_journal`에서 자동 적재(개인 데이터 없음).
- **임계값 보정:** 라벨(리뷰어 reject/accept)이 있는 관측으로 지표별 ROC를 그려 임계를 정한다. 보정은 **사전 정한 표본 하한**(초기값 n≥30은 통계적 근거가 없는 **임의 기본값**이며 D6-0에서 지표별 파워 분석으로 대체)에 못 미치면 보류하고 `uncalibrated`를 유지한다.
- **승격 규칙:** 규칙의 `I→P`: 코퍼스(DES-21 순열·FWER 통과) 또는 자체 결과에서 반복 관측. `P→V`: 규칙을 쓴 컷 vs 쓰지 않은 컷의 reject율 차이가 사전 정한 효과 기준(최소 n, 순열 p<0.05 보정)을 만족. 어느 쪽도 못 하면 승격 금지.
- 생존자 편향·교란(모델·장르·길이) 경고: 비교는 같은 모델·같은 장르 층 안에서만(DES-21 교훈).

## 9. 변경하지 않는 것·범위 밖
- 영상 생성 모델 호출, 실제 편집/믹싱 실행, 외부 데이터셋 무승인 수집, 사람 시청 대체, 감정의 "정답" 주장.
- 규칙 효과의 사전 보장: 모든 규칙은 가설이며 승격은 데이터가 한다.

## 10. 위험과 완화
| 위험 | 완화 |
|---|---|
| 측정기가 실사 편향·애니풍에서 오작동 | `unmeasured` 1급 처리, 장르·스타일별 적용 플래그, advisory 유지 |
| 문헌 효과를 영상 규칙으로 과대 환산 | 카드의 `transfer_risk` 필수, 최대 `I`, 승격은 L5만 |
| 프롬프트에 절이 늘어 모델 한도·품질 저하 | 예산 25% 상한, 우선순위 절삭, A/B는 L5 데이터로 |
| 새 필수 게이트가 기존 프로젝트를 깨뜨림 | 경로별 필수화(드라마만), 레거시 불변, 기본 `warning` 후 승격 |
| 라이선스 위반(데이터·IR·음원) | D0에서 `access/license` 사람 확인 전 사용 금지, 파생만 저장 |
| 해시·산출물 변동 | 신규 필드는 기본값일 때 직렬화 생략, 골든 테스트. `GmfGen` 스키마 불변(패킷 해시는 사이드카), 기존 CSV 헤더 불변(맵 CSV 분리) |

## 11. 완료 기준
1. 대사 드라마 fixture에서 `emotion_id`만 적으면 조명·분장·환경·사운드 절이 VPR 컴파일 결과와 **사이드카 동결 해시**에 들어간다(G1·G2 해결).
2. 비드라마 감정 9종 이상이 6개 매트릭스 연결까지 `validate` 통과, 강도 1·혼합·아크 검사가 동작한다(G5).
3. 최소 5종 측정기가 fixture에서 기대/관측 비교 JSON을 만들고, 측정 불가는 `unmeasured`로 남는다(G3).
4. `sound_rule` → MSC 초안이 생성되고 sound-designer 확정 전에는 소비되지 않는다(G4).
5. EXP·ENVSTATE·ACOUSTIC이 컴파일에 반영되고 컷 간 상태 모순 검사가 동작한다(G6).
6. 결과 원장 적재와 승격 규칙이 구현되고, 실제 데이터 전에는 모든 규칙이 `I`로 남는다(G7: 정직한 상태 유지).

## 승인 기록

| 날짜 | 전이 | 승인자 | 근거 | 비고 |
|---|---|---|---|---|
| 2026-12-14 | (신규) → `draft` | agent(pi) | 설계 작성 요청 | 코드 조사 결과 기반(§1) |
| 2026-12-14 | `draft` → `review` | agent(pi) | `docs/research/2026-12-14-design-qa-report.md` | QA 높음 8건·중간 10건 지적 |
| 2026-12-14 | `review` 중 수정 | agent(pi) | 같은 QA 보고서의 H2·H3·H4·H5, M2–M4·M6·M10 본문 반영 | 사용자 승인(`approved`)은 아직 없음 |
| 2026-12-14 | `review` → `approved` | user | 사용자 메시지("QA 해보고 문제없으면 설계를 승인한다")와 완결성 QA 통과: 공백 E-A~E-R 18개 모두 설계·계획에 존재, 두 계획 생성 파일 중복 0, 설계 린트 코드 계획 누락 0(LT04·MX02·MX03 보완) | 조건부 승인 — QA 통과 후 기록. 구현 착수 |
| 2026-12-14 | `approved` 유지 | agent(pi) | `docs/superpowers/plans/d7-acceptance-report.md` | 구현은 완료했으나 D7-1b(실제 생성 파일럿)·D6-5/6(라벨 데이터)이 없어 `active` 전이를 보류함 |
| 2026-12-15 | `approved` → `active` | agent(pi) | `docs/superpowers/plans/d7-acceptance-report.md`, `docs/research/2026-12-14-d7-pilot-report.md` §7 | 실제 생성 2컷(사용자 승인 크레딧, 대조군 없음)으로 체인 점검과 결함 3건(F4–F6) 수정. 효과 크기·측정기 정확도는 미검증이며 규칙은 전부 `I`. 독립 검토 아님 |
