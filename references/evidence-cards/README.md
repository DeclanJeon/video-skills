# 증거 카드 (evidence cards)

연출 규칙의 근거를 **출처 단위가 아니라 결정 규칙 1개 단위**로 기록한다(DES-61 §3.1). 카드는 원문을 복사하지 않고, 읽은 사람이 요약한 주장·수치 범위·위치 메모와 *환산 위험*을 담는다.

- 위치: `references/evidence-cards/<domain>/<card_id>.yaml` (파일 하나에 카드 하나)
- 스키마: [`_schema.md`](_schema.md) · 검사: `python3 scripts/evidence_card_check.py validate`
- **`status: unverified` 카드는 규칙의 `evidence_refs`로 인용할 수 없다.** 출처를 실제로 읽고(`read`) 위치(locator)를 적은 뒤에만 인용 가능하다.
- 출처 목록은 `references/knowledge-source-registry.csv`(접근·라이선스 확인 전 후보는 `access=unverified`).
