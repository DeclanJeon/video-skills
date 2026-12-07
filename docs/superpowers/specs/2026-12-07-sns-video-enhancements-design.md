# SNS 레퍼런스 기반 video-skills 보강 설계 스펙

- 작성일: 2026-12-07
- 상태: `active-progress` — 진행 중 갱신되는 작동 설계
- 작업지시서: [2026-12-07-sns-video-enhancements.md](../plans/2026-12-07-sns-video-enhancements.md)
- 진행률 정본: `qa/sns-enhancements-progress.json`
- 진행률 보고 명령: `python3 qa/completion_report.py --file qa/sns-enhancements-progress.json --format text`

## 1. 목적과 범위 판정

목적은 2026-12-07에 수집한 X·Threads·YouTube·Instagram 레퍼런스에서 확인한 실제 격차를 video-skills에 반영하되, 유행 툴 이름을 복사하는 대신 **증거 → 장르/경로 → 분석 proposal → 사람 승인 → 렌더/QA → 원장**으로 이어지는 계약을 추가하는 것이다.

이 스펙의 100%는 모든 외부 모델·백엔드·플랫폼 실측이 끝났다는 뜻이 아니다. 저장소 내부에서 닫을 수 있는 계약, 데이터, 라우팅, proposal 알고리즘, 검증기, 회귀 테스트가 완료되는 것을 뜻한다. 외부 백엔드 설치·유료 생성·사람 시청/청취·실제 플랫폼 성과 측정은 `external_validation`으로 명시하고 완료로 위장하지 않는다.

## 2. 배경과 현재 상태

현재 저장소는 이미 다음을 갖추고 있다.

- evidence-card registry: `references/evidence-cards/` + `scripts/evidence_cards.py`
- 4층 composable genre cards: `video-preproduction-skills/genre-cards/`, GDK query/validation
- thumbnail cards: `video-preproduction-skills/thumbnail-cards/` 5종
- route registry와 `R-BRANDED-SHORTS-EDIT`, `R-CAPTION-ONLY`, `R-CODE-MOTION`
- postproduction finishing primitives: loudness, dialogue cleanup, minterpolate, trim proposals, quality evidence
- motion-infographic taxonomy 60종 중 41종 implemented, 19종 planned
- VoxCPM2 로컬 TTS 방향, RAEA/OpenMontage/HyperFrames/ReelCue 계열 원칙의 상당 부분

남은 격차는 다음이다.

1. SNS에서 확인한 고성과 포맷이 evidence-card와 genre/thumbnail 카드로 승격되지 않았다.
2. 기존 롱폼/팟캐스트/강의를 여러 쇼츠 후보로 나누는 명시적 batch route가 없다.
3. 침묵 구간은 사람 승인 없이 감지·삭제하지 않는다는 원칙은 있으나, **제안(proposal) 생성 알고리즘**이 없다.
4. 과학 why-question, 개인 인생 반사실 시뮬레이션, 동물 구조/재회형 포맷은 기존 taxonomy의 인접 값만 있고 전용 카드가 없다.
5. 카메라 무빙 프롬프트는 모델별 표현·의도·실패모드가 통합되지 않았다.
6. 더빙/로컬라이제이션은 TTS 엔진과 분리된 실행 route가 없다.
7. handwriting/draw-on primitive가 없고 planned motion-kit backlog의 처리 상태가 불명확하다.
8. 원격/비동기 실행은 필요하지만 이번 배치에서는 계약만 고정하고 실제 원격 실행 어댑터는 외부 검증 항목으로 남긴다.

## 3. 설계 원칙

1. **Tool-first가 아니라 contract-first.** Mimvox, WhisperX, DeepFilterNet, RIFE, auto-editor 같은 이름은 optional backend 후보일 뿐 canonical dependency가 아니다.
2. **자동 삭제가 아니라 proposal.** 침묵·하이라이트·클립 후보는 사람 승인 전에는 `adopted=false` 또는 `approved=false` 상태다.
3. **외부 성과 주장은 evidence-card로 분리.** 장르 규칙은 관측 증거를引用하지만, 카드 존재가 곧 성과 보장은 아니다.
4. **기존 taxonomy를 우선 재사용.** `content_kind.science`처럼 이미 있는 값은 새로 만들지 않는다. 없는 값만 최소 추가한다.
5. **외부 검증을 숨기지 않는다.** 모델별 실제 프롬프트 렌더, Mimvox/DeepFilterNet/RIFE 품질 비교, 사람 시청·청취는 이번 내부 100%와 분리한다.

## 4. 알고리즘 설계

### 4.1 Evidence intake 알고리즘

입력: 공개 URL, 수집일, 플랫폼, 관측 지표, 포맷 가설, 관측 구조, 적용 대상, 권리 범위.

처리:

1. `evidence_id`를 `REF-SNS-<주제>-<연번>` 형태로 부여한다.
2. 기존 필수 필드(`evidence_id/source/collected_at/claim/applies_to/confidence/rights/used_by_rules`)를 유지한다.
3. 선택 필드 `observation`을 추가한다. 이 필드는 `platform`, `url`, `metrics`, `format_hypothesis`, `observed_structure`, `limitations`을 가진다.
4. validator는 선택 필드가 있을 때 타입을 검사한다. metrics 값은 숫자만 허용하고, 관측 불가 값은 넣지 않는다.
5. `used_by_rules`가 비어 있으면 기존처럼 warning, 규칙 연결 시 warning이 사라진다.

출력: 검증 가능한 evidence-card와 장르카드 evidence 문자열.

### 4.2 롱폼→쇼츠 후보 생성 알고리즘

입력: source video, rights declaration, transcript segments, target count, target min/max seconds.

처리 순서:

1. ffmpeg `silencedetect`로 침묵 후보를 만든다. 제거하지 않고 `SilenceProposalReport(adopted=False)`로만 반환한다.
2. transcript를 문장/세그먼트 단위로 정규화한다.
3. 각 세그먼트에 deterministic feature score를 부여한다.
   - 질문형/반전/숫자/고유명사/감정 강도/행동 동사/길이 적합성
   - 침묵 또는 scene boundary 근접성은 경계 가산점
4. target duration 범위 안에서 sliding window 후보를 만들고, hard boundary(문장 중간 절단 금지)를 적용한다.
5. 겹치는 후보는 score가 높은 것만 남기고 target count까지 고른다.
6. 사람 승인 전 `ClipPlan(approved=False)`로 직렬화한다. 승인 후에만 편집/렌더 계약이 이 값을 소비한다.

이 알고리즘은 의미론적 정답을 자동 확정하지 않는다. 후보를 좁혀 사람 큐레이션 비용을 줄이는 것이 목적이다.

### 4.3 장르/썸네일 승격 알고리즘

입력: evidence-card와 기존 taxonomy.

처리:

1. 이미 있는 taxonomy 값을 우선 사용한다.
2. 없는 값은 최소 추가한다.
   - `content_kind.counterfactual_life_sim`
   - `subgenre.animal_rescue_reunion`
3. `content_kind.science`는 기존 값을 사용하되 카드가 없으므로 전용 카드를 추가한다.
4. 카드는 seed로 시작하고, evidence-card가 연결된 지시만 `used_by_rules`에 기록한다.
5. 썸네일 카드는 1280x720/168x94 QA 규칙과 cliche risk를 공유하되 장르 차이를 slots에 둔다.

### 4.4 카메라 무빙 어휘 매트릭스

입력: movement id, narrative intent, framing, emotional effect, model prompt dialect, failure mode.

처리:

1. `references/camera-motion-lexicon.yaml`에 카메라 동작을 데이터로 선언한다.
2. validator는 필수 필드와 중복 id, intent/실패모드 어휘를 검사한다.
3. 실제 모델 렌더 검증은 외부 검증으로 남기고, 내부에서는 prompt dialect와 failure-mode 문서화만 완료한다.
4. previs가 있는 컷은 텍스트 어휘보다 기존 DES-35/39 camera lock이 우선한다.

### 4.5 더빙/로컬라이제이션 route

입력: source video, rights/consent declaration, target language, transcript, voice backend policy.

처리:

1. `R-DUB-LOCALIZE` route를 routing/registry/contract에 등록한다.
2. 권리·음성 동의 없는 실행은 차단한다.
3. backend는 `local_tts`, `voice_clone`, `cloud_tts`, `manual_voice` 중 선택지로만 선언하고, 특정 제품을 강제하지 않는다.
4. 내부 구현은 계약과 라우팅 판정까지다. 실제 합성·립싱크·번역 품질 평가는 외부 검증 항목이다.

### 4.6 handwriting/draw-on primitive

입력: 텍스트 또는 SVG-like stroke path, progress `t`.

처리:

1. stroke polyline을 cumulative length로 환산한다.
2. progress에 따라 부분 경로만 mask로 그린다.
3. 텍스트의 경우 font mask를 만들고 좌→우 reveal로 근사한다.
4. 출력은 PIL frame이며, 실제 영상 모션은 기존 motion-kit 합성 루프가 소비한다.

## 5. 스코어링 작업 스트림

| 스트림 | 가중치 | 완료 의미 |
|---|---:|---|
| S1 거버넌스와 기준선 안정화 | 10 | 설계/지시서/진행률 원장과 기존 미커밋 motion-kit 변경이 테스트와 함께 정리됨 |
| S2 Evidence intake와 레퍼런스 승격 | 12 | observation 메타데이터 검증기와 SNS evidence-card 3종 이상 추가 |
| S3 롱폼→쇼츠 route와 proposal 알고리즘 | 24 | routing, registry, DES 문서, 침묵/하이라이트/clip plan 테스트 통과 |
| S4 장르·썸네일 카드 확장 | 16 | counterfactual/science/animal 카드와 thumbnail 카드 검증 통과 |
| S5 카메라 무빙 어휘 | 8 | lexicon 데이터와 validator, 모델 dialect/실패모드 테스트 통과 |
| S6 더빙/로컬라이제이션 계약 | 10 | route 판정, registry, 계약 문서, backend policy 테스트 통과 |
| S7 Motion-kit backlog와 draw-on | 10 | handwriting/draw-on primitive 및 taxonomy 상태 정정, 기존 SOD 변경 회귀 통과 |
| S8 비동기/원격 실행 계약 | 4 | job-session 계약 문서와 스키마 테스트(실제 원격 실행 제외) |
| S9 최종 회귀·문서·기록 | 6 | quick gates, targeted/full relevant tests, md-links, 진행률 100, second-brain 기록 |

## 6. 외부 검증 백로그(점수 계산 밖)

- WhisperX/DeepFilterNet/RIFE/Mimvox 실제 설치와 품질 비교.
- 모델별 카메라 무빙 프롬프트 실제 렌더 검증.
- 실제 더빙 합성, 번역 품질, lip-sync 판단.
- 실제 원격 터미널/모바일 승인 연동.
- 실제 롱폼→쇼츠 결과의 사람 시청·청취와 플랫폼 성과 측정.

## 7. 위험과 완화

| 위험 | 완화 |
|---|---|
| 기존 taxonomy를 중복 추가 | 새 값을 만들기 전 `genre-aliases.yaml`과 `concept-taxonomy.ext.yaml`을 검색해 기존 값 재사용 |
| proposal이 자동 편집으로 오용 | report/plan 모델에 `adopted=False`/`approved=False`를 고정하고 승인 객체 없이 렌더 계약으로 넘기지 않음 |
| SNS 성과 수치를 과장 | metrics에 관측 방법과 limitation을 기록하고 `confidence`를 primary로 올리지 않음 |
| 기존 미커밋 motion-kit 변경 손실 | worktree에 보존해 테스트로 검증하고 별도 커밋으로 확정 |
| 외부 백엔드 미설치를 기능 완료로 오인 | backend policy는 optional adapter로만 표기하고 실제 품질 실험은 external_validation에 남김 |

## 8. 완료 조건

1. `qa/sns-enhancements-progress.json` 기준 진행률 100%.
2. 새로 추가한 targeted tests가 모두 통과.
3. quick gates가 통과하거나, 기존과 무관한 실패만 남는 경우 실패명과 원인을 명확히 기록.
4. 외부 검증 백로그가 완료처럼 표시되지 않음.
5. 작업지시서 체크박스와 커밋 이력이 실제 산출물과 일치.
