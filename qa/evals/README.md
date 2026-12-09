# `video-skills` `agents-cli eval` QA 가이드

이 디렉토리는 기존 결정론적 17개 게이트(`qa/run_gates.py --quick`) 위에 **`agents-cli eval` 기반 품질 회귀·의미·멀티모달 QA 하네스**를 제공합니다.

## 1. 로컬 결정론적 코드 메트릭 (무과금 · 오프라인 실행 가능)
`build_traces.py`로 16개 대표 케이스(8개 모델×모드 프롬프트 컴파일, 4개 컷 연속성/점프컷 완화, 2개 파이프라인 브리지, 2개 장르 연동)를 생성하고 `agents-cli eval grade`로 채점합니다.

```bash
python3 qa/evals/build_traces.py --out qa/evals/traces/final_traces.json
GOOGLE_CLOUD_PROJECT=local-eval agents-cli eval grade \
  --traces qa/evals/traces/final_traces.json \
  --config qa/evals/local_eval_config.yaml \
  --output qa/evals/results/final \
  --fail-under prompt_compiler_score=0.95 \
  --fail-under continuity_seam_score=0.95 \
  --fail-under pipeline_genre_score=0.95
```

## 2. Baseline vs Final 비교 (`agents-cli eval compare`)
```bash
agents-cli eval compare \
  qa/evals/results/baseline/results_20261209_222520.json \
  qa/evals/results/final/results_<timestamp>.json
```

## 3. LLM-Judge & 멀티모달 영상 채점 (Vertex AI / Gemini 프로젝트 연결 시)
- **의미적 루브릭 채점:** `agents-cli eval grade --traces qa/evals/traces/final_traces.json --config qa/evals/llm_judge_eval.yaml --output qa/evals/results/llm_judge --project <GCP_PROJECT>`
- **렌더링된 영상 점프컷·플리커 비전 채점:** `qa/evals/multimodal_video_sample.json`의 `file_uri`를 실제 GCS `mp4` 경로로 교체한 뒤 `--config qa/evals/multimodal_video_eval.yaml`로 실행합니다.
