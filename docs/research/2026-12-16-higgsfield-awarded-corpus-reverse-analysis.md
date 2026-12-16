# Higgsfield 2026 수상작 코퍼스 역분석과 자사 시리즈 격차 (2026-12-16)

## 1. 목적과 질문

- **목적:** 2026 Higgsfield Talent Contest 수상작 20편과 자사 `heiress-in-uniform` EP02–07(6편)을 같은 프레임 스트림 계측·오디오 계측·36프레임 비전 리뷰 파이프라인으로 비교해, 리듬·스케일·색·모션·사운드의 **기술(descriptive) 참고 분포**와 리뷰에서 반복 관찰된 전이 연출 규칙을 기록한다.
- **이 보고서가 하지 않는 주장:** 수상작 코퍼스에는 비수상 대조군이 없다. 따라서 아래 수치와 규칙은 성공 원인·합격 예측·장르 판별 근거가 아니며, "이렇게 해야 수상한다"는 인과 주장을 하지 않는다. 격차는 "장르·포맷에 맞게 어떤 연출 문법을 의도적으로 설계할지" 검토하는 질문으로만 쓴다.
- **소비 대상:** DES-65(프레임 역분석 계약), DES-66(대본→연출 컴파일러·GDP), DES-67(격차 진단 `quality_gap.py`·DQP 게이트), 부서별 연출 판단 체크리스트.

## 2. 표본 (필수)

| 구분 | n | 길이 | 해상도·화면비 | 비고 |
|---|---|---|---|---|
| 수상작 코퍼스 | 20편 | 총 124.0분, 203.4–432.8초(3.4–7.2분) | 1280×540~1920×804, 1.778~2.388:1 (16:9 10편 + 2.327~2.388:1 10편) | 2026 Higgsfield Talent Contest 수상작. 비수상 대조군 없음. |
| 자사 `heiress-in-uniform` | 6편(EP02–07) | 총 8.6분, 79.5–89.0초 | 1080×1920, 9:16 | 마이크로드라마. 지표 median은 6편 전체 기준이며 EP02 단일 값은 기준선이 아니다. |

- **선택 매니페스트:** 별도 층화 `selection-manifest.json` 없음. 수상작 20편 전수와 자사 EP02–07 전수를 사용했다(확률 표본 아님, 편의 표본).
- **층·shortfall:** 수상작 20편 외 비수상·비수상작 대조군 0편(수집 범위 밖), 자사 6편 외 추가 에피소드 0편. 장르·제작 유형(AI/실사/기타) 층화 없음. 파일 메타의 `winners-index.csv`가 없어 일부 필름의 공식 수상 부문·크리에이터 메타는 미확인이다.
- **도구·버전:** 저장소 정본 `scripts/reverse_analyze.py`(L1/L2, YuNet 얼굴 프록시, ffmpeg 디코드, 선택 ASR `tiny.en`), `scripts/video_contact_sheet.py --kind reverse36`(10+26 시트), `scripts/corpus_compare.py`, `scripts/quality_gap.py`. 원본 영상·프레임·WAV는 저장소 밖 조사 폴더에만 두었고 저장소 증거 디렉터리에는 요약·집계만 보관한다.
- **커버리지:** 비전 리뷰 26편 각각 36프레임(0.0–4.5초 0.5초 간격 10프레임 + 5.0초~`duration-0.2` 균등 26프레임, 5.0초 중복 없음) 컨택트 시트 기준. 26쌍의 `sheets/*.jpg` + `sheets/*.json` manifest가 있으며 각 manifest는 `frame_count=36`, `timestamps_s` 10+26, `algorithm`이 `reverse36-v1` 접두, `source_analysis`를 포함한다.

## 3. 방법

1. **L1 전체 프레임 스트림 계측:** ffmpeg 파이프로 매 프레임 디코드(AV1/VP9/H264 무관). 프레임별 luma·contrast·saturation·warmth(R−B)·colorfulness·HSV 히스토그램 거리·인접 프레임 pixel diff 측정, 2프레임마다 위상 상관으로 pan/tilt 추정, 2fps YuNet 얼굴 면적비로 샷 크기 프록시(ECU/CU ≥0.10, MCU ≥0.03, MS ≥0.008, WS/EIS >0, NOFACE/insert 0). 컷 검출은 히스토그램 상관 이탈(>0.42 & diff>12) 또는 diff>34 또는 (hdist>0.62 & diff>7) + 0.25초 NMS. 산출: `shots[]`, `rhythm`, `size_mix`, `color`, `motion`, `energy_5s`, `thirds`.
2. **L2 오디오·음성 계측:** ffmpeg로 mono 16k PCM을 메모리/임시 처리하고 즉시 삭제. 20ms RMS → 1초 bin envelope, silence_ratio(`<-42dB`), dynamic_range(p95−p5), spectral flux 기반 onset_rate·tempo 추정, voice-band(300–3400Hz), speech modulation index. ASR은 자사 6편 + 수상작 20편 전부 `tiny.en`으로 수행했다(후속 보완). corpus `wpm_over_video` median 50.9 [28.48–70.83] vs 자사 81.25 [72.8–90.15] → above_band, `speech_coverage` corpus 0.7255 [0.5122–0.7522] vs 자사 0.639 → within_band. corpus 최솟값 0.2 wpm(`02_googly`, 대사 없는 애니메이션) 포함 분포다.
3. **L3 비전 리뷰:** 영상당 36프레임 타임스탬프 컨택트 시트와 측정 md를 비전 모델이 판독해 `reviews/<id>.md`에 `[OBS]`/`[INF]`/`[CRE]` 태그, 커버리지 헤더, 전이 규칙(각 규칙 신뢰도 O/P/I)을 기록했다. 오디오는 청취하지 않고 측정치만 사용했다(`audio: not listened (metrics only)`).
4. **집계·격차:** `corpus_compare.py`가 20편·6편의 median/p25/p75와 밴드 판정(`below_band`/`within_band`/`above_band`)을 계산하고, `quality_gap.py report --label own`이 GDP `romance_fantasy` 밴드 대비 DQP 판정을 `GAP-REPORT.md`의 `DES-67:DQP` 마커 블록에 병합한다.
5. **재현 명령:** §8 참조. 저장소 정본 갱신 순서는 `corpus_compare` → `quality_gap report`다.

## 4. 결과 — 수상작 20편 vs 자사 6편 (median [p25–p75])

정본 수치는 `docs/research/evidence/2026-12-16-awarded-corpus/corpus-profile.json`·`gap-report-v1.json`·`GAP-REPORT.md`와 일치한다. 아래는 핵심 14지표다(전체 30지표는 `corpus-profile.json`).

| 지표 | 수상작 20편 median [p25–p75] | 자사 6편 median | 판정 |
|---|---|---|---|
| `asl_s` | 2.88 [2.5175–3.4075] | 2.7 | within_band |
| `median_shot_s` | 2.06 [1.835–2.4175] | 2.42 | above_band |
| `frac_lt_1s` | 0.2085 [0.1628–0.29] | 0.0345 | below_band |
| `frac_lt_2_5s` | 0.608 [0.4938–0.6723] | 0.5 | within_band |
| `frac_gt_8s` | 0.044 [0.0312–0.08] | 0.015 | below_band |
| `cuts_per_min` | 20.86 [17.5925–23.8025] | 22.235 | within_band |
| `cu_only_share` | 0.2698 [0.1744–0.328] | 0.6086 | above_band |
| `cu_share` | 0.4471 [0.3765–0.5639] | 0.8409 | above_band |
| `ws_insert_share` | 0.3997 [0.3284–0.4828] | 0.0913 | below_band |
| `mean_warmth` | 0.0489 [0.009–0.0894] | 0.1152 | above_band |
| `mean_sat` | 98.3 [86.3–105.6] | 106.3 | above_band |
| `mean_motion_diff` | 4.46 [3.415–4.7725] | 5.585 | above_band |
| `static_ratio` | 0.3315 [0.2457–0.416] | 0.1185 | below_band |
| `onset_rate_per_min` | 49.1 [43.075–58.5] | 184.4 | above_band |

- **두 스케일 정의:** `cu_only_share = size_mix.get("ECU/CU",0) / rhythm.shot_count`(수상작 0.2698 / 자사 0.6086), `cu_share = (size_mix.get("ECU/CU",0) + size_mix.get("MCU",0)) / rhythm.shot_count`(수상작 0.4471 / 자사 0.8409). `shot_count==0`은 `max(1,…)` 없이 `unmeasured`다. 0값 클래스 키 생략은 정상이며 모든 파생식은 `.get(k,0)`을 쓴다.
- **대역 안/추가 지표:** `asl_s`, `frac_lt_2_5s`, `cuts_per_min`, `hook_first_15s_shots` 6.0 [3.75–8.0] vs 7.0, `hook_first_15s_asl` 2.93 [2.21–6.275] vs 2.365, `mean_luma` 69.2 [59.525–80.6] vs 65.7, `silence_ratio` 0.0585 [0.02–0.1427] vs 0.046, `mean_db` -26.7 [-30.4–-23.2] vs -26.1, `dynamic_range_db` 29.35 [27.1–30.75] vs 29.8은 within_band다. `tempo_bpm_estimate`는 234.4 [208.3–234.4] vs 187.5로 below_band(과밀이 아니라 저tempo 이탈로 구분)다.
- **ASR:** `wpm_over_video`는 corpus 50.9 [28.48–70.83] (n=20) vs 자사 81.25 [72.8–90.15] (n=6) → **above_band(+60%)**. `speech_coverage`는 corpus 0.7255 [0.5122–0.7522] vs 자사 0.639 [0.632–0.679] → within_band. L3 리뷰는 corpus ASR 완료 전에 작성되어 리뷰 Coverage에 `transcript: ASR absent`가 남아 있으며 리뷰 판단에는 ASR을 사용하지 않았다.
- **GAP 기준 밴드 밖 전체 목록:** `median_shot_s`, `frac_lt_1s`, `frac_gt_8s`, `cu_only_share`, `cu_share`, `mcu_share`, `ws_insert_share`, `mean_sat`, `mean_warmth`, `mean_colorfulness`, `mean_motion_diff`, `p90_motion_diff`, `static_ratio`, `onset_rate_per_min`, `tempo_bpm_estimate`. 가장 큰 상대 차이 중 하나는 `onset_rate_per_min`(자사 184.4 vs 수상작 49.1)다.
- **quality_gap_v1(자사 6편, `romance_fantasy` GDP 밴드):** summary `below=1, above=5, within=8, unmeasured=0, optional_unmeasured=1`. findings 3건: `DQP-02`(`cu_share` above), `DQP-03`(`onset_rate_per_min` above), `DQP-04`(`mean_sat`, `mean_warmth`, `mean_motion_diff` above, `static_ratio` below). `wpm_over_video`는 밴드 없음(`no_band`)으로 `optional_unmeasured`, `cu_only_share`는 `reference_only`다.

## 5. 리뷰에서 추출한 전이 연출 규칙 (신뢰도 O/P/I)

원문 리뷰 26편은 조사 작업 폴더 `reviews/*.md`, 요약은 `docs/research/evidence/2026-12-16-awarded-corpus/reviews-summary.md`에 있다. 26편 §10의 전이 규칙은 총 309개다. 아래는 반복 관찰된 대표 규칙이며, 근거 파일과 타임스탬프·측정값을 함께 표기한다. **O**=관찰/측정 근거 강함, **P**=개연적 추론, **I**=추정·검증 필요.

| # | 전이 연출 규칙 | 신뢰도 | 리뷰 파일 · 타임스탬프/측정 근거 |
|---|---|---|---|
| R1 | 오프닝 0–5초는 설명 대사·자막보다 2–4샷의 시각적 톤 앵커(공간→신체/사물 극CU)로 시작한다. | P | `reviews/01_anthropy__kasheev.md` §10.1 `[OBS: 0–5s 3샷, 첫 자막 22.09s]`; `reviews/02_googly__machinamachina.md` §10.1 O `[OBS 0–3s]` |
| R2 | 컷 길이를 균일 평균이 아니라 이중 분포(롱홀드 + `<1s` 단샷 버스트)로 설계한다. | O | `reviews/01_anthropy__kasheev.md` §10.2; `reviews/07_seventh__luchy1.md` §10.2 `(O / [OBS] 22.8% vs 72.2%)` |
| R3 | 감정·대사 비트는 2.5–6초 홀드로 두고, 액션·전환은 0.3–1.0초 컷으로 박는다. | P | `reviews/04_out-of-character__avaren.md` §10.2 `(P, [OBS])`; `reviews/05_locker__reel-akz.md` §10.8 `[OBS] <2.5s 52%, median 2.23s` |
| R4 | 롱테이크는 클라이맥스·엔딩 감정 정점에 1–2컷만 배치하고 앞뒤 컷 밀도를 낮춘다. | P | `reviews/05_locker__reel-akz.md` §10.9 `[OBS] 15.08s @119.21s, 마지막 30s 2컷`; `reviews/10_you-re-here-i-m-not__davidacfilm.md` §10.7 `12.67s @04:27.21s` |
| R5 | 감정 클로즈업 전에 눈·손·소품 인서트를 끼워 리듬을 준비하고 정보를 전달한다. | P | `reviews/07_seventh__luchy1.md` §10.5 `[OBS] 273.93s`; `reviews/10_you-re-here-i-m-not__davidacfilm.md` §10.6 `[OBS] @06:34.95s` |
| R6 | 접촉·손·행주 등 촉각 인서트를 1–2초 안팎으로 넣어 대사→반응 호흡을 환기한다. | O | `reviews/heiress_ep02.md` §10.5 `[OBS] @19.86/@49.58, shot16 1.54s`; `reviews/18_hold-your-horses__myrzakhan.md` §10.1 `[OBS] shots 1–4: 0.5/0.71/0.5/3.29s` |
| R7 | 장면별로 단일 동기 광원·색온도를 정하고 화면 안 실용광을 남겨 색온도로 감정·장소 전환을 표시한다. | P | `reviews/10_you-re-here-i-m-not__davidacfilm.md` §10.4 `[INF] @00:02.0s, @02:37.59s, @02:03.68s`; `reviews/05_locker__reel-akz.md` §10.6 `[OBS] @01:51.9 luma 174.5·sat 29.9` |
| R8 | 리빌·클라이맥스 직전에 저음량 침묵 또는 0.5–1.5초 정적 구간을 두고 다이내믹스 곡선으로 강조한다. | P | `reviews/10_you-re-here-i-m-not__davidacfilm.md` §10.11 `[OBS] silence 18.1%, @02:20–02:40s -51dB`; `reviews/19_spare-change__vumster.md` §10.8 `[OBS] silence 16.6%, dynamic 34.8` |
| R9 | 카메라는 기본 고정(또는 미세 드리프트)으로 두고 움직임·에너지를 인물·블로킹·컷 밀도에 맡긴다. | O | `reviews/05_locker__reel-akz.md` §10.4 `[OBS] static 41.6%`; `reviews/18_hold-your-horses__myrzakhan.md` §10.2 `[OBS] static 28.7%; pan ≥1.0은 5/119컷` |
| R10 | 자막/캡션은 하단 중앙 1–2행·스타일 통일, 필요 시 화면 텍스트·소품으로 정보를 대체한다. | P | `reviews/01_anthropy__kasheev.md` §10.10 `[OBS: 11/36장]`; `reviews/05_locker__reel-akz.md` §10.12 `[OBS] @06:16.2/@06:33.1/@07:09.9` |
| R11 | 엔딩은 0.25–1.0초 빠른 몽타주/플래시 컷으로 가속한 뒤 타이틀·암전 카드로 닫는다. | P | `reviews/01_anthropy__kasheev.md` §10.12 `[OBS: #121–127]`; `reviews/13_not-a-christmas-movie__mjay-ia.md` §10.12 `[OBS 샷102–109]` |
| R12 | 9:16 세로 프레임에서는 키 높낮이·전경/후경 수직 레이어·하단 안전영역 자막으로 권력·깊이를 배치한다. | P | `reviews/heiress_ep02.md` §10.2 `[OBS] @5.0/@22.83/@37.69; [INF] 수직 위계`; `reviews/04_out-of-character__avaren.md` §10.6 `(P, [OBS]/[INF])` |

- **규칙의 사용 범위:** 위 표는 리뷰가 관찰한 문법의 전이 *후보*다. 신뢰도 O라도 "수상작에서 관찰됨"이지 "수상하게 만든다"가 아니다. 규칙 적용은 GDP `beats`·`color_light_notes`·`sound_cues`·`subtitle_notes`·부서 체크리스트에서 판단 질문으로 소비한다.
- **반복 관측 요약:** 자막/캡션(리뷰 다수), 사운드 onset/dB/다이내믹스(다수), 엔딩 빠른 몽타주/타이틀 카드(다수), 이중 리듬(롱홀드+단샷)이 26편에서 반복됐다. 자막 세부 규격은 `caption-direction`/`GDC-romance_concept.romance_fantasy.D05` 소관으로 위임한다.

## 6. 해석 (observed / inference / unknown 분리)

- **observed:** 자사 6편 median은 수상작 20편 분포와 비교해 `cu_only_share` 0.6086 vs 0.2698, `cu_share` 0.8409 vs 0.4471, `ws_insert_share` 0.0913 vs 0.3997, `static_ratio` 0.1185 vs 0.3315, `onset_rate_per_min` 184.4 vs 49.1로 밴드 밖이다. 반대로 ASL 2.70 vs 2.88, `<2.5s` 0.500 vs 0.608, cuts/min 22.235 vs 20.86, `silence_ratio` 0.046 vs 0.0585, `mean_db` -26.1 vs -26.7, `dynamic_range_db` 29.8 vs 29.35은 밴드 안이다. 리뷰 26편에서 36프레임 표본 기반 전이 규칙 309개가 기록됐다.
- **inference:** 격차는 "자사가 실패"라는 판정이 아니라 연출 문법 검토 질문이다. 예: 인서트/와이드로 리듬을 끊는 비중, 실루엣·색 대비 강도, 침묵 설계, 사운드 온셋 밀도(과밀 vs 저tempo 이탈 구분), 쇼트 컷과 롱홀드의 이중 리듬을 장르·포맷에 맞게 의도적으로 설계할지. 전이 규칙은 O/P/I 신뢰도에 따라 GDP 비트·프로필 밴드·체크리스트에서 참고 가설로만 쓴다.
- **unknown:** 수상 여부와의 인과 관계, 비수상작과의 차이, 시청 지속시간·알고리즘 성과, 오디오의 악기·음색·대사 내용(청취하지 않음), 36프레임 사이의 미시청 구간, 디졸브/페이드 컷, 얼굴 프록시가 오분류한 샷의 정확한 비율, 자사 9:16 포맷에서의 이식 효과는 미검증이다.

## 7. 편향과 한계 (필수)

- **비수상 대조군 없음:** 수상작 20편만 있어 생존자·수상 편향이 존재한다. 모든 수치·판정은 기술 통계이며 성공 원인·합격 기준이 아니다.
- **표본 편향:** 수상작 20편은 확률 표본이 아니라 대회 수상작 전수이며, 장르·제작 유형(AI/실사) 층화가 없다. 일부 수상 부문 메타는 미확인이다. 자사 6편은 동일 시리즈·유사 길이의 편의 표본이다.
- **포맷 차이:** 수상작은 1280×540~1920×804(16:9 10편 + 2.327~2.388:1 10편), 3.4~7.2분 단편이고 자사는 1080×1920(9:16) 79.5~89.0초 마이크로드라마다. 절대 비교는 화면비·길이 차이를 포함한다.
- **얼굴검출 프록시 오차:** YuNet 얼굴 면적비 프록시는 비인물·동물·원거리·특수 캐릭터·원샷에서 과소/과대 추정될 수 있다. 자사 9:16 인물 드라마에서는 과대 추정될 수 있어 `cu_share`/`cu_only_share`는 리뷰 `[OBS]`와 병기한다.
- **오디오 미청취·측정만:** 리뷰는 오디오를 청취하지 않았고 RMS·스펙트럴·onset·tempo 추정치만 사용했다. 악기·음색·대사 의미·음악 진입/이탈은 모른다. `speech_modulation_index`는 corpus n=8이며 ASR은 corpus 20/20·own 6/6 측정됐다(위 ASR 항목 참조). `wpm_over_video`는 `optional_metrics` 고정 지표라 프로파일 밴드·`DQP-08` 판정에는 쓰지 않는다.
- **프레임 판독 한계:** L3는 영상당 36프레임(10+26) 샘플이며 연속 시청이 아니다. 컷 검출은 밝기·히스토그램 변화가 작은 디졸브/페이드를 놓칠 수 있고, 얼굴 프록시 오분류는 리뷰에서도 확인된다.
- **방법론 비교 불가:** 기존 `genre-kb`의 `reference_pattern.ai_awarded_short_common` 카드(VLM 3구간 표본, ASL p50 2.742)와 이 보고서의 프레임 스트림 컷 검출(ASL p50 2.88)은 방법이 달라 직접 비교·합산하지 않는다. `genre-kb/tools/describe_awarded_corpus.py` 산출도 대체하지 않는다.

## 8. 프로필·규칙에 미치는 영향 (video-skills 반영 지점)

- **DES-65:** L1/L2/L3 계층, `reverse-analysis-v1`, 36프레임(10+26) 시트 manifest(`reverse-sheet-manifest-v1`), `review-check` 검증 규칙, `corpus_compare.py`의 `cu_only_share`/`cu_share` 두 정의와 DQP 마커 보존 계약의 기반 증거다. 증거 요약은 `docs/research/evidence/2026-12-16-awarded-corpus/`에 두고 원본 영상·프레임·WAV·대용량 JSON은 복사하지 않는다.
- **DES-66(GDP):** `genre-kb/profiles/romance_fantasy.yaml`의 밴드는 `corpus-profile.json`의 p25–p75 원값을 기계 복사하고, 제약이 걸린 항목만 `constraint`에 근거를 적는다(예: `asl_s` 상한 3.2, `cu_share` DES-31 하한 0.35). `evidence_refs`에 `CR-AWARDED-2026`, `GAP-REPORT.md#gaps`를 연결한다. 리뷰 전이 규칙은 `color_light_notes`(장면별 단일 색온도·실용광 키·장소별 색 분리), `camera_vocab`·`beats`(눈·입·손 인서트, 접촉·소품 비트, 이중 리듬, 리빌 전 침묵), `sound_cues`(침묵·onset 밴드), `subtitle_notes`(하단 중앙 1–2행·ASR 대조 QC), `structure`(훅·버튼·엔딩)에 매핑한다.
- **DES-67(`quality_gap.py`·DQP):** `quality-gap-v1`이 GDP 밴드 대비 자사 6편의 거리와 `DQP-01..09` findings를 산출한다. 현재 자사 6편 finding은 `DQP-02`(`cu_share`), `DQP-03`(`onset_rate_per_min`), `DQP-04`(색·모션 4지표 중 2+ 이탈)다. `unmeasured`는 통과로 계산하지 않으며, `wpm_over_video`는 optional, `cu_only_share`는 reference_only다. 보정 전 기본 warning·`gate_strict` 승격 규칙은 DES-61/DES-67 계약을 따른다.
- **부서 체크리스트:** production-director(프로파일 선택·DPLAN 핀), cinematographer(샷 크기 교대·카메라 어휘·인서트 타이밍), lighting-director(장면별 단일 색온도·실용광), performance-director(정지 클로즈업 미세표정·이중 리듬), film-editor(ASL·`<2.5s`·훅 컷·엔딩 몽타주·자막 타이밍), sound-designer(침묵 지점·리빌 전 정적·onset/dB/dynamic_range 수치), production-qa(QA4 `quality_gap.py check`·waiver·`gate_strict` 권고), 나머지 부서는 DES-67 §2.4 표를 따른다.
- **바꾸지 않은 것:** 기존 VLM 기반 `reference_pattern.ai_awarded_short_common` 카드 수치는 덮어쓰지 않았다(방법론 차이). `wpm_over_video`는 corpus n=0이므로 GDP `bands`에 넣지 않고 `optional_metrics`로만 둔다. EP02 단일 값은 기준선으로 쓰지 않는다.

## 9. 재현 명령

작업 루트 = 저장소 루트 `/home/declan/Documents/Projects/Products/04_Skills/Skills-and-Automation/video-skills`, 조사 폴더 = `/home/declan/Documents/Media_Studio/50_기획-조사/2026-12-16-awarded-corpus-to-video-skills`.

```bash
# 1) 코퍼스 프로파일·격차 보고서 재생성 (DES-65)
python3 scripts/corpus_compare.py \
  --corpus-dir /home/declan/Documents/Media_Studio/50_기획-조사/2026-12-16-awarded-corpus-to-video-skills/analysis/corpus \
  --own-dir /home/declan/Documents/Media_Studio/50_기획-조사/2026-12-16-awarded-corpus-to-video-skills/analysis/own \
  --out-profile docs/research/evidence/2026-12-16-awarded-corpus/corpus-profile.json \
  --out-gap-json docs/research/evidence/2026-12-16-awarded-corpus/gap-report-v1.json \
  --out-md docs/research/evidence/2026-12-16-awarded-corpus/GAP-REPORT.md

# 2) GDP 대비 DQP 블록 갱신 (DES-67, 반드시 1번 다음에 실행)
python3 scripts/quality_gap.py report \
  --analysis-dir /home/declan/Documents/Media_Studio/50_기획-조사/2026-12-16-awarded-corpus-to-video-skills/analysis \
  --label own --profile genre-kb/profiles/romance_fantasy.yaml \
  --out-json docs/research/evidence/2026-12-16-awarded-corpus/quality-gap-v1.json \
  --out-md docs/research/evidence/2026-12-16-awarded-corpus/GAP-REPORT.md

# 3) 리뷰·시트 증거 검증과 정적 검사
python3 scripts/reverse_analyze.py review-check \
  --analysis-dir /home/declan/Documents/Media_Studio/50_기획-조사/2026-12-16-awarded-corpus-to-video-skills/analysis \
  --reviews-dir /home/declan/Documents/Media_Studio/50_기획-조사/2026-12-16-awarded-corpus-to-video-skills/reviews \
  --expect corpus=20,own=6 --json
python3 -m pytest tests/test_quality_gap.py -q
python3 qa/check_md_links.py
```

- **입력 원본 위치:** 영상 원본과 측정 JSON·시트·리뷰 원문은 조사 폴더(`analysis/`, `sheets/`, `reviews/`)에만 보관한다. 저장소에는 요약(`corpus-profile.json`, `gap-report-v1.json`, `quality-gap-v1.json`, `GAP-REPORT.md`, `reviews-summary.md`)과 이 보고서만 둔다.
- **시트 계약 확인:** `sheets/*.json` 26장 각각 `frame_count==36`, `timestamps_s` 10+26(0.0–4.5s 0.5s 10장 + 5.0s~duration-0.2 26장), `algorithm`이 `reverse36-v1` 접두, `source_analysis` 존재를 확인한다.
- **산출물:** `docs/research/evidence/2026-12-16-awarded-corpus/{corpus-profile.json,gap-report-v1.json,quality-gap-v1.json,GAP-REPORT.md,reviews-summary.md}` 및 이 연구 보고서. `GAP-REPORT.md`에는 `<!-- DES-67:DQP:BEGIN -->`/`END` 마커 블록이 정확히 1쌍 존재하고 재실행 시 마커 밖 바이트와 `generated_at` 제외 블록 해시가 동일하다.
