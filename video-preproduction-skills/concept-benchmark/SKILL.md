---
name: concept-benchmark
description: "Crew skill; production-director assigns at P0, or user asks to research comparable successful videos. Writes brief, benchmark anatomy and borrow ledger (structure only)."
disable-model-invocation: true
---
# concept-benchmark

## 역할

브리프와 시장 관측.

## 입력

사용자 요청·목표 플랫폼·러닝타임·사용 가능한 근거.

## 절차

1. BRF에 목적·대상·포맷·언어·길이·연출 축·고정 제약·권리 범위를 잠근다. 미정과 추론은 구분한다. 사용자가 요청한 경우 `production_tier`(`hybrid_still_i2v` 등)를 함께 기록한다.
2. **벤치마킹 전 BRF/BOR 축 충돌 검사:** [브리프 축·충돌 검사](references/brief-axis-check.md)와 `python3 scripts/concept_check.py --v2`(장르 판정 S0와 같은 병합 분류)로 BRF의 필수 축 누락·미등록 값·호환성 충돌(`error`/`warn`)을 점검한다. `C003`·`C006`·`C100` 같은 override 불가 차단 오류는 `BMK` 조사·`BOR` 잠금 전에 해소하고, 의도적 혼합(`override` 가능 규칙)은 사유와 함께 BRF 고정 제약에 기록한다. 도출된 `direction_rules`(금지 소품 등)는 `BOR`의 변주·고유 조건과 후속 부서 제약으로 넘긴다.
2a. 연출 규칙의 근거(논문·서적·데이터셋)는 `references/evidence-cards/`의 증거 카드로 남긴다(규칙 1개·locator·환산 위험 필수). 출처를 열람해 `read`로 올리기 전의 카드는 인용할 수 없다(`python3 ../../scripts/evidence_card_check.py validate`).
2b. 레퍼런스 영상이 이미 확보돼 있으면 구조 수치(컷 창별 수·첫 컷·오디오 시작·LUFS·색 군집)를 `python3 ../../scripts/corpus/shorts_structure_measure.py <영상...> --out <json>`으로 측정해 BMK 관측에 첨부할 수 있다(읽기 전용, 측정 불가는 `null`, 자막 위치 같은 신뢰 불가 측정은 하지 않는다). 수집은 BMK 범위의 공개 URL·저장소 밖 작업 폴더 원칙을 따른다.
3. [개발·QA1 정본](../docs/design/04-qa1-audience-reaction.md)의 사례 필드로 BMK를 채운다. 게시 경과·채널 규모·단위가 비교되는 사례만 묶고 중앙값에 표본 수를 붙인다. 순위나 약속된 성과를 추정하지 않는다. 출처·수집일을 붙인 관측은 `observed`, 근거 없으면 `unknown`과 최소 확인 행동을 남긴다.
4. BOR에 차용/변주/고유, 원본 근거, 우리 장면에서의 변환 방법을 놓는다. 레퍼런스 대사·인물·공간·고유 사건은 옮기지 않으며, BRF의 고정 제약(`no_speech`, `direction_rules.forbidden_props` 등)과 충돌하는 차용 패턴을 남기지 않는다.

사용자가 레퍼런스 영상/링크를 주면 실제 프레임을 열어 분해한다(최소 1fps, 핵심 구간 촘촘히). `flucto analyze prepare`가 있으면 [flucto 컷·씬 타임라인 분석](references/flucto-shot-analysis.md) 절차로 컷·타임코드·비트를 얻고, 로컬 파일/다운로드 영상은 `python3 ../../scripts/video_contact_sheet.py <영상> --out <새 빈 폴더> --json`(DES-63 §5.1)으로 프레임 번호+PTS 각인 컨택트 시트와 `manifest.json`을 생성해 시각 근거로 삼는다. 글 프롬프트만 있으면 영상 미확인을 명시하고 그 글의 촬영 문법을 차용 원장에 옮긴다. 장소·색만 가져오고 촬영 문법을 버리지 않는다([액션 연출 계약](../docs/design/12-action-direction-contract.md) §2).

**역분석 측정 정본(DES-65):** 레퍼런스 영상의 정량 역분석은 `python3 scripts/reverse_analyze.py analyze <VIDEO> --id <ID> --label corpus|own --out <JSON> [--summary-md <MD>]`로 `reverse-analysis-v1`을 만들고, 시각 시트는 `python3 scripts/video_contact_sheet.py <VIDEO> --out <NEW_EMPTY_DIR> --kind reverse36 --json`(36프레임: 훅 0.5s 간격 10 + 나머지 균등 26, `reverse-sheet-manifest-v1`)로 생성한다. 작성한 L3 리뷰는 [역분석 리뷰 템플릿](references/reverse-review-template.md) 형식을 따르고 `python3 scripts/reverse_analyze.py review-check --analysis-dir <ANALYSIS_DIR> --reviews-dir <REVIEWS_DIR> [--expect corpus=20,own=6]`로 커버리지·태그·전이 규칙 1–12개·§11 기준선을 검증한다. 코퍼스-자사 비교는 `scripts/corpus_compare.py`, 프로파일 격차는 `scripts/quality_gap.py`가 담당한다([DES-65](../docs/design/65-awarded-corpus-frame-reverse-analysis.md), [DES-67](../docs/design/67-directing-quality-benchmark-and-gap-gate.md)).

**Lock vs Localize 리메이크 전이(조건부 로드, DES-98):** 레퍼런스의 동선·카메라 거리·색온도 곡선·실용광 앵커 역할은 고정하고 장소·의상·랜드마크(예: 가로등→남산타워)만 현지화할 때는 [lock-vs-localize-schema.yaml](references/lock-vs-localize-schema.yaml)을 따른다.

**근거 기반 영상 역분석 3계층 분리(DES-63 §5.1):** 레퍼런스 영상을 분석해 `BMK`/`BOR` 또는 역설계 프롬프트를 쓸 때는 ① 상단에 **커버리지 헤더**(전체 길이 / 실제 열람 프레임 수 / 미확인 구간 / 오디오 청취 여부)를 남기고 ② 모든 항목에 **`[OBS]`**(열람 프레임 `#NNNN @ MM:SS.ss`·청취 오디오 사실) / **`[INF]`**(화면 구도·그림자에서 유추한 화각·조명 추정) / **`[CRE]`**(우리 작품용 창작 보완)을 구분 표기한다. 미청취 오디오·판독 불가 텍스트는 `unknown`으로 남기며 추측을 사실처럼 적지 않는다.

룩 선택이 미정이고 내용 차이가 비교를 방해하면, 가능한 동일한 짧은 내용·구도·길이·화면비의 기존 승인 샘플로 비교한다. 통제하지 못한 차이는 BRF/BMK/BOR의 해당 판단에 비교 한계로 남기고, 스타일 선호를 조회수·제작 품질·모델 성능의 우열로 바꾸지 않는다. 이미 확정된 스타일은 재선택하지 않는다. 샘플이 없으면 한계와 필요한 입력을 반환하고, 새 생성은 감독/오케스트레이터에게 기존 단계·승인 범위로 요청한다. 직접 생성·결제·전송하거나 모든 작품에 비교 샘플 생성을 요구하지 않는다.

## 산출물

양식: [BRF](assets/BRF-template.md) · [BMK](assets/BMK-template.md) · [BOR](assets/BOR-template.md).

BRF·BMK·BOR. [부서와 산출물 정본](../docs/design/02-crew-roster.md)와 [인덱스 정본](../docs/design/03-artifact-index.md)의 ID를 사용한다.

## 다른 부서와의 경계

판단은 QA1, 이야기 표현은 작가가 소유한다.

## 자체 점검

`concept_check.py` 차단 오류(`blocking`) 미해결 0건(오버라이드 시 BRF 고정 제약에 사유 기록)과 `direction_rules`의 `BOR` 반영을 확인한다. BMK 없는 날에도 지표를 만들어내지 않는다. 비트 클러스터별 고유 요소를 확인한다.

### 실행 안전

해당 부서의 스타일·단계별 참조·원본 대응·오디오 증거를 반환한다. [실행 안전 계약](../docs/design/13-execution-safety-contract.md)의 해당 게이트를 적용한다.

## 납품

[납품 패킷](../production-director/assets/DLV-template.yaml)으로 입력 핀, 산출물, 점검, 미확인 사항을 감독에게 반환한다. 원장을 직접 쓰지 않는다. 공용 도구: 장르 카드 승격 파일럿 상태기 `../scripts/genre_pilot.py`.

**톤 레퍼런스(DES-62):** BRF에 선택 섹션 `## tone_refs`(2~3개, 각 `role`·`axes_taken`·`axes_rejected`·`borrow_limit`)를 두면 `python3 scripts/tone_refs_check.py check --brf <BRF.md> [--bmk-dir <dir>]`가 `TN01`(개수), `TN02`(축·한계 선언), `TN03`(BMK 출처의 URL·게시일·수집일·비교 조건 — 없으면 `observed`가 아니라 `unknown`으로만 기록), `TN04`(조합이 `concept_check` 규칙에 걸림)를 낸다. `bor-draft`는 역할별 표 초안만 출력하고 확정은 작성자가 한다. 레퍼런스 영상의 실제 구조는 `attach --bmk <BMK.md> --measure <measure.json>`이 BMK에 `## 구조 수치`로 붙인다(측정기 `scripts/corpus/shorts_structure_measure.py`, 원본 영상은 저장소 밖 `~/Documents/research/`, 수집은 `scripts/corpus/collect_youtube_shorts.py`에서 다운로드에 `--approved` 필요, 오검출·관측≠규칙 한계 명시).

코퍼스 집계는 `python3 scripts/corpus/aggregate_structure.py --measures … --labels … --manifest …`가 `non_drama`를 제외한 뒤 측정된 길이 구간(15–25/25–45/45–60)별 분위수·점유율을 낸다(n<30 구간은 `thin`). 결과는 기술 통계이며 품질 기준이 아니다(`docs/research/2026-12-14-dramatic-shorts-corpus.md`).

자동 캡션 발화 시점은 `scripts/corpus/caption_timing.py`가 단어 시작 시각으로만 계산한다(끝 시각이 없어 대사 끝→컷 `lead`·실제 무음은 알 수 없음).
