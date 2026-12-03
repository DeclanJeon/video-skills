# 카드 라이브러리 통합 마무리 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 시장조사로 만든 프롬프트 카드 619장과 추천 브릿지(`suggest_cards.py`)를 설계 문서·콜시트·품질 게이트에 연결하고, 재생성·대장 운영 규칙을 코드로 강제한 뒤 커밋한다.

**Architecture:** 라우터(`genre_profile.py`)는 결정적 판정을 유지하고 새 축 `content_kind`·`device`만 읽는다. 카드 선택은 `suggest_cards.py`(오프라인) + 호스트 분류기(선택)로 하고, 채택 카드는 `genre_dir.py build --card`가 콜시트 핀(`CARD-<id>@<sha7>`)으로 고정한다. 카드는 생성기가 만들지만 사람이 고친 카드는 덮어쓰지 않는다.

**Tech Stack:** Python 3 표준 라이브러리 + PyYAML + openpyxl, pytest, `qa/run_gates.py`.

**Spec:** [DES-18](../../../video-preproduction-skills/docs/design/18-genre-profile-and-routing.md), [DES-19](../../../video-preproduction-skills/docs/design/19-genre-taxonomy.md), 조사 보고 `prompt-guides/_research/flucto-market/REPORT.md`.

## Global Constraints

- `genre_profile.py`·`suggest_cards.py`는 외부 호출 없음(네트워크 import 금지). 같은 입력 → 같은 출력.
- 분류기(Jev)는 호스트(pi) 도구로만 호출. 설정에 없거나 실패하면 규칙 폴백. 제작을 멈추는 질문 추가 금지(DES-18 §4: 질문은 경로가 갈릴 때만 1개).
- 모든 카드 예시 문장은 `prompt-guides/verify.py` 통과. `qa/run_gates.py --quick` 12/12 통과가 완료 조건.
- 커밋에서 제외: `docs/superpowers/specs/2026-12-04-previs-v2v-camera-lock-design.md`(다른 세션 산출물).

## Review Focus

1. 사람이 고친 카드가 재생성에서 덮어써지지 않는가(해시 마커).
2. 엑셀 재생성 시 상태·메모가 보존되는가(카드 ID 기준).
3. `--card` 핀이 결정적이고, 잘못된 카드 ID에서 명확히 실패하는가.
4. 문서의 수치(카드 수·축 수)가 실제와 일치하는가.
5. 새 게이트가 tracked 파일을 다시 쓰지 않는가(gates.toml 규칙).

## 할 일 전체 (점검 결과)

| # | 할 일 | 종류 | 이 계획 |
|---|---|---|---|
| 1 | `REPORT.md` 수치(556→619, 라우터 공백 해소) 정정, 임시 파일 정리 | 정리 | Task 1 |
| 2 | DES-19 §2.2에 `content_kind`·`device` 축과 값 목록 | 설계 문서 | Task 2 |
| 3 | DES-18: 구현 현황, §3.1 별칭 확장, 새 §5.2 카드 추천(S0b), §8 카드 핀, §9 시험 T18-08~11 | 설계 문서 | Task 2 |
| 4 | `genre_dir.py build --card` → `CARD.json` + `call_fields[*].card_ref` 핀 | 구현 | Task 3 |
| 5 | 생성기 덮어쓰기 방지: 카드에 `generated-sha` 마커, 손댄 카드는 건너뜀 | 구현 | Task 4 |
| 6 | 엑셀 재생성 시 상태·메모 보존 | 구현 | Task 4 |
| 7 | `prompt-guides/verify.py`를 품질 게이트에 등록 | 구현 | Task 5 |
| 8 | 커밋 3개(라우터 확장 / 카드 라이브러리 / 추천 브릿지·설계 반영) → md-links·root-pytest 해소 | 마무리 | Task 6 |
| 9 | 상위 50장 사람 검수 | 사람 | 범위 밖 (대장 `상태` 열로 진행) |
| 10 | 카드 1장을 실제 제작까지 시험 | 승인 필요(생성 비용) | 범위 밖 |
| 11 | 쇼츠·Instagram 수요 보강 | 접근 차단 | 범위 밖 |
| 12 | 실사용 요청 로그로 Jev 재측정 | 데이터 필요 | 범위 밖 |

---

### Task 1: 조사 산출물 정리

**Files:** Modify `prompt-guides/_research/flucto-market/REPORT.md`, `README.md`; Create `prompt-guides/_research/flucto-market/.gitignore`

- [x] REPORT.md: 결과 수치를 `candidates.csv` 실측(619, 형식별·길이별)으로 교체. "카드화 전에 필요한 것"을 "해결됨(별칭·축 추가, 커버리지 보장)"으로 바꾸고 S0b·Jev 측정(규칙 top5 12/28, Jev 1단계 22/28, 2단계 형식 선택 6/6 — 표본 소규모)을 추가.
- [x] `.gitignore`: `__pycache__/`, `collect2.log`. 원본 `raw/`·`raw2/`(2.2MB)는 재현 근거라 커밋한다.
- [x] README.md(조사 폴더): 재생성 순서 `collect*.py → analyze.py → generate.py → (Jev 개연성) → install_router.py → write_catalog.py → build_xlsx.py` 기재.

### Task 2: 설계 문서 반영 (DES-19, DES-18)

**Files:** Modify `video-preproduction-skills/docs/design/19-genre-taxonomy.md`, `18-genre-profile-and-routing.md`

- [x] DES-19 §2.2 표에 두 행: `content_kind`(○, 1, 그룹 ad_type/mv_type/doc_type/creator_type 값 전부, "형식 함의: ad_type→cf, mv_type→music_video, doc_type→short_doc") · `device`(○, 2, 값 27종, "경로를 바꾸지 않음. 카드·콜시트 연출 지시용").
- [x] DES-18 구현 현황 블록에 2026-12-04 줄: 축 2종, `suggest_cards.py`, `--card` 핀.
- [x] DES-18 §5.2 신설 "카드 추천(S0b)": mode 표(noop/device/suggest), 분류기 2단계(형식→소재), `decide` 임계(proceed ≥0.6, alternatives 0.3–0.6, fallback), 폴백 규칙, 비차단 원칙과 §4와의 관계(질문 추가 아님), 데이터 전송 고지.
- [x] DES-18 §8에 4-1: 채택 카드는 `genre_dir.py build --card <id>`로 `CARD-<id>@<sha7>` 핀, 부서는 `note`를 should 수준 지시로 따른다(lint 대상 아님).
- [x] DES-18 §9 표에 T18-08(모호 요청 → suggest), T18-09(소재만 → device), T18-10(비카드 경로 noop), T18-11(카드 핀 결정성) — 각 시험 위치 `tests/test_suggest_cards.py`, `tests/test_genre_dir.py`.

### Task 3: `genre_dir.py build --card`

**Files:** Modify `video-preproduction-skills/scripts/genre_dir.py`; Test `video-preproduction-skills/tests/test_genre_dir.py`

인터페이스: `build(gpr, out, budget=1200, card_id: str | None = None)`. 카드가 있으면 `out/CARD.json` = `{id,title,content,structure,family,note,phrase}`(canon), `pin = f"CARD-{id}@{sha256(canon)[:7]}"`, `index["card"] = {"id","pin","note"}`, 모든 `call_fields[d]["card_ref"] = pin`. 알 수 없는 ID는 `ValueError("unknown card id: …")`, CLI는 종료 코드 2.

- [x] 실패 테스트 작성: ① 핀 형식·CARD.json 존재·call_fields 반영 ② 같은 입력 byte 동일 ③ 없는 ID → CLI 2 ④ `--card` 없으면 기존 출력과 동일(키 없음).
- [x] 실행해 실패 확인 → 구현 → 통과 확인.

### Task 4: 생성기 안전장치 (카드 덮어쓰기 방지, 대장 상태 보존)

**Files:** Modify `prompt-guides/_research/flucto-market/write_catalog.py`, `build_xlsx.py`; Test `video-preproduction-skills/tests/test_suggest_cards.py`(카드 마커 검사)

- [x] write_catalog: 카드 본문 끝에 `<!-- generated-sha: <sha256(본문 앞부분)[:12]> -->`. 재실행 시 기존 파일의 본문 해시가 마커와 다르면(사람이 고침) 건너뛰고 목록 출력. `shutil.rmtree` 제거(사라진 카드 ID는 `orphans`로 보고만).
- [x] build_xlsx: 기존 `card-ledger.xlsx`가 있으면 카드 ID → (상태, 담당/메모)를 읽어 새 파일에 이월.
- [x] 테스트: 모든 카탈로그 카드에 `generated-sha` 마커가 있고 형식이 맞음. 수동 확인: 카드 1장 수정 → 재생성 → 수정 보존, 대장 상태 1건 입력 → 재생성 → 보존.

### Task 5: 카드 검증 게이트 등록

**Files:** Modify `qa/gates.toml`

- [x] `[[gate]] name="prompt-cards" tier="quick" cwd="prompt-guides" cmd=["python3","verify.py","-q"] covers=["prompt-guides"]`(파일을 쓰지 않음). `--list`로 등록 확인.

### Task 6: 검증과 커밋

- [x] `python3 qa/run_gates.py --quick` 전체 통과(커밋 후 md-links 해소 확인 포함).
- [x] 커밋 1 `feat(genre): content_kind·device 축과 별칭 추가` — taxonomy.ext·genre-aliases·genre_profile·test_taxonomy_v2.
- [x] 커밋 2 `feat(prompt-guides): 시장조사 기반 카드 619장·대장·조사 근거` — prompt-guides/ 전체, gates.toml.
- [x] 커밋 3 `feat(intake): 카드 추천 S0b와 콜시트 카드 핀` — suggest_cards·테스트·genre_dir·SKILL.md·DES-18/19·이 계획.
- [x] 커밋 후 `run_gates.py --quick` 재실행 12+1/13 확인.
