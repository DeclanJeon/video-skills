# DES-70 — 스토리 코어 강화와 대본→연출 인계 계약 (Story Core & Script-to-Directing Handoff)

- **문서 ID:** `DES-70` · **버전:** `draft-r2`(r1의 DES-69 번호를 QA-LOGIC에 양보하고 재번호, QA-LOGIC 통합) · **작성일:** 2026-12-18
- 상태: `active`
- **상위/연계 계약:** [DES-01](01-pipeline-and-gates.md)(P1·QA1) · [DES-03](03-artifact-index.md)(SYN/PLT/SCR·보드 `beats` 열) · [DES-04](04-qa1-audience-reaction.md)(QA1 루브릭) · [DES-14](14-nonverbal-visual-storytelling-contract.md)(무대사) · [DES-17](17-episodic-serial-contract.md)(연재 STK·EPQ·NIF) · [DES-21](21-genre-reference-corpus-pipeline.md)(`narrative_function`) · [DES-36](36-preproduction-completeness-contract.md)(프리 완결) · [DES-57](57-emotion-direction-thread-and-previs-grammar-check.md)·[DES-58](58-direction-matching-layer.md)(감정→부서 규칙) · [DES-62](62-shortform-planning-structure-and-delivery-gaps.md)(target_emotion·window·관계 역학) · [DES-66](66-script-to-directing-compiler.md)(DPLAN 컴파일러) · [DES-67](67-directing-quality-benchmark-and-gap-gate.md)(판단 체크리스트) · [DES-68](68-sonic-dramaturgy-and-listening-qa-contract.md)(voice_moments)
- **병행 계약:** DES-69 스토리 논리 게이트 `QA-LOGIC`(설계안: `docs/superpowers/specs/2026-12-18-story-logic-gate-design.md`, 구현 시 `69-story-logic-gate-contract.md`) — "작품이 스스로 만든 약속·규칙·상태를 지켰는가"(일관성 렌즈). 이 문서는 "장면이 바뀌고 인과·선택이 있는가"(극적 구조 렌즈)를 맡는다. 경계는 §3.10.
- **짝 문서:** [DES-71](71-story-choices-and-orchestrator-bridge.md)(사용자 선택지·브릿지) · [DES-72](72-story-structure-profiles-and-craft-references.md)(길이별 구조·작법 참조·근거)
- **적용 부서:** `story-writer`(소유), `audience-reaction-qa`(QA1 레인 D), `production-director`(DNT·DPLAN), `performance-director`, `cinematographer`, `film-editor`, `sound-designer`, `storyboard-artist`, `production-qa`

## 1. 문제

대본(SYN·PLT·SCR)은 이야기의 뼈대이고, 이후 모든 부서의 연출 판단(감정 표현·샷 크기·구도·컷 전환·소리)은 이 뼈대에서 출발한다. 현재 스킬은 뼈대의 **앞뒤 장치**(훅·엔딩 매트릭스, 연재 연속성, 연출 컴파일러, 나레이션 리듬)는 촘촘하지만, **뼈대 자체를 설계하는 항목**과 **뼈대를 연출로 넘기는 구조화된 통로**가 비어 있다.

### 1.1 이미 있는 것 (재사용)

| 항목 | 위치 |
|---|---|
| 로그라인·약속과 보상·target_emotion | `story-writer/assets/SYN-template.md`, `scripts/target_emotion_check.py`(TE01–TE04) |
| 비트 `Bnn`·씬 배정·`window:` | `story-writer/assets/PLT-template.md`, `scripts/short_structure_check.py`(ST01–ST07) |
| 대사 `Dnnn`·전달 메타 | `story-writer/assets/SCR-template.md` |
| 연재 STK·antagonist·EPQ·NIF·훅 배치 | DES-17, `serial_lint.py`, `series_bible.py` |
| 훅·엔딩 전술 | `story-writer/references/hook-ending-matrix.csv` |
| 피치 2–3개 비교 | `story-writer/SKILL.md`(세로극·갈등 미정일 때만) |
| 감정→부서 규칙 | `performance-director/references/emotion-direction-matrix.csv`(`scene_function`·`status_shift`·`transition_rule`·`hook_rule`) |
| 연출 노트 서브텍스트 | `production-director/assets/DNT-template.md`(감독이 P2 뒤 작성) |

### 1.2 빠진 것 — 스토리 능력

| 공백 | 현재 | 결과 |
|---|---|---|
| 주제·통제 아이디어 | `theme`/`controlling idea` 0건 | 결말이 "무엇을 말하는가" 없이 사건 정리로 끝난다 |
| 주인공의 극적 설계(원하는 것·필요한 것·결함) | 인물 욕망은 P2 `character-designer` persona에서야 등장 | 각본이 인물 동기 없이 쓰이고, 사후 페르소나가 각본을 따라간다 |
| 적대 세력·잃을 것 | 연재(DES-17)만 필수 | 단발 작품은 판돈 없이 통과 |
| 장면이 바꾸는 것(가치 변화) | 없음 | 장면이 "일어난 일"만 있고 "바뀐 것"이 없다 |
| 갈등 선언 | 없음 | 장면마다 누가 무엇에 맞서는지 불명 |
| 인과 연결 | `therefore` 0건 | "그리고 나서" 나열형 플롯이 통과 |
| 단발 작품 복선·회수 | 연재 bible·보드 소품(`prop_symbol_check`)만 | P1에서 심고 거두는 짝을 점검하지 못한다 |
| 위기 비트의 주인공 선택 | 없음 | 수동적 주인공(사건이 대신 해결) 통과 |
| 시작·끝 이미지 대비 | 루프 관점(DES-62)만 | 변화의 시각적 증거가 설계되지 않는다 |

### 1.3 빠진 것 — 연출로 넘기는 통로

1. **비트 어휘 5종 병존.** PLT `window`(`hook|setup|escalate|turn|ending`), DPLAN `function`(`hook|escalation|contact|reveal|turn|button`, `directing_compiler.py:261`), DES-21 `narrative_function`(`inciting|reversal|climax|payoff|cliffhanger…`), DES-17 `C1–C4`·`H1–H5`, DES-32 5대 비트. DES-67 체크리스트는 "비트 기능을 PLT에 명시했는가"를 묻지만 PLT 양식에는 기능 필드가 없다.
2. **컴파일러가 PLT를 읽지 않는다.** `directing_compiler.py:250-275`는 SCR 본문 키워드(`손`·`시선`→contact, `결심`→turn)로 기능을 추측한다. 작가가 확정한 구조가 아니라 단어가 연출을 정한다.
3. **`beat_ref` 하드코딩.** `directing_compiler.py:766` `"PLT@v1.B{i+1:02d}"` — PLT 버전·실제 비트 ID와 무관하게 SCR 섹션 순번으로 만든다. 보드 `beats` 열(`PLT@v2.B03`)과 대조가 깨진다.
4. **서브텍스트의 재작성.** 작가의 의도된 속뜻이 기록되지 않아, 감독(DNT `서브텍스트`)과 연기 부서(표면/진심)가 각본을 다시 해석해 만든다. 같은 대사가 부서마다 다른 의도로 연출될 위험.
5. **게이트가 형식만 본다.** `cp2/stage_gate.py:224-276` `check_script`는 SC01–SC10(로그라인 비어 있지 않음, Bnn↔Snn 배정, Dnnn 중복)만 본다. `stage_bridge.py:706` P1 필수 명령은 `index_lint --stage script` 하나, QA1 필수 명령은 없다.
6. **QA1은 반응만 본다.** DES-04 R1–R9는 훅·명료성·감정 곡선·신선도·보상·반응·플랫폼·리스크다. 장면 전환·인과·주체성·주제 일관성 같은 각본 완성도 기준이 없다.

## 2. 원칙

1. **대본이 뼈대다.** 연출 판단은 대본의 구조 필드에서 출발하고, 대본 원문 키워드 추측은 폴백이다.
2. **구조는 도구이지 강제 틀이 아니다.** 3막·15비트 같은 공식을 모든 작품에 강제하지 않는다. 길이·경로별로 필요한 필드만 요구한다(§3.1 표, DES-72 길이 계층).
3. **소유권 유지.** 작가는 "무엇이 바뀌고 왜 바뀌는가"(가치·갈등·인과·의도된 속뜻)를 쓴다. 표정·FACS(연기), 렌즈·샷·구도(촬영), 컷 길이(편집)는 각 부서 정본으로 남는다. 작가 필드는 그 부서들의 **입력**이다.
4. **경고 모드로 시작.** 새 검사는 모두 warning이다. `gate_strict=true`(DES-67 §2.3.4)에서만 차단으로 승격한다. 기존 프로젝트는 소급 차단하지 않는다(§7).
5. **근거 정직성.** 작법서 원칙은 실측 데이터가 아니다. 이 문서가 인용하는 작법 개념은 모두 `confidence: I`이며 출처 ID(DES-72 §2.6)를 붙인다. 책 문장은 복제하지 않는다.

## 3. 결정

### 3.1 SYN — `## story_core` 블록 (신설)

SYN에 제목 `## story_core` 아래 첫 ```` ```json ```` 펜스 블록 하나를 둔다(`target_emotion` 블록과 같은 방식). 기존 `## 로그라인`·`## 약속과 보상`·`## target_emotion`은 유지한다. `logline`이 두 곳에 있으면 `story_core.logline`이 정본이고 SC02는 어느 쪽이든 만족한다.

```json
{
  "story_contract": 2,
  "length_tier": "micro|short|mid|long|serial (선택 override, 사유 필수 — 없으면 GPR duration_s로 파생, DES-72 §2.1)",
  "length_tier_reason": "",
  "logline": "…",
  "logline_check": {"irony": "…", "picture": "…", "audience": "…"},
  "controlling_idea": {"value": "정의", "charge": "+", "cause": "숨긴 증거를 스스로 꺼낼 때"},
  "protagonist": {
    "id": "CHR-01",
    "want": "외적 목표(화면에서 보이는 것)",
    "need": "내적 필요(본인은 모르는 것)",
    "flaw": "목표를 막는 자기 결함",
    "ghost": "선택: 결함의 원인이 된 과거",
    "decision_rule": "압박 때 고르는 행동 원칙"
  },
  "opposition": {"kind": "person|system|nature|self|time", "ref": "CHR-02", "wants_same": "주인공과 같은 것을 다른 방식으로 원하는가", "on_screen": "화면에 보이는 형태"},
  "stakes": {"STK": "잃을 수 있는 것", "visible_as": "화면에서 확인되는 형태"},
  "ending": {"type": "up|down|ironic|open", "value_shift": "정의: - → +"},
  "prototype": "romantic|heroic|sacrificial|revenge|mystery|comic|none",
  "bookends": {"opening_image": "…", "final_image": "…", "relation": "opposite|echo|loop"}
}
```

| 필드 | 의미 | 근거(개념) |
|---|---|---|
| `logline_check` | 아이러니(기대와 어긋나는 핵심), 떠오르는 그림, 대상 관객 3점 점검 | SRC-SNYDER-STC |
| `controlling_idea` | "어떤 가치가, 무엇 때문에, 어느 쪽으로 끝나는가" 한 문장 | SRC-MCKEE-STORY |
| `protagonist.want/need/flaw` | 외적 목표·내적 필요·결함 | SRC-TRUBY-ANATOMY, SRC-MOVSHOVITZ-PIXAR |
| `opposition` | 같은 것을 두고 다투는 적대 세력. 인물이 아니어도 되지만 화면에 존재 | SRC-TRUBY-ANATOMY, DES-17 §4 |
| `ending.type` | 긍정·부정·아이러니·열린 결말 | SRC-MCKEE-STORY |
| `prototype` | 서사 원형 → target_emotion 기본값 후보(DES-72 §2.5) | SRC-HOGAN-MIND |
| `bookends` | 시작과 끝 이미지의 관계(반대=변화의 증거, 루프는 DES-62 `loop_plan`과 연결) | SRC-SNYDER-STC |

**길이·경로별 필수 범위**(DES-72의 길이 계층 이름을 쓴다):

| 계층 | 필수 | 권장 |
|---|---|---|
| `micro`(≤60초) | `logline`, `protagonist.want`, `opposition.on_screen`, `stakes.STK`·`stakes.visible_as`, `ending.type` | `controlling_idea`, `bookends` |
| `short`(1–3분) | 위 + `controlling_idea`, `bookends` | `need`, `flaw` |
| `mid`·`long`(3분 초과) | 위 + `need`, `flaw`, `decision_rule`, `opposition.wants_same` | `ghost`, `prototype` |
| `serial` | 위 + DES-17 필수(`STK`·`antagonist`·`EPQ-01`) | 시리즈 엔진(DES-72 §2.3) |
| `story_mode=argument`(해설·다큐) | `logline`, `controlling_idea` | 나머지는 DES-72 §2.5d 논증 필드로 대체 |
| `story_mode=ad` | `ad_blueprint.json`(DES-40)이 정본. `story_core`는 `logline`·`ending.type`만 | — |
| `story_mode=mv` | 선택 | `bookends` |

`story_mode` 판정은 DES-71 §2.7(`00_brief/index.json`의 `story_mode`, 없으면 `drama`로 보고 `story_lint`가 가정을 info로 알린다).

**`stakes`·`protagonist`와 DES-69 `MOT`:** `MOT`(동기·대가 카드)가 있는 프로젝트(연재·세계 규칙 장르)에서는 `story_core.protagonist.want`·`stakes.STK`가 **원천**이고 `MOT`는 그 값을 복사해 `lose_if_fail`·`cost_of_choice`·`who_pays`·화면 씬 ID를 덧붙인다. `stakes.visible_as`는 `MOT`의 "화면에 보인 씬 ID"와 같은 대상을 가리켜야 하며, 다르면 `MOT`를 고치거나 `RUL`을 남긴다. `MOT`가 없는 단발 작품은 `story_core`만으로 충분하다. 존재 검사만으로 통과하지 않도록(DES-69 RC7) `visible_as`는 "화면에서 보이는 사람·물건·장소"여야 하고 추상어(명예·행복)만이면 SL01이 알린다(휴리스틱: `CHR-`/`PRP-`/`LOC-` 참조 또는 구체 명사 없음).

**경계:** `protagonist.decision_rule`과 `character-designer` persona의 `결정 규칙`이 다르면 SYN이 우선이다(각본이 먼저 잠긴다). character-designer는 P2에서 이 값을 **복사·구체화**하고 바꾸려면 `RUL`을 남긴다.

### 3.2 PLT — 비트 구조 필드 (확장)

`## Bnn` 섹션 안에 `key: value` 줄을 둔다(기존 `window:` 파서와 같은 형식). 첫 줄 위치는 자유.

```markdown
## B04
function: reveal
scene: S03
t: 38-46
value: 신뢰 + → -
conflict: CHR-01 >< CHR-02 (장부를 숨긴 쪽 vs 찾는 쪽)
turn: revelation — 서랍 속 두 번째 장부
link: but
choice: CHR-01이 장부를 경찰 대신 동생에게 건넨다
emotion: EMO-14
knowledge: audience_only — 동생이 이미 사본을 가졌다
setup_payoff: pays SP-02
status_shift: CHR-02 높음→낮음
summary: …
```

| 필드 | 필수(계약 2) | 의미 | 하류 소비자 |
|---|---|---|---|
| `function` | ● | §3.4 레지스트리 ID | `directing_compiler` 비트 기능, `short_structure_check` window 파생, sound-designer 우선 컷 |
| `scene` | ● | `Snn`(기존 SC10과 같은 규칙) | 보드 `scene` |
| `t` | ○ | 계획 구간(초) | `story_lint` SL12, compiler `duration_s` 힌트 |
| `value` | ● (hook 제외) | 가치 축 + 시작 전하 → 끝 전하(`+`/`-`/`±`) | performance(정점·정착), cinematographer(전환 비트 샷 변화), DNT `장면 목표` |
| `conflict` | ● | `A >< B` + 무엇을 두고 | performance(목적·장애), blocking |
| `turn` | ○ (`turn`·`reveal`·`climax`는 ●) | 전환 원인: `action — …` 또는 `revelation — …` | cinematographer·film-editor 전환점 |
| `link` | ○ (B01 제외 권장) | 직전 비트와의 관계 `but`(그런데) · `therefore`(그래서) · `and_then`(그리고) | film-editor(`but`=리듬 끊기 후보), story_lint SL05 |
| `choice` | ○ (`crisis`·`climax`는 ●) | 주인공이 대가를 알고 고르는 행동 | performance, SL07 |
| `emotion` | ○ | `EMO-nn`(감정 매트릭스) 또는 관객 라벨 | DPLAN `emotion_id` 우선 입력(§3.5) |
| `knowledge` | ○ | `audience_only`/`character_learns`/`shared` — 내용 | DES-17 NIF, cinematographer(인서트·POV), series_bible 지식 비대칭 |
| `setup_payoff` | ○ | `plants SP-nn` / `pays SP-nn` | §3.2 원장, `prop_symbol_check` 연결 |
| `status_shift` | ○ | **인물 간 우위(권력 관계) 이동**. DES-69 `STA.status`(신분·법적·고용 상태)와 다른 축이다. 해임·구속 같은 상태 변화는 `STA`에, 누가 위에 서는가는 여기에 쓴다 | `relationship_dynamics_check`의 `status_shift` 트리거, performance `power_relation` |

**값 문법(파서 계약):** 키는 줄 시작 `^\s*<key>\s*:`. `value`는 `<가치 축> <전하> → <전하>`(전하 ∈ `+`·`-`·`±`, 화살표는 `→`와 `->` 모두 허용). `conflict`는 `<주체> >< <주체>`, 괄호 안은 자유 메모. `turn`은 `action|revelation — <내용>`. `t`는 `<시작초>-<끝초>`. `setup_payoff`는 `plants|pays SP-nn`(쉼표로 여러 개). 알 수 없는 키는 무시하고 보존한다. 값이 문법에 맞지 않으면 해당 필드를 빈 값으로 보고 관련 SL 코드를 낸다.

PLT 문서 수준 섹션(신설):

- `## setups` — 복선·회수 원장 표: `SP-nn | 종류(prop/line/knowledge/skill/place) | 심는 비트 | 회수 비트 | 회수 방식 | thr`. 소품 복선은 `PRP`의 `## symbol`(DES-62 §4.11)로 P2에서 이어진다.
  - **정본 규칙:** 단발 작품은 이 표가 정본이다. 연재(`serial=true`)이거나 세계 규칙 장르(`world_rules=true`)여서 DES-69 `THR`(스레드 원장, 구현: 프로젝트 루트 `story-logic.json`의 `threads[].id`)이 있으면 **`THR`이 정본**이고, `SP-nn` 행은 `thr: Tnn`으로 연결만 한다(회차 내부 비트 수준의 심기·회수 위치 기록용). `THR`에 없는 `SP-nn`은 DES-69 LG04(미등록 약속) 후보로 넘긴다. 기존 `series-bible.json` `foreshadow`는 `THR`의 부분집합이라는 DES-69 정의를 따른다.
- `## 씬 리스트` — `mid`·`long` 계층만(DES-72 §2.4).

### 3.3 SCR — 씬 머리 블록과 대사 의도 (확장)

씬마다 머리에 3줄을 둔다. 지문·대사 형식은 유지한다.

```markdown
## S03 — 실내, 사무실 · 밤
목표: CHR-01은 장부를 들키지 않고 가져 나간다
장애: CHR-02가 늦게까지 남아 있다
전환: B04 (신뢰 + → -)

지문(관찰 가능한 행동만)…

- D012: 아직 안 갔어?
전달 메타: CHR-01 / 보통 / "아직" / 0.4s / 온
의도: 표면=안부, 속뜻=빨리 나가라 / 전술: 떠보다
```

- `목표`·`장애`는 이 씬에서 시점 인물이 원하는 것과 막는 것(SRC-HOOKS-ACTING "장면은 협상", SRC-MCKEE-STORY 장면 분석).
- `전환`은 이 씬이 담당하는 비트와 가치 변화. PLT와 같은 값을 참조만 한다(중복 정의 금지 — PLT가 정본).
- `의도:` 줄(선택)은 **작가의 의도된 속뜻 초안**이다. `performance-director`가 라인의 표면/진심 정본을 확정할 때 이 줄을 입력으로 쓰고, 다르게 해석하면 `override_reason`을 남긴다. 전술은 동사 하나(떠보다·밀어내다·달래다·찌르다…). 대사 기술 기준은 DES-72 §2.5b.
- 감정 형용사 지문("슬프게 말한다")은 쓰지 않는다. 행동과 의도로 쓴다(기존 무성 서사 원칙과 동일).

### 3.4 비트 기능 단일 레지스트리 `references/story-beat-functions.yaml` (신설)

모든 문서·스크립트의 비트 이름은 이 파일의 `id`로 수렴한다. 기존 어휘는 `aliases`·`maps_to`로 남기고 지우지 않는다.

```yaml
schema: story-beat-functions-v1
functions:
  - id: hook
    definition: 설명 없이 갈등·이상·위협을 먼저 보여 주는 진입
    window: hook
    dplan_function: hook
    des21: [hook]
    des17: [C1]
    aliases: {ko: [훅, 오프닝], bs2: [opening_image]}
  - id: setup
    definition: 인물·세계·판돈을 행동으로 확정
    window: setup
    dplan_function: {value: escalation, fallback: true}
    des21: [setup]
    aliases: {bs2: [theme_stated, set_up]}
  - id: inciting
    definition: 일상을 깨고 주인공에게 목표를 강요하는 사건
    window: setup
    dplan_function: {value: escalation, fallback: true}
    des21: [inciting]
    aliases: {ko: [사건 발단], bs2: [catalyst]}
  - id: escalation
    window: escalate
    dplan_function: escalation
    des21: [escalation]
    des17: [C2]
    aliases: {bs2: [fun_and_games, bad_guys_close_in]}
  - id: contact
    window: escalate
    dplan_function: contact
  - id: reveal
    window: turn
    dplan_function: reveal
    des21: [reveal]
  - id: turn
    definition: 예상과 결과가 어긋나 방향이 바뀌는 지점(중간 전환 포함)
    window: turn
    dplan_function: turn
    des21: [reversal]
    des17: [C3]
    aliases: {bs2: [midpoint]}
  - id: crisis
    definition: 주인공이 대가를 알고 양자택일하는 순간
    window: turn
    dplan_function: {value: turn, fallback: true}
    aliases: {bs2: [all_is_lost, dark_night_of_the_soul]}
  - id: climax
    window: ending
    dplan_function: {value: reveal, fallback: true}
    des21: [climax, payoff]
    aliases: {bs2: [finale]}
  - id: button
    definition: 마지막 반응·질문·이미지
    window: ending
    dplan_function: button
    des21: [cliffhanger]
    des17: [C4]
    aliases: {bs2: [final_image]}
overlays:                # 경로 전용 비트 → 공용 id 매핑(경로 계약이 정본)
  DES-32: {task_entry: hook, escalation_cycle: escalation, mce: reveal, human_pause: turn, insider_truth: button}
  DES-17: {C1: hook, C2: escalation, C3: turn, C4: button}
```

- 최종 값(정의·별칭 전체)은 구현 단계에서 기존 문서를 대조해 확정한다. 위는 골격이며 `dplan_function.fallback: true`는 DPLAN 프로파일에 해당 기능 기본값이 없다는 뜻이다(DES-66의 `escalation→turn→contact→hook` 체인 대신 이 매핑이 우선).
- `window`는 없으면 `function`에서 **파생**한다. 둘 다 적혀 있으면 각 도구는 자기 필드만 읽는다(`short_structure_check`는 `window`, `directing_compiler`는 `function`). 어느 도구도 다른 필드를 덮어쓰지 않으며, 불일치는 `story_lint` SL09가 알린다(기존 프로젝트 호환).
- DES-67 체크리스트·`story-writer/SKILL.md`의 "hook/escalation/turn/reveal/button" 문구는 이 레지스트리 참조로 바꾼다.

### 3.5 컴파일러 연동 (`directing_compiler.py` 변경)

1. **입력:** `plan`에 `--plt <PLT.md>`를 추가한다. `--project <ROOT>`가 있으면 `01_story/PLT*.md`(없으면 `01_script/`)를 자동 탐색한다.
2. **기능 결정 우선순위:** PLT `function`(confidence 1.0, `source: plt`) > SCR 헤딩 명시(0.9) > 위치(0.7) > 키워드(기존). PLT가 있으면 SCR 키워드 분류는 실행하지 않는다.
3. **`beat_ref`:** 실제 PLT 비트 ID와 원장 핀 버전(`ledger.json`의 `PLT@vN`, 없으면 파일 헤더)을 쓴다. 해소 불가 시 `PLT@unpinned.Bnn`과 신규 경고 `DC-11 beat_ref_unresolved`. 하드코딩 `PLT@v1` 제거.
4. **감정:** PLT `emotion`이 `EMO-nn`이면 `direction_matrix.py` 텍스트 매칭보다 우선(`emotion_source: plt`).
5. **비트 스토리 필드 전달(힌트, 강제 아님):** DPLAN `beats[]` 항목에 선택 객체 `story`를 추가한다: `{value, conflict, turn, link, choice, knowledge, status_shift, setup_payoff, scene_head:{goal, obstacle}, intent_refs:[Dnnn]}`(PLT·SCR 값 그대로, 없는 키는 생략). `dept_packets` 항목 형식(`{rule, ref, beats}`)과 DC-06 요건은 **바꾸지 않는다** — 부서는 패킷의 `beats` 참조를 따라 `beats[].story`를 읽는다. `story`는 `plan_sha256` 계산에 포함되므로 PLT가 바뀌면 DPLAN도 새 해시가 된다(`plan_check.py`의 최신성 대조가 그대로 작동). 각 부서가 정본 판단을 하고, 다르게 고르면 `override_reason`. 부서별로 읽는 필드:

| 부서 | 받는 PLT/SCR 필드 | 쓰임 예 |
|---|---|---|
| performance-director | `value`, `conflict`, SCR `목표/장애`, `의도:`, `status_shift`, `choice` | 시작→정점→정착 설계, 표면/진심 확정 |
| cinematographer | `function`, `turn`, `knowledge`, `value` 전하 반전 비트 | 전환 비트의 샷 크기 변화·시점(POV/인서트) 후보 |
| film-editor | `link`, `turn`, `t` | `but` 비트 앞 리듬 끊기, `therefore` 연속 흐름, 전환점 컷 |
| sound-designer | `function`(reveal·turn·button), `knowledge` | DES-68 우선 컷 추론(기존 유지) |
| storyboard-artist | `bookends`, `setup_payoff` | 첫·끝 패널 대비, 복선 노출 컷 |
| production-director | 위 전부 | DNT `장면 목표`·`서브텍스트` 초안 자동 채움(감독이 확정) |

6. `check`는 기존 DC-01..09를 유지하고 DC-11만 추가한다(구현 시 확인: `DC-10`은 `plan_check.py`가 이미 원장 핀 불일치에 쓰므로 번호를 DC-11로 정정). PLT 없는 기존 프로젝트는 지금과 동일하게 동작한다.

### 3.6 대본 구조 검사기 `scripts/story_lint.py` (신설, 경고 모드)

위치: `video-preproduction-skills/scripts/story_lint.py`. 외부 호출 없음·결정적.

```
python3 video-preproduction-skills/scripts/story_lint.py --project <ROOT> [--json] [--strict]
```

| 코드 | 내용 | 비고 |
|---|---|---|
| SL01 | `story_core` 블록 없음 또는 길이·경로별 필수 필드 누락(§3.1 표) | 계약 2만 |
| SL02 | `controlling_idea`의 `value`·`cause` 중 빈 값 | |
| SL03 | 비트 `value` 없음 또는 시작=끝(가치 변화 없음) | `hook`·`setup`·`button` 제외(구현 시 `button` 추가: 마지막 반응·여운은 가치가 바뀌지 않을 수 있음), 무성 비트도 적용 |
| SL04 | 비트 `conflict` 없음 | `story_mode=argument`는 DES-72 논증 규칙으로 대체 |
| SL05 | `and_then` 연결이 2회 이상 연속 | 나열형 플롯 의심 |
| SL06 | `SP-nn` 심고 회수 없음 / 회수만 있음 / 회수가 심기보다 앞 | `story-logic.json`(`threads`)이 있으면 경고를 내지 않고 DES-69 LG03/LG04에 맡긴다(이중 보고 금지). `thr` 연결이 없거나 원장에 없는 `SP-nn`은 "THR 미등록" info |
| SL07 | `crisis`·`climax` 비트에 `choice` 없음 | 광고 제외 |
| SL08 | 첫 비트 가치 전하 = 마지막 비트 가치 전하(전체 변화 없음) | `ending.type=open` + 사유면 info |
| SL09 | `function`이 레지스트리에 없음 / `function`과 `window` 불일치 | |
| SL10 | SCR 씬에 `목표`·`장애`·`전환` 머리 없음, 또는 `전환`이 PLT에 없는 비트 | |
| SL11 | `bookends` 미선언(루프 아님) | info |
| SL12 | 비트 `t`가 길이 계층 위치 시드 밖 | DES-72 §2.1, info |

- 코드는 구현 전에 `python3 scripts/lint_code_registry.py add --code SL01 --owner DES-70 --tool video-preproduction-skills/scripts/story_lint.py --severity warning --summary "…"`로 등록한다(`SL` 접두사 미사용 확인: 2026-12-18 레지스트리).
- `--strict`는 SL01·SL03·SL09만 error로 올린다. 나머지는 계속 warning이다(창작 판단 영역).
- 출력은 사람 읽기용 한 줄 요약(`DES-71` 진단 카드 입력)과 JSON을 함께 낸다. JSON은 `{schema:"story-lint-v1", contract, story_mode, length_tier, findings:[{code, severity, target, message, fix_hint}], lenses_checked:[...], lenses_not_checked:[...]}`. `lenses_not_checked`에는 이 도구가 보지 않는 렌즈(규칙·타임라인·상태 이월 = DES-69, 의미 판단 = QA1 레인 D)를 항상 적는다(DES-69 RC8 재발 방지).
- 입력 탐색은 `cp2/stage_gate.py`의 기존 `_first(project, ("story",), "SYN*.md")` 규칙을 재사용한다(`01_story`/`01_script`). `story_mode`·`serial`은 `00_brief/index.json`, 길이는 `story_core.length_tier` → GPR `duration_s` 순.

### 3.7 QA1 레인 D — 구조 검수 (DES-04 확장)

DES-04 §3에 레인 D를 추가한다. 레인 A(관측)·B(가설)·C(수요)와 **합산하지 않는다**.

1. 입력: `story_lint.py --json` 결과, SYN `story_core`, PLT, SCR.
2. 핵심 장면(기능 `inciting`·`turn`·`crisis`·`climax`) 각각에 장면 분석 5단계를 적용한다: 갈등 정의 → 시작 가치 → 비트로 쪼개기 → 끝 가치 비교 → 전환점 위치(SRC-MCKEE-STORY). 결과는 표 1행씩.
3. 루브릭 추가:

| 코드 | 기준 | 1점 | 3점 | 5점 |
|---|---|---|---|---|
| R10 | 인과·주체성 | 사건이 주인공 밖에서 해결되거나 비트가 나열 | 인과는 있으나 위기 선택이 약함 | 모든 전환이 앞 비트의 결과이고 위기에서 주인공이 대가를 알고 고름 |
| R11 | 장면 전환 | 가치가 바뀌지 않는 씬이 절반 이상 | 일부 씬만 바뀜 | 모든 씬이 최소 한 가치를 바꿈 |
| R12 | 주제 일관성 | 통제 아이디어 없음/결말과 무관 | 결말이 말로만 주제를 설명 | 클라이맥스의 선택과 결과가 통제 아이디어를 보여 줌 |
| R13 | 복선·회수 | 회수 없는 해결(우연) | 회수는 있으나 심기가 1회·늦음 | 심기→회수가 결말을 납득시키고 심기는 눈에 띄지 않음 |

4. 판정 규칙 표(DES-04 §5)에 행 추가: `3c — R10·R11 중 하나라도 ≤2 → REVISE(대상: PLT 비트·SCR 씬)`. R12·R13 ≤2는 비차단 메모. 레인 D만으로 `RETHINK`하지 않는다.
5. QAR-1 양식에 `## D. 구조 검수` 섹션(장면 분석 표 + R10–R13)을 추가한다. 이 섹션은 DES-69의 보고 규칙을 같이 따른다: **"점검한 렌즈 / 점검하지 않은 렌즈"** 표가 비어 있으면 레인 D 미완료, 필드 존재만 본 판정은 `verified: structural`, 장면 분석으로 내용을 본 판정은 `verified: semantic`으로 구분한다. structural뿐이면 판정에 "구조 검수 미완료"를 붙인다.
6. **독립성:** 레인 D는 작가 컨텍스트와 분리된 리뷰어가 수행하는 것이 기본이다(서브에이전트 위임이 허용된 환경). 불가하면 작성 직후가 아닌 별도 턴에서 작가의 설명 없이 SYN·PLT·SCR만 읽고 `reviewer_mode: inline`과 한계를 명시한다(DES-04 기존 규칙, DES-69 §7.3과 동일).

### 3.8 게이트 배선 (`stage_bridge.py`)

| 단계 | 변경 |
|---|---|
| P1 `mandatory_read_skills` | `references/story-beat-functions.yaml`, 이 문서, DES-72 참조 문서(경로별 조건부) |
| P1 `mandatory_commands` | `story_lint.py --project <ROOT> --json`, `target_emotion_check.py --project <ROOT>`(TE03), 연재면 `series_bible.py check` |
| P1 `exit_gates` | 기존 + "story_lint 결과가 납품 DLV `checks`에 기록됨(경고 허용)" |
| P1 `forbidden_shortcuts` | "SYN `story_core` 없이 SCR부터 쓰기(계약 2)" |
| QA1 `mandatory_commands` | `story_lint.py --json`(레인 D 증거) |
| `strict_gate_commands` | P1에 `story_lint.py --strict` 추가(`gate_strict=true`일 때만) |

`cp2/stage_gate.py`의 SC01–SC10 판정은 바꾸지 않는다(완결 판정은 형식, 품질은 QA1). 브릿지 연결의 사용자 쪽 흐름은 DES-71.

**검수 순서(DES-69와 합의):** `SCR 초안 → story_lint(작가 자체 점검, P1) → QA-LOGIC(DES-69, serial 또는 world_rules일 때만) → QA1(레인 A·B·C·D) → SCR 잠금`. 구조가 바뀌는 수정(비트 추가·삭제)을 논리 검수보다 먼저 끝내야 QA-LOGIC이 두 번 돌지 않는다. 단계 이름·게이트 등록(`QA-LOGIC`을 `stage_bridge` 단계표에 둔다)은 DES-69 소관이고, 이 문서는 P1·QA1 배선만 바꾼다.

### 3.9 `story-writer/SKILL.md` 절차 재배열

SKILL.md는 짧게 유지하고 상세는 참조 문서로 보낸다. 바뀌는 순서:

0. (DES-71) 선택된 피치 카드 또는 사용자 대본 진단 결과를 입력으로 받는다.
1. **SYN `story_core`** — 길이·경로별 필수 필드(§3.1). 작법 개념은 `references/story-craft-core.md`(DES-72 §2.5a).
2. **PLT** — 비트마다 §3.2 필드, `## setups`, (mid·long) `## 씬 리스트`.
3. **SCR** — 씬 머리 3줄, 대사 `의도:`(DES-72 §2.5b 대사 기술).
4. 기존 발화 길이 확인·나레이션·한국어 후편집 게이트(유지).
5. `story_lint.py` 자체 점검 → 납품 DLV `checks`에 결과.
6. QA1 재작업은 기존 규칙(ID 보존·영향 비트만).

자체 점검 항목에 "SYN `story_core` 필수 필드, PLT `function`·`value`·`conflict`, SCR 씬 머리"를 추가한다.

### 3.10 DES-69(QA-LOGIC)와의 경계·대응

| 대상 | DES-70(이 문서) | DES-69 QA-LOGIC | 규칙 |
|---|---|---|---|
| 검수 렌즈 | 극적 구조: 가치 변화·갈등·인과·선택·주제·복선 위치 | 일관성: 세계 규칙·타임라인·스레드 종결·상태 이월·대가 가시성 | 같은 결함을 두 도구가 보고하지 않는다 |
| 적용 범위 | 모든 `story_mode=drama`(길이별 최소) | `serial` 또는 `world_rules` 작품 | 단발·규칙 없는 작품은 QA-LOGIC 면제 |
| 복선·약속 | `## setups` `SP-nn`(비트 위치) | `THR` `Tnn`(종결 방식) | `THR` 있으면 정본, SL06 생략 |
| 대가·동기 | `story_core.stakes`·`protagonist` | `MOT` | `story_core`가 원천, `MOT`는 복사+확장 |
| 지위 | PLT `status_shift`(권력 관계) | `STA.status`(신분·법적) | 다른 축, 이름 혼동 주의 |
| 지식 | PLT `knowledge`(비트별 관객/인물 지식) | `STA.knowledge`(회차 경계 누적) | PLT는 생성 지점, `STA`는 누적 상태 |
| 보고 | `story-lint-v1`의 `lenses_checked/not_checked`, QAR-1 D | `LGR-1` 렌즈 표 | 두 보고 모두 미점검 렌즈를 적는다 |
| 코드 | `SL01–SL12` | 설계안의 `L01–L10`은 기존 `L`(prompt_lint `L31~L33` 등) 접두사와 충돌 → `LG01–LG10`으로 바꾸는 것을 DES-69에 권고(통합 메모 참조) | 두 접두사 모두 구현 전 `lint_code_registry.py add` |

## 4. 부서 경계

| 결정 | 정본 | 작가가 쓰는 것 |
|---|---|---|
| 가치·갈등·인과·복선·주제 | story-writer | 전부 |
| 대사 속뜻 | performance-director(확정) | `의도:` 초안 |
| 표정·FACS·블로킹 | performance-director | 쓰지 않음 |
| 샷 크기·렌즈·구도·카메라 이동 | cinematographer | 쓰지 않음(`knowledge`·`turn`만 신호로 제공) |
| 컷 길이·전환 기법 | film-editor | 쓰지 않음(`link`·`t`만 신호로 제공) |
| 장면 목표·서브텍스트 노트 | production-director(DNT) | SCR 씬 머리가 초안 |
| 인물 결정 규칙 | story-writer(SYN) → character-designer가 구체화 | `decision_rule` |

## 5. 비목표·반목표

- **비목표:** 장편 영화(90분+) 작법 전체 이식, 3막·15비트 강제, 대본 자동 생성기.
- **반목표(이렇게 되면 실패):** 필드 채우기가 목적이 되어 대본이 표 작성으로 변하는 것 — 그래서 필수 필드를 길이별로 최소화하고 나머지는 권장으로 둔다. 작법서 공식 때문에 짧은 숏폼이 장편 구조를 억지로 흉내 내는 것 — `micro`는 "한 번의 가치 전환"만 요구한다. 검사기 경고를 없애려고 의미 없는 값을 넣는 것 — QA1 레인 D가 장면 분석으로 실제 내용을 본다.

## 6. 호환·마이그레이션

- **계약 버전:** SYN `story_core.story_contract: 2`가 있는 프로젝트만 SL01–SL12를 warning으로 낸다. 없으면 `story_lint`는 `legacy` info 한 줄만 내고 통과한다(DES-03 §4.2 보드 헤더 `continuity_contract: 2`와 같은 방식).
- 신규 프로젝트는 SYN 템플릿 기본값이 계약 2다.
- 기존 `window:`만 있는 PLT는 그대로 동작한다. 컴파일러는 PLT에 `function`이 없으면 기존 키워드 경로로 간다.
- 보드 `beats` 열 형식(`PLT@vN.Bnn`)은 바꾸지 않는다.

## 7. 완료 기준

1. `references/story-beat-functions.yaml` + 스키마 테스트(모든 `id` 유일, `window`·`dplan_function` 값이 기존 어휘에 존재, DES-17·DES-32 overlay 전부 해소).
2. SYN/PLT/SCR 템플릿 갱신, 템플릿 자체가 `story_lint` 0 warning(예시 값 제외 표기 유지).
3. `story_lint.py` + 테스트: SL01–SL12 각 양성·음성 픽스처, 계약 없는 legacy 픽스처는 info만.
4. `directing_compiler.py --plt`: PLT 기능 우선·`beat_ref` 실제 버전·DC-11 테스트, PLT 없는 기존 픽스처의 출력 해시 불변(회귀).
5. `stage_bridge.py` P1·QA1 배선 테스트, `gate_strict=false`에서 신규 명령이 단계 완료를 막지 않음.
6. DES-04 레인 D·R10–R13·§5 행 3c, QAR-1 양식.
7. `lint_code_registry.py check`, `design_doc_status_check.py check`, `check_md_links` 통과, `qa/run_gates.py --full`.
8. **렌즈 분리 테스트:** DES-69 회귀 fixture(〈어의님〉 수정 전 대본, `video-preproduction-skills/tests/fixtures/story_logic/defect/`)에 `story_lint`를 돌려, `story-logic.json`의 `threads`가 있는 상태에서 SL06 경고가 나오지 않고(이중 보고 0) `lenses_not_checked`에 규칙·타임라인·상태가 적혀 있음을 확인한다. 해당 fixture의 #12(대가 약함)는 `stakes.visible_as` 추상어 경고(SL01)로도 드러나야 한다.
9. **단발 숙폼 fixture:** 58초 드라마 1건(계약 2)으로 필수 필드만 채웠을 때 SL warning 0, 가치 변화 없는 비트·선택 없는 클라이맥스를 주입하면 SL03·SL07이 정확히 나옴.

## 8. 위험과 완화

| 위험 | 완화 |
|---|---|
| 필드가 늘어 작가(에이전트) 출력이 길어지고 품질이 형식화 | 길이별 최소 필수, 권장 필드는 lint 대상 아님 |
| 레지스트리 매핑이 기존 경로 계약(DES-32·33)과 충돌 | 경로 계약을 overlay 정본으로 두고 레지스트리는 매핑만 |
| 컴파일러 변경이 기존 DPLAN을 흔듦 | PLT 없는 입력은 기존 경로·해시 불변 테스트 |
| 작법서 원칙을 실증처럼 인용 | 전부 `confidence: I` + SRC ID, DES-72 §2.6 경계 |
| QA-LOGIC과 중복 검사로 작가 부담 증가 | §3.10 대응표, SL06 생략 규칙, 렌즈 분리 테스트 |
| 작가와 같은 컨텍스트의 검수가 빈칸을 머릿속 설정으로 채움(DES-69 RC6) | 레인 D 독립 리뷰 기본, inline이면 한계 표기 |

## 9. 구현 순서와 의존 (DES-69–75 공통)

설계 승인 전에는 어느 단계도 구현하지 않는다. 승인 후 작업지시서(writing-plans)는 아래 순서를 따른다.

| 순서 | 내용 | 문서 | 선행 |
|---|---|---|---|
| 1 | 비트 기능 레지스트리 + SYN/PLT/SCR 템플릿(계약 2) | DES-70 §3.1–3.4 | — |
| 2 | 길이 계층·위치 레지스트리 YAML, 근거 레지스트리 17행 | DES-72 §2.1·2.2·2.6 | — |
| 3 | `story_lint.py`(SL01–SL12) + 코드 등록 | DES-70 §3.6 | 1, 2 |
| 4 | QA-LOGIC 원장·`story_logic.py`(코드 `LG`) | DES-69 | 1(대응표 §3.10) |
| 5 | QA1 레인 D·QAR-1 양식·DES-04 갱신 | DES-70 §3.7 | 3 |
| 6 | 컴파일러 `--plt`·`beats[].story`·DC-11 | DES-70 §3.5 | 1 |
| 7 | 피치·진단·요약 카드 `story_pitch.py`, `story_mode`, "각본만" 종료점, stage_bridge 배선 | DES-71 | 3, 4 |
| 8 | 참조 문서 4종, 시리즈 엔진, 카드 근거 재부착(검토 목록 승인 후) | DES-72 §2.3–2.5·2.7 | 2 |
| 9 | `story-writer`·`audience-reaction-qa`·루트 `SKILL.md` 문구, 전체 게이트 | 전부 | 1–8 |
| 10 | 점멸 안전·리스크 원장(독립, 1과 병행 가능) | [DES-74](74-flash-safety-and-early-risk-register.md) | — |
| 11 | 시각 작법서 레지스트리 행(사본 확인 포함) | [DES-75](75-composition-animation-references-and-design-governance.md) §2.3 | — |
| 12 | 시각 진행 지도·룩 선택·전환 카탈로그·연출 미리보기 | [DES-73](73-visual-progression-transition-grammar-and-directing-preview.md) | 1, 6, 11 |
| 13 | 구도·애니 참조 문서, 설계 문서 관리 정비 | DES-75 §2.1·2.2·2.4 | 11 |

## 승인 기록

| 날짜 | 전이 | 승인자 | 근거 | 비고 |
|---|---|---|---|---|
| 2026-12-18 | (신규) → `draft` | agent(pi) | 사용자 요청: 대본·시놉·플롯의 빠진 부분을 채워 스토리 능력을 강화하고 연출(감정·샷·구도·전환)로 이어지게 하는 설계 문서 작성 | 2026-12-18 공백 분석(아카이브 작법서 대조) 기반 초안 |
| 2026-12-18 | `draft` → `review` | agent(pi) | 자체 QA: `design_doc_status_check` 0 error, 상대 링크 0 broken, DES-69 QA-LOGIC 설계안과 정합(§13 통합 메모), 구현자 관점 재독(빌더 체크) 반영 | |
| 2026-12-18 | `review` → `approved` | user | 사용자 지시 "응 승인할게 진행해"(DES-70–75 일괄 승인) | 구현은 DES-70 §9 순서로 작업계획서 작성 후 진행 |
| 2026-12-19 | `approved` → `active` | user | 사용자 지시 "좋아 남은 작업을 진행하면서 다음 계획까지 진행해"(2026-12-19)에 따라 1차 구현 완료 전환. 구현 커밋 c3a0664·bcf9923·b692a1d·266664f·c687a3b·bd3734f·bed5ba4·a8cde6c·1c9ff70(story_doc·story_lint·컴파일러 PLT 연동·QA1 레인 D·브릿지 배선·근거 등록), 검증 기록 `.ultragoal/goals/active/story-core-des70-plan1/goal.md` | 독립 검증은 위임 미승인으로 미실시(자체 검증, 독립 검증 아님). 후속 구현은 계획 3–6 |
