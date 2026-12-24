# 레퍼런스 영상 분해: flucto 컷·씬 타임라인 분석

레퍼런스 영상이 주어졌을 때 [DES-12 §2](../../docs/design/12-action-direction-contract.md)가 요구하는 "실제 프레임을 열어 분해"를 `flucto` CLI(`flucto --help`에 `analyze prepare|status|merge`가 보이는 버전(1.28.0 이상))로 수행하는 절차다. flucto는 컷 경계·타임코드·움직임을 **측정**하고 타임코드가 찍힌 컷별 시트를 만든다. 시트를 보고 라벨을 쓰는 일은 이 작업을 실행하는 에이전트가 자기 비전 모델로 한다. flucto가 모델을 호출하지 않는다. `flucto --help`에 `analyze prepare`가 없으면 이 문서를 쓰지 말고 기존 수동 분해로 돌아간다.

## 1. 절차

```
flucto analyze prepare <영상|URL> -o <작업폴더> [--allow-download] [--subs 자막.vtt | --sub-lang ko] [--detail 12-20]
#   → 에이전트가 <작업폴더>/labeling-request.json의 instructions를 읽고, 컷별 시트(frames/S001.jpg …)를 직접 열어 보며
#     labels/<batchId>.json을 한 배치씩 쓴다(마지막 배치에서 씬 묶음 제안)
flucto analyze status <작업폴더>
flucto analyze merge  <작업폴더> --export action-shots,prompt-blocks
```

- 이미지를 읽을 수 없는 모델이면 라벨 단계에서 멈추고 사유를 보고한다. 신호 전용 결과(`prepare`+`merge`)만으로 컷 길이·타임코드는 얻는다. 서사·연출 필드를 지어내지 않는다.
- URL은 다운로드 권한을 확인한 뒤에만 `--allow-download`를 쓴다.
- 빠른 액션처럼 컷 안의 순간이 중요한 구간은 `--detail 시작-끝`으로 그 구간 시트를 4fps로 추가한다.
- 카메라 움직임 측정(`cameraMotionMeasured`)은 1.29.0부터 vid.stab 없이도 나온다. vidstab이 든 ffmpeg가 있으면(`FLUCTO_VIDSTAB_FFMPEG` 또는 PATH) 그 측정을 쓰고 `method: "vidstabdetect"`, 없으면 같은 ffmpeg에서 작은 그레이스케일 프레임만 받아 직접 매칭해 `method: "frame-estimate"`로 채운다. 프레임 추정은 더 러프하다(느린 이동은 조금 낮게, 큰 피사체 움직임에 더 흔들린다). 둘 다 실패한 샷만 비어 있고 에이전트 라벨 `cameraMotion`만 남는다. 보고서에는 어느 method였는지 적는다.

## 2. 결과 ↔ video-skills 산출물

| flucto 결과 | 쓰는 곳 | 주의 |
|---|---|---|
| `timeline.md` | BMK/BOR의 근거(컷·씬·시간·연출 요약), BOR "원본 근거" | 라벨은 모두 에이전트 추정값. 근거 표기는 `inferred`로 옮긴다 |
| `action_shots.csv` | [액션 샷 표](../../assistant-director/assets/action-shots-template.csv) 초안. 조연출이 `python3 scripts/action_lint.py --shots`로 검사 | 13개 열 그대로. 값은 초안이며 검수 전에는 레퍼런스의 사실이 아니라 추정 |
| `beats.csv`, 컷의 `beats` | DES-12 §3.4 인과 체인(예비동작>발사>접촉>반응>흔적) | 비트 `t`는 영상 절대 초 |
| `prompt_blocks.md` | 영상 프롬프트 B5 타임라인 블록 초안(DES-12 §7: 카메라 1 + 사건 동사 1–2 + 결과 상태) | 초안. 감정·연출 의도는 블록 밖 DNT로 |
| `dialogue.csv` | 참고용 | DES-12 §9: 레퍼런스 대사는 옮기지 않는다 |
| `timeline.csv` | 분석·통계 | |

## 3. 어휘 대응 (flucto 라벨 → `action_shots.csv` → `action_lint.py`)

flucto 라벨 스키마는 `action_lint.py` 어휘에 맞춰져 있다. 값이 어휘 밖이면 `UNKNOWN`으로 나가고, `UNKNOWN`은 lint에서 `AL00`으로 보고된다. 이것은 **조연출이 채워야 할 빈칸**이라는 신호이며 임의로 채우거나 lint 기준을 낮추지 않는다.

| 열 | 허용 값 | 비고 |
|---|---|---|
| `segment` | `action` `setpiece` `release` | 라벨 `dialogue`는 `release`로 나간다. `establishing`·`other`·빈 값은 `UNKNOWN` |
| `shot_size` | `macro ecu cu mcu ms fs ws ews topdown` | 라벨 `other`는 `UNKNOWN` |
| `angle` | `low eye high top pov ots dutch` | `other`는 `UNKNOWN` |
| `camera_move` | `static track handheld whip push pull orbit crane tilt pan` | `zoom`·`other`는 `UNKNOWN`(timeline.csv에는 남음) |
| `threat_in_frame` | `none shadow part full` | 라벨 `threatInFrame` |
| `beat_role` | `setup attack crisis counter reaction aftermath emotion` | 라벨 `beatRole`(컷 단위). 비트 `role`(anticipation 등)과 다른 어휘 |
| `lineup` | `yes` `no` | 라벨 `lineup` 불리언 |
| `zone`, `screen_dir` | 자유 서술(필수) | 에이전트가 못 본 값은 `UNKNOWN` |
| `cause_chain` | 비트 이벤트를 ` > `로 이음 | `attack`/`counter` 컷은 `>`가 3개 이상(비트 4개 이상)이어야 AL08 통과 |

## 4. 신뢰도·권리

- 모든 라벨은 추정이다(`analysis.json`의 `INFERRED`). ffmpeg 측정(컷 경계 후보·신호·카메라 움직임)은 `OBSERVED`지만 컷 경계도 검출 후보다. 대사는 자막 출처가 확인된 경우 `SOURCE_CONFIRMED`이며 자동 생성 자막이면 그 사실이 표시된다.
- 경계 판정은 `analysis.json`의 `segmentationMode`를 확인한다. `sampled`이면 컷이 아니라 일정 간격 구간이므로 컷 통계를 쓰지 않는다(G-11).
- 인물·의상·고유 개그·로고·대사·음악은 옮기지 않고 메커니즘(콜-리스폰스, 인서트, 깊이 레이어, 2템포, 위치 유지)만 이전한다(DES-12 §9). BOR에는 "차용/변주/고유"를 분리해 쓴다.
- 공개 영상이라도 재사용 권한을 뜻하지 않는다. 다운로드 권한은 BRF의 권리 범위에서 확인한다.

## 5. 한계

컷 안의 움직임은 시트 4–8장의 시간 순서로 추정한 것이다. 접촉 순간의 해부학·손 동작·정확한 카메라 장비는 판정하지 못한다. 중요한 컷은 `--detail`로 다시 보거나 사람이 영상을 직접 본다.

## 6. 조명 4축 역분해 (2026-12-24, 카탈로그 G4)

샷의 조명을 읽을 때는 프로덕션이 조명을 **합성**하는 축과 같은 축으로 **분해**해야 한다 — 그래야 역분석이 생성 제약이 된다(rea-video 유래). 샷 라벨에 `lighting` 객체를 두고 5개 축을 모두 기록한다:

| 축 | 어휘 | 근거 |
|---|---|---|
| `key_direction` | front·front_left·front_right·three_quarter_front·side_left·side_right·back·top·low·multi·unclear | 키 방향 없는 조명 지시는 방향이 결정되지 않는다(CR-003) |
| `shadow_hardness` | hard·medium·medium_hard·soft·soft_pools — **프로덕션 어휘 그대로**(lighting-technique-matrix.csv가 단일 소스) | 같은 어휘로 읽고 써야 분석→생성이 이어진다 |
| `contrast_ratio` | `N:1` 또는 `N:1-M:1` (추정 범위) | 렘브란트 4:1-8:1 같은 프로덕션 범위와 대응 |
| `color_temperature` | warm·neutral·cool·mixed·unclear | |
| `rim` | absent·present·strong·unclear | 인물 분리의 핵심 수단 |

1. 각 축은 `{value, evidence}` 쌍이다. 조명은 눈으로 읽는 것이 바닥이라 `inferred`가 대부분이다 — 측정 가능한 것(예: 색온도 추정)만 `observed`.
2. `unclear`는 오류가 아니라 **정직한 값**이다. 어중간한 라벨보다 unclear가 낫다 — 표시 없는 추측만이 분석을 오염시킨다. unclear가 많은 샷은 `--detail` 재열람 대상이다.
3. 검증은 `video-preproduction-skills/scripts/lighting_reverse_check.py`가 LRA-01~LRA-07로 수행한다.
