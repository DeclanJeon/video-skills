# DES-75 — 구도·애니메이션 연기 참조, 시각 근거 등록, 설계 문서 관리 정비 (Composition & Animation References, Visual Sources & Design Governance)

- **문서 ID:** `DES-75` · **버전:** `draft-r1` · **작성일:** 2026-12-18
- 상태: `active`
- **상위/연계 계약:** [DES-14](14-nonverbal-visual-storytelling-contract.md) · [DES-21](21-genre-reference-corpus-pipeline.md)(근거 등급) · [DES-25](25-motion-comic-contract.md)·[DES-26](26-anim-2d-contract.md)·[DES-27](27-anim-3d-contract.md)(매체 계약, `draft`·도구 없음) · [DES-62](62-shortform-planning-structure-and-delivery-gaps.md) §4.17·4.18(린트 코드·설계 문서 상태) · [DES-72](72-story-structure-profiles-and-craft-references.md) §2.6(작법서 등록 형식) · [DES-73](73-visual-progression-transition-grammar-and-directing-preview.md)(시각 진행·전환 근거)
- **적용 부서:** `cinematographer`, `storyboard-artist`, `performance-director`, `film-editor`, `character-designer`, `lighting-director`, `production-qa`(QA3), 유지보수자

## 1. 문제

| 공백 | 증거(2026-12-18) |
|---|---|
| **구도 어휘** | 삼분할·유도선·명암 덩어리(노탄)·시선 흐름 0건. 구도 원칙은 무대사(DES-14)·광고 사전에만 흩어져 있다. 세로 9:16 규칙(`vertical-916.md`)은 안전영역 중심이다 |
| **애니메이션 연기·타이밍** | DES-25/26/27은 `draft`이고 "계약만, 도구 없음". 12원칙·타이밍 차트·액션 라인 0건(예비동작·스쿼시는 11건 산발). DES-26 §6 열린 항목: "홀드 단위와 임팩트 프레임 빈도는 관행 추정" |
| **시각 작법서 근거** | 레지스트리에 Katz·Mercado·Block·Weston·Murch·Brown·Chion은 있으나 Kenworthy, Mateu-Mestre, Pearlman, Reisz, Alton, Malkiewicz, Lumet, Williams, Hooks(애니), Stanchfield·Hahn, Culhane, 스토리보드 3권(Cristiano·Hu·Paez) 0건 — 로컬 아카이브(`ARCH`, DES-72 §1)에 텍스트 사본 있음 |
| **설계 문서 관리** | `design_doc_status_check.py`에서 상태 표기 없음·비표준 13건(DES-10·11·13·14a·22·34·41·42·43·46 `validated`·48·49·63), 승인 기록 없는 `legacy_unrecorded` 18건. 루트 `SKILL.md`가 `47-provider-doc-sync…md` 링크를 "DES-50"으로 표기(실제 DES-50은 Three.js 플레이트). 번호 공유 문서(DES-42/42-HOME, DES-43/43-MULTISHOT)는 접미사로 구분돼 있어 의도된 것이나 규칙이 문서화돼 있지 않다 |

## 2. 결정

### 2.1 구도 참조 (`cinematographer/references/composition-craft.md`, 신설)

개념 요약 + 출처 ID만 담는다(책 문장·도판 복제 금지). 각 항목은 "무엇 / 언제 / 언제 쓰지 않나 / 보드·패널에서 확인하는 법" 4줄.

| 개념 | 요지 | 출처(I) |
|---|---|---|
| 시선 흐름(eye flow) | 화면 안 주목점이 읽히는 순서를 설계. 컷 사이 주목점 위치 연결은 DES-73 `eye_trace_cut` | SRC-MATEU-FRAMEDINK, SRC-MURCH-BLINK |
| 명암 덩어리(노탄·value grouping) | 화면을 2–3단계 명암 덩어리로 단순화했을 때 주제가 읽히는가 | SRC-MATEU-FRAMEDINK, SRC-ALTON-PAINTING |
| 대비·친화 7요소 | 공간·선·형태·톤·색·움직임·리듬의 대비/친화로 강도 조절 → DES-73 `contrast_affinity` | SRC-BLOCK-VISUALSTORY |
| 깊이 평면·전경 | 전/중/배경 배치, 전경 가림으로 관계 표현(DES-14와 연결) | SRC-KATZ-SHOTBYSHOT, SRC-MERCADO-EYE |
| 프레임 속 프레임·갇힘 | 문틀·창으로 고립·감시 표현 | SRC-MERCADO-EYE |
| 음의 공간(여백) | 시선 방향 쪽 여백(룩룸), 고립감은 반대 쪽 과잉 여백 | SRC-MERCADO-EYE |
| 렌즈 심리 | 광각=공간 왜곡·불안, 망원=압축·갇힘 → DES-73 `lens` 축 | SRC-LUMET-MAKING, SRC-MERCADO-EYE |
| 카메라 높이와 지위 | 높이·앵글로 지위 이동(PLT `status_shift`와 연결) | SRC-KATZ-SHOTBYSHOT |
| 장면 스테이징 패턴 | 대화·대치·추격·발견 장면의 반복 가능한 스테이징 | SRC-KENWORTHY-MASTERSHOTS |
| 세로 9:16 구도 | 상하 축 시선 흐름, 인물 2명 세로 배치, 여백은 위쪽 | 기존 `vertical-916.md` 보강 |

**QA3 연결:** `production-qa/references/qa3-sheet.md`에 사람 확인 항목 2개를 추가한다: (1) 패널을 3단계 명암으로 줄였을 때 주제가 읽히는가(노탄 확인), (2) 컷 연속에서 주목점 위치가 의도대로 이어지는가(DES-73 `eye_trace_cut` 컷만). 기계 지표를 주장하지 않는다.

**storyboard-artist:** 스토리보드 책 3권(Cristiano·Hu·Paez) 기준의 패널 가독성 원칙(동작 화살표, 카메라 이동 표기, 일치 요소 `match_on` 표기)을 `storyboard-artist/references/panel-readability.md`(신설, 짧게)로 둔다.

### 2.2 애니메이션 연기·타이밍 참조 (DES-25/26/27 보강)

DES-25/26/27의 상태(`draft`)와 "도구 없음" 표기는 유지한다. 열린 항목을 채우는 **참조 문서**만 추가한다.

- `performance-director/references/animation-acting.md`(신설)
  - 생각 → 감정 → 행동 순서, 장면은 협상(SRC-HOOKS-ACTING).
  - 12원칙 중 **AI 생성에서 지시 가능한 것만** 선별: 예비동작·후속동작·호(arc)·과장 범위·스테이징·타이밍(홀드)·이차 동작. 중간 그림(인비트윈)·스페이싱처럼 생성 모델이 결정하는 항목은 "지시 대상 아님"으로 명시(SRC-WILLIAMS-SURVIVAL, SRC-STANCHFIELD-DRAWN).
  - 액션 라인·실루엣 가독성은 키 포즈 패널(DES-26 P4 "키 포즈 중심")의 점검 항목으로.
- `film-editor/references/animation-timing.md`(신설)
  - 리미티드 애니 홀드를 초 단위 범위로 표기하는 방법, 임팩트 프레임 사용 조건, 대사 컷 입 모양 단순화(DES-26 P6와 일치). 수치는 전부 `I`(관행)로 표기하고 DES-26 §6 "관행 추정" 상태를 그대로 유지한다.
- DES-25/26/27 §"열린 항목"에 위 참조 링크를 추가한다. 실제 도구(모델 시트 일관성 린트·립싱크 검사)는 이 문서 범위가 아니다.

### 2.3 근거 레지스트리 시각 작법서 등록

DES-72 §2.6과 같은 형식·경계(`access=print_or_library`, "원문 복사 금지. 개념과 위치 메모만. 로컬 사본 재배포 금지", 작법서만으로 `confidence`를 `I`보다 올리지 않음).

| source_id | 책 | `ARCH` 상대 경로 | evidence_use |
|---|---|---|---|
| SRC-KENWORTHY-MASTERSHOTS | Master Shots 1·2 | `콘텐츠_제작/md/마스터 샷 - 크리스토퍼 켄워시.md`, `…마스터 샷 2권…md` | 장면 스테이징 패턴 |
| SRC-MATEU-FRAMEDINK | Framed Ink | `콘티_스토리보드/pdf/프레임드 잉크 - 마르코스 마테우-메스트레.pdf` (md 사본은 508바이트 빈 파일 — 그림 중심 책이라 텍스트 추출 실패. PDF를 직접 열람하거나 재추출 후 인용) | 구도·명암 덩어리·시선 흐름 |
| SRC-PEARLMAN-RHYTHM | Cutting Rhythms | `콘텐츠_제작/md/편집의 리듬 - 카렌 펄먼.md` | 타이밍·페이싱·궤적 리듬 |
| SRC-REISZ-EDITING | The Technique of Film Editing | `콘텐츠_제작/md/영화 편집 기법 - 카렐 라이츠.md` | 전환·편집 원리 |
| SRC-ALTON-PAINTING | Painting with Light | `콘텐츠_제작/md/빛으로 그림 그리기 - 존 앨튼.md` | 명암·조명 구성 |
| SRC-MALKIEWICZ-LIGHTING | Film Lighting | `콘텐츠_제작/md/영화 조명 - 크리스 말키에비츠.md` | 조명 실무 (사본 406바이트 — 내용 없음, 재확보 필요 표시) |
| SRC-LUMET-MAKING | Making Movies | `콘텐츠_제작/md/영화 만들기 - 시드니 루멧.md` | 렌즈 플롯·작품 단위 시각 의도 |
| SRC-WILLIAMS-SURVIVAL | The Animator's Survival Kit | `콘텐츠_제작/md/애니메이터 생존 키트 - 리처드 윌리엄스.md` | 타이밍·연기 원칙 |
| SRC-HOOKS-ACTING | Acting for Animators | DES-72 등록분 재사용 | |
| SRC-STANCHFIELD-DRAWN | Drawn to Life (Disney) | `콘텐츠_제작/md/삶을 그리다 - 디즈니 마스터 클래스 - 돈 한, 월트 스탠치필드.md` | 제스처·포즈·스테이징 |
| SRC-CULHANE-ANIM | Animation from Script to Screen | DES-72 등록분 재사용 | |
| SRC-CRISTIANO-STORYBOARD | Storyboard Design Course / The Storyboard Artist | `콘티_스토리보드/md/스토리보드 디자인 과정 - 주세페 크리스티아노.md`, `…스토리보드 아티스트…md` | 패널 표기 |
| SRC-HU-STORYBOARD | Mastering Storyboard | `콘티_스토리보드/md/스토리보드 마스터하기 - 캐롤라인 후.md` | 패널 가독성 |
| SRC-PAEZ-STORYBOARD | Professional Storyboarding | `콘티_스토리보드/md/프로 스토리보드 - 세르히오 파에스.md` | 실무 표기 |
| SRC-MURCH-CONVERSATIONS | The Conversations | `콘텐츠_제작/md/대화들 - 월터 머치와 편집의 기술 - 마이클 온다치.md` | 편집 판단 보조 |

- 등록 전 각 사본을 열어 본문이 실제로 있는지 확인한다. 2026-12-18 크기 확인: `영화 조명` md 406바이트(PDF도 없음 → "사본 불완전", 인용 금지), `프레임드 잉크` md 508바이트(PDF 42MB 있음), `스토리보드 마스터하기` md 47KB(부분 추출 가능성, 열람 후 판단). 나머지는 200KB 이상 본문 있음.
- 기존 촬영·편집 매트릭스(`shot-grammar-matrix`, `emotion-direction-matrix`)의 `evidence_refs`에 새 ID를 붙이는 일은 DES-72 §2.7과 같은 **검토 목록 → 승인 → 추가만** 절차로 한다(규칙·값 diff 0).

### 2.4 설계 문서 관리 정비

DES-62 §4.18의 상태 생애주기(`draft → review → approved → active`)를 기존 문서에 소급 **표기**한다. 문서 내용은 바꾸지 않는다.

1. **상태 미표기·비표준 13건:** 문서별로 근거를 조사해 상태 줄을 추가한다. 판정 규칙(추측 금지):
   - 구현 커밋과 테스트가 있으면 `active`(승인 기록에 커밋 해시·테스트 경로, 승인자 `legacy(근거 커밋)`로 표기하고 이 소급 기록임을 비고에 명시).
   - 계약만 있고 도구가 없으면 `draft`.
   - 판단 근거가 없으면 상태를 쓰지 않고 `legacy_unrecorded`로 남긴다(목록화).
   - DES-46의 `validated`는 생애주기 어휘가 아니다 → 근거 확인 후 `active` 또는 `review`.
2. **승인 기록 없는 18건(`legacy_unrecorded`):** 같은 규칙으로 기록을 붙이되, 사용자 승인 근거가 없으면 `approved`로 올리지 않는다(도구 규칙: `approved`는 사용자 명시 승인 또는 독립 검토 기록 필요).
3. **링크 표기 오류:** 루트 `SKILL.md` 105행 부근에서 `47-provider-doc-sync-and-model-prompt-compiler.md`를 가리키는 링크의 표기 "DES-50"을 `DES-47`로 정정한다.
4. **번호 규칙 명문화:** 같은 번호의 변종 문서는 `DES-nn-<SUFFIX>` 접미사를 쓴다(현행 DES-42-HOME·43-MULTISHOT)는 규칙을 DES-62 §4.18에 한 줄 추가하고, `design_doc_status_check.py`가 같은 번호·접미사 없는 중복을 `DD0x`로 경고하게 한다(새 코드는 구현 전 등록).
5. **다음 번호 예약:** 진행 중인 설계안이 번호를 미리 잡을 때(예: DES-69 QA-LOGIC 설계안) `STATUS.md` 생성 표에 "예약" 행을 표시해 충돌을 막는다(이번 DES-69 재번호 사례의 재발 방지).

### 2.5 구현 상태 (2026-12-19)

구현됨: §2.1 구도 참조(`composition-craft.md`)·`panel-readability.md`와 QA3 사람 확인 2항목, §2.2 애니메이션 참조 2종과 DES-25/26/27 링크, §2.3 레지스트리 13행(`SRC-MATEU-FRAMEDINK`는 2026-12-19 멀티모달 AI 비전으로 아카이브 이미지 PDF를 직접 열람해 `Ch.2 pp.19–20, pp.24–25, Ch.3 p.36, p.55` 확인 후 `composition-craft.md`에 인용 반영; 아카이브 본문이 없는 `SRC-MALKIEWICZ-LIGHTING`만 `사본 불완전` 유지) 및 시각 매트릭스 근거 검토 목록(`visual_matrix_evidence_review.py` → `docs/research/2026-12-19-visual-matrix-evidence-review.md`, 56행), §2.4 `DD08`·번호 규칙·DES-47 링크 정정·상태 정규화 6건·미선언 7건 상태/승인 기록 확정·기존 `legacy_unrecorded` 23건 소급 승인 기록 보강(보고서 `docs/qa/2026-12-19-design-doc-governance.md`, `design_doc_status_check.py check`: `0 error(s)`, DD01 0건, `legacy_unrecorded=0`).

## 3. 비목표·반목표

- **비목표:** 애니메이션 도구 구현, 구도 자동 판정, 기존 문서 내용 개정.
- **반목표:** 참조 문서가 책 요약집이 되는 것(항목당 4줄), 근거 없는 상태 승격(소급 `approved` 남발).

## 4. 완료 기준

1. 참조 문서 4종(`composition-craft.md`, `panel-readability.md`, `animation-acting.md`, `animation-timing.md`) + 해당 SKILL.md 조건부 로드 문구(애니 경로·보드 단계), QA3 항목 2개.
2. 레지스트리 행 추가(사본 존재 확인 기록 포함), 매트릭스 근거 재부착 검토 목록.
3. 13건 상태 표기·18건 기록 처리 결과표(`docs/qa/2026-12-xx-design-doc-governance.md`), `design_doc_status_check.py check` DD01 0건 또는 남은 건 사유 목록.
4. `SKILL.md` DES-47 링크 정정, 중복 번호 경고 코드·예약 행, `qa/run_gates.py --full`.

## 5. 위험과 완화

| 위험 | 완화 |
|---|---|
| 소급 상태 표기가 사실과 다름 | 커밋·테스트 근거가 있을 때만, 없으면 미표기 유지 |
| 사본 품질(OCR 잡음·빈 파일) | 등록 전 열람, 불완전 사본은 인용 금지 표시 |

## 승인 기록

| 날짜 | 전이 | 승인자 | 근거 | 비고 |
|---|---|---|---|---|
| 2026-12-18 | (신규) → `draft` | agent(pi) | 사용자 요청: 프리프로덕션 보완 추천 3순위(구도·애니메이션 참조, 시각 근거, 문서 관리) 설계 | |
| 2026-12-18 | `draft` → `review` | agent(pi) | 자체 QA: `design_doc_status_check` 0 error, 상대 링크 0 broken, DES-69 QA-LOGIC 설계안과 정합(§13 통합 메모), 구현자 관점 재독(빌더 체크) 반영 | |
| 2026-12-18 | `review` → `approved` | user | 사용자 지시 "응 승인할게 진행해"(DES-70–75 일괄 승인) | 구현은 DES-70 §9 순서로 작업계획서 작성 후 진행 |
| 2026-12-19 | `approved` → `active` | user | 사용자 지시 "남은 작업들을 전부 진행하자"(2026-12-19). 구현 커밋 0263bab·eed3c13 및 `visual_matrix_evidence_review.py`·7건 DD01·23건 `legacy_unrecorded` 소급 정비 완료, `design_doc_status_check.py check` 0 error·DD01 0·`legacy_unrecorded=0`, `qa/test_design_doc_status_check.py`·`tests/test_craft_references.py` 통과 | |
