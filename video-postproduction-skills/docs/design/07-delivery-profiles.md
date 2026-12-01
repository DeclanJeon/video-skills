# 07 — 납품 프리셋 표 (DeliveryProfile 기본값)

`04-gates-and-delivery.md`의 "profile이 정한다"를 실제 표로 고정한다. 코드의 정본은 `postproduction/finish_ops.py`의 `PROFILES`이며, 테스트가 이 표의 id와 값이 일치하는지 대조한다.

## 원칙
- 근거가 있는 값만 채운다. 근거가 없는 칸은 `unverified`이고, 코드는 `None`으로 두며 그 항목은 PASS로 판정하지 않는다(04 §3).
- 프리셋은 **인코딩 기본값**이다. 플랫폼 정책 준수 보증이 아니다. 업로드는 이 패키지의 범위 밖이다(04 §5).
- 사용자가 승인한 `DeliveryProfile`이 있으면 그 값이 우선한다.
- 음량 목표는 플랫폼 문서·X 게시물 기준이다(`x-postproduction-knowhow-01.md` §3.4). 원 문서 직접 확인 전까지 `loudness_basis = "x-post-reported"`로 표시한다.

## 표

| id | 화면 | fps | 코덱 | CRF | preset | pix_fmt | 오디오 | LUFS(I) | TP(dBTP) | faststart | 키프레임 | 비트레이트 상한 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `youtube_1080p` | 1920×1080 | 소스 유지 | H.264 high | 18 | slow | yuv420p | AAC 192k 48kHz | -14 | -1.0 | yes | unverified | unverified |
| `shorts_vertical` | 1080×1920 | 소스 유지 | H.264 high | 18 | slow | yuv420p | AAC 192k 48kHz | -14 | -1.0 | yes | unverified | unverified |
| `reels_vertical` | 1080×1920 | 소스 유지 | H.264 high | 18 | slow | yuv420p | AAC 192k 48kHz | -14 | -1.0 | yes | unverified | unverified |
| `tiktok_vertical` | 1080×1920 | 소스 유지 | H.264 high | 18 | slow | yuv420p | AAC 192k 48kHz | -14 | -1.0 | yes | unverified | unverified |
| `master_prores` | 소스 유지 | 소스 유지 | ProRes 422 HQ | — | — | yuv422p10le | PCM 24bit 48kHz | 측정만 | 측정만 | no | — | — |

## 비고
- 세로 프리셋은 `scale + pad`(letterbox)로 비율을 맞춘다. 재구도(크롭)는 picture 단계 승인 사항이라 인코딩이 임의로 하지 않는다.
- Spotify형 TP -2 dB 권고는 음원 대상이므로 영상 프리셋에는 적용하지 않는다.
- 키프레임 간격·비트레이트 상한은 플랫폼 문서를 직접 확인한 뒤 채운다. 그 전에는 `unverified`로 남긴다.
- fps 변환은 `interpolate_fps`를 별도로 승인·실행한 경우에만 한다. 프리셋이 암묵적으로 바꾸지 않는다.

## 증거 연결
각 `finish_ops` 실행은 `OpResult`(입·출력 sha256, 명령 snapshot, 측정값)를 남긴다. 이는 PG3(색·음향)와 PG5(최종 파일)의 *실행·기술 증거*이며, PG4/PG6의 시청·청취 판정을 대체하지 않는다.
