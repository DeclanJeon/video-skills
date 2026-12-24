# 씬 프롬프트 공식 (FrameAtlas 코퍼스 분석)

`P6` 제출문은 아래 도구로 만든다. `prompt_assemble.py`의 8블록 IR은 감사 문서이고, 모델 예산에 맞춰 압축하면 컷 행동이 빠질 수 있다(빠지면 `warnings`에 표시된다).

```bash
python3 video-preproduction-skills/scripts/scene_prompt_compile.py --project <ROOT>
```

입력은 보드 `index.csv`(컷·시간·`gen` 묶음·대사·패널), `SCR.md`의 `meta:`와 `speech-timing`, `02_bible`, `05_sheet`, 그리고 `06_prompt/scene-direction.json`(컷별 `camera`·`action`·`performance`·`sfx`, GEN별 `handoff`·`space`·`end`·`ban`; 형식은 스크립트 상단 설명). 컷 지시 누락, 대사 불일치·클립 밖 대사, 참조 파일 누락, 길이 초과가 하나라도 있으면 아무것도 쓰지 않는다. `prompt_lint.py`(8블록 전용)는 이 산출물을 검사하지 않는다.

2026-12 EP02에서 조립기의 원인은 세 가지였고 수정했다: 보드 `note`·콘티 `## 컷 / - 내용:` 미인식, 백틱으로 감싼 사운드 ID 누락, 규칙 ID의 리듬 문구 누출.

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
