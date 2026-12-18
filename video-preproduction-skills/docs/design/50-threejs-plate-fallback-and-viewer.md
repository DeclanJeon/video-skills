# 50 — Three.js 플레이트 폴백·웹 뷰어, Blender 제거 (`DES-50`)

- 문서 ID: `DES-50`(공백이던 50번 — 47번은 `47-provider-doc-sync-and-model-prompt-compiler`) · 상태: `active` (2026-12-11 구현, 무료 범위 검증 완료)
- 상위/연계: [DES-35](35-previs-v2v-camera-lock-contract.md) · [DES-39](39-previs-guided-motion-bundle.md) · [DES-46 BoneDry](46-bonedry-plate-and-complex-motion-contract.md)
- 사용자 결정 (2026-12-11): Blender 의존을 코드까지 삭제하고, Three.js를 플레이트 폴백 + 웹 뷰어로 쓴다.

## 1. 결정

| 항목 | 내용 |
|---|---|
| 삭제 | Blender 경로 전부: `engine="workbench"`/`"adapter"`, `assets/workbench_plate.py`, `assets/mannequin_rig.py`, `BLENDER_PREVIS_SCRIPT`, Blender 필수 preflight, Blender 전용 테스트 |
| 플레이트 엔진 | `bonedry`(기본) · `threejs`(폴백). CLI `--plate-engine auto|bonedry|threejs`, 기본 `auto` |
| `auto` | BoneDry(`plateforge`)가 있으면 BoneDry. 없을 때만 Three.js. **M4 복합 모션은 폴백하지 않고 `BLOCKED`**(Three.js 스틱 마네킹은 M4 어휘를 표현하지 못한다) |
| 기록 | `plate_meta.json`: `engine: BONEDRY\|THREEJS`, `renderer`(plateforge 해시 또는 `three@<ver> src:<해시>`), 폴백이면 `engine_fallback_from`/`engine_fallback_reason`. 몰래 바꾸지 않는다(PV09 정신) |
| 뷰어 | `scripts/previs_v2v/viewer.py`: 같은 장면을 브라우저에서 스크럽·재생, 자유 궤도 + 샷 카메라 프러스텀·궤적 표시, 현재 카메라를 키프레임 JSON으로 복사 |

## 2. 구조

```
camera-spatial-1.0 + extras.json
        │  frame_script.py  (spatial_spec.sample/subject_positions 재사용: 수학은 Python 한 곳)
        ▼
frame-script.json  (프레임별 카메라·박스·마네킹 변환·관절 각도)
        ├─ render.mjs (puppeteer-core + 헤드리스 Chrome, SwiftShader) → frame_%06d.png → ffmpeg → plate_<cut>.mp4
        └─ viewer.html (같은 scene.js) → 사람 검수
```

- JS는 미리 계산된 변환만 적용한다. 카메라 보간·facing `auto`·걸음 위상·포즈 키 보간이 JS에 없으므로 엔진 간 궤적 드리프트가 구조적으로 생기지 않는다. 테스트가 렌더된 픽셀 위치를 `spatial_spec.project`와 대조한다(허용 3%).
- 좌표계: Z-up, 미터. 마네킹 정면은 로컬 -Y, `facing_deg`는 +Z 기준 반시계. 코 마커(`FACING_MARKER`)로 앞뒤 모호성을 제거한다(PV05).
- 마네킹 어휘: 걷기(`gait`, `period_frames`), 관절 포즈 키(`pose`), 손 소품(`cup|box|ball|phone`), `facing_deg`(`auto` 포함). 이전 Blender 마네킹과 같다.
- M4 표지(4족·`motion_clip` 비보행·`upper_layer`·`equip`·`sequence`)가 있으면 `FrameScriptError` → `ValueError`로 렌더 전에 거부한다.

## 3. 환경 조건

- 필수: `node`, `scripts/previs_v2v/threejs`에서 `npm ci`(three 0.183.0, puppeteer-core 25.19.0 고정), Chrome/Chromium(`CHROME_BIN` 또는 PATH). 브라우저 자동 다운로드는 하지 않는다.
- `preflight.py --mode previs_v2v`와 `pipeline.py --preflight`는 `plate_engine`(BoneDry 또는 Three.js 중 하나)을 요구한다. 하나라도 있으면 통과, 둘 다 없으면 `missing`과 누락 항목을 정확히 보고한다.
- 렌더 속도(이 머신, SwiftShader 소프트웨어 GL): 1280×720 24프레임 약 3.5초. GPU가 있으면 더 빠르다.

## 4. 한계 (정직하게)

- Three.js 플레이트는 박스·스틱 마네킹 수준이다. 복합 모션은 BoneDry 전용이다.
- 가림·조명 정밀도는 BoneDry/이전 Blender와 같지 않다. 카메라 궤적만 명세와 동치로 검증했다.
- V2V 전이 품질은 B4-WALK 유료 실험(2026-12-11)에서 BoneDry 대조군과 동급으로 확인했다. 단, 보행 1컷·일러스트풍 1종일 뿐이다.
- 뷰어는 읽기 전용이다. 카메라 키프레임을 명세에 되쓰지 않고, 복사한 JSON을 사람이 `CAM-nn@vN` 새 버전에 반영한다(승인된 버전 불변 규칙).

## 5. 검증 계획

| 단계 | 내용 | 비용 |
|---|---|---|
| 무료 | `tests/test_previs_v2v_threejs.py`: 프레임 스크립트·엔진 해소·파이프라인 기록·실제 헤드리스 렌더(카메라 투영 대조) | 무료 |
| 유료 | 같은 컷 BoneDry vs Three.js 플레이트를 V2V로 보내 카메라 이동량·외형 유지 비교(보행 1컷부터). 크레딧 견적을 승인받은 뒤 실행 | 유료 |

**유료 단계 완료(2026-12-11)**: B4-WALK Three.js 플레이트 2회 생성(각 15cr, 합계 30cr). 시각 QA PASS — 피사체 정체성·보행 방향·걸음 연속성 대조군과 동급이며, 한 출력은 플레이트의 기둥 프롭 배열까지 전이했다. 증거·차단 우회 기록은 `docs/research/2026-12-11-threejs-plate-v2v/README.md`.

## 승인 기록

| 날짜 | 전이 | 승인자 | 근거 | 비고 |
|---|---|---|---|---|
| 2026-12-11 | (신규) → `draft` | legacy(소급) | 최초 작성 커밋 ff0fe67 | DES-75 §2.4 소급 기록 |
| 2026-12-11 | `draft` → `review` | legacy(소급) | 설계·구현 정합 확인 | DES-75 §2.4 소급 기록 |
| 2026-12-19 | `review` → `approved` | user | 사용자 지시 "남은 작업들을 전부 진행하자"(2026-12-19, 기존 구현 문서 상태·승인 기록 소급 정비) | DES-75 §2.4 소급 |
| 2026-12-11 | `approved` → `active` | legacy(근거 커밋) | 구현 커밋 929ecc0 및 회귀 테스트 확인 | DES-75 §2.4 소급 기록 |
