# 후반 QA 4계층 검증 체크리스트 (기술·자동 프로브·시각·청취)

> 출처 표기: `iamaanahmad/agents-video-editing-skills`(`MIT`, `video-qa`), `kajisho5/ffmpeg-skill`(`MIT`, `look.py`/`gotchas.md`), 및 본 저장소의 `PG-E`/`PG0–PG6`·`DES-68`·`DES-76`/`DES-77` 계약을 통합했다([리서치 통합 02](../../docs/research/open-source-editing-synthesis-02.md)).

**핵심 원칙:** 자동 계측 통과(`PASS`)는 **시청·청취 판정(`PG4`/`PG6`)을 대체하지 않는다.** 미측정·미청취·정지 이미지만 확인한 항목은 항상 `unverified`로 기록한다.

## 1계층: 컨테이너 · 스트림 · 코덱 · 비무음 기술 검증

| 항목 | 합격 기준 | 확인 명령 / 게이트 |
|---|---|---|
| 파일 열림 & 길이 | 컨테이너 정상 오픈, 계획 길이 대비 `<= 1.0s` 오차 | `ffprobe` / `PG5` |
| 해상도 & 화면비 | 납품 프로파일과 정확히 일치(짝수 픽셀, `SAR 1:1`) | `encode_delivery` 증거 |
| 프레임 레이트 | 목표 CFR 고정(VFR 금지) | `ffprobe` `is_vfr == 0` |
| 픽셀·코덱·색 태그 | 웹/SNS: `yuv420p` + `H.264` + `AAC 48kHz` + `bt709,bt709,bt709` | `color-probe` |
| 스트리밍 최적화 | MP4 `moov`가 `mdat` 앞(`+faststart`) | `has_faststart` |
| Closed GOP | `youtube_1080p` / `shorts_vertical`: `max_keyframe_interval <= 0.5s + 1/fps` | `verify_keyframes` |
| **비무음 게이트 (`DES-76`)** | 오디오 스트림 존재 + 실질 무음(`<= -55 dBFS`) 금지 (`NSV01`–`NSV04`) | `scripts/non_silent_video_gate.py check-video` |

## 2계층: 자동 결함 탐지 & 프로젝트 특화 프로브

| 검사 | 잡는 문제 | 명령 / 연산 |
|---|---|---|
| 블랙 / 프리즈 / 하드컷 | AI 페이드아웃, 멈춘 테이크, 의도치 않은 내부 컷 | `postproduction.py finish` `op="suggest_trims"` |
| 무음 드롭아웃 | `0.3s` 이상 `-45 dB` 이하 우발적 공백 | `ffmpeg -af silencedetect=noise=-45dB:d=0.3 -f null -` |
| 라우드니스 & 트루피크 | 통합 LUFS 오차(`> ±1.0 LU`), TP 초과(`> target + 0.1 dB`) | `ebur128=peak=true` / `normalize_loudness` |
| 색 일치 & 클리핑 | 인접 컷 `ΔE76 > 8.0`, 과노출/암부 뭉개짐 | `op="color_qa"` (`color_ops.py`) |
| 이음새 음색 / 드론 | 컷 간 스펙트럼 튐, 지속 60Hz/드론, `out_of_range_s` | `video-production-skills/scripts/audio_seam_check.py` |
| 필수 큐 커버리지 | 설계한 `AMB`/`SFX`/`VOC` 큐 누락 (`CC1/CC2/CC4/CC6`) | `video-production-skills/scripts/audio_cue_coverage.py` |
| 스템 균형 / 덕킹 | `DX` 대비 `MX` headroom `< 6 LU`, 원시 사인파 OST | `scripts/loudness_balance_check.py` · `check_voice_consistency.py` |
| 압축 품질 | SSIM/PSNR/VMAF 임계 미달 | `op="measure_quality"` |
| 광과민 점멸 후보 | 빠른 번쩍임/적색 섬광 위험 (`DES-74`, 경고 모드) | `scripts/flash_safety_check.py --video` |

## 3계층: 콘택트 시트 시각 QA (`op="contact_sheet"`)

모든 화면 변경(업스케일·그레이딩·PiP·오버레이·자막) 이후에는 **실제 픽셀 타일 시트**를 생성해 확인한다.

```json
{
  "op": "contact_sheet",
  "source": "08_post/final/master.mp4",
  "output": "08_post/qa/sheet_9x16.png",
  "cols": 3,
  "rows": 2,
  "tile_width": 480,
  "safe_zone": "shorts_9x16"
}
```

- 점검 항목: UI 안전영역 침범 여부(`shorts_9x16` 상단 12.5%·우측 18%·하단 20%), 얼굴/눈/핵심 행동 가림, 오탈자·고유명사·숫자·URL 정확성, 이모지 `☒` 깨짐, 자막 외곽선 선명도(선 업스케일 여부), 인접 타일 색·노출 점프.
- **비전 기능 없는 환경:** 픽셀을 직접 보지 못했음을 보고서에 명시하고 `unverified`로 남긴다.

## 4계층: 시청·청취·권리 최종 판정 (`PG4` / `PG6`)

1. **무음 재생 1회 (비언어·서사):** 소리·자막을 끄고 공간·행동·지위 변화·시선 흐름이 읽히는지 확인.
2. **소리 단독 청취 (`sound_only`, `DES-68`):** 화면을 보지 않고 `DX` 명료도·`AMB` 연속성·`MX` 드롭아웃·이음새 튐·감정 초점을 `post/qa/listening-report-v1.json`에 기록.
3. **A/V 동기 확인:** 소리 앞섬 **`+45ms` 초과 금지**, 지연 **`-125ms` 이내** 유지.
4. **권리·크레딧·출처 (`PG6`):** `CueSheet` `timeline_digest` 일치, Content ID 상태(`unknown`/`blocked` 차단), `AttributionRecord`(`caption_style`, `audio_music`, `audio_stem`) 완비 확인.
5. **흔한 결함 즉시 처방 표:**

| 증상 | 처방 |
|---|---|
| 홀수 해상도 인코딩 실패 | `scale=trunc(iw/2)*2:trunc(ih/2)*2` 또는 `conform_clip` |
| 브라우저 스트리밍 불가 | `-movflags +faststart -pix_fmt yuv420p` |
| 자막이 뭉개지거나 화면 밖으로 밀림 | `upscale`/`conform` **이후**에 `caption_master` 실행 |
| VFR 오디오 드리프트 | `conform_clip`으로 CFR 강제 후 재조립 |
| 클리핑 / 음압 불균형 | `dialogue_chain` → `duck_music` → 2패스 `normalize_loudness` |
| 색이 어둡고 탁해짐 (빨강 변색) | RGB→YUV `BT.709` 명시 변환 적용 |


## 스코프 판독·페이싱 목표 확인 (2026-12-24 추가)
- 룩 브리프가 있는 프로젝트는 `color_scopes`를 [판독 순서](../../color-finisher/references/look-brief-and-scope-reading.md#2-스코프-판독-기준)(Waveform→Parade→Vectorscope)로 읽고, 판독한 컷 목록을 보고에 적는다. 한 컷만 확인하고 전체 PASS로 세지 않는다.
- `reference_timeline`이 있으면 최종본을 같은 방식으로 측정해 [목표 범위](../../picture-editor/references/reference-timeline-pacing.md)와의 차이를 표로 반환한다. 미측정은 unverified.
