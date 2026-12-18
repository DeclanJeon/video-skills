# 07 — 납품 프리셋 표 (DeliveryProfile 기본값)

`04-gates-and-delivery.md`의 "profile이 정한다"를 실제 표로 고정한다. 코드의 정본은 `postproduction/finish_ops.py`의 `PROFILES`이며, 테스트가 이 표의 id와 값이 일치하는지 대조한다.

## 원칙
- 근거가 있는 값만 채운다. 근거가 없는 칸은 `unverified`이고, 코드는 `None`으로 두며 그 항목은 PASS로 판정하지 않는다(04 §3).
- 프리셋은 **인코딩 기본값**이다. 플랫폼 정책 준수 보증이 아니다. 업로드는 이 패키지의 범위 밖이다(04 §5).
- 사용자가 승인한 `DeliveryProfile`이 있으면 그 값이 우선한다.
- 음량 목표 −14/−1.0은 플랫폼 사양이 아니라 관행이다(2026-12-11 공식 문서 재조사, `sound-editor-mixer/references/loudness-targets.md`). YouTube는 공식 수치가 없고 Stable volume이 연속 조정하며, TikTok/Instagram은 사양 자체가 없다. 표의 값은 "플랫폼 재압축을 견디는 보수적 관행"으로 유지하되 사양 준수로 보고하지 않는다.

## 표

| id | 화면 | fps | 코덱 | CRF | preset | pix_fmt | 오디오 | LUFS(I) | TP(dBTP) | faststart | 키프레임 | 비트레이트 상한 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `youtube_1080p` | 1920×1080 | 소스 유지 | H.264 high | 18 | medium | yuv420p | AAC 192k 48kHz 스테레오 | -14 | -1.0 | yes | 0.5s (closed GOP, B-frames 2) | 16 Mbps (우리 선택 상한) |
| `shorts_vertical` | 1080×1920 | 소스 유지 | H.264 high | 18 | medium | yuv420p | AAC 192k 48kHz 스테레오 | -14 | -1.0 | yes | 0.5s (YouTube 업로드 가이드 적용) | 12 Mbps (우리 선택 상한) |
| `reels_vertical` | 1080×1920 | 소스 유지 | H.264 high | 18 | medium | yuv420p | AAC 192k 48kHz 스테레오 | -14 | -1.0 | yes | unverified | 12 Mbps (우리 선택 상한) |
| `tiktok_vertical` | 1080×1920 | 소스 유지 | H.264 high | 18 | medium | yuv420p | AAC 192k 48kHz 스테레오 | -14 | -1.0 | yes | unverified | 12 Mbps (우리 선택 상한) |
| `master_prores` | 소스 유지 | 소스 유지 | ProRes 422 HQ | — | — | yuv422p10le | PCM 24bit 48kHz | 측정만 | 측정만 | no | — | — |

## 비고
- 세로 프리셋은 `scale + pad`(letterbox)로 비율을 맞춘다. 재구도(크롭)는 picture 단계 승인 사항이라 인코딩이 임의로 하지 않는다.
- Spotify형 TP -2 dB 권고는 음원 대상이므로 영상 프리셋에는 적용하지 않는다.
- 키프레임·비트레이트 근거: YouTube 업로드 인코딩 안내(support.google.com/youtube/answer/1722171, 직접 조회)는 "Closed GOP. GOP of half the frame rate", "2 consecutive B frames", "No bitrate limit is required"이며 권장값은 1080p 표준 fps 8 Mbps·고fps 12 Mbps다. 그래서 `youtube_1080p`는 키프레임 0.5s, 비트레이트 상한은 두지 않는다(권장은 상한이 아니다). `shorts_vertical`은 Shorts 전용 문서를 확인하지 못해 같은 YouTube 업로드 안내를 적용한 것이다.
- `reels_vertical`, `tiktok_vertical`의 키프레임은 공식 문서를 확인하지 못해 계속 `unverified`(None)다. 비트레이트 상한(Capped CRF, bufsize 2배, 60fps 1.5배)은 플랫폼 사양이 아니라 파일 크기 상한 안내를 위한 우리 공학 선택이며 표에 그렇게 명시한다(26회차). preset 기본은 medium, slow는 오버라이드.
- `encode_delivery`는 프리플라이트에서 조용한 파괴를 기본 차단한다(26회차): 컨테이너 확장자 불일치, 오디오 다중 트랙(선택/합치기 선언 없음), 무음·무오디오(audio_policy 선언 없음), 캔버스 업스케일(allow_upscale 선언 없음). 인코딩은 `.part` 임시 파일에 쓰고 측정 후 원자적 rename한다.
- 증거는 profile_id·코덱·컨테이너·채널·fps/VFR·패드량·upscale 여부·오버라이드 핀을 기록하고 `finish_evidence`가 프로파일 계약으로 판정한다. 구 증거(profile_id 없음)는 legacy로 UNVERIFIED이며 소급 FAIL이 아니다. 모노→스테레오 업믹스는 에너지 보존(0.707)이며 라우드니스 재검증 플래그를 남긴다. master는 원본 채널 유지.
- 자막 burn-in 뒤 배달 재인코딩 세대 손실: burn-in 산출물은 ProRes 중간본으로 받아 배달 인코딩 1회만 거치는 것이 원칙이다(단일 필터그래프 합병은 burn-in 경로가 외부 바이너리라 미도입).
- fps 변환은 `interpolate_fps`를 별도로 승인·실행한 경우에만 한다. 프리셋이 암묵적으로 바꾸지 않는다.

## 증거 연결
각 `finish_ops` 실행은 `OpResult`(입·출력 sha256, 명령 snapshot, 측정값)를 남긴다. 이는 PG3(색·음향)와 PG5(최종 파일)의 *실행·기술 증거*이며, PG4/PG6의 시청·청취 판정을 대체하지 않는다.
