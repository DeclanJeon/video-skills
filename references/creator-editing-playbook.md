# Creator Editing Playbook — 레퍼런스 주도 재편집 실행 계약 (W13)

적용 경로: `R-BRANDED-SHORTS-EDIT`에서 사용자 소유 토킹헤드·인터뷰·강의·화면녹화를 레퍼런스 스타일 쇼츠로 재편집할 때. 이 문서는 2026-12-08 Pi 세션에서 분석한 6개 크리에이터 영상(`Wbrye-4mEuE` 및 추가 5편)의 공통 실행 절차를 vendor-neutral하게 증류한 것이다.

## 증거 한계

- 크리에이터가 말한 조회수·성능·렌더 시간·AI 비용은 외부 검증 없는 주장으로 취급한다.
- HyperFrames Reverse, 아바타 사용, Trial Reels, 월간 아웃라이어 분석은 이 경로의 필수 실행 계약이 아니다. 성과 분석은 별도 성장 루프로 넘긴다.
- 사운드 예산(30초당 효과음 수, 음성 대비 LU 범위)은 관찰된 참고값이다. 기존 `DES-30`의 hard max `2 hits / 5초`를 완화하지 않는다.

## 필수 파이프라인

`style_lock`까지의 기존 절차(`analyze-clip` → `extract-refs` → `lock`)는 유지한다. 이후 반드시 다음 게이트를 추가한다.

1. **러프컷 계획 승인 — `pipeline/roughcut-plan.json` + `pipeline/roughcut-waveform.png`**
   - 컷은 단어 단위 전사와 오디오 파형을 **함께** 사용한다. 전사만 보고 자르지 않는다.
   - `analysis/silence_proposals.json`은 후보일 뿐이며, 사람이 실제 길이와 의미를 확인한다.
   - 녹화 중 “command” 같은 마커 발화는 편집 지시 후보로만 사용하고 최종 오디오에서는 제거한다.
   - 박수/시각 동기 신호가 있으면 컷 전에 오디오-영상 sync drift를 확인한다.

2. **스토리보드 승인 — `pipeline/storyboard-plan.json`**
   - 각 beat는 `beat_id`, `start`, `end`, `you_say`, `on_screen`, `working`을 갖는다.
   - `you_say`는 말/자막 의도, `on_screen`은 화면 설계, `working`은 유지·삭제·수정 메모다.
   - 렌더 전 승인한다. 승인 전 `render --mode proxy`는 실행 CLI가 차단한다.

3. **프록시 반복**
   - `540×960` 프록시로 싼 반복을 먼저 한다. 피드백은 `part_id + timecode + note`로 남기고 `patch`로 국소 수정한다.
   - 구현자와 검수자를 분리한다. inline self-review를 독립 검수라고 부르지 않는다.

4. **사운드 큐레이션 승인 — `pipeline/sound-curation.json`**
   - 사람이 실제로 들어본 후 Yes/Maybe/No로 분류한다. 파일명만 보고 승인하지 않는다.
   - 승인된 큐만 마스터 렌더의 후보다. 기존 SFX 라이선스 가드와 `DES-30` 리듬 예산을 우선한다.

5. **하드웨어 보고 — `pipeline/hardware-report.json`**
   - 마스터 렌더 전 CPU/OS/ffmpeg/encoder/NVIDIA probe를 기록한다.
   - 하드웨어를 추정하거나 특정 GPU를 전제하지 않는다. heavy inference는 기존 `backend-registry`의 remote-gpu 규칙을 따른다.

## CLI 계약

```bash
python3 scripts/branded_shorts.py init-pipeline --project <PROJECT>
python3 scripts/branded_shorts.py approve-pipeline --project <PROJECT> --stage roughcut --approved-by <NAME>
python3 scripts/branded_shorts.py approve-pipeline --project <PROJECT> --stage storyboard --approved-by <NAME>
python3 scripts/branded_shorts.py check-pipeline --project <PROJECT> --mode proxy
python3 scripts/branded_shorts.py render --project <PROJECT> --mode proxy

# 사람 프록시 리뷰/patch 이후
python3 scripts/branded_shorts.py approve-pipeline --project <PROJECT> --stage sound --approved-by <NAME>
python3 scripts/branded_shorts.py hardware-report --project <PROJECT>
python3 scripts/branded_shorts.py check-pipeline --project <PROJECT> --mode master
python3 scripts/branded_shorts.py render --project <PROJECT> --mode master
```

`check-pipeline`은 승인 누락, 비어 있는 storyboard beat, 잘못된 beat 시간, 그리고 전사가 있는 경우 `edit-spec` 컷 경계가 단어 중간을 자르는 문제를 보고한다.

## 제외·후속 항목

- 비트별 독립 렌더 캐시, 영상의 레이어 단위 역설계, 자동 훅 변형 생성은 아직 실행 계약이 아니다.
- 이런 기능을 추가할 때는 별도 설계와 실패 테스트부터 시작한다.
