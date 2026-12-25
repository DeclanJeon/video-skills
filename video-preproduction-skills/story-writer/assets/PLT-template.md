# PLT — 작성 양식

이 문서는 양식이다. 예시·미정 값은 정본으로 등록하지 않는다.

비트 기능(`function`)은 `references/story-beat-functions.yaml`의 id(`hook`·`setup`·`inciting`·`escalation`·`contact`·`reveal`·`turn`·`crisis`·`climax`·`button`·`breather`)만 쓴다. 필드 문법과 길이별 필수 범위는 [DES-70](../../docs/design/70-story-core-and-script-to-directing-handoff.md) §3.2를 따른다. `breather`는 `mid`·`long`·`serial` 전용(전체 ≤15%, `SL03`·`SL04` 면제, [DES-97](../../docs/design/97-story-craft-voice-cliche-and-lint-hardening.md)).

## B01

function: hook
scene: S01
t: 0-3
window: hook
summary: 씬 / 비트 기능 / 시작–끝 / 관찰되는 변화 / 차용 원장 핀

## B02

function: turn
scene: S02
t: 20-30
value: <가치 축> + → -
conflict: CHR-01 >< CHR-02 (<무엇을 두고>)
turn: action — <전환을 일으키는 행동>
link: but
choice: <주인공이 대가를 알고 고르는 행동(crisis·climax에서 필수)>
emotion: <EMO-nn 또는 관객 라벨>
knowledge: audience_only — <관객만 아는 정보>
setup_payoff: pays SP-01
status_shift: <인물 간 우위 이동>

## setups

복선·회수 원장. 연재·세계 규칙 작품은 THR이 정본이고 이 표는 `thr` 열로 연결만 한다.

| SP | 종류 | 심는 비트 | 회수 비트 | 회수 방식 | thr |
|---|---|---|---|---|---|

## 씬 리스트 (mid·long만)

| 씬 | 비트 | 한 줄 | 가치 ± | 갈등 >< | 길이(초) |
|---|---|---|---|---|---|

## subplot_weave (long·serial 선택, DES-97)

메인(A)과 서브플롯(B/C)이 교차하는 추적표. 연속 3행 이상 비어 있는 플롯은 `story_lint` SL17이 공백으로 알린다.

| 회차/막 | A-플롯 | B-플롯 | C-플롯 |
|---|---|---|---|

## ensemble_threads (long·serial 다중 앙상블 선택, DES-99)

3갈래 이상 독립 인물군이 교차·수렴하는 앙상블 구조표. 수렴 회차/씬이 비어 있거나 고립된 스레드는 `story_lint` SL20이 알린다.

| 스레드 ID | 중심 인물군 | 독립 목표 | 교차 구간 | 수렴 회차/씬 |
|---|---|---|---|---|

## 비트 구간 선언 (선택)

비트 섹션(`## Bnn`) 안에 한 줄 `window: hook|setup|escalate|turn|ending`을 적으면 `short_structure_check.py`가 보드 컷 시각으로 그 비트가 해당 구간(총길이 대비 %, 프로필은 길이로 선택) 안에 있는지 본다(`ST01`/`ST02`). 선언이 없으면 `function`에서 파생한다. 둘 다 없는 비트는 판정하지 않는다.
