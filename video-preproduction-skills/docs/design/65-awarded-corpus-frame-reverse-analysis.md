# DES-65 — 수상작 프레임 역분석 계약 (Awarded-Film Frame Reverse-Analysis & Own-Series Gap)

- **문서 ID:** `DES-65` · **버전:** `draft-r5` · **작성일:** 2026-12-16
- 상태: `draft`
- **상위/연계 계약:** [DES-63](63-previs-pill-character-drift-and-reverse-analysis.md) §5(근거 기반 역분석·PTS 컨택트 시트) · [DES-21](21-genre-reference-corpus-pipeline.md)(장르 코퍼스 파이프라인) · [DES-31](31-narrative-drama-rhythm-contract.md)(내러티브 리듬) · [DES-61](61-direction-realization-loop.md)(관찰자·실현 루프) · [DES-66](66-script-to-directing-compiler.md)(대본→연출 컴파일러) · [DES-67](67-directing-quality-benchmark-and-gap-gate.md)(격차 게이트) · [DES-03](03-artifact-index.md)(아티팩트·인덱스)
- **적용 부서:** `concept-benchmark`, `production-director`, `film-editor`, `cinematographer`, `lighting-director`, `sound-designer`, `production-qa`

## 1. 문제

- 2026 Higgsfield Talent Contest 수상작 20편(총 7,438.082초, 1280×540~720 및 1920×804, aspect 1.778~2.388 — 16:9 10편 + 2.327~2.388:1 10편, 길이 203.4~432.8초 = 3.4~7.2분)이 보유되어 있으나, **프레임 단위 정량 분석 데이터가 없다**. 기존 `genre-kb`(DES-21)는 영상당 3구간×10샷의 희소 표본 + VLM 샷 판독이며, `video_contact_sheet.py`(DES-63)는 PTS 시트만 만들고 측정하지 않는다.
- 기존 코퍼스 자산과의 관계: `genre-kb/tools/describe_awarded_corpus.py`와 `video-preproduction-skills/genre-cards/reference_pattern.ai_awarded_short_common.yaml` 카드(지시 D01–D08)는 같은 Higgsfield 2026 수상작 20편(2,750샷, VLM 판독 기반)을 이미 요약한다(카드 D01 ASL p25 2.3773 / p50 2.742 / p75 3.2175, "no non-winning control group" 주의). DES-65의 프레임 스트림 정량 측정(컷 검출: 히스토그램/픽셀 diff + NMS)은 **별도 방법론의 보완 측정**이며 기존 카드·`describe_awarded_corpus.py` 산출을 대체하지 않는다. 컷 검출 방식이 달라 수치를 직접 비교하지 않는다(§6).
- 자사 시리즈 `heiress-in-uniform` EP02–07(9:16, 79.5–89초)과 **같은 잣대로 비교한 데이터가 없어**, "수상작은 무엇이 다른가"를 감각이 아니라 근거로 판단할 수 없다.
- 측정 중간산출물(프레임·WAV·대용량 이미지)을 그대로 두면 용량이 급증한다(수상작 원본만 800MB, 프레임 추출 시 수 GB).
- 기존 `scripts/direction_observe.py`는 로컬 take의 관찰자(light/color/sound/roomtone/expression/crowd)이며, **컷 리듬·훅·샷 테이블·ASR·코퍼스 격차**를 다루지 않는다.

## 2. 결정

### 2.1 3계층 프레임 역분석

| 계층 | 내용 | 산출물 |
|---|---|---|
| **L1 전체 프레임 스트림 계측** | ffmpeg 파이프로 codec-agnostic 디코드(AV1·VP9·H264). 매 프레임: luma·contrast·saturation·warmth(R−B)·colorfulness·dark/bright 비율·HSV 히스토그램 거리·인접 프레임 픽셀 diff. 2프레임마다 phase correlation(pan/tilt). 2fps YuNet 얼굴 검출(얼굴 면적비 → 샷 크기 프록시). 컷 검출 = 히스토그램 상관 이탈(>0.42 & diff>12) 또는 diff>34 또는 (hdist>0.62 & diff>7), 0.25초 NMS | `shots[]`, `rhythm`, `size_mix`, `color`, `motion`, `energy_5s`, `thirds` |
| **L2 오디오·음성 계측** | ffmpeg → mono 16k PCM(임시파일 즉시 삭제). 20ms RMS → **1초 bin** envelope loudness 곡선(`audio_curves.loudness_db_per_s`, 1초 샘플; 현 증거 432.425초=433샘플), silence_ratio(`<-42dB`), dynamic_range(p95−p5), spectral flux → onset_rate·tempo 추정, voice-band 비율(300–3400Hz), speech modulation index(2–8Hz). 선택: whisper ASR(`tiny.en`/`base.en`)로 세그먼트·단어수·`speech_coverage`·`wpm_over_video`·`wpm_over_speech`·샷별 words | `audio`, `audio_curves`, `asr` |
| **L3 비전 리뷰(3층 태그)** | 영상당 36프레임 타임스탬프 컨택트 시트(0.0–4.5초 0.5초 간격 10장 + 5.0초~duration-0.2 균등 26장 = 36장) + 측정 md를 비전 모델이 읽고 `[OBS]`/`[INF]`/`[CRE]` 태그로 리뷰. 커버리지 헤더(본 프레임 수/미시청 구간/오디오 미청취/전사) 필수. 전이 규칙 1–12개(최대 12개, 각 신뢰도 O/P/I) | `reviews/<id>.md` |

- **L3 산출 규칙(10+26, 단일 알고리즘)**: 컨택트 시트 정본 CLI는 `python3 scripts/video_contact_sheet.py VIDEO --kind reverse36 --id ID --label corpus|own --out sheets/ID.jpg [--cols 6] [--require-sheet] [--json]`이다(기존 기본 `--kind pts`는 디렉터리+PNG+`video-contact-sheet/1` 출력으로 불변; `reverse36`은 단일 JPEG + `sheets/ID.json` manifest). 프레임 타임스탬프는 **0.0–4.5초 0.5초 간격 10장**(i=0..9, `t=0.5*i`) + **5.0초~`duration-0.2`초 균등 26장**(나머지 26장, 5.0초 중복 없음) = 36장으로 고정한다. 실제 증거 `scripts/make_sheets.py --hook-dense 10`(조사 폴더 전용 보조 스크립트)과 동일하며, `t < duration-0.05`인 프레임만 채택한다. 리뷰 커버리지 헤더의 프레임 수·간격은 이 알고리즘과 일치해야 한다.
- **시트 manifest `reverse-sheet-manifest-v1`**: `sheets/<id>.json`은 `{schema, id, label, source_analysis, image, duration_s, frame_count:36, timestamps_s[], hook_dense:{count:10,interval_s:0.5,start_s:0.0,end_s:4.5}, remainder:{count:26,start_s:5.0,end_s:duration-0.2}, grid:{cols:6,rows:6}, algorithm:"reverse36-v1: 0.0-4.5s 0.5s 10 frames + 26 evenly spaced 5.0..duration-0.2; no 5.0 duplicate"}`를 기록한다. `algorithm`은 이 고정 문자열(검증은 `algorithm.startswith("reverse36-v1")`로 하되 신규 생성기는 정확히 이 문자열을 쓴다), `source_analysis`는 대응 분석 JSON 상대 경로(`analysis/<id>.json`)다. `video_contact_sheet.py --kind reverse36`와 조사 폴더 `make_sheets.py`는 재생성 시 JPEG+manifest를 함께 산출하고 `source_analysis`를 기록해야 한다(현재 조사 폴더 `make_sheets.py`는 `source_analysis` 미기록 → 구현 시 추가; 기존 증거 26장 manifest에는 이미 존재). 2026-12-16 QA3 기준 JPG 26장·manifest 26장이 있으며 영상당 정확히 1쌍이다.
- **리뷰 템플릿**: `video-preproduction-skills/concept-benchmark/references/reverse-review-template.md`에 커버리지 헤더(`frames seen`, `unseen intervals`, `audio: not listened (metrics only)`, `transcript`; 한국어 대응 `프레임 확인`/`미확인 구간`/`오디오 미청취`/`전사` 허용), 태그 규칙(`[OBS]`/`[INF]`/`[CRE]`), 11개 절 구조, 전이 규칙(최대 12개·각 신뢰도 O/P/I)을 둔다. **신뢰도 정본 문법**은 각 전이 규칙에서 `(O|P|I; [OBS]|... )` 또는 줄 끝 `**O|P|I**` 중 하나로 기계 판별 가능하게 쓰고, 리뷰 본문 §9 제목의 `award-level` 표현에는 "비수상 대조군 없음 — 인과 단정 아님" 주석을 붙인다. §11 기준선은 항상 자사 6편(`heiress_ep02–07`) median(ASL 2.70s, `<2.5s` 0.500, cuts/min 22.24≈29.6샷/80s, `cu_share` 0.841)을 쓰고 EP02 단일 값(ASL ~3.6s·32%·22샷)을 기준선으로 인용하지 않는다(부득이 원 기록을 보존하면 정정 배너 필수).
- **L3 검증**: `scripts/reverse_analyze.py review-check --analysis-dir analysis --reviews-dir reviews [--sheets-dir sheets] --expect corpus=20,own=6 [--json]`이 각 리뷰의 ① 커버리지 헤더 정규식(영문 정본 토큰 또는 허용 한국어 별칭, 4필드 모두), ② 프레임 수 36·분할 `10+26` 기재, ③ `[OBS]/[INF]/[CRE]` 태그 존재, ④ 전이 규칙 1–12개와 규칙별 정확히 1개의 신뢰도 O/P/I, ⑤ 대상 ID 커버리지(corpus 20 + own 6), ⑥ §11 자사 6편 median 기준선 인용, ⑦ EP02 단일 기준선 인용 시 정정 배너 존재, ⑧ 시트 증거(`sheets/<id>.jpg`+`<id>.json` 26쌍, `frame_count==36`, `timestamps_s` 10+26, `source_analysis` 존재)를 검증한다. `--sheets-dir` 기본값은 `REVIEWS_DIR/../sheets`이며 `--expect`가 0이 아니면 시트 디렉터리 부재도 위반이다. 디렉터리 로더는 모두 `Path.resolve()` 기준 중복 제거로 심링크(`analysis/corpus/*`, `analysis/own/*`) 이중 계산을 막는다(corpus 20 + own 6 유지).
- **신뢰도 마커 정규화(전수 증거 대응)**: 2026-12-16 리뷰 26편 §10의 번호 규칙 309개는 아래 표기 전부를 쓴다. 허용 마커 패턴은 ① `(?P<X>[OPI])\s*;\s*\[` (`P; [OBS]`), ② `\((?P<X>[OPI])\s*[,/·]` (`(P, [OBS])`, `(O / [OBS])`, `(O · [OBS])`, `(P · [INF])`), ③ `\((?P<X>[OPI])\)` 단독, ④ `\*\*(?P<X>[OPI])\*\*`, ⑤ `—\s*(?P<X>[OPI])(?:\b|\s|$)`, ⑥ `—\s*Confidence\s+(?P<X>[OPI])`, ⑦ `\(confidence\s+(?P<X>[OPI])\s*·` 및 `\bConfidence\s+(?P<X>[OPI])\b`, ⑧ `\((?P<X>[OPI])\s*단독`이다. 규칙 텍스트에서 마커 토큰의 문자 위치(offset)를 기준으로 중복 매치를 병합하고, `[OBS]`/`[INF]`/`[CRE]` 태그 내부 문자와 본문 단어의 O/P/I는 마커로 세지 않는다. **규칙당 서로 다른 offset의 O/P/I 마커가 정확히 1개**여야 하며(0개 또는 2개 이상 위반), 마커는 규칙 끝 증거 괄호/문장 안에 있어야 한다. 위반은 종료 1, 입력/파싱 오류는 2다.
- **`review-check --json` 출력 스키마**: `{ok: bool, expected: {corpus: 20, own: 6}, found: {corpus: 20, own: 6}, analysis_count: 26, sheets_count: 26, violations: [{file, code, message}]}`. `ok`는 `violations == []`이며 `expected`·`found`는 label별 개수다. 시트 검증 실패도 `violations`에 `{file: "sheets/<id>.json", code: "SHEET_*", ...}`로 포함한다.

### 2.2 스키마 `reverse-analysis-v1`

실제 산출 JSON과 동일한 전체 키·타입은 다음과 같다(필수 키는 생략 불가, nullable은 `null` 허용).

```json
{
  "schema": "reverse-analysis-v1", "id": "…", "label": "corpus|own", "source": "/abs/path.mp4",
  "meta": {
    "duration_s": 0.0, "width": 0, "height": 0, "fps": 0.0, "aspect": 0.0,
    "vcodec": "", "acodec": "", "has_audio": true, "size_mb": 0.0, "bitrate_kbps": 0.0
  },
  "audio": {
    "measured": true, "silence_ratio": 0.0, "voiced_ratio": 0.0,
    "mean_db": 0.0, "max_db": 0.0, "dynamic_range_db": 0.0,
    "onset_rate_per_min": 0.0, "tempo_bpm_estimate": null,
    "voice_band_ratio": 0.0, "spectral_centroid_hz": 0.0,
    "speech_modulation_index": null
  },
  "asr": {
    "model": null, "segments": null,
    "words": 0, "speech_coverage": 0.0, "wpm_over_video": 0.0, "wpm_over_speech": 0.0
  },
  "shots": [{
    "i": 1, "start": 0.0, "end": 0.0, "dur": 0.0,
    "luma": 0.0, "contrast": 0.0, "sat": 0.0, "warm": 0.0,
    "motion": 0.0, "pan": 0.0, "face_ratio": 0.0,
    "size_proxy": "ECU/CU|MCU|MS|WS/EIS|NOFACE/insert|unmeasured",
    "speech": null, "mean_db": 0.0, "words": 0.0, "wpm_equiv": 0.0
  }],
  "rhythm": {
    "shot_count": 0, "asl_s": 0.0, "median_s": 0.0, "p10_s": 0.0, "p90_s": 0.0, "max_s": 0.0,
    "frac_lt_1s": 0.0, "frac_lt_2_5s": 0.0, "frac_lt_4s": 0.0, "frac_gt_8s": 0.0, "cuts_per_min": 0.0,
    "hook_first_15s_shots": 0, "hook_first_15s_asl": 0.0
  },
  "pace_cuts_per_30s": [0],
  "energy_5s": [{"t": 0, "diff": 0.0, "cuts": 0, "db": 0.0}],
  "thirds": {
    "t1": {"shots": 0, "asl": 0.0, "cu_like": 0.0, "motion": 0.0, "luma": 0.0, "warm": 0.0},
    "t2": {"shots": 0, "asl": 0.0, "cu_like": 0.0, "motion": 0.0, "luma": 0.0, "warm": 0.0},
    "t3": {"shots": 0, "asl": 0.0, "cu_like": 0.0, "motion": 0.0, "luma": 0.0, "warm": 0.0}
  },
  "size_mix": {"ECU/CU": 0, "MCU": 0, "MS": 0, "WS/EIS": 0, "NOFACE/insert": 0},
  "color": {
    "mean_luma": 0.0, "mean_sat": 0.0, "mean_warmth": 0.0, "mean_contrast": 0.0,
    "mean_colorfulness": 0.0, "dark_frame_ratio": 0.0, "bright_frame_ratio": 0.0
  },
  "motion": {
    "mean_diff": 0.0, "p50_diff": 0.0, "p90_diff": 0.0,
    "static_ratio": 0.0, "high_motion_ratio": 0.0
  },
  "audio_curves": {"loudness_db_per_s": [0.0]},
  "frames_measured": 0
}
```

- **기본값/nullable**: `asr.model`·`asr.segments`는 `--asr-model none`(기본)에서 `null`이며 이때 `words`·`speech_coverage`·`wpm_over_video`·`wpm_over_speech` 및 `shots[].words`·`shots[].wpm_equiv`는 생략하거나 `null`로 둔다(소비자는 `asr.segments is null`이면 ASR 지표를 `unmeasured`로 처리). `shots[].speech`은 기존 측정에서 `null` 또는 발화 요약 객체이며 `words`/`wpm_equiv`와 별개다. `audio.measured=false`이면 오디오 하위 수치는 `null`이고 소비자는 `unmeasured`로 처리한다. `tempo_bpm_estimate`·`speech_modulation_index`는 계산 불가 시 `null`. `size_mix`는 `ECU/CU`/`MCU`/`MS`/`WS/EIS`/`NOFACE/insert` 중 **0인 클래스는 키를 생략할 수 있다**(실측 26편 기준 WS/EIS 3편·ECU/CU 1편·MS 1편 생략). 따라서 모든 소비자·파생식은 `size_mix.get(k, 0)`을 써야 하며 직접 대괄호 인덱싱을 금지한다. `audio_curves.loudness_db_per_s`는 **1초 bin envelope 샘플**이다(예: 432.425초 영상에 433샘플; 0.5초 샘플이면 약 865개가 되므로 1초 bin이 현 증거 정본이다).
- **샷 크기 프록시 임계**: 샷 내 최대 얼굴 면적비 ≥0.10 `ECU/CU`, ≥0.03 `MCU`, ≥0.008 `MS`, >0 `WS/EIS`, 0 `NOFACE/insert`. 얼굴 검출기는 YuNet이며 경로 해석 순서는 `--face-model PATH` → 저장소 `scripts/models/face_detection_yunet_2023mar.onnx`. `cv2` ImportError 또는 모델 파일 부재 시 크래시하지 않고 `shots[].face_ratio=null`, `shots[].size_proxy="unmeasured"`, `size_mix`는 `{"unmeasured": shot_count}`로 기록한다. `preflight` core 필수 목록에 opencv를 추가하지 않으며(선택 의존성), 선택 불가 사유를 요약 md와 stderr에 남긴다.
- **ASR 의존성·6지표**: `--asr-model none`이 기본이며 `whisper`를 import하지 않는다. `--asr-model tiny.en|base.en`을 명시했는데 `whisper`가 없으면 종료 코드 2와 `ASR_MODEL_UNAVAILABLE` 오류를 내고 부분 JSON을 남기지 않는다. ASR 활성 시 `asr`의 6개 지표(`model`, `segments`, `words`, `speech_coverage`, `wpm_over_video`, `wpm_over_speech`)를 계산한다: `speech_coverage = 발화 구간 합 / 전체 영상 길이`, `wpm_over_video = words / (duration_s/60)`, `wpm_over_speech = words / (발화 구간 합/60)`. `shots[].words`/`shots[].wpm_equiv`는 샷별 배정값이다.
- **구현 정본과 조사 스크립트 차이**: 저장소 정본은 `scripts/reverse_analyze.py`이며 조사 폴더 `scripts/analyze_video.py`는 측정 참고 원본(저장소 비대상)이다. 정본은 `analyze_video.py` 대비 다음을 반드시 충족한다: ① `cv2`는 얼굴 검출 전용 선택 의존(전역 import 금지), 부재 시 L1은 Pillow/numpy 폴백으로 계속 동작, ② `--face-model PATH` 지원·경로 해석 `--face-model` → `scripts/models/face_detection_yunet_2023mar.onnx`, 모델/라이브러리 부재 시 `face_ratio=null`·`size_proxy="unmeasured"`·`size_mix={"unmeasured": shot_count}`(0.0 폴백 금지), ③ `--asr-model` 미설치 시 exit 2+`ASR_MODEL_UNAVAILABLE`·부분 JSON 금지, ④ ASR 6지표 계산(위), ⑤ `audio_curves.loudness_db_per_s` 1초 bin, ⑥ temp 경로는 `--tmp-dir` → `TMPDIR` → 시스템 temp 순으로 만들고 모든 `va_*`/`sheet_*`를 `finally`에서 삭제.
- **프레임 배열 비저장**: 원본 per-frame 배열은 저장하지 않는다(샷 집계 + 5초 에너지 곡선 + 1초 bin envelope loudness 곡선만). 파일당 JSON은 대략 수백 KB 이하.
- **중간산출물 즉시 삭제**: temp 디렉터리(`va_*`, `sheet_*`)는 `finally`에서 삭제한다. temp 루트는 `--tmp-dir`(우선) → 환경변수 `TMPDIR` → 시스템 temp 순이며 테스트/검증은 `TMPDIR={study}/tmp`로 격리한다. 영상에서 추출한 WAV/PCM·원본 프레임 이미지는 디스크에 누적하지 않는다. 보존·삭제 대상은 §2.6 표를 따른다.

### 2.3 자사 시리즈 격차 비교 `corpus_compare.py`

- 입력: `--corpus-dir DIR --own-dir DIR`(둘 다 재귀 탐색; `Path.resolve()` 기준 **중복 제거로 심링크 이중 계산 금지**; `schema=="reverse-analysis-v1"` 파일만 읽고 `label`이 각각 `corpus`/`own`이 아닌 항목은 경고 후 제외). 실제 증거처럼 평면 배치면 같은 디렉터리를 `--corpus-dir analysis --own-dir analysis`로 넘겨 `label`로 필터한다. 분리 디렉터리 예시: `mkdir -p analysis/corpus analysis/own && ln -sf ../01_*.json analysis/corpus/ ...` 또는 조사 폴더 `summarize_corpus.py`가 label별 심링크를 만든다.
- 출력: `corpus-profile-v1` JSON + `gap-report-v1` JSON(선택 `--out-gap-json`) + `GAP-REPORT.md`(`--out-md`). 출력 경로는 호출 cwd 기준 상대/절대 경로 모두 허용하며 부모 디렉터리를 생성한다.
- 프로파일 `corpus-profile-v1`: `{schema, film_count, films:[{id, duration_s, rhythm, size_mix, color, motion, audio:{silence_ratio, mean_db, dynamic_range_db, onset_rate_per_min, tempo_bpm_estimate}, wpm_over_video}], metrics:{<name>:{family, n, median, p25, p75, min, max}}}`.
- `gap-report-v1` **정본 스키마(DES-65 소유)**: `{schema:"gap-report-v1", corpus_films, own_episodes, gaps:{<metric>:{family, corpus_median, corpus_p25, corpus_p75, own_median, delta, relative_delta, verdict, own_n, corpus_n}}}`. `gaps`에는 corpus·own 양쪽 `n>0`인 지표만 넣고, `n=0`인 지표는 MD에 `unmeasured` 행으로 남긴다. `verdict`는 자사 median < corpus p25 → `below_band`, > p75 → `above_band`, 그 외 `within_band`. DES-67의 프로파일 밴드 판정은 별도 스키마 `quality-gap-v1`을 쓴다(이름 충돌 없음).
- **`cu_share`/`cu_only_share`·0값 키**: `cu_share = (size_mix.get("ECU/CU",0)+size_mix.get("MCU",0))/rhythm.shot_count`(정본), `cu_only_share = size_mix.get("ECU/CU",0)/rhythm.shot_count`. `rhythm.shot_count == 0`이면 분모 `max(1, ...)`를 쓰지 말고 두 지표 모두 `n=0`·`unmeasured`(MD `unmeasured` 행)로 처리한다. `size_mix` 0값 클래스 키 생략을 허용하므로 모든 파생식은 `.get(k,0)`을 쓴다.
- **빈 입력/빈 결과**: 디렉터리가 없거나 읽을 수 없으면 종료 2(빈 결과로 성공 처리 금지). 디렉터리는 있으나 유효 JSON이 0개이면 출력 파일을 생성하고(`film_count:0`, `films:[]`, `gaps:{}`, MD에 정확히 `0 films/0 episodes — unmeasured` 명시) stderr에 경고를 내며 종료 0으로 끝난다. label 불일치 파일은 stderr 경고 후 제외한다.
- **DQP 마커 보존**: 기존 `--out-md` 파일에 DES-67 `<!-- DES-67:DQP:BEGIN -->`/`END` 블록이 있으면 재실행 시 그 블록을 그대로 보존하고 DES-65 본문 뒤에 다시 붙인다(마커가 1쌍이 아니면 exit 2, 파일 미변경). 정본 갱신 순서는 `corpus_compare` → `quality_gap.py report`다.
- **정직 규칙**: 수상작만 있고 비수상 대조군이 없으므로 결과는 기술(descriptive) 통계다. 성공 원인·합격 예측·장르 판별로 쓰지 않는다. 수상작은 1280×540~1920×804(16:9 10편 + 2.327~2.388:1 10편), 203.4~432.8초(3.4~7.2분)이고 자사는 1080×1920(9:16) 79.5~89.0초다. 포맷·화면비 차이를 리포트에 명시한다.

### 2.4 측정 요약 (2026-12-16, 20편 corpus + 6편 own `heiress_ep02–07` median [p25–p75])

*(정본 수치는 `analysis/GAP-REPORT.md`·`analysis/corpus-profile.json`·`analysis/gap-report.json`이며 아래는 같은 JSON에서 재계산한 요약이다. QA2 후속 보완으로 `corpus_compare.py`가 `cu_only_share`(ECU/CU만)와 `cu_share`(ECU/CU+MCU)를 모두 산출하고 `GAP-REPORT.md`·`gap-report.json`·`corpus-profile.json`을 재생성했다. ASR은 후속 보완으로 corpus 20/20편·own 6/6편 모두 `tiny.en`으로 측정됐다(segments 존재). `wpm_over_video` corpus median **50.9 [28.48–70.83] (n=20)** vs own **81.25 [72.8–90.15] (n=6)** → **above_band(+60%)**; `speech_coverage` corpus 0.7255 [0.5122–0.7522] vs own 0.639 → within_band. L3 리뷰는 corpus ASR 완료 전에 작성되어 리뷰 Coverage에 `transcript: ASR absent`가 남아 있으나, 측정 JSON은 ASR 포함으로 갱신됐고 리뷰 판단에는 ASR을 사용하지 않았다.)*

재현 명령 — (A) 조사 폴더 측정 재생산(작업 루트 = `~/Documents/Media_Studio/50_기획-조사/2026-12-16-awarded-corpus-to-video-skills`):

```bash
python3 scripts/corpus_compare.py --corpus-dir analysis/corpus --own-dir analysis/own \
  --out-profile analysis/corpus-profile.json --out-gap-json analysis/gap-report.json \
  --out-md analysis/GAP-REPORT.md
python3 scripts/summarize_corpus.py   # 조사 전용: label별 심링크 + CORPUS_SUMMARY.md 재생성
```

(B) 저장소 정본 증거 재생성(작업 루트 = 저장소 루트 `/home/declan/Documents/Projects/Products/04_Skills/Skills-and-Automation/video-skills`):

```bash
python3 scripts/corpus_compare.py \
  --corpus-dir /home/declan/Documents/Media_Studio/50_기획-조사/2026-12-16-awarded-corpus-to-video-skills/analysis/corpus \
  --own-dir    /home/declan/Documents/Media_Studio/50_기획-조사/2026-12-16-awarded-corpus-to-video-skills/analysis/own \
  --out-profile docs/research/evidence/2026-12-16-awarded-corpus/corpus-profile.json \
  --out-gap-json docs/research/evidence/2026-12-16-awarded-corpus/gap-report-v1.json \
  --out-md docs/research/evidence/2026-12-16-awarded-corpus/GAP-REPORT.md
# 그 다음 DES-67 B4: quality_gap.py report --label own ... (DQP 마커 블록 append/갱신)
```

`scripts/summarize_corpus.py`·`scripts/make_sheets.py`·`scripts/analyze_video.py`는 조사 폴더 전용 보조 스크립트이며 저장소 이관 대상이 아니다. 저장소 정본 구현은 `scripts/reverse_analyze.py`·`scripts/corpus_compare.py`·`scripts/video_contact_sheet.py`다.

| 지표 | 수상작 코퍼스 median [p25–p75] (n=20) | 자사 `heiress-in-uniform` median (n=6) | 판정 |
|---|---|---|---|
| ASL (s) | 2.88 [2.52–3.41] | 2.70 | within_band |
| median 샷 길이 (s) | 2.06 [1.84–2.42] | 2.42 | above_band |
| `<1s` 비율 | 0.209 [0.163–0.290] | 0.035 | below_band |
| `<2.5s` 비율 | 0.608 [0.494–0.672] | 0.500 | within_band(하단 근접) |
| `>8s` 비율 | 0.044 [0.031–0.080] | 0.015 | below_band |
| cuts/min | 20.86 [17.59–23.80] | 22.24 | within_band |
| 훅 15초 컷 수 | 6.0 [3.75–8.0] | 7.0 | within_band |
| 훅 15초 ASL (s) | 2.93 [2.21–6.28] | 2.37 | within_band |
| ECU/CU 비율(얼굴 프록시만) | 0.270 [0.174–0.328] | 0.609 | above_band |
| CU/MCU/ECU 비율(`cu_share`, DES-66/67 정본) | 0.447 [0.377–0.564] | 0.841 | above_band |
| ECU/CU만 비율(`cu_only_share`, 참고) | 0.270 [0.174–0.328] | 0.609 | above_band |
| MCU 비율(프록시) | 0.184 [0.144–0.245] | 0.246 | above_band |
| WS/insert 비율 | 0.400 [0.328–0.483] | 0.091 | below_band |
| 평균 luma | 69.2 [59.5–80.6] | 65.7 | within_band |
| 평균 saturation | 98.3 [86.3–105.6] | 106.3 | above_band |
| 평균 warmth (R−B) | +0.049 [+0.009,+0.089] | +0.115 | above_band |
| 평균 contrast | 44.3 [40.2–50.9] | 46.4 | within_band |
| 평균 colorfulness | 28.3 [21.1–32.4] | 34.9 | above_band |
| 평균 motion diff | 4.46 [3.42–4.77] | 5.59 | above_band |
| p90 motion diff | 9.86 [7.89–10.63] | 11.09 | above_band |
| static_ratio | 0.332 [0.246–0.416] | 0.119 | below_band |
| silence_ratio | 0.059 [0.020–0.143] | 0.046 | within_band |
| mean dB | -26.7 [-30.4–-23.2] | -26.1 | within_band |
| dynamic_range_db | 29.4 [27.1–30.8] | 29.8 | within_band |
| onset_rate/min | 49.1 [43.1–58.5] | 184.4 | above_band (약 3.8배) |
| tempo_bpm 추정 | 234.4 [208.3–234.4] | 187.5 | below_band |
| speech_modulation_index | 0.451 [0.421–0.478] (n=8) | 0.443 | within_band |
| wpm_over_video | 50.9 [28.48–70.83] (n=20) | 81.25 [72.8–90.15] (n=6) | above_band |
| speech_coverage | 0.7255 [0.5122–0.7522] (n=20) | 0.639 (n=6) | within_band |

- **EP02 개별 사례(6편 median과 별개, 비교 기준 아님)**: ASL 3.61s, `<2.5s` 0.318, `<1s` 0.000, cuts/min 16.62, static_ratio 0.219, silence_ratio 0.015, mean_db -22.1dB, onset_rate/min 177.3. EP02 한 편만 떼면 6편 중앙값보다 느리고 조용해 보이므로 표·리포트 결론은 반드시 6편 median으로 쓴다.
- **`cu_share` 명명 정리(반영 완료)**: `corpus_compare.py`는 `cu_only_share = size_mix.get("ECU/CU",0)/shot_count`(구 `cu_share`, 0.270/0.609)와 정본 `cu_share = (size_mix.get("ECU/CU",0)+size_mix.get("MCU",0))/shot_count`(0.447/0.841)를 모두 산출하며, `gap-report.json`·`GAP-REPORT.md`·`corpus-profile.json`은 이 정의로 재생성되었다. 정본 `cu_share`는 DES-31 CU/MCU/ECU 하한과 같은 의미이며, `shot_count==0`이면 `unmeasured`다.
- 위 수치는 **참고 패턴**이다. 6편 기준으로 ASL·cuts/min·`frac_lt_2_5s`·침묵 비율·평균 음압·dynamic_range는 수상작 분포와 근접한다. **GAP-REPORT 기준 밴드 밖 전체 목록**: `median_shot_s`(above), `frac_lt_1s`(below), `frac_gt_8s`(below), `cu_only_share`(above), `cu_share`(above), `mcu_share`(above), `ws_insert_share`(below), `mean_sat`(above), `mean_warmth`(above), `mean_colorfulness`(above), `mean_motion_diff`(above), `p90_motion_diff`(above), `static_ratio`(below), `onset_rate_per_min`(above), `tempo_bpm_estimate`(below), `wpm_over_video`(above). 이 중 **가장 큰 상대 격차는 음향 과밀 `onset_rate_per_min`(184.4 vs 49.1, 약 3.8배)**이며, `tempo_bpm_estimate`(187.5 vs 234.4)는 과밀이 아니라 **저tempo 이탈**로 구분한다. "ASL을 무조건 2.88초로 맞춰라"가 아니라 "장르·포맷에 맞게 쇼트 컷/인서트·감정 홀드·공간 확립 컷·사운드 온셋 밀도를 의도적으로 설계할지 판단하라"는 질문을 만든다.
- **`size_mix` 0값 키**: 실측 26편(고유) 기준 WS/EIS 3편(`heiress_ep02`, `heiress_ep06`, `heiress_ep07`), ECU/CU 1편(`14_the-shoulder-s-story__transformingapple-pure`), MS 1편(`heiress_ep03`)에서 키가 생략되어 있다. 스키마 소비자는 `.get(k,0)`을 쓰며 직접 인덱싱 파생식(`size_mix["ECU/CU"] + size_mix["MCU"]`)을 쓰지 않는다.
- 얼굴 프록시 `ECU/CU 비율`은 비인물·동물·원거리 샷이 많은 수상작에서 과소 추정되고, 자사 9:16 인물 드라마에서 과대 추정될 수 있다. 절대치 비교보다 "insert/wide로 리듬을 끊는가"를 L3 리뷰 `[OBS]`로 확인한다.
- 시각 리뷰에서 반복 관측된 문법은 DES-66 프로파일과 DES-67 부서 체크리스트에 **실제 매핑**된다: 장면별 단일 색온도와 실용광 키 → `color_light_notes`/lighting-director, 눈·입·손 ECU 인서트 → `beats`의 `contact`·cinematographer/performance-director 체크리스트, 정지 클로즈업 미세표정 유지 → performance-director, 리빌 전 침묵 → `sound_cues`/sound-designer, 접촉/소품 match cut → `beats`·film-editor, 장소별 색 분리 → production-director/lighting-director. 리뷰 §10에서 반복된 자막/캡션(21/26편), 사운드 onset/dB/다이내믹스(다수 편), 엔딩 빠른 몽타주/타이틀 카드(다수 편), 이중 리듬(롱홀드+단샷)은 DES-66 `subtitle_notes`·`sound_cues`·`structure`와 DES-67 체크리스트에 매핑하고, 자막 세부 규격은 `caption-direction`/`GDC-romance_concept.romance_fantasy.D05` 소관으로 명시 위임한다.

### 2.5 CLI

```
python3 scripts/reverse_analyze.py analyze VIDEO --id ID [--label corpus|own] --out JSON [--summary-md MD]
        [--sheet-out sheets/ID.jpg] [--require-sheet] [--asr-model none|tiny.en|base.en]
        [--face-model PATH] [--tmp-dir DIR]
python3 scripts/reverse_analyze.py review-check --analysis-dir ANALYSIS_DIR --reviews-dir REVIEWS_DIR
        [--sheets-dir DIR] [--expect corpus=20,own=6] [--json]
python3 scripts/corpus_compare.py --corpus-dir DIR --own-dir DIR --out-profile PROFILE.json
        [--out-gap-json GAP.json] --out-md GAP-REPORT.md
python3 scripts/video_contact_sheet.py VIDEO --kind reverse36 --id ID --label corpus|own
        --out sheets/ID.jpg [--cols 6] [--require-sheet] [--json]
```

- `analyze`의 `--sheet-out`은 `scripts/video_contact_sheet.py --kind reverse36 --id ID --label L --out FILE.jpg`를 호출해 36프레임(10+26) JPEG 1장과 대응 `.json` manifest(`reverse-sheet-manifest-v1`, `source_analysis` = 분석 JSON 경로)를 만든다(시트 생성 실패는 분석 JSON 저장 후 경고로 기록하고 exit 0, 단 `--require-sheet`면 exit 2). `--kind pts` 기본 동작(디렉터리+PNG+`video-contact-sheet/1`)은 불변이다.
- `review-check`는 종료 0(전부 충족), 1(누락·형식 위반), 2(입력 오류)를 쓴다. `--json`은 §2.1 L3 검증의 스키마 `{ok, expected, found, analysis_count, sheets_count, violations:[{file, code, message}]}`를 쓴다. `--sheets-dir` 기본값은 `REVIEWS_DIR/../sheets`.

### 2.6 저장 위치·보존/삭제 규율

| 구분 | 대상 | 처리 | 위치/검증 |
|---|---|---|---|
| 보존(작업 폴더) | `analysis/*.json`, `analysis/*.md`, `sheets/*.jpg` + `sheets/*.json`(시트 1장/영상, `reverse-sheet-manifest-v1`, `source_analysis` 포함), `reviews/*.md`, `logs/*` | 보존 | `~/Documents/Media_Studio/50_기획-조사/<study>/` |
| 보존(저장소 요약만) | `corpus-profile.json`, `gap-report-v1.json`(corpus compare), `GAP-REPORT.md`, `reviews-summary.md`(조사 폴더 `REVIEWS_SUMMARY.md`를 이 소문자 파일명으로 정본화), 연구 보고서 `docs/research/2026-12-16-higgsfield-awarded-corpus-reverse-analysis.md` | 요약만 저장 | `docs/research/evidence/2026-12-16-awarded-corpus/` (DES-65 B7 소유; DES-67 B4가 `GAP-REPORT.md`에 DQP 마커 블록만 append/갱신) |
| 즉시 삭제 | WAV/PCM, 추출 원본 프레임 이미지, 임시 디렉터리 `va_*`/`sheet_*` | `finally`에서 삭제 | temp 루트는 `--tmp-dir`→`TMPDIR`→시스템 temp. 검증은 `TMPDIR={study}/tmp`로 실행하고 `find {study}/tmp -maxdepth 1 \( -name 'va_*' -o -name 'sheet_*' -o -type f \)` 결과 없음 |
| 저장소 비복사 | 원본 영상·원본 프레임·대용량 JSON | 저장소에 복사하지 않음 | — |

- 기존 `sheets/*.jpg`는 리뷰용 컨택트 시트(보존 대상)이며, 원본 프레임 이미지(삭제 대상)와 구분한다. DES-67 §2.5의 "프레임 이미지는 삭제한다"는 이 표의 삭제 대상을 뜻한다.
- **증거 갱신 단일 순서**: ① `corpus_compare.py`가 `GAP-REPORT.md` 전체를 생성 → ② `quality_gap.py report`가 `<!-- DES-67:DQP:BEGIN -->`/`END` 블록만 병합. ① 재실행 시에도 `corpus_compare.py`는 기존 DQP 마커 블록을 보존하므로 DQP 블록이 소실되지 않는다(§2.3 DQP 마커 보존).
- 증거 디렉터리는 기존 `docs/research/` 평면 보고서 규약과 병존하는 하위 디렉터리이며, 연구 보고서는 `docs/research/_TEMPLATE-corpus-report.md`의 필수 칸(표본 n, 편향·한계, 재현 명령)을 채운다. 구 `reference_pattern.ai_awarded_short_common` 카드의 `analysis root: /home/declan/brain/...`는 이전 방법론(VLM 3구간 표본)의 원본 위치이고, 새 증거 경로는 DES-65 프레임 스트림 측정 위치다(둘은 방법이 달라 상호 대체하지 않는다).

## 3. 파일별 변경 계획

| 배치 | 대상 파일 | 유형 | 내용 |
|---|---|---|---|
| B1 | 이 문서 `docs/design/65-awarded-corpus-frame-reverse-analysis.md` | 신규 | 설계 정본 |
| B2 | `scripts/reverse_analyze.py` | 신규 | 저장소 정본. L1/L2 측정 `analyze`, L3 `review-check` CLI. 조사 `analyze_video.py` 대비 차이 준수: cv2 선택 의존·L1 Pillow/numpy 폴백, `face_ratio=null`/`size_proxy="unmeasured"`, `--face-model`, `--asr-model` 미설치 exit 2+`ASR_MODEL_UNAVAILABLE`, ASR 6지표, loudness 1초 bin, `--tmp-dir`/`TMPDIR` temp 정리. `review-check`는 실제 신뢰도 표기 정규화·심링크 dedupe·`--json` 스키마·시트 26쌍 검증 포함 |
| B3 | `scripts/video_contact_sheet.py` | 확장 | 기존 기본 `--kind pts` 불변; `--kind reverse36 VIDEO --id ID --label L --out FILE.jpg [--cols 6] [--require-sheet]` 단일 JPEG + manifest(10+26, `reverse-sheet-manifest-v1`), `algorithm` 고정 문자열·`source_analysis`, temp 정리 |
| B4 | `scripts/corpus_compare.py` | 신규 | 저장소 정본. `corpus-profile-v1`·`gap-report-v1`·GAP-REPORT, resolved path dedupe·label 필터/빈 입력 계약, `cu_only_share`+`cu_share` 정의 정합(`shot_count==0` unmeasured), DQP 마커 보존 |
| B5 | `video-preproduction-skills/concept-benchmark/references/reverse-review-template.md` | 신규 | L3 리뷰 템플릿(커버리지 헤더 영문/한국어 토큰·태그·전이 규칙 1–12개·신뢰도 정규화 문법·§11 6편 기준선) |
| B6 | `tests/test_reverse_analyze.py`, `tests/test_corpus_compare.py`, `tests/test_video_contact_sheet.py` | 신규/수정 | 합성 영상/JSON 픽스처, temp 정리(`TMPDIR`/`--tmp-dir`)·unmeasured·빈 입력·36프레임(10+26) manifest·review-check(헤더/실제 7종 신뢰도 표기/EP02 기준선 반려/시트 26쌍) 검증 |
| B7 | `docs/research/evidence/2026-12-16-awarded-corpus/*`, `docs/research/2026-12-16-higgsfield-awarded-corpus-reverse-analysis.md` | 신규 | 측정·격차·리뷰 요약 증거 정본 생성(`corpus-profile.json`, `gap-report-v1.json`, `GAP-REPORT.md`, `reviews-summary.md`, 연구 보고서). 이후 DES-67 B4가 DQP 마커 블록만 갱신. QA2 보완으로 manifest 26장·리뷰 정정 배너·`cu_only_share`/`cu_share` 반영 |
| B-조사 | 조사 폴더 `scripts/{analyze_video,summarize_corpus,make_sheets}.py` | 조사 전용(저장소 비대상) | 측정·재생산 참고 스크립트. 저장소 정본은 `reverse_analyze.py`·`corpus_compare.py`·`video_contact_sheet.py --kind reverse36`이며 `make_sheets.py`에는 `source_analysis` 기록을 추가한다(증거 manifest는 이미 보유) |
| B8 | `video-preproduction-skills/concept-benchmark/SKILL.md` | 수정 | 역분석 시 `reverse_analyze.py` + `video_contact_sheet.py --kind reverse36` 사용 안내 1문단 |
| B9 | `video-preproduction-skills/docs/design/STATUS.md` | 수정(자동 생성) | `python3 scripts/design_doc_status_check.py index`로 갱신(수동 편집 금지) |

## 4. 수용 기준

1. `python3 scripts/reverse_analyze.py analyze <fixture.mp4> --id fixture --label corpus --out <tmp>/fixture.json --summary-md <tmp>/fixture.md --tmp-dir <tmp>/tmp --asr-model none`이 `reverse-analysis-v1` JSON(§2.2의 모든 키)과 요약 md를 생성하고, 종료 후 `TMPDIR`/`--tmp-dir` 루트에 `va_*`/`sheet_*` 잔여물이 없다(`find {study}/tmp -maxdepth 1 -type f` 결과 없음; 테스트는 `TMPDIR={study}/tmp`로 격리).
2. 합성 2샷 + 오디오 영상에서 컷이 1개 이상 검출되고 `rhythm.shot_count>=2`, `audio.measured=true`, `asr.segments=null`(기본) 및 ASR 선택 키 생략/`null`, 샷 항목 키가 §2.2와 일치한다. 오디오 없는 합성 영상은 `audio.measured=false`이며 오디오 수치가 `null`/`unmeasured`다. ASR 활성 시 6지표(`model`/`segments`/`words`/`speech_coverage`/`wpm_over_video`/`wpm_over_speech`)가 계산된다.
3. `cv2` ImportError 또는 얼굴 검출 모델 파일 부재 환경에서 L1은 Pillow/numpy 폴백으로 계속 동작하고 face 지표가 `unmeasured`로 기록된다(`size_proxy="unmeasured"`, `face_ratio=null`, `size_mix={"unmeasured": shot_count}`). `--face-model` 경로 해석 순서(`--face-model` → `scripts/models/face_detection_yunet_2023mar.onnx`)를 구현한다. `--asr-model tiny.en` 요청 시 `whisper` 미설치면 종료 2 + `ASR_MODEL_UNAVAILABLE` 오류를 내고 부분 JSON을 남기지 않는다.
4. `scripts/corpus_compare.py`가 합성 픽스처에서 median·사분위·`below_band/above_band/within_band`·`cu_share=(size_mix.get("ECU/CU",0)+size_mix.get("MCU",0))/rhythm.shot_count`·`cu_only_share=size_mix.get("ECU/CU",0)/rhythm.shot_count`를 정확히 계산하고, 0값 키 생략 JSON에서도 KeyError가 없으며, `shot_count==0`은 `unmeasured`(max(1) 금지), `label` 불일치 파일은 경고 후 제외, 디렉터리 부재는 exit 2, 유효 JSON 0개는 출력 생성 + MD `0 films/0 episodes — unmeasured` + stderr 경고 + exit 0이다. resolved path dedupe로 심링크 이중 계산이 없고, 기존 `--out-md`의 DQP 마커 블록을 보존한다.
5. `python3 -m pytest tests/test_reverse_analyze.py tests/test_corpus_compare.py tests/test_video_contact_sheet.py -q` 통과.
6. 저장소 루트 기준 재생성 명령(§2.4 B)으로 `docs/research/evidence/2026-12-16-awarded-corpus/{corpus-profile.json,gap-report-v1.json,GAP-REPORT.md,reviews-summary.md}`가 생성되고, `GAP-REPORT.md`에 20편 corpus + 6편 own 수치(n·사분위), `cu_only_share`·`cu_share` 두 정의, 재현 명령, 한계(대조군 없음·1280×540~1920×804/1.778~2.388:1·3.4~7.2분 포맷 차이·방법론 차이)가 명시되며 `analysis/`의 실제 JSON 집계와 일치한다(재생성 검증 포함).
7. `corpus_compare.py` 출력 문구에 인과 주장("성공 원인", "수상 보장")이 없다.
8. L3 리뷰·시트 증거: 20 corpus + 6 own 각각 `sheets/<id>.jpg`(+`sheets/<id>.json` manifest)와 `reviews/<id>.md`가 존재하고, 모든 리뷰가 커버리지 헤더(`frames seen`/`unseen intervals`/`audio: not listened (metrics only)`/`transcript`, 한국어 허용 별칭 포함), `[OBS]/[INF]/[CRE]` 태그, 전이 규칙 1–12개(**각 정확히 1개 신뢰도 O/P/I** — `P; [OBS]`, `(P, [OBS])`, `(O / [OBS])`, `(O · [OBS])`, `(confidence O · ...)`, `Confidence O`, `— Confidence O`, `— P`, `**P**`, `(P)` 전부 정규화), §11 자사 6편 median 기준선(EP02 단일 값은 정정 배너 없는 인용 반려)을 갖춰 `python3 scripts/reverse_analyze.py review-check --analysis-dir <study>/analysis --reviews-dir <study>/reviews --expect corpus=20,own=6`가 종료 0으로 통과한다(심링크 dedupe로 20/6 유지, `--sheets-dir` 기본 `../sheets`로 시트 26쌍도 검증, `--json`은 §2.1 스키마).
9. 컨택트 시트는 단일 JPEG + `reverse-sheet-manifest-v1` manifest이며, 타임스탬프가 0.0–4.5초 0.5초 간격 10장 + 5.0초~`duration-0.2` 균등 26장(총 36장, 5.0초 중복 없음)과 일치한다. `algorithm`은 고정 문자열(`reverse36-v1: ... no 5.0 duplicate`), `source_analysis`는 대응 분석 JSON 경로이며, `python3 scripts/video_contact_sheet.py <video> --kind reverse36 --id ID --label corpus --out sheets/ID.jpg`와 조사 `make_sheets.py`는 재생성 시 JPEG+manifest(`source_analysis` 포함)를 함께 산출한다. 기본 `--kind pts` 출력·manifest(`video-contact-sheet/1`)는 불변이다.
10. `python3 scripts/design_doc_status_check.py check` 및 `python3 scripts/design_doc_status_check.py index`(STATUS.md 갱신), `python3 qa/check_md_links.py`가 통과한다.
11. 증거 감사 명령: `sheets/*.jpg` 26장 = `sheets/*.json` 26장, 각 manifest의 `frame_count==36`·`timestamps_s` 10+26·`algorithm`이 `reverse36-v1` 접두/`source_analysis` 존재, `reviews/*.md` 26편의 §11 기준선 정본 6편 median 및 커버리지 4필드 토큰 존재, `review-check`가 위반 0, `analysis/GAP-REPORT.md`의 `cu_share` 0.4471/0.8409 및 `cu_only_share` 0.2698/0.6086을 재현 명령으로 재확인한다.

## 5. 범위 밖

- 영상 생성·다운로드·외부 API 호출
- 수상 원인 인과 추론, 비수상 대조군 수집
- 원본 프레임/WAV 영구 보관
- 생성 모델 학습

## 6. 한계

- 얼굴 면적 프록시는 캐릭터가 작은 와이드/군중/동물/스타일라이즈드 장면에서 과소·과대 추정될 수 있다 → L3 비전 리뷰의 `[OBS]`와 병기한다.
- 컷 검출은 밝기·히스토그램 변화가 작은 디졸브/페이드를 놓칠 수 있다(기존 DES-21 한계와 동일).
- **기존 방법론과 비교 불가**: 이 문서의 컷 검출(히스토그램 상관 이탈/픽셀 diff + 0.25s NMS, ASL p50 2.88)은 DES-21의 `scene>0.15` 분할, `measure_cut_rhythm.py`의 ffmpeg `scene 0.30`, 기존 `reference_pattern.ai_awarded_short_common` 카드의 VLM 3구간×10샷 표본(ASL p50 2.742)과 서로 다른 검출 방식이다. 수치를 섞어 단일 밴드로 만들지 말고 방법론별 표본으로 표기한다. 기존 카드 수치는 이번 측정으로 덮어쓰지 않고, GDP `evidence_refs`에서 두 근거를 함께 참조한다.
- ASR(`tiny.en`)은 정확도 한계가 있어 단어수·밀도 지표 참고용이며 대사 원문 인용은 리뷰에서 신중히 다룬다. corpus 20/20편·own 6/6편 모두 측정됐다(corpus `wpm_over_video` median 50.9 [28.48–70.83], own 81.25 [72.8–90.15] → above_band). 다만 `wpm_over_video`는 DES-67 `optional_metrics` 고정 지표라 GDP `bands`·`DQP-08` 밴드 판정에는 넣지 않고 `GAP-REPORT` 참고 지표로만 쓴다.
- 수상작은 1280×540~1920×804(16:9 10편 + 2.327~2.388:1 10편), 3.4~7.2분 단편이고 자사는 9:16 79.5~89.0초 마이크로드라마라 절대 비교는 화면비·포맷 차이를 포함한다. L3 리뷰는 36프레임 샘플(10+26)이며 연속 시청·오디오 청취가 아니다.
