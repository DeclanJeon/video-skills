# 40 — 광고 청사진 계약: 아키타입·노출 타임라인·클로징·광고 리듬

- 문서 ID: `DES-40` · 상태: `draft-r1` (경고 중심 도입) · 작성일: 2026-12-06
- 설계 스펙: [2026-12-06-ad-blueprint-design](../../../docs/superpowers/specs/2026-12-06-ad-blueprint-design.md)
- 연계: [DES-18](18-genre-profile-and-routing.md) 라우팅 · [DES-19](19-genre-taxonomy.md) `content_kind`·`device` · [DES-28](28-generation-output-constraints.md) 생성 제약 · [DES-31](31-narrative-drama-rhythm-contract.md) 드라마 리듬(**광고에는 비적용**) · [DES-32](32-ai-pov-mastery-and-anti-ad-contract.md) 안티-광고 · [DES-36](36-preproduction-completeness-contract.md) 게이트 · [DES-37](37-generation-manifest-and-reference-plan.md) 생성 매니페스트
- 지식 베이스: [`ad-kb/`](../../ad-kb/README.md)

## 1. 적용 범위
`format=cf` 요청(`content_kind`가 광고 유형이거나 광고라고 명시). 공익 캠페인·브랜드 필름·UGC 광고 포함. 제외: 광고를 소재로 한 드라마(`format`≠`cf`).
`O-ANTI-AD`가 켜지면 DES-32가 우선한다: 초반 로고·CTA 금지이므로 `brand_exposure_mode`는 `overlay_from_start`가 될 수 없다(`AB11`).

## 2. 산출물 `01_story/ad_blueprint.json`
스키마 [`ad-kb/ad_blueprint.schema.json`](../../ad-kb/ad_blueprint.schema.json). 필수: `archetype.primary`, `duration_s`, `aspect`, `product_exposure_mode`, `brand_exposure_mode`, `closing`. 감독 P1(스토리) 종료 조건에 포함한다(광고 경로 한정, §7).

핵심 필드
- `product_first_s`, `brand_first_s`: **별개**. `null`이면 `productless`/`brandless: true` 선언 필요(`AB03`).
- `product_exposure_mode`: `immediate`(첫 5%) · `mid`(5–40%) · `delayed_reveal`(40%↑) · `none`
- `brand_exposure_mode`: `overlay_from_start`(≤3s) · `mid` · `end_reveal`(80%↑) · `none`
- `closing`: `{start_s, duration_s, elements[], hold, text_source}` — 요소: `lockup, slogan, cta, period_benefit, release_date, disclaimer, ai_disclosure, credit`.
- `motif`, `palette_lock`, `reveal`, `transitions[]`(T10–T19), `typography[]`, `beats[]`(모핑·원컷), `takes[]`(DES-37과 연결), `rhythm`, `disclosure`.

## 3. 아키타입
A1 라이프스타일 몽타주→제품 · A2 제품 매크로 교대 · A3 카 퍼포먼스 정석 · A4 마스코트 서사 · A5 반전·리빌 · A6 옴니버스 성장 · A7 은유 모티프 교차 · A8 모핑/원컷 · A9 룩 몽타주 · A10 반문 반복 캠페인. 비트 시트와 수치 범위는 [`ad_archetypes.json`](../../ad-kb/ad_archetypes.json), 해설은 [`ad-kb/ARCHETYPES.md`](../../ad-kb/ARCHETYPES.md). 추천은 `ad_archetype.py`(결정적 규칙)이며 선택은 감독이 한다.

## 4. 검사 규칙

### 4.1 `ad_blueprint_check.py` (청사진 자체)
| 코드 | 등급 | 내용 |
|---|---|---|
| AB01 | error | 필수 필드 누락 |
| AB02 | error | 열거값/타입 위반 |
| AB03 | error | `product_first_s`/`brand_first_s`가 `null`인데 `productless`/`brandless` 미선언 |
| AB04 | warn | 클로징 길이가 1.0s 미만 또는 9.5s 초과(관측 범위 1.1–9.6s, 중앙 3.5s) |
| AB05 | error | `closing.text_source`가 `generated`(로고·카피는 후합성) — DES-28 `rlm_text_garbled` 선례 |
| AB06 | warn | 모드와 시각 불일치: `delayed_reveal`인데 `product_first_s`<40%, `end_reveal`인데 `brand_first_s`<80%, `immediate`인데 >5% |
| AB07 | warn | `takes[]` 길이 합이 `duration_s`보다 짧음(클립 부족) |
| AB08 | warn | A8(모핑)인데 `beats[]` < 3 |
| AB09 | warn | 클로징이 총길이를 넘음 / `closing.start_s`+`duration_s` > `duration_s`+0.05 |
| AB10 | warn | `disclosure` 누락(스펙·비공식 광고는 `spec_ad_label` 확인 필요) |
| AB11 | error | `O-ANTI-AD`와 `overlay_from_start` 동시 |
| AB12 | warn | `reveal.type=punchline`인데 `brand_exposure_mode`≠`end_reveal` |

### 4.2 `ad_lint.py` (보드 `04_board/index.csv` ↔ 청사진)
입력은 `t_start`,`t_end`(+`shot_size`) 열. 드라마 린트와 별개.
| 코드 | 등급 | 내용 |
|---|---|---|
| AL01 | warn | ASL이 아키타입 관측 범위(min–max)를 벗어남. A8은 건너뜀(AL07) |
| AL02 | warn | 클로징 구간(`closing.start_s` 이후)이 정지하지 않음: 컷 4개 이상 또는 평균 컷 길이 1.0s 미만 |
| AL03 | warn | <1s 컷 비율이 전체 관측 p90(57%) 초과 |
| AL04 | warn | `product_first_s`/`brand_first_s`/`closing.start_s`가 보드 런타임 밖 |
| AL05 | info | 클로즈/와이드 비율 보고(아키타입 중앙과 비교, 판정 아님) |
| AL06 | warn | 런타임이 `duration_s`와 1.0s 이상 차이 |
| AL07 | info | A8: ASL 대신 beats 간격(≤18s) 보고 |
| AL08 | warn | 클로징 직전 컷이 존재하지 않음(컷 1개 영상 제외) |
| AL09 | warn | `--script`를 주면 SCR `speech-timing` 대비 컷 길이가 말속도 `block`인 경우(DES-07 §3 규칙 7). P4 게이트가 같은 규칙을 `SP01`/`TL04`로 강제한다 |
종료 코드: 0=error 없음, 1=error 있음, 2=사용 오류. `--strict`는 warn도 1.

## 5. 클로징 규칙 (참고, 관측 기반 `should`)
- 길이 1.5–7.0s 권장, 컷 가속을 멈추고 정지. 요소 순서: 락업 → 슬로건 → CTA/기간 → 면책/AI 고지 → 크레딧.
- 직전 컷은 제품/히어로 샷이거나 반전 직후 컷.
- 로고·슬로건은 `text_source: post` 필수.

## 6. AI 약점 회피 (프롬프트 단계 `should`)
클립 길이=리듬(`takes[]`) · 얼굴이 필수가 아니면 하체/실루엣/뒷모습/마스코트/흑백 · 텍스트 후합성 · 단일 장소+샷/리버스+인서트 · 동일 구도 배경 교체 · 연기·파티클·글리치로 컷 이음새 마스크. 문서: [`video-prompt-engineer/references/ad-ai-avoidance.md`](../../video-prompt-engineer/references/ad-ai-avoidance.md).

## 7. 라우팅·게이트 통합
- S0: `genre_profile.py`가 `format=cf`에 `O-AD` 오버레이와 `ad_archetypes`(상위 3 후보)를 낸다. `emphasis`에 `story-writer`·`cinematographer`·`film-editor`를 포함.
- P1 종료: `format=cf`(GPR)면 `01_story/ad_blueprint.json` 필요, `ad_blueprint_check` error 0(`stage_gate.py`). `CP2_STAGE_LOCK=off`와 GPR 없는 프로젝트는 영향 없음.
- P4: 광고면 `drama_rhythm_lint` 대신 `ad_lint`를 `mandatory_commands`에 넣는다(`stage_bridge.py`).
- QA: [`production-qa/references/ad-qa.md`](../../production-qa/references/ad-qa.md) `ADQ-1..5`.

## 8. 비범위·미결
세로 광고, 사운드 구조, 성과 연계 검증은 데이터가 없다(스펙 §비목표). 아키타입 A4(n=3)·A10(n=1)은 참고치. 규칙 승격은 [DES-28 §2](28-generation-output-constraints.md) 절차를 따른다.

## 9. 수용 기준
1. 레퍼런스 48편 대장에서 만든 청사진이 `ad_blueprint_check` error 0.
2. `format=cf` 프로젝트에서 P1은 청사진 없이 통과하지 못하고, P4 명령에 `drama_rhythm_lint`가 없다.
3. 광고 카드 79장 전부 아키타입 후보가 매핑된다.
5. P4 게이트가 SCR `speech-timing`이 없거나 말속도 `block`인 보드를 통과시키지 않는다(`SP01`/`TL04`).
4. 기존 스위트(게이트 `quick`) 무손상.
