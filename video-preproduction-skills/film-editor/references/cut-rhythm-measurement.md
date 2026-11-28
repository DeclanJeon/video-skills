<!-- Provenance: contents-production-skills@fcb657e video-production-assets/references/09-edit.md (blob ref) + storyboard-schema.md + scripts/measure_cut_rhythm.py (blob c68eecf9e140f00fe4feacb3c6a0b5896acccfd6) -->
# 컷 리듬 계측 및 자기 대조

`film-editor`가 P3 콘티 리듬 검토와 P7 `EDL`·타임라인 리뷰에서 계획 대 실측 컷 리듬을 대조할 때 적용한다.

## 1. 핵심 원칙 (자기 대조 · 미적 무판정)

- 리듬 계측은 **선언된 계획(`shots`/`cuts`, 선택적 `storyboard.rhythm`)과 실측(`--media` 또는 `--cuts`)의 자기 대조**만 수행한다.
- 출력 보고서는 항상 `"aesthetics": "not_judged"`를 포함한다. 평균 컷 길이, 단축 컷 비율, 정적/동적 비율, 외부 코퍼스 분포를 **합격 기준이나 품질 점수**로 사용하지 않는다.
- 측정이 불가능하면(`ffmpeg`/`ffprobe` 미설치, 디코드 불가, duration 미확인) 추측하지 않고 종료 코드 `3`과 `"status": "unverified"`를 반환한다.

## 2. 선택적 리듬 곡선 (`storyboard.rhythm`)

브리프·콘티가 구간별 리듬 의도를 명시할 때만 `storyboard.rhythm` (`{intent, curve[]}`)을 사용한다.

- 각 `curve[]` 항목은 컷 1개가 아니라 **리듬 구간 1개**를 나타낸다:
  `{id, beat_ids, shot_ids, energy (1..5), cadence, planned_duration_s, cut_out_phase, exit_handle_frames, reason}`.
- `cadence` ∈ `steady | accelerando | ritardando | brake | peak | release`.
- `cut_out_phase` ∈ `pre_action | mid_action | impact | reaction | settle`.
- **핸들 용량 검증:** `cut_out_phase`가 `mid_action` 또는 `impact`인 구간의 마지막 커버 컷은 실제 소스 클립에 `exit_handle_frames + 2` 프레임 이상의 여유(`source_duration_s - source_in_s - (end_s - start_s) * playback_rate`)가 있어야 한다. 부족하면 `handle_shortfalls`에 기록하고, 핸들 확보가 불가능할 때는 `cut_out_phase: settle`로 낮추고 사유를 `reason`에 적는다(사후 트림으로 부족을 숨기지 않는다).

## 3. 계측 도구 (`scripts/measure_cut_rhythm.py`)

```bash
# 1) 계획 전용 비교 (미디어 미제공 시; 자기 비교이므로 실제 리듬 검수 대체 불가)
python3 scripts/measure_cut_rhythm.py --project <project.json> --out <rhythm-report.json>

# 2) 실측 영상 대조 (ffmpeg 장면 전환 검출 + ffprobe 실제 영상 길이)
python3 scripts/measure_cut_rhythm.py --project <project.json> --media <assembled.mp4> --out <rhythm-report.json>

# 3) 외부 편집기/수동 컷 CSV 대조 (start_s, end_s, 선택 shot_id)
python3 scripts/measure_cut_rhythm.py --project <project.json> --cuts <cuts.csv> --out <rhythm-report.json>
```

- **종료 코드:** `0` 보고서 생성, `2` 입력/FPS/CSV 오류(`status: error`), `3` 계측 불가(`status: unverified`).
- **상태 의미:**
  - `planned_only`: `--media`/`--cuts` 없이 프로젝트 계획 컷만 집계.
  - `measured` / `supplied`: 모든 계획 컷이 매칭되고 커버리지 공백·중첩이 없음.
  - `partial`: 미매칭 검출 컷(`unmatched_detected`), 미커버 계획 컷(`unmatched_planned`), 또는 `coverage_gaps`/`coverage_overlaps`가 존재함.
  - `unverified`: 실행기 부재·디코드 실패 등으로 측정 불가.

## 4. `EDL` 및 타임라인 리뷰 연결

보고서의 아래 신호는 **수정 지점을 찾는 관찰 지표**이며 자동 불합격 규칙이 아니다.

- `stats.monotony_runs`: 인접 길이가 `±monotony_pct`(기본 `10%`) 이내인 연속 3컷 이상 구간. 의도적 균등 템포가 아니라면 진입/이탈/홀드 변화를 검토한다.
- `stats.same_shot_size_runs`: 동일 `camera.shot_size` 문자열이 연속 3컷 이상 반복된 구간.
- `segments[]`: `storyboard.rhythm` 구간별 계획 길이(`planned_duration_s`) vs 실측 길이(`measured_duration_s`) 및 편차(`delta_s`).
- `curve_check.handle_shortfalls`: 액션 중 컷 전환(`mid_action`/`impact`)에 필요한 실측 핸들 부족 목록.

최종 타임라인 판정은 완성 시퀀스의 실제 정속 재생·청취 근거가 확보된 뒤에만 기록하며, 재생 전에는 `UNVERIFIED`로 남긴다.
