# Narrative Ad Production Contract

대사·내러티브가 있는 CF/시네마틱 광고 제작 시 적용하는 프리프로덕션 계약.
몽타주 CF(제품 매크로 교대형)와 달리 캐릭터·목소리·조명 연속성이 생존 조건이다.

## 배경 (측정 근거)

2026-12 lumaseoul-red-lip-cf50 v1 감사에서 확인된 실패:
- 캐릭터: 스틸 유사도 0.60 → I2V 클립 0.36-0.42로 하락. 게이트 부재로 드리프트 통과
- 목소리: 같은 화자 f0이 컷 간 216Hz→333Hz로 점프 (±12% 게이트 미적용 시)
- 조명: 같은 공간 연속 컷의 온도차 12단위·노출차 20단위. 그레이드 패스 부재
- 연속성: 투샷에서 조연이 다른 인물(금발)로 생성 — 단일 input-ref만 사용한 결과

## 필수 블루프린트 필드

```yaml
color_script:            # 씬 그룹별 타겟 — 포스트 그레이드 기준
  <scene_group>: {kelvin: int, exposure_ev: float, saturation: float}
lighting_bible:          # 모든 스틸 프롬프트에 강제 삽입하는 조명 문자열
  key: "camera-left soft key, 4:1, warm practical rim"
voice_spec:
  <character>: {f0_target_hz: int, tolerance_pct: 12, tone: str}
continuity_sheet:        # 컷별 의상/소품/메이크업 상태 (예: 립스틱은 C09 이후만)
  <cut_id>: {wardrobe: str, props: str, makeup: str}
shot_table:              # 샷 사이즈·렌즈·아이라인 방향 (대사 커버리지 매칭용)
  <cut_id>: {size: WS|MS|MCU|CU, lens_mm: int, eyeline: camera-left|camera-right|center}
```

## QA 게이트 (scripts/)

1. **face_gate.py** — SFace 코사인 유사도
   - 스틸: master 대비 ≥0.55 미만이면 재생성
   - 클립: 0.5s/1.5s/2.5s/3.5s 4프레임 샘플, 각 ≥0.35이고 평균 ≥0.45 미만이면 재생성
   - 모델: `scripts/models/` (yuenet+sface onnx)
2. **voice_gate.py** — f0 autocorrelation 측정
   - 첫 승인 대사 컷을 레퍼런스로 고정, 이후 컷 ±12% 게이트
   - 레퍼런스는 캐릭터별로 유지 (voice_spec.f0_target_hz와 교차 확인)
3. **color_grade.py** (`P7` 포스트프로덕션 전용, DES-85) — meanY/온도/채도 측정 + eq/colorbalance 필터 생성
   - `GEN`/`QA5` 프로덕션 단계에서는 실행하지 않으며(`face_gate`/`voice_gate`만 수행), `P7`(`color-finisher`)에서 `color_ops.shot_match`/`color_qa`와 함께 컷별 측정 → color_script 타겟으로 보정 → 전체 통일 curves 적용

## 생성 규칙

- **투샷 이상**: 같은 프레임에 고정 캐릭터 2명 → codex-imagen `--input-ref`를 두 번 첨부 (양쪽 identity 모두)
- **조연도 마스터 관리**: 등장 2컷 이상 조연은 마스터 스틸 1장을 먼저 생성하고 input-ref로 재사용
- **배경 텍스트 금지**: 프롬프트에 "no readable text, no real brand names" 명시 (상표 노출 사고 방지)
- **대사 클립**: 프롬프트에 voice_spec.tone 문자열을 그대로 포함 + 생성 후 voice_gate 통과 확인

## I2V 드리프트 대책

- veo-lite는 입력 스틸 대비 유사도를 ~0.2 깎는다 (측정됨)
- 히어로 클로즈업 컷은 omni 계열 `--end-frame` 보간(시작+끝 스틸 2장 고정) 검토
- 재생성 루프 예산: 컷당 최대 2회. 2회 실패 시 사람에게 에스컬레이션

## 모델 설치 (face_gate)

`scripts/models/`의 onnx 2종은 git 미포함. 최초 1회 다운로드:
```
curl -sL -o scripts/models/face_detection_yunet_2023mar.onnx https://github.com/opencv/opencv_zoo/raw/main/models/face_detection_yunet/face_detection_yunet_2023mar.onnx
curl -sL -o scripts/models/face_recognition_sface_2021dec.onnx https://github.com/opencv/opencv_zoo/raw/main/models/face_recognition_sface/face_recognition_sface_2021dec.onnx
```
