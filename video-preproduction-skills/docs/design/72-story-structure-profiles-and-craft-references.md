# DES-72 — 길이별 이야기 구조 프로필·작법 참조·근거 레지스트리 (Story Structure Profiles & Craft References)

- **문서 ID:** `DES-72` · **버전:** `draft-r2`(재번호, DES-69 QA-LOGIC 통합) · **작성일:** 2026-12-18
- 상태: `active`
- **상위/연계 계약:** DES-69(스토리 논리 게이트 QA-LOGIC, 설계안 `docs/superpowers/specs/2026-12-18-story-logic-gate-design.md`) · [DES-17](17-episodic-serial-contract.md)(연재) · [DES-20](20-genre-direction-rag.md)(GDK 카드·근거) · [DES-21](21-genre-reference-corpus-pipeline.md)(근거 등급) · [DES-33](33-historical-storybook-i2v-contract.md)(지연 제목 공개) · [DES-53](53-narration-route-contract.md)(나레이션) · [DES-62](62-shortform-planning-structure-and-delivery-gaps.md) §4.2(숏폼 window) · [DES-66](66-script-to-directing-compiler.md)(GDP `structure.turn`) · [DES-70](70-story-core-and-script-to-directing-handoff.md)(story_core·PLT 필드·SL 코드) · [DES-71](71-story-choices-and-orchestrator-bridge.md)(story_mode·피치 카드)
- **적용 부서:** `story-writer`(소유), `audience-reaction-qa`, `concept-benchmark`, `performance-director`(대사 의도 수신), `production-director`

## 1. 문제

1. **길이 공백.** 구조 프로필은 15–60초(`references/short-structure-profiles.yaml`)와 연재(DES-17)뿐이다. 이 스킬이 다루는 AI 드라마·사연·역사 롱폼(대략 1–16분)의 구조 기준이 없다.
2. **전환·공개 위치 수치가 흩어져 충돌한다.** 같은 "반전·공개"에 대해 문서·카드마다 값이 다르고 우선순위가 없다(§2.2 표).
3. **연재의 "엔진"이 없다.** DES-17은 회차 구조·훅·EPQ를 다루지만, 매 회차 이야기를 만들어 내는 반복 갈등(시리즈 엔진)과 1화의 약속을 정의하지 않는다.
4. **작법 지식이 스킬 안에 없다.** 대사 기술(속뜻·설명 대사), 원작 각색, 해설형 논증 구조, 장면 설계 원리를 작가가 참조할 문서가 없다. 한국어 후편집 문서는 번역투 교정만 다룬다.
5. **근거 레지스트리에 작법서가 없다.** `references/knowledge-source-registry.csv`(60행)에 촬영·음향·감정 문헌은 있지만 이야기 구조 문헌은 0건이다. 장르 카드 story-writer 지시 105개 중 96개가 `confidence: I`이며 근거 대부분이 "관행 기반(공개 연출 상식)"이다.

로컬 아카이브 `/run/media/declan/Data/아카이브/45_책-강의/04_주제별-라이브러리/`(이하 `ARCH`)에 해당 문헌의 텍스트 사본이 있다(§2.6). 한글 제목 파일 중 `시놉시스/md`의 맥키·트루비·보글러·내시는 본문이 영어 원문이고, `문학·영화/md/쓰기에 관하여`는 이탈리아어판이다. Snyder·Field 사본은 OCR 잡음이 있다.

## 2. 결정

### 2.1 길이 계층 이야기 구조 프로필 `references/story-structure-profiles.yaml` (신설)

기존 숏폼 window 프로필은 그대로 두고(보드 실측용), 그 위에 **기획(PLT)용** 길이 계층을 둔다. 모든 수치는 `confidence: I`(작법 원칙 또는 seed)이며 강제값이 아니라 `story_lint` SL12의 info 기준이다.

| 계층 | 길이 | 핵심 요구 | 기능(DES-70 레지스트리) | 장면 수 시드 | 근거 |
|---|---|---|---|---|---|
| `micro` | ≤60초 | **한 번의 가치 전환**. 한 장면이 작은 이야기 전체 | hook → (setup) → turn/reveal → button | 1–4 | SRC-MCKEE-STORY(장면=작은 이야기), SRC-YORK-WOODS(프랙털), DES-62 window |
| `short` | 1–3분 | 설정–전환–보상 3움직임, 반전 1회 | hook, inciting, escalation, turn, climax, button | 3–8 | SRC-BLAZER-ANIM(단편), SRC-FIELD-SCREENPLAY |
| `mid` | 3–8분 | 4움직임: 일상 깨짐 → 시도 → 중간 전환 → 위기·선택 → 해소 | + crisis, `## 씬 리스트` | 6–15 | SRC-YORK-WOODS(5막 압축), SRC-SNYDER-STC |
| `long` | 8–20분 | 5막 압축 또는 15비트 비율, 서브플롯 최대 1 | + 중간점(turn), crisis, 서브플롯 | 12–30 | SRC-YORK-WOODS, SRC-SNYDER-STC, SRC-TRUBY-ANATOMY |
| `serial` | 회차 | 회차=DES-17 C1–C4, 시즌=엔진(§2.3) | DES-17 overlay | 회차당 4–8 | DES-17, SRC-NASH-STC-TV |

`long`의 위치 시드(비율, 전부 I): inciting ≈10% · 1막 끝 ≈20–25% · 중간점 ≈50% · 최저점(crisis) ≈70–75% · climax 80–95%. 15비트 원표의 페이지 비율(110쪽 기준 12·25·55·75·85)을 비율로 옮긴 값이다(SRC-SNYDER-STC). `mid`는 같은 비율을 4움직임으로 묶어 쓴다. `micro`·`short`의 비트 window는 기존 DES-62 window(hook ≤8%·setup ≤25%·escalate ≤55%·turn ≤80%)를 그대로 상속한다.

선택: `00_brief` GPR `duration_s`로 계층을 고르고, 경계값(60·180·480·1200초)은 짧은 쪽에 붙인다. 사용자가 다른 계층을 원하면 `story_core.length_tier` override(사유 필수).

### 2.2 전환·공개 위치 단일 레지스트리 (같은 YAML의 `positions:`)

수치를 **고치지 않고** 한곳에 모아 우선순위와 충돌을 선언한다.

| ID | 항목 | 값 | 출처 | 근거 등급 |
|---|---|---|---|---|
| `POS-delayed-title` | 지연 제목 공개 | 80–90% | DES-33, `device.delayed_reveal`, `subgenre.historical_biography`, `subgenre.folklore_storybook` | I |
| `POS-rofan-reveal` | 로판 리빌 | 70–85% | DES-66 GDP `seed:structure-turn-70-85`, `romance_concept.romance_fantasy` | I(창작 가설, 코퍼스 미측정) |
| `POS-revenge-peak` | 복수 정점 시작 | 60–70% | `subgenre.revenge_betrayal` D01(BMK 2건, 동일 채널) | I |
| `POS-twist-end` | 반전 결말 | 마지막 10–15%(85–90%~) | `device.twist_end` | I |
| `POS-short-turn` | 숏폼 turn window 끝 | ≤80% | DES-62 `short-structure-profiles.yaml` | I(checklist, n=0) |
| `POS-long-midpoint` | 장편 중간점·최저점 | ≈50%·≈70–75% | §2.1 `long` | I(SRC-SNYDER-STC) |
| `POS-serial-arc` | 연재 중간 반전·최대 위기 | 3–4화·5화 끝(6화 아크) | DES-17 §4 | I |

**우선순위:** 경로·오버레이 계약(DES-32·33·40) > 서브장르·장치 카드 > 장르 카드 > GDP(DES-66) > 길이 계층 기본값. `story_lint` SL12와 DES-66 컴파일러는 이 레지스트리에서 값을 읽고 출처 ID를 기록한다. GDP·카드의 숫자는 그대로 두되 레지스트리 항목 ID(`POS-…`)를 `evidence`에 추가해 출처가 하나로 모이게 한다. 수치 보정은 DES-21 코퍼스 측정이 생긴 뒤 별도 문서로 한다.

### 2.3 시리즈 엔진 (DES-17 보강)

`series-bible.json`에 선택 필드를 추가한다.

```json
{"engine": {"recurring_conflict": "매 회 새 의뢰인이 숨긴 거짓말을 주인공이 밝힌다",
            "why_it_renews": "의뢰인은 바뀌고 주인공의 과거 사건은 한 겹씩만 드러난다",
            "pilot_type": "premise|non_premise",
            "pilot_promise": "1화가 약속하는 매회 경험"}}
```

- `recurring_conflict`는 "매 회차 이야기를 새로 만들어 내는 반복 갈등", `pilot_type`은 1화가 설정이 생기는 과정을 보여 주는지(premise) 이미 굴러가는 세계에 들어가는지(non_premise)다(SRC-NASH-STC-TV).
- `series_bible.py check`는 연재인데 `engine`이 없으면 경고 1건(기존 warning 모드). DES-17 QA-EP1 항목에 "엔진 한 문장"을 권장으로 추가한다.
- **DES-69와 한 번에 바꾼다:** DES-69는 같은 `series-bible.json`에 `STA` 축(`status`·`health`·`resource`)과 `THR` 연동을 추가한다. 스키마 변경을 두 번 하지 않도록 `engine`과 DES-69 확장을 한 번의 스키마 버전 올림(`series-bible` v2)으로 묶고, v1 파일은 경고만 내고 그대로 읽는다(기존 "강제 마이그레이션 금지" 원칙).
- `engine`은 QA-LOGIC의 판정 대상이 아니다(일관성이 아니라 설계 항목). 다만 `engine.recurring_conflict`가 매 회차 `THR`에 새 스레드를 여는지(회차마다 최소 1개 `opened`)는 DES-69 L04 리뷰 큐에서 함께 볼 수 있다.

### 2.4 롱폼 씬 리스트 (PLT 섹션, 새 산출물 ID 없음)

`mid`·`long` 계층은 PLT에 `## 씬 리스트`를 둔다. 각 행은 한 장면 카드다.

| 씬 | 비트 | 한 줄 | 가치 ± | 갈등 >< | 길이(초) |
|---|---|---|---|---|---|
| S04 | B06 | 막내가 회의록 원본을 찾는다 | 희망 - → + | 막내 >< 잠긴 서랍 | 25 |

- 장면 카드마다 감정 변화(±)와 갈등(><)을 적고, 둘 중 하나를 못 적으면 그 장면을 합치거나 지운다(SRC-SNYDER-STC 보드 규칙, SRC-MCKEE-STORY "사건이 아닌 장면은 자른다").
- 씬 수는 §2.1 시드 범위를 info로만 본다. 숏폼(`micro`·`short`)은 PLT 비트로 충분하므로 요구하지 않는다(새 산출물 `TRT`를 만들지 않는 이유: 숏폼 부담 증가 대비 이득 없음).

### 2.5 작법 참조 문서 (`story-writer/references/`, 신설 4종)

모든 문서는 **개념 수준 요약 + 출처 ID**만 담는다. 책 문장·장 구성·예시를 복제하지 않는다(§2.6 경계). 각 항목은 "무엇 / 언제 쓰나 / 언제 쓰지 않나 / DES-70 연결 필드" 4줄 형식.

**a. `story-craft-core.md` — 이야기 뼈대**

| 개념 | DES-70 필드 | 출처 |
|---|---|---|
| 장면 = 가치를 바꾸는 사건, 비트 = 행동/반응 교환 | PLT `value`, SCR 씬 머리 | SRC-MCKEE-STORY |
| 기대와 결과의 간극(전환의 원천) | PLT `turn` | SRC-MCKEE-STORY |
| 통제 아이디어(가치 + 원인) | SYN `controlling_idea` | SRC-MCKEE-STORY |
| 긍정·부정·아이러니 결말 | SYN `ending.type` | SRC-MCKEE-STORY |
| 약점·필요 → 욕망 → 적대자 → 계획 → 대결 → 자기발견 → 새 균형 | SYN `protagonist`·`opposition`, PLT `crisis`·`climax` | SRC-TRUBY-ANATOMY |
| 적대자는 같은 목표를 두고 다툰다 | SYN `opposition.wants_same` | SRC-TRUBY-ANATOMY |
| 원하는 것 vs 필요한 것, 왜 이 인물인가 | SYN `want`·`need` | SRC-MOVSHOVITZ-PIXAR |
| 로그라인 점검(아이러니·그림·관객), 시작/끝 이미지 대비 | SYN `logline_check`·`bookends` | SRC-SNYDER-STC |
| 장면 카드 ±·>< | PLT `value`·`conflict`, §2.4 | SRC-SNYDER-STC |
| 장면은 전체 구조의 축소판(프랙털), 5막 | §2.1 계층 | SRC-YORK-WOODS |
| 극적 필요·플롯 포인트 | PLT `inciting`·`turn` | SRC-FIELD-SCREENPLAY |
| 인물 기능(전령·문지기·변신자·그림자·트릭스터)을 **역할 점검표**로만 | SYN `opposition`, 조연 배치 | SRC-VOGLER-JOURNEY, SRC-CAMPBELL-HERO |
| 서사 원형(연애·영웅·희생) ↔ 감정 원형 → `prototype` → `target_emotion` 기본값 후보 | SYN `prototype`, DES-71 §2.3 | SRC-HOGAN-MIND |
| 톤·플롯·주제 한 문장 피치, 6단어 이야기 | DES-71 피치 카드 | SRC-BLAZER-ANIM |

원형 → 감정 기본값 시드(전부 I, 사용자·BRF가 정하면 무시): `romantic`→`설렘`·`그리움` · `heroic`→`카타르시스`·`자부심` · `sacrificial`→`감동`·`눈물` · `revenge`→`통쾌`·`사이다` · `mystery`→`소름`·`경이` · `comic`→`웃음`·`안도`. 모두 `references/audience-label-aliases.yaml`에 있는 라벨이며(2026-12-18 확인), 이 문서는 라벨을 새로 추가하지 않는다.

**b. `dialogue-craft.md` — 대사**

- 대사는 원하는 것을 얻기 위한 **행동**이다: 목적·장애·전술(동사 하나)로 쓴다(SRC-HOOKS-ACTING "장면은 협상", SRC-WESTON-ACTORS). → SCR `의도:` 줄.
- 겉말과 속뜻을 분리한다. 감정을 이름으로 말하는 대사(직설 대사)를 찾아 행동·회피·화제 전환으로 바꾼다(SRC-MCKEE-STORY text/subtext).
- 설명은 갈등의 무기로만: 인물이 상대를 이기려고 꺼내는 정보만 대사가 된다(SRC-MCKEE-STORY "exposition as ammunition"). 둘 다 아는 사실을 서로에게 설명하는 대사는 자른다.
- 숏폼 대사 경제: 대사 한 줄이 정보·관계·감정 중 최소 둘을 운반한다. 1컷 1발화(DES-31 SRS)와 충돌하면 SRS가 우선.
- **한국어 특화:** 존댓말↔반말 전환·호칭 변화는 지위 이동 신호다 → PLT `status_shift`와 짝지어 쓰고, 연기 부서 `power_relation`으로 넘긴다. 말끝 흐리기·끊기는 연기 장치이므로 후편집(KP06·KP08)에서 지우지 않는다.
- 경계: 이 문서는 **쓰기 단계 기술**이다. 이미 쓴 대사의 번역투·문어체 교정은 기존 `korean-script-postediting.md`가 맡는다. 대사의 최종 속뜻 확정은 performance-director.

**c. `adaptation.md` — 원작 각색(소설·웹소설·장문)**

1. **권리 게이트 먼저.** 원작 권리 상태를 `rights-ledger`에 기록한다. 타인 저작물이고 권리 확인이 없으면 각색 작업 자체를 시작하지 않고 DES-71 §2.2에서 사용자에게 묻는다(DES-04 R8, BOR "표현은 빌리지 않는다" 원칙 승계).
2. `scripts/source_ingest.py`로 장·씬·인물·장소·소품 색인을 만든다(기존).
3. **척추 선택:** 원작에서 통제 아이디어 하나를 고르고 그 가치를 바꾸는 사건만 남긴다. 인물 합치기·서브플롯 삭제·시간 압축 목록을 `adaptation_map`(PLT 부록 표: 원작 위치 → 회차·비트 → 처리 `keep|merge|cut|invent`)으로 남긴다.
4. **내면 → 화면:** 내면 독백·서술자 설명은 행동·소품 상태·NIF(관객만 아는 정보)·짧은 나레이션 중 하나로 바꾼다. 전부 나레이션으로 처리하지 않는다.
5. **시점:** 원작 시점 인물과 영상 시점 인물이 다르면 SYN에 명시한다.
6. 연재 각색이면 `series-bible.json`에 원작 위치를 `source_ref`로 남긴다(DES-17 §9).
7. 원작에 세계 규칙(능력·마법·시간 이동)이나 비선형 시간이 있으면 각색 시작 전에 DES-69 `WRL`·`TLN`을 원작에서 먼저 뽑는다. 각색으로 규칙을 바꾸면(`invent`/`merge`) 그 즉시 DES-69 역전파(L02 계열)를 돌린다. `adaptation_map`에서 `cut`한 원작 사건이 남긴 약속은 `THR`에 `삭제` 종결로 기록해 "미종결 스레드" 오탐을 막는다.

**d. `argument-structure.md` — 해설·다큐·나레이션(`story_mode=argument`)**

- 상황 → 문제 제기 → 질문 → 답(핵심 주장 하나)과 근거 피라미드(SRC-MINTO-PYRAMID).
- 한 편에 생각 하나, 그 생각을 운반하는 관통선(SRC-KALIA-TED).
- 관측 사실과 해석·권고를 분리하고, 근거 없는 단정을 쓰지 않는다(`format.short_doc` 카드 승계, SRC-DUCA-DATASTORY).
- DES-70 필드 대응: `value` → "청자의 이해·믿음 상태"(통념 + → -), `conflict` → "통념 >< 증거", 비트 기능 별칭 `question`(hook)·`evidence`(escalation)·`reframe`(turn)·`takeaway`(button)을 레지스트리 `aliases.argument`에 둔다. SL04(갈등)는 이 대응으로 검사한다.
- 나레이션 낭독 리듬은 기존 `narration-rhythm.md`(지지 규칙: 문맥 없이 서는 한 줄)와 연결한다.

`story-writer/SKILL.md`에는 각 문서를 **조건부 로드**로만 적는다: a는 항상(짧은 요약본) · b는 대사 있는 SCR · c는 원작 입력 · d는 `story_mode=argument`.

### 2.6 근거 레지스트리 등록 (`references/knowledge-source-registry.csv`)

기존 책 행(`SRC-KATZ-SHOTBYSHOT` 등)과 같은 형식으로 추가한다. 공통값: `type=book`, `access=print_or_library`, `license_boundary="원문 복사 금지. 개념과 위치 메모만. 로컬 사본 재배포 금지"`, `retrieval_method="local archive text (ARCH) manual reading"`, `last_checked=2026-12-18`, `notes`에 `ARCH` 상대 경로.

| source_id | 책 | `ARCH` 상대 경로 | trust_tier | evidence_use |
|---|---|---|---|---|
| SRC-MCKEE-STORY | Story (McKee) | `시놉시스/md/스토리 - 이야기의 본질, 구조, 스타일 - 로버트 맥키.md` | T1 | 장면·비트·가치·간극·통제 아이디어·결말 유형·서브텍스트 |
| SRC-TRUBY-ANATOMY | The Anatomy of Story (Truby) | `시놉시스/md/스토리의 해부 - 존 트루비.md` | T1 | 7단계·적대자·도덕적 논증·scene weave |
| SRC-VOGLER-JOURNEY | The Writer's Journey (Vogler) | `시놉시스/md/작가의 여정 - 크리스토퍼 보글러.md` | T2 | 인물 기능 점검표 |
| SRC-NASH-STC-TV | Save the Cat! Writes for TV (Nash) | `시놉시스/md/세이브 더 캣 TV편 - 제이미 내시.md` | T2 | 파일럿·시리즈 엔진 |
| SRC-SNYDER-STC | Save the Cat! (Snyder) | `콘텐츠_제작/md/세이브 더 캣 - 블레이크 스나이더.md` | T2 | 로그라인·15비트·장면 카드 ±/>< (OCR 잡음) |
| SRC-FIELD-SCREENPLAY | Screenplay (Field) | `콘텐츠_제작/md/시나리오 - 시드 필드.md` | T2 | 패러다임·플롯 포인트·극적 필요 |
| SRC-YORK-WOODS | Into the Woods (Yorke) | `콘텐츠_제작/md/숲속으로 - 이야기로의 5막 여정 - 존 요크.md` | T1 | 5막·프랙털·변화 |
| SRC-CAMPBELL-HERO | The Hero with a Thousand Faces | `콘텐츠_제작/md/천의 얼굴을 가진 영웅 - 조지프 캠벨.md` | T2 | 원형(점검표 용도만) |
| SRC-MOVSHOVITZ-PIXAR | Pixar Storytelling | `콘텐츠_제작/md/픽사 스토리텔링 - 딘 모쇼비츠.md` | T2 | want/need·판돈·감정 중심 |
| SRC-BLAZER-ANIM | Animated Storytelling 2e | `콘텐츠_제작/md/애니메이션 스토리텔링 (제2판) - 리즈 블레이저.md` | T2 | 단편 구조·톤/플롯/주제 피치 |
| SRC-CULHANE-ANIM | Animation from Script to Screen | `콘텐츠_제작/md/애니메이션 - 시나리오에서 스크린까지 - 셰이머스 컬헤인.md` | T2 | 애니메이션 시나리오 |
| SRC-HOGAN-MIND | The Mind and Its Stories | `감정구조/md/The mind and its stories narrative universals and human emotion (Patrick Colm Hogan) (z-library.sk, 1lib.sk, z-lib.sk).md` | T1 | 서사 원형 ↔ 감정 원형 |
| SRC-HOOKS-ACTING | Acting for Animators | `콘텐츠_제작/md/애니메이터를 위한 연기 - 에드 훅스.md` | T2 | 장면=협상, 목적·장애 |
| SRC-BALDIE-24 | The 24 Laws of Storytelling | `콘텐츠_제작/md/스토리텔링의 24가지 법칙 - 조너선 발디.md` | T3 | 보조 원칙 |
| SRC-MINTO-PYRAMID | The Pyramid Principle | `사고·글쓰기/md/피라미드 원리 - 바바라 민토.md` | T1 | 논증 구조 |
| SRC-KALIA-TED | TED Talks Storytelling | `콘텐츠_제작/md/테드 강연 스토리텔링 - 아카시 카리아.md` | T3 | 한 편 한 생각·관통선 |
| SRC-DUCA-DATASTORY | Data Storytelling with Generative AI | `콘텐츠_제작/md/생성형 인공지능 데이터 스토리텔링 - 안젤리카 로 두카.md` | T3 | 관측/해석 분리 |

- `SRC-WESTON-ACTORS`·`SRC-MURCH-BLINK`·`SRC-BLOCK-VISUALSTORY`는 이미 있으므로 재사용한다.
- `trust_tier`는 기존 표기(T1–T3)를 따르되 **작법서는 실측 근거가 아니다.** 이 출처만으로 `confidence`를 `I`보다 올리지 않는다(DES-21 등급 규칙).
- 저장소에는 `ARCH` 사본을 복사하지 않는다(용량·저작권). 경로는 사용자 로컬 메모다.
- **구현 시 확인(2026-12-18, 2026-12-19 AI 비전 검증):** `SRC-MINTO-PYRAMID`의 md 사본은 비어 있었고 EPUB도 페이지별 이미지 기반(영문 원서)이지만, 2026-12-19 멀티모달 AI 비전으로 EPUB 내 페이지 이미지를 직접 열람해 장·쪽 위치(`Ch.1 pp.5–11`, `Ch.2 pp.18–19`, `Ch.4 pp.36–38`, `Ch.5 pp.60–61`, `Ch.6 p.82`)를 확인했다. 이에 따라 `argument-structure.md`에 SCQ·근거 피라미드 항목(`I` 등급)을 반영하고 레지스트리 `사본 불완전` 표기를 해소했다.

### 2.7 장르 카드 근거 재부착

- 대상: `genre-cards/*.yaml`의 `dept: story-writer` 지시 105개(2026-12-18 집계, `I` 96 · `O` 9).
- 방법: 지시마다 해당되는 작법 원칙이 있으면 `evidence`에 `SRC-…` 또는 `POS-…`(§2.2)를 **추가**한다. `rule`·`value`·`confidence`·`strength`는 바꾸지 않는다. 해당 원칙이 없으면 그대로 둔다(억지로 붙이지 않음).
- 검토 목록을 먼저 만들고(`docs/research/2026-12-xx-story-card-evidence-review.md`: 지시 ID · 붙일 출처 · 근거 한 줄) 사람이 승인한 뒤 일괄 반영한다. 자동 치환 금지.
- 반영 후 GDK 인덱스를 다시 빌드하고(`gdk_build.py`) DPLAN의 `gdk_index_sha`가 바뀐 것을 릴리스 노트에 남긴다.

### 2.8 구현 상태 (2026-12-19)

구현됨: §2.1·§2.2 레지스트리 YAML과 `story_lint` SL12(Plan 1), §2.3 시리즈 엔진 경고(`series_engine_*`, DES-17 문구 포함), §2.4 `## 씬 리스트` 양식(PLT 템플릿), §2.5 참조 문서 4종과 `story-writer/SKILL.md` 조건부 로드, §2.6 근거 17행 등록, §2.7 검토 목록 35행 승인 및 `story_card_evidence_review.py --apply` 적용(`genre-cards/*.yaml` 27파일·31지시·37근거 추가, `rule`/`value`/`confidence`/`strength` 무변경), `gdk_build.py --check` 통과(`kb_version`: `gdk-8279a4b`), `CHANGELOG.md` 기록.
참고: `SRC-MINTO-PYRAMID`는 2026-12-19 멀티모달 AI 비전으로 아카이브 이미지 EPUB을 직접 열람해 장·쪽 위치를 확인하고 `argument-structure.md`에 반영했다.

## 3. 비목표·반목표

- **비목표:** 장편 영화 작법 전체 이식, 책 요약 문서 작성, 위치 수치의 재보정(코퍼스 측정 이후 별도 문서).
- **반목표:** 참조 문서가 길어져 작가가 매번 다 읽는 것 — 조건부 로드, 4줄 형식, `story-craft-core.md` 요약본은 1화면 이내. 작법 공식을 실증 규칙처럼 인용하는 것 — 모든 시드는 `I`와 출처. 책 내용의 장문 인용.

## 4. 완료 기준

1. `references/story-structure-profiles.yaml` + 스키마 테스트(계층 경계 연속, 모든 `positions` 항목에 출처·등급, 우선순위 목록이 존재하는 문서·카드를 가리킴).
2. `story_lint` SL12가 계층 시드를 읽는 테스트(DES-70 테스트에 포함).
3. `series_bible.py check` `engine` 경고 테스트, DES-17 QA-EP1 권장 항목 갱신.
4. 참조 문서 4종 + `story-writer/SKILL.md` 조건부 로드 문구, `check_md_links` 0 broken.
5. 레지스트리 17행 추가(열 수·`source_id` 유일성 테스트 — `check_source_registry.py`는 미디어 레지스트리 전용이라 해당 없음), 검토 목록 승인 뒤 카드 근거 반영과 GDK 재빌드.
6. `design_doc_status_check.py check`, `qa/run_gates.py --full`.

## 5. 위험과 완화

| 위험 | 완화 |
|---|---|
| 길이 계층 비율이 실제 숏폼·롱폼과 다름 | info 전용, 보드 실측(DES-62·65) 우선, 측정 후 보정 문서 |
| 작법서 간 상충(예: 3막 vs 5막) | 계층별 하나만 채택하고 다른 관점은 참조 문서의 "언제 쓰지 않나"에 명시 |
| 저작권 | 개념 수준·위치 메모만, 사본 비반입 |
| 카드 근거 재부착이 지시 의미를 바꿈 | evidence 추가만 허용, rule/value diff 0 테스트 |

## 승인 기록

| 날짜 | 전이 | 승인자 | 근거 | 비고 |
|---|---|---|---|---|
| 2026-12-18 | (신규) → `draft` | agent(pi) | 사용자 요청: 대본·시놉·플롯 보강 설계. 아카이브 작법서 대조 공백 분석 반영 | DES-70·70과 짝 |
| 2026-12-18 | `draft` → `review` | agent(pi) | 자체 QA: `design_doc_status_check` 0 error, 상대 링크 0 broken, DES-69 QA-LOGIC 설계안과 정합(§13 통합 메모), 구현자 관점 재독(빌더 체크) 반영 | |
| 2026-12-18 | `review` → `approved` | user | 사용자 지시 "응 승인할게 진행해"(DES-70–75 일괄 승인) | 구현은 DES-70 §9 순서로 작업계획서 작성 후 진행 |
| 2026-12-19 | `approved` → `active` | user | 사용자 지시 "남은 작업들을 전부 진행하자"(2026-12-19). 구현 커밋 b8dd499·fc6b4df·be05bff 및 §2.7 카드 35행 승인·적용(`kb_version: gdk-8279a4b`), `tests/test_gdk.py`·`tests/test_craft_references.py`·`qa/test_knowledge_source_registry.py` 통과 | `SRC-MINTO-PYRAMID` EPUB은 이미지 기반이라 `사본 불완전` 유지 |
