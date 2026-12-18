# 해설·다큐·나레이션 대본의 논증 구조 (`story_mode=argument`일 때)

작법 관행 요약(`confidence: I`). 이야기 장르의 가치 변화는 여기서 "청자의 이해·믿음 상태 변화"로 바꿔 읽는다. 낭독 리듬은 `narration-rhythm.md`가 맡는다.

### 상황·전개·질문·답(SCQ)과 근거 피라미드
- 무엇: 도입부는 청자가 이미 동의하는 상황(S)에서 문제·전개(C)를 짚어 질문(Q)을 세우고, 본문은 핵심 답(A)을 먼저 말한 뒤 아래 근거들이 MECE로 답을 받치게 쌓는다.
- 언제: 해설·다큐·나레이션의 SYN `controlling_idea`와 PLT 논증 뼈대를 잡을 때.
- 쓰지 않을 때: 인물 갈등 중심의 허구 드라마 대본.
- 연결: SYN `story_core.controlling_idea`, PLT `value`·`conflict`. (출처: SRC-MINTO-PYRAMID Ch.1 pp.5–11, Ch.2 pp.18–19, Ch.4 pp.36–38, Ch.6 p.82)

### 한 편에 생각 하나, 관통선 하나
- 무엇: 영상 전체가 하나의 핵심 주장으로 모이고 모든 장면이 그 주장을 나르는 관통선 위에 있다.
- 언제: 정보가 많아 산만할 때, 핵심 주장(`controlling_idea`)을 쓸 때.
- 쓰지 않을 때: 모음집·연속 해설 시리즈(회차마다 하나).
- 연결: SYN `story_core.controlling_idea`(argument 필수 필드). (출처: SRC-KALIA-TED)

### 관측 사실과 해석·권고를 분리한다
- 무엇: 확인된 사실, 그에 대한 해석, 시청자에게 권하는 행동을 문장 단위로 따로 쓴다. 근거 없는 단정과 선택적 자료 사용을 경계한다.
- 언제: 데이터·통계·사례를 다루는 해설, 자동 생성 문장을 검토할 때.
- 쓰지 않을 때: 허구 이야기.
- 연결: `format.short_doc` 카드의 근거 규칙, 리스크 `medical_health`·`legal_real_case`(DES-74). (출처: SRC-DUCA-DATASTORY)

### 비트 이름 바꿔 읽기: 질문·증거·재해석·핵심 한 줄
- 무엇: 해설의 비트를 `question`(hook), `evidence`(escalation), `reframe`(turn), `takeaway`(button)로 부르고, 레지스트리의 `aliases.argument`가 이를 공용 기능에 연결한다.
- 언제: PLT `function:`을 쓸 때(공용 id를 적고 별칭은 메모로).
- 쓰지 않을 때: 드라마 대본.
- 연결: `references/story-beat-functions.yaml`. (출처: DES-70)

### 가치와 갈등을 해설식으로 쓴다
- 무엇: `value`는 "통념 + → -"처럼 청자가 믿던 것의 변화, `conflict`는 "통념 >< 증거"로 적는다. 갈등 필드(SL04)는 이 모드에서 검사하지 않는다.
- 언제: PLT 비트를 채울 때.
- 쓰지 않을 때: 인물이 등장하는 사건 중심 다큐(그때는 드라마 필드).
- 연결: PLT `value`·`conflict`, `story_lint` argument 규칙. (출처: DES-70)

### 나레이션 대본의 한 줄 호흡
- 무엇: 서술 뒤에 문맥 없이 서는 한 줄(일반 진리·재정의·호명)을 의도적으로 둔다. 낭독 쉼 계획은 별도 도구가 만든다.
- 언제: 나레이션 SCR을 쓴 뒤.
- 쓰지 않을 때: 대사극.
- 연결: `narration-rhythm.md`, `scripts/narration_pipeline.py`. (출처: DES-53)
