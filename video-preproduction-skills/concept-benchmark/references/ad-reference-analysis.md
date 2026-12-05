# 광고 레퍼런스 분석 절차 (DES-40 근거 수집용)

[flucto 컷·씬 타임라인 분석](flucto-shot-analysis.md)에 광고 지표와 초 단위 격자를 더한 절차다. 48편 분석(`ad-kb/`)을 만든 방법이며 라벨은 에이전트 추정이다.

## 1. 준비 (Flucto 마지막 프레임 오류 우회)
`flucto analyze prepare`가 컨택트 시트에 마지막 프레임 이후 시각을 요청해 `ffmpeg contact sheet failed with exit code 234`로 실패하는 영상이 있다(관측 45/48). 원본은 두고 임시 사본을 분석한다:
```bash
ffmpeg -nostdin -i ref.mp4 -vf "tpad=stop_mode=clone:stop_duration=1" -an -c:v libx264 -crf 16 -pix_fmt yuv420p /tmp/padded/ref.mp4
flucto analyze prepare /tmp/padded/ref.mp4 -o job/ref --batch-size 10 --json
```
문서·지표에서는 마지막 샷 길이를 원본 길이로 보정한다. 반복 루프에서 ffmpeg는 `-nostdin`과 `</dev/null`이 필요하다(stdin을 읽어 루프가 깨짐).

## 2. 컷 검출 보강
Flucto는 0.35s 미만 컷을 병합하고 모핑·디졸브·플래시를 놓친다. ffmpeg `select='gt(scene,0.22)'`로 `cuts_auto.json`을 만들고 `effective_cuts = max(자동 컷, 샷-1)`로 ASL을 계산한다. 샷당 컷이 거의 없는 영상은 모핑/원컷(A8)으로 분류하고 3초 간격 프레임으로 `beats`를 수동 기록한다.

## 3. 라벨링
시트를 직접 열람(외부 비전 API 금지). 샷당 최대 3타일로 크기·앵글·카메라·전환·기법·내용·기능을 적고 `labels/Bxxx.json`을 쓴다. 라벨 어휘 밖의 카메라 무브(`dolly` 등)는 스키마 오류이므로 `track`을 쓴다. 매 배치마다 `flucto analyze status`를 확인한다.

## 4. 광고 지표 (영상별)
| 지표 | 정의 |
|---|---|
| ASL, <1s 비율, 클로즈/와이드 | 유효 컷 기준 / 크기 라벨 기준 |
| 제품 첫 노출, 브랜드 첫 노출, 클로징 시작 | 직접 시청 기록(±1s). 제품 비노출·브랜드 비노출은 `null` |
| 본문 곡선 | 클로징 제외 3등분 컷 밀도: 가속(×1.2↑)·평탄·감속(×0.8↓) |
| 첫 3초 컷 수 | 컷 시각 합집합 |
| 초 단위 격자 | 각 초에 걸친 샷·컷 시각·내용·음량(dB) |

## 5. 한계
오디오 내용·생성 도구 미분석, 샷당 3타일 열람, 제품/브랜드 시각 수동 기록, 컷 검출 하드컷 위주, 표본 편향. 규칙화는 `warn` 등급으로만 한다(DES-28 §2).
