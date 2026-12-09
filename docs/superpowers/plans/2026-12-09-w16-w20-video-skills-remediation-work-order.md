# W16~W20 종합 보완 작업지시서 (`video-skills`)

- **작성일:** 2026-12-09
- **진행 방식:** Option 1 — `agents-cli eval` Baseline 선측정(W20-01/02) → `W16 → W17 → W18 → W19` 순차 구현·게이트 검증·커밋 → `W20` Final 비교 및 100% 마감
- **진행률 추적:** `docs/plans/w16-w20-repair-tracker.csv` (21개 항목, 총합 100%)

## 워크스트림 구성
1. **W20 Baseline (`W20-01`, `W20-02`, 10%)**: `qa/evals/` 로컬 코드 메트릭 3종 + 16개 대표 케이스 트레이스 생성기(`build_traces.py`) + `agents-cli eval grade` Baseline 측정
2. **W16 파이프라인 크래시 & E2E 단절 수리 (`W16-01`..`W16-05`, 25%)**: `AP-AUD` `UnboundLocalError`, `t_start/t_end` 듀레이션 계산, `previs_v2v` 제외, `StemAsset` 스키마 및 스캐폴더, FFmpeg 네이티브 백엔드, `stage_bridge`/`dub_localize`/`tts` 수리
3. **W17 `DES-48` 씬·컷·테이크 연결 & 점프컷 완화 (`W17-01`..`W17-05`, 25%)**: `state_lint`/`timeline_check(jcut:)`/`prompt_lint`, `prev_tail` 파생 리니지 계약 + `extract-tail` 클린 프레임 추출기, `handoff` 실제 핸들, J-cut 립싱크 수정 + `assemble_sequence` 전환 엔진 + `deflicker` + AI 워블 트림, `visual_seam_check.py` + `audio_seam_check` 클릭/팝 탐지 + `PG3`/`PG5` 증거 배선
4. **W18 `DES-47` 모델 프롬프트 컴파일러 정밀화 (`W18-01`..`W18-04`, 20%)**: P0 버그 4종 수정, 5모드(`T2V/I2V/FLF2V/R2V/V2V`) × 8모델 고유 문법 컴파일, `GmfGen`/`Prepared`/`stage_bridge` 완전 배선 + 샷별 모델 라우팅, `provider_doc_sync` 실조회(`probe-local`/`fetch-registry`/`refresh-profile`)
5. **W19 전 단계 장르 컨텍스트 & 장르 깊이 (`W19-01`..`W19-03`, 15%)**: `references/genre-crosswalk.yaml` + `genre_context` 전 단계 전달, 컴파일러/어댑터/`color_ops`/`caption selector`/`genre_dir` 장르 연동, Wave1 실증(`COMEDY/OFFICE/ROFAN`) 승격 및 공백 장르·`R-MV`·썸네일·P6 보강
6. **W20 Final 비교 & 100% 마감 (`W20-03`, `W20-04`, 5%)**: LLM-Judge/멀티모달 영상 Eval 템플릿 + `agents-cli eval compare` Baseline vs Final 검증 + `qa/run_gates.py --quick` 17/17 + `check-acceptance` 52/52 + 세컨드브레인 기록
