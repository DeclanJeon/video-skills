# DES-49 — 참조 자료 플래너 (테이크·모델 한도 기반 레퍼런스 선택)

- 상태: `active`

프리프로덕션이 만든 자료(대본·콘티·보드·스토리보드 시트 패널·인물·장소·음성)가 영상 생성 때 **누락 없이, 모델 한도 안에서 가장 효율적으로** 전달되게 하는 설계. DES-37(레퍼런스 플랜)은 "결정이 있는지"를 검사하고, DES-49는 "무엇을 고를지"를 계산한다.

## 흐름

1. **한도 확인(모델 사실)**: `06_prompt/model-facts/<model>.json`의 `mode_reference_caps[mode]`(검증 상태만 사용)와 프롬프트 글자 한도(DES-47). 한도가 검증되지 않으면 계획을 만들지 않는다(`refplan_build` exit 3).
2. **필수 자료**: 보드 행의 `characters_visible`(화면 시간 순)·`location`·고정 의상·네이티브 대사 화자(`has_speech=true`, `cut_audio_path=native`, 첫 발화 순)를 레퍼런스로 먼저 배정한다. 잠금 자료(CHR/LOC)는 다운그레이드하지 않으며, 한도에 안 맞으면 `PlanError`로 GEN 분할을 요구한다(exit 1).
3. **스토리보드 패널**: 남은 이미지 슬롯(한도 − 필수 − 예비 1)과 프롬프트 슬롯 줄 예산(`--slot-chars-budget`, 줄당 ~85자(압축 줄 기준))에서 점수 순으로 고른다. 점수 = 컷 길이 비중 + 오프닝/클로징 + 샷 크기 변화 + 새 인물 + 카메라 움직임 + 다인 블로킹 + 발화. 패널은 `storyboard_ref` 역할로 `composition`(구도·포즈·카메라)만 가져오고 `identity`·`face`·`costume`·`color`·`text`는 제외한다. 얼굴·의상은 전용 레퍼런스가 정한다.
4. **결정 기록**: 테이크의 모든 패널이 `panel_plan`에 `reference | dropped | not_applicable`(+사유)로 남는다.
5. **제출 순서 동결**: `uploads`(이미지→오디오, 슬롯 순, 경로)가 refplan에 들어가 동결 해시에 포함된다. 제출기는 이 목록만 따른다(`refplan_build --print-uploads`).

## 패널 의상 일치(파일럿 근거)

프롬프트의 "의상은 무시" 지시는 패널의 옷이 따라오는 것을 막지 못한다(EP02 파일럿 2: 흰 셔츠 정본인 다나가 패널의 회색 유니폼으로 생성됨). 그래서 플래너는 지시에 기대지 않고 **후보에서 제외**한다.

- 카탈로그 `costume_mismatch_default`: 시트 전체에서 정본 의상과 다르게 그려진 인물. 그 인물이 보이는 패널은 `dropped`(+`costume_conflict`, 사유 기록).
- 카탈로그 `panel_conformance{panel:{costume_mismatch:[...]}}`: 패널별 예외(빈 목록 = 일치).
- 카탈로그 `panels_disabled: 사유`: 이번 계획에서 패널을 쓰지 않는다. 모든 패널에 그 사유가 남는다.
- RP8: `costume_conflict`가 있는 패널을 reference로 결정하면 차단.

## 검사

| 코드 | 내용 |
|---|---|
| RP8 | 보드에 패널이 있으면 `panel_plan`이 모든 패널을 결정해야 한다. dropped는 사유 필수, reference는 같은 자산의 `storyboard_ref` 요소가 있어야 한다. `storyboard_ref`는 `composition`을 가져오고 `identity/face/costume`을 가져오면 안 된다. |
| RP9 | `uploads`가 있으면 슬롯 계획과 일치(중복·누락·순서 바뀜 불가), 슬롯 번호는 모달리티별 1..n 연속, 파일 존재. |

## 입력 형식

- `06_prompt/reference-catalog.json`: `assets[]`(asset, element, kind, role, subject, imports, excludes, design, path), `elements[]`(텍스트 앵커·model_native·not_applicable 통과 행, 선택 `subjects`), `panel_blocklist{panel: 사유}`.
- 패널 파일: `05_sheet/SHT-*.cells.json`의 셀 → `REF-panel-<panel>`로 원장에 등록(`--register`).

## 모델별 분기

- r2v(이미지 N장): 위 흐름 그대로.
- i2v(이미지 2장 이하): 필수 자료가 한도를 넘으면 GEN 분할 요구, 패널은 시작 프레임 방식(DES-13)이 우선.
- 참조 이미지 미지원 모델: 한도 0 → 모든 자료는 텍스트 앵커, 패널은 전부 dropped(사유 기록).

## 승인 기록

| 날짜 | 전이 | 승인자 | 근거 | 비고 |
|---|---|---|---|---|
| 2026-12-10 | (신규) → `draft` | legacy(소급) | 최초 작성 커밋 1960560 | DES-75 §2.4 소급 기록 |
| 2026-12-10 | `draft` → `review` | legacy(소급) | 설계·구현 정합 확인 | DES-75 §2.4 소급 기록 |
| 2026-12-19 | `review` → `approved` | user | 사용자 지시 "남은 작업들을 전부 진행하자"(2026-12-19, 기존 구현 문서 상태·승인 기록 소급 정비) | DES-75 §2.4 소급 |
| 2026-12-10 | `approved` → `active` | legacy(근거 커밋) | 구현 커밋 8ab8cc7 및 회귀 테스트 확인 | DES-75 §2.4 소급 기록 |
