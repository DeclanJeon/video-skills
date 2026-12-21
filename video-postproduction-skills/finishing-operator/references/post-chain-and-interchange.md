# 후반 작업 표준 체인·소스별 처리·NLE 교환·플랫폼 내보내기

> 출처 표기: `kajisho5/ffmpeg-skill`(`MIT`, `workflow.md`/`devices.md`), `iamaanahmad/agents-video-editing-skills`(`MIT`, `platform-export`), `AcademySoftwareFoundation/OpenTimelineIO`(`Apache-2.0`)를 로컬 `PROFILES` 및 `DES-76`/`DES-77` 계약에 맞췄다([리서치 통합 02](../../docs/research/open-source-editing-synthesis-02.md)).

## 1. 표준 10단계 후반 실행 순서 (순서 변경 시 재검증)

```text
1. Probe & Source Conform  (color-probe, VFR→CFR, HDR→SDR tonemap_hdr, odd size→even, 48kHz stereo)
2. Structural Edit         (suggest_trims, detect_silences, trim, speed_ramp, J/L crossfade_join)
3. Picture Lock            (assemble_sequence → timeline_digest 잠금)
4. Color Balance & Match   (per-shot 보정 → shot_match → color_balance / apply_lut → color_qa)
5. Clean 1080p Upscale     (draft/480p/720p 클린 원본 → upscale 1080p; 자막·그래픽 이전 필수!)
6. Overlays / PiP / Motion (overlay_pip cutaway/PiP/split, alpha ProRes 4444 합성, BT.709 명시)
7. Captions                (caption_master / caption-direction ASS/PNG; 업스케일·컷 이후!)
8. Audio Mix & Mastering   (dialogue_chain → room_tone_fill → duck_music → verify_stem_sum → 2-pass normalize_loudness)
9. Final Encode            (ProRes 422 HQ 마스터 또는 PROFILES 배달 인코딩, .part 원자적 기록, +faststart)
10. QA & Local Delivery    (contact_sheet, audio_seam_check, audio_cue_coverage, NSV01-04, PG5/PG6, attribution)
```

- **무손실 복사 vs 재인코딩 원칙:** 순수 remux·키프레임 정렬 컷·오디오만 교체할 때는 `-c copy`를 우선한다. 다만 **키프레임 스냅(`>0.5s`) 오차, VFR 소스, 정밀 프레임 컷, 필터/자막 합성**은 반드시 재인코딩한다.
- **중간본 원칙:** 자막·그레이딩을 여러 번 거친 마스터는 H.264 세대 손실을 피하기 위해 **ProRes 422 HQ(`.mov`, `yuv422p10le`, `pcm_s24le`)** 중간본에서 배달 포맷으로 **1회만** 인코딩한다.

## 2. 실무 소스/디바이스별 함정 매트릭스

| 소스 유형 | 흔한 함정 | 표준 대응 |
|---|---|---|
| **AI 생성 테이크 (`480p`/`draft`)** | 저해상도, 앞/뒤 모핑 불안정, 이기종 `32k/44.1kHz` 오디오, 클립별 룸톤 단절 | `suggest_trims` → `conform_clip` → `upscale`(1080p) → `shot_match`/`deflicker` → `audio_seam_check.py` |
| **iPhone HDR (`.mov`)** | HLG(`arib-std-b67`), BT.2020, VFR, 회전 메타데이터 | 컷 먼저 자른 뒤 `tonemap_hdr` (`hable`/`mobius`) + CFR 변환 |
| **Android 화면녹화** | 홀수 해상도(`1298×1080` 등), 극심한 VFR(`18~120fps`) | `conform_clip`으로 짝수 해상도 + CFR `30/60fps` 강제 |
| **OBS (`.mkv`)** | 다중 오디오 트랙, 드롭 프레임 VFR | `encode_delivery`의 `audio_track` / `mix_audio` 명시 선언 |
| **Zoom / Teams 장시간 녹화** | 저비트레이트, 장시간 VFR | 프리뷰는 `--fast`/프록시, 전체 파일 톤맵·보간 금지(컷 이후 처리) |
| **카메라 Log (S-Log/V-Log/D-Log)** | SDR 태그를 달아 회색 평면으로 보임 | `color-probe` + `contact_sheet` 확인 후 기술 LUT 선적용 |
| **PNG / 로고 / 투명 그래픽** | FFmpeg 기본 RGB→YUV가 BT.601로 변환됨 | BT.709 명시 + 알파 유지 시 `prores_ks 4444 (yuva444p10le)` |

## 3. 정본 `PROFILES` vs 확장 플랫폼 레시피 `[guidance]`

코드의 정본 `postproduction/finish_ops.py::PROFILES`는 아래 5종으로 고정되어 있다([07-delivery-profiles.md](../../docs/design/07-delivery-profiles.md)):
`youtube_1080p` · `shorts_vertical` · `reels_vertical` · `tiktok_vertical` · `master_prores`.

추가 파생본이 필요할 때 참고하는 **`[guidance]` (플랫폼 정책 보증 아님 — 업로드 시점 공식 문서 재확인 필수)** 레시피:

| 대상 | 화면비 / 해상도 | 권장 인코딩 메모 | 비고 |
|---|---|---|---|
| **Instagram Feed (`4:5`)** | `1080×1350` | `libx264`, CRF `18–20`, `yuv420p`, AAC `192k 48kHz`, `+faststart` | 세로 피드 점유율 최적화 |
| **X / Twitter** | `16:9` / `1:1` (최대 `1280×720`) | CRF `22–24`, `profile main`, AAC `128k` | 용량·업로드 속도 우선 |
| **LinkedIn** | `16:9` / `1:1` / `4:5` (`1920×1080`) | CRF `20–22`, AAC `192k 48kHz`, 자막 필수 | 무음 자동재생 비중 높음 |
| **웹 임베드 (MP4 + WebM)** | `1280×720` | MP4 `libx264 CRF 26` + WebM `libvpx-vp9 -crf 32 -b:v 0` / `libopus 96k` | 브라우저 스트리밍 폴백 |
| **방송 납품 (EBU R128)** | 수령 사양 | ProRes 422 HQ `.mov`, PCM 24-bit `48kHz`, **`-23 LUFS` / `-1.0 dBTP`** | `verified-spec` 기준 |

- **원칙:** 고품질 마스터 1본을 먼저 렌더한 뒤 각 플랫폼 파생본을 추출한다(플랫폼마다 프로젝트를 재렌더링하지 않는다).

## 4. NLE 교환 (`OpenTimelineIO`) & 자막 사이드카

- **`export_otio`:** `CutList` JSON → `.otio` 생성 후 재임포트해 원본과 정확히 일치(`roundtrip_equal=1.0`)할 때만 통과한다.
- **범위 고지:** 현재 `export_otio`는 단일 비디오 트랙 소스 범위만 내보낸다(이펙트·오디오·마커 제외). DaVinci Resolve / Premiere / Kdenlive 등 외부 NLE로 넘길 때 이 한계를 인계 노트에 명시한다.
- **자막 납품 분리:** Burn-in 마스터 · 클린 마스터(무자막) · 사이드카(`.srt`/`.vtt`)를 서로 덮어쓰지 않고 별도 파일로 보관한다.
