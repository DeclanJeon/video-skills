# 스플릿 편집(J/L컷)·데드에어 정리·스피드 램프·B-roll/PiP

> 출처 표기: `vidmoat/skills`(`CC-BY-4.0`) 및 `social-media-skills/video-editing-skill`(`MIT`)의 검증된 실무 수치를 로컬 `finish_ops.py` / `edit_ops.py` 계약에 맞춰 정리했다([리서치 통합 02](../../docs/research/open-source-editing-synthesis-02.md)).

## 1. J-Cut / L-Cut (스플릿 편집) 엔지니어링

화자 전환과 장면 전환을 같은 프레임에서 자르면 대화 장면이 탁구처럼 딱딱하게 느껴진다. 대화 장면의 약 `2/3`는 스플릿 편집으로 풀 수 있다(`[craft-convention]`).

- **J-Cut (오디오 선행, `audio_lead_frames > 0`):** 다음 클립의 소리·대사가 화면보다 먼저(`0.3~0.8s`, `DES-31` 상한) 들어온다. 기대감 형성·장소 예고·질문 응답 연결에 쓴다.
  - **필수 핸들 조건:** `crossfade_join(..., audio_lead_frames=lead, b_handle_in_frames=handle)`에서 **`handle >= lead`** 여야 들어오는 클립의 립싱크가 틀어지지 않는다.
  - 핸들이 없으면 억지로 연결 클립의 `mediaStart`를 밀어 가짜 J컷을 만들지 않는다(화면과 소리가 같이 밀려 브리지가 생기지 않는다).
- **L-Cut (오디오 잔류, `audio_lead_frames < 0`):** 직전 클립의 대사·잔향이 다음 반응 컷/B-roll 위로 계속 흐른다.
- **무음 드롭 금지:** 오디오 선행/지연으로 생긴 빈 틈이 디지털 무음(`-inf dBFS`)으로 떨어지지 않도록 같은 공간의 룸톤을 `room_tone_fill`로 덮는다.

## 2. 데드에어·호흡·필러·재시도 정리 (`detect_silences`)

무음 탐지는 **증거(제안)**이지 자동 삭제 권한이 아니다. `postproduction.py finish`의 `op="detect_silences"`는 항상 `adopted=false` 제안 보고서(`SilenceReport`)를 반환하며, `protected_speech_ranges` 내부는 절대 자르지 않는다.

### 스타일별 멈춤 축소 표 `[craft-convention]`

| 항목 | `youtube` (기본) | `tight` (쇼츠/고밀도) | `podcast` (대화·호흡) |
|---|---:|---:|---:|
| 축소 대상 최소 멈춤(`min_pause_s`) | `0.50s` | `0.30s` | `0.80s` |
| 문장 중간 유지 호흡(`keep_beat_s`) | `0.30s` | `0.22s` | `0.40s` |
| 문장 끝 유지 호흡 | `0.45s` | `0.25s` | `0.60s` |
| 카드·반전·감정 응답 전 여백 | `0.90s` | `0.50s` | `1.00s` |
| 자를 가치가 있는 최소 절감(`min_cut_s`) | `0.40s` | `0.25s` | `0.60s` |
| 펀치인 권장 배율 | `1.10x` | `1.15x` | `off` |
| 관행 목표 음량 | `-14 LUFS` | `-14 LUFS` | `-16 LUFS` |

- **호흡 보존:** 강조 대사 직전의 들숨은 필러가 아니므로 남긴다. 모든 쉼표를 기계적으로 밀어 버리면 자동편집기 티가 난다.
- **필러 가드:** `um`, `uh`, `음`, `어` 등은 **양쪽 중 최소 한쪽에 무음 틈이 있을 때만** 제거한다. 양옆 단어에 붙은 필러를 자르면 인접 자음이 손상된다. 의미 있는 담화 표지(`like`, `so`, `basically`, `그니까`, `사실`)는 기본 삭제 대상이 아니다.
- **말더듬(`stutter`) & 재시도(`retake`):** `0.25s` 미만 간격의 동일 단어 반복(`"we we"`)이나 `"다시 말할게요"` / `"take two"`류 마커가 나오면 **마지막 완성 테이크를 보존**한다. 의도적 강조 반복(`"really really"`, `"진짜 진짜"`)은 유지한다.
- **단어 중간 컷 절대 금지:** 자막/전사의 단어 경계는 클립 기준이고 타임라인 편집은 타임라인 기준이므로 반드시 좌표를 환산해 단어 사이 틈에서만 자른다.

## 3. 스피드 램프 & 소스 시간 적분 (`speed_ramp`)

일정 배속 변경은 `retime_clip`, 구간별 속도 곡선은 `edit_ops.speed_ramp`를 사용한다.

- **소스 시간 적분 법칙:** 속도 곡선이 소비하는 원본 미디어 길이는 현재 배속×시간이 아니라 **속도 곡선 아래 면적(적분 $\int v(t)\,dt$)** 이다. 예: `4s` 동안 `1x → 3x` 선형 램프는 평균 `2x`이므로 `12s`가 아니라 **`8s`의 원본**을 소비한다.
- **전형적 슬로모 히트:** 타격·클라이맥스 직전 `0.3s`에 `100% → 35%`로 감속 → 핵심 순간 홀드 → `100%` 복귀. 감정 장면이라고 무조건 슬로모를 걸지 않는다.
- **구조적 순서:** 속도 변경·프리즈·리버스는 **자막·오버레이 배치 전에** 끝내고 새 타임라인 시각을 다시 읽는다.
- **오디오 피치 보호:** `speed_ramp`는 `25%~400%` 범위에서 `atempo` 체인으로 피치를 보존하고 세그먼트별 4ms 디클릭 페이드 및 프레임 정확한 샘플 수로 A/V 누적 드리프트를 방지한다.

## 4. 멀티트랙 B-roll·컷어웨이·PiP·화면분할 (`overlay_pip`)

두 개 이상의 영상 소스를 한 화면에 둘 때는 **오디오 위계**가 최우선이다.

| 레이아웃 (`pip_layout`) | 용도 | 기본 배치 / 주의 |
|---|---|---|
| `cutaway` | A-roll 대사 유지 + 전체 화면 B-roll 증거 삽입 | `main_src` 오디오 연속 유지, `overlay_src` 화면만 `[start_s, end_s]` 구간에 덮음 |
| `pip_br` / `pip_tr` / `pip_bl` / `pip_tl` | 리액션·페이스캠·증거 인셋 | `scale_ratio` 기본 `0.28`, `margin_px=36`, 자막·플랫폼 UI 안전영역·얼굴 회피 |
| `split_v` | `9:16` 세로 상하 2분할 | `main_src` 상단 / `overlay_src` 하단 (`W × H//2` cover-fit, 얼굴 크롭 확인 필수) |
| `split_h` | `16:9` 가로 좌우 2분할 | `main_src` 좌측 / `overlay_src` 우측 (`W//2 × H` cover-fit) |

- **트랙 순서 주의:** 오디오 위계상 해설자/리액터 음성이 항상 위(`main_src`)이며, 원본 B-roll/리액션 소스 오디오는 덕킹 또는 음소거한다.
- **얼굴 가림 검증:** 배치 후 반드시 `contact_sheet`로 모든 패널에서 얼굴·눈·자막이 마스크나 PiP에 잘리지 않는지 육안 점검한다.

## 5. `postproduction.py finish` 실행 예시

```json
{
  "op": "detect_silences",
  "source": "07_takes/clean.mp4",
  "output": "08_post/work/silences.json",
  "fps": 30,
  "pause_style": "youtube",
  "noise_db": -38.0
}
```
```json
{
  "op": "speed_ramp",
  "source": "07_takes/action.mp4",
  "output": "08_post/work/action_ramped.mp4",
  "fps": 30,
  "ramp_segments": [[0.0, 1.5, 100], [1.5, 2.5, 50], [2.5, 4.0, 200]]
}
```
```json
{
  "op": "overlay_pip",
  "source": "08_post/work/aroll.mp4",
  "second": "07_takes/broll.mp4",
  "output": "08_post/work/with_cutaway.mp4",
  "pip_layout": "cutaway",
  "start_s": 2.0,
  "end_s": 5.0
}
```
