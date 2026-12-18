# 43-MULTISHOT — 멀티샷 원테이크·프롬프트 컴파일 분리·만화 각색 라우팅 (`DES-43-MULTISHOT`)

- 문서 ID: `DES-43-MULTISHOT` (구 `DES-43`; 더빙·로컬라이즈 계약인 [DES-43](43-dub-localize-route.md)과 구분) · 상태: `active` (2026-12-06)
- 진행률: **100%** (Batch 1–6 전체 완료 및 회귀 테스트 통과)

## 1. 배경 및 실측 근거 ("하청의 하청의 재하청" A/B 비교)

| 항목 | v1 (`video-skills` 기존 경로) | v2 (`omni-1.2-flash` `r2v` 15초 원테이크) |
|---|---|---|
| 라우팅·분할 | `R-MOTION-COMIC` + `veo-lite` 8초 4분할 (24초) | 애니메이션 각색 + **15초 원테이크 1클립** |
| 오디오 경로 | Voice-Lock 강제 `separate` → `"mouths closed"` + Typecast + `np.sin` 비프음 | **단일 GEN `native` 한국어 대사 + 효과음** (Whisper ASR 4/4 100% 인식) |
| 화면 구성 | 상단 25%·하단 15% 빈 벽 + Pillow 정적 말풍선 | 풀프레임 3D/웹툰 9:16 + 카메라 패닝 + 서류 탑 붕괴 피지컬 개그 |
| 프롬프트 | 감사용 8블록(`VPR.md`) 그대로 제출 + `_lang()` 버그로 영문 프롬프트에 한국어 참조문 혼입 | 180단어 압축 멀티샷 연출 프롬프트 |
| 실측 비용 | 20 Flow 크레딧 (+ Typecast) | 60 Flow 크레딧 |

## 2. 개선 항목 (①–⑥)

1. **① 프롬프트 컴파일 층 분리 + `multishot_compact` 프로필**: `cp2/references.py` `_lang()` 버그 수정(`prompt_language` 우선), `cp2/prompt_compile.py` 신설, `prompt_lint.py` `multishot_compact` 지원, `generation_manifest.py freeze` 시 `compiled.txt` + `compiled_sha256` 동결.
2. **② Voice-Lock 단일 GEN 멀티샷 예외**: `cp2/stage_gate.py`와 `scripts/stage_bridge.py`에서 재등장 화자 판정을 "컷 수 ≥ 2"에서 **"서로 다른 GEN 수 ≥ 2"**로 변경해 15초 이하 1 GEN 원테이크의 `native` + `P5B_VOICE` 면제를 허용.
3. **③ 15초 이하 멀티샷 원테이크(`r2v`) 우선**: `DES-07 §4` 및 `production-director`에 15초 이하 다중 샷 스토리에서 `omni-1.2-flash` `r2v` 1 GEN 우선 선택 규칙 추가.
4. **④ 만화 원작 입력 라우팅 분리**: `genre_profile.py`에서 만화 이미지 각색 요청이 무조건 `R-MOTION-COMIC`(정지 칸)으로 빠지지 않도록 `R-ANIM-2D`/`R-ANIM-3D` 분기 및 1회 확인 질문 추가.
5. **⑤ 정지 원작 → 영상 각색 & 데드 에어 가드(`TL06`)**: `timeline_check.py`에 대사 컷 내 데드 에어(>65%, 4.5s 초과 컷) `TL06` 경고 추가, `story-writer`/`assistant-director`에 연속 동선·물리 개그 각색 지침 반영.
6. **⑥ `gemflow` CLI/MCP `video --ref` (`r2v`) 지원**: `gemflow/domain.py`, `cli.py`, `mcp_server.py`, `providers/flow.py`에 다중 `--ref` 기반 `gflow video r2v` 라우팅 추가.

## 3. 배치 진행률 체크리스트

| 배치 | 범위 | 목표 % | 상태 |
|---|---|---|---|
| Batch 1 | `DES-43` 작성 + `cp2/references.py` `_lang()` 버그 수정 + 단위 테스트 | 15% | `done` |
| Batch 2 | ① `cp2/prompt_compile.py` + `prompt_lint.py` + `generation_manifest.py` + 테스트 | 35% | `done` |
| Batch 3 | ② `stage_gate.py` + `stage_bridge.py` 단일 GEN Voice-Lock 예외 + 테스트 | 55% | `done` |
| Batch 4 | ③④⑤ `genre_profile.py` + `timeline_check.py`(`TL06`) + 문서/SKILL 업데이트 + 테스트 | 70% | `done` |
| Batch 5 | ⑥ `gemflow` `video --ref` (`r2v`) 구현 + `gemflow` 테스트 전체 통과 | 85% | `done` |
| Batch 6 | 양쪽 저장소 전체 테스트 스위트 + 오프라인 드라이런 검증 + `100%` 마감 | 100% | `done` |

## 4. 검증 결과 요약 (2026-12-06)
- `video-skills/video-preproduction-skills/tests`: **1,055 passed, 23 subtests passed** (0 failed)
- `video-skills/qa/`: **288 passed** + `qa/test_check_md_links.py` `git add` 후 **3 passed**
- `gemflow` (`uv run pytest -q`): **243 passed** (0 failed)
- 오프라인 드라이런: `genre_profile.py` 만화 각색(`R-ANIM-3D`) 및 모호성 질문 분기, `gemflow video --help` `--ref` (`r2v`) 노출 확인

## 승인 기록

| 날짜 | 전이 | 승인자 | 근거 | 비고 |
|---|---|---|---|---|
| 2026-12-07 | (신규) → `draft` | legacy(소급) | 최초 작성 커밋 60a6359 | DES-75 §2.4 소급 기록 |
| 2026-12-09 | `draft` → `review` | legacy(소급) | 설계·구현 정합 확인 | DES-75 §2.4 소급 기록 |
| 2026-12-19 | `review` → `approved` | user | 사용자 지시 "남은 작업들을 전부 진행하자"(2026-12-19, 기존 구현 문서 상태·승인 기록 소급 정비) | DES-75 §2.4 소급 |
| 2026-12-09 | `approved` → `active` | legacy(근거 커밋) | 구현 커밋 cca6ec9 및 회귀 테스트 확인 | DES-75 §2.4 소급 기록 |
