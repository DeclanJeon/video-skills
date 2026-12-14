# DES-62 인수 보고서 — 숏폼 기획·구조·납품 공백 (E-A … E-R)

작성 2026-12-14. 근거: 계획 `2026-12-14-shortform-gaps-phases.md`, 통합 로드맵 `2026-12-14-integrated-roadmap.md`, 진행 `python3 scripts/plan_progress.py`.

## 1. 요약
- **구현 완료**: E-A~E-R 18개 항목 모두 프로필/스키마·린트(경고)·테스트가 있고, 방향/구조 필드가 없는 레거시 프로젝트의 출력은 바뀌지 않는다(기본 `warning`, `CP2_DIRECTION=off`는 byte-identical).
- **데이터·승인 대기**: 아래 §4의 항목. **코퍼스 표본(N≥150)을 아직 수집하지 않았기 때문에 구조 프로필·침묵·팔레트 등 모든 수치 기본값은 `I`(가설)로 남아 있다.** 플랫폼 안전영역·사양은 공식 문서를 열람하지 못해 전부 `unverified`다.
- 설계 §7 완료 기준 4개는 각각 "구현됨, 또는 `I`/`unverified`/승인 대기로 정직하게 명시됨"을 허용하며 이를 충족한다(§3).
- 이 보고서는 독립 검토(G4)를 주장하지 않는다. 구현·QA는 같은 에이전트가 수행했다(하위 에이전트 미사용).

## 2. 항목별 최종 상태 (ACC-3)
구현 = 코드·테스트·SKILL·CHANGELOG 존재. 보정 = 실제 데이터로 값을 확정했는가.

| 항목 | 내용 | 구현 | 값의 상태 / 남은 일 | 주요 산출 |
|---|---|---|---|---|
| E-A | 타깃 감정 | ✅ | 댓글 감정 어휘 시드는 승인 대기(E3-4) | `target_emotion_check.py`(TE01–TE04), `audience-label-aliases.yaml`, SYN `## target_emotion` |
| E-B | 초 단위 구조 | ✅ | 창·가드 값 `I`, 코퍼스 보정 대기(E2) | `short_structure_check.py`(ST01–ST07), `short-structure-profiles.yaml`, `validate_profiles`(n<30이면 `P` 금지) |
| E-C | 자막 안전영역 | ✅ | 전 플랫폼 `unverified`(E1 공식 문서 열람 대기) → 위반 판정 안 함 | `caption_zone_check.py`(CZ01–CZ03), `caption_zones.py`, `caption_master(platform_zones=)` |
| E-D | 침묵 비트 | ✅ | 기본 침묵 길이 보정 대기(E5-6) | `cp2/silence.py`, `pause_before_check.py`(SB01) |
| E-E | 시간대→조명 | ✅ | 군집·시간대 값 `I`(E6-5 대기) | `time-of-day-light.csv`, `tod_select.py` |
| E-F | 컷 내부 감정 곡선 | ✅ | PAD 도약·전이 상한 출발값 | `cp2/emotion_curve.py`(DA03·DA04) |
| E-G | 팔레트 2+1·대비 | ✅ | `MIN_DELTA_L` 출발값 | `palette_check.py`(PA01·CB01, CIEDE2000 검증) |
| E-H | 참조 이미지 1장 vs N장 | △ | **실험 사전 등록 완료, 생성·판독 미실행(AP-VID 승인 대기).** 결론 전까지 현행 정책 유지 | `2026-12-14-reference-count-experiment.md` |
| E-I | 손 연기 | ✅ | 손 라벨 집계 대기(E9-6). `primary` 손 클로즈업은 완화/수용 없이 컴파일 거부 | `hand-business-matrix.csv`, `cp2/hand_business.py`, `hand_business_check.py`(HB01–HB04) |
| E-J | 조명 기법 사전 | ✅ | 키 방향·대비 신호 비교는 장면 휘도 대리 지표 기반(`low`). 얼굴 내부 패턴은 측정하지 않음 | `lighting-technique-matrix.csv`, `light-technique-map.csv`, `lighting_technique_check.py`(LT01–LT05) |
| E-K | 소품 상징 | ✅ | 의미는 후보, 문화 노트 필수 | `prop-symbol-matrix.csv`, `prop_symbol_check.py`(PS01–PS04), PRP `## symbol`, IX22 |
| E-L | 장르 톤 레퍼런스 | ✅ | 레퍼런스 영상 수집·관측은 E2/E10 데이터 대기. 관측 없는 레퍼런스는 `unknown` | `tone_refs_check.py`(TN01–TN04), BRF `## tone_refs` |
| E-M | 플랫폼 사양·첫 프레임 | △ | 사양값 전부 `unverified`(E1). 첫 프레임 검사는 동작, 얼굴 검출기 없어 FF03은 unmeasured | `platform-delivery-profiles.yaml`, `cover_frame_check.py`(FF01–FF04), GPR `delivery.cover_frame` |
| E-N | 믹싱 척도 정합 | ✅ | 프리셋 기본값(−12±3 dBFS, 6–9 dB)은 체크리스트 해석 `I`, 자체 스템 보정 대기(E11-6) | `mix-presets.yaml`, `loudness_balance_check.py --preset`(MX01–MX03) |
| E-O | 대사 끝 직전 컷 | ✅ | `fast` 0.3초만 체크리스트 값, `standard`/`slow`는 `null`(E12-13 대기) | `cut_timing_check.py`(CT01–CT04) |
| E-P | 관계 역학 | ✅ | flip 상한 보정 대기(E12-18) | `power-relation-map.csv`, `relationship_dynamics_check.py`(RD01–RD04), CHR `## relations` |
| E-Q | 린트 코드 레지스트리 | ✅ | — | `lint_code_registry.py`(LR01–LR08), `lint-code-registry.csv` |
| E-R | 설계 문서 상태·승인 기록 | ✅ | 레거시 18건은 `legacy_unrecorded`로만 보고 | `design_doc_status_check.py`(DD01–DD07), `docs/design/STATUS.md` |

범례: ✅ 구현 완료(값은 가설일 수 있음) · △ 구현했으나 핵심 외부 입력(공식 문서·유료 생성)이 없어 일부만 동작 · ❌ 없음.

## 3. 설계 §7 완료 기준
1. **E-A~E-R 각각에 프로필·스키마·린트(경고)·테스트, 레거시 불변** — 충족. 레지스트리 검사 통과, 방향 필드 없는 프로젝트 회귀 테스트(`CP2_DIRECTION=off` byte-identical 포함).
2. **N≥150 구조 측정과 편향 보고, 프로필 `P` 이상 또는 `I`로 정직하게 유지** — **`I`로 유지.** 파일럿(N=58, YouTube, 비드라마 약 22% 혼입)만 있고(`2026-12-14-short-form-structure-pilot.md`) 본 표본 수집은 G-DL(대량 다운로드) 승인 대기. 프로필 검증기가 `n<30`에 `P`를 금지한다.
3. **플랫폼 안전영역: 공식 문서 증거 카드 또는 `unverified`** — **`unverified`.** 브라우저 도구 선택(E1-1) 대기. 저장소 시드(14/25/15%)는 출처 미확인으로 표기.
4. **참조 이미지 실험: 결과 기록 또는 승인 대기** — **승인 대기.** 사전 등록 문서 완료.

## 4. 승인·입력 대기 항목 (실행하지 않은 것)
| 구분 | 작업 | 필요한 것 |
|---|---|---|
| 브라우저 | E1-1·E1-2 공식 문서 열람(YouTube Shorts·Instagram·TikTok 안전영역, 모델 참조 한도) | 사용자가 obscura/agbrowse-profile/ego-browser 중 선택 |
| 다운로드 | E2-1~6 코퍼스 N≥150(+720p N≈40), E5-6·E6-5·E9-6·E12-13·E12-18 보정 | G-DL 승인, 라벨링 |
| 로그인 | X·Instagram·TikTok 열람 | 로그인 세션 사용 승인 |
| 댓글 | E3-4 댓글 감정 어휘 | 약관·사전 라이선스 확인, 개인정보 규칙(작성자 즉시 폐기) |
| 유료 생성 | E8-2(≈135 크레딧, 상한 150), D7-1b(≈27 크레딧) | AP-VID 승인 |
| 자체 믹스 | E11-6 덕킹·피크 보정 | 스템 보유 프로젝트 |
| 도구 설치 | D4-0 얼굴 도구(mediapipe는 이 환경에서 `matplotlib` 부재로 import 실패), D4-6 | 설치·라이선스 승인 |

## 5. 검증
- 전체 스위트와 게이트 결과는 `d7-acceptance-report.md` §5에 같은 날짜 기준으로 기록한다.
- 진행률은 `python3 scripts/plan_progress.py`가 계획 체크박스에서 계산한다(작업 수 기준이며 노력 추정이 아니다).

## 6. 정직한 한계
- 이 구현은 **규칙의 효과를 증명하지 않는다.** 모든 수치 기본값은 체크리스트·가설이며, 실제 생성 결과·사람 라벨·코퍼스 데이터가 쌓이기 전에는 승격되지 않는다(`rule_promote`, `direction_calibrate`는 데이터 문이 닫혀 있음).
- 측정은 대리 지표다(조명 방향=장면 휘도 기울기, 색 온도=회색세계 추정, 손·표정=도구 없음).
- 모든 신규 검사는 경고/정보이며 기계 reject가 없다.
