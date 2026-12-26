# CR-007 reproduction evidence — heiress-in-uniform S2EP02 (2026-12-26)

원본 생성물: `/home/declan/Documents/Media_Studio/10_시리즈/heiress-in-uniform/s2/ep02/07_takes/GEN-*/take01.mp4`  
생성 모델: HappyWan(Newtake), 480p 9:16 24fps  
정답지: 같은 프로젝트 `04_board/index.csv`의 `camera_motion`, `dialogue`, `action` 열

측정은 원본 15초 테이크 전체가 아니라, 보드상 단일 컷 내부의 연속 구간만 대상으로 했다. 15초 테이크는 여러 하드컷을 포함하므로 컷 경계 스파이크가 섞인다. 각 구간은 계획 컷보다 앞뒤 0.2초 이상 안쪽에서 추출하고, 측정용 재압축 노이즈를 배제하기 위해 FFV1 무손실로 저장했다.

| cut | 근거 창 | 의미 정답지 | 측정 |
|---|---|---|---|
| S01-C02 | GEN-01 2.6–4.6s | 리처드가 꽃다발을 든 채 정지, 미소만 유지. slow push-in + 전 프레임 눈송이 | mean 4.42 / median 4.289 / class high / cuts 0 / spikes 0 |
| S01-C03 | GEN-01 5.0–6.6s | 정지한 다나 반응 컷. slow push-in + 눈송이(대조) | mean 1.213 / class medium / cuts 0 |
| S01-C29 | GEN-05 10.6–12.6s | 입 닫은 다나 얼굴 반응 컷. dolly push-in | mean 2.146 / median 2.232 / class medium / cuts 0 |

핵심 증거는 S01-C02다. 컷이나 플래시 없는 연속 구간에서 피사체는 사실상 정지해 있지만, 눈송이 파티클과 카메라 push-in이 프레임 전체 픽셀을 바꿔 sustained high로 측정됐다. S01-C03/C29은 모든 카메라 무브가 high가 되는 것은 아니라는 대조다. 따라서 CR-007은 “수치가 피사체 운동량이 아니라 픽셀 변화량”이라는 해석 규칙이며, expect 판정 전에 파티클·카메라 설계를 함께 봐야 한다는 뜻으로 validated 승격 근거가 된다.
