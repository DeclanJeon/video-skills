# AI 생성 리얼리즘 결함 목록 (RLM)

테이크 검수에서 **AI 생성 특유의 결함**을 같은 코드로 부르기 위한 목록이다. 연속성·연기·음향 결함은 [QA 계약](../../docs/design/04-qa-handoff.md)의 기존 항목을 쓰고, 이 문서는 그 위에 얹는다.

근거 등급: 아래 판정 기준은 제작 실무자들의 공개 사례를 정리한 **2차 주장**이며, 자체 실험(`EXP-*`)으로 검증되기 전에는 QA4에서 `warn` 등급으로 적용한다.

## 코드

| 코드 | 관측 | 판정 |
|---|---|---|
| `rlm_form_break` | 손가락 수·관절 이상, 소품 융합·관통, 옷자락·머리카락 접힘 붕괴 | 얼굴·손이 화면 주제면 **reject**. 배경 소품이면 conditional(가림·크롭 근거 필요) |
| `rlm_text_garbled` | 간판·문서·화면 속 글자 변형·중복 | 서사 정보를 담으면 **reject**. 비정보 배경이면 conditional |
| `rlm_skin_plastic` | 왁스 질감, 모공 소실, 하이라이트 번짐 | conditional(그레인·텍스처 후반 처리 근거가 있을 때만) |
| `rlm_motion_smear` | 빠른 무빙에서 사지·배경 늘어짐, 프레임 간 형태 붕괴 | **재생성 우선**, 후반 대체 불가 |
| `rlm_expression_frozen` | 대사·사건 중 미세표정 정지, 시선 고정 | 감정 비트가 걸린 컷은 **reject** |
| `rlm_expression_mismatch` | 표정 극성이 씬 감정·강도(`intensity >= 3`, 공포·위협·분노)와 정반대(예: 공성전 중 따뜻한 미소) | **reject** (conditional 허용 금지) |
| `rlm_headroom_cropped` | 인물 대사·감정 컷에서 머리 상단 또는 목 위 전체가 프레임 밖으로 잘림 | **reject** (conditional 허용 금지) |
| `rlm_light_flip` | 인접 컷에서 키라이트 방향·색온도 반전 | **reject** (연속성 결함으로 승격) |
| `rlm_bg_artifact` | 배경 인물 융합, 원근 붕괴, 반복 패턴, 잘못된 그림자 | 주제 집중 컷이면 conditional |
| `rlm_hand_tool_fusion` | 손가락·장갑과 도구/소품이 융합되거나 파지 위치가 컷 도중 점프 | POV 주제 컷이면 **reject** (conditional 금지) |
| `rlm_commercial_gloss` | `O-POV-MASTERY`/`O-ANTI-AD` 요청인데 스튜디오 림라이트·과광택·CF 모델 미소·슬로모션 혼입 | **reject** (`warn` 등급) |
| `rlm_slop_generic` | 작업 인과와 무관한 추상 B-roll·의미 없는 시네마틱 팬·과장 AI 나레이션 혼입 | **reject** (`warn` 등급) |
| `rlm_anachronism` | 시대 고증 위반 타 문화권·현대 소품/건축(예: 조선 인쇄 장면에 서양 나사 압착기, 고딕 대성당) 또는 역사 다큐 내 유치한 마법 반짝이 혼입 | `O-HIST-STORYBOOK`/`historical` **reject** (`warn` 등급) |
| `rlm_duplicate_actor` | 동일 인물이 한 프레임의 전경과 배경에 중복 출현 | **reject** (conditional 금지, `warn` 등급) |

## 사용 규칙

1. 결함은 요구 ID와 프레임 locator에 묶어 `reported_defects`에 코드로 적는다. "AI 같음" 같은 서술만으로 반환하지 않는다.
2. face/hand 주제 컷의 `rlm_form_break`·`rlm_hand_tool_fusion`·`rlm_duplicate_actor`·`rlm_expression_frozen`·`rlm_expression_mismatch`·`rlm_headroom_cropped`·`rlm_light_flip`은 **conditional 허용 금지**다(가림·재생성·구도 변경만 인정).
3. `rlm_skin_plastic`·`rlm_bg_artifact`는 후반 수정 근거(담당·방법·수락)가 있으면 conditional로 넘길 수 있다.
4. 같은 코드가 **연속 2테이크**에서 반복되면 프롬프트 수정이 아니라 참조 시트·구도·길이 예산을 바꾸도록 총괄에 보고한다.
5. 코드 판정에는 전구간 재생 증거가 필요하다. 프레임 1장 판독으로 reject를 확정하지 않는다.

## 다른 문서와의 경계

- 음향 결함(`voice_drift`·`unwanted_bgm`·`unwanted_speech`)은 QA 계약이 정본이다.
- 컷 간 상태 계승(위치·자세·소품)은 `continuity-reviewer`가 판정한다. 이 목록은 **한 컷 안의 생성 아티팩트**만 다룬다.

## 기계 불일치(`dir_*`)와 RLM 코드의 관계 (DES-61 D5)

`scripts/direction_observe.py`·`direction_compare.py`가 만드는 `dir_*`는 **체크리스트 입력**이지 결함이 아니다. 모든 코드는 `warning`/`info`이고 기계 reject는 없다(측정 임계는 `tolerance_basis: uncalibrated`). 리뷰어가 테이크를 **직접 시청해 확인한 경우에만** 아래 RLM 코드로 승격해 `reported_defects`에 적는다(`direction_compare.promote_to_rlm`은 `viewed`·`confirmed`·`reviewer` 없이는 거부).

| `dir_*` | 승격 가능한 RLM | 비고 |
|---|---|---|
| `dir_expression_polarity` | `rlm_expression_mismatch` | 표정 극성 측정은 백엔드가 있을 때만(없으면 `dir_unmeasured`) |
| `dir_expression_frozen` | `rlm_expression_frozen` | 임계 미보정 |
| `dir_light_side`, `dir_light_flip` | `rlm_light_flip` | 얼굴이 아닌 장면 휘도 기울기 대리 지표 |
| `dir_temp_band`, `dir_temp_jump`, `dir_sound_arousal` | 없음 | 참고용(회색세계 추정, 활동 대리 지표) |
| `dir_env_state` | 없음 | 날씨·젖음은 시청으로만 확인 |
| `dir_unmeasured` | 없음 | **PASS가 아니다**: 사람이 직접 확인 |
