# 작업지시서 — OSS 크래프트 잔여 공백(G1~G7) 구현 실행 계획

- **문서 ID:** VS-PLAN-2026-12-24-CRAFT-GAPS
- **작성일:** 2026-12-24
- **상태:** 실행 중
- **스펙(구속 권위):** [2026-12-24-oss-video-craft-lessons-catalog-design.md](2026-12-24-oss-video-craft-lessons-catalog-design.md) — **§8~§10만 기준**(§2~§7은 원천 기록, §5·§6은 1차 초안으로 폐기)
- **브랜치:** `feat/oss-craft-gaps` (워크트리 `video-skills-craft-gaps`)

## 배경과 범위

스펙 §10의 확정 잔여 공백 7개를 구현한다. 우선순위는 §10의 수정된 최종 순서를 따른다:

| 순서 | 공백 | 태스크 |
|---|---|---|
| 1 | G3 판례 원장 + G6 번역층·승격 절차 (+G7 예산 규칙은 스키마 필드로 흡수) | Task 1 |
| 2 | G1 설계 시점 캐리 + G5 피치 카드 필드 | Task 2 |
| 3 | G2 생성 클립 내부 에너지 측정 | Task 3 |
| 4 | G4 조명 4축 역분해 스키마 | Task 4 |

## 글로벌 제약 (Global Constraints)

1. **기존 어휘 재사용.** PPL(DES-09 §4)의 상태 어휘 `observed` 계열 → `validated`/`rejected`와 판정 규칙을 새 원장이 따른다. 새 어휘를 발명하지 않는다.
2. **장르 태깅은 DES-19 기존 축.** `format`/`device`/`content_kind`/`medium_family` 등 기존 축 이름만 쓴다. 새 장르 목록 발명 금지.
3. **내용 0 원칙(DES-09 R2 계승).** 판례·레퍼런스 기록에 인물·장소·대사·고유 수치를 쓰지 않는다.
4. **하위호환.** 기존 프로젝트 산출물(피치 파일·보드)이 새 검증에서 깨지지 않는다. 새 필드는 선택 필수(soft)로 시작하고 경고급 린트만 한다.
5. **TDD.** 모든 스크립트 변경은 실패하는 테스트를 먼저 보고 구현한다. 테스트는 `video-preproduction-skills/tests/` 또는 루트 `tests/`의 기존 pytest 인프라를 따른다.
6. **측정 도구는 있는 것만.** ffmpeg는 전제로 쓴다. PySceneDetect 등 미설치 의존은 감지 후 폴백하며 설치를 요구하지 않는다.
7. **커밋 단위.** 태스크당 1회 이상, 메시지는 기존 컨벤션 `feat(des-95): …` / `fix: …` 한국어 스타일.

## 사전 검증 (Task 0, 커밋 없음)

실행 중 확인한 사실을 원장에 기록한다:

- `measure_cut_rhythm.py`의 실제 범위(계획 컷 타이밍 vs 생성물) — G2와의 중복 방지
- CTY(컷 연속) 필드의 직렬화 위치와 검증 스크립트 — Task 2의 린트 부착점
- `concept-benchmark/` 디렉터리의 실제 스키마 파일들 — Task 4의 확장점
- PySceneDetect 설치 여부 — Task 3 폴백 설계

---

## Task 1: DES-95 판례 규칙 원장(CRL) — 스키마·스크립트·테스트

**목표:** 프로덕션 반려/승인이 규칙으로 쌓이는 프로덕션 간 영속 원장. PPL이 "레퍼런스 프롬프트 패턴"을 다루는 것과 달리 CRL은 "제작 판례에서 나온 크래프트 규칙"을 다룬다.

**산출물:**
1. `docs/design/95-craft-rules-ledger-and-promotion-contract.md` (루트 `docs/`가 아니라 `video-preproduction-skills/docs/design/` — 기존 DES 시리즈와 동일 위치. 단 소비가 전 페이즈이므로 문서에 명시)
2. `references/craft-rules-ledger.yaml` — 루트 `references/`(패키지 수준 산출물, PPL과 같은 성격)
3. `scripts/craft_rules.py` — 검증(`validate`)·조회(`query --layer/--format/--status`)·등록(`add`)
4. `tests/test_craft_rules.py`

**규칙 스키마(YAML, 규칙당 1항목):**

```yaml
- id: CR-001
  statement: "<실행문 — 명령형, 검사 가능한 한 문장>"
  layer: prompt | board | post        # G6 번역층. 필수
  genre_axes:                         # DES-19 축 이름만. 비어 있으면 전 장르
    format: []                        # 예: [cf, explainer]
    device: []
    content_kind: []
  precedent:                          # 판례 1건 이상 필수 (M1: 반려 없는 규칙은 채택하지 않는다)
    - project: "<프로젝트 식별자>"
      date: YYYY-MM-DD
      type: rejection | approval | measurement
      summary: "<내용 0 — 무엇이 아니라 무엇이 문제였는가의 구조만>"
  self_check: "<리뷰어가 스스로에게 묻는 한 문장>"
  status: observed                    # observed → validated | rejected (PPL 어휘 계승)
  budget_priority: high | medium | low  # prompt층 규칙 필수, G7. 예산 압박 시 낮은 것부터 밀려남
  source: "<유래 — M1/M4/… 또는 production>"
```

**승격 계약(스펙 §8.3과 PPL R4의 통합):** `observed`는 단일 프로덕션 사건. `validated`는 서로 다른 프로젝트·모델·장면 중 2곳 이상에서 재현 확인. prompt층 규칙은 대상 모델 실측(생성 결과에서 규칙 준수 효과 확인) 없이 `validated` 불가. `rejected`는 실측 실패. 이 절차는 DES-95 본문에 쓴다.

**검증 규칙(스크립트가 강제):**
- CRL-01: 필수 필드(id·statement·layer·precedent·self_check·status) 존재
- CRL-02: `layer`는 prompt/board/post 중 하나
- CRL-03: `genre_axes`의 축 이름이 DES-19 축 목록에 있음(스크립트 내 최소 목록: format/device/content_kind/medium_family — 확장 가능 구조)
- CRL-04: `layer: prompt`이면 `budget_priority` 필수
- CRL-05: precedent 1건 이상, 각 항목에 project/date/type
- CRL-06: status는 observed/validated/rejected
- CRL-07: id 중복 없음, CR-nnn 형식

**쿼리:** `craft_rules.py query --layer prompt --format cf` → 해당되는 `validated`+`observed` 규칙을 budget_priority 순으로 출력. `--status validated` 필터.

**시드 데이터:** 스펙에서 확정된 판례 유래 규칙 3건을 시드로 등록한다:
- CR-001 (반-PPT 캐리, layer: board, M4 유래 — precedent는 onetake Pocket Weather 사건을 "외부 OSS 판례"로 구조만 기록)
- CR-002 (오프닝 정지 다크카드 금지는 이미 DES-30에 있음 → `기존` 판정으로 등록하지 않음. 대신 시드는 검증된 갈래만)
- 시드는 실제로는: CR-001 캐리 의무(board), CR-002 컷 종료 방식 연속 회피(post/편집층, M6 유래), CR-003 조명 방향 명시(prompt, rea-video 조명 분해 유래)

**단계:**
1. RED: `tests/test_craft_rules.py` 작성 — 스키마 검증 통과/실패 케이스, 쿼리 필터 동작. 실행해 실패 확인(스크립트 없음). Expected: `ModuleNotFoundError` 또는 수집 실패
2. GREEN: `scripts/craft_rules.py` 구현. Expected: `pytest tests/test_craft_rules.py` 전부 통과
3. 시드 원장 `references/craft-rules-ledger.yaml` 작성 + validate 통과. Expected: `python3 scripts/craft_rules.py validate` 종료코드 0
4. DES-95 문서 작성(승격 계약·소유자·소비자·PPL과의 경계 명시)
5. 커밋. Expected: `git log -1`에 `feat(des-95)` 포함

**테스트 커맨드(태스크 전체):** `python3 -m pytest tests/test_craft_rules.py -x -q`

---

## Task 2: 캐리 필드 — 피치 카드(G5) + 보드 경계 캐리(G1)

**목표:** 설계 시점에 "경계를 넘는 것"을 지명하는 의무. 정확성 검증이 아니라 전방 설계 강제.

**인터페이스(사전 검증으로 확정):** CTY 직렬화 위치는 `video-preproduction-skills/scripts/`의 보드 관련 스크립트와 DES-05 §4 운영 정본을 읽고 확정한다.

**산출물:**
1. `video-preproduction-skills/scripts/story_pitch.py` — 카드 필드 `carry`·`exclusions` 추가(선택 필드, 경고급)
2. 캐리 린트 — 보드 컷의 경계 캐리 지명 검사(부착점은 사전 검증에서 확정: `cut_timing_check.py` 류의 기존 검증 스크립트에 추가하거나 신규 `carry_lint.py`)
3. `video-preproduction-skills/tests/test_story_pitch.py`(없으면 신규) + 캐리 린트 테스트
4. DES-95에 캐리 계약 절 추가 또는 DES-10 패치 절 — 실제 위치는 구현 시 기존 문서 구조에 맞춰 결정(원장에 Ruling 기록)

**피치 카드 계약:**
- `carry`: 이 개념에서 컷 경계를 넘어 살아남아 움직이는 것 한 줄(예: 카메라 운동 벡터, 운동체, 빛의 이동). 내용이 아니라 구조.
- `exclusions`: 이 개념이 금지하는 것 목록(문자열 리스트).
- 검증: 있으면 비어 있지 않음(`PC06`), 없어도 기존 파일은 깨지지 않음(경고급 — 기존 PC01~PC05의 심각도 체계를 읽고 같은 방식으로). `CARD_TEXT_FIELDS` 필수 목록에는 넣지 않는다(하위호환, 글로벌 제약 4).

**보드 캐리 계약:**
- 체이닝 관계(`continuous_action`/`angle_change`/`reaction`/`spatial_move`)로 연결된 인접 컷 쌍에서, 후행 컷 또는 경계에 `carry` 지명이 없으면 경고급 린트 `CRY-01`.
- 단순 시간 점프·회상 등 예외는 기존 continuity-reviewer의 예외 체계를 따른다(구현 시 확인).

**단계:**
1. 사전 검증 결과를 읽고 부착점 확정, 원장에 기록
2. RED: 피치 카드 테스트 먼저 — `carry` 비어 있으면 PC06, 없으면 무시. Expected: 실패(미구현)
3. GREEN: story_pitch.py 확장. Expected: 테스트 통과 + 기존 테스트(`tests/test_story_*.py` 관련) 무회귀
4. RED→GREEN: 캐리 린트 동일 절차
5. 커밋. Expected: `git log -1`에 캐리 관련 커밋

**테스트 커맨드:** `python3 -m pytest video-preproduction-skills/tests/test_story_pitch.py <캐리 린트 테스트 파일> -x -q` 및 기존 관련 테스트 무회귀 확인

---

## Task 3: 클립 내부 에너지 측정 오라클(G2)

**목표:** 생성된 클립 내부의 운동 에너지를 측정해 "계획상 고에너지 컷이 정적으로 나온" 경우를 기계가 검출. take-reviewer의 의미 검토를 대체하는 것이 아니라 보완하는 측정기.

**사전 검증 의존:** `measure_cut_rhythm.py`가 이미 커버하는 범위를 확인하고 중복을 피한다. 만약 그것이 클립 내부 에너지까지 다루면 이 태스크는 범위를 좁혀 원장에 Ruling으로 기록한다.

**산출물:**
1. `scripts/measure_clip_energy.py` (위치는 소비자 기준 — 테이크 검수가 production이므로 `video-production-skills/scripts/` 후보. 실제 디렉터리 구조를 보고 결정)
2. `tests/test_measure_clip_energy.py` (같은 페이즈의 tests)

**측정 지표(ffmpeg만으로, 외부 의존 선택):**
- `energy_curve`: 프레임 간 평균 절대 차이(ffmpeg `signalstats` 또는 frame-diff 추출)의 초당 시계열
- `still_ratio`: 에너지가 임계치 미만인 구간 비율
- `energy_cv`: 곡선의 변동계수
- `internal_cuts`: ffmpeg `scdet`/`select=gt(scene,…)`로 클립 내부 컷 전환 수(생성물이 내부에서 자체 컷을 넣는 경우 검출)
- 종합 `energy_class`: low/medium/high (임계치는 캘리브레이션 상수로 분리)

**비교 모드:** `--expect high|medium|low` → `mismatch: true/false`와 근거 수치를 JSON으로.

**출력 계약:** JSON stdout — `{file, duration_s, energy_curve_summary, still_ratio, energy_cv, internal_cuts, energy_class, expect, mismatch}`. 측정 불가 시 `unmeasured` 명시(take-reviewer의 "도구가 없으면 미검증" 원칙 계승).

**테스트 픽스처:** ffmpeg만으로 합성 클립 생성:
- 정적: `color=c=black` 또는 단색 — still_ratio ≈ 1.0, class low
- 동적: `testsrc2` 또는 움직이는 패턴 — class high
- 테스트는 ffmpeg 없으면 skip(`pytest.importorskip`류가 아니라 `shutil.which` 가드)

**단계:**
1. 사전 검증 읽고 범위 확정(중복 시 Ruling)
2. RED: 테스트 작성 — 정적/동적 픽스처 분류 정확도, expect mismatch 동작. Expected: 실패
3. GREEN: 스크립트 구현. Expected: 테스트 통과
4. 실제 합성 클립으로 수동 검증 1회 출력 확인
5. 커밋

**테스트 커맨드:** `python3 -m pytest <테스트 경로>/test_measure_clip_energy.py -x -q`

---

## Task 4: 조명 4축 역분해 스키마(G4)

**목표:** 레퍼런스 역분석에 rea-video 유래 조명 분해 4축 — 키 방향(key_direction)·경연비(contrast/hardness)·색온도(color_temperature)·림(rim) — 를 기존 concept-benchmark 스키마의 인식론 라벨 체계(OBSERVED/INFERRED)와 함께 추가.

**산출물(사전 검증으로 확정 후 갱신):**
1. concept-benchmark 스키마 문서/검증 스크립트에 조명 4축 필드 추가
2. 각 필드는 `value` + `evidence`(OBSERVED/INFERRED) 쌍 — 기존 flucto-shot-analysis의 라벨 체계 계승
3. 검증 테스트

**단계:**
1. concept-benchmark 실제 구조 읽기(사전 검증)
2. RED: 스키마 검증 테스트
3. GREEN: 스키마+검증 구현
4. 커밋

**테스트 커맨드:** 구현 시 확정

---

## Review Focus (최종 리뷰어가 특히 볼 것)

1. **하위호환 침해 여부** — 기존 테스트 스위트 무회귀가 핵심. 새 필드가 기존 프로젝트 파일을 깨는 경로가 없는가
2. **PPL과 CRL의 경계 모호함** — 두 원장의 책임이 겹치거나 모순되지 않는가
3. **판례 0건 규칙의 침입** — precedent 없는 규칙이 시드에 있지 않은가(M1 위반)
4. **측정기의 허위 정밀도** — energy_class 임계치가 근거 없이 정밀한 척하지 않는가. 캘리브레이션 상수가 분리돼 있는가
5. **DES-19 축 이름 오용** — 발명된 축 이름이 없는가

## 완료 정의(전체)

- 4개 태스크 원장 완료行 + 기존 스위트 무회귀 증거
- 최종 리뷰 Critical/Important 수정 완료
- 스펙 §10의 G1~G7 각각에 대해 "해결/부분 해결/보류" 판정을 최종 메시지에 명시
