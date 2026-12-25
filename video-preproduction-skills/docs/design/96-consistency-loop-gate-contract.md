# DES-96 — 일관성 루프 게이트 (Consistency Loop Gate)

- **문서 ID:** `DES-96` · **버전:** `r1` · **작성일:** 2026-12-25
- 상태: `draft`
- **연계:** [DES-01](01-pipeline-and-gates.md) §게이트 루프 · [DES-36](36-preproduction-completeness-contract.md) · [DES-69](69-story-logic-gate-contract.md) · [DES-70](70-story-core-and-script-to-directing-handoff.md)
- **작업지시서:** [2026-12-25-des96-consistency-loop-work-order.md](../../../docs/plans/2026-12-25-des96-consistency-loop-work-order.md)

## 1. 목적

시놉 → 플롯 → 대본 → 에셋(캐릭터·페르소나·의상·장소·소품) → 콘티 → 컷 이미지 → 스토리보드 시트가 **서로 같은 작품**임을 항목 단위로 검사하고, 어긋나면 고치고 다시 검사해 **필수 항목 100%** 가 될 때만 다음 단계로 넘긴다.

비목표: 연출 취향의 합격 판정(점수만 표시), 자동 수정 생성(수정은 에이전트가 하고 이 게이트는 무엇을 고칠지 지시한다), 외부 LLM API 호출(판정은 하네스의 독립 검수자가 한다).

## 2. 검토한 방식

| 방식 | 장점 | 단점 | 판정 |
|---|---|---|---|
| A. 손으로 관리하는 추적표(trace.json) | 명확함 | 표 자체가 낡는다. 빠뜨린 행은 검사되지 않는다(fail-open) | 기각 |
| B. 문서 전체를 LLM에 주고 점수 받기 | 구현이 짧다 | 점수가 재현되지 않고 근거가 없으며 무엇을 고칠지 모른다 | 기각 |
| **C. 산출물에서 검사 항목을 자동 유도 + 내용 해시에 묶인 판정 원장** | 누락이 곧 미검증(fail-closed), 고친 부분만 재검수, 근거가 남는다 | 검수 항목 수가 많다 | **채택** |

C는 빌드 시스템과 같은 원리다. 검사 항목(obligation) = 빌드 타깃, 양쪽 원문의 해시 = 입력, 판정 = 캐시. 입력이 바뀌면 판정은 저절로 무효가 되므로 별도의 변경 전파가 필요 없다.

## 3. 검사 항목

범위는 누적이다: `story` ⊂ `board` ⊂ `images`.

| 범위 | kind | 방식 | 필수 | 내용 |
|---|---|---|---|---|
| story | `story_structure` | 코드 | ✔ | SYN·PLT·SCR 존재, 비트↔씬이 양방향으로 빠짐없음 |
| story | `syn_in_plt` | 검수 | ✔ | 시놉의 주장마다 플롯에 실현되는 비트가 있다 |
| story | `plt_in_scr` | 검수 | ✔ | 비트마다 배정 씬의 대본이 그 사건을 담는다 |
| story | `scr_grounded` | 검수 | ✔ | 씬이 시놉·플롯과 모순되거나 없는 큰 사건을 만들지 않는다 |
| board | `refs_resolve` | 코드 | ✔ | 컷의 CHR/WRD/LOC/ENV/PRP 참조가 실제 바이블 파일로 풀린다 |
| board | `board_coverage` | 코드 | ✔ | 모든 씬에 컷, 모든 컷에 실제 씬, 모든 대사가 원문 그대로 |
| board | `action_in_board` | 검수 | ✔ | 대본의 지문마다 그 씬의 컷 어딘가에 구현돼 있다 |
| board | `cut_grounded` | 검수 | ✔ | 컷이 대본에 없는 사건을 만들거나 뒤집지 않는다 |
| board | `cut_assets` | 검수 | ✔ | 컷 서술이 참조한 에셋 바이블과 어긋나지 않는다 |
| board | `continuity` | 검수 | ✔ | 같은 씬의 이웃 컷 사이에서 위치·소품·의상이 이어진다 |
| board | `persona` | 검수 | ✔ | 인물의 씬별 행동이 페르소나·결정 규칙·습관과 맞는다 |
| board | `entity_facts` | 검수 | ✔ | 한 에셋에 대한 서술이 시놉·플롯·대본·바이블에서 모순되지 않는다 |
| board | `asset_used` | 코드 | ✔ | 정의된 에셋 바이블(CHR/WRD/LOC/ENV/PRP/SET)은 어느 컷에서든 참조된다(참조 칸을 비워 검사를 없애는 것을 막는다) |
| board | `cut_refs_complete` | 검수 | ✔ | 컷 서술에 나오는 에셋이 참조 칸에서 빠지지 않았다 |
| board | `doc_consistent` | 검수 | ✔ | 세계관·연출·음향 바이블과 콘티 문서 전체가 시놉·플롯·대본과 모순되지 않는다 |
| images | `ref_file` / `ref_matches` | 코드·시각 검수 | ✔ | 등장 인물마다 캐릭터시트가 있고, 모든 에셋 참조 이미지가 유효하며 바이블과 같다. 패널 검수에는 해당 시트가 비교 대상(`refs`)으로 붙는다 |
| images | `prompt_matches` | 검수 | ✔ | 최신 VPR/GEN 프롬프트가 콘티와 다른 것을 지시하지 않는다 |
| board | `emotion_fit` | 검수 | 참고 | 컷의 연기·감정이 비트 감정에 맞는다 |
| images | `panel_file` | 코드 | ✔ | 패널마다 실제 PNG(짧은 변 ≥256px), 화면비 일치, 다른 컷과 바이트 중복 없음 |
| images | `panel_identity` / `panel_wardrobe` / `panel_location` / `panel_props` / `panel_action` | 시각 검수 | ✔ | 컷 패널이 콘티·바이블과 같다 |
| images | `sheet_coverage` | 코드 | ✔ | 모든 패널이 시트에 정확히 한 번, 시트가 현재 패널 바이트로 조립됨 |
| images | `panel_continuity` | 시각 검수 | ✔ | 같은 씬의 이웃 패널을 나란히 놓고 좌우 위치·화면 방향·손발·소품 상태가 설명 없이 바뀌지 않는지 본다 |
| images | `panel_defects` | 시각 검수 | ✔ | 패널마다 "결함을 찾아라"는 열린 질문. 확인형 질문만으로는 통과한 결함이 실작품에서 나왔다 |
| images | `panel_framing` | 시각 검수 | ✔ | 콘티에 적힌 샷 크기·앵글대로 그려졌다(연출 지시이지 취향이 아님 — production-qa의 `rlm_shot_scale_mismatch` 반려와 같은 기준) |

항목은 문서에서 자동 유도한다. 대본 지문·시놉 주장이 새로 생기면 새 미검증 항목이 생긴다.

## 4. 판정 규칙 (형식적 통과 방지)

1. **독립 검수만 인정:** 필수 항목의 `pass`는 `reviewer_mode`가 `subagent`/`external`/`human`일 때만 센다. `inline`은 거부.
2. **원문 인용 강제:** 글 항목의 `pass`는 주장 쪽과 근거 쪽에서 각각 1개 이상의 인용이 그 조각의 실제 부분 문자열이어야 한다(공백 정규화, 4자 이상). 시각 항목은 주장 인용 + `observed`(이미지에서 본 것, 20자 이상).
3. **함정 문항:** 검수 묶음(packet)에 산출물에 없는 지어낸 주장을 실제 근거와 짝지은 함정을 섞는다(주장이 근거에 있어야 하는 kind만 대상이라, 그런 항목이 없는 묶음에는 함정이 없다). 함정을 하나라도 `pass`하면 **묶음 전체를 거부**한다. 정답지는 `consistency/keys/`에 두며 검수자에게 주지 않는다(보안 장치가 아니라 대충 통과를 잡는 장치).
4. **판정 고정:** 판정은 항목 위치가 아니라 `(kind, 입력 해시)`로 찾는다. 같은 입력 해시의 `fail`은 내용이 바뀌기 전까지 유지된다. 사람(`human`) 판정만 뒤집을 수 있다. 검수자를 바꿔 가며 통과를 받아내는 것을 막는다.
5. **해당 없음:** `syn_in_plt`(이야기 주장이 아닌 줄)와 `action_in_board`(화면에 담을 행동이 아닌 줄)만 `not_applicable`+사유를 받고, 분모에서 빠지며 보고서에 따로 나열한다.
6. 묶음의 모든 항목에 정확히 한 번 답해야 한다. 일부·중복은 거부. 함정을 통과시킨 묶음은 폐기(void)된다.
7. **조용히 버리지 않는다:** 닫히지 않은 코드펜스, 중복 ID, 씬 밖 본문, 해석 못 한 에셋 참조는 코드 항목 실패다.

## 5. 루프

```
check ──open 없음──▶ 100%, 게이트 통과
  │
  ▼ next: 가장 상류 계층의 미해결 항목만 (story → assets → board → images → sheets)
  ├─ fix    : 코드 검사 실패 또는 fail 판정 → 산출물 수정
  └─ review : 미검증·stale → packet → 독립 검수 → record
  └────────────────── 다시 check
```

- **상류 우선:** 시놉이 어긋난 상태로 콘티를 검수하면 다시 검수해야 한다. 상류 계층이 닫히기 전에는 하류 묶음을 만들지 않는다(`--all`로 우회 가능).
- **에스컬레이션:** 지금 `fail`인 항목이 서로 다른 내용으로 3번 `fail`했으면 `escalated`(exit 3). 에이전트는 루프를 멈추고 사용자에게 묻는다.
- **사용자 수용:** `accept --oid --quote "<사용자 말>"`만이 남은 항목을 통과시킨다. 점수에는 pass로 세지 않고 `user_accepted`로 따로 표시하며, 내용이 바뀌면 무효다. DES-01의 "2회 후 residual 진행"과 QAR waiver는 이 게이트에 적용되지 않는다.

## 6. 점수

`점수 = pass 수 / (전체 필수 − not_applicable)`. 계층별·전체를 낸다. 게이트 통과 조건은 점수가 아니라 **필수 미해결 0** 이다(반올림으로 100%가 보이지 않도록 점수는 소수점 아래를 버린다). `record`마다 `consistency/history.jsonl`에 쌓는다. 참고 항목은 별도 `advisory_pct`.

## 7. 프로젝트 파일

```
consistency/contract.json     {"schema":"consistency-v1"}   — 있으면 강제
consistency/verdicts.jsonl    판정 원장(append-only)
consistency/history.jsonl     라운드별 점수
consistency/packets/P###.json 검수자에게 주는 묶음
consistency/keys/P###.json    함정 정답지
consistency/report.md         사람이 읽는 현황
```

## 8. 게이트 연결

| 단계 | 범위 |
|---|---|
| QA1 | `story` |
| QA2 (이미지 생성 전) | `board` |
| QA3 (시트 확정) · QA4 (프로덕션 진입) | `images` (QA3이 없는 경로의 QA4는 `board`) |

`stage_gate.evaluate`가 유일한 연결점이다. `project_pre_to_pro`·`ledger.py register`는 이를 통해 그대로 차단된다. **계약 파일이 없는 기존 프로젝트는 경고만** 낸다. `project_home.py create`로 만드는 새 프로젝트는 계약 파일이 자동 생성된다. 기존 프로젝트는 `consistency.py init`으로 켠다.

## 9. CLI

```
consistency.py init    --project ROOT
consistency.py check   --project ROOT [--scope story|board|images] [--json]   # exit 0/1/2/3
consistency.py next    --project ROOT [--scope] [--json]
consistency.py packet  --project ROOT [--scope] [--limit 25] [--all]
consistency.py record  --project ROOT --packet P001 --verdicts FILE
consistency.py accept  --project ROOT --oid ID --quote TEXT
```

## 10. 한계

- 내용 판정의 품질은 검수자에게 달렸다. 인용·함정·판정 고정은 대충 통과를 줄일 뿐 판단의 정확성을 보증하지 않는다.
- 원문 분해는 줄·문단 단위다. 한 줄에 여러 사건이 있으면 검수자가 모두 확인해야 한다.
- 캐릭터시트는 파일·폴더 이름의 에셋 ID(`CHR-01`)로 찾는다(`05_sheet/{REF,refs,ref,references,characters}`, `02_assets`, `02_bible`). ID가 없는 이름은 찾지 못해 "시트 없음"이 된다.
- `reviewer_mode`는 자기 신고다. 원장 파일에 직접 쓰거나 `human`이라고 적는 것은 이 게이트가 막지 못한다.
- 게이트는 QA 통과·산출물 원장 등록·프로덕션 진입을 막는다. 이미지·영상 생성 MCP를 직접 호출하는 것 자체는 막지 못한다.
- 항목 ID는 위치 기반이라 앞 줄을 끼워 넣으면 뒤 항목의 실패 **횟수** 이력이 어긋날 수 있다. 판정 자체는 내용 해시로 찾으므로 영향받지 않는다.
- 시놉의 메타 섹션(피치·입력 핀·참고 등)과 첫 소제목 앞의 문서 정보 줄(형식·입력 핀 등)은 주장으로 보지 않는다.
- 버전 파일(`CHR-01-v3.md`, `SHT-01-v2.cells.json`)은 가장 높은 버전만 현재본으로 본다.

## 승인 기록

| 날짜 | 전이 | 승인자 | 근거 |
|---|---|---|---|
| 2026-12-25 | (신규) → draft | 사용자 지시 | "설계문서를 만들자 … 작업지시서를 만들어서 작업을 진행해" |
