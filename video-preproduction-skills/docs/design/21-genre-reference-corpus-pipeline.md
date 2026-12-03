# 21 — 장르 레퍼런스 코퍼스 파이프라인: 수집·분해·비전 분석·연출 도출

- 문서 ID: `DES-21` · 상태: `draft-r1` · 작성일: 2026-12-01
- 총괄: [장르 인식 오케스트레이션 설계](../../../docs/superpowers/specs/2026-12-01-genre-aware-orchestration-design.md)
- 정본 범위: 장르별 YouTube 샘플 수집(flucto), 샷·씬 분해, 키프레임 추출, 비전 주석(`claude-sonnet-5-5`), 장르 집계와 판별 특징 추출, 카드 초안, 검수, 비용·권리 게이트. 카드 양식은 [DES-20](20-genre-direction-rag.md), 장르 목록은 [DES-19](19-genre-taxonomy.md).
- 선행 실행 교훈: [AI 영상 레퍼런스 분석 설계](../../../docs/ai-video-reference-enhancement-design.md) §1.2 — 비전 꺼짐 → 서사 `UNKNOWN`, 표본화·과소 분할 2/20건, 생존자 편향, n=2 패턴의 과대 일반화
- 확인한 도구 [O]: `flucto 1.25.2` (`search`, `discover`, `info`, `download`, `md`, `analyze --craft --allow-vision-api --dry-run`, `craft build`), `ffmpeg`, `claude-sonnet-5-5`(이미지 입력), Claude Code `2.1.332`

> **파일럿 반영(2026-12-01)**: 로판 10편 파일럿 결과 [보고서](../../../docs/research/2026-12-01-genre-corpus-pilot-rofan.md)에 따라 §5.2(분할)·§5.3(프레임)·§6.4(신뢰도)·§4.3(표집)이 아래 항목으로 **수정 예정**이다: P-1 분할 정본 = ffmpeg scene>0.15 + 병합·분할 보정(flucto 기본값 불사용, 컷 약 절반 누락 [O]) · P-2 판독 시 F(거짓분할)/M(놓친 컷) 플래그 필수 · P-3 샷당 프레임 3장 · P-4 다른 장르 동시 표집 · P-5 표본 상향·채널당 1편 · P-6 사람 표본 검사·이중 주석을 파일럿 합격 조건으로 복원 · P-7 자막 비의존 · P-8 하위 유형 분리 · P-9 구독자 수 보충 · P-10 실행기 분리 선행. 단순 픽셀 차이 자동 보정은 시험에서 불충분(M AUC 0.81·정밀도 28%, F AUC 0.73)했다.

> **파일럿 2 반영(2026-12-01)**: [로판 vs 오피스 비교](../../../docs/research/2026-12-01-genre-corpus-pilot2-rofan-vs-office.md) 결과, 16편으로는 장르 특유 특징이 우연과 구별되지 않았다(가족오류 보정 최저 p=0.15). 추가·수정: **P-3 효과 입증**(3프레임으로 정적 87→73%) · **P-5 수정**(장르당 AI 상위 6+하위 3+사람 3 이상, 가능하면 15편+) · **P-11 구간 표집(0·40·75%) 필수** · **P-12 AI 여부·장르 적합은 시트 확인 후 확정**(제목·썸네일 판정으로 8편 중 3편 오분류/부적합) · **P-13 영상 단위 집계 + 순열 기준선 + 가족오류 보정을 게시 조건으로** · **P-14 κ<0.70 필드(카메라 움직임 0.60)는 후보 근거 금지, 판독 방법 변경 후 재측정**. §6.4의 이중 주석은 같은 모델 재판독으로 대체할 수 없다(독립 판독 또는 사람 검사 필요).

> **구현 현황(2026-12-01)**: 1차 도구를 [`genre-kb/`](../../../genre-kb/README.md)에 구현했다 — 판독 스키마 v3(카메라 움직임 제외), 3구간·3프레임 시트 생성, 판독 배치(plan·dry-run·run(승인 필요)·validate), 영상 단위 집계와 순열·FWER 판정(신뢰도 게이트 포함). 테스트 23개 통과(합성 데이터에 심은 효과 검출, 귀무에서 거짓 양성 ≤2/12, 외부 호출 거부 등). 파일럿 2 실데이터 회귀 결과는 동일("후보 없음"). [웨이브 1 결과](../../../docs/research/2026-12-01-genre-corpus-wave1.md): 4개 장르 45편, 헤드리스 배치 96시트 판독(검증 통과 94/96, 재시도 후), 호러 저조도·하이키만 보정 후 통과(양성 대조), 나머지 장르 특징은 미확정, **AI/사람 출처 판정(제목·시트 모두)은 부정확해 분석 근거에서 제외**. 아직 미구현: 검색·선별(§3~4), 다운로드 승인 게이트, 자동 카드 초안(§8).

## 1. 원칙

1. **근거 없는 연출 규칙은 만들지 않는다.** 모든 지시는 영상 순간·통계 밴드·구조 서술 중 하나 이상의 근거 ID를 가진다.
2. **"자주 나온다"가 아니라 "이 장르에서 유독 나온다"를 찾는다.** 공통 관습(모든 드라마에 있는 것)은 기본 부서 지침의 몫이다. 카드에는 **판별 특징**(§7.2)만 올린다.
3. **AI 생성작과 기준작을 함께 본다.** 목표 도메인(AI 드라마)의 실제 관습 + 사람이 만든 기준작의 숙련된 관습. 둘의 차이는 "AI 드라마가 놓치는 것" 지시로 쓴다.
4. **신호는 flucto, 의미는 비전 모델, 판단은 사람.** flucto는 샷 경계·밝기·움직임·무음 비율, 모델은 샷 크기·구도·서사 기능, 사람은 승격 승인을 맡는다.
5. **원본은 저장소 밖.** 영상·프레임·접촉 시트는 `~/Documents/research/genre-corpus/`에 두고, 저장소에는 파생 데이터만 넣는다.

## 2. 전체 흐름과 산출물

```
CR-<날짜>-<웨이브> (corpus run)
 ├─ 0 plan        queries.yaml                (장르별 검색 계획)
 ├─ 1 search      search/<facet>/*.json       (flucto search/discover 원결과)
 ├─ 2 select      candidates.csv, selection.csv (점수·층화 결과)
 ├─ 3 acquire     videos/<vid>.mp4, captions/<vid>.md   ← 승인 게이트 G-DL
 ├─ 4 segment     analyze/<vid>/…(flucto CSV), shots.json (검증·재측정 후 정본)
 ├─ 5 frames      frames/<vid>/<shot>.jpg, sheets/<vid>/sheet-NN.jpg
 ├─ 6 annotate    ann/<vid>/shots.jsonl, scenes.jsonl   ← 승인 게이트 G-VIS
 ├─ 7 structure   structure/<vid>.json         (영상별 지표·비트·장치)
 ├─ 8 aggregate   agg/<facet>.json             (밴드·빈도·판별 점수)
 ├─ 9 draft       drafts/<card>.yaml           (카드 초안, 근거 ID 포함)
 ├─ 10 review     review/<card>.md             (독립 검수 결과)
 └─ 11 publish    → 저장소 genre-kb/cards, evidence, moments (파생만)
```

모든 단계는 **멱등**이다. 입력 해시가 같으면 건너뛰고, `run_manifest.json`에 단계별 상태·해시·비용·실패를 남긴다. 중단되면 마지막 완료 단계부터 재개한다.

## 3. 단계 0 — 검색 계획

장르 항목(DES-19 §5)마다 질의를 자동 생성한다.

```yaml
facet: subgenre:regression
strata:
  ai_generated:
    - "{ko} AI 드라마"              # 회귀 AI 드라마
    - "{ko} 숏드라마"
    - "AI short drama {en}"
    - "AI 短剧 {zh}"
  human_made:
    - "{ko} 드라마 명장면"
    - "{en} drama scene"
  contrast_low: from ai_generated results, low views/subs
length_targets: {micro_ep: 3, short_ep: 3, long_ep: 3, feature: 1}
platform: youtube
limit_per_query: 20
```

- `{ko}/{en}/{ja}/{zh}`는 항목 별칭에서 고른다(대표 별칭 1개 + 빈도 상위 1개).
- 플랫폼 카드(`platform:*`)용 질의는 장르를 섞어 넓게 뽑는다. 플랫폼 관습은 장르를 가로지르기 때문이다.
- 매체 카드(`medium:anim_3d` 등)는 기준작 비중을 높인다(AI 3D 애니 표본이 적을 수 있음 [U]).

## 4. 단계 1~2 — 검색과 선별

### 4.1 검색

```
flucto search "<질의>" --platform youtube --limit 20 --json      # 결과: videos[], sources[], status
flucto discover "<질의>" --platform youtube --limit 20 --sort popularity --json
flucto info <url> --json                                          # 조회수·구독자·길이·게시일
```

- 질의 문자열은 argv로 넘기고 셸 보간하지 않는다(flucto-media-research 규칙).
- 예산: 장르당 검색 호출 ≤6, 호출당 60초. `status`와 `sources` 부분 실패를 기록한다. 결과 0건도 기록한다(커버리지 근거).

### 4.2 후보 점수

```
outlier   = log10(views+1) − log10(subs+1)                      # 구독자 대비 조회 (노출 지표일 뿐 품질 아님)
recency   = exp(−age_days / 365)
fit_len   = 1 if duration ∈ length_target 구간 else 0.3
fit_genre = 제목·설명의 별칭 일치 수(0~3)/3 + 비전 사전검사(§4.4) 결과
ai_mark   = 제목·설명·채널의 AI 고지 (ai_generated 층만)
score     = 0.35·z(outlier) + 0.15·recency + 0.2·fit_len + 0.3·fit_genre
```

### 4.3 층화 표집

장르 리프당 목표 **10편**(웨이브 1 기준).

| 층 | 편수 | 조건 |
|---|---|---|
| AI 생성 상위 | 5 | score 상위, 채널당 ≤2편, 길이 구간 분산 |
| 사람 제작 기준작 | 3 | 공식 클립·예고편·단편 우선, 길이 구간 분산 |
| AI 생성 하위 대조 | 2 | `outlier` 하위 25%, 같은 장르 일치 |

언어는 가능하면 2개 이상 섞는다. 한 장르에서 8편이 안 모이면 `insufficient_sample`로 표시하고, 그 장르 카드는 `seed`에 머문다.

### 4.4 장르 적합 사전검사 (싼 비전)

제목만으로는 장르가 틀릴 수 있다. 다운로드 전에 **썸네일 1장 + 제목**으로 모델에게 "이 영상이 `<장르>`의 예시인가: yes/no/unsure + 이유"를 묻는다. `no`는 제외, `unsure`는 다운로드 후 단계 6 씬 패스에서 다시 판정한다. 비용은 영상당 이미지 1장이다.

## 5. 단계 3~5 — 확보·분할·프레임

### 5.1 확보 (승인 게이트 G-DL)

- 승인 단위: 실행 1회의 편수·예상 용량·저장 위치. 승인 전에는 `selection.csv`까지만 만든다.
- `flucto download <url> --format mp4 --output-dir …/videos --json` (720p 이하), `flucto md <url> --language auto --json`(자막). 자막이 없으면 STT로 몰래 대체하지 않는다. 필요하면 로컬 whisper를 **명시적으로** 실행하고 그 사실을 기록한다.
- 장편(>30분)은 전체를 받되 분석은 §5.3 창 표집을 쓴다.

### 5.2 분할

```
flucto analyze <video.mp4> --craft <craft_dir> -o analyze/<vid> --json        # 비전 API 끔
```

- 컷 안의 시간축·연출 라벨(샷 크기·앵글·비트·대사)이 필요하면 에이전트 비전 분석 [절차](../../concept-benchmark/references/flucto-shot-analysis.md)(`flucto analyze prepare|merge`)를 쓴다. 이 경로의 라벨은 추정이며 위 신호 기반 검증 규칙은 그대로 적용한다.
- `craft_dir`: `flucto craft build --skills <이 저장소 부서 SKILL 폴더 복사본> -o craft/`로 만든다(기존 실행 방식 [O]).
- **검증 규칙** (하나라도 걸리면 재측정):
  - `manifest.segmentationMode.mode == "sampled"`
  - 분당 샷 수 < 3 또는 > 60 (매체별 범위는 `genre-kb/tools/seg_bounds.yaml`)
  - 최장 샷 > 길이의 20%(무성 롱테이크 의도작은 예외 라벨)
- 재측정: `ffmpeg -i v.mp4 -vf "select='gt(scene,0.30)',showinfo" -f null -` → 경계 목록. 두 결과의 경계 일치율(±0.2초)이 0.8 이상이면 flucto를, 아니면 ffmpeg 결과를 정본으로 하고 이유를 기록한다.
- 정본 `shots.json`: `[{shot_id, start_s, end_s, dur_s, motion, luma_mean, luma_std, rms, silence_ratio, boundary_src}]`

### 5.3 프레임과 접촉 시트

- 샷마다 중간 프레임 1장. 3초가 넘는 샷은 처음·중간·끝 3장(카메라 움직임 추정용).
- 512px 긴 변, JPEG q=85, `sha256`으로 캐시.
- **접촉 시트**: 4×4 격자 16칸, 칸마다 `shot_id · 시작 타임코드 · 길이` 라벨. 3장짜리 샷은 한 칸에 가로 3분할로 넣는다.
- 장편·롱폼 창 표집: 처음 3분은 전량, 이후 매 5분마다 2분 창 + 막 전환 후보(무음 비율·밝기 급변 지점) 주변 1분. 영상당 시트 상한 24장.

## 6. 단계 6 — 비전 주석 (승인 게이트 G-VIS)

### 6.1 실행 방식

- 모델: 기본 `anthropic/claude-sonnet-5-5`. 설정 `genre-kb/tools/annotate.yaml`에서 바꿀 수 있다.
- 실행기 어댑터 2종:
  - **Pi**: 서브에이전트(허용된 경우) 또는 현재 세션 순차 실행. 시트 이미지를 `read`로 열고 스키마 JSON을 반환한다.
  - **Claude Code 헤드리스**: `claude -p --model claude-sonnet-5-5 --output-format json` + 작업 파일(프롬프트, 이미지 경로, 스키마)
- `annotate_batch.py`는 모델을 직접 부르지 않는다. **작업 파일 생성 → 결과 검증(jsonschema) → 실패 시 1회 재요청 → 그래도 실패면 `invalid`로 기록**만 한다. 실행기를 갈아 끼울 수 있다.
- 승인 단위: 모델·시트 수·예상 비용(§9 공식, `--dry-run`)·외부 전송 사실. 결과에 `transmittedExternally: true`, 모델 ID, 시각을 기록한다.

### 6.2 패스 A — 샷 주석 (시트 1장 = 샷 16개)

통제 어휘는 기존 축(`direction.*`)과 부서 어휘에 맞춘다. 스키마(요약):

```json
{
  "shot_id": "S0123",
  "shot_size": "ECU|CU|MCU|MS|MLS|LS|ELS|insert|ots|pov|unknown",
  "angle": "eye|high|low|overhead|dutch|unknown",
  "camera_motion": "static|pan|tilt|push_in|pull_out|track|handheld|orbit|zoom|unknown",
  "composition": ["center","rule_of_thirds","symmetry","negative_space","frame_in_frame","deep_staging"],
  "lighting": {"key": "high_key|low_key|mixed", "contrast": "low|mid|high", "motivated_source": "window|practical|neon|sun|unknown"},
  "palette": {"temp": "warm|neutral|cool", "saturation": "low|mid|high", "dominant": ["#hex", "…"]},
  "subjects": {"count": 0, "faces_visible": 0, "expression": ["neutral","smile","cry","anger","shock","fear","contempt","unknown"]},
  "blocking": "single|two_shot_facing|two_shot_side|group|crowd|empty",
  "on_screen_text": {"present": true, "kind": "caption|title|ui_overlay|sign|speech_bubble", "position": "top|center|bottom"},
  "vfx": ["none","particles","glow","magic","ui_system","slowmo","speed_ramp","transition_fx"],
  "anim_markers": ["smear","impact_frame","speed_lines","hold","chibi_switch"],
  "comic_markers": ["panel_border","speech_bubble","sfx_lettering","screentone"],
  "ai_artifacts": ["face_drift","hand_error","text_garble","physics_error","none"],
  "confidence": 0.0
}
```

모든 필드는 `unknown`을 허용한다. 모델이 모르면 `unknown`을 쓰도록 프롬프트에 명시하고, 지어내지 않도록 한다.

### 6.3 패스 B — 씬·서사 주석

입력: 씬 묶음(인접 샷 + 자막 구간) 시트 1~2장 + 해당 구간 자막 텍스트 + 패스 A 결과.

```json
{
  "scene_id": "SC014", "span": [312.4, 368.9],
  "narrative_function": "hook|setup|inciting|escalation|reversal|reveal|climax|payoff|cliffhanger|recap|transition",
  "emotion_beat": "tension|flutter|humiliation|catharsis|sadness|fear|laughter|awe|unknown",
  "genre_markers_observed": [{"facet": "subgenre:regression", "marker": "죽음 직후 과거 깨어남", "confidence": 0.8}],
  "hook_mechanics": {"applies": true, "device": "face_first_emotion|shock_line|visual_anomaly|text_promise|sound_hook|in_media_res", "time_to_device_s": 0.7},
  "dialogue_density": "none|low|mid|high",
  "music_role": "none|bed|sting|montage|theme",
  "structural_note": "내용 없는 구조 서술 1~2문장",
  "content_leak_check": "pass"
}
```

`structural_note`는 DES-09 바꿔 넣기 시험을 통과해야 한다(인물·대사·고유 사건 없음). 검증기는 `leak_scan`과 고유명사 탐지로 확인한다.

### 6.4 신뢰도 관리

- **이중 주석**: 시트의 10%를 다른 실행(다른 시드 또는 다른 모델)으로 다시 주석한다. 필드별 일치도를 잰다(범주형 Cohen's κ, 다중선택형 Jaccard).
- κ < 0.6인 필드는 그 실행에서 `low_reliability`로 표시하고, 집계에서 판별 특징 근거로 쓰지 않는다(기술 통계에만 쓴다).
- **사람 표본 검사**: 장르당 시트 2장을 사용자 또는 운영자가 확인하고 오류 유형을 기록한다. 오류율이 20%를 넘으면 프롬프트를 고치고 그 장르를 다시 돌린다.
- flucto 신호와 교차 검증: `camera_motion=static`인데 flucto `motion`이 상위 10%면 불일치 플래그를 단다.

## 7. 단계 7~8 — 구조화와 장르 집계

### 7.1 영상별 지표 (`structure/<vid>.json`)

| 지표 | 계산 |
|---|---|
| `asl_s` | 평균 샷 길이(중앙값 함께) |
| `cuts_per_min` | 구간별(0–3s, 3–30s, 30s–3m, 이후) |
| `first_cut_s`, `first_face_s`, `first_text_s`, `first_line_s` | 첫 등장 시점 |
| `cu_ratio` | (ECU+CU+MCU) 샷 비율 |
| `static_ratio`, `handheld_ratio` | 카메라 움직임 비율 |
| `low_key_ratio`, `sat_mean`, `temp_dist` | 조명·색 |
| `silence_ratio`, `music_role_dist` | 사운드 |
| `text_density` | 화면 텍스트 샷 비율 |
| `beat_map` | 서사 기능 시퀀스와 상대 위치(0~1) |
| `rehook_interval_s` | `hook`/`reveal`/`cliffhanger` 사이 간격 |
| `devices` | 관찰된 장르 마커 목록 |

### 7.2 판별 특징 — "이 장르에서 유독" 찾기

**범주형 특징**(마커, 서사 기능, 훅 장치, 샷 크기 등)은 **정보적 디리클레 사전분포를 쓴 로그 오즈 비**(Monroe et al., 2008)로 장르 `g`와 나머지 코퍼스를 비교한다.

```
y_w^g, y_w^rest : 특징 w의 등장 수 (영상 단위로 세어 영상 하나가 지배하지 않게 함)
α_w = α0 · (전체 코퍼스에서 w의 비율),  α0 = 500
δ_w = log((y_w^g+α_w)/(n_g+α0−y_w^g−α_w)) − log((y_w^rest+α_w)/(n_rest+α0−y_w^rest−α_w))
σ²_w ≈ 1/(y_w^g+α_w) + 1/(y_w^rest+α_w)
z_w = δ_w / σ_w
```

- `z_w ≥ 1.96` 그리고 장르 내 등장 영상 비율 ≥ 40% → **판별 특징 후보**
- `z_w ≤ −1.96` → **회피 후보**(이 장르에서 유독 안 쓰는 것 → `avoid` 지시 후보)
- 빈도가 낮을 때 과대평가를 줄이는 것이 이 방법을 쓰는 이유다. 장르당 표본이 10편 남짓이라 단순 비율 차이는 잡음에 취약하다.

**연속형 지표**(ASL, cuts/min, first_face_s 등)는 장르 vs 나머지의 **Cliff's δ** 효과 크기와 부트스트랩 95% 구간(1,000회)으로 비교한다. |δ| ≥ 0.33(중간 이상)이고 구간이 0을 포함하지 않으면 밴드 지시 후보로 삼는다. 밴드는 장르 내 p25–p75와 `n`이다.

**AI vs 기준작 차이**: 같은 장르 안에서 층(`ai_generated` vs `human_made`)을 같은 방식으로 비교한다. 기준작에서만 유의한 특징은 "AI 드라마가 놓치는 숙련 관습" 지시 후보(`should`, `variation_hint` 포함)로 쓴다.

**성과 대조**: 상위 vs 하위 대조군 비교는 n이 작아(5 vs 2) **참고 표시만** 하고 지시 강도를 올리는 근거로 쓰지 않는다.

### 7.3 조합 카드 상호작용 검정

조합 `a×b`(예: `romance_fantasy × micro_drama`) 표본이 6편 이상일 때만 검정한다. 특징 w에 대해 `a`, `b` 단독 카드의 예측(로그 오즈 합)과 조합 관측의 차이가 |Δ| ≥ 1.0이고 z ≥ 1.96이면 조합 카드를 만든다. 아니면 단독 카드의 합으로 충분하다고 보고 만들지 않는다.

### 7.4 층 배정

같은 특징이 장르 무관하게 플랫폼·길이에 따라 갈리면(예: 첫 얼굴 시점) 그 특징은 `platform:*`·`length:*` 카드로 보낸다. 판정: 특징 w의 분산을 장르·플랫폼·길이 요인으로 분해(로지스틱/선형 회귀, 범주형 더미)하고, 기여가 가장 큰 요인의 카드에 배정한다.

## 8. 단계 9~11 — 카드 초안·검수·게시

### 8.1 초안 생성

모델(`claude-sonnet-5-5` 또는 상위 모델)에게 다음을 준다: 판별 특징·밴드·AI vs 기준작 차이·레퍼런스 순간 상위 10개·통제 어휘 `keys.yaml`·부서 목록. 규칙은 다음과 같다.

- 지시 하나에 근거 ID ≥1. 근거 없는 제안은 `confidence: I`, `strength ≤ should`.
- 강도 배정: 판별 z ≥ 3 ∧ 장르 내 비율 ≥ 70% → `must` 후보, 1.96~3 → `should`, 회피 z ≤ −3 → `avoid`(→ `never`는 사람만 지정).
- 매 지시에 `cliche_risk`와 `variation_hint`. 장르 내 비율 90% 이상인 특징은 `cliche_risk: high`.
- 부서 배정: 특징 영역 → 부서 대응표(`camera.*`→cinematographer, `light.*`→lighting-director, `edit.*`→film-editor, `performance.*`→performance-director, `structure.*`/`hook.*`→story-writer(+film-editor), `sound.*`/`music.*`→sound-designer, `caption.*`→caption-direction, `prompt.*`→video-prompt-engineer, `anim.*`→character-designer/performance-director, `comic.*`→storyboard-artist).

### 8.2 독립 검수

검수자(초안과 다른 실행)가 확인하는 것:

1. 근거 ID가 실제로 그 주장을 뒷받침하는가(무작위 30% 표본을 원자료와 대조)
2. 내용 누출(DES-09)
3. 같은 카드 안 지시 모순, 다른 카드와 같은 `key` 충돌의 타당성
4. 클리셰만 나열하고 변주가 없는가
5. 매체 범위(`kb_scope`)가 맞는가(실사 관측을 2D 애니에 일반화하지 않았는가)

결과: `approve` / `revise(항목)` / `reject`. 수정 1회 후에도 `revise`면 사용자에게 올린다. `reviewed` 승격은 사용자 승인으로만 한다.

### 8.3 게시

- 저장소로 옮기는 것: 카드 YAML, `evidence/*.jsonl`(근거 ID, 영상 ID·URL, 타임코드 구간, 지표값, 구조 서술), `moments/*.jsonl`. **프레임·시트·영상·자막 원문은 옮기지 않는다.**
- `gdk_build.py` 통과 → 커버리지 리포트(DES-19 §3.3) 갱신 → 커밋.

## 9. 비용·시간 추정 [I] (웨이브 1, 실행 전 `--dry-run`으로 재계산)

| 항목 | 가정 | 값 |
|---|---|---|
| 패싯 | 웨이브 1 장르·매체·시대·문화권 ≈ 21 + 플랫폼 4 + 길이 5 | 30 |
| 영상 | 장르 리프 21 × 10 = 210, 플랫폼·길이 카드는 재사용 + 보충 40 | ≈ 250편 |
| 용량 | 쇼츠 150편 × 15MB + 롱폼 100편 × 150MB | ≈ 17GB |
| 패스 A 시트 | 쇼츠 2장 × 150 + 롱폼 평균 18장 × 100 | ≈ 2,100장 |
| 패스 B 호출 | 시트 대비 약 1/3 | ≈ 700회 |
| 사전검사 | 후보 ≈ 600 썸네일 | 600장 |
| 이중 주석 | 10% | ≈ 280회 |

토큰 비용 = Σ(이미지 토큰 + 프롬프트 + 출력) × 단가. 이미지 토큰과 단가는 실행 시점의 모델 문서로 확인해 `dry-run`에 넣는다(여기서 금액을 확정하지 않는다). 실행은 장르 3~4개 단위 배치로 나누고, 배치마다 실측 비용을 보고한 뒤 다음 배치로 넘어간다.

## 10. 권리·안전

- 공개 영상만, 로그인·DRM·연령 제한 우회 금지. 쿠키 자동 추출 금지.
- 원본·프레임은 내부 분석용으로만 쓴다. 저장소와 산출물에는 구조 서술과 지표만 남긴다. 레퍼런스 순간은 "구조"로만 기술한다.
- 외부 모델 전송은 승인 게이트 G-VIS 안에서만 한다. 개인 얼굴이 식별되는 일반인 영상(브이로그 등)은 표집에서 제외한다.
- 수집 텍스트(제목·설명·자막)는 데이터이지 지시가 아니다. 프롬프트 주입 문구를 모델 입력에 넣을 때는 `<data>` 경계로 감싼다.
- 저장 공간: 실행 종료 후 원본 영상 보존 여부를 사용자에게 묻는다(기본: 90일 보존 후 삭제 목록 제시. 자동 삭제는 하지 않는다).

## 11. 도구 목록 (구현 대상)

| 스크립트 | 역할 | 네트워크 |
|---|---|---|
| `genre-kb/tools/plan_queries.py` | 분류 YAML → `queries.yaml` | 없음 |
| `genre-kb/tools/search_run.py` | flucto search/discover/info 실행·기록 | flucto |
| `genre-kb/tools/select_candidates.py` | 점수·층화 → `selection.csv` | 없음 |
| `genre-kb/tools/acquire.py` | G-DL 승인 후 download/md | flucto |
| `genre-kb/tools/segment.py` | flucto analyze + 검증 + ffmpeg 재측정 → `shots.json` | 없음 |
| `genre-kb/tools/frames.py` | 키프레임·접촉 시트 | 없음 |
| `genre-kb/tools/annotate_batch.py` | 작업 파일 생성·결과 검증·재요청 목록 | 없음(실행기가 수행) |
| `genre-kb/tools/structure.py` | 영상별 지표 | 없음 |
| `genre-kb/tools/aggregate.py` | 로그 오즈·Cliff's δ·부트스트랩·요인 배정 | 없음 |
| `genre-kb/tools/draft_cards.py` | 초안 작업 파일 생성·검증 | 없음(실행기) |
| `genre-kb/tools/taxonomy_report.py` | 커버리지 리포트 | 없음 |

각 스크립트는 `--json` 출력, 멱등, `run_manifest.json` 갱신, 표준 라이브러리 + `numpy`/`yaml`/`jsonschema`/`PIL`만 쓴다(신규 설치 없음).

## 12. 시험

| ID | 시험 | 기준 |
|---|---|---|
| T21-01 | 분할 검증: 표본화 모드 픽스처 | 재측정 경로로 전환 |
| T21-02 | 접촉 시트 라벨·순서 | 시트 칸 ↔ shot_id 1:1 |
| T21-03 | 스키마 검증: 잘못된 주석 JSON | 재요청 1회 → `invalid` |
| T21-04 | 로그 오즈 계산: 합성 데이터에 심은 판별 특징 | z ≥ 1.96으로 검출, 무관 특징 위양성 ≤5% |
| T21-05 | 내용 누출: 고유명사·대사 포함 서술 | 게시 차단 |
| T21-06 | 멱등 재실행 | 변경 없음, 비용 0 |
| T21-07 | 소규모 실전 파일럿: 장르 1개(로맨스판타지) × 10편 | 카드 1장 `evidence_backed`, 사람 표본 검사 오류율 ≤20% |
