# take-observations-v1

`scripts/direction_observe.py`가 한 테이크(영상 파일)에 대해 쓰는 관측 파일 형식. 측정기는 읽기 전용이며 테이크를 수정하지 않는다(DES-61 D4).

```json
{"schema": "take-observations-v1", "video": "S01-C03_take2.mp4",
 "observers": {
  "light": [{"metric": "key_side", "value": "left", "unit": "label", "method": "...", "confidence_of_measure": "low", "frames_used": 8, "asymmetry": 0.31}],
  "sound": [{"metric": "dialogue_headroom_lu", "value": null, "status": "unmeasured", "reason": "needs real DX and MX stems (a finished mix is never split)"}]}}
```

## 필드
- `metric`, `value`, `unit`, `method`, `confidence_of_measure`(`low|medium|high`), `frames_used`.
- **측정 불가·실패는 `value: null` + `status: "unmeasured"` + `reason`** 이다. 도구 부재, 얼굴·오디오 없음, 예외, 파일 없음 모두 같은 형태이며 값을 쓰지 않는다. `unmeasured`는 PASS가 아니다(D5가 `dir_unmeasured`로 사람 확인을 요구).

## 측정기와 지표
| 측정기 | 지표 | 한계 |
|---|---|---|
| `light` | `key_side`(left/right/front), `contrast_ratio_est`, `backlight_est` | 얼굴 검출기가 없어 **장면 휘도 기울기**를 쓴다(대리 지표, `low`). `front`는 정면뿐 아니라 뒤·위 키도 포함 |
| `color` | `temp_rb`(기존 `color_grade measure`와 같은 R−B), `temp_K_est`(회색세계 McCamy 추정, `kind: estimate`), `meanY`, `saturation_pct` | 인접 컷의 **상대 비교**용(`compare_adjacent`). 절대 켈빈 아님 |
| `sound` | `arousal_proxy`, `brightness_proxy`, `dialogue_headroom_lu` | **valence(극성)는 출력하지 않는다.** 활성도 대리 지표일 뿐 감정이 아님. 헤드룸은 실제 DX/MX 스템이 있을 때만(DES-52) |
| `roomtone` | `roomtone_distance`(경계별) | `cut_times` 필요, 조용한 프레임의 스펙트럼 포락 거리 |
| `expression` | `expression_polarity`, `expression_amplitude`, `expression_frozen` | 백엔드 플러그인 전용. 도구 미설치·미승인(D4-0)이면 전부 `unmeasured`. 실사·정면 편향, 정확도 주장 없음 |
| `crowd` | `person_count_curve` | 선택. 카운터 플러그인 전용 |

모든 임계는 출발값(가설)이고 `tolerance_basis: uncalibrated`다. 보정은 D6의 라벨 데이터로만 한다.
