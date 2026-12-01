# P2 계획 — 픽처 편집(B)·음향(D)

목표 점수: 53 → ≈70 (B 50→85, D 66→90).

## 경로 결정
ffmpeg 기반 `finish_ops`로 구현한다. 모든 결과는 `OpResult` 증거를 남기고 테스트로 실측한다.
- 이유: 기존 FilmCraft native 픽처 경로는 PostTimeline·coverage 계약에 묶여 있다. 전환·속도를 native로 넣으려면 타임라인 모델의 overlap/retime 차단 규칙부터 재설계해야 한다. 이 작업은 P5 전에 별도 승인을 받아 진행한다.
- 범위 경계: 이 연산들은 **클립 단위 준비(conform·retime·트림 제안)와 대체 산출물**을 만든다. 최종 master 채택은 여전히 native 조립과 PG 게이트를 거친다.

## 작업 (각 작업 = 테스트 먼저 → 구현 → 해당 테스트 + 빠른 루프)
- [x] T1 `dialogue_chain`: deesser→EQ(하이패스+presence)→compressor→true-peak limiter. 출력 TP와 LUFS를 측정한다.
- [x] T2 `room_tone_fill`: 지정 무음 구간을 승인 룸톤으로 채운다(길이 정확, 경계 페이드). `verify_stem_sum`: 스템 합 ≈ 믹스(잔차 RMS 한도).
- [x] T3 `conform_clip`: 이종 해상도/fps/SAR 클립을 프로파일로 맞춘다(레터박스, CFR, 48k stereo). 프레임 수가 정확한지 검증한다.
- [x] T4 `retime_clip`: 속도 % 조정(영상 setpts + 보간 선택, 오디오 atempo 피치 유지). 결과 길이 오차는 1프레임 이내.
- [x] T5 `crossfade_join`: 두 클립을 xfade + acrossfade로 잇는다. 총 길이 = a+b−overlap을 검증한다. J/L 컷(`audio_lead_frames`)은 영상과 오디오 경계를 분리한다.
- [x] T6 `suggest_trims`: scdet·blackdetect·freezedetect로 AI 클립의 앞뒤 불량 구간과 컷 후보를 **제안**한다(채택하지 않음).
- [x] T7 CLI `finish`에 연결, 문서, 전체 스위트, 재채점.
