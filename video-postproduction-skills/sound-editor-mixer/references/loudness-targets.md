# 라우드니스·납품 수치 (출처 확인분만)

수치는 아래 **확인 출처 표**의 것만 목표로 쓴다. `미확인`은 목표로 가정하지 않고, 받는 쪽 사양서나 사용자 지시가 있을 때만 그 값을 쓴다. 측정은 ITU-R BS.1770 호환 미터(통합 LUFS, true peak)로 하며 미터 수치는 실제 청취 PASS가 아니다(`sound-editor-mixer` 반환 규칙).

## 확인 출처 (EBU·Spotify·Apple: 확인일 2026-12-01 / ATSC·Netflix·YouTube: 확인일 2026-12-11)

| 대상 | 통합 라우드니스 | true peak | 출처 | 비고 |
|---|---|---|---|---|
| 방송 (EBU R 128, 유럽) | −23 LUFS, 허용 ±0.5 LU (생방송 예외) | 최대 −1 dBTP | https://tech.ebu.ch/docs/r/r128.pdf | 프로그램 전체 통합 값. 측정은 BS.1770 + EBU Tech 3341 모드 |
| 방송 (ATSC A/85:2026-07, 미국) | −24 LKFS, ±2 dB 허용 (메타데이터 없는 교환·납품 시) | 최대 −2 dBTP | https://www.atsc.org/wp-content/uploads/2026/07/A85-2026-07.pdf · 요약표 https://www.atsc.org/wp-content/uploads/2026/07/A85-2026-07-Annex-M.pdf | 읽은 문장(Annex M): "the Target Loudness should be −24 LKFS", 허용오차 ±2 dB. 장편은 대사 앵커 측정(BS.1770-1 + dialogue gating). **스트리밍 서비스 전용으로는 −23~−27 LKFS 사이 단일 목표를 권장**(동 문서) |
| Netflix 등 OTT 납품 | −27 LKFS ±2 LU, **대사 게이트**(BS.1770-1 dialogue-gated, 프로그램 전체) | 최대 −2 dBTP (리미터는 −2.3 권장) | https://studiopartner.netflix.net/studio/netflix-preview-club-specifications-and-requirements-sdr · https://studiopartner.netflix.net/studio/loudness-and-true-peaks-how-to-measure-and-when-to-flag | 읽은 문장: "Average loudness must be −27 LKFS +/- 2 LU dialog-gated. Peaks must not exceed −2dB True Peak." 대사 비중 15% 미만이면 프로그램 전체 −24 LKFS ±2 LU(BS.1770-3/4)로 대체. LRA 권고: 프로그램 4~18 LU, 대사 최대 10 LU(베스트 프랙티스). **다이얼로그 게이팅은 일반 통합 LUFS와 다른 알고리즘**이라 이 저장소의 통합값 측정으로는 검증할 수 없다. 사양서를 충족한 납품에는 Netflix가 정규화를 적용하지 않는다고 명시 |
| Spotify | −14 dB LUFS (Normal), −19 (Quiet) | −1 dBTP 이하 권장 (손실 코덱 여유) | https://support.spotify.com/us/artists/article/loudness-normalization/ | 재생 시 정규화. 큰 마스터는 낮추고 작은 마스터는 true peak 한도 안에서만 올림. **음악용 출처**이며 영상 플랫폼 목표가 아님 |
| Apple Music/Digital Masters | 수치 목표 없음(Sound Check로 재생 정규화) | 최소 1 dB 헤드룸 권장 | https://www.apple.com/apple-music/apple-digital-masters/docs/apple-digital-masters.pdf | 음악 마스터용 |
| 측정 알고리즘 | — | — | https://www.itu.int/rec/R-REC-BS.1770 (BS.1770-5, 2023-11, in force) | 통합 LUFS·true peak 정의 |

## 공식 동작은 확인됐으나 수치가 없는 대상 (확인일 2026-12-11)

수치가 없으므로 목표로 쓰지 않는다. 다만 플랫폼의 공식 동작 자체는 아래와 같이 확인됐으므로 믹스 판단의 근거로 쓸 수 있다.

| 대상 | 확인된 공식 동작 | 출처 |
|---|---|---|
| YouTube / Shorts | 공식 라우드니스 수치 **없음**. 확인된 동작: ① "Stable volume"이 기본 켜짐 — "balances the range between quiet and loud parts of a video, reducing variations in sound". ② YouTube Music·공식 뮤직비디오에는 적용되지 않음. ③ 시청자가 플레이어 설정에서 끌 수 있음. ④ 크리에이터는 Studio 설정에서 오디오 향상(자동 볼륨 조정)을 끌 수 있음 | https://support.google.com/youtube/answer/14106294 · https://support.google.com/youtube/answer/16619284 |

업계가 인용하는 −14 LUFS는 "Stats for nerds"의 content loudness를 읽은 제3자 측정이지 YouTube 사양이 아니다. 또한 Stable volume은 고정 게인이 아니라 영상 내부에서 연속적으로 조정하므로, −14에 맞춰도 재생이 그대로라는 보장은 없다.

## 미확인 (공식 수치를 찾지 못함 — 임의 수치 금지, 확인일 2026-12-11)

| 대상 | 사유 |
|---|---|
| Instagram / TikTok / Threads / X / Twitch | 공식 라우드니스 사양을 발표하지 않음(2026-12-11 재조사). Meta는 xHE-AAC로 재생 환경에 따라 적응적으로 라우드니스를 관리한다고 알려져 있어 고정 수치가 성립하지 않고, TikTok은 측정 보고가 서로 엇갈린다. 실무 관행 −14 LUFS/−1 dBTP는 사양이 아니라 플랫폼 재압축을 견디는 보수적 관행일 뿐이다 |

## 사용 규칙
1. 목표는 `받는 쪽 사양서 > 사용자 지시 > 위 확인 표` 순으로 정한다. 모두 없으면 "목표 미정"으로 기록하고 상대 균형(대사 가독·클립 간 편차·true peak 여유)만 검수한다.
2. 대사는 음악·FX에 덮이지 않게 한다. 수치 맞춤을 위해 대사 가독성을 희생하지 않는다.
3. 마스터 true peak는 확인 표의 한도 이하로 두고 마스터링 리미터를 쓴 경우 기록한다.
4. 숏폼·세로 영상은 폰 스피커 청취 확인을 포함한다. 수치 목표가 미확인이어도 청취 기록은 필수다.
5. 새 수치를 추가하면 출처 URL·확인일·읽은 문장을 이 표에 함께 적는다(이 파일이 출처 없는 수치의 유입 경로가 되지 않도록 한다).
6. Netflix 등 대사 게이트 납품이면 일반 통합 LUFS 측정으로는 검증이 안 되므로 다이얼로그 게이팅 미터(BS.1770-1 + dialogue intelligence)가 따로 필요하다. 이 저장소의 `postproduction/loudness.py`는 통합값만 측정하므로 OTT 납품 검증에는 부족하다는 것을 완료 보고에 명시한다.
7. YouTube·TikTok·Instagram처럼 수치가 없는 플랫폼은 "플랫폼이 재생 시 조정한다"는 사실만 기록하고, 그 조정을 상쇄하려고 마스터를 키우지 않는다(다이내믹만 잃는다).
