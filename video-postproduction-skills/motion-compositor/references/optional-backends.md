# 선택 백엔드 어댑터 계약 — 추적 마스크·스틸 패럴랙스·알파 인서트 렌더

> 상태: **인터페이스·게이트 문서**. op 미구현. `track_mask` 후보(SAM 2 tiny)만 E2 통과(2026-12-25, [E2 결과](../../docs/research/e2-2026-12-25/results.md)); 나머지는 E2 전이다. 근거등급 E1(저장소 라이선스·활동성 1차 확인, 2026-12-25 GitHub API/LICENSE 파일), 로컬 재현(E2) 전까지 어떤 op도 "지원"으로 표기하지 않는다. 후보 원장: [ledger](../../docs/research/candidates/ledger.md). 불변 경계: 포스트는 비생성이다(DES-76/77) — 아래 도구는 **분석·마스크·렌더**이며 새 영상/소리를 생성하지 않는다.

## 1. 후보와 E1 검증 결과
| ID | 후보 | 용도 | 라이선스(1차 확인) | 활동성 | 제약 |
|---|---|---|---|---|---|
| M6 | SAM 2 (`facebookresearch/sam2`) | 피사체 추적 마스크(글자-피사체 레이어링) | Apache-2.0 | 별 2.0만, 2026-05 푸시 | 모델 가중치 설치·GPU 권장. 이 호스트: GPU 도구 없음(`nvidia-smi` 없음), CPU 전용으로 `~/.venvs/pp-e2`에 설치·E2 통과 |
| M7 | Depth Anything V2 (`DepthAnything/Depth-Anything-V2`) | 스틸 depth → 패럴랙스 모션 | 코드 Apache-2.0. **모델은 Small만 Apache-2.0, Base/Large/Giant는 CC-BY-NC-4.0(비상업)** | 2026-03 푸시 | 상업 산출물이면 **Small만** 허용. 그 외 모델은 사용 금지 |
| M10a | HyperFrames (`heygen-com/hyperframes`) | HTML 기반 알파 인서트 렌더 | Apache-2.0 | 2026-12-24 푸시 | `node` 있음(flucto 번들). 실제 동작·출력(알파 포함 여부)은 E2 필요 |
| M10b | Remotion (`remotion-dev/remotion`) | React 기반 렌더 | 자체 라이선스(개인·소규모는 무료, **일정 규모 이상 영리 조직은 회사 라이선스 필요**) | 2026-12-24 푸시 | 사용 주체 규모 확인 없이는 채택 금지. `caption-direction` Remotion 핸드오프는 기존 계약대로 |
| M3 | Lemo-Opuscar (`lemomo-ai/lemo-opuscar`) | "99개 스타일" | 파일별 혼합 라이선스(REUSE.toml, 2026-11-23 권리 이전 고지) | 2026-11 푸시 | 색 LUT 룩 카탈로그가 아니라 **코드로 영상을 만드는 스타일 프롬프트 모음**임을 확인 → 색 룩 후보에서 **제외**(패턴: 스타일=프롬프트+데모) |

## 2. 어댑터 공통 계약
모든 선택 백엔드는 같은 형태의 호출/반환을 따른다. 미설치·미동의면 **조용히 대체하지 않고** `needs_user_action`을 반환한다.
```
request:  { op, inputs[{path,sha256}], params, license_ok:bool, consent_ref? }
response: { status: "ok"|"needs_user_action"|"blocked", outputs[{path,sha256,kind}],
            evidence:{ backend, version, model_id, model_license, elapsed_s }, qa:{...} }
```
- `license_ok`는 사용 모델·가중치의 라이선스가 상업 산출물에 허용되는지 호출자가 확인한 결과다. false면 `blocked`.
- 입력은 승인된 source/range만. 출력은 새 파일이며 원본을 바꾸지 않는다. `timeline_digest` 잠금 이후에는 변경 시 stale 규칙을 따른다.

## 3. op 인터페이스 (제안, 미구현)
| op | 입력 | 출력 | QA 게이트 |
|---|---|---|---|
| `track_mask` | 클립 range, 프롬프트(클릭 점/박스), 프레임 간격 | 알파 마스크 시퀀스(ProRes 4444 또는 PNG 시퀀스) | 경계 깜빡임(프레임 간 마스크 IoU), 얼굴 가림 점검(`contact_sheet`), 실패 시 원본 유지 |
| `parallax_still` | 스틸 1장, depth 맵(Small 모델), 카메라 이동 파라미터 | 모션 클립 | 홀 채움 아티팩트 육안 확인, 이동량 상한 |
| `render_insert` | 인서트 스펙(HTML/React 템플릿), 해상도, fps, 알파 | 알파 ProRes 4444 | BT.709 RGB→YUV 가드, 알파 에지, 안전영역([inserts-overlays](inserts-overlays-and-alpha-compositing.md)) |

## 4. 도입 게이트 (순서)
1. **E1 완료:** 위 표(완료, 모델별 라이선스는 사용 시점에 재확인).
2. **설치 계획 + 명시 동의:** 필요한 패키지·가중치·디스크 용량·네트워크를 사용자에게 제시하고 동의 후에만 설치. 현재 호스트는 `torch`·`onnxruntime`·`cv2`가 있으나 `mediapipe`는 import 실패(matplotlib 누락)로 사용 불가, `demucs` 없음. `sam2`·`audio-separator`는 2026-12-25 동의 후 격리 환경 `~/.venvs/pp-e2`에 설치했다.
3. **E2 재현:** 승인된 샘플 클립에서 측정(IoU 안정성, 에지 품질, 소요 시간)을 기록. 합격 기준은 사전에 정하고 결과가 나온 뒤 바꾸지 않는다.
4. **CRL 승격 또는 op 구현:** E2 통과 후 [DES-95](../../../video-preproduction-skills/docs/design/95-craft-rules-ledger-and-promotion-contract.md) 규칙으로 승격.

## 5. 하지 말 것
- E1만으로 "지원" 표기 금지. 미설치 상태에서 대체 결과로 통과 처리 금지.
- CC-BY-NC 모델을 상업 산출물에 사용 금지.
- 레퍼런스 영상에서 추적 마스크로 인물을 오려 쓰는 등 권리 없는 소스 가공 금지.
