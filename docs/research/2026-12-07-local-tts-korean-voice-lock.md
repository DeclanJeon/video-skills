# 로컬 TTS 한국어 품질 조사 — Voice-Lock 무료 경로 (W8-D)

상태: 조사 완료 2026-12-07. 결론: **VoxCPM2 파일럿 채택(조건부), IndexTTS-KO는 보류**.

## 배경

production-qa의 2단계 보이스 락은 `custom_audio_clone=true` 또는 파일럿 F0 검증을 요구한다. 외부 유료 TTS 없이 로컬에서 이 게이트를 통과할 수 있는지가 쟁점이다.

## 후보 평가

### VoxCPM2 (OpenBMB, 2026-03) — 채택 권고(조건부)

- 라이선스 **Apache-2.0** — 상업적 사용·수정·배포 자유. 가장 깨끗한 선택지
- 2B 파라미터, 48kHz 출력, MiniCPM-4 백본, 236만 시간 학습
- **30개 언어에 한국어 공식 포함** (언어 태그 불필요)
- CV3-eval 한국어 WER **5.69** — CosyVoice3-1.5B와 동률(5.69), Fish Audio S2(2.76)에는 뒤짐. CosyVoice2의 19.7 대비 큰 개선
- Voice Design(자연어 묘사로 음성 생성), 레퍼런스 클로닝(전사 불필요 격리 채널), 감정·페이스 스타일 태그
- 스트리밍 생성 지원
- 리스크: 한국어는 56만 시간 다국어 추가분 중 하나 — 중·영 대비 데이터 적음. 출시 3개월 미만 신모델

### IndexTTS-2 (IndexTeam) + yeowon/index-tts-ko — 보류

- **베이스 모델은 한국어 미지원** (ZH/EN/JA 중심, 5.5만 시간)
- 커뮤니티 파인튜닝 `yeowon/index-tts-ko` 존재: 180,100 스텝, 한국어 전용 16k BPE, zero-shot 클로닝, ungated
- 보류 사유:
  1. 개인 커뮤니티 파인튜닝 — 유지보수·검증 체계 없음, 평가 세트 미공개(커뮤니티에서도 요청 중)
  2. IndexTTS-2 자체 라이선스가 Apache가 아니라 커스텀 — 파생물의 권리관계 별도 확인 필요
  3. 제로샷 감정 클로닝은 강점이나, 검증되지 않은 가중치를 프로덕션 음성으로 쓰는 리스크

### 참고: 제3 후보들 (TTS-Audio-Suite 언어 매트릭스)

- 한국어 지원 공식: ChatterBox, VibeVoice(Kugel), Higgs Audio 2/v3, CosyVoice3, Qwen3-TTS, Fish Audio S2 Pro 등
- CosyVoice3 한국어 WER 5.69로 VoxCPM2와 동률 — 대안 후보. Fish Audio S2 Pro는 한국어 Tier 2 품질이나 서비스형

## 채택 결정

1. **1차 파일럿: VoxCPM2** — Apache-2.0 + 한국어 공식 지원 + WER 5.69
2. 파일럿 절차(기존 보이스 락 계약 그대로):
   - 동일 레퍼런스 음성으로 한국어 파일럿 3문장 합성
   - `check_voice_consistency.py` F0 편차 ≤ 25–30Hz 실측 — Whisper 단어 일치만으로 통과 금지
   - 재등장 화자 2컷 이상 일관성 확인
3. 파일럿 실패 시: CosyVoice3를 2차 후보로 동일 절차
4. IndexTTS-KO는 라이선스·평가 세트 확정 전까지 프로덕션 사용 금지

## 실행 검증 기록 (2026-12-07 파일럿, ~/Documents/research/corpus/speech-test/voxcpm2-pilot)

- [x] 설치: `uv venv --python 3.12` + `torch==2.11.0+cpu`/`torchaudio==2.11.0+cpu` + `voxcpm==2.0.3`. **torch 2.15에는 짝 torchaudio cpu 빌드가 없으므로 2.11로 맞춰야 한다.** `seed` kwarg는 v2.0.3 API에 없음
- [x] 모델: 4.58GB safetensors (bf16). 비인증 HF 다운로드는 ~2MB/s로 제한 — 대역폭 공유 환경에서 1시간 가까이 걸릴 수 있음. 로컬 경로 로딩(`./pretrained_models/VoxCPM2`)으로 캐시 우회 가능
- [x] GPU 없음(이 머신): CPU 추론만 가능. RAM 사용량 실측 ~6GB
- [ ] 한국어 파일럿 F0 실측 — 합성 진행 중. CPU 속도: 웜업 10iter×~50s, 토큰 ~4s/it, 문장당 약 15–20분으로 **CPU-only 프로덕션 사용은 비현실적**이라는 중간 결론. GPU 또는 vLLM/Nano-vLLM 가속이 사실상 필수
- [ ] 48kHz 체인 적합성

### 파일럿 디버깅 기록 (2026-12-07 오전)

1. **1차 합성(bf16)**: 문장당 304/304 스텝 천장까지 실행, 출력 48.6초(천장), wav 전 샘플 `-1.0` 상수 = float NaN을 int16 캐스팅한 전형적 패턴. `retry_badcase`는 이 NaN 출력을 감지해 무한 재시도 → 한국어 오작동이 아니라 **정상 동작**이었음
2. **2차(fp32 강제)**: `config.json` dtype을 float32로 바꿔 재실행 — 여전히 nan_frac=1.0. bf16 문제 아님
3. **원인 확정 — 가중치 파일 손상**: `model.safetensors` 로컬 sha256 `5f08a0c0…` vs 공식 `f7f964cf…` **불일치**. audiovae.pth는 일치. 병렬 레인지 curl + 이어받기로 받은 청크 재조립 과정에서 바이트 정렬이 어긋난 것. 헤더(577 tensors)는 파싱되지만 텐서 데이터가 깨져 있었음
4. **교훈(게이트 후보)**: 수동 청크 다운로드 재조립은 무결성 보장이 없다. **모델 가중치는 반드시 sha256 대조 후 사용** — huggingface_hub(xet)는 완료 시 무결성 검증을 하므로 수동 curl 재조립 금지. 이 검사는 TTS/모델 파일럿 절차의 필수 게이트로 승격 가치 있음
5. 재다운로드 진행 중 — 비인증 HF는 ~2MB/s 대역폭 제한으로 4.58GB에 40분+ 소요

### 파일럿 최종 결과 (2026-12-07) — PASS, 채택 확정

검증된 가중치(sha256 `f7f964cf…` 일치)로 2문장 합성 완료:

| 항목 | reference | final_ko_1 | final_ko_2 |
|---|---|---|---|
| F0 중앙값 | 144.14Hz | 146.12Hz | 144.14Hz |

- **교차 컷 F0 범위 1.98Hz — 기준 25Hz 대비 12분의 1, 보이스락 PASS** (`check_voice_consistency.py` verdict PASS)
- 클로닝 음높이가 레퍼런스와 사실상 동일. stop predictor 정상 동작(4.6s/3.7s — 문장 길이에 맞는 자연 종료), nan_frac=0, peak 0.97
- CPU 생성 속도: 10 timesteps 기준 문장당 ~195초(3.3s/it), 오디오 길이 대비 RTF ~45 — **CPU-only 프로덕션은 비현실적. GPU 또는 가속 서빙 필수**라는 중간 결론 재확인
- 최종 설정: bf16 유지(CPU torch는 fp32 누적이라 무결성만 확보되면 정상), `optimize=False`(torch.compile CPU 안전 회피), `retry_badcase=True` 정상 동작 확인
- 산출물: `~/Documents/research/corpus/speech-test/voxcpm2-pilot/final_ko_{1,2}.wav` (48kHz mono)

### 운영 게이트로 승격할 교훈

1. **모델 가중치 sha256 검증 필수화** — TTS/생성 모델 파일럿 절차에 "다운로드 후 공식 sha256 대조" 게이트 추가. 수동 청크 재조립 금지, huggingface_hub(xet) 또는 검증 내장 다운로더만 사용
2. NaN 출력(wav 전 샘플 -1.0 상수)은 가중치 손상의 전형적 신호 — dtype/compile 의심 전에 무결성부터 대조할 것
3. 대역폭: VPN 경유 시 HF계열 다운로드 ~1.5MB/s 캡 — 대형 가중치는 VPN 우회 또는 오프피크 다운로드 권장

### Colab GPU 경로 검증 (2026-12-07 저녁) — 프로덕션 경로 확정

이 노트북은 GPU가 없어 CPU-only(RTF ~45)라 비현실적 — **로컬 가중치·venv 제거 완료**(7GB 회수, 결과 wav·스크립트만 보존). 대신 공식 **Google Colab CLI**(`google-colab-cli`, 이미 설치·인증됨)로 T4 GPU 검증 완료:

| 항목 | CPU(로컬) | Colab T4 |
|---|---|---|
| 문장당 생성 | ~195초 | 첫 실행 34초(웜업 포함), **정상 상태 9.6초** |
| RTF | ~45 | **2.74** |
| F0 보이스락 | 1.98Hz PASS | 22.52Hz PASS(기준 25Hz, 여유 적음 — 컷 수 늘려 재측정 권장) |

**검증된 운영 절차** (`~/Documents/research/corpus/speech-test/voxcpm2-pilot/` 산출물):
1. `colab new -s <name> --gpu T4` → `colab upload reference.wav /content/reference.wav` + 작업 스크립트 업로드
2. **`colab exec`는 30초 무출력 타임아웃 + 연결 불안정** — 긴 작업은 VM 내부 `subprocess.Popen` 비동기 실행 + 로그 파일 폴링 패턴 필수 (`step_launch.py` + `colab_synth_job.py` 참조)
3. 커널에서 직접 모델을 로드하면 GPU 메모리가 커널에 붙잡혀 이후 작업이 OOM 사망 — **커널 로딩 금지, 반드시 별도 프로세스로**. 문제 생기면 `colab restart-kernel`
4. 완료 후 `colab download` + **`colab stop` 필수**(과금·쿼터)
5. 코랩 VM은 HF 다운로드가 수 초 — 가중치는 매번 내려받아도 무방(로컬 보관 불필요)

최종 결론: **로컬 노트북 = 오케스트레이션만, 합성 = Colab GPU 워커** 구조가 현재 하드웨어의 정답. T4 기준 3분 나레이션 약 8분. 더 빠른 처리가 필요하면 `--gpu L4/A100` 옵션 존재(과금 상승).
