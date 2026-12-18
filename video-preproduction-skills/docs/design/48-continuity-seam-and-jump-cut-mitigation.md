# DES-48: 씬·컷·테이크·클립 연결 및 점프컷 완화 계약

- 상태: `active`

## 1. 목적
AI 영상 파이프라인에서 컷과 컷을 이을 때 발생하는 **점프컷(시공간/시선/포즈 튐), 노출·색감 플리커, 오디오 컷 경계 클릭/팝, 앞뒤 0.5초 AI 생성 워블·모핑**을 Preproduction → Production → Postproduction 3단계에서 체계적으로 예방·보정·차단한다.

## 2. 3단계 방어선

### A. Preproduction (예방 & 계약)
1. **컷 상태 연속성 (`state_lint.py`):** `04_board/index.csv`의 `"cut"` 순서를 기준으로 동일 씬 내 인원수(`rlm_actor_count_mismatch`), 소품(`rlm_prop_state_break`), 랜드마크(`rlm_landmark_miss`), **의상(`rlm_wardrobe_drift`)**, **위치(`rlm_position_jump`)** 변화를 검사한다.
2. **J/L-cut & 전환 전략 (`timeline_check.py`, `index_lint.py`):** `jcut:Dnnn<Sxx-Cyy` 문법과 `lcut:Dnnn>Sxx-Cyy` 문법을 모두 검증하며, 보드 선택 컬럼 `bridge_strategy` (`none`, `prev_tail_flf2v`, `video_extend`, `j_cut`, `l_cut`, `match_cut`, `dissolve`, `dip`, `whip_pan`, `cutaway`, `scale_punch_in`)를 지원한다.
3. **축/조명 락 (`prompt_lint.py`):** 컴팩트 프로파일(`multishot_compact`, `action_timeline`)에서도 사이드카 `axis_source`/`lighting` 핀이 등록되어 있으면 `L6`/`L17` 정합성을 건너뛰지 않는다.

### B. Production (체이닝 & 여유 핸들)
1. **클린 끝프레임 추출 (`tail_extract.py` / `production.py extract-tail`):** 직전 테이크의 마지막 `K`프레임에서 Laplacian 선명도와 프레임 간 안정도를 측정해 블러/워블 없는 프레임을 PNG로 추출하고 `DerivedAssetLineage` 리니지(원본 SHA-256, `source_range`, 선택 프레임 인덱스, 선명도, 출력 SHA-256)를 발급한다.
2. **FLF2V(`prev_tail`) 합법 바인딩 (`bindings.py`, `gmf.py`):** `Binding.derived_from`에 검증된 `DerivedAssetLineage`가 첨부된 경우에만 파생 PNG/tail-slice 바인딩을 허용한다.
3. **실제 여유 프레임(Handle) 전달 (`handoff.py`):** `Take.total_frames`와 `source_range`의 앞뒤 여유 프레임을 `Handoff.handles`로 노출해 포스트프로덕션의 디졸브·J/L-cut·끝단 트림이 가능하도록 한다.
4. **조건부 승인 금지 동기화 (`quality.py`):** `rlm_light_flip`, `rlm_expression_mismatch`, `rlm_headroom_cropped`, `rlm_form_break`, `rlm_duplicate_actor`, `rlm_hand_tool_fusion`을 `NON_CONDITIONAL_DEFECTS`에 포함한다.

### C. Postproduction (전환 보정 & 심 QC)
1. **핸들 기반 J-cut 립싱크 보존 (`finish_ops.py`):** `b_handle_in_frames >= audio_lead_frames`일 때 B 클립 영상을 핸들만큼 트리밍하고 오디오를 선행시켜 립싱크 밀림 없는 J-cut을 구현한다.
2. **멀티클립 전환 조립 & 디플리커 (`assemble_sequence`, `deflicker_clip`, `suggest_trims`):** `hard_cut`, `dissolve`, `dip_black`, `dip_white`, `flash`, `whip_left`, `whip_right`, `scale_punch_in`, `insert_cutaway` 전환 및 `acrossfade` 오디오 믹스, FFmpeg `deflicker`, 앞뒤 0.5초 AI 불안정 구간(`ai_edge_instability`) 자동 트림 제안을 제공한다.
3. **시각·오디오 심 QC (`visual_seam_check.py`, `audio_seam_check.py`, `finish_evidence.py`):** 컷 경계 3프레임의 CIE76 Lab ΔE·히스토그램·SSIM·플리커를 `join_relation`별로 검사하고, 오디오 `[t-20ms, t+20ms]` 클릭/팝 트랜지언트를 탐지하여 `PG3`/`PG5` `finish_evidence`에 연결한다.

## 승인 기록

| 날짜 | 전이 | 승인자 | 근거 | 비고 |
|---|---|---|---|---|
| 2026-12-10 | (신규) → `draft` | legacy(소급) | 최초 작성 커밋 c4a0426 | DES-75 §2.4 소급 기록 |
| 2026-12-10 | `draft` → `review` | legacy(소급) | 설계·구현 정합 확인 | DES-75 §2.4 소급 기록 |
| 2026-12-19 | `review` → `approved` | user | 사용자 지시 "남은 작업들을 전부 진행하자"(2026-12-19, 기존 구현 문서 상태·승인 기록 소급 정비) | DES-75 §2.4 소급 |
| 2026-12-10 | `approved` → `active` | legacy(근거 커밋) | 구현 커밋 c4a0426 및 회귀 테스트 확인 | DES-75 §2.4 소급 기록 |
