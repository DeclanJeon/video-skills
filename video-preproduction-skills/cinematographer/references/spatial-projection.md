# 2D 평면·핀홀 투영 검증 (`spatial_spec.py` · `render_projection.py`)

`cinematographer`가 P3 콘티 회의에서 컷 리스트(`CNT`)·스토리보드(`STB`)를 확정하기 전에 **블로킹 동선, 시선·180도 축(`CTY`), 장애물 충돌 여유, 프레임 내 피사체 가시성**을 수치로 사전 검증할 때 사용하는 선택적 참고 문서다.

## 1. 언제 사용하나

다음 중 하나에 해당하면 컷 목록(`CNT.layers.camera`, `CAM-nn`)을 확정하기 전에 선택적으로 실행한다.

- 동일 장소(`LOC-nn`·`SET-nn`)에서 인물(`CHR-nn`)과 소품(`PRP-nn`)이 이동하며 블로킹·거리 변화가 중요할 때
- 리버스숏·교차 컷에서 180도 축(`CTY`의 `axis`) 위반 여부와 화면 좌우 측면을 평면도 좌표로 미리 확인하고 싶을 때
- 좁은 실내·장애물 사이를 돌리/트럭으로 이동하면서 카메라 리그 여유(`clearance_radius_m`)나 프레임 크롭 위험을 수치로 점검할 때

**실행 경계:**
- 단순 2D 구도·고정 대화 컷처럼 수치 좌표가 불필요한 장면에는 강제하지 않는다.
- 이 도구들은 직육면체 대역(box proxy)과 이상적 핀홀 모델만 계산한다. 실제 인체 실루엣·가림(occlusion)·손 접촉·조명·미감·물리 리그 가능성을 증명하지 않으며, 미렌더 항목은 `UNVERIFIED`로 남긴다.
- 실제 3D 지오메트리·가림·접촉 검증이나 명시적 프리비즈가 필요하면 `production-director`에게 3D 프리비즈(`blender-previsualization`) 배정을 요청한다.

## 2. 좌표계와 투영 모델

- **좌표계:** 오른손계(X/Y = 수평 평면도 바닥, Z = 수직 위, 단위 미터 `m`).
- **피사체(`subjects`)·장애물(`obstacles`):** `position`은 발/밑면 중심 `[x, y, z]`, `size_m`은 `[가로, 깊이, 높이]` 직육면체 대역이다.
- **카메라:** `position`은 광학 중심, `target`은 주시점이며 방향 벡터는 `target - position`이다.
- **센서/투영:** 정사각 픽셀, `HORIZONTAL` 센서 fit, shift `0`인 이상적 핀홀 원근 카메라만 지원한다.
  - `fov_x = 2 * atan(sensor_width_mm / (2 * lens_mm))`
  - 유효 세로 게이트는 `sensor_width_mm * height / width`
  - `project()`는 정규화 화면 좌표 `[x_ndc, y_ndc, depth_m]`를 반환한다 (`[0, 1]` 범위 안이면 프레임 내부, `depth_m <= 0`이면 카메라 뒤쪽).

## 3. 명세 스키마 (`camera-spatial-1.0`)와 v2 어휘 매핑

`video-preproduction-skills`의 아티팩트·ID 계약([DES-03](../../docs/design/03-artifact-index.md))과 다음처럼 맞춘다.

| 명세 필드 | 권장 v2 ID / 어휘 | 제약 |
|---|---|---|
| `artifact_id` (선택) | `CAM-01` (`CAM-nn`) | 원장 등록 시 `type`은 `camera_spec` 또는 `spatial_spec` |
| `shots[].id` | `S01-C01` (`Snn-Cnn`) | ASCII 영문·숫자·`_`·`-`만 허용 (`[A-Za-z0-9][A-Za-z0-9_-]*`) |
| `shots[].scene_id` | `S01` (`Snn`) | `SCR`/`CNT` 씬 ID와 일치 |
| `subjects[].id` | `CHR-01`, `PRP-01` | `CNT`·바이블의 인물/소품 ID (`obstacles`와 중복 금지) |
| `obstacles[].id` | `SET-01`, `LOC-01` | 벽·가구·카운터 등 단순 장애물 직육면체 |

### 주요 필드 요약

- **최상위 필수:** `schema_version` (`"camera-spatial-1.0"`), `project_id`, `fps`(양의 정수), `resolution` (`[width, height]`), `subjects`, `obstacles`, `shots`(1개 이상).
- **최상위 선택:** `version`, `artifact_id` (프로젝트 원장 첨부 시 필수).
- **각 `shot` 필수:**
  - `id`, `scene_id`, `purpose`, `motion_reason`, `duration_frames` (양의 정수; 로컬 프레임 `0 .. duration_frames - 1`)
  - `subject_ids` (`subjects`에 존재하는 고유 ID 목록)
  - `camera`: `sensor_width_mm`, `lens_mm`, `clip_start_m`, `clip_end_m`, `roll_deg`(선택, 기본 `0`), `clearance_radius_m`(≥0), `interpolation` (`"linear"` 또는 `"smoothstep"`), `keyframes` (`frame`, `position`, `target`, 선택 `lens_mm` — 반드시 오름차순·중복 없음·`0`과 `duration_frames - 1` 포함)
  - `subject_tracks` (선택): `[{subject_id, interpolation, keyframes: [{frame, position}]}]` — 생략된 피사체는 `subjects[].position`에 고정
  - `axis` (`null` 또는 `{a_subject_id, b_subject_id, allowed_side, exception_reason}`): 2D 평면 바닥면에서 `A→B` 벡터와 `A→카메라` 벡터의 외적 부호로 `positive` / `negative` / `neutral` 측면을 판정한다 (`allowed_side`: `"positive"`, `"negative"`, `"either"`). 180도 축을 의도적으로 넘기면 `allowed_side`와 비교해 경고가 기록되며, `exception_reason`에 관객 재정위 방법을 남긴다.

### 최소 예시 (`S01-C01`)

```json
{
  "schema_version": "camera-spatial-1.0",
  "version": "1.0",
  "artifact_id": "CAM-01",
  "project_id": "sample-dialogue",
  "fps": 24,
  "resolution": [640, 360],
  "subjects": [
    {"id": "CHR-01", "size_m": [0.5, 0.35, 1.7], "position": [-0.8, 0, 0]},
    {"id": "CHR-02", "size_m": [0.5, 0.35, 1.7], "position": [0.8, 0, 0]}
  ],
  "obstacles": [
    {"id": "SET-01", "size_m": [2.0, 0.6, 0.9], "position": [0, 0.6, 0]}
  ],
  "shots": [
    {
      "id": "S01-C01",
      "scene_id": "S01",
      "purpose": "두 인물 사이 간격과 대치 축 고정",
      "motion_reason": "축과 블로킹 기준을 세우는 정지 투샷",
      "duration_frames": 24,
      "subject_ids": ["CHR-01", "CHR-02"],
      "camera": {
        "sensor_width_mm": 36,
        "lens_mm": 35,
        "clip_start_m": 0.1,
        "clip_end_m": 100,
        "roll_deg": 0,
        "clearance_radius_m": 0.2,
        "interpolation": "linear",
        "keyframes": [
          {"frame": 0, "position": [0, -5, 1.6], "target": [0, 0, 0.85]},
          {"frame": 23, "position": [0, -5, 1.6], "target": [0, 0, 0.85]}
        ]
      },
      "subject_tracks": [],
      "axis": {
        "a_subject_id": "CHR-01",
        "b_subject_id": "CHR-02",
        "allowed_side": "negative",
        "exception_reason": ""
      }
    }
  ]
}
```

## 4. CLI 사용법

`video-preproduction-skills` 루트에서 실행한다.

1. **수치 검증 및 전 프레임 분석 (`spatial_spec.py`)**
   ```sh
   python3 scripts/spatial_spec.py camera_spec.json --out analysis.json
   ```
   - `validate()` 통과 후 모든 정수 프레임의 카메라 위치·화각·속도/가속도·각속도·피사체 간 거리(`pair_distances_m`)·직육면체 8개 꼭짓점의 NDC 경계(`bbox_ndc`)·180도 축 측면(`axis_side`)·여유 반경 중첩(`warnings`)을 JSON으로 출력한다.
   - 종료 코드: `0` = 명세 유효, `1` = 검증 오류 또는 읽기/파싱 실패.

2. **프로젝트 매니페스트/원장 정합 검사 (`spatial_spec.py --reconcile`)**
   ```sh
   python3 scripts/spatial_spec.py camera_spec.json --reconcile project.json --artifact CAM-01
   ```
   - `project_id`, `fps`, 등록 아티팩트(`type` ∈ `camera_spec` / `spatial_spec`)와 `version`, `shots[].scene_id`, `duration_frames == round((end_s - start_s) * fps)`, `subject_ids` ↔ `character_ids`/`asset_ids`, 역방향 `numeric` 샷 누락 여부를 검사한다.

3. **선택적 와이어프레임 프리뷰 (`render_projection.py`, Pillow 필요)**
   ```sh
   python3 scripts/render_projection.py camera_spec.json wireframe.png
   ```
   - 각 컷의 시작·중간·끝 프레임(`0`, `duration_frames // 2`, `duration_frames - 1`) 3패널을 수학적 핀홀 투영으로 그린다.
   - 헤더에 명시된 대로 **Blender 렌더가 아닌 수치 프리뷰**이며 가림·조명·연기는 시뮬레이션하지 않는다.

## 5. 경고 해석

| 경고 코드 | 의미 및 조치 |
|---|---|
| `clip_or_behind` | 직육면체 꼭짓점이 `clip_start_m` 미만이거나 `clip_end_m` 초과·카메라 뒤쪽에 위치 |
| `proxy_cropped_or_offscreen` | 대역이 프레임 `[0, 1]` 밖으로 잘리거나 벗어남 (의도된 클로즈업/인서트는 이유를 기록) |
| `axis_side_change` | 카메라가 `axis.allowed_side`와 다른 측면으로 이동 (`CTY` 축 이탈·재정위 사유 확인) |
| `degenerate_subject_axis` | 두 기준 피사체가 수평면에서 겹쳐 180도 축을 정의할 수 없음 |
| `camera_ground_clearance` | 카메라 Z 높이가 `clearance_radius_m` 미만 |
| `camera_clearance_aabb_overlap` | 카메라 위치가 장애물·피사체의 여유 반경 포함 AABB 내부에 진입 |
