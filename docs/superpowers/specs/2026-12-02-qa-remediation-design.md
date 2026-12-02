# QA 보완 설계 — 2026-12-02

- 기준: `main` `429269f` 전체 QA 결과(프리 575 / 프로 202 / 포스트 538 / 루트 33 통과)
- 상태: **초안 — 사용자 승인 대기** (승인 전에는 코드·문서 수정 금지)
- 범위: QA에서 확인한 결함 10건 중 9건. 10번(포스트 테스트 38분)은 범위 밖이며 기록만 남긴다.

## 1. 의도

QA에서 "테스트는 통과하지만 실제 요청에서 틀린 결과가 나오는" 지점과 "SKILL.md가 말하는 안전장치가 우회되는" 지점이 나왔다. 고치는 목적은 세 가지다.

1. 사용자 요청이 올바른 경로·화면비·납품 설정으로 판정된다.
2. 단계 브릿지의 게이트가 실제로 지켜진다.
3. 문서·증거·배지가 현재 상태를 가리킨다.

## 2. 목표 / 비목표 / 안티골

**목표**
- G1 `웹툰 쇼츠`, `숏폼`, 드라마·시네마틱 쇼츠 요청이 의도한 화면비와 납품 정보를 낳는다.
- G2 `stage_bridge`가 지정 단계와 감지 단계의 간극을 항상 알린다.
- G3 포스트 수락 증거가 `ok=true`로 돌아온다.
- G4 깨진 Markdown 링크 0건, SKILL.md 외부 경로가 실제 파일을 가리킨다.
- G5 결함마다 회귀 테스트가 하나 이상 생긴다(고치기 전 실패를 확인).

**비목표**
- `aspect` 필드의 이름·의미 변경, 기존 프로젝트·테스트 수정
- 새 장르·플랫폼 추가, 라우팅 표(R-*) 변경
- 포스트 테스트 38분 단축
- 루트 `scripts/` 전체의 basedpyright strict 통과

**안티골**
- 새 필드 때문에 기존 프로젝트 헤더가 `IX07`로 실패하게 만드는 것
- 경고를 차단으로 바꿔 정상 재개 작업이 멈추는 것
- 삭제된 과거 QA 기록(약 6만 줄)을 되살리는 것

## 3. 제약

- 헤더의 `aspect`는 현재 **생성·촬영 화면비**다(`index_lint` 필수 필드, `prompt_lint` 모델 비율 검사, `build_animatic`·`build_hybrid_clips` 렌더 크기). 의미를 바꾸지 않는다.
- 포스트 세로 프리셋(`shorts_vertical` 등)은 이미 `scale + pad`(크롭 없음)이며, 재구도는 picture 단계 승인 사항이다.
- 안전한 병합 절차(`docs/superpowers/plans/2026-12-02-safe-merge.md`)를 따른다: 격리 worktree에서 작업하고 게이트를 통과한 뒤 병합한다.
- `check_acceptance`는 추적 파일을 다시 쓰므로 의도한 재기록 때만 실행한다.

## 4. 접근 방식

### 4.1 화면비 표현 — **A 채택**

| 안 | 내용 | 득실 |
|---|---|---|
| **A (채택)** | `aspect`는 생성 화면비로 유지, `delivery_aspect`·`vertical_mode` 선택 필드 추가 | 기존 호환 유지, 변경 범위 작음. 필드가 3개로 늘어난다 |
| B | `aspect`를 `source_aspect`로 개명 | 의미가 가장 명확하나 lint·빌드·프로덕션 모델·기존 프로젝트 전부 수정 |
| C | `O-VERTICAL-LETTERBOX` 태그만 추가 | 가장 싸지만 하류가 문자열을 해석해야 하고 형식 검사 불가 |

### 4.2 단계 우회 — **경고 채택**

차단(`--force` 필요)은 산출물 감지가 파일 배치 추정이라 정상 재개를 오탐으로 막을 수 있어 택하지 않는다.

### 4.3 깨진 링크 — **텍스트 전환 채택**

복원은 정리 의도에 어긋나고 분량이 크다. 2026-12-01 QA에서 같은 방식을 쓴 선례가 있다.

## 5. 설계

### D1. 웹툰 쇼츠 별칭 가림 (결함 2)

- 원인: `find_hits`가 긴 별칭부터 한글 문자열을 마스킹한다. 형식 별칭 `웹툰 쇼츠`가 `쇼츠` 위치를 차지해 플랫폼 별칭 `쇼츠`가 잡히지 않는다.
- 변경: 별칭 하나가 **여러 축을 동시에 채우도록** 허용한다. `genre-aliases.yaml`의 `implies`에 `format=webtoon_video` → `platform=youtube_shorts`(근거 `웹툰 쇼츠`)를 두는 방식을 우선 검토하고, `implies`로 표현하기 어려우면 마스킹을 축 단위로 분리한다. 구현자가 둘 중 변경이 작은 쪽을 택한다.
- 결과: `웹툰 쇼츠` → `R-WEBTOON-SHORTS`, `platform=youtube_shorts`, `aspect=r9_16`.
- 테스트(먼저 실패 확인): `"회귀물 웹툰 쇼츠"`, `"웹툰 쇼츠"` → aspect `r9_16`. 기존 `"웹툰 쇼츠 9:16"` 유지.

### D2. `숏폼` 별칭과 레터박스 세로 납품 (결함 4 + 사용자 결정)

**기본 정책 (사용자 결정):** 드라마·영화·시네마틱 요청에 쇼츠/숏폼이 붙으면 16:9로 생성하고 9:16 캔버스에 레터박스로 납품한다. 세로가 명시되면 9:16 네이티브.

신규 선택 필드 (프로젝트 헤더·`gpr`):

| 필드 | 값 | 의미 |
|---|---|---|
| `aspect` | 기존 `r16_9`·`r9_16` | 생성·촬영 화면비 (변경 없음) |
| `delivery_aspect` | `r9_16` · `r16_9` · 생략 | 납품 캔버스. 생략 시 `aspect`와 같다 |
| `vertical_mode` | `native_9x16` · `letterbox_16x9` · `dual` · 생략 | 세로 납품 방식 |

판정 규칙 (`genre_profile.py`):

| 요청 단서 | `aspect` | `delivery_aspect` | `vertical_mode` | 가정 안내 |
|---|---|---|---|---|
| `9:16`·`세로` 명시 | `r9_16` | `r9_16` | `native_9x16` | 없음 |
| 라이브/시네마틱/드라마 + `쇼츠`·`숏폼`·`릴스`·`틱톡` (세로 명시 없음) | `r16_9` | `r9_16` | `letterbox_16x9` | "16:9로 생성하고 9:16 캔버스에 레터박스로 납품합니다(세로 네이티브가 필요하면 말씀해 주세요)" |
| `웹툰 쇼츠`·`모션코믹`·애니매틱 쇼츠 등 패널 조립형 | `r9_16` | `r9_16` | `native_9x16` | 없음 |
| `롱폼`+`쇼츠` 동시 | `r16_9` | `r16_9`+`r9_16` | `dual` | 기존 `O-FUNNEL-PAIR`와 연결 |
| 그 밖(세로 단서 없음) | `r16_9` | 생략 | 생략 | 없음 |

- `숏폼`은 `platform=none`을 유지하되 `delivery_aspect=r9_16` 단서로만 쓴다. 플랫폼을 `youtube_shorts`로 단정하지 않는다(틱톡·릴스일 수 있음).
- 호환: 세 필드 모두 선택이다. `index_lint`의 `IX07` 필수 목록은 `aspect`만 유지한다. 값이 있으면 허용 집합으로만 검증한다(신규 코드 `IX15` — 구현 중 `IX13`이 이미 join 계약 코드라 변경, 2026-12-02).

하류 연결:
- 프리: `thumbnail` 규격 분기·쇼츠 길이 상한(3분)은 `delivery_aspect`를 본다. 생성 컷 설계는 `aspect`를 본다.
- 인계: `references/phase-contract.md`에 `delivery_aspect`·`vertical_mode`를 인계 항목으로 추가한다.
- 포스트: `letterbox_16x9`이면 `shorts_vertical` 프로파일 + caption-direction의 `source_aspect=16:9` 리퍼포즈 경로(상단 훅 바, 하단 62px+ 자막 영역)를 기본 선택한다. 크롭은 하지 않는다. `native_9x16`이면 자막 `source_aspect=9:16`.
- 알려진 트레이드오프: 레터박스는 그림이 캔버스의 약 32%(1080×608)만 차지한다. DES-31의 CU/MCU ≥35% 기준을 유지하고, 훅·자막을 위아래 여백에 배치해 보완한다.

테스트(먼저 실패 확인): 표의 각 행을 `genre_profile` 파라미터 테스트로 추가. `"로판 숏폼"`, `"숏폼 드라마"`, `"1분 숏폼"`, `"회귀물 쇼츠"` 포함. `index_lint` 신규 필드 허용·거부 각 1건. 필드가 없는 기존 프로젝트가 통과함을 확인.

### D3. `stage_bridge` 우회 경고 (결함 1)

- 원인: `goal`과 비교하는 값이 감지 단계가 아니라 지정 단계(`resolved_stage`)이며, 경고 문구는 이를 `detected_stage`로 표기한다.
- 변경:
  1. 경고 비교는 항상 `inspection["detected_stage"]`로 한다.
  2. 지정 단계가 감지 단계보다 앞서 있으면 `bridge_warnings`에 구조화 경고를 추가한다. 형식: `stage_gap: requested=P7 detected=P0 missing=[...]` (`missing`은 감지 로직이 이미 가진 산출물 플래그에서 계산).
  3. 종료 코드는 0 유지(경고 채택). `--json`에는 `stage_gap` 배열을 추가한다.
  4. 감지가 불가능한 경우(프로젝트 미지정, `S0`)는 경고하지 않는다.
- 테스트(먼저 실패 확인): 빈 프로젝트에 `--stage P7 --goal post`, `--stage QAF`, `--stage GEN --goal pro`가 `stage_gap`을 내고 종료 코드 0. 감지 단계와 같거나 뒤처진 지정은 경고 없음. 기존 `qa/test_stage_bridge.py` 전부 통과.

### D4. 포스트 수락 증거 재기록 (결함 3)

- 코드 변경 후 마지막에 한 번 `check_acceptance`를 의도적으로 실행해 스냅숏을 갱신하고 `ok=true`, 52/52를 확인한다.
- 프로덕션 증거 파일 2개(`acceptance-junit.xml`, `acceptance-pytest.txt`)는 타임스탬프만 바뀌므로 **되돌린다**(기록 대상 아님).
- 이 단계는 D1~D3 수정이 끝난 뒤 실행한다. 순서가 바뀌면 다시 stale이 된다.

### D5. 문서·경로 정정 (결함 5, 6, 8)

- `SKILL.md`: 신앙 플레이북 경로를 `~/Documents/Projects/Products/04_Skills/Skills-and-Automation/SNS/01_youtube/skills/faith-story-shorts-playbook/SKILL.md`로 정정.
- `references/code-motion-pipeline.md`, `references/youtube-thumbnail-spec.md`: DES-29·30 상대 링크 앞에 `../` 추가.
- `README.md`: 포스트 배지·검증 표를 538로 갱신하고 기준 날짜를 명시. 이번에 재측정하지 않은 항목은 "재검증 안 함"으로 구분(기존 표기 방식 유지).
- `SKILL.md` 라우팅 표에 D2의 `delivery_aspect`·`vertical_mode` 한 줄을 추가한다.

### D6. 깨진 링크 77건 정리 (결함 7)

- 대상: `WO-15-closeout.md`(61건), `local-discovery-01.md`(8건), `WO-13`·`QUEUE.md`·`WO-04`·`declan-skill-integration-design.md`·`scratch-followup.md` 잔여.
- 처리: 링크 문법을 제거하고 경로 글자 + `(삭제됨 — dced116에서 정리)`로 표기. 파일은 되살리지 않는다.
- 검증: 스크립트로 추적 Markdown 전체의 링크를 검사해 깨짐 0건을 확인한다(이번 QA의 검사 스크립트를 `qa/check_md_links.py`로 승격해 재사용 가능하게 한다. 이후 QA에서 같은 방식으로 재발 확인).

### D7. 소규모 정리 (결함 9)

- `motion_kit/forced_captions.py:171`, `rhythm_linter.py:131`, `sfx_engine.py:208`, `thumb_benchmark.py:389`의 `__doc__.splitlines()`를 `(__doc__ or "")`로 가드.
- 루트 `scripts/` strict 오류 전체는 비목표. 위 4건만 고친다.

## 6. 작업 순서와 게이트

1. 격리 worktree 생성(`--detach`, 메인 ref 보호 — 안전 병합 문서 교훈).
2. D1, D2, D3: 각각 **실패 테스트 → 수정 → 통과**.
3. D5, D6, D7.
4. 전체 게이트: 프리·프로 pytest, 루트 `qa/`+`tests/`, routing-contract, `check_skills`·`check_package`, basedpyright(포스트·프로).
5. D4(포스트 pytest 포함 전체 재실행 후 acceptance 재기록).
6. 링크 검사 0건 확인 후 병합.
7. 결과를 `qa/full-qa-2026-12-02.md`에 기록.

완료 판정: G1~G5 충족 + 위 게이트 전부 통과. 포스트 pytest는 약 38분이므로 백그라운드 로그로 실행한다.

## 7. 구현자에게 맡기는 것

- D1에서 `implies` 방식과 마스킹 분리 중 어느 쪽을 쓸지(변경이 작은 쪽).
- D3의 `missing` 산출물 목록 표현.
- D2 가정 안내 문구의 정확한 한국어 표현(의미는 유지).

## 8. 미결정 · 위험

- `숏폼`을 플랫폼 단서로 단정하지 않기로 한 것은 내 판단이다. 이견이 있으면 알려 달라.
- 하류(썸네일·자막)가 `delivery_aspect`를 어디까지 읽게 할지는 구현 중 실제 호출 지점을 확인해 범위를 확정한다. 호출 지점이 예상보다 많으면 D2를 "필드와 판정, 인계 계약까지"로 줄이고 하류 연결은 후속 작업으로 분리한다.
