# 27 — 3D 애니메이션 제작 계약 (`R-ANIM-3D`)

- 문서 ID: `DES-27` · 상태: `active` · 작성일: 2026-12-01 · 승격일: 2026-12-21 (`DES-81`)
- 진입: [DES-18](18-genre-profile-and-routing.md) 경로 `R-ANIM-3D` (`medium_family=anim_3d`). `anim_style`(아래 §6의 7종 정규 스타일)을 룩데브 프리셋과 렌더 스타일 락의 근거로 쓴다.
- 적용 부서: `cinematographer`, `lighting-director`, `vfx-supervisor`, `character-designer`, `production-designer`, `storyboard-artist`(프리비즈), `video-prompt-engineer`
- **구현 상태: 정식 경로(`implemented`, `medium_gap=false`).** 자동화 도구:
  - 룩데브·스타일 락 게이트: [anim3d_lookdev.py](../../scripts/anim3d_lookdev.py) (`presets` / `init` / `check`, 코드 `LKD01`–`LKD06`)
  - 스타일 락 크로스워크 전파: `references/genre-crosswalk.yaml` (`by_anim_style`·`by_medium_family.anim_3d`) → `prompt_compile.py` `b2_protected`
  - 매체 인식 프롬프트/번들 가드: [prompt_assemble.py](../../scripts/cp2/prompt_assemble.py) `[B1]` 3D 셰이더 문구(실사 오염 차단), [bundle.py](../../scripts/previs_v2v/bundle.py) `PIN_PILL_ANIM3D_GUARDS`
  - 3D 프리비즈·외부 브리지: `previs_v2v` (`BoneDry` 기본 / `Three.js` `pill`/`pin` / [external_3d.py](../../scripts/previs_v2v/external_3d.py) Blender 5.x 헤드리스 · Dreamina `model3d` · Newtake `run_3d_previs`), 멀티호스트 어댑터(`gflow` / `dreamina` / `newtake`)
- **지원 경계:** 라우터와 `stage_bridge.py`는 `R-ANIM-3D`를 `medium_gap=false`로 처리하되, 본 계약 문서는 필수 읽기(`mandatory_read_skills`)로 유지하고 `P2`/`P3`/`P4`/`P6`/`QA4`에서 `anim3d_lookdev.py check`를 실행한다. 완료 판정은 기계 검증(`LKD01`–`LKD06`, `BN01`–`BN11`) + §4 게이트 사람 확인 및 표준 QAR 증거로 한다.

## 1. 핵심 원칙
3D는 카메라 자유도가 크므로 *카메라를 마음대로 쓰는 것이 아니라 먼저 정하고 잠가야* 일관성이 생긴다. 따라서 **공간이 중요한 컷은 프리비즈(`BoneDry`/`Three.js`/Blender `external_3d.py`)로 카메라를 확정하고, 렌더 룩은 `02_bible/LOOKDEV.json`과 `LOOK.md` 룩데브 바이블로 잠근다.**

## 2. 표준 경로와 다른 점 (변경분만)

| 단계 | 변경 |
|---|---|
| P2 | `LOOK`을 **룩데브 바이블**(`02_bible/LOOKDEV.json` + `LOOK.md`)로 확장한다: `anim3d_lookdev.py init`으로 셰이딩 모드, 재질(피부·머리·옷감·환경), 기본 3점 조명 리그(키·필·림), 색 팔레트, 금지 상표를 고정한다. 캐릭터는 모델 시트(비율·표정 범위)를 확정한다. |
| P3 | 카메라 레이어에 **렌즈 초점거리·카메라 높이·동선**을 수치로 적는다. 3D 특성상 가능한 *자유 카메라 이동*은 의도가 있을 때만 쓴다(`camera.previs`). |
| P4 | 공간 의존 컷은 [프리비즈 분기](../../storyboard-artist/references/spatial-previs.md)로 카메라 동선을 먼저 확정하고, `previs_v2v` 플레이트(`BoneDry`/`Three.js`/Blender) 프레임을 스토리보드 패널의 기준으로 쓴다. |
| P5 | `genre-crosswalk.yaml`의 `prompt_style_lock` 및 `LOOKDEV.json`의 렌더 스타일 줄을 모든 프롬프트(`[B1]` 및 `b2_protected`)에 고정한다. `"live-action"` / `"fine film grain"` / `"realistic skin texture"` 문구는 삽입하지 않는다. |
| P6 | `previs_v2v` 번들은 `PIN_PILL_ANIM3D_GUARDS`로 줄무늬·점토 스탠드인을 3D 셰이딩 캐릭터로 치환한다. 모델이 동선을 따르지 못하면 정적 카메라 + 후반 줌/패럴랙스로 대체한다. |
| P7 | 포스트 컬러는 룩데브 팔레트를 기준으로 한다. 컷 간 색 편차는 포스트에서 맞춘다. |

## 3. 부서별 요구
- `lighting-director`: 기본 3점 리그와 장면별 예외(동기화된 광원)를 `LOOKDEV.json`/`LOOK.md`에 기록하고 `anim3d_lookdev.py check`로 검증한다.
- `vfx-supervisor`: 파티클·마법 효과는 서사 이유가 있는 순간에만 쓰고 렌더 스타일과 어긋나지 않게 한다.
- `cinematographer`: 프리비즈로 확정한 컷은 동선·렌즈 값을 그대로 인계하고 임의로 바꾸지 않는다.
- `character-designer`: 캐릭터 모델 시트(비율·표정 범위)를 `LOOKDEV.json`의 셰이딩/재질 규칙과 일치시킨다.

## 4. 게이트
- **P2/P3/P4/P6 (`LKD01`–`LKD06`)**: 룩데브 파일·스키마(`LKD01`), 상표/스튜디오명 금지(`LKD02`), 3점 조명 리그 누락(`LKD03`), 재질 규칙 누락(`LKD04`), `[B1]` 실사 오염 감지(`LKD05`), 프리비즈 `anim_3d` 번들 가드 불일치(`LKD06`).
- **QA3**: 프리비즈 프레임과 패널 구도의 일치, 룩데브 팔레트 준수.
- **QA5**: 컷 간 재질·조명 방향 일관성, 캐릭터 비율 드리프트.

## 5. 정지 조건과 폴백
- 같은 캐릭터 비율이 컷마다 눈에 띄게 달라지면 정지하고 모델 시트·참조 구성을 재검토한다.
- 3D 일관성을 확보하지 못하면 *스틸 + 모션*(`R-HYBRID`)으로 낮추고 사용자에게 알린다.

## 6. 정규 3D 렌더 스타일 프리셋 (무상표 묘사형 변환 정본)

외부 스튜디오·IP 고유명사(Pixar, Disney, DreamWorks, Ghibli, Arcane 등)는 별칭 입력으로만 수용하고 프롬프트에는 아래 무상표 묘사형 `render_style_lock`으로 변환해 넣는다.

| `anim_style` | 셰이딩 모드 | 핵심 비주얼 특성 (KO 요약) |
|---|---|---|
| `stylized_family_3d` | `stylized_pbr` | 둥근 실루엣·큰 눈·부드러운 피하산란(SSS)·따뜻한 키/시안 림의 가족용 3D CGI |
| `cel_shaded_3d` | `toon_cel` | 2~3단 스텝 음영·선명한 잉크 윤곽선·플랫 채색 덩어리의 툰 셰이딩 3D |
| `anthropomorphic_3d` | `stylized_pbr_fur` | 세밀한 털·패브릭 그루밍·자연스러운 신체 비례의 의인화 동물 3D |
| `painterly_3d` | `painterly_hybrid` | 붓터치 텍스처·거친 매트 브러시 하이라이트·수채화풍 대기를 결합한 회화적 3D |
| `glossy_cgi_xianxia` | `glossy_pbr_vfx` | 매끈한 고광택 의복·비단 물리·반투명 옥/기운 발광 VFX 중심의 동양 판타지 3D |
| `noir_3d` | `lowkey_pbr` | 높은 명암 대비·차갑고 깊은 그림자·젖은 반사면·제한된 포인트 광의 누아르 3D |
| `ps1_lowpoly_3d` | `retro_lowpoly` | 각진 로우폴리 메시·낮은 해상도 필터링 없는 텍스처·단순 버텍스 조명의 레트로 3D |

- **참조 문서(DES-75 §2.2, 2026-12-19):** 연기·타이밍 관행은 [animation-acting.md](../../performance-director/references/animation-acting.md)와 [animation-timing.md](../../film-editor/references/animation-timing.md)에 정리되어 있다.
- **미검증 외부 모델 편차:** 프리비즈 프레임을 각 상용 영상 모델의 참조 이미지/비디오로 전달할 때의 모델별 추적 정확도는 프로젝트별 1컷 실전 테스트로 확인한다.

## 승인 기록

| 날짜 | 전이 | 승인자 | 근거 | 비고 |
|---|---|---|---|---|
| 2026-12-01 | (신규) → `draft` | agent(agy) | `R-ANIM-3D` 매체 계약 초안 정의 | |
| 2026-12-21 | `draft` → `review` | agent(agy) | `DES-81`에서 `anim3d_lookdev.py`·크로스워크·매체 가드·멀티호스트/외부 3D 브리지 구현 | |
| 2026-12-21 | `review` → `approved` | user | 사용자 승인("응 진행해줘 그리고 3D 애니메이션 제작 부분의 로직의 완성도를 올리는 작업도 진행하자.") | |
| 2026-12-21 | `approved` → `active` | agent(agy) | 수용 리포트(`docs/qa/2026-12-21-des81-acceptance-report.md`) 및 로컬 3종 3D 플레이트 실측 데모 통과 | |
