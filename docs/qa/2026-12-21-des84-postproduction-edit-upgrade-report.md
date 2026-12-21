# DES-84 수용 검증 리포트 — 포스트프로덕션 편집 크래프트 & 오픈소스 실행 연산 보강

- **일자:** 2026-12-21
- **기준 커밋:** `5c6d85c` (`DES-83`)
- **설계 문서:** [DES-84](../../video-preproduction-skills/docs/design/84-postproduction-edit-craft-and-open-source-operations-upgrade.md)
- **리서치·라이선스 정본:** [open-source-editing-synthesis-02.md](../../video-postproduction-skills/docs/research/open-source-editing-synthesis-02.md)

## 1. 반영 요약
- 오픈소스/오픈디자인 저장소 조사(`kajisho5/ffmpeg-skill`, `LottieFiles/motion-design-skill`, `iamaanahmad/agents-video-editing-skills`, `social-media-skills/video-editing-skill`, `Vincentwei1021/video-shotcraft`, `vidmoat/skills` [`CC-BY-4.0` 저작자 표시 명시]).
- `video-postproduction-skills/` 부서별 레퍼런스 문서 **9종** 신규 작성 및 `SKILL.md` **8종** + 루트 `SKILL.md` 연결.
- `postproduction/edit_ops.py` 신규 구현(비생성 순수 후반 연산 7종: `detect_silences`, `duck_music`, `speed_ramp`, `overlay_pip`, `color_balance`, `tonemap_hdr`, `contact_sheet`) 및 `cli_finish.py`·`finish_evidence.py` 연결.
- `video-postproduction-skills/tests/test_edit_ops.py` 회귀·실제 FFmpeg 실행 테스트 추가.
- 기존 `PROFILES` 5종 계약 및 `DES-76`/`DES-77` 순수 비생성 후반·비무음 경계 불변.

## 2. 최종 게이트 검증 결과

### 2.1 `--quick` (17/17 PASS)
| 게이트 | 결과 | 소요 시간 | 실측 요약 |
|---|---|---|---|
| `pre-pytest` | PASS | 172.5s | 1876 passed, 23 subtests passed |
| `prod-pytest` | PASS | 52.4s | 277 passed, 1 skipped |
| `basedpyright-prod` | PASS | 3.9s | 0 errors, 0 warnings, 0 notes |
| `basedpyright-post` | PASS | 7.4s | 0 errors, 0 warnings, 0 notes |
| `root-pytest` | PASS | 178.9s | 1249 passed, 6 warnings (DES-84 승인 기록 5열 표 정리 후 재통과) |
| `genre-kb-pytest` | PASS | 7.4s | 46 passed |
| `routing-contract` | PASS | 0.2s | OK (`duration_ms 161.380113`) |
| `caption-standalone` | PASS | 0.1s | 10/10 passed |
| `check-skills` | PASS | 1.5s | `check-skills video-preproduction-skills: OK` |
| `check-package-prod` | PASS | 0.3s | `check-package video-production-skills: OK` |
| `check-package-post` | PASS | 0.5s | `check-package video-postproduction-skills: OK` |
| `prompt-cards` | PASS | 2.1s | 641문장 검사, 실패 0 |
| `md-links` | PASS | 0.2s | 0 broken link(s) |
| `source-registry` | PASS | 0.1s | 0 error(s) |
| `render-evidence` | PASS | 0.4s | `render evidence is current` |
| `catalog-sync` | PASS | 0.3s | `cat-534798c` (11 categories, 139 items, 28 styles, 24 devices) |
| `gdk-build` | PASS | 0.6s | OK |

### 2.2 `--full` (3/3 PASS)
| 게이트 | 결과 | 소요 시간 | 실측 요약 |
|---|---|---|---|
| `caption-pytest` | PASS | 150.2s | 293 passed |
| `post-pytest` | PASS | 425.2s | 666 passed in 6 shards (신규 `test_edit_ops.py` 11건 포함) |
| `post-acceptance` | PASS | 0.3s | `check-acceptance video-postproduction-skills: OK` (실측 JUnit XML & SHA-256 스냅샷 갱신) |

- **총계:** **20/20 게이트 통과** (환경 의존 skip: `prod-pytest` 1건).
- **실행 중 발견·수정한 이슈:**
  1. `tonemap_hdr_to_sdr`의 `zscale` `code 3074` 오류 → 입력 스트림의 `color_primaries`/`color_transfer`/`color_space`를 읽어 명시 `pin`/`tin`/`min`으로 전달하고 비HDR(`smpte2084`/`arib-std-b67` 외) 입력을 정직하게 차단.
  2. `basedpyright-post` `reportAny`/`reportImplicitStringConcatenation` 5건 → `math.pow(10.0, ...)` 및 명시 `+` 문자열 연결로 해소 (`0 errors, 0 warnings, 0 notes`).
  3. `DES-84` 설계 문서 승인 기록 4열 표 → 5열 표(`날짜 | 전환 | 승인자 | 근거 | 비고`)로 수정해 `design_doc_status_check` 오류·경고 0.
