# 오디오 덕킹·대사 정리·2패스 라우드니스 마스터링 (FFmpeg 레시피)

> 출처 표기: `vidmoat/skills`(`CC-BY-4.0`, `audio-ducking`), `iamaanahmad/agents-video-editing-skills`(`MIT`, `audio-mixing`), `kajisho5/ffmpeg-skill`(`MIT`, `gotchas.md`)를 로컬 `finish_ops.py` / `edit_ops.py`와 `DES-52`/`DES-62`/`DES-68`/`DES-76`/`DES-77` 계약에 통합했다([리서치 통합 02](../../docs/research/open-source-editing-synthesis-02.md)).

## 1. 오디오 위계 (`DX → FX → AMB → MX`)

| 버스 | 역할 | 기본 가이드 `[craft-convention]` | 검증 도구 |
|---|---|---|---|
| `DX` / `VO` | 대사·나레이션 | 최우선 명료도. 피크 `~ -12 ~ -6 dBFS`, 최종 마스터 전 정리 | `dialogue_chain` |
| `FX` | 타격·폴리·마이크로 SFX | 사건 정박, 치찰음 과잉 억제 | `audio_cue_coverage.py` |
| `AMB` | 공간 룸톤·환경 베드 | **`-40 LUFS` 이하 앰비언스를 절대 대사 목표(`-14`)로 끌어올리지 않음** | `room_tone_fill`, `audio_seam_check.py` |
| `MX` | BGM/OST | 대사 위에서 최소 **`6 LU` 이상 낮게**(DES-52 headroom), 무대사 구간에서만 상승 | `duck_music`, `loudness_balance_check.py` |

## 2. 타이밍 엔벨로프 덕킹 vs 사이드체인 압축 (`op="duck_music"`)

`postproduction.py finish`의 `op="duck_music"`은 두 모드를 지원한다.

1. **타이밍 기반 엔벨로프 덕킹 (기본 권장 — `speech_ranges` 제공 시):**
   - `sidechaincompress`는 발화가 시작된 **뒤에야** 어택 시간 동안 눌리기 때문에 첫 음절이 음악에 묻히기 쉽다.
   - `speech_ranges`를 넘기면 짧은 쉼(`merge_gap_s <= 0.60s`)을 하나의 구간으로 병합하고, 발화 **이전 `attack_s=0.12s`** 부터 미리 내려(`depth_db=10.0 dB`) 발화 종료 후 `release_s=0.70s` 동안 부드럽게 복귀한다.
   - 음악 베드 기본 레벨: `bed_gain_db=-6.0`, 믹스 후 `alimiter=limit=0.89125` 보호, 출력은 `48kHz stereo` 고정.
2. **사이드체인 압축 폴백 (`speech_ranges` 비어 있을 때):**
   - 보이스 트랙의 `volumedetect` `max_volume`을 실측해 `threshold = 10 ** ((peak_db - 13.0) / 20.0)`(범위 `[0.005, 0.5]`)를 자동 산출한 뒤 `sidechaincompress=threshold=...:ratio=4:attack=40:release=500`으로 덕킹한다.

## 3. 대사 클리닝·쉐이핑·룸톤 이음새

| 연산 | 구성 | 언제 쓰나 |
|---|---|---|
| `clean_dialogue` | `highpass=80Hz → afftdn(nf=-25) → adeclip` | 험·광대역 노이즈·클리핑 1차 제거 |
| `dialogue_chain` | `80Hz HPF → deesser → 3kHz presence +2dB → 3:1 compressor → 정적 게인 → 192kHz 오버샘플 alimiter` | 최종 AI 보이스·대사 톤 정리 (샘플 길이 정확 보존) |
| `room_tone_fill` | 승인된 `gaps`에만 루프 룸톤 + `10ms` 페이드 인/아웃 | J/L컷·데드에어 컷 사이 디지털 무음(`-inf`) 메우기 |

## 4. 2패스 `loudnorm` 마스터링 & 함정 가드

`finish_ops.normalize_loudness`는 항상 **2패스 `linear=true`** 를 사용한다.

- **필수 `-ar 48000` 고정:** `loudnorm`이 `dynamic` 모드로 폴백되면 FFmpeg가 출력 샘플레이트를 **`192 kHz`** 로 올려 버릴 수 있다. 항상 `-ar 48000`으로 고정하고 `output_i`/`output_tp`를 재측정한다.
- **`dynamic_fallback == 1.0` 대처:** 선형 정규화가 트루피크 천장에 막혀 동적 모드로 떨어졌다면(다이내믹스 붕괴 위험), 먼저 `MX` 레벨을 줄이거나 가벼운 리미터를 적용한 뒤 2패스를 다시 돌린다.
- **관행 목표값 vs 공식 사양:** 온라인 영상 `-14 LUFS / -1.0 dBTP`, 팟캐스트 `-16 LUFS`, 방송 EBU R128 `-23 LUFS`는 [loudness-targets.md](loudness-targets.md)의 구분을 따른다(플랫폼 수치는 `[craft-convention]` 관행).
- **우발적 무음 드롭아웃 검사:**
  ```bash
  ffmpeg -i master.wav -af silencedetect=noise=-45dB:d=0.3 -f null -
  ```
- **라우드니스 정규화 후에도 클리핑 가능:** 항상 `output_tp`(True Peak)와 `ebur128=peak=true`를 함께 확인한다.

## 5. `postproduction.py finish` 실행 예시

```json
{
  "op": "duck_music",
  "source": "07_takes/audio_stems/vo_48k.wav",
  "second": "07_takes/audio_stems/mx_48k.wav",
  "output": "08_post/work/mix_ducked.wav",
  "speech_ranges": [[1.0, 3.2], [3.6, 5.4]],
  "duck_depth_db": 10.0,
  "bed_gain_db": -6.0
}
```
