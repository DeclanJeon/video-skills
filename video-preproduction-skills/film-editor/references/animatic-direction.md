<!-- Provenance: contents-production-skills@fcb657e animatic-direction/SKILL.md (blob 9309e90a748f57c98921630a565c43ae2511a22b) + animatic-direction/references/timing-and-review.md (blob f27878c9fa7c30f366dffd1877ae5dcf379b172f) -->
# 애니매틱 연출 및 시간 배치

**무엇을 읽고 기다리고 확인할 시간인지부터 정하고, 그 시간을 컷 안과 컷 사이에 배치한다.** 이 문서는 `film-editor`가 요청된 애니매틱 시간화·로컬 프리뷰 조립·재생 검수 계획을 세울 때 쓰는 선택 절차이며, 새로운 영상 생성 모델을 호출하지 않는다.

## 1. 입력 이어받기

- 승인된 `SCR`·`CNT`·`CTY`·`STB` 버전과 `Snn`/`Snn-Cnn`/`Snn-Cnn-Pn` ID, 보존해야 할 공개 순서·행동·결과, 요청 산출물을 먼저 적는다. 확정된 브리프(`BRF`)는 재인터뷰하지 않는다.
- `runtime_s`가 고정인지 유연인지, `fps`(예: `24`, `25`, `24000/1001`)·전환·크레딧 포함 여부를 확정 또는 `미정/제안`으로 구분한다.
- `no_dialogue`, `no_audio`, 화면 글자·자막 금지는 독립 제약이다. 허용 범위 안의 내레이션(`NAR` `Dnnn`)·노래·비언어 발성·`AMB`/`SFX`/`MUS`만 사용한다.

## 2. 단위 구분 (패널 ≠ 컷 ≠ 시간)

- **Key panel (`Snn-Cnn-Pn`)**: 한 시점 상태의 증거(`start`, `action_peak`, `end`, `hold`). 패널 수로 컷 수나 동일 길이를 기계적으로 나누지 않는다.
- **Cut (`Snn-Cnn`)**: 편집상 한 화면 연속 구간. `CNT`와 `EDL`/`index.csv`(`t_start`, `t_end`)에서 hard cut 경계가 빈틈·겹침 없이 맞는지 확인한다.
- **Phase (`.bn` 하위 구간)**: 컷 내부의 접근·접촉·전환 같은 상태 변화. 실제 상태가 변하면 한 장의 `hold` 패널로 동작 전체를 대신하지 않는다.
- **Hold**: 읽기·기대·유보·반응·정착을 유지하는 구간. 단순 정지 패널의 속도선·여백을 실제 초수의 근거로 삼지 않는다.

## 3. 시간 기준과 단위 변환

| 기준 | 정본 위치 | 계산·제약 |
|---|---|---|
| **Final 초** | `EDL` / `04_board/index.csv` (`t_start`, `t_end`) | 전체 시퀀스 절대 초. hard cut 인접 경계가 일치해야 하며 전환 중첩은 `runtime_s` 안에 반영한다. |
| **Cut-local 초** | `CNT` 컷 블록 (`Snn-Cnn.bn`) | 해당 컷 시작을 `0`으로 한 초. 1배속·무전환 시 `final_t = t_start + local_t`. |
| **Display frames** | `sequence_contract.py` (`FrameSpan`) | 0-based `[in, out)` (`end` 미포함). 유리수 `FPS`를 보존하며 `24`, `25`, `24000/1001`을 혼동하지 않는다. FPS 미정이면 초 단위 제안만 유지하고 프레임을 발명하지 않는다. |
| **Source 범위** | `asset_registry` (`TAK-nn-tk`, 승인 스틸 등) | `source_in_frame`/`source_out_frame`과 `playback_rate`는 실제 등록 파일·timebase에 속한다. 소스 미제공 시 `UNKNOWN`; VFR이나 다른 FPS를 암묵 변환해 원시간을 주장하지 않는다. |

## 4. 목적별 시간 배치와 충돌 해결

1. 먼저 **관객이 알아차릴 정보 → 행동/접촉 → 반응·선택 → 남는 상태(settle/hold)** 중 필요한 국면에 시간을 준다.
2. 짧은 충격, 긴 고요, 복수 정점, 의도적 균등 템포 모두 가능하다. 각 구간 길이는 수행할 기능으로 설명하며, 임의의 최소/최대 컷 길이나 필수 에너지 곡선을 강제하지 않는다. 기존 승인 보드의 구도를 우선 쓰고 임의 카메라 해법을 발명하지 않는다.
3. **고정 `runtime_s` 충돌:** ID별 필수 인과·공개·반응과 초과량을 먼저 드러낸다. 중복 준비/장식부터 줄여 선후와 잔류 상태를 보존한 채 국소 재배분한다. 해결되지 않으면 초과 위치와 축소/연장 승인을 감독에게 요청한다(전체 비례 압축이나 배속 변경으로 필수 사건을 숨기지 않는다).
4. **유연 `runtime_s`:** 읽힘 우선안과 간결안을 구체적 hold/cut 차이로 비교한다.
5. **짧은 액션 비트(선택 참고):** 충돌이 있는 비트에서는 `예비 동작 → 급가속 → 충돌·정지(hit stop) → 반동/충격 프레임 → 후속·여운`을 hold 길이 대비·컷 위치·삽입 패널로 배치할 수 있으나, 보편 측정치나 합격 공식으로 강제하지 않는다. 속도 램프·블러 등은 실행자 지원이 확인된 경우에만 계획한다.

## 5. 로컬 프리뷰 조립 (생성 모델 없음)

승인된 스틸·보드 또는 채택 테이크를 로컬 영상으로 조립해 타이밍을 확인해야 할 때는 [실행 안전 계약](../../docs/design/13-execution-safety-contract.md)과 아래 순서를 따른다.

1. 승인된 `EDL`/`edit_plan` 아티팩트(`execution_scope.shot_ids`, `operations: ["edit", "export"]`)와 등록·해시 검증된 소스(`asset_registry`)를 `sequence-execution/1` 투영에 핀한다.
2. 사전 검증:
   ```bash
   python3 scripts/validate_sequence.py <project.json> <projection.json> --phase edit
   ```
3. 로컬 프리뷰 조립(`ffmpeg`/`ffprobe` 필요, 미설치 시 자동 설치 금지 — **레거시 v1 호환 전용**, DES-85 이후 정식 P7 편집·출력은 `video-postproduction-skills/scripts/postproduction.py run-pipeline` 사용):
   ```bash
   python3 scripts/render_sequence.py <project.json> <projection.json> --output 08_post/animatic-v01
   ```
4. 출력 정책:
   - 기존 출력 폴더 덮어쓰기를 거부하고 새 버전 디렉터리만 만든다.
   - V1 어댑터(`sequence_media.py`)는 같은 CFR/FPS·해상도·1배속 소스의 hard cut 및 명시적 오디오 레이어(`include_source_audio` / `audio_tracks`)만 지원한다. VFR·상이 FPS/해상도·배속·디졸브·자막(`burned_in`/`sidecar`/자막 행)은 암묵 변환/누락하지 않고 사전 차단(`SequenceError`) 후 승인된 conform 또는 자막 지원 편집기로 인계한다.
   - 생성된 프리뷰 매니페스트의 `quality`는 항상 `"unverified"`이며, 실제 재생·청취 검수를 대체하지 않는다.

## 6. 검수 범위 구분

- **계획 검사:** 컷·하위 구간 합계, cut-in/out 연결, CTY 상태 연속성, 필수 hold 확인(`validate_sequence.py` 통과는 구조 근거이지 창작 PASS가 아님).
- **그림 검사:** 실제 `SHT-nn`/`REF-*` 이미지를 열어(`opened_image`) 설명을 가린 채 공개 순서·접촉·남는 상태 가독성을 확인. 이미지가 없으면 `UNVERIFIED`.
- **시간 재생·청취:** 실제 재생 가능한 파일과 승인이 있을 때만 버전·FPS·재생 속도·검사 구간·오디오 모드를 기록해 정속 재생(`continuous_playback`)과 청취(`listening`)를 수행한다. 실제 재생이 없으면 리듬은 `UNVERIFIED`이며, 스틸이나 문서만으로 재생 PASS를 주장하지 않는다.
