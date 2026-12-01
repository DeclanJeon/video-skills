# 후반작업 90점 설계 (video-postproduction-skills)

## 목적
AI 영상 production이 끝난 뒤의 후처리를 이 스킬만으로 납품 직전까지 끝낸다. 측정 가능한 채점표로 **90점 이상**을 만든다.

## 채점 규칙
- 항목 점수는 **실제 Craft/ffmpeg/모델 실행 테스트가 통과**하고 증거(`OpResult`/native readback)가 남을 때만 인정한다.
- 사람 지각 판정(PG4/PG6)은 "사람 검수 게이트가 존재하고 우회 불가"를 점수로 친다.
- 재채점은 `qa/score/<date>.md`에 항목별 테스트 node id와 함께 남긴다.

| 영역 | 가중 | 현재 | 90+ 조건 |
|---|---|---|---|
| A 계약·운영 | 10 | 85 | 전체 스위트 green, 스키마 drift 0, `native` 마크로 빠른/느린 분리, `finish_evidence`를 PG3/PG5가 읽음 |
| B 픽처 편집 | 20 | 50 | 크로스 디졸브/오디오 전환, speedDuration(opticalFlow), 이종 규격 conform, J/L 컷, 장면 검출 기반 트림 *제안* |
| C 색 | 15 | 30 | 기준 컷 대비 샷 매칭(LUT 생성·적용), 인접 컷 ΔE·클리핑·레벨 QA 게이트, 작업 색공간 고정 |
| D 음향 | 15 | 60 | AAC 패딩 결함 수정, SoundCraft 체인(de_esser·eq·compressor·maximizer·gate), 룸톤 베드, 스템 합산 일치 |
| E 자막·모션 | 10 | 60 | FilmCraft 네이티브 자막 트랙 + SRT/VTT 사이드카, 한글 줄 규칙·안전영역 검사 |
| F AI 결함 복구 | 10 | 20 | vidstab 안정화, deflicker(로컬 CPU), 모델 업스케일·보간(Colab T4), 결과 무결성 검사 |
| G 납품·변형 | 10 | 70 | 변형 매트릭스 1잡(16:9·9:16·1:1 × clean/burn), 승인 안전영역 리프레임, 썸네일·챕터, Reels/TikTok 규격 확인 |
| H 교환 | 5 | 35 | AAF(FilmCraft) 내보내기·재수입, OTIO 오디오·마커 |
| I 파이프라인 | 5 | 30 | `pipeline <ai-post.json>`: 수령→conform→색→컷→음향→자막→변형→기술 QA→사람 검수 대기, 재개 가능 |

현재 가중 합 ≈ 52점.

## 하드웨어 판정 (2026-12-01 실측)
- CPU 12스레드, RAM 37GB, GPU는 AMD Renoir iGPU(Vulkan RADV)이고 CUDA/ROCm은 없다.
- 설치 위치는 `~/.local/share/postproduction-models/realesrgan`(realesrgan-ncnn-vulkan 20220424, zip sha256 `e5aa6eb1…0c96`).
- `realesr-animevideov3` x2는 720p→1440p 한 프레임에 **5.2초**였고 출력이 정상이었다. 10초·24fps 클립은 약 20분 걸린다.
- `realesrgan-x4plus`는 `vkQueueSubmit failed -4`(iGPU device lost)가 났다. 그런데도 **종료코드 0으로 검은 프레임을 출력**했다. 이 조용한 실패를 반드시 차단해야 한다.
- vidstab과 deflicker는 사용자 로컬 정적 ffmpeg에 있다(CPU).
- RIFE 등 다른 ncnn 모델도 같은 iGPU 제약을 받으므로 경량 모델만 로컬에서 쓴다.

### 실행 경로 결정 (확정)
**모델 추론은 이 PC에서 돌리지 않는다.** Colab CLI(`google-colab-cli` 0.8.0, `~/.local/bin/colab`)로 원격 GPU를 쓴다. ffmpeg CPU 필터(vidstab, deflicker, LUT 등)는 로컬에서 실행한다.

실측(2026-12-01, 무료 티어 Tesla T4 15GB, 잔액 0 CU, 사용 중 1.24 CU/h 표시):
| 모델 | 720p 프레임당 | 비고 |
|---|---|---|
| `realesr-general-x4v3` (SRVGG) | 0.26초 | 기본 모델. sha256 `8dc7edb9…6292` |
| `RealESRGAN_x4plus` (RRDB) | 5.0초 | 고품질·느림. sha256 `4fa0d389…82f1` |

E2E 결과: 640×360 4초(96프레임) 클립을 업로드→2배 업스케일→다운로드하는 데 **총 18초**(추론 9.8초)가 걸렸다. 프레임 수와 오디오가 유지됐고 출력은 비흑색(YAVG 125)이었다.

### 원격 실행 계약 (`remote_colab`)
- 세션 이름은 `pp-<job-id>`로 고정한다. 작업마다 `new --gpu T4`→`upload`→`exec`→`download`→**반드시 `stop`**(finally) 순서로 진행한다. 실패/중단 시에도 `colab sessions`로 잔존 VM이 없는지 확인한다.
- 원격 스크립트는 저장소에 버전관리한다(`scripts/remote/upscale.py`). 모델 URL과 sha256은 고정하고, 원격에서 해시가 불일치하면 중단한다.
- 반환 JSON(frames, out size, model, model_sha256, seconds)은 로컬 재측정과 대조한다. 대조 항목은 **프레임 수 일치, 해상도, 비흑색·비균일, 원본 대비 다운스케일 SSIM 하한**이며, 하나라도 실패하면 채택하지 않는다.
- 증거 등급은 `remote_technical`이다. 원격 VM 결과는 로컬에서 재측정한 값만 신뢰한다.
- GPU 할당 실패(400/쿼터)는 `environment` 오류로 남기고 로컬 대체는 하지 않는다(iGPU 조용한 실패 위험). 사용자가 승인하면 나중에 재시도한다.
- 비용: 무료 티어 할당을 우선한다. `colab usage`의 잔액·사용률을 작업 전후로 기록한다. 유료 CU 구매는 사용자 결정이다.
- 개인 미디어 업로드는 Colab(Google) 외부 전송에 해당하므로 프로젝트 권리 범위에 `remote_processing_allowed`가 명시돼야 한다.

### 로컬 iGPU 실측 (참고·사용 안 함)
AMD Renoir iGPU(Vulkan)에서 animevideov3 x2는 720p에 5.2초/프레임이었다. x4plus는 `vkQueueSubmit failed -4` 오류 후에도 **종료코드 0으로 검은 프레임**을 출력했다. 이 경로는 쓰지 않으며, 설치물 `~/.local/share/postproduction-models/realesrgan`은 삭제 후보다.

## 설계 원칙 (기존 계약 유지)
- 새 기능은 `finish_ops`(ffmpeg/모델)이나 기존 native backend의 명시 recipe로만 들어간다.
- 판정은 pass/fail/unverified로 하고, 측정하지 못한 것은 PASS로 치지 않는다.
- 자동 크롭·자동 트림·자동 색 변경 *채택*은 금지한다. 제안만 하고, 채택에는 사람 승인 pin이 필요하다.
- 모델/바이너리는 사용자 홈에 격리하고, 버전과 sha256을 capability snapshot에 기록한다.
- 얼굴·손 생성 결함은 복구하지 않는다. production 재생성 FixTicket으로 반환한다.

## 단계
| 단계 | 내용 | 목표 점수 |
|---|---|---|
| P1 | A 정리(스키마 재생성, native 마크, finish_evidence 판정 연결) + D AAC 결함 | 58 |
| P2 | B FilmCraft 전환·속도·conform·J/L·장면검출 제안, D SoundCraft 체인·룸톤·스템 | 72 |
| P3 | C 샷 매칭·색 QA, E 네이티브 자막·사이드카·한글 규칙 | 82 |
| P4 | F 안정화·디플리커(로컬)·업스케일(Colab 원격 계약), G 변형 매트릭스·리프레임·썸네일, H AAF·OTIO 확장 | 89 |
| P5 | I `pipeline` 명령, 문서, 전체 재채점 | ≥90 |

각 단계가 끝나면 전체 스위트와 재채점 문서로 점수를 확인한다. 목표에 못 미치면 다음 단계로 가지 않는다.

## 범위 밖
- 외부 업로드·게시
- 얼굴/손 복구
- 사람 시청 판정의 자동화
- HDR 마스터링(작업 색공간 고정까지만 한다)
