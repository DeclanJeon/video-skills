# 17 — 연재 서사 계약 (Episodic Serial Contract)

- 문서 ID: `DES-17` · 상태: `draft`(제안) · 작성 근거: 2026-11-30 실패 사례 진단
- 상위 계약: [DES-01 파이프라인·게이트](01-pipeline-and-gates.md) · [DES-04 QA1](04-qa1-audience-reaction.md) · [DES-14 비언어 서사](14-nonverbal-visual-storytelling-contract.md) · [DES-15 무성 애니매틱](15-silent-animatic-contract.md)
- 적용 부서: `story-writer`(P1), `storyboard-artist`(P4/P5), `audience-reaction-qa`(QA1), `production-qa`(QA3), `production-director`(전 단계)

## 0. 왜 필요한가 (실패 사례)

2026-11-30 제작분(시리즈 5편·30화)은 화면·화풍·연속성 검수를 통과했으나 **연재로 읽히지 않았다**. 원인은 제작 품질이 아니라 계약 부재다.

| 관측된 실패 | 현재 계약의 공백 |
|---|---|
| 회차마다 결론형 캡션으로 끝나 다음 화를 볼 이유가 없음 | QA1 `R1`은 **작품 첫 3초**만 판정. 회차 훅·회차 끝 클리프행어 규칙 없음 |
| 인물이 잃을 것이 없고 방해물이 없음 | `SYN` 필수 필드가 '목표·충돌·결말의 대가'이나 **`stakes`/`antagonist` 필드가 없어 관념적으로 통과** |
| 회차 시작과 끝의 세계 상태가 동일(스테이시스) | `PLT`에 **질문 제기·정보 공개 비트 타입이 없음**. 사건 나열만으로 통과 |
| 조용한 분위기 홀드로 회차가 끝남 | `DES-15`가 **리듬·카메라·사운드 계약**이고 "단일 사건 고밀도 분해"를 권장 → 정서 홀드 방향으로 유도 |
| 독자가 인물보다 아는 것이 없음 | `DES-14`의 목표가 '감정이 읽혀야'이며 **정보 비대칭 설계 항목이 없음** |
| 대본·플롯 없이 패널 생성으로 직행 | `01 §6 직행 표`가 "콘티 짜줘/프롬프트"를 단독 허용 → SYN·PLT·QA1 생략 가능 |

## 1. 정의

- `EPQ-nn` (Episode Question): 그 화가 던지는 **미해결 질문 1개**. 화가 끝나도 답하지 않는다.
- `HK-nn` (Hook): 회차 첫 컷의 **갈등·이상·위기 신호**. 배경 설명 금지.
- `NIF` (New Information for viewer): 회차 마지막에 **독자만 얻는 정보**. 인물은 모른다.
- `STK` (Stakes): 이 시리즈에서 인물이 **잃을 수 있는 것**. 1화에 명시한다.

## 2. 회차 구조 (4컷 기준)

| 컷 | 기능 | 필수 | 금지 |
|---|---|---|---|
| C1 | 인물 + 문제 (`HK`) | 갈등 대상·이상 신호가 화면에 있다 | 배경 전경, 풍경, 설명 컷 |
| C2 | 시도 | 인물이 목표를 향해 **행동**한다 | 관찰만 하기, 분위기 묘사 |
| C3 | 실패·반전 | 예상이 깨지거나 대가가 발생한다 | 제스처로 훈훈하게 덮기 |
| C4 | `NIF` + `EPQ` | 새 정보 1개 + 새 질문 1개 | 해석·정리·감정 요약·일정 예고 |

- 화당 `EPQ`는 정확히 1개. 이전 화의 `EPQ`를 답하면 그 화에서 **새 `EPQ`를 반드시 만든다**.
- 6화 아크 기준 `EPQ` 6개가 하나의 사슬을 이룬다(아래 §4).

## 3. 훅 5종 (아크 배치)

| 순서 | 훅 유형 | 정의 | 배치 |
|---|---|---|---|
| H1 | 미해결 질문 | 설명 없이 이상한 사실 하나만 제시 | 1화 끝 |
| H2 | 시간 제한 | 남은 시간·마감·계절을 명시 | 2화 |
| H3 | 정보 지연 | 독자는 알고 인물은 모른다(dramatic irony) | 3화 |
| H4 | 되돌릴 수 없는 사건 | 실패·상실·발각 | 4–5화 |
| H5 | 잃은 채의 해소 | 최소 하나는 회복되지 않는다 | 최종화 |

## 4. 아크 필수 요소

1. 1화에 `STK`를 명시한다(가게·시간·사람·이름·기억 중 최소 1개).
2. `antagonist`는 인물이 아니어도 된다(임대료·병·마감·눈·기억). 단 **화면에 존재**해야 한다.
3. 3화 또는 4화에 **중간 반전**, 5화 끝에 **최대 위기**, 최종화에 **부분 회수**를 둔다.
4. 시리즈 간 자기복제 금지: 같은 주제를 쓰더라도 무대·직업·관계·갈등 대상을 바꾼다.

## 5. 캡션 계약

- 결론·해석·감정 형용사 금지. **사실·행동·시간**만 쓴다.
- 마지막 캡션은 **질문** 또는 **미완의 행동**으로 끝낸다.
- 업로드 일정("N화는 아침에")·제작 사정·소재 출처를 캡션에 쓰지 않는다.

## 6. 게이트

### QA-EP1 (P1, 각본 잠금 전)
- `SYN`에 `STK`·`antagonist`·`EPQ-01`이 있다.
- `PLT`에 `Q`(질문 제기)·`NIF`(정보 공개) 비트가 각 1개 이상 있다.
- 6화 아크면 `H1–H5` 배치표가 있다.
- 권장(경고 모드): `series-bible.json`의 `engine`(매 회 이야기를 새로 만들어 내는 반복 갈등 한 문장, 이유, 1화 유형 `premise|non_premise`, 1화의 약속) — 없으면 `series_engine_missing` 경고([DES-72 §2.3](72-story-structure-profiles-and-craft-references.md)).
- 판정: 항목 하나라도 없으면 `REVISE`(fix target = 해당 `SYN`/`PLT` ID).

### QA-EP2 (P4, 콘티 잠금 전)
- 회차 C1에 `HK`가 있고 배경 단독 컷이 아니다.
- 회차 C4에 `NIF`와 `EPQ`가 있다.
- 회차 시작/끝 상태를 비교해 **변화 0**이면 `REVISE`.
- 연속성: 이전 화 `EPQ`의 답/미답 상태가 `CTY`에 기록되어 있다.

### QA-EP3 (P7, 게시 전 카피)
- 마지막 캡션이 질문 또는 미완의 행동이다.
- 일정·소재 출처·제작 용어가 없다.

## 7. 무성·비언어 제작에의 적용

- `DES-15`의 리듬 설계(이완·압축·홀드)는 **`HK`/`NIF` 확정 후**에만 시작한다. 리듬이 먼저 정해지면 정서 홀드가 서사를 대체한다.
- `DES-14`의 침묵은 '감정 표현'이 아니라 **정보 비대칭 생성 도구**로 쓴다(독자만 보는 것 1개/회차).
- 마지막 컷에 `데드팬 홀드` 또는 `풀백 리빌`을 쓰는 경우, 그 컷은 반드시 `NIF`를 담아야 한다.

## 8. 검사 도구 (제안)

`scripts/serial_lint.py --project ROOT --stage board`
- `EP01`: 회차 C1에 `hook_type` 없음
- `EP02`: 회차 C4에 `new_info`/`open_question` 없음
- `EP03`: 회차 시작/끝 `state_in`/`state_out` 동일(스테이시스)
- `EP04`: `SYN`에 `STK`/`antagonist` 없음
- `EP05`: 캡션에 일정·출처 문자열 포함

## 9. 회차 간 연속성 원장 (12회차 반영, warning 모드)

- **연재 판정 단일화**: `episode_structure`(`serial_episode`|`compilation`)에서 파생해 `00_brief/index.json`에 `serial`+`serial_basis`(근거)를 핀한다(`genre_dir.py build` 자동, 기존 프로젝트는 `scripts/series_bible.py pin-serial <ROOT>`). 수동 override는 `serial_override{serial, reason}` — 사유 없으면 무시하고 경고한다. 연재인데 `series-bible.json`이 없으면 경고(차단 아님, 보드에서 `series_bible.py draft`로 골격 생성). 단발·앤솔로지는 무검사.
- **bible 스키마**: `entities`는 CHR/LOC/PRP/WLD ID 참조만(미등록 경고), 회차 `state_delta`는 5축(`knowledge`/`possession`/`location_state`/`appearance`/`relationship`)+자유 `memo`. `forbidden_changes`는 `{entity, forbidden_state[, axis]}` 선언으로 state_delta와 기계 대조한다. 기존 자유형(`state_changes`, 문장형 forbidden)은 경고로 읽고 강제 마이그레이션하지 않는다.
- **EPQ·복선 원장**: `open_questions[{id, opened_ep, answered_ep}]`·`foreshadow[{id, planted_ep, payoff_ep, status}]`. 답한 화에 새 EPQ 없음, 선언된 최종화(`final_episode`)의 미답 EPQ·미회수 복선, 심은 적 없는 회수를 경고한다. 보드 `open_question`이 원장에 없으면 드러낸다.
- **회차 경계 대조**: 축별 누적 상태 vs 다음 화 `state_start` 선언. 근거 없는 번복은 경고, 항목에 `event` 근거를 붙이면 통과한다(기계는 반전을 막지 않고 근거 없는 번복만 드러낸다). 보드 마지막 컷 `state_out`은 종료 상태 후보로만 제안한다.
- **지식 비대칭 review 큐**: `audience_only` 사실을 인물이 단언하는 대사/캡션 후보를 표시한다. 자동 차단 금지, 최종 판단은 사람 몫이다.
- **합본·시즌·리캡 배지**: compilation이면 훅/클리프행어 중복과 리캡 삽입 지점을, 시즌 경계에서는 미답 EPQ 이월(`season_carryover` 선언)을 표시한다. `recap_required`는 이전 화 미답 EPQ+간격(`gap_days` 7일 이상/합본/시즌 경계)으로 계산해 선언과 대조한다.
- `EP04`/`SC07` 필드 검사는 주석·코드블록을 제외하고 제목 또는 `STK:` 라벨 형태만 인정한다(단어 언급만으로 통과하지 않는다).
- 검사 도구: `scripts/series_bible.py check <ROOT>`(경고는 exit 0, `--strict`에서만 실패), `serial_lint.py --series-bible <ROOT>/series-bible.json`(신규 finding은 `severity=warning`+`kind`, 기존 EP01–EP05 코드 재사용 — 코드 레지스트리 신규 등록은 별도 정리 시).
- **시리즈 엔진(DES-72 §2.3).** `series-bible.json`에 선택 필드 `engine {recurring_conflict, why_it_renews, pilot_type: premise|non_premise, pilot_promise}`. 연재(합본 제외)인데 `engine`이 없으면 `series_engine_missing`, 필드가 비면 `series_engine_incomplete`, `pilot_type` 값이 틀리면 `series_engine_pilot_type`(모두 warning, `series_bible.py check`).
