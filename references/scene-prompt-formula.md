# 씬 프롬프트 공식 (FrameAtlas 코퍼스 분석)

`P6` 제출문은 아래 도구로 만든다.

```bash
python3 video-preproduction-skills/scripts/scene_prompt_compile.py --project <ROOT> [--model ID] [--host newtake]
```

모델 카드(DES-93)를 읽어 **클립 나누기 → 참조 고르기 → 방식별 작성 → 검사** 순서로 처리한다. 태그·대사·효과음 문법과 길이·참조 장수는 모델마다 다르므로 손으로 옮겨 적지 않는다. 입력은 보드 `index.csv`, `SCR.md`의 `meta:`와 `speech-timing`, `02_bible`, `05_sheet`, `06_prompt/scene-direction.json`(형식은 스크립트 상단)이다. `ERROR`(제원·벤더 한도·싱크 위반)가 있으면 아무것도 쓰지 않는다. `WARN`(권장·제작자 경험·미검증 문법)은 읽고 판단한다. `prompt_assemble.py`의 8블록 IR은 감사 문서이며 `prompt_lint.py`는 이 산출물을 검사하지 않는다.

아래 순서·필수 요소는 컴파일러의 공통 뼈대다.

## 근거
FrameAtlas(`https://frameatlas.ponslink.com/sources/entries.json`, `prompt-only.json`)에서 `publishedAt` 2026-11~12인 4,733개를 정규식으로 구조 분석하고 Seedance 액션·HappyWan 표본 12개를 정독했다. 빈도는 관찰값이며 품질 인과의 증명이 아니다.

| 특징 (%) | 전체 | Seedance 2.5+ | Wan/HappyWan | Seedance 액션 |
|---|---|---|---|---|
| 중앙 길이(자) | 2070 | 4072 | 2492 | 4057 |
| 참조 역할 지정 | 63 | 79 | 64 | 88 |
| 시간 코드 | 43 | 62 | 51 | 56 |
| 섹션 제목 | 41 | 63 | 49 | 65 |
| 카메라 무빙 | 62 | 78 | 63 | 85 |
| 표정·시선 | 67 | 78 | 72 | 87 |
| 사운드 | 71 | 90 | 70 | 88 |
| 음악 배제 명시 | 32 | 53 | 36 | 55 |

## 순서
`[FORMAT]` → `[CONTINUITY IN]` 직전 상태 → `[REFERENCE ROLES]` Image N마다 가져올 것/무시할 것 → `[CAST LOCK]` 이 클립 등장 개체만 → `[SPACE & LIGHT]` 축·광원 → `[SHOTS]` → `[END FRAME]` 다음 클립이 이어받을 상태 → `[AUDIO]` 환경음·대사 규칙·음악 배제 → `[DO NOT]`

## SHOT 필수 요소
`SHOT n | 시작–끝s | 컷ID` 아래에 `카메라:`(샷 크기·각도·렌즈·무빙 1종) / `행동:`(주어·동작·결과) / `연기:`(표정·시선·호흡) / `SFX:`(화면 동작과 같은 프레임) / `대사 Dnnn [시작–끝s] 화자(속도, 톤, 화면 안/밖): "원문"` / 키프레임 `Image N`.

- 타격은 예비 동작 → 접촉 → 반동·파편으로 나눈다. 참조 패널은 "구도 참고, 그 자세로 정지하지 않음"으로 적는다.
- 1초 미만 컷은 앞 SHOT에 묶는다.
- 대사 원문과 시각은 `SCR.md` `speech-timing`에서 자동으로 가져온다. 손으로 옮겨 적지 않는다.
- 참조는 그 클립에 나오는 인물·의상·장소·소품·패널만 붙인다. Seedance는 이미지 10장 상한.
- 옛 `payload.json`·`refplan.json`은 도구가 `06_prompt/_stale/`로 옮긴다.
