# 스토리 논리 점검 절차 (DES-69 QA-LOGIC)

대상: 연재(3화 이상) 또는 세계 규칙이 있는 이야기(시간 이동, 능력, 마법, 가상 독·기술). 단편 한 편은 면제한다.
계약: [DES-69](../../docs/design/69-story-logic-gate-contract.md). 도구: `scripts/story_logic.py`.

## 왜 별도 절차인가

훅·반전·개그·액션 개수와 QA1(시청 반응)은 **형식과 반응**을 본다. 이 절차는 **작품이 스스로 만든 약속과 규칙을 지켰는지**를 본다. 형식 점검이 전부 통과해도 이 점검을 하지 않으면 "논리 검수 완료"가 아니다.

## 순서

1. **각본을 쓰기 전에** `python3 scripts/story_logic.py init <ROOT> --series <이름>`으로 `story-logic.json`을 만든다. 채울 것:
   - `world_rules`: 세계 규칙 한 줄, 관련 `keywords`, 그 규칙이 **거짓으로 만드는 문구** `forbidden_phrases`, 대가 `cost`
   - `timeline`: 인물별 `origin_order`(원래 사건 순서)와 `arrival_order`(현재 시점에 도착한 순서). 두 순서가 어긋나면 `non_linear: true`와 `arrival_basis`(왜 어긋나는지)가 필요하다
   - `motivations`: 주인공이 마지막에 치르는 대가 `cost_of_choice`와 대가의 대상을 부르는 `cost_keywords`
   - `status`, `resources`: 신분·건강·법적 상태, 센 수 있는 자원(예: 침 개수)
2. **각본을 쓰면서 `threads`를 갱신한다.** 새 질문·위협·약속·부채가 생기면 그 자리에서 등록한다. 닫을 때는 `closure`(`resolved`/`carryover`/`dropped`)와 `closed_ep`를 쓰고, **닫는 장면에 나오는 낱말을 `closure_keywords`에 적는다.** 상태도 같은 방식(`resolution_keywords`).
   - 선언만으로는 증거가 아니다. 도구는 그 낱말이 해당 화 대본에 있는지 확인한다.
3. **규칙이 새로 생기거나 바뀌면 곧바로** `retrofit <ROOT>`를 실행해 이미 쓴 대사 중 영향 받는 줄을 확인하고, 문제없음을 확인한 뒤에만 `retrofit <ROOT> --ack R1 --note "이유"`로 닫는다. 규칙을 고치면 검토 기록이 다시 열린다.
4. **3화마다** `check <ROOT> --stage lite`. 시즌 마지막에 `check <ROOT> --stage full`.
5. **독립 리뷰.** `report <ROOT>`로 `LGR-1.md` 골격을 만든 뒤, **작성 컨텍스트와 분리된 리뷰어**가 SYN·PLT·SCR·`story-logic.json`만 읽고 채운다(작성자의 설명을 입력으로 주지 않는다). 서브에이전트를 쓸 수 없으면 작성 직후가 아닌 별도 턴에서 읽고 `reviewer_mode: inline`으로 표기한다.
   - `점검한 렌즈`에는 각 항목의 `verified: structural`(개수·존재) 또는 `verified: semantic`(의미)를 적고, `점검하지 않은 렌즈`를 **반드시 비우지 않는다**.

## 단계별 심각도

| 검사 | lite | full |
|---|---|---|
| LG03 열린 스레드, 종결 주장이 대본에 없음 | warning | **error** |
| LG05 해소되지 않은 상태, 해소 주장이 대본에 없음 | warning | **error** |
| LG08 대가가 앞 3개 화에 보이지 않음 | warning | **error** |
| LG10 독립 논리 리뷰 보고 | (검사 안 함) | **error** |
| LG06 비선형 도착 미선언·근거 없음, LG09 수치 자원 | error | error |
| LG01/LG02 규칙, LG04 미등록 사건, LG07 늦은 도입 | warning/review | warning/review |

`review`는 사람이 확인해 닫을 후보이며 종료 코드를 실패로 만들지 않는다. 의도한 미해결은 `closure: carryover`와 `carryover_note`로 선언하면 통과한다.

## 이 절차가 못 하는 것

- 이야기가 좋은지, 인물의 감정이 믿을 만한지, 한 인물이 태도를 바꾼 계기가 화면에 충분한지는 기계로 판정할 수 없다. 리뷰어 체크리스트(`LGR-1`)의 질문으로만 다룬다.
- 원장에 쓰지 않은 규칙·약속은 검사되지 않는다. `LG04`는 사건 낱말(체포·해임·중독 등)이 든 줄을 후보로 보여 줄 뿐이다.
- "통과"는 선언된 약속이 열려 있지 않다는 뜻이지 논리적으로 건전하다는 뜻이 아니다.
