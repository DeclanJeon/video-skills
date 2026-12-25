# DES-96 일관성 루프 게이트 — 작업지시서

**Goal:** 점검에서 확인한 8개 항목의 빈칸을 모두 코드와 테스트로 닫는다.
**Spec:** [DES-96](../../video-preproduction-skills/docs/design/96-consistency-loop-gate-contract.md)
**진행률 정본:** [des96-consistency-tracker.csv](des96-consistency-tracker.csv) (`progress_pct` 0/25/50/75/100, 100은 테스트 통과 후에만)
**Tech:** Python 3 표준 라이브러리 + Pillow(이미 필수). 새 의존성 없음.

## 전역 제약
- 작업은 `.worktrees/des96-consistency`(브랜치 `des96-consistency-loop`)에서만 한다. 다른 세션의 미커밋 파일을 건드리지 않는다.
- 계약 파일이 없는 기존 프로젝트의 게이트 결과는 바뀌지 않는다(경고 추가만).
- 테스트를 먼저 쓰고 실패를 확인한 뒤 구현한다.

## Review Focus
1. 실제 프로젝트의 대본 형식 차이(`지문:` 접두, 자유 문단, `- Dnnn:`, `meta:`)에서 지문이 조용히 누락되지 않는다.
2. 파싱 결과가 0건이면 통과가 아니라 실패다.
3. `sheet`·`adopted_take`처럼 뒤 단계가 쓰는 보드 열 때문에 판정이 무효화되지 않는다.
4. 함정 문항이 정상 검수자를 억울하게 거부하지 않는다(내용이 겹치는 짝은 함정으로 쓰지 않는다).
5. 게이트 코드가 예외를 던지면 통과가 아니라 차단이다.

## 빈칸 → 작업 대응 (수용 기준)

| 점검 항목 (당시 구성도) | 100%의 정의 | 작업 |
|---|---|---|
| 시놉↔플롯↔대본 (30%) | story 4개 kind가 유도·검사·차단 | T1, T2 |
| 대본→콘티 (65%) | 지문·대사·씬이 양방향 검사 | T1, T2 |
| 에셋 연결 (70%) | 풀리지 않는 참조는 오류 | T2 |
| 페르소나·캐릭터 내용 (25%) | `persona`·`entity_facts`·`cut_assets` | T2 |
| 이미지·시트 시각 일치 (45%) | 패널 파일 검사 + 5개 차원 시각 검수 | T3 |
| 불일치 시 반복 (30%) | next/packet/record 루프, 에스컬레이션, 예외 없음 | T4, T5 |
| 컷 이미지→시트 (70%) | 시트 누락·중복·낡음 차단 | T3 |
| 일관성 % (0%) | 계층별·전체 점수, 이력, 보고서, resume 표시 | T4, T6 |

## 작업

### T1. 산출물 파서 — `video-preproduction-skills/scripts/consistency_sources.py`
- [x] `load(project) -> Model` : `claims`(SYN), `beats`(PLT, 씬 참조 포함), `scenes`(SCR: `atoms`, `dialogue`), `cuts`(index.csv 행 + CNT/STB/scene-direction의 컷 서술 = dossier), `assets`(바이블), `panels`(컷별 PNG), `sheets`(cells.json), `errors`
- [x] 의미 열만 dossier에 넣고 `@vN` 핀은 해시에서 제거
- [x] 테스트: `tests/test_consistency_sources.py`

### T2. 검사 항목 유도 (글) — `consistency_obligations.py`
- [x] `derive(model, scope) -> list[Obligation]` (`id, kind, layer, required, mode ∈ code|text|visual, claim[], evidence[], problem, hash`)
- [x] story·board 범위의 모든 kind
- [x] 테스트: 시놉 교체, 지문 추가, 없는 CHR 참조, 대사 누락, 빈 파싱이 각각 미해결 항목이 된다

### T3. 이미지·시트 항목 — `consistency_obligations.py`, `assemble_sheet.py`
- [x] `panel_file`, `sheet_coverage`, 시각 5차원 + 구도(참고)
- [x] `assemble_sheet.py`의 cells에 `sha256` 기록(낡은 시트 감지)
- [x] 테스트: 가짜 `png` 텍스트, 중복 패널, 화면비 불일치, 시트 누락, 조립 후 패널 교체

### T4. 원장·점수·루프 — `consistency_gate.py`
- [x] `status(project, scope)`, `record(project, packet_id, verdicts)`, `make_packet(...)`, `accept(...)`
- [x] §4 규칙 1~6, §5 에스컬레이션, §6 점수·이력·report.md
- [x] 테스트: inline 거부, 가짜 인용 거부, 함정 통과 시 묶음 거부, fail 고정, 3회 실패 escalated, 수정 후 stale, 사용자 수용

### T5. CLI와 게이트 연결 — `consistency.py`, `cp2/stage_gate.py`
- [x] §9 명령, exit 0/1/2/3
- [x] QA1~QA4에 §8 범위 적용, waiver 불가, 예외 = 차단
- [x] 테스트: 계약 있는 프로젝트의 QA 2회차 REVISE+residual로도 통과 못 함, 계약 없으면 기존 결과 그대로

### T6. 오케스트레이터 배선
- [x] `project_home.py create` 가 contract.json 생성
- [x] `stage_bridge.py`: QA 단계 mandatory_commands, `--resume` 점수 표시
- [x] `SKILL.md`, `production-qa/SKILL.md`, `production-qa/references/consistency-review.md`(검수자 지시문)

### T7. 실전 검증
- [x] 실제 프로젝트 2개 이상의 **복사본**에서 파서·항목 수·오류 확인, 파서 결함 수정
- [x] 합성 프로젝트로 루프 전체(실패→수정→재검수→100%) 실행
- [x] 실제 독립 검수자(subagent)로 packet 1개 이상 판정

### T8. 검증과 검토
- [x] `python3 qa/run_gates.py --quick`, 설계 문서 검사, md 링크
- [x] 새 컨텍스트 검토자 리뷰 → 지적 반영

## 수행 결과 (2026-12-25)

- `tests/test_consistency.py` 통과. 전체 게이트의 남은 실패(previs_v2v 4, `qa/` 6, des82 BVH 1, render-evidence 만료, root-pytest 파일명 충돌)는 변경 전 HEAD에도 같다.
- 독립 코드 검토에서 fail-open·교착 14건이 나와 재현 테스트를 추가하고 수정했다.
- 남은 한계: 내용 판정의 정확성은 검수자에게 달렸다. 큰 작품은 검수 항목이 1,500개를 넘어 검수 비용이 든다. 기존 프로젝트의 시트는 해시가 없어 켜면 재조립이 필요하다.

## 재QA (2026-12-25) — "정말 100%인가"에 대한 결과: 아니었다

| 회차 | 방법 | 발견 |
|---|---|---|
| 2차 | 침투 시험 10개 | 10개 모두 100%로 통과(캐릭터시트 미검사, 참조 칸 비우기, 세계관·콘티 문서·프롬프트 미검사) |
| 2차 | 실제 작품에 결함 7건 삽입 후 블라인드 검수 | 7/7 검출, 정상 10/10 통과 (검수자 1명·작품 1개·표본 17건) |
| 3차 | 독립 침투 검토 | 15건(조용히 버려지는 본문, 교착, 예외) |
| 3차 | 실제 프로젝트 34개 일괄 실행 | 버전 파일명 오탐(바이블 없음 126 → 5건), 소제목 없는 시놉 누락 |
| 4차 | 3차 수정분 독립 검토 | 8건(컴파일러의 실제 프롬프트 파일명 미검사 등) |

모두 재현 테스트를 추가해 수정했다. **4차에서도 결함이 나왔으므로 남은 결함이 없다고 주장하지 않는다.**

## 실작품 파일럿 및 후속 보강 (2026-12-25)

이솝 우화 「사자와 생쥐」(`~/Documents/Media_Studio/25_그림동화/aesop-lion-mouse-30s`)를 시놉→플롯→대본→바이블→콘티→캐릭터시트·참조→8컷 패널→스토리보드 시트(`05_sheet/SHT-01.png`)까지 제작해 독립 검수자 판정만으로 **171/171 (100.0%, 사용자 수용 0건)** 을 달성했다.

| 보강 | 커밋 | 내용 |
|---|---|---|
| 이웃 패널 연속성 | `da8a986` | `panel_continuity` 추가 — 이웃 컷 이미지를 나란히 대조 |
| 샷 크기·구도 필수화 | `60136c6` | `panel_framing`을 참고→필수 승격 (`production-qa`의 `rlm_shot_scale_mismatch` 기준과 정합) |
| 열린 결함 탐색 + 한글 캡션 | `b21364d` | 패널별 `panel_defects` 필수 항목 추가; `assemble_sheet.py` 시트 캡션 한글 □□ 깨짐 수정 |
| 테스트 충돌·누출 검사 | `f0ebca6`, `22b1109` | `tests/test_story_pitch.py` → `test_story_pitch_carry.py` 파일명 충돌 해소, `consistency_sources.py` 금지어(`fences`) 제거 |
| 시트 직접 시각 검수 | 2026-12-25 후속 | `SHT-01.png` 직접 열람 대조 완료(캐릭터·생쥐 왼쪽 귀 노치·앞발 연속성·낮→노을·그물·한글 캡션 정상; `S01-C04-P1`은 지정 `medium` 대비 약간 넓은 참고 소견, `emotion_fit` 참고 점수는 미검수 0.0%) |

알려진 미해결·한계:
- `reviewer_mode` 자기 신고와 원장 직접 기록, 이미지·영상 생성 MCP 직접 호출은 게이트가 막지 못한다.
- 비용: 8컷 파일럿에 이미지 생성 약 30회, 독립 검수 약 20회가 들었다. 장편 적용 전 검수 비용 절감 설계가 필요하다.
