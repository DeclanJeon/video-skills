# 필수 소프트웨어 및 사전 점검 (Prerequisites)

이 스킬(`video-skills`)을 다른 환경이나 사용자가 처음 실행할 때는 **본 작업을 시작하기 전에 먼저 필수 소프트웨어가 설치되어 있는지 점검**한다.

## 사전 점검 및 설치 권유 원칙

1. 작업에 필요한 도구가 PATH/Python 환경에 실제로 존재하는지 아래 확인 명령어로 먼저 점검한다.
2. **하나라도 누락되어 있으면 임의로 무단 설치하거나 조용히 생략하지 말고**, 누락된 소프트웨어 이름·역할·공식 링크·설치 명령어를 사용자에게 안내하며 **설치를 권유**한다.
3. 사용자가 설치에 동의하거나 직접 설치를 완료한 뒤 작업을 재개한다.

## 1. 공통 필수 소프트웨어 (모든 영상 제작·편집 경로)

| 소프트웨어 | 용도 | 확인 명령어 | 공식 링크 / 설치 |
|---|---|---|---|
| **Python 3.10+** | 스킬 스크립트, `compose_kit.py`, `validate_pages` 실행 | `python3 --version` | https://www.python.org/downloads/ |
| **FFmpeg & FFprobe** | 영상 컷팅·크롭·`zoompan`, ASS 자막 번인, BGM `sidechaincompress` 덕킹, `-14 LUFS` 노멀라이즈, QA 프레임 추출 (`libx264`, `libass`, `freetype` 필요) | `ffmpeg -version && ffprobe -version` | https://ffmpeg.org/download.html |
| **Pillow (`PIL`)** | 썸네일·QA 콘택트 시트 이미지 생성 | `python3 -c "import PIL; print(PIL.__version__)"` | `pip install pillow` / https://python-pillow.org/ |
| **한글 폰트 (`NanumSquare Neo` / `Noto Sans CJK KR`)** | 자막·상단 배너 렌더링 시 한글 깨짐(□) 방지 | `fc-list :lang=ko family \| head -n 10` | [NanumSquare Neo](https://campaign.naver.com/nanumsquare_neo/) / [Noto Sans KR](https://fonts.google.com/noto/specimen/Noto+Sans+KR) |

## 2. 경로별 필수 소프트웨어

| 소프트웨어 | 적용 경로 | 용도 | 확인 명령어 | 공식 링크 / 설치 |
|---|---|---|---|---|
| **Flucto CLI** | 유튜브·SNS 짜집기 쇼츠/롱폼 소재 수집 | 공개 영상 검색, MP4 다운로드, 자막(`.srt`/`.md`) 추출 | `flucto --version` | https://github.com/DeclanJeon/flucto |
| **OpenAI Whisper (`openai-whisper`)** | TTS 나레이션·발화 오디오 기반 쇼츠/롱폼 | 발화 단어별 0.01초 단위 타임스탬프 추출 (`word_timestamps=True`) 및 자막·SFX 1:1 싱크 | `python3 -c "import whisper; print(whisper.__file__)"` | `pip install -U openai-whisper` / https://github.com/openai/whisper |
| **Blender 5.x** | 컷 단위 `previs_v2v`(DES-35) | 회색 모델 3D 플레이트 헤드리스 렌더 | `blender --version` | https://www.blender.org/download/ |
| **gflow CLI** | `previs_v2v`, 이미지 폴백(선택) | Google Flow V2V(`gflow video edit`) 및 codex-imagen 한도 소진 시 Nano Banana 최신 폴백(`gflow image gen`, 버전은 `scripts/resolve_flow_image_model.py`가 라이브 카탈로그에서 판정). 업로드 동의는 사용자가 gflow 프로필 Chrome에서 수락. 프로필은 한 번에 한 프로세스만 쓸 수 있다(`profile-locked`면 다른 gflow 작업 종료 후 재시도) | `gflow --version` | https://github.com/ffroliva/gflow-cli |
| **OpenCV (`cv2`)** | `previs_v2v` | 카메라 일치 자동 보조 측정 | `python3 -c "import cv2; print(cv2.__version__)"` | `pip install opencv-python-headless` |

## 3. 선택 연동 리소스 (나레이션 · 오픈소스 음향)

- **Typecast** (한국어 쇼츠·다큐 TTS 나레이션 생성): https://typecast.ai/
- **wyzowl-sfx-kit** (CC0 오픈소스 효과음 팩): https://github.com/wyzowl/sfx-kit
- **SoundSafari CC0-1.0-Music** (CC0 오픈소스 BGM 모음): https://github.com/SoundSafari/CC0-1.0-Music

## 4. 원커맨드 사전 점검 스니펫

에이전트는 새 환경에서 작업을 시작할 때 먼저 [preflight.py](../scripts/preflight.py)로 누락 여부와 `ffmpeg` GPL 인코더(`libx264`) 경로를 한 번에 점검한다(`core` | `remix` | `tts` | `post` | `all`):

```bash
python3 scripts/preflight.py --mode core --json
```

(수동 셸 확인이 필요한 경우 아래 스니펫 사용:)

```bash
for cmd in python3 ffmpeg ffprobe flucto; do
  command -v "$cmd" >/dev/null 2>&1 && echo "[OK] $cmd" || echo "[MISSING] $cmd"
done
python3 -c "import PIL; print('[OK] Pillow', PIL.__version__)" 2>/dev/null || echo "[MISSING] Pillow (pip install pillow)"
python3 -c "import whisper; print('[OK] openai-whisper')" 2>/dev/null || echo "[MISSING] openai-whisper (pip install -U openai-whisper)"
fc-list :lang=ko family 2>/dev/null | head -n 1 | grep -q . && echo "[OK] Korean font" || echo "[MISSING] Korean font (NanumSquare Neo / Noto Sans KR)"
```
