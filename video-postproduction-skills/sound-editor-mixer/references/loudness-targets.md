# 라우드니스·납품 수치 (출처 확인분만)

수치는 아래 **확인 출처 표**의 것만 목표로 쓴다. `미확인`은 목표로 가정하지 않고, 받는 쪽 사양서나 사용자 지시가 있을 때만 그 값을 쓴다. 측정은 ITU-R BS.1770 호환 미터(통합 LUFS, true peak)로 하며 미터 수치는 실제 청취 PASS가 아니다(`sound-editor-mixer` 반환 규칙).

## 확인 출처 (확인일 2026-12-01)

| 대상 | 통합 라우드니스 | true peak | 출처 | 비고 |
|---|---|---|---|---|
| 방송 (EBU R 128, 유럽) | −23 LUFS, 허용 ±0.5 LU (생방송 예외) | 최대 −1 dBTP | https://tech.ebu.ch/docs/r/r128.pdf | 프로그램 전체 통합 값. 측정은 BS.1770 + EBU Tech 3341 모드 |
| Spotify | −14 dB LUFS (Normal), −19 (Quiet) | −1 dBTP 이하 권장 (손실 코덱 여유) | https://support.spotify.com/us/artists/article/loudness-normalization/ | 재생 시 정규화. 큰 마스터는 낮추고 작은 마스터는 true peak 한도 안에서만 올림. **음악용 출처**이며 영상 플랫폼 목표가 아님 |
| Apple Music/Digital Masters | 수치 목표 없음(Sound Check로 재생 정규화) | 최소 1 dB 헤드룸 권장 | https://www.apple.com/apple-music/apple-digital-masters/docs/apple-digital-masters.pdf | 음악 마스터용 |
| 측정 알고리즘 | — | — | https://www.itu.int/rec/R-REC-BS.1770 (BS.1770-5, 2023-11, in force) | 통합 LUFS·true peak 정의 |

## 미확인 (공식 수치 페이지를 읽지 못함 — 임의 수치 금지)

| 대상 | 사유 |
|---|---|
| YouTube / Shorts | 도움말 페이지에서 수치 확인 불가. 업계에서 −14 LUFS가 흔히 인용되나 공식 확인 전에는 목표로 쓰지 않는다 |
| Instagram / TikTok / Threads / X | 공식 라우드니스 사양 페이지를 찾지 못함 |
| Netflix 등 OTT 납품 | 사양서 페이지가 JS 벽/봇 차단으로 읽히지 않음. 납품 의뢰 시 수령자의 사양서를 입력으로 받는다 |
| ATSC A/85 (미국 방송) | 문서 파일을 가져오지 못함(HTML 응답). 수치 미확인 |

## 사용 규칙
1. 목표는 `받는 쪽 사양서 > 사용자 지시 > 위 확인 표` 순으로 정한다. 모두 없으면 "목표 미정"으로 기록하고 상대 균형(대사 가독·클립 간 편차·true peak 여유)만 검수한다.
2. 대사는 음악·FX에 덮이지 않게 한다. 수치 맞춤을 위해 대사 가독성을 희생하지 않는다.
3. 마스터 true peak는 확인 표의 한도 이하로 두고 마스터링 리미터를 쓴 경우 기록한다.
4. 숏폼·세로 영상은 폰 스피커 청취 확인을 포함한다. 수치 목표가 미확인이어도 청취 기록은 필수다.
5. 새 수치를 추가하면 출처 URL·확인일·읽은 문장을 이 표에 함께 적는다(이 파일이 출처 없는 수치의 유입 경로가 되지 않도록 한다).
