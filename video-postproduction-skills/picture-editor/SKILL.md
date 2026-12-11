---
name: picture-editor
description: Use when approved source takes need assembly, cut-order, range or branch edit decisions.
disable-model-invocation: true
---

# 픽처 편집

## 입력
실제 승인 source/take/range, 전체 요구·대사/사건 anchor(`protected_speech_ranges`), 편집 의도(`EditBrief.beat_locked_edit`, `bgm_policy`, `cue_sheet`)/권한과 profile. [공통 실행 계약](../references/execution-contract.md)을 먼저 읽는다.

## 절차
1. 시스템·동일 프로그램/필수 dependency를 먼저 점검해 적합한 설치를 재사용한다. 새 설정·폰트·프로그램이 필요하면 정확한 계획을 실제 사용자에게 질문하고 명시 동의 후 설치한다. 동의 전 download/installer를 실행하지 않는다.
2. 총괄 정본의 현재 핀/검수/stream/timebase와 원본 구간을 수령한다. 분야 변경안은 총괄 commit으로만 반영한다. anchor가 없으면 채택 구간 전체를 보호하고 certified exterior handle은 0으로 둔다.
3. `EditProposal`의 순서/trim/overlap/branch를 승인 범위와 전체 요구 분모로 검사한다.
   - **`protected_speech_ranges` 트림 가드:** `native` 유음 클립을 `Trim`/`SourceRange`로 재단할 때 대사(`Dnnn`) 발화 구간 중간이 잘리지 않도록 보호 구간 침범을 차단한다.
   - **비트 리듬 주도 편집(`beat_locked_edit = True`):** 쇼츠/뮤직비디오형 비트 동기 몽타주는 `EditBrief.beat_locked_edit = True`가 명시된 경우에만 포스트 초입에서 `MUS` 사전 선정·비트 마커 확정 후 비트에 맞춰 컷 편집하고 이후 `CueSheet.timeline_digest`를 고정한다. 비트 마커는 `MPR` 요청 BPM이 아니라 확정 음악 파일의 실측값이다([DES-51](../../video-preproduction-skills/docs/design/51-music-video-beat-sync-contract.md)): `python3 scripts/beat_sync_check.py --music <MUS 확정 파일> --cuts <컷 시각 JSON> [--bpm/--offset-s 사람 확인값] --json`을 fine cut 이후·picture lock 전에 실행하고, 실패(on-grid 비율·연속 이탈·추정 신뢰도 미달)면 lock을 진행하지 않는다.
   - 지원되지 않는 retime/VFR/conform은 명시된 verified route를 요청한다.
4. FilmCraft의 실제 item/clip IDs와 source→master ticks를 투영하고 saved native readback/export/full decode를 대조한다. field 지원을 추측하거나 다른 도구를 native 편집 성공으로 바꾸지 않는다.
5. P7 타임라인 변경 시 **`CueSheet.timeline_digest`** 가 달라져 기존 `CueSheet`·덕킹 엔벨로프가 자동 `stale`이 되므로 음향·QA 재확인을 함께 요청한다. 변경된 구간·접합·공개 순서·가시성에 필요한 전구간 QA를 반환한다. historical succeeded는 현재 마스터 채택이 아니다.
   - 비언어·무성 구간을 재단할 때는 쿨레쇼프 병치(상황→절제된 반응→결과), 움직임 시작 프레임 컷, 컷 전환 간 아이 트레이스(Eye-trace) 연속성, 침묵 홀드가 훼손되지 않도록 트림 경계를 잡는다.

## 반환
현재 branch/edit map·원본/목표 구간, 승인 대조, 실제 native IDs/파일·decode 증거, 누락·가림·의미 변경 위험과 QA 요청.
