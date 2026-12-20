---
name: generation-operator
description: "Use when preparing or reconciling an authorized AI video generation attempt, reference binding, or downloaded take."
disable-model-invocation: true
---
# generation-operator

## 입력
총괄의 clip/attempt, 입력 핀·참조 역할, 현재 capability/authority와 prepared packet. [운영 계약](../docs/operations.md)을 먼저 읽는다.

## 절차
1. 로컬 원본/채택구간·native ID/role/ready·선택 목록을 대조한다. `audio_path`(`native`/`separate`/`hybrid` + `hybrid_strategy`)와 `character_voice_refs`(`voice_sample`/`speech_video`)를 확인하고, 미지원 영상/음향 참조를 이미지/텍스트로 임의 대체하거나 무단 정지화면+오디오 MP4 래핑을 하지 않는다.
2. 클립별 승인된 길이·출력 크기/화면비·요청 음향(`requested_audio`: `separate` 또는 `cut_audio_path in ("separate","silent")` 시 `capability.audio=False` 허용)·`Capability`(`voice_reference`, `speech_video_reference`, `dialogue_languages`, `mode_reference_caps`)·scope/configuration grant를 capability와 따로 확인한다. Flow 슬롯(`len(bindings) > mode_cap`) 충돌 시 **① 시각 정체성(`CHR`/`WRD`/`LOC`) 우선 → ② 주화자 1인 `speech_video_reference` → ③ 초과분 `cut_level` `separate` fallback** 우선순위를 따른다(`ContractError("voice_ref", ...)`, `ContractError("slot_cap", ...)`). prepare 후 총괄이 reserve를 영속 기록했는지 확인한다. 현재 설정/전송 권한/실제 Unlimited 버튼 또는 승인된 비용을 제출 직전 재확인한다. BGM/OST(`MUS`)는 비디오 프롬프트에 넣지 않고 프로덕션 Wave 2(`scripts/production_audio_assets.py`·`scripts/music_route.py`, `ace-music` 1순위, `AP-MUS` 승인 필수)에서 별도 생성한다.
3. 실제 공급자 도구로 제출할 때는 확인된 현재 계약만 사용한다. 이 패키지는 공급자 호출 기능이 없으므로 설치된 지원 실행자를 사용하고 실제 tool/arguments·응답을 남긴다. 최종 payload를 바꾸면 다시 검사한다. **프로덕션 기본 해상도·모드 규칙:** 제출 시 가능하면 무조건 **`draft` 모드**를 선택하고, `draft` 모드가 없으면 **`480p` 해상도**로 생성한다(둘 다 미지원인 모델만 최저 지원 해상도로 폴백하며 사유를 기록; 명시적 사용자 오버라이드 사유 없이 720p/1080p로 직접 생성하지 않으며 최종 1080p 업스케일은 포스트프로덕션에 맡긴다). 그림 자체가 틀리면 프롬프트 수정 전 키프레임/참조 이미지 교체를 총괄에 요청한다. **필터 폴백 패널 이탈 금지**: 안전 필터 거절(`PUBLIC_ERROR_*` 등) 시 원래 스토리보드 패널을 빼고 `REF-LOC`만으로 조용히 대체 제출하지 않고 P5 패널 수정으로 되돌린다. **공급자 보이스 경고 무시 금지**: `character_voice_set_without_reply` 등 보이스 미결속 경고가 반환되면 즉시 `BLOCKED`로 보고하고 진행하지 않는다.
4. 반환된 작업 ID를 즉시 총괄에게 전달하고 observe/record_observation으로 먼저 원장에 보존한다. 로컬 입력이 망가졌어도 원격 사실 저장을 기다리지 않는다. 진단 오류 뒤에는 status로 이미 저장된 job ID를 확인하며 재제출하지 않는다. timeout이면 unknown으로 보고한다. 이력 첫 페이지 부재를 미접수라고 간주하지 않고 대조를 계속한다. 재제출·유료 대안·계정 변경은 별도 권한 필요.
5. 해당 job 결과 원본을 다운로드하고 probe(`MediaProbe.audio_sample_rate`, `audio_channels` 포함)로 실제 길이/프레임/FPS/크기/음향·디코드를 확인한다. 참조 썸네일을 출력으로 오인하지 않는다.

## 납품·완료
정확한 receipt·take 후보·해시·기술 probe와 남은 불확실성을 반환한다. 원격 성공/다운로드는 예술적 채택이 아니다. 개별 부서는 원장을 직접 갱신하지 않는다. 공용 루트 도구: 공급자 문서 동기화 `scripts/provider_doc_sync.py`, 패러다임 라우터 `scripts/paradigm_router.py`, 캔버스 그래프 변환기 `scripts/canvas_graph.py`(`node_canvas` 호스트의 `execution_waves`·`node:<id>` 바인딩 및 `flf2v` 첫/끝 프레임 제출 검증), 모델 프롬프트 어댑터 `scripts/model_prompt_adapter.py`, 크레딧 집행 기록 `scripts/credit_spend.py`.
