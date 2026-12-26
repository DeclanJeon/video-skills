# 🎬 Video Skills 사용자 가이드 (User Guide)

**아이디어 한 줄에서 기획·대본·보이스·AI 영상 생성·후반 편집·최종 마스터까지**  
처음 쓰는 분도 **5분 안에 구조를 이해하고 바로 영상을 뽑을 수 있도록** 정리한 실전 가이드입니다.

---

## 1. 시작 전에 꼭 알아야 할 핵심 2가지

1. **자동화를 하려면 "프로바이더 구독(또는 API)" + "MCP/CLI 연결"이 필요합니다.**
   - `video-skills`는 영상 제작 **오케스트레이터(감독 + 총괄 + 편집실)**입니다.
   - 실제 AI 이미지·영상·음악·음성을 생성하려면 사용자가 보유한 AI 서비스의 **구독 계정 또는 API 키**, 그리고 에이전트가 그 서비스를 호출할 수 있는 **MCP 서버 또는 CLI 도구**가 연결되어 있어야 합니다.
   - 후반 편집·합성·믹싱·자막은 **무료 오픈소스 ArtCraft 3종(`FilmCraft` · `EffectCraft` · `SoundCraft`) + FFmpeg**로 로컬에서 비용 없이 자동 처리됩니다.
2. **가지고 있는 구독이 딱 하나(예: Google Gemini만)여도 100% 작동합니다!**
   - 모든 프로바이더를 다 구독할 필요가 전혀 없습니다. 내가 가진 구독에 맞춰 `video-skills`가 자동으로 파이프라인을 조정합니다.

---

## 2. 내 구독 상황에 맞는 추천 세팅 (딱 1분 만에 고르기)

### ✅ 플랜 A — "Google Gemini 구독만 있어요" (가장 가성비 좋은 올인원)
Google Gemini / Google Flow 구독 1개만 있어도 **이미지 + 영상 + 음악 + (보이스)**까지 전부 만들 수 있습니다.

| 작업 단계 | 사용 도구 | 설명 |
|---|---|---|
| **이미지 생성** | **`gemflow`** (Gemini 에이전트 / Flow) | 캐릭터 시트·레퍼런스·키프레임 자동 생성 |
| **영상 생성** | **`gemflow`** (Google Flow) | Veo 기반 시네마틱 영상 클립 자동 생성 |
| **음악(BGM/OST)** | **`gemflow`** (Flow Music) | 씬 분위기에 맞는 OST/BGM 생성 |
| **캐릭터 보이스** | **Google AI Studio TTS API** 또는 **ElevenLabs MCP (무료 10,000 크레딧)** 또는 **영상 자체 발화(Native)** | 아래 3장 참고 |
| **후반 편집·자막·믹싱** | **ArtCraft 3종 + FFmpeg** | 100% 무료 로컬 자동 처리 |

> **팁:** `gemflow` 설치 후 터미널에서 `gemflow auth login --account main`으로 Google 로그인을 한 번만 해두면, 이후부터 에이전트가 Gemini·Google Flow·Flow Music을 자동으로 활용합니다.

---

### ✅ 플랜 B — "퀄리티 최우선 풀 스튜디오 조합"
| 역할 | 추천 프로바이더 (MCP / CLI) | 강점 & 추천 이유 |
|---|---|---|
| **영상 생성** | **Google Flow (`gemflow`)** / **Dreamina (Seedance)** / **Newtake** / **WaveSpeed** / **OpenArt** | 프로덕션 진입 시 연결된 목록 중 번호로 선택 |
| **캐릭터 연기 보이스** | **Fish Audio (`Drama 3` 모델)** | 자연스러운 연기톤·숨소리·감정 기복 표현 최강 |
| **보이스 클로닝 / 무료 시작** | **ElevenLabs MCP** *(💡 무료 사용자 10,000 크레딧 제공!)* | 무료 크레딧이 넉넉해 처음 테스트·단편 제작·보이스 클로닝에 매우 유용 |
| **한국어 내레이션·클로닝** | **Typecast MCP** | 자연스러운 한국어 낭독·다큐·쇼츠 내레이션 |
| **BGM / OST** | **Ace-Music MCP** 또는 **Google Flow Music (`gemflow`)** | 씬 길이·분위기에 맞춘 전용 스코어 생성 |
| **소재·레퍼런스 수집** | **Flucto CLI** | 유튜브·SNS 레퍼런스 검색·MP4/자막 자동 추출 |
| **후반 편집·합성·믹싱** | **ArtCraft (`FilmCraft` · `EffectCraft` · `SoundCraft`) + FFmpeg** | 헤드리스 자동 편집 + GUI 직접 수정 모두 지원 |

---

## 3. 캐릭터 보이스는 어떻게 고르나요? (자동 질문 가이드)

캐릭터 보이스를 만들어야 하는데 연결된 보이스 프로바이더가 없거나 선택이 필요하면, `video-skills`가 자동으로 아래 질문 카드를 띄워 드립니다 (`python3 scripts/voice_provider_advisor.py`):

1. **자연스러운 연기톤·감정 연기가 핵심인가요?**  
   → **Fish Audio**를 추천합니다. 연기 특화 **`Drama 3`** 모델로 대사 호흡과 감정을 살릴 수 있습니다.
2. **이미 만들어 둔 목소리 샘플을 그대로 복제(보이스 클로닝)하거나 무료로 먼저 써보고 싶나요?**  
   → **ElevenLabs MCP** *(무료 계정 10,000 크레딧 제공 — 입문자 강력 추천!)* 또는 **Typecast**에서 보이스 클로닝을 진행합니다.
3. **다른 유료 TTS 없이 Google Gemini / AI Studio만 쓰고 있나요?**  
   → **Google AI Studio TTS API** (`GEMINI_API_KEY`)를 연결해 별도 TTS를 생성하거나, **영상 모델 자체 발화(`Native`)**로 진행합니다.
4. **그 외 내가 원하는 방식이 따로 있나요?**  
   → **`6. Other (직접 입력)`**을 고르고 원하는 외부 툴·직접 녹음 파일·별도 명령을 그대로 알려주시면 맞춰서 진행합니다.

---

## 4. 실제 사용 방법 (채팅창에 이렇게 말하면 됩니다)

### Step 1. 설치 및 사전 점검 (최초 1회)
```bash
python3 scripts/preflight.py --mode onboarding --onboarding
```
- `[PASS]`가 나오면 준비 완료! 누락된 앱(예: ArtCraft 3종)이 있으면 공식 링크가 안내됩니다.
- 동작 확인용 10초 테스트 영상 뽑기: `python3 scripts/quickstart_smoke.py`

### Step 2. 에이전트 채팅창에 바로 제작 요청하기
복잡한 명령어를 외울 필요 없이, 아래처럼 자연어로 말하면 됩니다.

- **① Google Gemini만 구독했을 때:**
  > *"나는 Google Gemini(gemflow)만 구독 중이야. 비 오는 밤 한옥 마당을 배경으로 60초 미스터리 드라마를 기획부터 최종 영상까지 만들어줘. 캐릭터 보이스는 ElevenLabs 무료 크레딧(또는 AI Studio TTS)으로 쓸게."*
- **② 풀 드라마/시리즈 제작할 때:**
  > *"약초에 미친 궁녀가 후궁 독살 사건을 파헤치는 3부작 AI 드라마 1화(3분)를 프리프로덕션부터 최종 마스터까지 만들어줘."*
- **③ 유튜브 쇼츠 / 영화·애니 리뷰 편집할 때:**
  > *"이 영상 파일로 30초 세로 쇼츠 리뷰 편집해줘. 3초 훅 넣고 자막 크게 입혀줘."*
- **④ 대본·콘티·프롬프트만 먼저 뽑고 싶을 때:**
  > *"프리프로덕션(대본·캐릭터·콘티·영문 영상 프롬프트 QA)까지만 먼저 만들어줘."*

### Step 3. 딱 3번만 확인하면 끝! (3대 체크포인트 자율 모드)
초반 기획 인터뷰로 방향만 정해두면 중간에 귀찮게 계속 묻지 않고, 아래 **3번의 체크포인트**에서만 한눈에 검토하고 승인하면 끝까지 완성됩니다:
1. **`CP-PRE` (프리 완료):** 대본·캐릭터·보이스·룩북·콘티·95%+ 영문 프롬프트·예상 크레딧 확인 → 승인
2. **`CP-PRO` (프로 완료):** 생성된 영상 클립·연속성·오디오 스템·러프 연결본 확인 → 승인
3. **`CP-POST` (포스트 완료):** ArtCraft+FFmpeg 최종 마스터 MP4·자막·`-14 LUFS` 사운드·3-Pass QC 확인 → 완료!

---

## 5. 함께 쓰면 작업 퀄리티와 속도가 10배 올라가는 추천 도구

`video-skills`와 찰떡궁합으로 설계된 생태계 도구들입니다. 함께 활용하면 기획·레퍼런스 탐색·생성·수집이 훨씬 쉬워집니다:

| 도구 / 사이트 | 주소 | 무엇이 좋은가요? |
|---|---|---|
| **gemflow** | https://github.com/DeclanJeon/gemflow | 이미 결제 중인 **Google Flow · Gemini · Flow Music** 구독 한도를 터미널·에이전트에서 자동화! |
| **Flucto** | https://github.com/DeclanJeon/flucto | 유튜브·SNS 레퍼런스 영상 검색, MP4/MP3 다운로드, 자막 `.md` 자동 추출 올인원 CLI |
| **Ponslink MI** | https://mi.ponslink.com | AI 미디어 인사이트·제작 워크플로우 보조 플랫폼 — 기획·제작 흐름 확장에 추천! |
| **FrameAtlas** | https://frameatlas.ponslink.com | **3,600개+ 큐레이션 영상 연출·카메라 레퍼런스 프롬프트 아틀라스** — "이런 카메라 무빙/연출 프롬프트 어떻게 쓰지?" 막힐 때 레퍼런스 검색 및 각색에 최강! |
| **ArtCraft Suite** | https://getartcraft.com/ | 무료 오픈소스 네이티브 **FilmCraft(편집) · EffectCraft(합성) · SoundCraft(오디오)** — `video-skills` 후반 자동화 정본 |

---

## 6. 버전별 업데이트 & 롤백 방법

```bash
# 사용 가능한 전체 버전 확인
python3 scripts/update_pack.py --list-versions

# 최신 버전으로 자동 업데이트 (SHA-256 검증 + 자동 백업 + 설정 보존)
python3 scripts/update_pack.py

# 특정 버전으로 업데이트 또는 다운그레이드(버전 고정)
python3 scripts/update_pack.py --to-version 1.0.1

# 문제가 생겼을 때 이전 버전으로 즉시 복구
python3 scripts/update_pack.py --rollback
```
