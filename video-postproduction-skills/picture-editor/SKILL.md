---
name: picture-editor
description: Use when approved source takes need assembly, cut-order, range or branch edit decisions.
disable-model-invocation: true
---

# 픽처 편집

## 입력
실제 승인 source/take/range, 전체 요구·대사/사건 anchor(`protected_speech_ranges`), 편집 의도(`EditBrief.beat_locked_edit`, `bgm_policy`, `cue_sheet`)/권한과 profile. [공통 실행 계약](../references/execution-contract.md)을 먼저 읽는다.

## 레퍼런스 (필독)
- [편집 크래프트·페이싱·컷 문법](references/editorial-craft-and-pacing.md) — Walter Murch 6우선순위(감정 51%), 포맷별 샷 길이 중앙값, 반-메트로놈 리듬, 점프컷 은폐 순환, 매치컷·쿨레쇼프·심리스 루프.
- [스플릿 편집(J/L컷)·데드에어·스피드 램프·B-roll/PiP](references/split-edits-dead-air-and-broll.md) — 핸들 기반 J/L컷, `youtube`/`tight`/`podcast` 무음 축소표, 필러/재시도 가드, 스피드 램프 소스 시간 적분, `overlay_pip` 멀티트랙 레이아웃.
- [레퍼런스 타임라인 페이싱 목표](references/reference-timeline-pacing.md) — `flucto analyze` 산출물의 리듬 통계만 목표 범위로 소비(복제 금지, 대사 보호 우선).
- [전환 문법](references/transition-grammar.md) — 동기·정보·연속 3질문, 기능→전환 매핑(`assemble_sequence` 연산), 매치컷 6유형, 휘핑 사용 규칙(E0~E1, 구조 가이드).

## 절차
1. 시스템·동일 프로그램/필수 dependency를 먼저 점검해 적합한 설치를 재사용한다. 새 설정·폰트·프로그램은 정확한 계획을 실제 사용자에게 질문하고 명시 동의 후 설치한다. 동의 전 download/installer를 실행하지 않는다.
2. 총괄 정본의 현재 핀/검수/stream/timebase와 원본 구간을 수령한다. 분야 변경안은 총괄 commit으로만 반영한다. anchor가 없으면 채택 구간 전체를 보호하고 certified exterior handle은 0으로 둔다.
3. **데드에어·불안정 제안 및 승인 트림 적용:** 필요 시 `postproduction.py finish`의 `op="suggest_trims"`(`black`/`frozen`/`scene_cut`/`ai_edge_instability`) 및 `op="detect_silences"`(`pause_style`: `youtube`|`tight`|`podcast`, `protected_ranges` 침범 차단)를 실행한다. 둘 다 제안 전용(`adopted=false`)이며 자동 삭제 권한이 아니다. 승인된 컷 구간 리플 제거는 `op="apply_trims"`(`protected_ranges` 침범 시 하드 차단), `previs_v2v` 사후 줌 보정은 `op="camera_zoom_fix"`(`P7` 전담, 오디오 보존, DES-85), Tier M 스틸 모션 클립 생성은 `op="hybrid_still_clip"`을 사용한다.
3-1. **페이싱 레퍼런스가 있으면** 트림·배열 전에 [레퍼런스 타임라인](references/reference-timeline-pacing.md) §2의 통계만 `flucto analyze`로 뽑아 목표 범위로 적고, 최종 편집본을 같은 방식으로 측정해 차이를 반환한다(미측정은 unverified, 대사 보호 구간이 우선).
3-2. **하드컷이 아닌 전환이나 매치컷을 넣으려면** 먼저 [전환 문법](references/transition-grammar.md) §1–§2로 기능을 정하고, 전환마다 `기능·동기` 1줄을 반환한다. 답이 없으면 하드컷으로 둔다.
4. `EditProposal`의 순서/trim/overlap/branch를 승인 범위와 전체 요구 분모로 검사한다.
   - **`protected_speech_ranges` 트림 가드:** `native` 유음 클립을 `Trim`/`SourceRange`로 재단할 때 대사(`Dnnn`) 발화 구간 중간이 잘리지 않도록 보호 구간 침범을 차단하고, 강조 대사 직전 들숨은 보존한다.
   - **스피드 램프·리타임·스마트 리프레임 선행:** 구간별 배속 변화는 `op="speed_ramp"`(소스 시간은 속도 곡선 적분으로 산정, `ramp_curve="bezier"` 및 `ramp_optical_flow=true` 지원, DES-86), 고정 배속은 `op="retime_clip"`, 16:9→9:16 피사체 추적 세로 리프레임은 `op="smart_reframe"`을 사용하며 **항상 자막·오버레이 배치 전에** 끝낸다. 모든 `.mov` 중간본은 10-bit `ProRes 422 HQ`(`yuv422p10le`) + `pcm_s24le`로 세대 손실을 방지한다.
   - **J/L컷 & 시퀀스 조립:** 대화 장면은 핸들(`b_handle_in_frames >= audio_lead_frames`)이 있는 경우에만 `crossfade_join`으로 스플릿 편집하고, 빈 틈은 디지털 무음이 아니라 `room_tone_fill`로 연결한다. 다중 클립 조립은 `assemble_sequence`(하드컷 `0ms` 누적 동기 + 전환 xfade 동기)를 사용한다.
   - **B-roll·PiP·화면분할:** A-roll 음성을 주 트랙으로 유지하고 `op="overlay_pip"`(`cutaway` | `pip_br/tr/bl/tl` | `split_v` | `split_h`)로 배치한다.
   - **비트 리듬 주도 편집(`beat_locked_edit = True`):** 쇼츠/뮤직비디오형 비트 동기 몽타주는 `EditBrief.beat_locked_edit = True`가 명시된 경우에만 포스트 초입에서 `MUS` 사전 선정·비트 마커 확정 후 비트에 맞춰 컷 편집하고 이후 `CueSheet.timeline_digest`를 고정한다. 비트 마커는 `MPR` 요청 BPM이 아니라 확정 음악 파일의 실측값이다([DES-51](../../video-preproduction-skills/docs/design/51-music-video-beat-sync-contract.md)): `python3 scripts/beat_sync_check.py --music <MUS 확정 파일> --cuts <컷 시각 JSON> [--bpm/--offset-s 사람 확인값] --json`을 fine cut 이후·picture lock 전에 실행하고, 실패(on-grid 비율·연속 이탈·추정 신뢰도 미달)면 lock을 진행하지 않는다.
   - 지원되지 않는 VFR/혼합 FPS는 `conform_clip`으로 정규화하거나 명시된 verified route를 요청한다.
5. FilmCraft의 실제 item/clip IDs와 source→master ticks를 투영하고 saved native readback/export/full decode를 대조한다. field 지원을 추측하거나 다른 도구를 native 편집 성공으로 바꾸지 않는다.
6. P7 타임라인 변경 시 **`CueSheet.timeline_digest`** 가 달라져 기존 `CueSheet`·덕킹 엔벨로프가 자동 `stale`이 되므로 음향·QA 재확인을 함께 요청한다. 변경된 구간·접합·공개 순서·가시성에 필요한 전구간 QA를 반환한다. historical succeeded는 현재 마스터 채택이 아니다.
   - 비언어·무성 구간을 재단할 때는 쿨레쇼프 병치(상황→절제된 반응→결과), 움직임 시작 프레임 컷, 컷 전환 간 아이 트레이스(Eye-trace) 연속성, 침묵 홀드가 훼손되지 않도록 트림 경계를 잡는다.

## 반환
현재 branch/edit map·원본/목표 구간, 승인 대조, 실제 native IDs/파일·decode 증거, 누락·가림·의미 변경 위험과 QA 요청.
