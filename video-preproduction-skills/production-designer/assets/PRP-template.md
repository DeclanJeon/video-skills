# PRP — 작성 양식

이 문서는 양식이다. 예시·미정 값은 정본으로 등록하지 않는다.

## 상태

초기 상태 / 소유자 / 변경·전달 / 노출 컷

## symbol

선택. 이 소품이 이야기에서 무엇을 뜻하고 언제 회수되는지(구조화 JSON). 의미는 `references/prop-symbol-matrix.csv`의 후보에서 고르되 문화·장르에 맞게 확정한다. `scripts/prop_symbol_check.py`가 도입→가독 노출→회수 순서와 회수 컷의 샷 크기·길이를 본다. 없으면 점검하지 않는다.

```json
{"meaning": "약속이 끝났음을 알리는 신호", "prop_kind": "ring", "introduced_cut": "S01-C03", "readable_cuts": ["S01-C03"],
 "transformations": [{"cut": "S01-C09", "state": "빼서 내려놓음", "meaning_shift": "약속의 철회"}], "payoff_cut": "S01-C14",
 "cultural_note": "반지를 끼는 손가락은 문화권마다 다르다"}
```
