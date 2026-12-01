# 20 — 장르 연출 지식베이스와 검색(RAG)

- 문서 ID: `DES-20` · 상태: `draft-r1` · 작성일: 2026-12-01
- 총괄: [장르 인식 오케스트레이션 설계](../../../docs/superpowers/specs/2026-12-01-genre-aware-orchestration-design.md)
- 정본 범위: 장르 연출 카드(`GDC`) 양식, 지식베이스(`GDK`) 구조·빌드, 장르 지시 검색(GDR) 알고리즘, 지시 묶음(`DIR`) 양식, 평가·버전 관리. 프로필은 [DES-18](18-genre-profile-and-routing.md), 근거 생산은 [DES-21](21-genre-reference-corpus-pipeline.md).

> **구현 현황(2026-12-01)**: 카드 46장(수동 32 + 규칙 팩 이관 14, 지시 212개), `gdk_build.py`(검증·kb_version), `gdk_query.py`(§4 알고리즘: 패싯·층 우선순위·강한 지시 보호·예산 패킹·결정성), `gdk_import_packs.py`, `gdk_review.py`(사람 검수). **밀집 재순위(§4.8)·BM25 씬 질의는 미구현**(씬 질의 없이 부서·단계 질의만). 카드 내용은 대부분 관행 기반(`I`)이며 사람 검수 전이다. 코퍼스 분석(웨이브 1)에서 확정된 새 연출 규칙은 없다.

## 1. 왜 이 검색 방식인가

질의가 자유 문장이 아니라 **구조화된 `GPR`**(축 = 값)이고, 지식도 **축 값에 붙은 지시**다. 그래서 핵심 검색은 "의미가 비슷한 문단 찾기"가 아니라 "이 프로필에 해당하는 카드의, 이 부서·이 단계 지시를, 우선순위대로, 예산 안에서 고르기"다.

| 요구 | 벡터 검색만 쓸 때 | 채택안(축 필터 + 계층 후퇴 + BM25 하이브리드) |
|---|---|---|
| 정확성 | "호러"와 "스릴러"가 임베딩상 가까워 섞인다 | 축 일치로 정확히 거른다 |
| 설명 가능성 | 왜 골랐는지 점수만 남는다 | 축·층·강도·근거로 선택 사유를 기록한다 |
| 결정성 | 모델·버전에 따라 결과가 흔들린다 | 같은 `GPR` + `kb_version`이면 같은 DIR이 나온다 |
| 의존성 | 임베딩 모델 설치 필요(현재 없음 [O]) | SQLite FTS5만(설치됨 [O]) |
| 자유 문장 질의(씬 비트) | 강함 | BM25(trigram)로 처리. 부족하면 선택형 밀집 재순위(§4.8) |

## 2. 지식 단위

| 단위 | 설명 | 개수 추정 [I] |
|---|---|---|
| **GDC 카드** | 축 값 1개(또는 조합 1개)의 연출 관습 묶음 | 웨이브 1 ≈ 60장, 전체 ≈ 300장 |
| **지시(directive)** | 카드 안의 부서·단계별 규칙 1개. 검색의 최소 단위 | 카드당 15~40개 |
| **근거(evidence)** | 지시를 뒷받침하는 코퍼스 관측: 통계 밴드, 영상 순간(타임코드), 구조 서술 | 지시당 1~N |
| **레퍼런스 순간(moment)** | 씬 수준 예시(“첫 3초 얼굴 클로즈업 + 효과음 히트”). 구조만, 내용 제거 | 영상당 3~10 |

카드 종류: `genre:*`, `subgenre:*`, `format:*`, `medium:*`, `culture:*`, `style_era:*`, `platform:*`, `length:*`, `anim_style:*`, 그리고 관측상 단일 카드의 합으로 설명되지 않는 **조합 카드** `combo:<a>×<b>`(예: `combo:romance_fantasy×micro_drama`). 조합 카드는 DES-21 §7.3의 **상호작용 검정**을 통과한 경우에만 만든다(조합 폭발 방지).

## 3. GDC 카드 양식

```yaml
card_id: GDC-subgenre.regression
facet: {axis: subgenre, value: regression}
version: 3
status: evidence_backed        # seed | evidence_backed | reviewed | deprecated
kb_scope: [live_action, anim_2d]   # 적용 매체(없으면 전체)
summary: "실패→과거 깨어남→미래 지식 활용. 첫 회차 3분 안에 회귀 사건을 보여 준다."
audience_promise:              # 시청자가 이 장르에 기대하는 것 (QA1이 확인)
  - "주인공이 정보 우위로 반격하는 쾌감"
  - "같은 장면이 다르게 흘러가는 대비"
emphasis: [story-writer, film-editor, performance-director]
directives:
  - id: GDC-subgenre.regression.D03
    dept: film-editor
    phase: P3
    key: edit.parallel_past_present_cut      # 충돌 해소 단위
    strength: should
    rule: "회귀 전/후 같은 구도 매치 컷으로 사건의 갈림을 보인다."
    params: {match_cut_count_per_ep: {band: [1, 3], n: 9}}
    applies_when: {length_class: [short_ep, mid_ep, long_ep, feature]}
    fallback: "clip·micro_ep 길이면 매치 컷 1회 대신 동일 대사 반복 자막으로 대체"
    evidence: [EV-rg-0012, EV-rg-0031]
    confidence: O                # O | I | U
    cliche_risk: medium
    variation_hint: "매치 대상을 소품·소리로 바꿔 변주"
  - id: GDC-subgenre.regression.D07
    dept: video-prompt-engineer
    phase: P6
    key: prompt.flashback_texture
    strength: avoid
    rule: "회귀 장면 전부에 같은 세피아 필터를 쓰지 않는다 — 시점 구분은 조명 방향·색온도로."
    evidence: [EV-rg-0040]
    confidence: I
metrics_bands:                  # 코퍼스 관측 (목표값 아님)
  avg_shot_len_s: {micro_ep: {p25: 1.1, p50: 1.6, p75: 2.2, n: 12}, long_ep: {…}}
  first_face_cu_s: {micro_ep: {p50: 0.8, n: 12}}
checks:                         # QA가 쓰는 확인 항목
  text: ["회귀 사건이 첫 회 3분 안(`long_ep`) / 첫 10초 안(`micro_ep`)에 제시되는가"]
  visual: ["과거/현재 구분 장치가 2개 이상(조명·소품·화면비)인가"]
moments: [MOM-rg-0003, MOM-rg-0011]
related: {parent: [GDC-genre.fantasy], siblings: [GDC-subgenre.time_loop]}
sources: {corpus_run: CR-2026-12-w2, videos: 11, ai_generated: 7, human_made: 4, contrast_low: 2}
reviewed_by: null
checked_at: 2026-12-10
```

**규칙**
- `dept`는 manifest 크루 ID 또는 외부 장비 ID(`caption-direction` 등)만 쓴다.
- `key`는 `<영역>.<항목>` 통제 어휘다(`genre-kb/keys.yaml`). 같은 키 = 같은 결정 대상이라 충돌 해소가 가능해진다. 영역: `story`, `structure`, `hook`, `performance`, `camera`, `lens`, `light`, `color`, `edit`, `sound`, `music`, `caption`, `vfx`, `design`, `wardrobe`, `prompt`, `anim`, `comic`.
- `strength=must/never`인데 `confidence=U`면 빌드 실패. `must/never`는 `O`이거나, `I`이면서 리뷰를 거친 경우만 허용한다.
- `params`의 수치는 반드시 `band` + `n`. 단일 목표값을 쓰지 않는다(기존 레퍼런스 설계 §0 원칙 승계).
- 내용 격리: 규칙·순간 서술에 인물 이름, 대사 원문, 고유 줄거리를 넣지 않는다(DES-09 §5). 빌드 시 `leak_scan`을 재사용해 검사한다.

## 4. 장르 지시 검색 (GDR) 알고리즘

입력: `GPR`, 부서 `d`, 단계 `p`, 토큰 예산 `B_d`, (선택) 씬 질의 `q`
출력: `DIR-d` (선택 지시, 억제 지시, 충돌, 근거 링크, `kb_version`)

### 4.1 패싯 확장

GPR의 각 축 값 `v`에 대해 패싯 키를 만들고 **구체성 점수 s**를 매긴다.

| 패싯 | s |
|---|---|
| 조합 카드 `combo:a×b`(두 값 모두 GPR에 있음) | 4 |
| 리프 값(`subgenre`, `romance_concept`, `anim_style`, `style_era`) | 3 |
| 중간 값(`genre`, `culture_style`, `format`) | 2 |
| 함의 부모(예: `romance_fantasy`의 `romance`) | 1 |
| 매체·길이·플랫폼 기본 카드 | 1 (단, 층 우선순위는 높음 — §4.4) |

카드가 없는 값은 **계층 후퇴**로 부모 카드를 쓴다(s는 부모 값으로). 그래도 없으면 `coverage_gap`에 기록하고 사용자 보고에 넣는다.

### 4.2 후보 조회 (결정적 필터)

```sql
SELECT * FROM directives
WHERE facet_key IN (:expanded)
  AND dept = :d
  AND (phase = :p OR phase = 'any')
  AND status IN ('evidence_backed','reviewed')     -- seed는 옵션 플래그로만
  AND applies_when_ok(:gpr)                         -- 파이썬 측 술어
  AND facet_value NOT IN (:excluded)                -- GPR exclude
```

`seed` 지시는 `--allow-seed`일 때만 포함하고, DIR에 `[I] seed`로 표시한다(웨이브 미완료 장르용).

### 4.3 점수

```
score_facet(x) = 3.0·s(x)/4 + 2.0·strength(x) + 1.0·conf(x) + 1.5·w_genre(x) + 0.5·emph(d)
  strength: never=1.0 must=1.0 avoid=0.7 should=0.6 may=0.3
  conf:     O=1.0 I=0.5 U=0.0
  w_genre:  장르 가중치(GPR.genre.weights), 장르 외 카드는 1.0
  emph:     d가 GPR.emphasis에 있으면 1
```

씬 질의 `q`가 있으면 FTS5 BM25로 두 번째 순위를 만들고 **RRF**로 합친다.

```
rank_f = 순위(score_facet 내림차순)
rank_t = 순위(bm25(q, rule ‖ rationale ‖ moment_text))      # trigram 토크나이저(한글 부분일치)
rrf(x) = 1/(60 + rank_f(x)) + α · 1/(60 + rank_t(x))        # α=1.0, q 없으면 α=0
```

RRF는 서로 단위가 다른 점수를 정규화 없이 합칠 수 있고 매개변수가 적어 소규모 코퍼스에서 안정적이다.

### 4.4 충돌 해소

[DES-18 §6](18-genre-profile-and-routing.md#6-우선순위와-충돌)의 층 우선순위 → 구체성 → 강도 → 신뢰도 순으로 `key`마다 승자 하나를 고른다. 양립 불가한 `must/never` 대립은 `conflicts`로 올려 감독 RUL을 받는다. 진 지시는 `suppressed`에 사유와 함께 남긴다(재현·감사용).

### 4.5 다양화 (MMR)

예산이 한 영역(예: `camera.*`)에 몰리지 않게 키 영역 유사도로 MMR을 적용한다.

```
sim(x, y) = 1 if area(x)==area(y) and subarea(x)==subarea(y)
            0.5 if area(x)==area(y)
            0 otherwise
선택 = argmax_x [ λ·rrf(x) − (1−λ)·max_{y∈선택됨} sim(x, y) ],  λ = 0.7
```

`must/never`는 MMR 이전에 무조건 선택한다.

### 4.6 예산 패킹

```
B_d = B_base · (1.5 if d ∈ emphasis else 1.0) · (0.5 if 직행 else 1.0)
B_base = 1,200 토큰 (부서당, [I] 평가로 조정)
1) must/never 전부 담기. 초과하면 → 같은 카드 must를 요약 문장 하나로 병합하고 overflow 경고
2) 나머지는 MMR 순서대로 담되, 지시당 토큰 = len(rule)+len(params) 추정
3) 각 지시에는 근거 ID만 넣고 근거 본문은 넣지 않는다(필요 시 부서가 gdk_query --evidence ID로 조회)
4) 장르가 2개면 장르 카드 지시의 몫을 가중치 비율로 배분
```

### 4.7 출력 `DIR-<부서>` 양식

```yaml
dir_id: DIR-cinematographer
version: 1
gpr: GPR@v1
kb_version: gdk-7c1e2a9
dept: cinematographer
phase_scope: [P3, P5, P6]
selected:
  - {id: GDC-platform.tiktok.D02, key: hook.first_face, strength: must, rule: "…", layer: platform, evidence: [EV-…]}
  - …
suppressed:
  - {id: GDC-genre.fantasy.D11, key: hook.first_face, reason: "layer platform > genre"}
conflicts: []                 # 감독 RUL 대상
coverage_gaps: ["style_era:y2000s_kdrama_look 카드 없음 → culture:k_drama로 후퇴"]
seed_used: false
token_estimate: 1130
```

### 4.8 선택형 밀집 재순위 (후순위)

씬 질의 품질이 §6 평가 기준에 못 미칠 때만 추가한다. 로컬 `onnxruntime`(설치됨 [O]) + 소형 다국어 임베딩 모델 파일(신규 다운로드 → 사용자 승인 필요)로 상위 50개 후보만 재순위한다. 저장은 SQLite BLOB(벡터 확장 불필요). 평가에서 nDCG@10 개선이 +0.05 미만이면 켜지 않는다.

## 5. 빌드·저장·버전

```
genre-kb/
  README.md               # 운영 개요, 상태 정의
  keys.yaml               # 지시 key 통제 어휘
  taxonomy/*.yaml         # DES-19
  cards/<axis>/<value>.yaml
  cards/combo/<a>__<b>.yaml
  evidence/<corpus_run>/*.jsonl   # 근거 요약(파생 데이터만, 원본 미디어 없음)
  moments/<corpus_run>/*.jsonl
  tools/                  # DES-21 파이프라인 스크립트
  build/index.sqlite      # 빌드 산출(.gitignore), 재현 가능
```

- `gdk_build.py`: YAML 검증(jsonschema) → `leak_scan` → 근거 ID 해소 확인 → SQLite 생성(`cards`, `directives`, `evidence`, `moments`, FTS5 `directives_fts(tokenize='trigram')`) → `kb_version` = 카드·근거 파일 해시의 SHA-256 앞 7자리.
- 빌드 실패 조건: 스키마 오류, 근거 없는 `must/never`, 알 수 없는 `dept`/`key`, 내용 누출, 순환 `related`.
- 기존 규칙 팩 14개(`D_kr_melo_1990s` 등)는 `status: seed`, `confidence: I` 카드로 기계 이관한다. `concept_check`의 `direction_rules` 출력은 호환을 위해 유지하되, 감독 문서는 DIR을 정본으로 본다.

## 6. 평가

| ID | 대상 | 방법 | 통과 기준 |
|---|---|---|---|
| E20-01 | must 재현율 | 프로필 20개 × 부서 7개에 대해 검수자가 "반드시 들어가야 할 지시" 라벨 | 예산 안 recall ≥0.95 |
| E20-02 | 오염률 | 다른 장르 카드 지시가 섞인 비율 | ≤2% |
| E20-03 | 충돌 정확도 | 일부러 충돌시킨 프로필 15개 | 승자 일치 ≥0.9, 거짓 conflict ≤1건 |
| E20-04 | 씬 질의 | 씬 비트 질의 40개 → 레퍼런스 순간 nDCG@10 | ≥0.6 (미달 시 §4.8 검토) |
| E20-05 | 결정성 | 같은 입력 10회 | DIR 해시 동일 |
| E20-06 | 효과(사람 평가) | 같은 브리프를 DIR 유무로 콘티 생성 → 블라인드 비교 "장르답다" 선호 | DIR 쪽 선호 ≥65% (n≥10쌍) |

E20-06이 실제 목적(장르에 맞는 연출)을 재는 유일한 지표다. 나머지는 기계적 건전성이다.

## 7. 운영 규칙

- 카드 상태 승격: `seed → evidence_backed`(근거 ID ≥1/지시, 표본 n ≥ 6편) → `reviewed`(독립 검수 + 사용자 승인).
- 근거 만료: 플랫폼 카드는 90일, 나머지 365일 경과 시 `stale` 경고(삭제하지 않음).
- 잠긴 프로젝트는 DIR의 `kb_version` 핀으로 보호된다. 재생성은 감독이 명시적으로 할 때만 한다.
- 사용자 피드백("이 로판 연출 별로")은 해당 DIR 지시 ID와 함께 `genre-kb/feedback.jsonl`에 남기고, 다음 코퍼스 실행에서 반례 수집 대상으로 넘긴다.
