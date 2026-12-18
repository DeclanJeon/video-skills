# 16 — Tier M 하이브리드 (`hybrid_still_i2v`) 제작 계약

- 문서 ID: `DES-16` · 상태: `active`
- 상위/연계 계약: [DES-01 파이프라인·게이트](01-pipeline-and-gates.md) · [DES-03 아티팩트·인덱스](03-artifact-index.md) · [DES-15 무성 애니매틱](15-silent-animatic-contract.md)

본 계약은 기존 `studio_full` 스튜디오 파이프라인·원장 격리·오디오 3원칙(`native` 우선, `MUS` `post_only`)·기존 스키마/해시 호환을 **손실 없이 100% 보존**하면서, 옵트인(Opt-in)으로만 활성화되는 Tier M 하이브리드 경로를 정의한다.

---

## 1. 목적과 활성화 조건
오프닝 훅(0–15초)·감정 정점·핵심 액션 컷만 AI 영상 생성(`i2v`)으로 제작하고, 서사 연결·설명·회상 컷은 P5 고정 패널을 로컬 스틸 모션(`still_motion`)으로 렌더해 결합하는 비용·속도 최적화 경로다.
- `04_board/index-header.json` 선택 필드 `production_tier`: `"studio_full"`(생략 시 기본값) | `"hybrid_still_i2v"` | `"silent_animatic"`.
- `04_board/index.csv` 선택 열 `render_mode`: `"i2v"`(생략·빈칸 시 기본값, 단 `silent_animatic`은 `"still_motion"`) | `"still_motion"`.

---

## 2. 가드레일 (`IX12` 및 기존 게이트)
1. `studio_full`(또는 `production_tier` 생략)에서 `render_mode == "still_motion"` 사용은 금지한다(`IX12`).
2. `hybrid_still_i2v`에서는 **최소 1개 이상의 `i2v` 컷과 1개 이상의 `still_motion` 컷**이 있어야 한다(`IX12`).
3. P2/P5 기준 에셋 선행 생성(`CHR`→`LOC`→`PRP` 고정 후 패널 생성), `audio_path` 3원칙, `MUS` `post_only` 규약은 그대로 적용된다.
4. `--stage prompt`에서 `still_motion` 컷은 `gen`(VPR/GEN)을 요구하지 않으나, `sheet`/`panels`/`camera` 및 `need_apr` 조건부 `audio_prompt`는 여전히 필수다.
5. `prompt_batch_check.py`는 `i2v` 컷의 `GEN` 패킷과 `still_motion` 컷의 구간 합이 `[0, runtime_s]`를 빈틈·겹침 없이 분할하는지 검증한다.

---

## 3. 로컬 스틸 모션 렌더 (`scripts/build_hybrid_clips.py`)
- `python3 video-preproduction-skills/scripts/build_hybrid_clips.py <project_dir>`로 `render_mode == "still_motion"` 컷만 `STILL-<cut>.mp4`로 렌더하고 `<out_dir>/hybrid-still-manifest.json`(원본 패널 `source_panel_sha256` + 출력 `output_sha256` 포함)을 생성한다.
- 생성된 스틸 모션 클립은 `i2v` 테이크와 함께 프로덕션/포스트프로덕션으로 인계된다.

## 승인 기록

| 날짜 | 전이 | 승인자 | 근거 | 비고 |
|---|---|---|---|---|
| 2026-11-30 | (신규) → `draft` | legacy(소급) | 최초 작성 커밋 59dbdfe | DES-75 §2.4 소급 기록 |
| 2026-11-30 | `draft` → `review` | legacy(소급) | 설계·구현 정합 확인 | DES-75 §2.4 소급 기록 |
| 2026-12-19 | `review` → `approved` | user | 사용자 지시 "남은 작업들을 전부 진행하자"(2026-12-19, 기존 구현 문서 상태·승인 기록 소급 정비) | DES-75 §2.4 소급 |
| 2026-11-30 | `approved` → `active` | legacy(근거 커밋) | 구현 커밋 59dbdfe 및 회귀 테스트 확인 | DES-75 §2.4 소급 기록 |
