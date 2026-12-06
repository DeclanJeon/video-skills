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

## 남은 검증(실행 항목)

- [ ] VoxCPM2 로컬 설치·VRAM 요구량 실측 (2B FP16 ≈ 5–6GB 추정, 확인 필요)
- [ ] 한국어 파일럿 3문장 합성 + F0 실측 통과 여부
- [ ] 합성 속도: 10초 컷 나레이션 실측 시간
- [ ] 48kHz → 프로젝트 48k/44.1k 체인 적합성
