# 26 — 2D 애니메이션 제작 계약 (`R-ANIM-2D`)

- 문서 ID: `DES-26` · 상태: `active` · 작성일: 2026-12-01 · 승격일: 2026-12-21 (`DES-82`)
- 진입: [DES-18](18-genre-profile-and-routing.md) 경로 `R-ANIM-2D` (`medium_family=anim_2d`: 2D 애니·스틱맨·컷아웃·스톱모션 계열 기본). `anim_style`(아래 §6의 13종 정규 스타일)을 2D 바이블 프리셋과 스타일 락의 근거로 쓴다.
- 적용 부서: `character-designer`(P2 주도), `performance-director`, `image-prompt-engineer`, `video-prompt-engineer`, `film-editor`, `production-qa`
- **구현 상태: 정식 경로(`implemented`, `medium_gap=false`).** 자동화 도구:
  - 2D 바이블·일관성 린트: [anim2d_bible.py](../../scripts/anim2d_bible.py) (`presets` / `init` / `check`, 코드 `ATD01`–`ATD06`)
  - 스타일 락 크로스워크 전파: `references/genre-crosswalk.yaml` (`by_anim_style`·`by_medium_family.anim_2d`) → `prompt_compile.py` `b2_protected`
  - 매체 인식 프롬프트 조립: [prompt_assemble.py](../../scripts/cp2/prompt_assemble.py) (`02_bible/ANIM2D_BIBLE.json` 수집, 스타일별 `[B1]`, 리미티드 타이밍·3단계 입 모양 플랩 지시 자동 주입)
  - 2D/3D 동작 참조: 보드 `motion_ref` 열 → `refplanner.py`/`prompt_assemble.py` 비디오 슬롯 결속
- **지원 경계:** 라우터와 `stage_bridge.py`는 `R-ANIM-2D`를 `medium_gap=false`로 처리하되, 본 계약 문서는 필수 읽기(`mandatory_read_skills`)로 유지하고 `P2`/`P3`/`P4`/`P6`/`QA4`에서 `anim2d_bible.py check`를 실행한다. 완료 판정은 기계 검증(`ATD01`–`ATD06`) + §4 게이트 사람 확인 및 표준 QAR 증거로 한다.

## 1. 핵심 원칙
2D 애니메이션은 *캐릭터가 컷마다 같은 얼굴이어야* 성립한다. 따라서 **P2에서 `02_bible/ANIM2D_BIBLE.json`과 캐릭터 모델 시트를 잠그고, 이후 모든 생성의 기준 이미지·스타일 락으로 쓴다.** 실사 경로의 "배우 캐스팅" 단계를 이 시트가 대체한다.

## 2. 표준 경로와 다른 점 (변경분만)

| 단계 | 변경 |
|---|---|
| P2 | `anim2d_bible.py init`으로 `02_bible/ANIM2D_BIBLE.json`과 `LOOK.md`에 선화 규칙·채색 모드·색 지정표(`skin`/`hair`/`outfit`/`shadow_tint`)·기본 타이밍(`on twos`/`on threes`)·입 모양 규칙을 고정한다. `CHR`에 **모델 시트**(턴어라운드 정면·측면·후면, 표정 시트 6종 이상, 비율표)를 필수로 넣는다. |
| P3 | `CNT`에 **작화 타이밍 레이어**를 추가한다: 컷마다 홀드 단위(1s/2s/3s 상당), 강조 동작의 프레임 확장, 입 모양 방식. 연기 부서는 과장 규칙(스쿼시·스트레치 허용 범위)을 적는다. |
| P4 | 스토리보드는 *키 포즈* 중심으로 그린다(중간 동작은 영상 모델이 만들 부분임을 표시). |
| P5 | 모델 시트를 참조 이미지로 컷별 키 프레임을 만든다. `genre-crosswalk.yaml`의 `prompt_style_lock` 및 `ANIM2D_BIBLE.json`의 스타일 줄을 `[B1]`·`b2_protected`에 고정하고 실사·3D CGI 셰이더 오염(`ATD05`)을 차단한다. |
| P6 | 영상 프롬프트는 키 프레임→키 프레임 연결을 기본으로 하고, 말하는 컷은 `prompt_assemble.py`가 *단순화 3단계 입 모양 플랩* 지시를 자동 주입해 과도한 3D 립모핑을 방지한다. |
| P7 | 리미티드 애니 리듬(홀드)을 유지하고, 충격 순간에만 임팩트 프레임·집중선을 쓴다. |

## 3. 부서별 요구
- `character-designer`: 모델 시트와 `ANIM2D_BIBLE.json` 없이 P3으로 넘기지 않는다. 시트의 *변경 불가 요소*(머리 모양, 눈 형태, 의상 핵심 요소)를 목록으로 남긴다.
- `performance-director`: 감정 표현은 얼굴 전체보다 *눈·눈썹·입 3요소*로 지정한다(생성 모델이 일관되게 따르기 쉽다 [I]).
- `film-editor`: 대사 컷은 홀드 중심, 액션 컷만 프레임 밀도를 높인다. 카메라 이동은 패럴랙스로 표현한다.

## 4. 게이트
- **P2/P3/P4/P6 (`ATD01`–`ATD06`)**: `02_bible/ANIM2D_BIBLE.json` 스키마(`ATD01`), 스튜디오/작가 IP명 금지(`ATD02`), 선화 규칙·색 지정표(`ATD03`), 타이밍·입 모양 규칙(`ATD04`), 실사/3D CGI 오염 감지(`ATD05`), 패널 선 밀도·채도 일관성(`ATD06`).
- **QA3**: 모델 시트와 각 키 프레임의 *변경 불가 요소* 일치(`ATD06` + 사람 눈 확인). 불일치 컷은 P5 재생성.
- **QA5**: 컷 간 얼굴·의상 일관성, 선화 굵기 변동, 배경 질감 변동. 일관성 실패 컷이 전체의 20%를 넘으면 해당 컷 묶음을 감독에 반환한다.

## 5. 정지 조건과 폴백
- 같은 캐릭터가 3개 컷 연속 시트와 다른 얼굴로 나오면 정지하고 스타일 줄·참조 이미지 구성을 감독이 재검토한다.
- 모델 일관성을 유지하지 못하면 *스틸 + 모션*(`R-HYBRID`, DES-16)으로 낮춘다. 낮춘 사실을 사용자에게 알린다.

## 6. 정규 2D 스타일 프리셋 (13종, 무상표 묘사형 변환 정본)

외부 스튜디오·감독 고유명사(Ghibli, MAPPA, Ufotable, KyoAni, Shinkai 등)는 별칭으로만 수용하고 프롬프트에는 아래 무상표 묘사형 `render_style_lock`으로 변환한다.

| `anim_style` | 채색 모드 | 기본 타이밍 |
|---|---|---|
| `shonen_action` | `high_contrast_cel` | `on_twos_dynamic` |
| `shojo_romance` | `soft_pastel_cel` | `on_twos_soft` |
| `iyashikei_soft` | `watercolor_cel` | `on_threes_gentle` |
| `hand_painted_pastoral` | `gouache_bg_cel` | `on_twos_organic` |
| `chibi_sd` | `flat_pop_cel` | `on_twos_snappy` |
| `noir_graphic` | `ink_spot_duotone` | `on_twos_stark` |
| `korean_webtoon_digital` | `digital_webtoon_cel` | `on_twos_clean` |
| `manga_screentone` | `monochrome_screentone` | `on_threes_panel` |
| `claymation_look` | `tactile_stopmotion` | `stopmotion_12fps` |
| `paper_cut_look` | `layered_cutout` | `stopmotion_12fps` |
| `pixel_art` | `indexed_pixel` | `stepped_8_12fps` |
| `painted_25d` | `painterly_25d` | `on_twos_fluid` |
| `classic_2d_feature` | `theatrical_cel` | `on_twos_classic` |

- **참조 문서(DES-75 §2.2, 2026-12-19):** 연기·타이밍 관행은 [animation-acting.md](../../performance-director/references/animation-acting.md)와 [animation-timing.md](../../film-editor/references/animation-timing.md)에 개념 요약으로 정리되어 있다.

## 승인 기록

| 날짜 | 전이 | 승인자 | 근거 | 비고 |
|---|---|---|---|---|
| 2026-12-01 | (신규) → `draft` | agent(agy) | `R-ANIM-2D` 매체 계약 초안 정의 | |
| 2026-12-21 | `draft` → `review` | agent(agy) | `DES-82`에서 `anim2d_bible.py`(`ATD01`–`ATD06`)·크로스워크 13종·프롬프트 타이밍/입모양 플랩 구현 | |
| 2026-12-21 | `review` → `approved` | user | 사용자 승인("좋아 해야될 작업들을 진행하자. 지금 완성률이 더 필요한것들의 완성도를 올리기 위해 어떤 설계가 필요한지 파악해봐") | |
| 2026-12-21 | `approved` → `active` | agent(agy) | 수용 리포트(`docs/qa/2026-12-21-des82-acceptance-report.md`) 검증 완료 | |
