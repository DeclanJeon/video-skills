# DES-95 — 크래프트 규칙 원장(CRL)과 승격 계약

- **문서 ID:** `DES-95` · **버전:** `r1` · **작성일:** 2026-12-24
- 상태: `active`
- **상위/연계 계약:** [DES-09](09-reference-prompt-learning.md) §4(PPL) · [DES-19](19-genre-taxonomy.md)(장르 축) · [DES-30](30-rhythm-dual-format-and-motion-sfx-contract.md)(리듬 입력 린트) · [DES-92](92-action-technique-cards.md)(실측 결과 인프라)
- **유래:** [OSS 크래프트 레슨 카탈로그](../../../docs/superpowers/specs/2026-12-24-oss-video-craft-lessons-catalog-design.md) §10의 G3+G6+G7 — 2차 QA로 확정된 잔여 공백

## 1. 무엇을 해결하는가

EP03을 만들다 "너무 빠르다"고 반려된 판단이 EP04에서 자동으로 적용되지 않는다. 프로덕션 **내부**의 피드백 루프는 있다 — take-reviewer는 같은 RLM 결함 코드가 연속 2테이크에서 반복되면 총괄에 보고한다. 그러나 그 판단이 프로덕션이 끝난 뒤에도 **프로덕션 간**으로 지속하는 규칙 원장은 없었다. CRL이 그 원장이다.

## 2. PPL과의 경계

| | PPL (DES-09 §4) | CRL (이 문서) |
|---|---|---|
| 원천 | 레퍼런스 프롬프트 | 프로덕션 반려·승인·측정 판례 |
| 질문 | 좋은 프롬프트는 어떻게 쓰는가 | 만들다가 무엇이 반려/승인됐는가 |
| 소유 | video-prompt-engineer | 패키지 수준(아래 §5) |
| 파일 | `video-prompt-engineer/references/pattern-ledger.md` | `references/craft-rules-ledger.yaml` (루트) |

한 사건이 두 원장 모두에 해당하면(레퍼런스 유래 패턴이 프로덕션에서 반려된 경우) CRL이 판정의 정본이고, PPL 행의 상태는 CRL을 가리킨다.

## 3. 규칙 스키마

규칙은 YAML 1항목이다. 스키마 강제는 `scripts/craft_rules.py validate`가 CRL-01~CRL-07로 수행한다.

| 필드 | 의미 |
|---|---|
| `id` | `CR-nnn` |
| `statement` | 실행문 — 명령형, 검사 가능한 한 문장 |
| `layer` | `prompt`/`board`/`post` — 번역층(§4). 필수 |
| `genre_axes` | DES-19 축 이름만. 비어 있으면 전 장르 적용 |
| `precedent` | 판례 1건 이상 — project/date/type(rejection·approval·measurement)/summary. **내용 0**(인물·장소·대사·고유 수치 금지, DES-09 R2 계승) |
| `self_check` | 리뷰어가 스스로에게 묻는 한 문장 |
| `status` | `observed` → `validated` / `rejected` (§6) |
| `budget_priority` | prompt층 필수 — `high`/`medium`/`low` (§7) |
| `source` | 유래 — 카탈로그 원리(M1/M4…) 또는 production |

## 4. 번역층(layer) — 규칙이 사는 곳

OSS 1티어 repo는 코드 렌더(Remotion·HTML)라 이징 곡선·ms·홀드 프레임으로 통제하지만, AI 영상 모델은 텍스트로 통제한다. 그래서 모든 규칙은 자신이 사는 층을 명시한다:

- **prompt**: 생성 모델에 텍스트로 요구할 수 있는 것 — 조명 방향·카메라·표정·구도
- **board**: 멀티컷 설계에서 결정되는 것 — 리듬·캐리·컷 배치. 멀티컷 영상의 리듬은 생성이 아니라 편집이 만든다
- **post**: 생성 후 측정·편집으로 확보되는 것 — 비트 싱크·종료 방식·음향 정합

코드 렌더에서 검증된 규칙이 AI 생성에서 성립한다는 보장은 없다. 층 명시는 규칙을 검증 가능한 단위로 자르는 일이다.

## 5. 소유와 소비

- **소유:** 패키지 수준 산출물(프로젝트 산출물이 아님). 기록은 판례가 발생한 부서(take-reviewer·continuity-reviewer·QAR)가 하고, 원장 무결성은 `craft_rules.py validate`가 강제한다.
- **소비:** prompt층 규칙은 `video-prompt-engineer`/`scene_prompt_compile`이 `query --layer prompt --format <format>`으로 받아 budget_priority 순으로 예산 안에 넣는다. board층은 스토리보드 린트, post층은 편집 검수가 소비한다.

## 6. 승격 계약

PPL R4의 어휘를 계승하되 판례 원장에 맞게 정의한다:

```
observed ──(2곳 이상 재현)──> validated
observed ──(실측 실패)──────> rejected
```

- `observed`: 단일 프로덕션 사건 1건의 판례. 원장 등록은 이 상태로 시작한다.
- `validated`: **서로 다른 프로젝트·모델·장면 중 2곳 이상**에서 효과가 재현됨. prompt층 규칙은 **대상 모델 실측**(규칙 적용 프롬프트의 생성물에서 준수 효과 확인) 없이 validated로 올리지 않는다. 실측 인프라는 DES-92 action-card-results를 재사용한다.
- `rejected`: 실측에서 효과가 없거나 역효과. 쿼리에서 기본 제외되지만 원장에서 삭제하지 않는다 — 재실험 비용을 막는 기록이다.

## 7. 프롬프트 예산 규칙(G7)

prompt층 규칙은 컷 프롬프트의 길이 예산을 소비한다. DES-61의 압축 순서와 마찬가지로, 예산 압박 시 `low`부터 밀려나고 `high`는 마지막까지 남는다. 새 prompt층 규칙은 추가가 아니라 **배분**이다 — budget_priority 없는 prompt층 규칙은 CRL-04가 거부한다.

## 8. 운영 절차

1. 프로덕션에서 반려/승인/측정 판례가 생기면 해당 부서가 규칙 후보를 `craft_rules.py add`로 등록한다 — validate를 통과해야 쓰인다.
2. 판례가 없는 규칙(추상적 좋은 관행)은 등록되지 않는다. CRL-05가 강제한다 — 이것이 M1 "반려되지 않은 규칙은 채택하지 않는다"의 구현이다.
3. 외부 OSS 판례는 `project: external-oss-<repo>`로 구조만 기록한다(내용 0).
4. 분기마다 또는 프로덕션 종료 시 observed 규칙의 재현 여부를 검토해 승격/폐기한다.

## 9. 시드 규칙

초기 시드 3건은 카탈로그 §10의 확정 공백에서 유래했다: CR-001 캐리 지명(board)·CR-002 종료 방식 연속 회피(post)·CR-003 조명 키 방향 명시(prompt). 모두 `observed`로 시작하며, 실제 프로덕션 실측으로만 승격한다.

## 10. 캐리 계약 — 설계 시점의 전방 강제 (카탈로그 G1·G5)

continuity-reviewer는 생성 **후** 전후 컷의 동작 위상·방향·시선을 검증한다(정확성). 캐리 계약은 그 전방 대응이다: 보드를 만들 때 경계를 넘는 것을 **지명**하지 않으면 검증할 것이 애초에 없다. 아무것도 어떤 경계도 넘지 않는 시퀀스는 정확한 컷들의 나열일 뿐 영상이 아니다(CR-001의 판례).

1. **보드 링크 `carry` 필드.** 체이닝 관계(`continuous_action`/`angle_change`/`reaction`/`spatial_move`)로 연결된 인접 컷 경계에는 링크에 `carry` 문자열을 둔다 — 이 경계를 넘어 살아남아 움직이는 것 한 줄(운동체·카메라 벡터·빛의 이동). `time_elision`/`cross_cut`/`flashback`/`intentional_discontinuity`는 의도된 단절이라 면제다. 검사는 `video-preproduction-skills/scripts/carry_lint.py`가 `CRY-01` 경고급으로 수행한다 — 조언이지 차단이 아니다.
2. **피치 카드 `carry`·`exclusions` 필드.** story-pitches 카드에 `carry`(이 개념에서 경계를 넘는 것)와 `exclusions`(이 개념이 금지하는 것의 목록)를 둘 수 있다. 부재는 `PC06` 경고, 있으나 비었거나 형태가 틀리면 오류다. 경고는 validate 종료 코드를 실패로 바꾸지 않는다 — 이 계약 이전에 쓰인 카드가 깨지지 않는다.
3. 컷 프롬프트로의 전달은 prompt층이 아니라 board층 자산이다 — 캐리는 생성 모델에 대한 지시가 아니라 컷 배치에 대한 설계 강제다.
