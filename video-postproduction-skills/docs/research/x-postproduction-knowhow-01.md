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

## 2. 부족한 것 (우선순위)

### P1 — 실제 실행이 없는 크래프트 (측정만 있고 적용이 없음)

1. **색보정 실행**: `.cube` LUT 적용, CDL, ACES/Rec.2020 변환, 샷 매칭, 스코프(웨이브폼/벡터스코프) 없음.
   - 근거: `color.py`는 태그 대조만. `lut`/`cdl`/`vectorscope` 코드 0건.
2. **음향 복구·마무리**: 노이즈/리버브 제거, 험, 디에서, 트루피크 리미터, BGM 사이드체인 덕킹, M&E(stem) 내보내기 없음.
   - 근거: `denoise`/`de-esser`/`sidechain` 코드 0건. `ebur128`는 측정 전용, `loudnorm`은 데모 스크립트 1곳.
3. **프레임 보간·업스케일·안정화**: 24→30/60 보간, 리타임, 디플리커, 업스케일 없음.
   - 근거: `rife`/`minterpolate` 0건, `esrgan`은 문서 언급 2건뿐.
4. **플랫폼 납품 프리셋**: YouTube/Reels/Shorts/TikTok별 해상도·비트레이트·코덱(H.264/HEVC/AV1)·키프레임·faststart 표가 없음("profile이 정한다"로 위임).
5. **품질 검증 루프(VMAF/SSIM/PSNR)**: 인코딩 후 품질 수치 비교·비트레이트 탐색 없음. `vmaf` 0건.

### P2 — 파이프라인 연결

6. **NLE 교환·라운드트립**: OTIO/AAF/FCPXML 내보내기·재수입 검증 없음(문서 언급만).
7. **자막 사이드카·다국어 변형**: SRT/VTT 내보내기, 번역본 변형 렌더(현재는 burn-in 중심).
8. **썸네일·커버·챕터**: 커버 추출 규격(플랫폼별 안전영역 포함), 챕터 마커 생성 없음.
9. **HDR 파이프라인**: HDR10/HLG/PQ, 톤매핑, DV 메타데이터 없음(`hdr10`/`rec.2020` 0건).

### P3 — 운영

10. **배치·변형 렌더**: 16:9·9:16·1:1, clean/burn 조합을 1개 잡으로 렌더하는 큐 없음.
11. **GPU 인코딩·프록시**: NVENC/QSV/VideoToolbox 선택, 프록시 생성/컷 교체 워크플로 없음.
12. **검토 링크·주석**: 프레임 단위 리뷰·코멘트 왕복 도구 없음.

---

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

## 5. 제안하는 다음 작업 (우선순위)

1. `postproduction/finish_ops.py` 신설: `apply_lut`, `normalize_loudness(2-pass)`, `clean_dialogue`, `interpolate_fps`, `encode_delivery(profile)` — 각각 입력/출력 해시·측정값을 남겨 PG3/PG5 증거로 쓰게 한다.
2. `docs/design/07-delivery-profiles.md`: 플랫폼별 표(해상도·fps·코덱·CRF·비트레이트 상한·키프레임·faststart·자막 정책). "profile이 정한다"를 실제 표로 고정.
3. QA에 VMAF/SSIM 임계값 추가: `quality_checks.py`에 인코딩 회차별 점수와 기준 미달 시 fail.
4. OTIO 내보내기/재수입 1개 경로만 먼저: master → `.otio` → 재수입 검증.
5. ffmpeg-skill(★13k)을 **참조 구현**으로 읽고 도구 42개 중 우리 파이프라인에 없는 것만 흡수(전면 도입 아님, 계약 충돌 방지).

## 6. 한계
- X 검색은 로그인 세션 기반이라 최근 1~2주 게시물 편중. 오래된 표준 문서는 포함되지 않음.
- 별 수는 인기도 지표일 뿐 품질 근거가 아니다. 인용한 저장소는 링크·설명만 확인했고 코드 리뷰는 하지 않았다.
- LUFS 수치는 플랫폼 문서 기준이며, 본문 인용은 X 게시물 기준이다(원 문서 직접 확인은 별도 필요).
