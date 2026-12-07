# 광고 청사진(Ad Blueprint) 스킬 보강 설계 스펙

- 작성일: 2026-12-06
- 근거 분석: AI 광고 레퍼런스 48편 전수 역설계(합계 33.9분, Flucto `analyze` + ffmpeg 보강 + 직접 시청 라벨링). 원자료·방법·한계는 `video-preproduction-skills/ad-kb/README.md`와 분석 폴더 `~/Documents/AI_광고_분석/`.
- 정본 계약: [DES-40](../../../video-preproduction-skills/docs/design/40-ad-blueprint-contract.md)
- 작업지시서: [2026-12-06-ad-blueprint.md](../plans/2026-12-06-ad-blueprint.md)

## 문제
광고 요청은 현재 `R-LIVE` + 플랫폼·길이 오버레이로만 라우팅된다. 광고 카드 79장(`ad.ad-*`; `catalog/ad/`에는 다른 계열 파일이 섞여 126개)은 제목·조회수 수요로 만든 한 줄 연출 포인트이고, `format.cf` 지침은 4개(`seed`, 관행). 아래 관측 때문에 광고 품질이 임의 구성이 되고 드라마 규칙이 오판한다.

| 관측(48편) | 영향 |
|---|---|
| 드라마 리듬 규칙(DR01–04)을 광고에 적용하면 28편(58%) 불합격 | 레퍼런스 수준의 광고를 차단 |
| 제품 첫 노출: 즉시 13 / 중간 18 / 40%↑ 11 / 비노출 6. 브랜드 말미 공개 19 | `format.cf.D01`("첫 장면에 제품")이 표본의 27%만 설명 |
| 클로징 브랜드 구간 42/48, 중앙 3.5s | 클로징 규격 부재 |
| 본문 곡선 가속 16 / 평탄 18 / 감속 14 | "광고는 후반 가속"은 규칙이 아님 |
| AI 생성 약점을 설계로 우회(클립 길이=리듬, 하체/실루엣, 텍스트 후합성, 단일 장소+샷/리버스) | 사후 결함 코드(DES-28)만 있고 사전 회피 규칙 없음 |
| 컷 검출 불가 모핑/원컷 5편 | 컷 중심 타임라인 모델로 표현 불가 |

## 목표
광고 요청이 들어오면 (1) 아키타입을 고르고 (2) `ad_blueprint.json`을 프리프로덕션 P1에서 확정하고 (3) 보드(P4)에서 광고 전용 리듬 린트로 검증하며 (4) 클로징·표기·텍스트 후합성 규칙이 후반까지 이어지게 한다. 기존 드라마 계약은 변경하지 않는다.

## 비목표
- 세로(9:16) 광고 규칙(표본 없음), 사운드 구조 규칙(내용 미측정), 성과 연계 검증.
- 규칙의 `blocking` 승격(DES-28 승격 절차 준용). 기본은 `warn`; 예외는 명시한 오류 2종(필수 필드 누락·생성 텍스트 클로징).

## 결정
1. 새 산출물 `01_story/ad_blueprint.json`(스키마 `ad-kb/ad_blueprint.schema.json`). 감독 P1 종료 조건에 추가(광고 경로 한정).
2. 제품 첫 노출(`product_first_s`)과 브랜드 첫 노출(`brand_first_s`)은 별개 필드. 둘 다 `null` 가능하되 `productless`/`brandless` 선언 필요.
3. 광고 린트 `ad_lint.py`는 드라마 린트와 입력 형식(`04_board/index.csv`)을 공유하되 별개 스크립트. `format=cf`에서는 드라마 린트를 호출하지 않는다.
4. 아키타입 A1–A10의 수치 범위는 `ad-kb/ad_archetypes.json`(관측 분포 p25/p75, min/max). n이 작은 군(A4 n=3, A10 n=1)은 참고치로 표시.
5. `genre_profile.py`가 `format=cf` 요청에 `O-AD` 오버레이와 `ad_archetypes` 후보(규칙 기반, 결정적)를 낸다. `O-ANTI-AD`가 켜지면 DES-32가 우선(초반 로고·CTA 금지)하며 `brand_exposure_mode`에 `overlay_from_start`를 금지한다.
6. `format.cf` 장르 카드에 광고 지침 9개 추가(모두 `should`, `confidence: O`는 코퍼스 관측 근거, 나머지 `I`). 기존 D01은 근거와 충돌하므로 문구를 "노출 시점 선언"으로 교체.
7. 부서 참고 문서 6종(스토리·촬영·편집·프롬프트·QA·모션 타이포)과 SKILL.md 한 문장 포인터. 헤딩 구조(SK02)는 유지.
8. 광고 카드 79장(`ad.ad-*`; `catalog/ad/`에는 다른 계열 파일이 섞여 126개)은 파일을 고치지 않고(`generated-sha` 보존) 별도 매핑 `ad-kb/ad_card_archetypes.json`으로 아키타입·기법을 연결.

## 모듈
| 모듈 | 산출 |
|---|---|
| M1 설계·지시서 | 본 스펙, DES-40, 작업지시서 |
| M2 지식 베이스 | `ad-kb/`(스키마·아키타입·분포·코퍼스 대장·기법 카탈로그) |
| M3 검증기 | `scripts/ad_blueprint_check.py`, `scripts/ad_lint.py`, `scripts/ad_archetype.py` |
| M4 라우팅 | `genre_profile.py`(O-AD, ad_archetypes), `stage_bridge.py`(광고 린트 명령), `stage_gate.py`(P1 게이트) |
| M5 카드 | `format.cf.yaml` 확장, `keys.yaml`, 카드→아키타입 매핑 |
| M6 부서 문서 | 참고 문서 6종 + SKILL.md 포인터 + 루트 SKILL.md 한 줄 |
| M7 회귀 | 신규 단위 테스트, 기존 스위트 무손상, 레퍼런스 48편 대장으로 린트 교정 테스트 |

## 위험
- 수치 범위가 스펙/공모전 표본 편향. `warn` 유지와 `ad-kb` 한계 명시로 완화.
- `stage_gate` 변경은 기존 프로젝트를 차단할 수 있음 → 광고(`format∈{cf}`)에만 적용하고 `CP2_STAGE_LOCK=off` 존중, 기존 GPR 없는 프로젝트는 영향 없음.
- 아키타입 선택기는 규칙 기반 추천이며 결정은 감독. 요청 문장 키워드 의존.
