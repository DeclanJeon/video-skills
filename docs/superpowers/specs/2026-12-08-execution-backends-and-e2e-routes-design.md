# 실행 백엔드 어댑터와 E2E route 체인 설계 (2026-12-08)

상태: 승인 대기 → 실행. 전제: DES-42/43 계약은 머지 완료. 이 배치는 **계약을 실제로 작동하게 만드는 실행 계층**이다.

## 배경과 잠긴 결정

SNS 링크 50개 분석(2026-12-08)과 주간 작업 대조 결과, video-skills의 남은 격차는 원칙/계약이 아니라 **실행 어댑터·E2E 체인·실측 검증**이다. 잠긴 결정:

1. **노트북 = 오케스트레이션만.** 무거운 추론(TTS, ML 분석)은 로컬에서 돌리지 않는다. 로컬 CPU-only VoxCPM2는 RTF ~45로 비현실적이라 파일럿에서 이미 폐기됐고, Colab T4 경로(RTF 2.74, F0 PASS)가 검증됐다 (`docs/research/2026-12-07-local-tts-korean-voice-lock.md`).
2. **실행 티어 분리**: 모든 백엔드는 `cloud-api`(Typecast 등), `remote-gpu`(Colab 워커), `local-shell`(ffmpeg 등 경량 CLI), `local-cpu`(경량 모델만) 중 하나로 선언한다. `local-cpu`에 무거운 모델을 올리는 것은 계약 위반이다.
3. **canonical은 항상 동작해야 한다.** optional adapter 미설치 상태에서도 ffmpeg 기반 기본 체인이 끝까지 실행된다.
4. **자동 삭제/자동 채택 금지** — DES-42와 동일. 모든 분석 결과는 proposal이며 사람 승인 전 소비되지 않는다.
5. Mimvox는 개인·비상업 라이선스 + 로컬 추론 비현실로 **평가 보류(omitted)**. 채택하지 않는다.
6. Typecast는 이미 프로덕션 검증된 cloud-api 백엔드(`/with-timestamps` 타임스탬프 — Whisper 정렬 불필요 교훈, brain 2026-12-06)로 canonical 1순위.

## 아키텍처

```text
scripts/backends/            실행 티어 계약 + probe 프레임워크
  __init__.py                Backend 레코드, registry 로딩, probe()
  analysis.py                ffmpeg-silence(canonical) / pyscenedetect / faster-whisper / deepfilternet / rife
  tts.py                     typecast(cloud-api) / voxcpm2-colab(remote-gpu) / mimvox(omitted)
scripts/longform_to_shorts.py  DES-42 실행 체인 CLI
scripts/dub_localize.py        DES-43 실행 체인 CLI
scripts/sfx_indexer.py         Sonniss/로컬 SFX 인덱서 + 라이선스 가드
scripts/source_ingest.py       장문 텍스트 → scene/asset index (P1)
scripts/director_bible.py      감독 결정 SSOT 통합 + 린트 (P1)
references/backend-registry.yaml   백엔드 등록부(단일 정본)
qa/camera-lexicon-matrix.json      카메라 어휘 검증 매트릭스 스캐폴드 (P1)
```

## 스트림별 설계

### B2 — 백엔드 프레임워크 + 분석 어댑터

- `Backend` dataclass: name, tier, kind(analysis/tts), install_hint, probe_cmd 또는 probe_import.
- `probe()`는 가용성만 보고한다. 미설치는 오류가 아니라 `available=False` + canonical fallback 안내.
- ffmpeg-silence: `silencedetect` 출력을 파싱해 `silence_proposals.json` 스키마로 변환. canonical이며 `adopted=False`로 시작.
- pyscenedetect: 설치 시 `scenes.json` 생성, 미설치 시 정적 fallback(단일 씬) + `degraded` 플래그.
- faster-whisper/whisperx: 설치 시 `transcript.words.json`, 미설치 시 `transcript.unavailable.json`(사유 명시). 체인은 자막 없이도 동작.
- deepfilternet/rife: probe와 계획 필드만. 이 배치에서 실제 처리 체인에 연결하지 않는다(후속 실측 대상).

### B3 — R-LONG-TO-SHORTS E2E (DES-42 실행기)

단계: `ingest`(권리 확인 필드 검사) → `analyze`(오디오 추출, silence canonical, scenes/transcript optional) → `propose`(하이라이트 랭킹: 침묵 밀도 낮고 장면 경계에 정렬된 구간) → `render`(승인된 clip_plan만 ffmpeg 컷) → `package`(publish_package 계약 연결).

- 승인 없는 clip_plan으로 render를 호출하면 거부한다(exit 2).
- fixture 검증: ffmpeg로 무음 구간이 박힌 합성 영상을 만들어 실제 체인을 끝까지 돌린다.

### B4 — TTS 백엔드 계약

- `tts-backend-contract.md`: 공통 I/O(`TTS-JOB` 패킷: text, voice_ref, emotion, target_duration, output spec) + 실행 티어 + voice consent 필드 필수.
- typecast adapter: 준비/기록만 한다(직접 API 호출·키 보유 금지 — music_route.py의 gemflow 패턴과 동일). 타임스탬프 응답을 `alignment.words.json`으로 변환.
- voxcpm2-colab adapter: 검증된 Colab CLI 패턴(`colab new -s <name> --gpu T4` → upload → 비동기 exec → 파일 폴링)을 스크립트로 생성한다. async job-session 계약(DES 배치)과 연결. **colab exec 30초 무출력 타임아웃 → Popen 비동기+파일 폴링 필수** 교훈을 코드에 박는다.
- mimvox: registry에 `status: omitted`, omission reason(라이선스+로컬 추론 비현실).

### B5 — R-DUB-LOCALIZE 체인 (DES-43 실행기)

단계: `plan`(localization_plan 검증: rights/voice_consent/backend) → `translate`(translation_units.json 스키마 — 번역 자체는 사람/외부, 체인은 검증만) → `align`(단위별 소스 발화 시간 대비 목표 시간, overrun 정책: retime/split/trim 제안) → `mix`(더빙 음성 + 원본 덕킹 ffmpeg 믹스) → `qa`(ebur128 loudness + timing report).

- rights_confirmed 또는 voice_consent_confirmed가 false면 어떤 단계도 실행 불가.
- 실제 TTS 합성은 외부(B4 어댑터 경유). 체인 테스트는 합성 wav fixture로 검증한다.

### B6 — Sonniss SFX 인덱서

- 로컬 디렉터리를 스캔해 ffprobe 메타데이터 + 파일명 파싱으로 `sfx-source-registry.json` 작성.
- 라이선스 가드: ①인덱스 대상이 저장소 내부면 거부(재배포 금지) ②license attestation 없으면 `unlicensed` ③AI/ML 학습 입력 금지 플래그를 모든 레코드에 강제.
- 검색 CLI: 키워드/태그/길이 필터.

### B7 — 장르 파일럿 승격 스캐폴딩

- `genre_pilot.py`: seed → pilot → calibrated 상태 기계 validator. pilot 승격은 파일럿 산출물 + QA 증거 링크, calibrated 승격은 evidence-backed 규칙 1개 이상을 요구.
- 파일럿 워크북 템플릿(3개 장르 공용). 카드 자체는 seed로 둔다 — 실제 파일럿 제작은 외부 프로덕션 작업.

### B8 — P1 계약급 반영

- `source_ingest.py`: 장문 텍스트 → 씬 분할 + 인물/장소/소품 언급 추출 → asset index JSON(series-bible/연속성 린트 스키마 호환). 규칙 기반 v1.
- `director_bible.py`: 기존 흩어진 감독 결정 참조(카메라 어휘·음악 설계·썸네일 아키타입 등)를 하나의 SSOT 스키마로 통합하는 validator + lint.
- `qa/camera-lexicon-matrix.json`: 어휘 × 모델 검증 매트릭스 스캐폴드 + 기록 스크립트. 실제 렌더 검증은 외부 실행으로 명시.

## 완료 기준(배치)

- 모든 신규 스크립트에 pytest 통과, 기존 테스트 회귀 없음.
- B3/B5는 합성 fixture로 실제 E2E 실행 증거.
- 외부 의존 실행(실제 Colab 잡, 실제 Typecast 호출, 실제 파일럿 영상)은 limitation으로 명시 — 배치 범위 밖.
