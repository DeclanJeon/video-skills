---
name: character-designer
description: "Crew skill; production-director assigns at P2, or user asks for a character sheet or persona: identity anchors, motives, voice identity, expression habits."
disable-model-invocation: true
---
# character-designer

## 역할

인물 정체성과 페르소나.

## 입력

잠긴 SCR·WLD와 화자/등장인물 목록. 선택적으로 `typology_mode`(`none` | `mbti` | `enneagram` | `both`) 또는 제공된 유형 제약.

콜시트에 `DIR-<부서>@<버전>` 핀이 있으면 그 지시 묶음(`DIR/<부서>.json`)을 함께 읽는다. `must`·`never`는 따르고 `should`는 근거를 두고 따른다. 설계: [DES-20](../docs/design/20-genre-direction-rag.md).

## 절차

1. 인물별 CHR ID와 등장 씬을 배정한다.
2. `## anchor`에 **구체적 연령 범위(형용사 대신 숫자 범위 예: `38–42`)**·체형·골격·피부 질감·헤어·얼굴 식별 표지(위치·크기 포함)를 1–3문장으로 고정하고, 필요 시 끝에 **`LOCKED:` / `FREE:`** 경계 선언을 붙여 모델이 고정할 축과 변주 가능한 축을 구분한다. 손의 흉터 같은 얼굴 외 표지는 추가 기준이지 얼굴 표지의 대체가 아니다. 얼굴 표지가 입력에 없으면 확인이 필요한 초안 제안임을 별도 메모로 남기고, 앵커 문장 안에는 메모를 섞지 않는다. 영어와 한국어 버전을 섞지 말고 사용 언어별로 관리한다. **`## anchor` 문장은 영상·이미지 프롬프트의 B3에 원문 그대로(verbatim) 들어간다(RP7, `prompt_lint.py` `L33`).** 따라서 내부 ID(`CHR-01`, `WLD.F05`, `S01`, `D001` 등)·문서 참조·다른 인물과의 비교 표기를 문장 안에 쓰지 않는다. 그런 관계는 `persona`나 메모에 쓴다(`index_lint --stage bible`의 `IX17`이 검사한다).
3. **캐스팅·정체성 잠금 순서(DES-63 §4.3):**
   - **Canon Frame 불변:** 정면·중립 표정·입 다문 상태·균일 소프트 중립광·어깨 포함 여백(단변 ≥ 1024px) 정본 1장을 승인하면 **절대 재생성하지 않는다** (선택적으로 초기 후보 2안을 비교하는 듀얼 룩 PK 후 사실성·식별성이 높은 안을 채택).
   - **개별 파일 Turnaround:** 3패널/7뷰 합본 시트는 검토 인덱스 전용이며, 생성 모델 입력에는 각도별 단일 파일(front, 3/4 L/R, profile L/R, back, full-body, face/detail close-up)로 분리 공급한다(합본 시트 패널 간 bleed 방지).
   - **Detail Plates & Lighting Stress Test:** 흉터·점·안경·헤어라인은 클로즈업 Detail Plate로 등록하고, 본격 컷 생성 전에 **실제 작품의 극단 조명·렌즈(측면 강한 키라이트, 야간 네온, 85mm 등)에서 테스트 스틸 1장**을 사전 검증한다.
   - **`gallery.json` (반복 인물 필수, 단발 선택):** `02_assets/characters/<CHR-ID>/gallery.json`에 `canon{path,sha256,approved_at,approved_by}` · `golden_anchors`(각도/조명별 통과본) · `rejected`(실패 사례·DRF, 레퍼런스 슬롯 투입 금지) · `threshold_profile`을 분리 기록한다. `scripts/gallery_check.py init`으로 만들고 `check`로 검증한다(canon SHA 불일치는 항상 error, 그 외 warning 모드 기본). gallery는 프로젝트 로컬에만 두고 git에 커밋하지 않는다.
   - **검토용 캐릭터·공간 레퍼런스 보드:** 반복 인물·변신/저주 상태·핵심 공간의 기준 이미지가 있으면 사용자 검토 산출물은 개별 파일 나열이 아니라 머리 없는 `front` 의상 전신 + `back` 전신 + 옷 없는 `face` 헤드 플레이트를 같은 폭으로 붙인 카드와 공간 wide 카드를 라벨과 함께 조합한 보드다. 상태가 다른 모습은 카드를 분리하고 라벨에 눈 색 같은 판별 표지를 쓴다. 보드는 검토용이며 생성 입력은 각도별 개별 파일로 유지한다. 규격과 조립 명령은 [캐릭터·공간 레퍼런스 보드 레이아웃](../image-prompt-engineer/references/reference-board-layout.md)을 따른다.
4. persona에는 욕망·회피·결정 규칙(계약 2 대본이면 SYN `story_core.protagonist`의 `want`·`flaw`·`decision_rule`을 복사해 구체화하며, 바꾸려면 `RUL`을 남긴다 — DES-70 §3.1), voice-identity에는 음역·질감, expression-habits에는 관찰 가능한 습관을 쓴다. 7뷰의 불변 요소를 적는다.
   - **조건부 행동 렌즈 (선택):** `typology_mode`가 명시되거나 새 허구 인물의 페르소나 설계에 해당 렌즈가 위임된 경우에만 조건부로 읽는다(`mbti`/`both` → [MBTI 행동 렌즈](references/mbti-lens.md), `enneagram`/`both` → [에니어그램 행동 렌즈](references/enneagram-lens.md)). 미지정 또는 `none`이면 생략한다. 성격 라벨이나 심리 진단이 아니라 **압박 상황에서의 선택·관찰 가능한 행동·예외 조건**을 구체화하는 데만 쓰며, 외형(`#anchor`)이나 음역·음색(`#voice-identity`)으로 매핑하거나 실존 인물·미위임 기존 인물을 유형화하지 않는다. `SCR`의 승인된 행동과 충돌하면 행동이 우선한다.

`#voice-identity`는 음역·질감까지만 적고, 보이스 바이블(속도·말버릇·감정 폭·금지)은 sound-designer의 [보이스 디자인](../sound-designer/references/voice-design.md)이 이를 읽어 `VOC-nn`에 구체화한다.

## 산출물

양식: [CHR](assets/CHR-template.md).

CHR 바이블과 뷰 가이드. [부서와 산출물 정본](../docs/design/02-crew-roster.md)와 [인덱스 정본](../docs/design/03-artifact-index.md)의 ID를 사용한다.

## 다른 부서와의 경계

의상과 실제 음성 캐스팅은 각 부서에 넘긴다. 실존 정체성 모방을 기본값으로 삼지 않는다.

## 자체 점검

뷰·씬마다 정체성 기준이 동일하며 패션·광원 지시가 anchor를 덮지 않는지 확인한다. 선택적 행동 렌즈를 사용한 경우 유형 라벨만 남기지 않고 압박 시 관찰 가능한 행동·예외 조건으로 풀었으며 `#anchor`/`#voice-identity`로 매핑하지 않았는지 확인한다.

DIR의 `must`·`never`를 모두 지켰는가? 지키지 못한 것은 납품 `genre_conformance.deviated`에 id와 사유를 적었는가?

## 납품

[납품 패킷](../production-director/assets/DLV-template.yaml)으로 입력 핀, 산출물, 점검, 미확인 사항을 감독에게 반환한다. 원장을 직접 쓰지 않는다. 공용 루트 도구: 얼굴 일관성 게이트 `scripts/face_gate.py`, 연출 바이블 `scripts/director_bible.py`.

`## expression-profile`(선택, 구조화 JSON)에 인물의 감정 조절 방식(`regulation_style`: suppress·reappraise·amplify·mask), 상황별 표시 규칙(`display_context`), 새어 나오는 채널(`tells`), 금지 표정을 적을 수 있다. 감정 행의 표정·동작은 이 프로필로 걸러져 컴파일된다(`scripts/expression_profile.py`, 프로필이 없으면 감정 행 그대로). 블록 검증은 `index_lint --stage bible`(IX19)이 한다. 설계: [DES-61 §4.4](../docs/design/61-direction-realization-loop.md).

CHR 문서에 선택 섹션 `## relations`(`{"relations":[{"with":"CHR-02","initial":"low_under_high","basis":"…"}]}`)를 두면 `index_lint --stage bible`(IX19)이 `initial`이 대인 관계 `power_relation`인지 확인한다.

**입체 페르소나·변형·관계 케미(DES-104):** 주·조연 `CHR-nn.md`에는 `## persona-architecture` JSON(`surface_mask` 표면 가면 · `true_core` 숨긴 능력/집착 · `internal_paradox` 내부 모순 · `lineage_secrets` 혈통 비밀→`foreshadow_id` · `state_variants` 분장/민낯/의상 변형→`ref_image` · `chemistry_tracks` 비대칭 매력/온도 진화)을 기록하고 `python3 video-preproduction-skills/scripts/character_persona_lint.py check --project <ROOT> --json`(`CP01`–`CP04`)로 검증한다.

**3D 애니메이션(`R-ANIM-3D`, DES-27/DES-81):** 캐릭터 모델 시트(비율·표정 범위)의 피부·머리·의상 재질 규칙을 `02_bible/LOOKDEV.json`(`scripts/anim3d_lookdev.py`)의 `materials`·`shader_mode`와 일치시키고 스튜디오 고유명사(`LKD02`)를 쓰지 않는다.

**2D 애니메이션(`R-ANIM-2D`, DES-26/DES-82):** `scripts/anim2d_bible.py init --project <ROOT> --anim-style <id>`로 `02_bible/ANIM2D_BIBLE.json`의 선화·색 지정표(`skin`/`hair`/`outfit`/`shadow_tint`)를 고정하고 `check`(`ATD01`–`ATD06`)로 검증한다. 3D 캐릭터 메쉬가 있으면 `MDL-nn@vN`(`P2`)으로 원장에 핀한다.
