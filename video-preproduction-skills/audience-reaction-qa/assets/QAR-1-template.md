# QAR-1 — 작성 양식

이 문서는 양식이다. 예시·미정 값은 정본으로 등록하지 않는다.

## 검수 조건

입력 핀 / reviewer_mode / demand / 판정 / 회차

기계 판독 줄(각각 한 줄, `이름: 값`): `verdict: PASS` 또는 `REVISE` 또는 `RETHINK`(하나만 기입) · `round: 1` · `reviewer_mode: inline` 또는 `subagent` · 선택 `residual_risk: …` · 선택 `blocking_exception: …`(권리·안전). 판정 줄이 없거나 `PASS | REVISE`처럼 미기입이면 게이트는 통과하지 않는다([DES-36 §5](../../docs/design/36-preproduction-completeness-contract.md)).

## 레인 A

관찰 근거와 표본 수 / 비교 불가 이유

## 레인 B

hypothesis / 대상별 이탈·공감·댓글·공유

## 레인 C

수요 근거 또는 unknown 및 최소 확인

## D. 구조 검수

레인 D(DES-70 §3.7). `story_lint.py --json` 결과를 증거로 붙이고 핵심 장면(`inciting`·`turn`·`crisis`·`climax`)마다 한 행씩 적는다: 갈등 · 시작 가치 · 끝 가치 · 전환점 위치 · `verified: structural` 또는 `verified: semantic`. 필드 존재만 본 판정은 structural, 장면 분석으로 내용을 본 판정은 semantic이다. structural뿐이면 판정에 "구조 검수 미완료"를 붙인다.

점검한 렌즈: …
점검하지 않은 렌즈: …(이 표가 비어 있으면 레인 D는 미완료)

`reviewer_mode`는 위 검수 조건의 줄을 따른다(독립 리뷰어가 아니면 `inline`과 한계를 적고, 레인 D 최종 `PASS` 대신 `draft_review`로 표기한다 — DES-97).

## 루브릭

R1–R8 점수와 각각의 근거. 레인 D 항목 R10(인과·주체성)·R11(장면 전환)·R12(주제 일관성)·R13(복선·회수)·R14(블라인드 화자 구분)·R15(직설·설명 대사 & 클리셰 가드)·R16(초고 이탈 방지)·선택 R17(공간 메타포 & 침묵 호흡, DES-99)도 함께 채점한다.

## 수정·잔여 위험

fix_id / target / owner / severity / evidence / instruction / acceptance
