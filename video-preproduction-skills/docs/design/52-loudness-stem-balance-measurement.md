# 52 — 라우드니스 stem 균형·LRA 측정

- 문서 ID: `DES-52` · 상태: `draft` (2026-12-11). 최종 라우드니스 판정 정본은 포스트의 `verify_loudness`(통합 LUFS·true peak)이며, 이 문서는 그것이 못 잡는 두 실패를 보완하는 **측정** 계약이다.

## 1. 목적

기존 `measure_loudness`/`verify_loudness`는 최종 믹스의 통합 LUFS와 true peak만 본다. 이 측정만으로는 두 가지 흔한 실패를 잡지 못한다.

1. **음악이 대사를 파묻음** — 음악이 커도 통합 LUFS가 목표에 맞으면 통과한다. 숏폼에서 가장 흔한 음향 실패(폰 스피커에서 대사 묻힘)가 수동 청취에만 의존한다.
2. **구간별 들쑥날쑥** — 통합값은 전체 평균이므로 클립 간·구간 간 편차가 커도 통과한다.

## 2. 측정

```bash
python3 scripts/loudness_balance_check.py \
  --dx <대사 스템 wav> [--mx <음악 스템 wav>] [--mix <최종 믹스>] \
  [--min-dialogue-headroom-lu 6] [--json]
```

- 각 입력을 ffmpeg `ebur128=peak=true`로 독립 디코드해 통합 LUFS·true peak·**LRA**를 읽는다.
- stem 비교: `mx_integrated - dx_integrated`가 headroom이다. EBU R128 게이팅이 무음 구간을 빼므로 음악이 일부 구간에만 있어도 비교가 유효하다.
- `--mix`가 있으면 최종 믹스의 LRA를 함께 보고한다.

## 3. 판정 기준과 근거의 정직성

| 항목 | 기본값 | 근거 |
|---|---|---|
| 대사 headroom | MX가 DX보다 **최소 6 LU** 낮을 것 | 표준 문서 근거 **없음** — 방송 관행(음악-대사 8~15 LU)에서 보수적으로 잡은 공학 기본값. 프로젝트가 명시하면 그 값이 우선한다. 표준 출처가 확인되면 이 표를 고친다 |
| 최종 LRA | 측정·보고만 | 숏폼 적정 LRA에 대한 확인된 표준이 없다. 프로젝트가 명시한 경우에만 판정하고, 아니면 경고 없이 값만 남긴다 |

`loudness-targets.md`의 불변식을 여기에도 적용한다: **출처 없는 수치를 플랫폼 목표로 둘 수 없고, 기본값은 기본값이라고 밝힌다.**

## 4. 실행 위치

- `sound-editor-mixer`가 DX/MX 스템이 존재하는 프로젝트의 믹스 단계에서 실행한다(스킬 문서 명령 배선).
- stem이 없는 프로젝트(단일 native 믹스다운)에는 적용하지 않는다 — stem을 임의로 분해해 만들지 않는다(기존 규칙: stereo mux를 DX/MX로 바꿔 부르지 않는다).
- 이 측정은 사람 전구간 청취를 **대체하지 않는다**. 측정 통과는 청취 면제가 아니다.

## 5. 비범위

- 플랫폼 정규화 결과 예측(YouTube 등이 재생 시 무엇을 하는지는 플랫폼 소유)
- dialogue-gated loudness(방송용 대사 게이팅 측정) — DX 스템 직접 측정이 그 역할을 대신한다
- 폰 스피커 시뮬레이션(협대역 재생 명료도) — 별도 hardening 과제로 남긴다

## 6. 미래 통합

v1은 독립 스크립트다. `postproduction.loudness_models.LoudnessMeasurement`에 LRA를 추가하고 스키마 카탈로그를 재생성하는 깊은 통합은 `cue-sheet` 스키마 재생성 비용이 따르므로 별도 결정으로 남긴다.
