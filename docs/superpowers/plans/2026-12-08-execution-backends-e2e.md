# 실행 백엔드 어댑터와 E2E route 체인 Implementation Plan (작업지시서)

> 진행 중 체크박스와 진행률을 갱신한다. 진행률 원장: `qa/execution-e2e-progress.json` (총 가중치 항상 100).

**Goal:** DES-42/43 계약과 SNS 분석 권고를 실행 어댑터·E2E 체인·테스트 수준에서 100% 닫는다.

**Spec:** [2026-12-08-execution-backends-and-e2e-routes-design](../specs/2026-12-08-execution-backends-and-e2e-routes-design.md)

## Global Constraints

- 외부 유료 생성·업로드·신규 대형 모델 설치 금지. pip 신규 설치도 하지 않는다 — optional adapter는 probe만.
- 자동 침묵 삭제/자동 클립 확정/무인 더빙 금지. proposal은 승인 전 소비되지 않는다.
- 노트북 로컬에서 무거운 ML 추론을 실행하지 않는다(잠긴 결정 1·2).
- 기존 테스트 삭제/게이트 약화 금지.
- 완료 주장은 실행한 명령과 출력만 근거로 한다.

---

### Task 1 (B1, 4점): 거버넌스 기준선
- [x] 스펙·작업지시서·진행률 원장 작성

### Task 2 (B2, 16점): 백엔드 프레임워크 + 분석 어댑터
**Files:** Create `scripts/backends/__init__.py`, `scripts/backends/analysis.py`, `references/backend-registry.yaml`, Test `qa/test_backends.py`
- [x] 2.1 Backend 레코드/티어/probe 프레임워크 + registry 로딩
- [x] 2.2 ffmpeg-silence canonical 어댑터(silencedetect→silence_proposals 스키마)
- [x] 2.3 pyscenedetect/faster-whisper/deepfilternet/rife optional probe + degraded fallback
- [x] 2.4 테스트: 미설치 환경에서도 canonical 통과, probe 결과 스키마 검증

### Task 3 (B3, 18점): R-LONG-TO-SHORTS E2E 실행기
**Files:** Create `scripts/longform_to_shorts.py`, Test `qa/test_longform_e2e.py`
- [x] 3.1 ingest 권리 필드 검사 + analyze 단계(오디오 추출/silence/scenes/transcript)
- [x] 3.2 하이라이트 랭킹 propose(침묵 밀도·씬 경계 정렬)
- [x] 3.3 승인 게이트: 미승인 clip_plan render 거부(exit 2)
- [x] 3.4 승인 클립 ffmpeg 컷 렌더 + publish package 연결
- [x] 3.5 합성 fixture(무음 박힌 영상)로 실제 E2E 실행 증거

### Task 4 (B4, 14점): TTS 백엔드 계약 + 어댑터
**Files:** Create `video-preproduction-skills/sound-designer/references/tts-backend-contract.md`, `scripts/backends/tts.py`, Test `qa/test_tts_backends.py`
- [x] 4.1 TTS-JOB 패킷 스키마 + voice consent 필수 필드 계약 문서
- [x] 4.2 typecast 어댑터: prepare/record 패턴, timestamps→alignment.words.json 변환
- [x] 4.3 voxcpm2-colab 어댑터: Colab 잡 스크립트 생성 + 비동기 폴링 패턴 + sha256 가중치 게이트
- [x] 4.4 mimvox omitted + registry 반영, 테스트

### Task 5 (B5, 14점): R-DUB-LOCALIZE 실행기
**Files:** Create `scripts/dub_localize.py`, Test `qa/test_dub_e2e.py`
- [x] 5.1 localization_plan 검증(rights/consent 없으면 전 단계 거부)
- [x] 5.2 translation_units 스키마 validator
- [x] 5.3 align: 단위별 overrun 분석 + retime/split/trim 제안
- [x] 5.4 mix: 더빙+원본 덕킹 ffmpeg 믹스, qa: ebur128 loudness 리포트
- [x] 5.5 합성 wav fixture로 E2E 실행 증거

### Task 6 (B6, 10점): Sonniss SFX 인덱서
**Files:** Create `scripts/sfx_indexer.py`, Test `qa/test_sfx_indexer.py`
- [x] 6.1 디렉터리 스캔→ffprobe 메타+파일명 파싱→sfx-source-registry.json
- [x] 6.2 라이선스 가드 3종(저장소 내부 거부/unlicensed 표시/no-ml 강제)
- [x] 6.3 검색 CLI(키워드/태그/길이) + 테스트

### Task 7 (B7, 8점): 장르 파일럿 승격 스캐폴딩
**Files:** Create `video-preproduction-skills/scripts/genre_pilot.py`, `video-preproduction-skills/genre-cards/pilot-workbook-template.md`, Test `video-preproduction-skills/tests/test_genre_pilot.py`
- [x] 7.1 seed→pilot→calibrated 상태 기계 validator(증거 요구사항)
- [x] 7.2 워크북 템플릿 + 3개 신규 카드 seed 유지 확인 테스트

### Task 8 (B8, 10점): P1 계약급 반영
**Files:** Create `scripts/source_ingest.py`, `scripts/director_bible.py`, `qa/camera-lexicon-matrix.json`, Tests
- [x] 8.1 source_ingest: 장문→씬 분할+asset index(규칙 기반 v1) + 테스트
- [x] 8.2 director_bible: SSOT 스키마+lint + 테스트
- [x] 8.3 카메라 매트릭스 스캐폴드 + 기록 validator(실행은 외부)

### Task 9 (B9, 6점): 최종 회귀·문서·기록
- [ ] 9.1 pytest 전체 회귀 통과
- [ ] 9.2 enhancement-tracker/문서 인덱스 갱신, md 링크 체크
- [ ] 9.3 진행률 원장 100% + 커밋 + second-brain 기록

## Review Focus

1. optional adapter 미설치 시 canonical 체인이 끝까지 동작하는가.
2. 미승인 proposal이 render/mix로 새지 않는가.
3. TTS 어댑터가 API 키를 직접 쥐거나 로컬 GPU 추론을 전제하지 않는가.
4. SFX 파일이 저장소에 복사되지 않는가.
