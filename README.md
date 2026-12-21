<div align="center">

# 🎬 Video Skills

### 아이디어에서 제작 소스, 검증된 마스터까지

**프리프로덕션 · 프로덕션 · 포스트프로덕션을 단계별 계약으로 연결하는 영상 제작 스킬 모음**

[![Python](https://img.shields.io/badge/Python-3.14%2B-3776AB?logo=python&logoColor=white)](video-postproduction-skills/pyproject.toml)
[![Stages](https://img.shields.io/badge/Pipeline-3_Stages-0F766E)](#-제작-파이프라인)
[![Version](https://img.shields.io/badge/Version-0.4.0-4B5563)](#-패키지-구성)
[![Post checks](https://img.shields.io/badge/Post-622_Tests_Passed-22863A)](video-postproduction-skills/qa/implementation/current-test-results.xml)
[![Post review](https://img.shields.io/badge/Post_Review-Approved-22863A)](video-postproduction-skills/docs/reviews/postproduction-implementation-final-review-03.md)

[🚀 시작하기](#-시작하기) · [🧩 패키지](#-패키지-구성) · [✅ 검증](#-검증과-지원-범위) · [📚 문서](#-문서-지도)

</div>

---

## ✨ 무엇을 위한 저장소인가요?

영상 제작을 하나의 긴 프롬프트가 아니라 **역할·산출물·승인·검수·인계가 구분된 작업**으로 다룹니다.

- 📝 **기획을 제작 가능한 입력으로** — 시놉시스, 캐릭터·에셋, 콘티, 스토리보드, 영상 프롬프트.
- 🎥 **생성과 채택을 분리** — 참조 의존성, 실제 결과 관측, 테이크 검수, 재개 가능한 작업 이력.
- 🎞️ **후반작업은 실제 도구로** — FilmCraft·EffectCraft·SoundCraft의 서로 다른 CLI를 사용한 편집·합성·믹싱.
- 🔎 **증거가 있어야 완료** — 소스 핀, 범위·시간 계약, 현재 QA, 필수 납품물과 체크섬.
- 🛡️ **자동화에도 승인 경계** — 설치·비용·전송·권리·최종본 채택은 별도 조건으로 확인.

## 🔄 제작 파이프라인

```mermaid
flowchart LR
    A[💡 아이디어·브리프] --> B[📝 프리프로덕션]
    B --> C[📋 승인된 설계·에셋·보드·프롬프트]
    C --> D[🎥 프로덕션]
    D --> E[📦 검증된 소스·Handoff]
    E -->|실제 수령·입력 검증| F[🎞️ 포스트프로덕션]
    F --> G[🔎 현재 마스터 QA]
    G --> H[🎬 로컬 납품 번들]
```

> [!IMPORTANT]
> 공용 오케스트레이터는 요청한 범위에 따라 프리·프로·포스트의 현재 진입점으로 연결합니다. **연결된 지침과 실제 작품 납품 완료는 다릅니다.** 단계마다 실제 입력·승인·수령·도구·QA를 검증하며, 소스 준비나 러프 연결본을 최종 납품으로 표시하지 않습니다.

## 🧩 패키지 구성

| 단계 | 주요 역할 | 진입점 | 범위 |
| :--- | :--- | :--- | :--- |
| 📝 **Preproduction** | 감독 + 개발·에셋·콘티·프롬프트·운영 부서 | [프리프로덕션 README](video-preproduction-skills/README.md) · [감독](video-preproduction-skills/production-director/SKILL.md) | 설계·스토리보드·제작 입력(+ 보드 PDF/분할·한국어 후편집·애니매틱/리듬·2D 투영·브리프 축 검사·감정-부서 연출 매칭·음악 스코어·자동 previs 판정/호스트 중립 V2V 프리비즈) |
| 🎥 **Production** | 총괄·배치·참조/연속성·QA·인계, 5개 역할 | [프로덕션 README](video-production-skills/README.md) · [총괄](video-production-skills/production-supervisor/SKILL.md) | 소스 생성 작업의 계약·관측·채택·Handoff (`still-only` 분기 시 생략). previs 컷은 정식 `PV-<cut>` production 클립으로 인계 |
| 🎞️ **Postproduction** | 총괄·편집·모션·컬러·음향·자막·피니싱·QA, 8개 역할 | [포스트프로덕션 README](video-postproduction-skills/README.md) · [총괄](video-postproduction-skills/postproduction-supervisor/SKILL.md) | 실제 native 후반작업·`still-only` 스틸 로컬 MP4 조립·현재 QA·로컬 납품 |

세 패키지의 현재 동기화 버전은 **0.4.0**입니다. 패키지별 정본은 각 `manifest.json`이며, production·postproduction은 `pyproject.toml`도 같은 값을 유지합니다.

공용 에이전트 진입점은 **[SKILL.md](SKILL.md)** 입니다. 기존 부서 지침과 자동 호출 금지 설정을 임의로 바꾸지 않습니다. 영상 생성 모델 없이 승인 스틸+오디오로 로컬 MP4를 조립하는 요청은 `video-production`을 건너뛰고 [스틸 조립 계약](video-postproduction-skills/references/still-only-assembly.md)(선택형 `webtoon-shorts` 프로필 경계 포함)으로 연결됩니다.

## 🚀 시작하기

### 1. 저장소 받기

```bash
git clone https://github.com/DeclanJeon/video-skills.git
cd video-skills
```

### 2. 필요한 단계의 운영 문서 읽기

- **기획·콘티·프롬프트** → [프리프로덕션 문서](video-preproduction-skills/README.md)
- **프로덕션 작업 관리** → [프로덕션 운영](video-production-skills/docs/operations.md)
- **편집·합성·믹싱·납품** → [포스트 진입점](video-postproduction-skills/SKILL.md) · [연결·수령 계약](references/postproduction-slot.md) · [포스트프로덕션 운영](video-postproduction-skills/docs/operations.md)

### 3. 기존 환경에서 로컬 CLI 확인

아래는 **이미 필요한 Python 의존성이 준비된 환경**에서 실행하는 도움말·구조 검사입니다. 의존성을 설치하거나 미디어 작업을 자동 실행하지 않습니다.

```bash
# Production: Python 3.12 이상
(cd video-production-skills && python3 scripts/production.py --help)
(cd video-production-skills && python3 scripts/check_package.py --json)

# Postproduction: Python 3.14 이상
(cd video-postproduction-skills && python3 scripts/postproduction.py --help)
(cd video-postproduction-skills && python3 scripts/check_package.py --json)
```

### 4. 선택형 카드 판단 분류기(로컬 키)

모호한 영상 요청의 카드 추천은 기본적으로 오프라인 규칙 fallback입니다. 사용자가 제공자 키를 설정한 경우에만 호스트 래퍼가 **OpenRouter Jev → Gemini Decision 2 → 규칙 fallback** 순으로 판단합니다. Gemini 키는 저장소에 두지 않고 `GEMINI_API_KEY` 또는 `~/.config/video-skills/gemini-api-key`(권한 `600`)에 둡니다. OpenRouter는 `OPENROUTER_API_KEY`를 사용합니다.

```bash
python3 scripts/suggest_with_decisions.py "영상 만들어줘" --json
python3 scripts/decision_classify.py --payload-file payload.json
```

제공자가 없거나 402·429·네트워크 오류로 실패해도 제작 흐름은 멈추지 않고 규칙 fallback 카드를 유지합니다. 제공자가 설정된 경우 요청 원문이 해당 외부 API로 전송됩니다.

> [!NOTE]
> Git clone은 에이전트의 전역 스킬 등록, Craft 설치, 공급자 계정 연결 또는 유료 실행 승인이 아닙니다. 실제 native 시험에는 지원되는 기존 CLI·FFmpeg·격리 도구·폰트 등 운영 문서의 환경이 필요합니다. 다른 컴퓨터에서 동일 결과를 보장하지 않습니다.

## ✅ 검증과 지원 범위

전체 게이트는 한 명령으로 실행합니다: `python3 qa/run_gates.py --quick`(약 6분) 또는 `--full`(포스트 pytest를 4개 프로세스로 나눠 실행, 약 15분). 게이트 목록과 테스트 폴더 포함 검사는 `qa/gates.toml`, `qa/test_gate_coverage.py`입니다.

포스트프로덕션과 연결된 저장소 게이트의 **기록된 최종 로컬 검증**은 다음과 같습니다. 배지는 실시간 GitHub Actions 결과가 아닙니다.

| 확인 항목 | 기록된 결과 | 기준 |
| :--- | :--- | :--- |
| 🧪 프리프로덕션 pytest | **1462 passed**, 23 subtests passed | 2026-12-16 quick gate |
| 🧪 프로덕션 pytest | **259 passed**, 1 skipped | 2026-12-15 직접 측정 |
| 🧪 포스트프로덕션 pytest | **622 passed**, 실패·오류·건너뜀 0 | 2026-12-15 4-shard 재실행·acceptance JUnit 갱신(0.3.0) |
| 🧪 caption-direction pytest | **293 passed** | 2026-12-15 full gate |
| 🧪 루트 pytest | **880 passed** | 2026-12-16 quick gate |
| 🧷 타입 검사 | production·postproduction basedpyright 각각 **0 errors, 0 warnings, 0 notes** | 2026-12-14 quick gate |
| 🧩 패키지 구조 | production·postproduction `check_package` OK, preproduction `check-skills` OK | 2026-12-14 quick gate |
| 🗂️ 수락 사례 추적 | 52개 ID → 실제 실행된 PASS 사례 **334개**, `post-acceptance` OK | 2026-12-14 재기록 |
| 🔗 문서·레지스트리 | Markdown broken links 0, source registry errors 0, prompt cards 630문장 실패 0 | 2026-12-14 quick gate |
| 🔒 보호 입력 | 기존 216개 파일 해시 유지 | [review03](video-postproduction-skills/docs/reviews/postproduction-implementation-final-review-03.md) 기록, 이후 재검증 안 함 |
| 👁️ 독립 검수 | **APPROVED**, 미해결 Critical / Important / Minor 0 | review03 기록, 이후 변경분은 독립 검수 대상 아님 |

근거: [2026-12-06 QA 기록](qa/full-qa-2026-12-06.md) · [2026-12-02 QA 기록](qa/full-qa-2026-12-02.md) · [review02 전체 테스트 기록(이전 체크포인트)](video-postproduction-skills/qa/implementation/review02-full-checkpoint.txt) · [독립 검수](video-postproduction-skills/docs/reviews/postproduction-implementation-final-review-03.md) · [완료 기록](video-postproduction-skills/docs/reviews/implementation-closeout-03.md)

> [!WARNING]
> 위 결과는 **로컬 기술 구현과 synthetic fixture 범위**입니다. 실제 인간의 전구간 시청·청취, 법적 권리나 동의 발급자 진위, 신규 벤더 설치, 모든 OS·코덱·폰트·플러그인 호환성, 임의 9:16 변환·MOGRT 재현·색보정을 인증하지 않습니다. 공급자 생성·업로드·게시 역시 별도 승인과 실제 실행 검증이 필요합니다. Ruff lint 통과는 주장하지 않습니다.
>
> 저장소 내부 게이트와 분리되는 외부 검증 백로그는 실제 유료 TTS·보이스 클론, `AP-VID` 영상 생성과 크레딧 소모, 실제 작품 전구간 사람 시청·청취, gemflow/Gemini/Lyria 산출물의 상업 이용 조건 확인, 각 영상 생성 모델의 native audio/voice reference/cap 실측, 플랫폼 업로드·게시·수익화 정책 확인입니다.

## 🛡️ 안전한 실행 원칙

1. **점검 → 재사용 → 질문 → 동의 → 설치**: 목표 승인이나 무료·프로젝트 로컬이라는 이유로 새 프로그램을 설치하지 않습니다.
2. **Unknown은 재실행 신호가 아닙니다**: 실제 작업·프로세스·산출물을 대조한 뒤 복구합니다.
3. **현재성을 다시 확인합니다**: 과거 QA가 바뀐 소스·새 인코딩·다른 분기에 자동 승계되지 않습니다.
4. **원본과 다른 작업자를 보존합니다**: 소유하지 않은 파일·프로세스·잠금을 삭제하거나 강제로 가져오지 않습니다.
5. **단계를 섞지 않습니다**: 계획·예약·렌더·관측·기술 검수·최종 납품은 서로 다른 상태입니다.

## 📚 문서 지도

| 문서 | 내용 |
| :--- | :--- |
| [공용 진입점](SKILL.md) | 요청 접수·부서 배정·완료 계약 |
| [단계·인계 계약](references/phase-contract.md) | 프리/프로/포스트의 경계와 필수 전달 항목 |
| [포스트 연결 계약](references/postproduction-slot.md) | 현재 entry·G5·IntakeRequest·실행·QA·로컬 납품 |
| [스틸 조립 계약](video-postproduction-skills/references/still-only-assembly.md) | `still-only` 스틸+오디오 로컬 MP4 조립 및 `webtoon-shorts` 경계 |
| [T11 통합 검증 요약](qa/t11-integration-summary.md) | `contents-production-skills` 1~3차 이식 기준·파일·테스트 근거 |
| [오케스트레이터 설계](docs/design.md) | 공용 계층의 설계와 책임 |
| [생성 결과물 제약(DES-28)](video-preproduction-skills/docs/design/28-generation-output-constraints.md) | 리얼리즘 결함 코드·시트 REF 락·세로 9:16 |
| [프로덕션 입력 예제](video-production-skills/examples/README.md) | 로컬 계약 예제·미승인 입력 구분 |
| [포스트 입력 예제](video-postproduction-skills/examples/README.md) | 편집·프로파일·설치 권한 예제 |
| [포스트 수락 사례](video-postproduction-skills/docs/acceptance-map.json) | 실제 테스트 연결과 행별 미검증 범위 |
| [공개 저장소 범위](docs/publication-scope.md) | 게시 제외 항목·기존 내부 Git 이력 보존 |
| [미디어 소스 레지스트리](media-source-registry.csv) | 외부 미디어 자료처 정본(108곳·약관 확인 상태 포함). 개별 에셋 라이선스는 별도 확인 |

## 📌 공개 범위와 권리

이 저장소는 소스·스킬 문서·스키마·테스트와 선별된 검증 기록을 공개합니다. 비밀정보, 로컬 캐시·작업 추적 폴더, 외부 절대경로 심볼릭 링크, 원문 레퍼런스 자료와 비공개 작업 아카이브는 포함하지 않습니다.

**배포 라이선스는 아직 지정하지 않았습니다.** 공개 저장소라는 이유만으로 외부 자료·폰트·템플릿·벤더 프로그램의 사용·재배포 권한이 부여되는 것은 아닙니다.

---

<div align="center">

🎬 **Design deliberately. Produce with evidence. Finish with verification.**

</div>
