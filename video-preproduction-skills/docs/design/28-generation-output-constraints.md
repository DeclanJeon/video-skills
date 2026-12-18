# 28 — 생성 결과물 제약: 리얼리즘 결함 코드 · 시트 REF 락 · 세로 9:16

- 문서 ID: `DES-28` · 상태: `active` · 작성일: 2026-12-02
- 상위/연계: [DES-03 아티팩트·인덱스](03-artifact-index.md) · [DES-04 QA·인계](../../../video-production-skills/docs/design/04-qa-handoff.md) · [DES-07 영상 프롬프트](07-video-prompt-spec.md) · [DES-16 하이브리드](16-hybrid-still-i2v-contract.md) · [DES-21 레퍼런스 코퍼스](21-genre-reference-corpus-pipeline.md)
- 근거 코퍼스: `~/brain/03_Resources/01_AI영상제작-레퍼런스` (1,000건 수집 / 자막 660건) · 분석: `05_report/video-skills_반영설계_3-7.md`

본 문서는 **AI 생성 컷의 품질 판정과 생성 입력 고정**에 대한 계약을 정의한다. 기존 파이프라인(DES-01 게이트, 오디오 3원칙, `native` 우선, `MUS` `post_only`)을 변경하지 않고, 그 위에 판정 축·고정 절차·형식 제약·모델 선택 근거를 추가한다.

---

## 1. 목적

지금까지 파이프라인은 "요구를 충족했는가"를 판정했지만, AI 생성 특유의 실패(형태 붕괴·텍스트 왜곡·모션 스미어·조명 반전)를 **같은 이름으로 부르는 코드가 없었고**, 로케이션·소품 시트를 생성 참조로 잠그는 절차가 없었으며, 세로 화면의 구도 규칙도 없었다. 이 문서는 그 세 가지를 계약으로 고정한다.

## 2. 근거 등급과 승격 절차

1. 이 문서의 규칙은 **공개 제작 사례 정리(2차)** 에서 출발했다. 수집 자료의 수치·주장은 1차 검증이 아니다.
2. 따라서 초기 적용 등급은 `warn`이다. `blocking`으로 승격하려면 다음 중 하나가 필요하다.
   - 자체 실험(`EXP-*`)으로 재현 3회 이상
   - 실제 제작에서 동일 결함이 2회 이상 발생한 원장 기록
3. 승격·강등은 이 문서의 개정으로만 한다. SKILL.md에만 규칙을 덧붙여 등급을 올리지 않는다.
4. 규칙마다 근거 ID를 남긴다(DES-21 원칙 1: 근거 없는 연출 규칙 금지).

## 3. 적용 범위

| 적용 | 비적용 |
|---|---|
| AI 영상 생성 경로 전부(`studio_full`·`hybrid_still_i2v`·`silent_animatic`의 `i2v` 컷) | 스틸 전용 조립(`still-only`)의 로컬 렌더 |
| 화면비 `9:16` 컷의 카메라 설계 | `16:9`·기타 비율 컷(기존 규칙 유지) |
| 시트를 참조로 쓰는 컷 생성 | 텍스트·프롬프트만 요청된 프리프로덕션 종료점 |

## 4. 결정

### D1 — 리얼리즘 결함 코드(`RLM`)

- 정본: [`take-reviewer/references/realism-defects.md`](../../../video-production-skills/take-reviewer/references/realism-defects.md)
- 코드 7종: `rlm_form_break` · `rlm_text_garbled` · `rlm_skin_plastic` · `rlm_motion_smear` · `rlm_expression_frozen` · `rlm_light_flip` · `rlm_bg_artifact`
- 판정: 얼굴·손이 화면 주제인 컷의 `rlm_form_break`, `rlm_expression_frozen`, `rlm_light_flip`, `rlm_motion_smear`는 **conditional 허용 금지**(DES-04 conditional 금지 결함군에 준함).
- 기록: `reported_defects`에 코드 + 요구 ID + 프레임 locator. "AI 같음" 류의 서술만으로 반환하지 않는다.
- 반복 규칙: 같은 코드가 연속 2테이크에서 나오면 프롬프트 수정이 아니라 **참조 시트·구도·길이 예산**을 바꾸도록 총괄에 보고한다. (프롬프트 미세조정 반복은 크레딧만 소모한다)

### D2 — 시트 REF 락(`REF-LOC`·`REF-PRP`)

- 정본: `production-designer/SKILL.md` 절차 5
- 잠그는 대상: 승인된 LOC/SET 4뷰(plan·layers 포함), PRP 초기 상태.
- 결속: 컷 생성은 잠긴 시트를 첫 프레임 또는 참조 이미지로 결속한다. 프롬프트 서술로 공간을 재정의하지 않는다.
- 반복 상한: **시트당 20회**. 초과 시 감독이 공간 분해(앵글별 부분 시트) 또는 프롭 단순화로 분기한다.
- 변경: 락 이후 수정은 새 버전 핀(`REF-LOC@2` 등)으로만 하고, 이전 테이크는 재검수 대상이 된다.
- 차단: 참조 핀 없는 생성 컷은 QA4에서 `ref_unlocked`로 반환한다.

### D3 — 세로 9:16 샷 설계

- 정본: [`cinematographer/references/vertical-916.md`](../../cinematographer/references/vertical-916.md)
- 샷 팔레트: 미디엄 클로즈·클로즈·인서트 기본, 2샷은 밀착 또는 수직 스택만, 와이드는 인물 하단 1/3.
- 안전영역: 상단 12%·하단 20% 비움. 얼굴은 상단 1/3선, 액션은 중앙 밴드.
- 축: 리버스 컷마다 아이레벨 y좌표를 기록하고, 전후 차이가 프레임 높이 1/4 초과면 축 이탈로 판정한다.
- 필드: 컷 표에 `aspect`, `safe_zone_ok` 필수. `safe_zone_ok=false`는 구도 수정 없이 승인하지 않는다.

## 5. 데이터 계약

| 필드/코드 | 위치 | 형식 | 필수 시점 |
|---|---|---|---|
| `reported_defects[]` | 테이크 리뷰 | `voice_drift`·`unwanted_bgm`·`unwanted_speech`·`RLM` 코드 | G3 이후 모든 테이크 |
| `ref_unlocked` | QA4 반환 | bool + 대상 컷 | 참조 핀 없이 생성된 컷 |
| `aspect` · `safe_zone_ok` | 컷 표 | `"9:16"` / bool | 세로 컷 전부 |

## 6. 게이트와 검증

- QA4: `RLM` 코드 판정 누락, `ref_unlocked`, 세로 컷의 `safe_zone_ok` 누락은 **경고**(승격 조건 충족 시 차단)로 보고한다.
- 테스트: 링크 정합(문서 내 상대 링크), 리뷰 픽스처에 `RLM` 코드 부여 시 검증 통과.
- 기존 회귀: `video-production-skills` 198 · `video-preproduction-skills` 570 · `genre-kb` 29 통과(2026-12-02).

## 7. 미해결 (후속 문서 후보)

| ID | 항목 | 상태 |
|---|---|---|
| D5 | 에피소드 크레딧 원장(`credits_spent`·`credits_per_accepted_second`·`budget_cap`) | 미착수 — `production-ledger` 스키마에 비용 필드 없음 |
| D6 | 수집 코퍼스의 정식 등재(DES-21 0~2단계 입력 + 부서 규칙 근거 ID) | 미착수 |
| D7 | 업스케일(Topaz 등) 마감 단계 표준화 | **의도적 보류 유지** — 권리·검증 조건 미충족(DES-05) |
| — | 모델 사실감 A/B 벤치 | **범위 밖으로 제외**(2026-12-02) — 측정·실험은 제작 규칙이 아니므로 이 패키지에 두지 않는다 |
| D8 | 드래프트 래더(480p 확정 후 고해상도) 게이트 승격 | 미착수(`generation-operator` 권고 문장만 존재) |

## 7-1. 관측 — 컷별 `native` 클립의 오디오 (등급 `warn`)

- 사례: 로판 15초 시험(`wolf-knight-romance-15s`, 2026-12-05). 컷마다 따로 `gemini_web`(Veo, `gemflow`)으로 생성한 7개 클립을 이었고, 사용자가 "배경음이 영상마다 달라서 음악이 튄다"고 보고했다(청취 기반 보고). 작성자는 소리를 듣지 못했고 아래 수치는 분석 값이다.
- 측정: 7개 클립 전부에서 에너지가 105–120Hz 협대역에 몰린 지속 드론이 있었다(1초 창 기준 70–100%에서 피크 점유 0.08–0.24, 클립마다 음색·크기 상이). 프롬프트 B6에 "귀뚜라미·바람만, 음악 없음"을 썼는데도 생겼다. `audio_seam_check.py`는 원본 클립 7개 중 5개에서만 검출했고 C02·C05는 놓쳤다(C05는 음성이 섞여 피크가 흔들린 것으로 보이나 C02의 이유는 확인하지 못했다). 즉 이 검사의 빈 결과는 드론이 없다는 증거가 아니다.
- 의미: 이 모델 경로에서는 프롬프트로 내장 베드를 통제할 수 없다. 후반은 대사 음성만 추출하고 베드·SFX를 재구성하는 쪽이 기본값이다([사운드 편집·믹스](../../../video-postproduction-skills/sound-editor-mixer/SKILL.md)).
- 한계: 표본은 한 프로젝트·한 모델 경로다. §2에 따라 승격하려면 재현 3회 또는 원장 기록 2회가 필요하다. 임계값은 [설계](../../../docs/superpowers/specs/2026-12-06-native-audio-continuity-cue-coverage-design.md)에 기록한다.

## 8. 롤백

- 규칙 파일: `take-reviewer/references/realism-defects.md`, `cinematographer/references/vertical-916.md` 삭제 + 각 SKILL.md의 1줄 연결 제거.
- 규칙 문장: `docs/design/04-qa-handoff.md`, `model-facts/_schema.md`, `production-designer/SKILL.md`의 해당 문단 revert.
- 원장·테이크 판정 이력은 보존한다(규칙 변경이 과거 판정을 소급 무효화하지 않는다).

## 9. 근거

| 근거 | 자료 |
|---|---|
| RLM 판정 축 | [How to Make AI Films That Don't Look AI](https://www.youtube.com/watch?v=-scKERL7PK0) · [품질 3배 8비법](https://www.youtube.com/watch?v=sHs0_iZJxHk) · [업스케일 방법론](https://www.youtube.com/watch?v=rgiVS19DE-Q) |
| 시트 락·반복 | [방 레이아웃 확정 44회](https://www.youtube.com/watch?v=-scKERL7PK0) · [시트 먼저 → 80% 완료](https://www.youtube.com/watch?v=0v534yAyhwg) |
| 세로 9:16 | 숏폼 코퍼스 61건 · [사진→영상 세로 사례](https://www.youtube.com/watch?v=h73AJhmkreA) |

모든 근거는 2차 주장이며 §2 승격 절차 전에는 `warn` 등급이다.

## 승인 기록

| 날짜 | 전이 | 승인자 | 근거 | 비고 |
|---|---|---|---|---|
| 2026-12-02 | (신규) → `draft` | legacy(소급) | 최초 작성 커밋 fd99aa6 | DES-75 §2.4 소급 기록 |
| 2026-12-05 | `draft` → `review` | legacy(소급) | 설계·구현 정합 확인 | DES-75 §2.4 소급 기록 |
| 2026-12-19 | `review` → `approved` | user | 사용자 지시 "남은 작업들을 전부 진행하자"(2026-12-19, 기존 구현 문서 상태·승인 기록 소급 정비) | DES-75 §2.4 소급 |
| 2026-12-05 | `approved` → `active` | legacy(근거 커밋) | 구현 커밋 5d3648e 및 회귀 테스트 확인 | DES-75 §2.4 소급 기록 |
