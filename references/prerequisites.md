# 필수 소프트웨어 및 실행 전 온보딩 게이트 (Prerequisites)

`video-skills`를 실행하면 **본 작업(기획·대본·제작·편집)을 시작하기 전에 반드시 먼저 필수 소프트웨어 설치 여부를 점검하고 사용자에게 확인**한다.

## 0. 실행 전 강제 온보딩 게이트 (Startup Hard Gate)

1. **선점검·선질문:** `video-skills` 진입 시 가장 먼저 아래 명령으로 읽기 전용 점검을 실행한다(무단 설치 금지).
   ```bash
   python3 scripts/preflight.py --mode onboarding --json
   # 사용자 안내용 체크리스트 출력
   python3 scripts/preflight.py --mode onboarding --onboarding
   ```
2. **공식 사이트 안내 및 설치 대기:** 누락된 필수 소프트웨어가 하나라도 있으면(`ready_to_run: false`), **누락 항목·역할·공식 다운로드 사이트·설치 명령어를 제시해 설치 여부를 먼저 질문**한다.
3. **완전 설치 후 작동:** 모든 필수 슬롯이 충족되어 `preflight.py`가 `ready_to_run: true`(exit `0`)를 반환하기 전에는 본 제작 작업을 시작하지 않는다.
4. **기능 중복 자동 스킵 원칙:** 같은 기능 슬롯에 해당하는 소프트웨어가 **하나라도 이미 설치되어 있으면 나머지 중복 툴 설치는 자동 스킵**한다(굳이 여러 개를 설치하지 않는다). 단, 사용자가 명시적으로 공식 권장 툴(**ArtCraft 3종: FilmCraft · EffectCraft · SoundCraft**, 또는 고사양 3D용 **Blender**)로 설치·전환을 원하면 설치를 안내한다.
5. **하드웨어 사양 기반 3D 프리비즈 자동 선택 원칙:**
   - **고사양(RAM ≥ 16GB + 전용/통합 GPU VRAM ≥ 4GB, 또는 RAM ≥ 24GB & 8코어 이상):** **Blender**를 기본 권장한다.
   - **저사양(RAM < 16GB 또는 전용 GPU 없음):** 무거운 Blender를 강제하지 않고 경량 **`BoneDry (plateforge)` + `Three.js`**로 진행한다.
   - 이미 동급 3D 툴(Blender / Unreal / Maya / Houdini / Cinema 4D 등)이 설치되어 있으면 추가 3D 툴 설치를 스킵한다.

---

## 1. Tier 1 — 공통 필수 소프트웨어 (`--mode onboarding` 필수 통과)

모든 사용자가 `video-skills`를 정상 작동시키기 위해 반드시 갖춰야 하는 최소 비(非)중복 스택이다.
후반작업(편집·합성·오디오)은 `video-postproduction-skills`와 헤드리스 CLI로 직접 연동되는 오픈소스 네이티브 스위트 **[ArtCraft](https://getartcraft.com/) 3종(`FilmCraft` · `EffectCraft` · `SoundCraft`)**이 공식 표준이다.

| 슬롯 | 공식 권장 소프트웨어 | 용도 | 공식 다운로드 사이트 / 설치 명령 | 중복 자동 스킵 기준 |
|---|---|---|---|---|
| **런타임** | **Python 3.12+** *(최소 3.10+)* | 전체 오케스트레이터·게이트·컴파일러 실행 | https://www.python.org/downloads/ | — |
| **Python 필수 패키지** | **`pyyaml`, `pillow`, `pydantic`, `typer`, `numpy`** | YAML 레시피·이미지 QA·스키마 검증·CLI·수치 연산 | `pip install pyyaml pillow pydantic typer numpy` | — |
| **영상·오디오 엔진** | **FFmpeg & FFprobe** (`libx264`, `libass`, `freetype`) | 자동 컷편집·트랜지션·ASS 자막 번인·색보정·`-14 LUFS` 마스터링 | https://ffmpeg.org/download.html | — |
| **한글 폰트** | **NanumSquare Neo** 또는 **Noto Sans CJK KR** | 자막·배너 한글 깨짐(□) 방지 | [Noto Sans KR](https://fonts.google.com/noto/specimen/Noto+Sans+KR) / [NanumSquare Neo](https://campaign.naver.com/nanumsquare_neo/) | 시스템에 한글 폰트 1종 이상 있으면 스킵 |
| **영상 편집기 (`nle_editor`, 필수)** | **ArtCraft FilmCraft** (`filmcraft-cli`) | Premiere급 타임라인·스코프·헤드리스 CLI 자동 조립 | https://getartcraft.com/ (ArtCraft Launcher) | Kdenlive / Shotcut / Premiere Pro / Final Cut 중 1개 이상 기설치 시 스킵 *(헤드리스 자동 편집엔 FilmCraft 권장)* |
| **모션·VFX 합성기 (`vfx_compositor`, 필수)** | **ArtCraft EffectCraft** (`effectcraft-cli`) | After Effects급 네이티브 RGBA 합성·모션·자막 플레이트 | https://getartcraft.com/ (ArtCraft Launcher) | After Effects / Natron 기설치 시 스킵 *(헤드리스 자동 합성엔 EffectCraft 권장)* |
| **오디오 DAW (`audio_daw`, 필수)** | **ArtCraft SoundCraft** (`soundcraft-cli`) | 멀티트랙 세션·큐·페이더·바운스·파형 검증 자동화 | https://getartcraft.com/ (ArtCraft Launcher) | Reaper / Ardour / Audacity 기설치 시 스킵 *(헤드리스 자동 믹싱엔 SoundCraft 권장)* |

---

## 2. Tier 2 — 경로별 필수 소프트웨어 (해당 경로 사용 시에만, 기능당 1개)

| 제작 경로 (`preflight` 모드) | 공식 권장 (1개) | 용도 | 공식 사이트 / 설치 명령 | 중복 자동 스킵 기준 |
|---|---|---|---|---|
| **자막·대사 단어 정렬 (`tts`)** | **`faster-whisper`** *(원격 GPU 배치만 `whisperx`)* | 발화 단어별 밀리초 타임스탬프 추출 및 자막·립싱크 싱크 | `pip install faster-whisper` ([GitHub](https://github.com/SYSTRAN/faster-whisper)) | `faster-whisper` / `whisperx` / `openai-whisper` 중 1개 있으면 스킵 |
| **3D 프리비즈·카메라 락 (`previs_v2v`, `studio_optional`)** | **고사양: Blender** / **저사양: BoneDry + Three.js** (+ `opencv-python-headless`) | 3D 블로킹·가상 카메라·Depth/Canny 멀티패스·모캡 플레이트 | [Blender](https://www.blender.org/download/) · `bash scripts/previs_v2v/build_plateforge.sh` · `pip install opencv-python-headless` | Blender / UE5 / Maya / Houdini / Cinema 4D / BoneDry / Three.js 중 1개 이상 충족 시 스킵 *(사양 충분 시 Blender 전환 권장)* |
| **AI 생성 호스트 (`previs_v2v`)** | **gflow / dreamina-canvas / 클라우드 MCP 중 택 1+** | 영상·이미지·보이스·음악 생성 실행 (`newtake`, `wavespeed`, `openart`, `fish-audio`, `typecast`, `ace-music` 등) | [gflow-cli](https://github.com/ffroliva/gflow-cli) 또는 MCP 연결 | 클라우드 생성 호스트 1개 이상 연결 시 로컬 ComfyUI 불필요 |
| **코드 모션그래픽 (`code_motion`)** | **Node.js 18+ & Remotion** | React 코드 기반 2D 모션그래픽·인포그래픽·쇼츠 템플릿 자동 렌더 | [Node.js](https://nodejs.org/) · [Remotion](https://www.remotion.dev/docs/) | — |
| **외부 NLE 타임라인 교환 (`nle_handoff`)** | **`opentimelineio` (OTIO)** | Python → 외부 NLE 손실 없는 `.otio`/`.xml` 핸드오프 | `pip install opentimelineio` ([Docs](https://opentimelineio.readthedocs.io/)) | — |
| **룩북·콘티 PDF 출력 (`preprod_pdf`)** | **Chromium/Chrome** 또는 **WeasyPrint** | `PREPROD-DECK.html`·콘티 PDF 일괄 내보내기 | [Chromium](https://www.chromium.org/getting-involved/download-chromium/) 또는 `pip install weasyprint` | 둘 중 1개 있으면 스킵 |
| **유튜브·SNS 리믹스 수집 (`remix`)** | **`flucto` CLI** (`yt-dlp` 동봉) | 공개 영상 검색·다운로드·자막 추출 | https://github.com/DeclanJeon/flucto | `yt-dlp` 별도 설치 불필요 |
| **자동 컷 분할 (선택)** | **`scenedetect` (`PySceneDetect`)** | 기존 영상 씬 경계 자동 감지 | `pip install 'scenedetect[opencv]'` ([Site](https://www.scenedetect.com/)) | 없으면 단일 씬 폴백 |

---

## 3. Tier 3 — 선택형 로컬 GPU / 오디오 보강 (필요한 사용자만)

| 용도 | 공식 권장 (1개) | 공식 사이트 / 설치 | 비고 |
|---|---|---|---|
| **로컬 GPU AI 생성·클린업 올인원** | **ComfyUI** | https://github.com/comfyanonymous/ComfyUI | 클라우드 API/MCP 대신 로컬 GPU로 Flux·Wan·SAM2·ProPainter·RIFE·Real-ESRGAN·LatentSync를 통합 실행할 때만 설치 |
| **로컬 경량 대사 잡음 정제** | **DeepFilterNet** (`deepFilter`) | `pip install deepfilternet` | 현장 녹음·대사 노이즈 정제용 |
| **로컬 스템 분리 / 무음 폴리** | **Demucs** / **MMAudio** | [Demucs](https://github.com/facebookresearch/demucs) / [MMAudio](https://github.com/hkchengrex/MMAudio) | 클라우드 `fish-audio-sfx`·`SoundCraft`로 충분하면 불필요 |

---

## 4. 중복으로 걸러낸 소프트웨어 목록 (설치 불필요)

아래 소프트웨어는 **ArtCraft 3종(`FilmCraft` · `EffectCraft` · `SoundCraft`)** 및 `video-skills` 내장 자동화로 100% 대체되므로 새로 설치하지 않는다(단, 이미 PC에 설치되어 있으면 해당 슬롯을 충족한 것으로 보고 스킵한다).

| 걸러낸 툴 | 대체하는 `video-skills` 정본 |
|---|---|
| **DaVinci Resolve, Kdenlive, Shotcut, Premiere Pro** | **ArtCraft FilmCraft (`filmcraft-cli`)** + FFmpeg CLI |
| **After Effects, Natron** | **ArtCraft EffectCraft (`effectcraft-cli`)** |
| **Reaper, Ardour, Audacity** | **ArtCraft SoundCraft (`soundcraft-cli`)** + FFmpeg |
| **Aegisub** | `video-skills` `build_ass.py` + FFmpeg `libass` 코드 자동 자막 |
| **Unreal Engine 5, Cascadeur** | 사양 충족 시 Blender (+ 웹 Mixamo), 저사양 시 BoneDry + Three.js |
| **Krita, Storyboarder** | AI 콘티/스토리보드 + `preprod_lookbook_packager.py` + Blender Grease Pencil |
| **Topaz Video AI** | 로컬 ComfyUI(Real-ESRGAN/SeedVR2 + RIFE) 또는 클라우드 업스케일 |
| **CosyVoice, F5-TTS, Fish Speech, Kokoro (로컬 추론)** | 클라우드 TTS API/MCP (`Fish Audio`, `Typecast`, `ElevenLabs`) |
| **openai-whisper (중복 설치)** | `faster-whisper` (또는 `whisperx` 중 1개만 유지) |

---

## 5. 원커맨드 사전 점검 명령

```bash
# 1) 최초 실행 필수 온보딩 게이트 (미설치 시 exit 1 + 공식 다운로드 링크 안내)
python3 scripts/preflight.py --mode onboarding --onboarding
python3 scripts/preflight.py --mode onboarding --json

# 2) 경로별 세부 점검 (core | caption | remix | tts | post | previs_v2v | code_motion | preprod_pdf | nle_handoff | studio_optional | all)
python3 scripts/preflight.py --mode post --json
```

---

## 6. 선택 도구: 연출 측정기·코퍼스 (DES-61 D4, DES-62 E2·E9)

필수가 아니다. 없으면 해당 측정은 `unmeasured`로 남고 스위트는 그대로 통과한다(도구 의존 테스트는 skip, 부재 경로 테스트는 항상 실행).

| 도구 | 용도 | 설치·경로 | 확인 |
|---|---|---|---|
| mediapipe (Apache-2.0) + matplotlib | 표정(`observers/mediapipe_backend.py`)·손(`hands_mediapipe.py`) | `uv pip install --python /usr/bin/python3 --target ~/.local/share/direction-tools matplotlib` 후 `PYTHONPATH=~/.local/share/direction-tools` 적용 | `PYTHONPATH=~/.local/share/direction-tools python3 -c "import mediapipe; from mediapipe.tasks.python import vision"` |
| 얼굴·손 모델 파일(Apache-2.0) | 위 두 측정기 | **저장소 밖** `~/Documents/research/models/face_landmarker.task`, `hand_landmarker.task` (`MEDIAPIPE_FACE_MODEL`·`MEDIAPIPE_HAND_MODEL`) | 각 모듈의 `available()` |
| faster-whisper / whisper `small` 가중치 | 단어 끝 시각(`corpus/word_alignment.py`용 정렬) | `~/Documents/research/models/whisper` | 위 `speech_align` 확인 |
| yt-dlp (flucto 동봉) | 코퍼스 수집(`corpus/collect_youtube_shorts.py`, 다운로드는 `--approved` 필요) | `~/.local/opt/flucto-cli/bin`을 PATH에 | `yt-dlp --version` |

모델·원본 영상·정렬 결과는 모두 저장소 밖(`~/Documents/research/`)에 둔다. 저장소에는 파생 수치와 보고서만 있다.
