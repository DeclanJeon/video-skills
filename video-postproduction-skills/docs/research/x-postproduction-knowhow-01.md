# 후반작업(포스트프로덕션) 공백 점검 + X 오픈소스 노하우 조사

- 조사일: 2026-12-01
- 대상: `video-postproduction-skills` (스킬 12종 + `postproduction/` 파이썬 패키지 68 테스트)
- 수집: X 검색 14개 질의, 게시물 240여 건(`raw/*.jsonl`), GitHub API로 저장소 메타 검증(별 수·최근 푸시일)
- 조사 도구: `flucto search`(YouTube/Reddit) + 로그인 세션 CDP 기반 X 수집. **flucto의 X 검색은 실패**했다(익명 세션이 로그인 온보딩으로 리다이렉트, Google/DuckDuckGo 인덱스 차단). X는 로그인 브라우저로 수집하고, 링크 신뢰도는 GitHub API로 교차 검증했다.

---

## 1. 지금 잘 되어 있는 것 (건드리지 말 것)

| 영역 | 근거 |
|---|---|
| 게이트·승인·납품 계약(PG-E~PG6) | `docs/design/04-gates-and-delivery.md` |
| 음량 **측정** (EBU R128 + true peak) | `postproduction/loudness.py` (`ebur128=peak=true`) |
| 색 **태그 검증** (primaries/transfer/matrix/range) | `postproduction/color.py` (70줄) |
| 자막 연출 라이브러리 58종(프레임·스타일·모션) | `caption-direction/` |
| 편집 결정 보호(대사 구간 트림 가드, 비트 락) | `postproduction/picture-editor/SKILL.md` |
| 조건부 결함·재검 무효화 규율 | `postproduction/revisions.py`, `invalidation_models.py` |

이 패키지는 **"품질을 계약으로 강제하는 레이어"** 로 완성도가 높다. 부족한 것은 **실제 크래프트 실행(픽셀·샘플을 바꾸는 단계)** 이다.

---

## 2. 부족한 것 (2026-12-02 재확인 — 초판 정정)

> **정정 사유:** 초판 작성 시점(12-01 07:50) 이후 같은 브랜치에서 P1~P3 작업이 머지 전 상태로 추가됐다(`2b07295` + 워킹트리). 아래는 실제 코드를 다시 조회한 결과다. 초판의 P1 1~5와 P2 #7은 **이미 구현됨**으로 철회한다.

### 이미 닫힌 것 (초판에서 "없음"으로 적었으나 구현 확인)
| 항목 | 구현 위치 | 확인 |
|---|---|---|
| LUT 적용·샷매칭·색 QA | `postproduction/color_ops.py`, `finish_ops.apply_lut`, `color_qa` | `.cube` 생성 + ΔE before/after 게이트 |
| 음량 2패스·다이얼로그 체인·리미터 | `finish_ops.normalize_loudness`, `clean_dialogue` | 192 kHz 트루피크 프록시, 길이 보존 |
| 프레임 보간 | `finish_ops.interpolate_fps` (`minterpolate`) | 있음 |
| 납품 프리셋 표 | `docs/design/07-delivery-profiles.md`, `finish_ops.DeliveryProfile/encode_delivery` | 키프레임·비트레이트 검증 포함 |
| 자막 사이드카·CPS lint·burn-in | `postproduction/subtitles.py`, `caption_master.py` | SRT/VTT, 최소 길이·2줄·CPS |
| 품질 임계(VMAF/SSIM/PSNR) | `finish_ops.verify_quality` | 미측정을 pass로 처리하지 않음 |
| 편집 교환 | `finish_ops` OTIO export | 테스트 존재 |

### 실제로 남은 공백 (코드 조회 결과)
| 우선 | 공백 | 근거 |
|---|---|---|
| P1 | **HDR 파이프라인 없음** — HLG/PQ·톤맵·DV 메타데이터 | `tonemap|hlg|pq|hdr10` py 0건 |
| P1 | **썸네일·챕터 생성 없음** | `thumbnail|chapter` py 0건 |
| P2 | **프록시 생성·컷 교체 워크플로 없음** | 실제 구현 0건(문서 내 'proxy' 언급뿐) |
| P2 | **프레임 단위 리뷰·주석 왕복 없음** | 없음 |
| P3 | **비트레이트 자동 탐색 없음** — 임계 검증만 | `verify_quality`는 판정만, 목표 VMAF→CRF 역산 루프 없음 |
| P3 | **무음 자동 컷 없음** (`silencedetect` 0건) | 우리 파이프라인 필요도 낮음 |
| P3 | **업스케일 경로 없음** (Real-ESRGAN 미연결) | 저해상도 AI 컷에 유효 |

## 3. X에서 찾은 오픈소스 노하우 (검증된 링크)

별 수·최근 푸시는 2026-12-01 GitHub API 조회값.

### 3.1 에이전트용 로컬 편집 스택
| 이름 | 링크 | 규모 | 요지 |
|---|---|---|---|
| ffmpeg-skill | https://github.com/kajisho5/ffmpeg-skill | ★13,011, 2026-11-30 | 코딩 에이전트에 42개 FFmpeg 도구를 쥐여주는 로컬 편집 스킬. 컷·자막·무음 제거·세로 변환·음량. 결과물을 스스로 검사. (X: @sird_tech, @doodi_dev, @LifeMa221082) |
| auto-editor | https://github.com/wyattblue/auto-editor | ★6,238, 2026-11-30 | 무음/모션 기반 자동 컷. "지루한 절반"을 자동화. |
| OpenTimelineIO | https://github.com/AcademySoftwareFoundation/OpenTimelineIO | ★2,128 | 편집 타임라인 교환 표준. 에디토리얼 파이프라인 연결. |
| vmaf-rs | https://github.com/shiguredo/vmaf-rs | ★2 | libvmaf Rust 바인딩. 비트레이트 탐색 자동화. (X: @voluntas) |
| ffmpeg-quality-metrics | https://github.com/slhck/ffmpeg-quality-metrics | ★566, 2026-11-29 | SSIM/PSNR/VMAF/VIF 일괄 계산. (X: @slhck) |

### 3.2 미디어 처리 부품
| 이름 | 링크 | 규모 | 요지 |
|---|---|---|---|
| FFmpeg | https://github.com/FFmpeg/FFmpeg | ★68,546 | 9.1 "Gauss": AAC 개선, Vulkan 인코딩, **NVIDIA optical flow 프레임 보간**. (X: @FFmpeg) |
| faster-whisper | https://github.com/SYSTRAN/faster-whisper | ★27,131 | 자막 타이밍 생성. FFmpeg 8은 자막을 즉석 생성. |
| Real-ESRGAN | https://github.com/xinntao/Real-ESRGAN | ★37,798 | 이미지/영상 업스케일. |
| Remotion | https://github.com/remotion-dev/remotion | — | React 코드로 모션그래픽 렌더(현재 caption-direction Remotion 핸드오프와 일치). |
| Chatterbox | https://github.com/resemble-ai/chatterbox | ★28,274 | 로컬 TTS(임시 내레이션). |

### 3.3 실무 스택 정리 스레드 (참고용 원문)
- @DeepDive_KR — "Claude를 나만의 Capcut으로" 15개 저장소 목록(FFmpeg·three.js·Pillow·Blender·Playwright·faster-whisper·yt-dlp·Remotion·Chatterbox·Real-ESRGAN·OpenCV·Hahmlet·blender-mcp·edge-tts·Seed-VC): https://x.com/DeepDive_KR/status/2124802757714645069
- @TheBurrowHQ — REPO-MAT 21개 목록(자막·배경 제거·박자·내보내기): https://x.com/TheBurrowHQ/status/2124737875707375909
- @Tec_Samba — "After Effects 대체 22개 GitHub 도구": https://x.com/Tec_Samba/status/2120133626990129638
- @0xnoonez — 컷·자막·사운드·색·모션·마스크 17개: https://x.com/0xnoonez/status/2127037502724747644

### 3.4 수치로 확인된 기준
- 음량: YouTube/Spotify 정규화 기준 **-14 LUFS integrated, true peak ≤ -1 dB** (Spotify는 -14 LUFS·TP -2 dB 권고). X: @meterplugs, @gyokimae.
- 인코딩 품질 판정은 PSNR이 아니라 VMAF(Netflix) — HDR은 HDR-VMAF. X: @UHD4k, @slhck.

---

## 4. 바로 넣을 수 있는 구체안 (ffmpeg 기준)

```bash
# 1) LUT 적용(색보정 실행) — lut3d는 .cube/.3dl 직접 지원
ffmpeg -i in.mov -vf "lut3d=file=look.cube:interp=tetrahedral" -c:v prores_ks -profile:v 3 out.mov

# 2) 음량 2패스 정규화(측정 → 적용)  -14 LUFS, TP -1.5
ffmpeg -i mix.wav -af loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json -f null -
ffmpeg -i mix.wav -af loudnorm=I=-14:TP=-1.5:LRA=11:measured_I=..:measured_TP=..:measured_LRA=..:measured_thresh=..:offset=.. out.wav

# 3) 노이즈/험 제거(가벼운 순서)
ffmpeg -i dx.wav -af "highpass=f=80,afftdn=nf=-25,adeclip" dx_clean.wav

# 4) 프레임 보간(24→30) — FFmpeg 9.1은 NVIDIA optical flow 경로 제공
ffmpeg -i in.mp4 -vf "minterpolate=fps=30:mi_mode=mci:mc_mode=aobmc:vsbmc=1" -c:v libx264 -crf 16 out.mp4

# 5) 인코딩 품질 검증(VMAF)
ffmpeg-quality-metrics out.mp4 --reference master.mov --metrics vmaf ssim psnr

# 6) 플랫폼 납품(9:16, faststart)
ffmpeg -i master.mov -vf "scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:-1:-1" \
  -c:v libx264 -profile:v high -crf 18 -preset slow -pix_fmt yuv420p -movflags +faststart \
  -c:a aac -b:a 192k -ar 48000 out_916.mp4
```

---

## 5. 제안하는 다음 작업 (정정 반영)

0. **정리 먼저**: 미커밋 변경 커밋 + 테스트(변경 영역 76 passed) + 이 리포트 갱신.
1. `upscale()` 1개 경로: Real-ESRGAN(또는 ffmpeg `scale`+`unsharp` 최소판) — 저해상도 AI 컷 전용, 옵션 실행.
2. `search_bitrate(target_vmaf)` — `verify_quality` 위에 CRF 탐색 루프(2~3회) 추가.
3. HDR은 **수요가 생길 때만**: HLG/PQ 태그 검증 → 톤맵은 검증된 레시피가 있을 때.
4. 썸네일·챕터는 **롱폼 발행**을 시작할 때.
5. ffmpeg-skill(★13,011)은 참조 구현으로만 읽고, 42개 중 우리게 없는 것(무음 컷 등)만 선별.

## 6. 한계
- X 검색은 로그인 세션 기반이라 최근 1~2주 게시물 편중. 오래된 표준 문서는 포함되지 않음.
- 별 수는 인기도 지표일 뿐 품질 근거가 아니다. 인용한 저장소는 링크·설명만 확인했고 코드 리뷰는 하지 않았다.
- LUFS 수치는 플랫폼 문서 기준이며, 본문 인용은 X 게시물 기준이다(원 문서 직접 확인은 별도 필요).
