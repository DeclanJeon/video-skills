# 오케스트레이션 실행 계약

모든 명령은 프로젝트 루트에서 `PYTHONPATH=caption-direction/assets`를 지정한다. CLI는 로컬 도구를 실행하고 검증된 다음 행동을 반환한다. 의미 해석·문구·연출 판단은 현재 에이전트가 수행한다. 별도 LLM 서비스·하위 에이전트 자동 실행은 없다.

## 1. 실제 실행 순서

```bash
PYTHONPATH=caption-direction/assets python3 -m caption_design.session_cli start --video INPUT.mp4 --out RUN/00-start.json
PYTHONPATH=caption-direction/assets python3 -m caption_design.session_cli prepare --session RUN/00-start.json --out RUN/analysis --samples 5
```

첫 `next_action`의 분석 지침을 읽고, 추출된 프레임 파일을 실제 이미지 읽기 도구로 검사한다. prepare는 수치·프레임 준비일 뿐 의미 분석 완료가 아니다. ROI를 정할 근거가 있으면 `--roi x,y,width,height`를 추가한다. 전사·문구가 없으면 작업 종류를 확인하고, 필요한 정보를 사용자에게 묻는다. 음성 존재 여부는 실제 FFprobe로 확인하며 청취 여부와 구분한다.

`analysis/preparation.json`을 `AnalysisPreparation`으로 읽고 실제 관찰을 추가해 `AnalysisPacket`을 만든다. 프레임 관찰과 숫자 측정·추론·알 수 없음은 서로 다른 정보다. 관찰 frame은 제공된 실제 표본 frame이어야 한다. 실제 영상 프레임인지/장면 내용이 맞는지에 대한 에이전트의 관찰은 진술이며, 파일 해시 검사가 지각 내용을 증명하지는 않는다.

```python
from pathlib import Path
from caption_design.session_types import AnalysisPreparation, AnalysisPacket, Observation
prep = AnalysisPreparation.model_validate_json(Path('RUN/analysis/preparation.json').read_text())
# 아래 관찰은 예시다. 실제 본 프레임의 내용으로 작성한다.
packet = AnalysisPacket(report=prep.report, frames=prep.frames,
    observations=(Observation(frame=prep.frames[0].frame,
        description='실제로 본 장면과 자막 회피 정보를 여기에 기록'),),
    sampling_limit='선택한 표본만 확인했으며 전체 재생·청취는 하지 않음')
with Path('RUN/analysis-packet.json').open('x') as stream:
    stream.write(packet.model_dump_json(indent=2))
```

```bash
PYTHONPATH=caption-direction/assets python3 -m caption_design.session_cli advance --session RUN/00-start.json --packet RUN/analysis-packet.json --out RUN/01-analysis.json
```

이제 `decision`이 반환되어야 한다. 분석 패킷이 수락되기 전 다른 전문 결과를 제출하면 거부된다.

## 2. 연출 판단

`DirectionDecision`:
- `analysis_hash`: 수락된 AnalysisPacket의 `canonical_hash(packet)`.
- `request`: 실제 `DesignRequest`. 분석 패킷 report에서 events만 추가/교체할 수 있다. 원본·표본·치수·FPS·회피 구간·기존 분석은 바꾸지 않는다.
- `style_rationale`: 영상 전체의 폰트/팔레트/배경판/강조 빈도 의도와 이유.
- `judgments`: 모든 event ID마다 역할, 문구 출처, 원문/시간 근거, 실제 표본 frame, 선택 이유. 그래픽은 실제 `data_reference` 파일 해시도 필요하다.

효과 레시피는 명시적으로 판단한다. `auto`는 이 상위 경로에서 허용하지 않는다. 단순 장면은 hold, 정보 전환은 절제된 fade/slide, 의미 강조는 underline 등 목적에 맞게 제안하되 가독성·사용자 의도·지원 범위가 우선한다. 효과 수를 채우기 위해 골고루 배치하지 않는다. 모션 옵션과 실제 지원 범위는 필요할 때 `caption-motion-v2.1.md`와 카탈로그를 확인한다.

제공 문구, 화면 문구 번역, 전사 후보, 청취 검증된 전사, 편집 제안을 구분한다. `transcript_reviewed`는 분석 패킷의 실제 청취 진술이 있어야 한다. 이 필드만 바꿔 청취했다는 증거를 만들 수는 없다.

`advance --session RUN/01-analysis.json --packet RUN/decision.json --out RUN/02-decision.json`으로 제출한다.

## 3. 전문 스킬 실행·결과

응답의 `next_action.instruction`에 나온 스킬만 읽고 실제로 실행한다. 현재 작업 요청은 다음 명령으로 추출한다.

```bash
PYTHONPATH=caption-direction/assets python3 -m caption_design.session_cli status --session RUN/02-decision.json --request-out RUN/current-request.json
```

`SpecialistResult`의 `input_hash`는 그 **현재** DesignRequest의 canonical_hash다. `document`는 실제 해당 owner SKILL.md의 `Artifact.capture(path)`다. `proposal`은 작업을 수행한 뒤의 전체 DesignRequest, `notes`는 실제 검토/변경 근거, `findings`는 남은 항목이다. 읽은 파일이나 완료 플래그만 제출하는 것은 결과가 아니다. 제안이 바뀌지 않아도 검토 근거는 필요하다.

| 스킬 | 선택 조건 | 변경 가능한 필드 |
|---|---|---|
| typography | 자막이 있으면 필수 | exact font, font_px, max_lines/safe, event region/protected |
| color | 자막이 있으면 필수 | palette, accent |
| motion | hold/설명 그래픽 외의 모션 레시피가 있을 때 | recipe/options, entrance_ms/max_scale |
| graphics | typed 그래픽과 근거·목적이 맞을 때 | 배치 region; 문구·수치 payload는 판단 단계에서 이미 근거화 |

순서는 typography → color → 선택된 motion → 선택된 graphics다. 최종 타이포/모션 외곽/국소 대비는 기존 단일 planner에서 함께 해석한다. 배치가 바뀌어 기존 ROI가 맞지 않으면 대비 미검증 경고를 숨기지 말고 `refresh-analysis`를 실행한다. 이 명시적 전이는 기존 분석에 의존하는 판단/전문 결과/계획/승인을 무효화하고, 실행 이력·QA 이력·수정 횟수는 유지한다. 새 체크포인트에서 prepare로 새 ROI를 측정하고 프레임을 확인해 분석 패킷을 제출한다. 제어기 바깥에서 전문 스킬이 분석을 고쳐 쓰지 않는다.

```bash
PYTHONPATH=caption-direction/assets python3 -m caption_design.session_cli refresh-analysis --session RUN/current.json --reason '배치가 기존 ROI를 벗어나 상단 영역 재측정이 필요함' --out RUN/refresh-requested.json
PYTHONPATH=caption-direction/assets python3 -m caption_design.session_cli prepare --session RUN/refresh-requested.json --out RUN/refreshed-analysis --samples 5 --roi 90,60,900,140
```

원본 바이트가 바뀐 경우는 이 재측정이 아니라 새 원본에 대한 새 세션이다. 기존 결과는 예전 체크포인트에 남고, 새 판단은 원본 DesignRequest에서 갱신한다. 이미 스케일된 DirectionPlan.profile을 재입력하지 않는다.

문구·시간·원문·수치·분석 내용은 전문 스킬이 몰래 바꾸지 않는다. 역할/라우팅이 달라지는 제안은 새 DirectionDecision으로 되돌려야 한다. Python 인터페이스에서는 `submit_decision`이 기존 하위 결과/계획/승인을 무효화한다. CLI의 `advance`는 현재 단계만 받으므로 판단 수정은 해당 인터페이스로 새 체크포인트를 만든다.

각 전문 결과는 `advance --session PREVIOUS.json --packet RESULT.json --out NEXT.json`으로 제출한다. 선택되지 않은 스킬을 제출하거나 이전 요청 해시를 쓰면 거부된다. 스킬 수만큼 반복하고 `plan`까지 진행한다.

## 4. 계획·사용자 승인·최종 출력

`next_action=plan`이면 packet 없이 advance한다.

```bash
PYTHONPATH=caption-direction/assets python3 -m caption_design.session_cli advance --session RUN/last-specialist.json --out RUN/plan-ready.json
```

`plan-ready.direction.json`과 승인 대기 상태가 생성된다. 전문 스킬의 경고도 최종 plan.findings와 check 결과에 합쳐져 계획 해시에 포함된다. 문구·시간·연출·불확실성과 정확한 해시를 사용자에게 제시한다. **현재 사용자의 실제 승인 후에만** 승인 발언/범위를 기록한 새 파일을 만든다. 예제나 과거 승인, 자동 테스트 fixture 승인을 실제 영상에 재사용하지 않는다.

```bash
PYTHONPATH=caption-direction/assets python3 -m caption_design.session_cli approve --session RUN/plan-ready.json --accepted-plan-hash HASH --approval-reference RUN/human-approval.md --out RUN/approved.json
PYTHONPATH=caption-direction/assets python3 -m caption_design.session_cli render --session RUN/approved.json --out RUN/export --checkpoint RUN/rendered.json
```

렌더 명령은 실제 승인 바인딩을 먼저 검사한 다음 새 출력 디렉터리를 예약한다. full-size preview의 영상과 원본의 오디오를 최종 `captioned.mp4`에 복사한다. 원본에 음성이 없으면 없는 것으로 기록한다. 출력에 오디오를 만들거나 권한 없이 인코딩/대체하지 않는다. copy 불가 코덱은 명확한 실패다.

검증: strict decode, 실제 치수/FPS/프레임 수, 실제 폰트, 소스/출력 파일 해시, audio packet payload hash. `export-receipt.json`, `preview-result.json`, 실제 최종 명령을 보관한다. copy/해시 일치는 음질·청취·싱크 승인과 다르다.

## 5. QA와 재개

QA 스킬을 읽고 `QualityFeedback`을 제출한다. `issues`는 layout/contrast/timing/source/content이며 구체적인 이유가 필요하다. 모든 제출은 qa_history에 당시 plan_hash·수정 전 round·전체 feedback으로 보존되며, 재개 행동의 previous_qa에서 이유와 이전 상태를 확인한다. 이것은 이전 계획의 이력이지 새 계획의 QA PASS가 아니다. 횟수 초과로 막힌 경우도 마지막 미해결 사유가 남는다. 제어기는 가장 이른 담당 전문 결과와 그 이후를 무효화한다. 원본 결함/문구 불확실성은 사용자 또는 분석 갱신이 필요하다. 자동 복원/ASR/TTS로 대체하지 않는다.

기술 검사가 통과하고 수정 문제가 없으면 실제 수행한 `report`와 `visual_samples`만 채운다. 실행 안 한 playback/listening/platform/rights는 NOT_RUN이다. `complete`는 이 상태들을 덮어쓰지 않는다. 최대 두 번의 수정 제안 뒤 남는 문제는 blocked다. 수정된 계획의 이전 승인은 폐기된다.

모든 checkpoint는 새 파일로 쓰며 기존 파일은 덮어쓰지 않는다. 재개할 때 source/image/문서/승인/렌더 receipt와 계획 바인딩을 다시 검사한다. 코드/폰트/소스가 변했다면 이전 승인을 고쳐 쓰지 말고 새 계획을 만든다.

## 경계

지원 입력은 영상 스트림이 정확히 하나인 소스다. 다중 영상 스트림(첨부 이미지 스트림 포함)은 분석과 렌더 전 검증에서 `single_video_stream_required`로 명확히 거부한다. 다른 기본 스트림을 몰래 선택하거나 임의 전처리하지 않는다.

이 모듈은 정직한 에이전트 작업의 순서·데이터 무결성을 검사하는 제어기이며, 임의 JSON을 조작하는 악성 호출자에게 인간 관찰이나 승인 진위를 증명하는 보안 시스템은 아니다. 실제 도구 실행/이미지 확인/사용자 승인 기록을 함께 남긴다. 기존 `caption_design.cli`는 저수준 엔진이고 자막 제작 기본 경로는 이 세션 제어기다. 기존 legacy paginator/analyze/render는 별도 호환 경로다.
