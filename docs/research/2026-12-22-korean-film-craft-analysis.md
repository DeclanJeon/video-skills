# 한국영화 연출 클립 31편 프레임 역분석과 video-skills 작법 보완 (2026-12-22)

## 1. 목적과 범위

- **목적:** `/run/media/declan/Data/아카이브/20_영상-소재/한국영화-연출-클립-20261222/`의 한국영화 클립 31편(6.94시간, 5.6GB)을 프레임 계측 + 36프레임 컨택트 시트 판독으로 분석·검토해 video-skills의 연출·감정표현·묘사·액션·조명·구도·카메라 샷·촬영기법 참조를 보완한다.
- **표본:** 31편 전수(확률 표본 아님, 편의 표본). 15편은 연출·촬영 해설 영상(인터뷰/좌담 + 클립), 16편은 명장면·명대사 클립 몽타주. 길이 46.7s~2892.8s(중앙 657.5s), 해상도 26편 1920×1080 + 5편 저해상도(원본 한계).
- **비수상 대조군 없음.** 아래 수치와 문법은 성공 인과가 아니며, '한국영화에서 관찰된 문법'의 참고 분포다.
- **권리:** 클립은 개인 학습·참고용. 원본 재배포·재게시 없음. 프레임 시트·리뷰는 저장소 밖 조사 폴더에 둔다.

## 2. 방법

1. **L1/L2 자동 계측:** `python3 scripts/reverse_analyze.py analyze <VIDEO> --id <ID> --label corpus --out analysis/<ID>.json --summary-md analysis/<ID>.md --asr-model none` (전 프레임 스트림: luma·contrast·sat·warmth·히스토그램·diff·pan, 컷 검출, 얼굴 면적비 -> size_proxy; 오디오 RMS envelope·silence·onset·tempo). 31/31 완료.
2. **컨택트 시트:** `python3 scripts/video_contact_sheet.py <VIDEO> --kind reverse36 --id <ID> --label corpus --out sheets/<ID>.jpg --source-analysis analysis/<ID>.json` (0.0–4.5s 0.5s 간격 10 + 5.0s~duration-0.2 균등 26 = 36프레임). 31/31 시트+manifest 완료.
3. **L3 시각 리뷰:** 31편 각각 36프레임 시트를 판독해 `reviews/<ID>.md`에 `[OBS]`/`[INF]`/`[CRE]`, 전이 규칙(신뢰도 O/P/I) 기록. `python3 scripts/reverse_analyze.py review-check --analysis-dir analysis --reviews-dir reviews --sheets-dir sheets --expect corpus=31 --json` -> `ok:true, violations:0`.
4. **갭 대조:** 관찰 문법을 기존 `shot-grammar-matrix`·`composition-craft`·`lighting-technique-matrix`·`emotion-direction-matrix`·`hand-business-matrix`·`transition-catalog`·`camera-move-catalog`와 대조하고, 기존 문서에 없던 어휘를 새 4항목 관찰 노트 4종 + `SRC-KFILM-CLIPS-20261222` 출처로 추가.
5. **재현:** 중간 산출물 `analysis/`·`sheets/`·`reviews/`·`corpus-summary.json`는 `/run/media/declan/Data/아카이브/20_영상-소재/한국영화-연출-분석-20261222/`에 있다.

## 3. 정량 요약 (31편, p25 / p50 / p75)

| 지표 | p25 | p50 | p75 |
|---|---|---|---|
| 길이(s) | 442.31 | 657.47 | 861.75 |
| 검출 샷 수 | 73.0 | 127.0 | 307.5 |
| ASL(s) | 3.29 | 5.1 | 6.69 |
| CU+MCU 비율 | 0.53 | 0.65 | 0.69 |
| WS+insert 비율 | 0.12 | 0.23 | 0.33 |
| mean_luma | 47.75 | 61.0 | 75.5 |
| mean_sat | 67.0 | 83.9 | 95.25 |
| mean_warmth | 0.02 | 0.03 | 0.04 |
| static_ratio | 0.29 | 0.42 | 0.54 |
| mean_diff | 2.46 | 3.47 | 4.44 |

- 해설·좌담 영상이 섞여 있어 ASL 중앙값(5.10s)이 자사 6편 median(2.70s)보다 길다. 순수 클립·몽타주(예: sdsOSdej7mo 1.48s, MfQIvsbvkZA 2.00s, gIrQyQzRr6w 2.08s, Bp5grALHpsA 2.73s)는 오히려 더 빠르다.
- `static_ratio` 중앙 0.42 — 인터뷰·좌담 컷이 많은 표본 특성.
- 5편은 원본 자체가 저해상도(480p~720p)라 1080p가 존재하지 않음.

## 4. 편별 계측 (ASL 오름차순)

| ID | 제목(요약) | 길이s | 해상도 | 샷 | ASL | CU+MCU | luma | sat | static |
|---|---|---|---|---|---|---|---|---|---|
| sdsOSdej7mo | 한국 영화 드라마 속 사이다 명장면 모음집 | 1081 | 1920x1080 | 728 | 1.48 | 0.67 | 78.6 | 68.2 | 0.21 |
| MfQIvsbvkZA | 한 번 보면 멈출 수 없는 사이다 액션 레전드 모음 | 1113 | 1920x1080 | 556 | 2.00 | 0.65 | 61.0 | 92.5 | 0.31 |
| gIrQyQzRr6w | 역대 한국영화 명장면/명대사/OST 모음 (1997~2023) | 2210 | 1920x1080 | 1063 | 2.08 | 0.63 | 72.4 | 96.8 | 0.69 |
| LFKR4M0sgmc | How Korean Cinema Dominated the Ar | 744 | 1920x1080 | 333 | 2.23 | 0.50 | 56.8 | 84.4 | 0.33 |
| VPECdar_oGw | 명품 배우들의 숨막히는 기싸움 명장면 모음 | 1190 | 1920x1080 | 490 | 2.43 | 0.69 | 62.9 | 82.8 | 0.42 |
| Bp5grALHpsA | 뇌 빼고 봐도 웃긴 한국영화 명장면 모음 (엑기스 모음) | 2893 | 1920x1080 | 1060 | 2.73 | 0.72 | 68.3 | 95.7 | 0.40 |
| DCMBSD8yU8I | 한국 웹툰 명장면들 속 연출의 비밀 | 920 | 1920x1080 | 308 | 2.99 | 0.53 | 117.0 | 69.7 | 0.67 |
| F95lUUuwR4M | 진지한 장면인데 보기만 해도 웃음 나는 한국영화 명장면 TOP | 713 | 1920x1080 | 233 | 3.06 | 0.88 | 61.9 | 104.2 | 0.29 |
| cQAbYTo1EeM | 한국 느와르에 한 획을 그었다는 '그 영화'... 〈신세계〉로 | 508 | 1920x1080 | 145 | 3.51 | 0.54 | 59.2 | 67.1 | 0.20 |
| gWljJkCFvPM | [영상법칙] 잘 찍은 롱테이크의 3가지 비밀 | 605 | 1920x1080 | 169 | 3.58 | 0.28 | 61.5 | 66.9 | 0.42 |
| oxi0A95sNYQ | [영화vs영화] 연출 공부는 결국 이 방법밖에 없더라고요. | 549 | 1920x1080 | 147 | 3.73 | 0.53 | 40.7 | 79.3 | 0.42 |
| AlSvvC74WY4 | when the director breaks all the r | 592 | 1920x1080 | 152 | 3.90 | 0.52 | 47.4 | 90.3 | 0.30 |
| ZNRMRo1RNIg | Why PARASITE Is Impossible To Repl | 1608 | 1920x1080 | 378 | 4.25 | 0.50 | 39.2 | 79.9 | 0.48 |
| WDv3KEt6LWQ | The Film That Changed South Korea  | 798 | 1920x1080 | 181 | 4.41 | 0.60 | 42.2 | 68.6 | 0.53 |
| c27OsW3R9kc | What is Korean New Wave Cinema? Fe | 451 | 1920x1080 | 100 | 4.50 | 0.66 | 50.1 | 54.4 | 0.57 |
| gBfS2tuMgUk | Oldboy/올드보이 (2003) - Lee Woo-jin's | 122 | 640x276 | 24 | 5.10 | 0.58 | 112.1 | 50.8 | 0.19 |
| Z_YVbiOoGeU | 봉준호 감독은 앵글을 어떻게 활용하는가 | 627 | 1280x720 | 117 | 5.36 | 0.42 | 62.8 | 94.8 | 0.51 |
| v0NDjaP1WCg | 한국영화 명작 명장면들 | 400 | 1920x1080 | 74 | 5.41 | 0.72 | 60.3 | 100.4 | 0.17 |
| mVptlRo9Fqs | OldBoy Climax scene   explains why | 396 | 854x376 | 72 | 5.50 | 0.67 | 52.1 | 104.8 | 0.46 |
| TzUpULpTivc | 한국영화 최고의 등장씬 TOP 10 | 657 | 1920x1080 | 111 | 5.92 | 0.86 | 79.0 | 96.8 | 0.39 |
| JFfwgv8b3kY | 'Oldboy' Director Park Chan-wook B | 804 | 1920x1080 | 127 | 6.33 | 0.72 | 168.4 | 46.2 | 0.60 |
| 8MLYy76NVMg | 오대수에게 진실을 알려주는 이우진 (유지태 28살 때 연기)  | 154 | 1920x1080 | 24 | 6.41 | 0.58 | 36.0 | 91.1 | 0.49 |
| VvDGkaZ7zlQ | 단 한 번의 실수도 용납되지 않는 영화 원테이크 기법 I 원쇼 | 1979 | 1920x1080 | 307 | 6.45 | 0.62 | 153.4 | 45.1 | 0.68 |
| dPHvhO6UUaM | 롱테이크 촬영이 특별한 이유 | 672 | 1280x720 | 97 | 6.93 | 0.46 | 47.1 | 92.0 | 0.30 |
| XxIFvOqcCU0 | 모두의 가슴을 뜨겁게 한 한국 재판 영화 최고 명장면, "국가 | 658 | 1920x1080 | 94 | 7.00 | 0.66 | 48.1 | 93.5 | 0.20 |
| D5qyna6kcGA | Parasite Analysis — Bong Joon Ho's | 474 | 1920x1080 | 53 | 8.94 | 0.45 | 32.6 | 99.4 | 0.55 |
| bP-eqx2X9AY | 'Parasite' Director Bong Joon-ho B | 799 | 1920x1080 | 87 | 9.19 | 0.69 | 105.7 | 48.9 | 0.46 |
| LJO7-pN9hAk | 가슴에 와 닿는 한국영화 속 명대사 | 434 | 1920x1080 | 30 | 14.47 | 1.00 | 64.4 | 110.8 | 0.62 |
| pTMEbY2IGxs | 살인의 추억) 박노식 기찻길 씬 | 47 | 1920x1080 | 3 | 15.56 | 0.67 | 24.2 | 83.9 | 0.18 |
| fdwlJk6PkSA | DECISION TO LEAVE   Park Chan-wook | 286 | 1920x1080 | 3 | 95.46 | 0.67 | 50.3 | 35.5 | 0.91 |
| o_YmI8lA7zk | 살인의 추억 (long take cut) | 118 | 480x272 | 1 | 118.03 | 1.00 | 93.0 | 63.0 | 0.00 |

## 5. L3 관찰에서 반복된 문법과 기존 문서 대비 갭

31편 리뷰(`reviews/<ID>.md` §10·§11)에서 반복된 전이 규칙을 모아 기존 문서와 대조했다. 상태: `있음`(기존 문서에 이미 명시), `부분`(인접 항목만 존재), `없음`(신규 관찰 어휘).

| 영역 | 관찰 문법 (근거 클립·타임코드) | 기존 문서 대비 | 반영 위치 |
|---|---|---|---|
| 카메라·샷 | 정면 양분 극클로즈업 대면 — 두 얼굴이 화면 좌우를 채움 (VPECdar_oGw 953.1s; 8MLYy76NVMg 46.6s) | 부분: SG-01~08은 OTS 중심 | `cinematographer/references/korean-film-shot-notes.md` |
| 카메라·샷 | 뒷모습 시선 앵글 — 인물 뒤에서 시선 방향의 배경을 크게 (Z_YVbiOoGeU 0–5s; v0NDjaP1WCg 52.4s) | 없음 | 〃 |
| 카메라·샷 | 전경 차단 기둥·문틀 — 기둥·줄무늬 벽이 화면을 가로지름 (AlSvvC74WY4 0–5s; bP-eqx2X9AY 100.3s) | 부분: composition-craft '깊이 평면과 전경' | 〃 |
| 카메라·샷 | 통과(pass-through) 블로킹으로 컷 없는 시점 전환 (o_YmI8lA7zk 32.1s; pTMEbY2IGxs 21.6s) | 없음 | 〃 |
| 카메라·샷 | 수직 계단·층계 위계 (D5qyna6kcGA 98.7–117.5s; ZNRMRo1RNIg 261.5s) | 부분: composition-craft '카메라 높이' | 〃 |
| 카메라·샷 | 색 포인트 대비 — 무채색 공간에 원색 한 점 (o_YmI8lA7zk 54.6–59.2s; AlSvvC74WY4 0s) | 부분: '대비와 친화' | 〃 |
| 카메라·샷 | 문·통로 통과 전진 트래킹 (LFKR4M0sgmc 0.5–5s; D5qyna6kcGA 98.7s) | 있음: CAM01/ONE04 | 〃 (연결만) |
| 카메라·샷 | 화면 내 간판·텍스트로 시대·장소 표시 (LFKR4M0sgmc 93.6s; bP-eqx2X9AY 671–735s) | 부분 | 〃 |
| 카메라·샷 | 사물·사진·문서 훑기 연쇄 인서트 (8MLYy76NVMg 0.5–5s, 106–141.8s) | 부분: SG-17 | 〃 |
| 카메라·샷 | 항공 부감·탑다운 (sdsOSdej7mo 0–5s; Z_YVbiOoGeU 203.8s) | 있음: FAM02 | 〃 |
| 카메라·샷 | 디테일 인서트 → 틸트업 인물 공개 (cQAbYTo1EeM 0–2.5s) | 없음 | 〃 (2회차 추가) |
| 카메라·샷 | 걸어오는 인물 받는 후퇴 트래킹 (MfQIvsbvkZA 0–5s) | 있음: CAM02 | 〃 (2회차 추가) |
| 조명 | 야간 단일 실용광(손전등·간판) + 측면 하드 키 (pTMEbY2IGxs 0–46s) | 있음: LT-PRACTICAL·LT-HARD | `lighting-director/references/korean-film-lighting-notes.md` |
| 조명 | 현재(어둡고 차가운) vs 회상(밝고 따뜻한) 색온도 분리 (gBfS2tuMgUk 0–5s vs 37–75s) | 없음 | 〃 |
| 조명 | 단색 형광 복도 (JFfwgv8b3kY 37–197s; AlSvvC74WY4 0–5s; D5qyna6kcGA 342.3s) | 부분 | 〃 |
| 조명 | 장면 전환 색온도 극단 대비 (LFKR4M0sgmc; sdsOSdej7mo) | 부분 | 〃 |
| 조명 | 감정 정점 한 컷의 색조 이중노출 (mVptlRo9Fqs 177.0s) | 없음 | 〃 |
| 조명 | 손전등 역광 실루엣 (pTMEbY2IGxs 0–5s) | 있음: LT-RIM | 〃 |
| 연기·감정 | 얼굴 ECU 롱홀드 8–20초, 미세 표정만 (gBfS2tuMgUk 0–19.8s; mVptlRo9Fqs 201.7s) | 부분 | `performance-director/references/korean-film-acting-notes.md` |
| 연기·감정 | 손의 열고 닫힘 인서트로 '놓아줌' (gBfS2tuMgUk 98.7–103.4s) | 부분: hand-business 8행 | 〃 |
| 연기·감정 | 초점 없는 시선 (mVptlRo9Fqs 0–5s) | 부분 | 〃 |
| 연기·감정 | 정면 양분 대면 표정(한쪽 미소·한쪽 굳음) (VPECdar_oGw 953.1s; 8MLYy76NVMg 76.4s vs 46.6s) | 없음 | 〃 |
| 연기·감정 | 소품을 집어 들고 내려놓는 손동작 (8MLYy76NVMg 0.5–5s, 94.2s) | 부분 | 〃 |
| 연기·감정 | 침묵 속 청자 반응 컷어웨이 | 있음: DES-31 | 〃 (연결만) |
| 편집 | 챕터·작품 타이틀 카드 2–3초 (D5qyna6kcGA 61.2s/80.0s; VPECdar_oGw 99.8s) | 부분 | `film-editor/references/korean-film-editing-notes.md` |
| 편집 | 경고 카드 3–5초 정적 홀드·재고지 (WDv3KEt6LWQ 0–5s, 322.2s; fdwlJk6PkSA 16.3s) | 없음 | 〃 |
| 편집 | 해설 영상 명도·모션 교차(밝은 스튜디오 고정 ↔ 어두운 클립 무빙) (bP-eqx2X9AY; JFfwgv8b3kY; VvDGkaZ7zlQ) | 부분 | 〃 |
| 편집 | 색온도 반전 하드컷 (LFKR4M0sgmc; o_YmI8lA7zk) | 부분 | 〃 |
| 편집 | 주장-증거 교차(뉴스·통계·수치 카드) (WDv3KEt6LWQ 417.3s·702.7s; oxi0A95sNYQ 113.7s·157.1s·200.6s) | 부분 | 〃 |
| 편집 | 분할 화면 상하 쌓기 (oxi0A95sNYQ 0–5s) | 부분 | 〃 |
| 편집 | 상단 작품 라벨 + 하단 자막 이원 정보 (Bp5grALHpsA; F95lUUuwR4M) | 없음 | 〃 (2회차 추가) |

- **손 연기·행동(액션):** 액션 계약(DES-12)의 샷 팔레트가 다루지 않는 '통과 블로킹·전경 차단·후퇴 트래킹'을 shot-notes에 추가했다. `references/action-verb-lexicon.yaml`(ST05 린터용)과 `hand-business-matrix.csv`(8행 고정, 테스트가 행 수를 고정)는 수정하지 않았다.
- **매트릭스 행 추가는 하지 않았다:** `shot-grammar-matrix`(22행 고정 테스트), `lighting-technique-matrix`(11행 고정), `emotion-direction-matrix`(34감정 연동 규칙)는 행 수·연결 규칙이 테스트로 고정돼 있어, 신규 어휘는 별도 관찰 노트 4종으로 분리하고 각 부서 SKILL.md에서 조건부 로드하도록 연결했다.

## 6. 반영한 변경

1. `video-preproduction-skills/cinematographer/references/korean-film-shot-notes.md` — 신규(샷·구도·카메라 15항목).
2. `video-preproduction-skills/lighting-director/references/korean-film-lighting-notes.md` — 신규(조명·색 7항목).
3. `video-preproduction-skills/performance-director/references/korean-film-acting-notes.md` — 신규(연기·감정표현 6항목).
4. `video-preproduction-skills/film-editor/references/korean-film-editing-notes.md` — 신규(편집·전환 9항목).
5. 각 부서 `SKILL.md`에 조건부 로드 문단 1개씩 추가(cinematographer·lighting-director·performance-director·film-editor).
6. `references/knowledge-source-registry.csv`에 `SRC-KFILM-CLIPS-20261222`(internal corpus, INT, 2026-12-22) 등록.
7. `video-preproduction-skills/tests/test_korean_film_craft_notes.py` — 4항목 형식·출처 등록·조건부 로드 테스트 3개.

기존 장르 카드(`genre-cards/*.yaml`)와 매트릭스 CSV는 수정하지 않았다.

## 7. 반복 점검 루프 기록

- **1회차 (계측+시트):** 31/31 `reverse-analysis-v1` JSON, 31/31 reverse36 시트+manifest. 실패 0. `reverse_analyze.py review-check` 초기 실행에서 §11 기준선 토큰 누락(BASELINE 97건) 발견 → 31편 §11에 자사 6편 median 기준선 줄 추가 → `ok:true, violations:0`.
- **2회차 (리뷰 누락 재점검):** 31편 리뷰의 전이 규칙을 영역별로 재대조해 1회차 반영에서 빠진 3개 어휘 발견 — '디테일 인서트→틸트업 인물 공개', '걸어오는 인물 받는 후퇴 트래킹', '상단 작품 라벨+하단 자막 이원 정보' → 해당 노트에 추가.
- **3회차 (검증):** `pytest video-preproduction-skills/tests/test_korean_film_craft_notes.py test_craft_references.py test_shot_grammar.py test_direction_matrix.py qa/test_knowledge_source_registry.py qa/test_hands_and_lighting_technique.py` 81 passed(추가 항목 반영 후 84 passed). `check_skills.py` OK. `qa/run_gates.py --quick` 베이스라인: pre-pytest 1876 passed / check-skills OK / root-pytest 기존 실패 1건(`test_no_orphan_root_scripts`, `decision_*.py` — 이번 작업과 무관한 기존 실패).

## 8. 한계

- 31편은 **편의 표본**이고 비수상·비교 대조군이 없다. 관찰 문법은 인과 증거가 아니다.
- 15편은 해설·좌담 영상이라 계측 분포에 인터뷰 컷(정적·밝은 배경)이 섞여 있다. 수치는 포맷별로 해석해야 한다.
- L3 판독은 영상당 36프레임(훅 0–4.5s 10장 + 균등 26장)만 보았고 연속 재생·오디오 청취·ASR은 하지 않았다. `review-check`의 커버리지 요구와 동일한 한계다.
- 프레임 안 얼굴 면적비(YuNet)는 샷 크기 프록시이며 실제 샷 크기를 보증하지 않는다.
- 5편은 원본 자체가 저해상도(480p~720p)다.

## 9. 4회차 추가 누락 점검 (2026-12-22)

2회차 이후 리뷰 §10 규칙 92개를 다시 대조하여 6개 어휘를 추가했다(모두 기존 노트에 없던 것).

| 영역 | 관찰 문법 (근거 클립·타임코드) | 반영 위치 |
|---|---|---|
| 카메라·샷 | 낮은 상을 둘러앉은 대칭 대좌 (VPECdar_oGw 0–5s) | `korean-film-shot-notes.md` |
| 카메라·샷 | 권력 구조는 원경, 감정은 CU로 스케일 교대 (XxIFvOqcCU0 0–1.5s/135.6s; cQAbYTo1EeM 206.3s/327.1s) | 〃 |
| 카메라·샷 | 스윙 순간의 모션블러 인서트 (MfQIvsbvkZA 270.9s) | 〃 |
| 편집 | 분석 그래픽 오버레이(파형·수치 카드·화살표) (AlSvvC74WY4 75.4s·286.8s; oxi0A95sNYQ 113.7s·157.1s·200.6s) | `korean-film-editing-notes.md` |
| 편집 | 좌우 대칭 좌담과 단일 색 배경 (fdwlJk6PkSA 27.5–286.2s) | 〃 |
| 조명 | 장면별 단색 조명으로 구분 (TzUpULpTivc 292.0s·135.0s) | `korean-film-lighting-notes.md` |

## 10. QA2 재점검: 전 샷 프레임 판독 (2026-12-22)

**앞선 완료 판정의 결함.** §1–9의 L3 판독은 영상당 36프레임(총 1,116장)이었다. 리뷰 7편의 수치가 계측 JSON과 달랐고(§2에 정정 줄 추가), 일부 리뷰에는 추측 표기가 남아 있다. 리뷰 §10 규칙은 36프레임 기준이다.

**재점검 방법.** 검출 샷 7,267개에서 샷당 1장 이상(긴 샷은 약 4초 간격) 총 8,762프레임(누락 0)을 197페이지로 만들어 읽기 전용 에이전트 8개가 전부 열었다(각자 보고: 197/197).

**반영.** 후보 30개를 근거 타임코드 프레임으로 직접 대조해 29개 반영(제외 1: 한 컷 안 색온도 분할). 나머지 에이전트 후보는 대조하지 않아 반영하지 않았다(원문: 조사 폴더 `qa2/reports/`).

**고친 오류.** 카메라 ID 연결 3건, 대면 항목의 SG/EMO 연결, 과거·현재 색 방향 단정, 색온도 중복 3항목 통합, 해설 포장 8항목을 영화 편집과 분리.

**남은 한계.** 정지 프레임만 봄(움직임·연기 타이밍·소리 미확인). 컷 검출이 놓친 전환은 4초 간격 표본에 의존. 표본에 드라마·외국 영화·해설 영상이 섞여 있음.

## 11. QA3: 남은 후보 대조와 액션 연속 프레임 판독 (2026-12-22)

- **후보 대조:** QA2에서 반영하지 않은 후보를 원 보고자가 아닌 에이전트 4개가 프레임을 다시 뽑아 확인했다.
- **액션 판독:** 에이전트 2개가 격투·추격 구간을 8fps(일부 24fps) 연속 프레임으로 보고 접촉·컷·반응 순서를 기록했다(74건). 외국영화 구간이 섞여 있다.
- **병합:** 채택 231건에서 중복 18건을 합쳐 213건(shot 68, act 111, light 18, edit 16; 외국영화 근거 21).
- **표본 재대조:** 무작위 20건(정지 13, 액션 7)의 묘사 화면을 주 작업자가 확인해 20/20 일치. 컷 길이 수치는 다시 재지 않았다.
- **산출:** `cinematographer/references/korean-film-observed-catalog.csv`, 부서 4곳 SKILL에서 area 필터로 조건부 읽기.
- **한계:** 나머지 193건은 에이전트 1개의 확인만 거쳤다. `origin=korean_collection`은 드라마 구간을 포함할 수 있다. 소리는 확인하지 않았다.

### 11.1 독립 검증과 수정

- 리뷰어가 카탈로그 36행을 기존 프레임 시트로 판정: supported 32, partly 3, unsupported 1. 셸이 없어 프레임 재추출과 테스트 실행은 하지 않았다.
- 수정: 틀린 행 삭제, 잘못된 근거 제거, 과한 표현 수정, 중복 병합, 액션 X행 검색 안내, 링크 해석 테스트 추가. 현재 카탈로그는 211건(shot 68, act 109, light 18, edit 16; 외국영화 근거 21).
- 표본 밖 행에도 비슷한 비율의 부분 불일치가 남아 있을 수 있다. 행을 쓰기 전에 근거 프레임을 확인한다.
