# TTS 백엔드 계약 (DES-43 실행 계층, 2026-12-08)

이 계약은 더빙·내레이션에 쓰는 TTS 백엔드의 공통 I/O와 실행 티어를 고정한다. 정본 등록부는 루트 `references/backend-registry.yaml`이다.

## 잠긴 결정

1. **노트북은 오케스트레이션만 한다.** 무거운 TTS 추론은 `cloud-api` 또는 `remote-gpu` 티어에서만 실행한다. 로컬 CPU-only VoxCPM2는 RTF ~45로 폐기됐다 (`docs/research/2026-12-07-local-tts-korean-voice-lock.md`).
2. **보이스 클로닝 1순위는 Fish Audio (`fish-audio`, cloud-api)** — 영상 모델 참조용 레퍼런스 음성을 클론할 때 1순위로 사용하며 **프리프로덕션 단계(`P5B_VOICE`, QA4 이전)에서 완료**해 `REF-CHR-*-voice`로 영상 모델에 결속한다. 원래 캐릭터 보이스를 유지해야 하는 나레이션 클론에도 기본값으로 사용한다.
3. **일반 나레이션 기본은 Typecast (`typecast`, cloud-api)** — 드라마·연기가 필요 없는 숏폼/롱폼 나레이션의 기본값이며, `/with-timestamps`가 타임스탬프를 반환하므로 Whisper 정렬 없이 컷·자막 동기화가 가능하다. 프리프로덕션에서 구간·목소리·출처(`narration_plan`)를 확정하고 실제 나레이션 합성·믹싱은 포스트프로덕션에서 수행한다.
4. **모든 음성 fallback 및 참조 미제공 기본은 영상 모델 `native`** — 원본 레퍼런스 음성 리소스를 제공하지 않은 경우와 모든 음성 fallback은 영상 모델의 `native` 사운드에서 처리한다.
5. **VoxCPM2는 Colab GPU 워커 래퍼** — 검증된 경로(Colab T4, RTF 2.74, F0 PASS)만 사용한다.
6. **Mimvox는 omitted** — 개인·비상업 라이선스 + 로컬 추론 비현실.

## TTS-JOB 패킷 스키마

```json
{
  "format": "tts-job/1",
  "job_id": "TTS-01",
  "backend": "typecast | voxcpm2-colab",
  "voice": {
    "speaker_id": "CHR-01",
    "consent": "explicit",
    "reference_sha256": "…(클로닝 시 필수)"
  },
  "units": [
    {"unit_id": "u1", "text": "…", "emotion_tag": "calm", "target_duration_s": 4.2}
  ],
  "output": {"sample_rate": 48000, "channels": 1, "format": "wav"},
  "approval": {"statement": "사용자 승인 문구(verbatim)", "at": "ISO8601"}
}
```

필수 규칙:

- `voice.consent`는 항상 `explicit`이어야 한다. 그 외 값은 준비 단계에서 거부.
- 어댑터는 **준비(prepare)와 기록(record)만** 한다. API 키를 직접 쥐거나 백엔드를 임의 호출하지 않는다(music_route.py의 gemflow 패턴과 동일).
- 실행 중인 잡을 재제출하지 않는다. 동일 패킷 해시의 준비 파일이 있으면 재사용한다.

## 백엔드별 계약

### typecast (cloud-api, canonical)

- `prepare`: TTS-JOB → `tts/TTS-nn.call.json` 패킷. 실제 호출은 사람/에이전트가 MCP·API로 수행.
- `record`: 타임스탬프 응답을 `alignment.words.json`으로 변환 — `[{start,end,word}]` 스키마(DES-42 transcript와 동일). 이것으로 더빙 정렬에 Whisper가 필요 없다.

### voxcpm2-colab (remote-gpu, optional)

- 검증된 Colab CLI 패턴만 사용: `colab new -s <name> --gpu T4` → `colab upload` → **비동기 exec** → 파일 폴링.
- **colab exec은 30초 무출력 타임아웃 + 연결 불안정** — 동기 호출 금지, Popen 비동기+파일 폴링 필수(2026-12-07 파일럿 교훈).
- 모델 가중치는 sha256 대조 없이 사용 금지. 수동 청크 재조립 금지, huggingface_hub(xet)만.
- job 패킷에 `weights_sha256`(전체 64자) 필수.

### mimvox (omitted)

- 라이선스 확인 결과가 달라지기 전까지 어떤 경로로도 준비하지 않는다.
