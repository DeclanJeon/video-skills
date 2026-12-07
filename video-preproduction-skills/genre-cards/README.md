# genre-cards — 장르별 연출 카드 (DES-20)

장르·플랫폼·길이·매체·연대·문화권별 **부서 지시**. 한 카드 = 분류 값 1개(`facet`), 한 지시 = 부서·단계·`key` 1개.
`scripts/gdk_query.py`가 장르 프로필(GPR)에서 부서별 지시 묶음(DIR)을 만들고, 감독이 콜시트에 핀으로 붙인다.

## 근거 수준 (과장 금지)
- `confidence: I` — 관행 기반(공개 연출 상식). **대부분이 여기에 속한다.** 영상 분석으로 검증한 것이 아니다.
- `confidence: O` — 출처가 있는 관측·문서(코퍼스 분석 결과, 나무위키 서술, 기존 규칙 팩). `evidence`에 출처를 적는다.
- `status: seed` — 기존 규칙 팩을 옮긴 것(`gdk_import_packs.py`). 문장은 원문 그대로다.
- `must/never` — `confidence: O` 이거나 `basis`(platform_fact·production_necessity·inherited_pack)가 있어야 한다. 아니면 `should`로 쓴다.

## 운영
- 검증: `python3 scripts/gdk_build.py` (오류 0이어야 한다). 새 `key`는 `keys.yaml`에 먼저 등록한다.
- 사용: `python3 scripts/gdk_query.py --request "틱톡 40초 호러 숏드라마" --all-depts`
- 같은 입력이면 같은 DIR이 나온다. `kb_version`이 카드 내용을 핀한다.
- 코퍼스 분석(웨이브 1)에서 확정된 새 연출 규칙은 **없다**. 호러 저조도 등 일부 관측만 `O`로 표기했고 `must`로 올리지 않았다.

## 검수 (must를 올리는 유일한 사람 경로)
1. `python3 scripts/gdk_review.py export --out review.md [--only-hard]` — 검수표를 만든다.
2. 사람이 `decisions.yaml`을 쓴다: `reviewer: 이름` + `decisions: {<id>: {decision: approve|revise|reject, note: …}}`.
3. `python3 scripts/gdk_review.py apply decisions.yaml` — approve는 `reviewed_by`를 기록하고, 검수된 지시는 `confidence=I`여도 `must/never`가 허용된다. reject는 지시를 삭제한다.
도구는 승인을 만들어 내지 않는다.


## reference pattern 카드 (수상작 코퍼스)

`reference_pattern.*` 카드는 장르 규칙이 아니라 지정된 레퍼런스 코퍼스의 반복 선택지다. `ai_awarded_short_common`은 Higgsfield Talent Contest 수상작 20편·2,750컷 분석에서 나온 seed다. 비수상 대조군이 없으므로 수상 원인이나 보장된 공식으로 읽지 않는다. 사용자가 수상작/수상작풍/Higgsfield winner/awarded AI short를 명시할 때만 제안하고, 독립 이중 판독·대조군 검증 전 `active` 승격은 금지한다.


## seed 메타데이터와 `--no-seed`

현재 `seed_used`/`--no-seed`는 legacy `GDC-seedpack.*` 이관 카드만 가리키는 호환 필드다. 일반 `status: seed` 카드는 자동 제외하지 않는다. 대신 DIR과 `index.json`은 실제 seed 카드 사용을 `card_status`, `seed_card_used`, `seed_cards`, `reference_ids`로 노출한다. reference pattern은 `may/should` soft 지시이며, 부서가 선택적으로 `genre_soft_conformance`에 채택/이탈을 기록한다.
