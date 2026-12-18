# 57 — 감정 비트 데이터 스레드 + 프리비즈 감정 문법 검증 (`DES-57`)

- 문서 ID: `DES-57` · 상태: `active` (2026-12-11 구현, 테스트 통과)
- 상위/연계: [DES-31](31-narrative-drama-rhythm-contract.md) 감정→샷 계약 · [DES-14](14-nonverbal-visual-storytelling-contract.md) 비언어 서사 · [DES-35](35-previs-v2v-camera-lock-contract.md) · [DES-39](39-previs-guided-motion-bundle.md) · [DES-50](50-threejs-plate-fallback-and-viewer.md)
- 사용자 결정 (2026-12-11): 감정→연출 매칭의 파이프라인 스레딩(A)과 생성 결과 검증(B) **둘 다** 진행한다. frameatlas.ponslink.com(CC0) 자료를 참고한다.

## 1. 문제

감정 비트→연출 매칭 자산(shot-grammar-matrix 22규칙, camera-motion-lexicon, DES-31/14)은 있으나 **감정이 데이터로 파이프라인을 통과하지 못한다**.

1. 촬영감독이 "공포 비트라 MCU+하이앵글"을 골라도 CAM 명세·프레임 스크립트·플레이트·번들은 순수 기하만 담는다. "왜 이 앵글인가"가 증발해 프로덕션 프롬프트는 의도 없는 형태묘사가 된다.
2. `shot_grammar.py match`는 키워드 정확 매칭이라 "두려움에 떨며 뒤돌아본다" 같은 자연어 비트는 매칭 0건이다.
3. 보드(스토리보드 시트 데이터)에 감정 연출 필드가 없어 시트에 감정이 녹지 않는다.
4. 플레이트가 의도한 감정 문법(거리·지위·앵글·프레임 점유)을 만족하는지 검사하지 않는다. QA는 카메라 이동량 %만 본다.

FrameAtlas 필드 가이드(CC0-1.0)의 두 원칙이 이 설계의 근거다: **"이 세계가 관객에게 바라는 감정 한 문장을 쓰고, 이후 모든 선택의 시험으로 써라"(Thesis)**, **"공간이 지위·거리·소속을 표현하게 하라"(Composition)**. 또한 그 카드들의 연출 문장 스타일("24mm 렌즈, 수평 수평선, 지리를 먼저")은 `ai_prompt_lead`를 문장으로 풀 때의 참조 문체다.

## 2. 결정 — A. 데이터 스레드

| # | 항목 | 내용 |
|---|---|---|
| A1 | 보드 CSV 확장 | `emotion_tag`·`sg_rule` 컬럼 추가. **선택적·하위호환** — 없는 보드는 지금대로 동작. 시트 캡션에 감정 태그가 표시되어 시트에 감정이 녹는다 |
| A2 | 매처 개선 | `shot_grammar.py match`에 부분 점수 랭킹: 규칙 키워드 확장(동의어·어미 변형), 자연어 비트 입력 시 상위 규칙과 근거를 반환. performance-director의 `emotion_tag` 어휘와 정합 |
| A3 | CAM 명세 `intent` 블록 | 선택적 최상위 키 `{emotion_tag, sg_rule, target_size, target_angle, rationale}`. 명세 해시에 포함. 없는 명세는 지금대로 동작 |
| A4 | 번들 컴파일러 | intent가 있으면 매트릭스 `ai_prompt_lead`를 컴파일된 프롬프트 최전방에 자동 배치. 사람 손글씨 `bundle-input.json` 문장의 역할을 대체·보강 |
| A5 | check-board 확장 | `emotion_tag` 컬럼이 있는 컷은 규칙 위반(공포 비트에 ELS 등 금지 사이즈)을 오류로 검출. `sg_rule`과 컷의 실제 `shot_size`·`camera_motion` 일치 검증 |

## 3. 결정 — B. 검증

| # | 항목 | 내용 |
|---|---|---|
| B1 | `emotion_check.py` | 렌더링과 같은 수학(`spatial_spec`/`frame_script`)으로 측정 — 비전 모델 불필요: 피사체 프레임 높이 % → 샷 사이즈 클래스(ECU~EWS), 카메라 피치 → 로우/아이/하이, 다인물 거리·상대 크기 → 지위·친밀, facing 일치. intent 대조 → `pass/fail` + 측정값을 `plate_meta.json`의 `emotion_grammar`에 기록 |
| B2 | 매니페스트·QA 연결 | `previs-v2v-manifest.json`에 intent 전달. 시각 QA가 의도(예: "공포/하이앵글/작은 피사체")를 보며 생성물을 판정한다 |

## 4. 범위 밖 (명시)

- 표정·미세 연기의 프리비즈 표현 — 스틱 마네킹 한계. performance-director의 `emotion_tag`+`facial_action` 소유.
- 시청자 감정 반응 예측 — audience-reaction-qa 소유.
- FrameAtlas 콘텐츠의 무단 벌크 복사 — CC0라도 우리 매트릭스가 이미 더 구조적이다. 원칙·문체 참조만 하고 출처를 남긴다.

## 5. 검증 계획

TDD(실패 테스트 먼저). 순서: A2 → A1/A5 → A3 → A4 → B1 → B2. 각 단계는 해당 테스트 통과가 완료 조건이며, 최종적으로 기존 회귀(preproduction 전체)가 깨지지 않아야 한다.

| 단계 | 검증 |
|---|---|
| A2 | 자연어 비트 쿼리 테스트 세트(공포·기쁨·위압·친밀 등)가 올바른 규칙을 상위에 반환 |
| A1/A5 | 의도적 위반 보드로 check-board 오류 검출, 컬럼 없는 구 보드는 무오류 |
| A3 | intent 있는/없는 명세 모두 파싱·해시 안정, 기존 CAM 테스트 무회귀 |
| A4 | intent 있을 때 컴파일 프롬프트가 `ai_prompt_lead`로 시작, 없을 때 기존과 동일 |
| B1 | 알려진 기하(하이앵글 CU)로 렌더 → 측정이 하이앵글·CU 판정, 의도 불일치 시 fail |
| B2 | 매니페스트에 intent 존재, 포스트 인계 테스트 무회귀 |

## 7. 실전 테스트 후속 개선 (2026-12-12, christmas-naruto-action-test)

실전 15초 액션 프리프로덕션에서 발견된 3가지 주름을 같은 계약 안에서 해소했다.

| # | 개선 | 내용 |
|---|---|---|
| 1 | 세로 크롭 센서폭 경고 | `spatial_spec.analyze`가 `spec_warnings`를 반환. 세로 해상도(h>w)에 `sensor_width_mm >= 30`이면 `sensor_vertical_crop` 경고와 크롭 유도 폭(36mm 풀프레임 세로 크롭 ≈ 11.4mm)을 제시. 가로핏 36mm를 세로에 쓰면 같은 거리·렌즈에서 피사체가 실제보다 훨씬 작게 잡혀 emotion 측정이 전부 어긋난다 — 실전 C02/C05 첫 렌더 fail의 원인 |
| 2 | 리드 사이즈 각색 | `intent_prompt_lead`가 intent의 `target_size`와 리드 선언 사이즈가 다르면 선두 문구만 컷의 사이즈로 교체(`adapt_lead_size`). SG-14 리드가 "Medium shot(MS)…"인데 WS 컷에 그대로 붙던 문제 해소. 문체(앵글·무빙·연출 지시)는 유지 |
| 3 | `critical_frame` | intent에 `"start"|"mid"|"end"|프레임번호`를 선언하면 그 프레임 하나로만 판정. 다가오는 피사체(사쿠라 진입)는 컷 안에서 사이즈가 계속 변하므로 균등 샘플 다수결은 연출을 오판한다. `subject_tracks`(기존 스키마)로 움직임을 실기하면 측정이 궤적을 따라가고, 판정은 결정적 프레임에서만 한다 |

저작 관행: 움직이는 피사체는 `subject_tracks`로 궤적을 심고, 정적 `position`은 구도상 결정적 프레임(보통 종점)에 둔다.

## 승인 기록

| 날짜 | 전이 | 승인자 | 근거 | 비고 |
|---|---|---|---|---|
| 2026-12-12 | (신규) → `draft` | legacy(소급) | 최초 작성 커밋 f4d00d0 | DES-75 §2.4 소급 기록 |
| 2026-12-12 | `draft` → `review` | legacy(소급) | 설계·구현 정합 확인 | DES-75 §2.4 소급 기록 |
| 2026-12-19 | `review` → `approved` | user | 사용자 지시 "남은 작업들을 전부 진행하자"(2026-12-19, 기존 구현 문서 상태·승인 기록 소급 정비) | DES-75 §2.4 소급 |
| 2026-12-12 | `approved` → `active` | legacy(근거 커밋) | 구현 커밋 40fb4bb 및 회귀 테스트 확인 | DES-75 §2.4 소급 기록 |
