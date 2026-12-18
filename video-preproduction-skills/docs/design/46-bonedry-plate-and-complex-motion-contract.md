# 46 — BoneDry 플레이트 엔진·복잡 모션 확장 (`DES-46`)

> **2026-12-11 갱신**: Blender 경로(`workbench`/`adapter`)는 삭제되었고 폴백은 Three.js([DES-50](50-threejs-plate-fallback-and-viewer.md))다. 아래 본문의 Blender 폴백·`BLENDER_*` 서술은 도입 당시 기록이다.

- 문서 ID: `DES-46` · 상태: `active` (원 표기: `validated` — 2026-12-08 B1~B4 완료 — 복합모션 V2V 전이 확인)
- 상위/연계: [DES-35 previs_v2v 카메라 락](35-previs-v2v-camera-lock-contract.md) · [DES-39 모션 번들](39-previs-guided-motion-bundle.md) · [DES-10 컷 연결](10-cut-continuity-contract.md) · [DES-13 실행 안전](13-execution-safety-contract.md)
- 사용자 요청 (2026-12-08): (1) 복잡한 모션도 재현 가능하게 프리비즈 보강, (2) 무거운 Blender 대신 Rust 초경량 대체재(wrong.systems 스택) 사용 검토.
- 근거 표기: **[실행]** 실제 도구 실행으로 확인 · **[코드]** 소스 확인 · **[미검증]** 아직 실험하지 않음.

---

## 1. 배경: 두 개의 병목

| 병목 | 현재 상태 | 근거 |
|---|---|---|
| 플레이트 표현력 | 마네킹이 어깨·팔꿈치·엉덩이·무릎 8관절 + 보행 사이클 + 수동 포즈 키뿐. 척추·손목·머리 회전 없음. 앉기·달리기·점프·격투·래그돌·4족 보행 등 복잡 모션은 **플레이트에 그릴 수조차 없어** V2V 전이 이전에 입력이 부재 | [코드] `mannequin_rig.py` |
| Blender 무게 | 헤드리스 Blender 953MB 설치, Workbench 프레임당 약 0.1초, 콜드스타트 초 단위. Colab 오프로드가 필요할 정도의 부담은 아니지만 설치·기동이 무겁다 | [문서] DES-35 §4 R1 |

## 2. 대체재 실측 스파이크 (2026-12-08, `/tmp/bonedry-check`, 커밋 depth-1 클론)

**BoneDry** (`wrong-nebula/bonedry`, MIT OR Apache-2.0) — 2.5MB 네이티브 바이너리로 실제 빌드·실행했다.

| 항목 | 실측 | 근거 |
|---|---|---|
| 빌드 | `cargo build --release` 45.9초, 외부 크레이트 사실상 zero-dep(serde 등 4개). 단 이 머신에 시스템 gcc가 없어 zig `cc`를 링커로 우회했다(설치 문서에 기록 필요) | [실행] |
| 보행 사이클 | `examples/biped_walk.bd` → 유기체 스킨드 바이페드의 보행 8프레임 콘택트 시트 정상 렌더 | [실행] |
| 2인 결투 | `gamedev_3d_duel_pair.bd` → 검 휘두르기·클록 케이프·힛박스 싱크 래그돌 쓰러짐까지 한 씬에 렌더 | [실행] |
| 모캡 | `load_bvh` + `clean_mocap`(디노이즈·풋락·루프 블렌드) 제공, 예제 BVH 포함 | [실행] |
| 모션 클립 어휘 | `walk_cycle`, `run_cycle`, `jump_arc`, `dodge_roll`, `crouch_walk`, `swing_attack`(4비트), `hit_react`, `ragdoll_death`, `idle_breathe`, `strafe_pack`, `quadruped_rig`+`quadruped_gait("trot"/"gallop")`, `blink_cycle`, `lip_sync`, `cloth_cape/skirt/hair`(XPBD), `two_hand_grip`, `look_at`, `foot_lock`, `additive_layer`(상하체 분리 블렌드), `pair_scene(sync_hitbox)` 다인물 싱크 | [코드] |
| 소품 | `socket`+`equip`으로 손에 무기·커스텀 `.glb` 부착 — DES-35 R5 대비 소품 요구보다 강함 | [코드] |
| 카메라 | **CLI·DSL에 시네마틱 카메라 없음.** 렌더러는 자동 프레이밍된 고정 스튜디오 카메라 콘택트 시트뿐. 단 라이브러리 `raster.rs`의 `Camera::look_at(eye, target, up, fov_y_deg, aspect)`와 `clip.sample_all_links(rig, t)`로 임의 시점 샘플링이 가능해 **얇은 래퍼를 쓰면 프레임별 자유 카메라 렌더가 가능** | [코드] |
| 렌더러 | Z버퍼 소프트웨어 래스터(더블사이드, SSAA 다운샘플) — 사실상 Workbench와 같은 등급. GPU 불요 | [코드] |
| 내보내기 | 애니메이션 `.glb`(모프 타깃), `.usda` timeSamples 등 — Blender·Jolteon 연계 가능 | [코드] |

## 3. 리스크와 대응

| ID | 리스크 | 대응 |
|---|---|---|
| RK1 | 프로젝트가 공개 수일째(2026-12-4~7 바이럴). 벤치마크 수치는 전부 자체 보고이며 외부 검증 초기 | **커밋 핀+벤더링.** git 의존성을 rev 고정으로 두고, 업그레이드는 별도 승인. 벤치 주장은 믿지 않고 우리가 재측정 |
| RK2 | 시네마틱 카메라가 CLI에 없어 래퍼 크레이트 작성이 전제 | Batch 1 스파이크로 **카메라 명세 → 프레임 PNG** 경로를 먼저 증명하고, 실패하면 Blender 경로 유지(기존 파이프라인 무손실) |
| RK3 | 릴리스 급변 중(이름이 Forma→Sculta로 바뀐 사례). API 드리프트 | 벤더링으로 고정. 업스트림 추종하지 않음 |
| RK4 | 유기체 스킨드 바이페드는 회색 스틱 마네킹보다 사실적이라, V2V가 플레이트의 신체 비례·색을 결과에 남길(누수) 가능성 | 플레이트 재질을 단색으로 내리는 옵션을 래퍼에서 확인(메시 색상 제어 여부 **[미검증]**). 누수 판정은 기존처럼 시각 QA(DES-39 §11 manual-only 확정 유지) |
| RK5 | 정면/후면 표지: bonedry 바이페드에 코 마커가 있는지 미확인 | 없으면 `socket`으로 고대비 마커 메시를 머리에 부착(DES-35 PV05 유지) |
| RK6 | 바닥 체커·박스 대역·장애물 등 **세트 메시**를 BoneDry가 만들지 못함(리그 엔진이지 CAD가 아님) | 래퍼가 박스·평면 GLB를 프로그램적으로 생성(수십 줄). 필요하면 Sculta를 세트용으로 추가하되 1차 범위에서는 제외 |

## 4. 아키텍처: `plateforge` 래퍼 (신규, `scripts/previs_v2v/plateforge/`)

```
camera-spatial 명세 JSON + extras.json(v2)
        │
        ▼
┌─────────────────────────────────────────────┐
│ plateforge (Rust bin, bonedry 크레이트 링크) │
│  1) 씬 빌드: 바닥 체커·박스·장애물 GLB 생성    │
│  2) 캐릭터: biped_rig/quadruped_rig +         │
│     motion_clip(walk/run/dance/bvh…) 타임라인 │
│  3) 프레임 루프: t = f/fps 마다               │
│     clip.sample_all_links → Camera::look_at   │
│     (명세 키프레임 보간, lens_mm→fov 환산)     │
│     → Framebuffer → PNG 시퀀스                │
└─────────────────────────────────────────────┘
        │ PNG 시퀀스
        ▼ ffmpeg (기존과 동일)
plate_<cut>.mp4  →  기존 DES-35/39 파이프라인 그대로
```

- 파이프라인 접점은 `pipeline.py --stage plate`뿐이다. `engine` 값에 `"bonedry"`를 추가하고 `BLENDER_WORKBENCH`는 그대로 유지(폴백·비교용). 매니페스트 `plate.engine`에 기록(DES-35 §10).
- 카메라 수학은 기존 `workbench_plate.py`의 키프레임 보간·`_orient` 규약을 그대로 포팅해 **같은 명세에서 같은 궤적**이 나오게 한다. 회귀 테스트: 같은 명세로 Blender/BoneDry 양쪽 플레이트를 렌더해 특징점 궤적 상관 ≥ 0.98(DES-35 §6 임계 재사용)을 만족해야 한다.
- 롤(`roll_deg`)은 `world_up` 벡터 회전으로 근사한다.

## 5. extras.json v2 — 모션 어휘 확장

기존(v1): `{mannequins: {id: {facing_deg, gait, period_frames, pose, props}}}` — 하위호환 유지.

```json
{"mannequins": {"CHR-01": {
   "engine": "bonedry",
   "rig": "biped|quadruped",
   "facing_deg": "auto",
   "motion_clips": [
     {"clip": "walk_cycle", "at": 0.0, "speed": 1.35},
     {"clip": "swing_attack", "at": 2.0, "arm": "right"},
     {"clip": "ragdoll_death", "at": 3.5, "impulse": [-3.0, 0.25, 1.5]}
   ],
   "upper_layer": {"clip": "swing_attack", "at": 1.0},
   "equip": [{"kind": "custom_glb", "socket": "weapon_R", "path": "props/lantern.glb"}],
   "cloth": {"cape": true, "hair": false},
   "lip_sync": null
 }},
 "pair_sync": [{"a": "CHR-01", "b": "CHR-02", "sync_hitbox": true}],
 "mocap": {"path": "mocap_walk.bvh", "foot_lock": true}}
```

- `motion_clips`는 시간 순 배열. 클립 이름은 BoneDry 오퍼레이터의 화이트리스트만 허용(임의 DSL 문자열을 그대로 평가하지 않는다 — DES-13 실행 안전).
- `pair_sync`는 2인 교차·타격 싱크(`pair_scene`) — DES-35 §9.6에서 2인 가림은 이미 PASS였고, 이제 **타격-피격 시점 일치**까지 명세할 수 있다.
- `mocap`은 BVH 직접 지정. 춤·무술 등 클립 라이브러리에 없는 동작의 출구.

## 6. 모션 분류 확장 (DES-39 §4 개정)

| 클래스 | 조건 | 모드 |
|---|---|---|
| M0~M3 | 기존 유지 | 기존 유지 |
| **M4 복합** | `motion_clips` 2종 이상, 또는 `pair_sync`, 또는 `mocap` 지정 | `previs_v2v` 후보 + `engine: bonedry` 필수. QA는 전면 시각 판정(`parallax`와 무관하게 자동 지표 `auto_na` — 움직이는 피사체와 같거나 심한 케이스) |

`bundle.classify_motion`은 v2 키가 있으면 M4를 반환한다. BN 린트는 v2 스키마를 검사한다(새 BN09~BN12, 구현 시 배정).

## 7. 가드레일 (DES-35 PV 체계에 추가, 구현 시 `index_lint` 규칙 재배정)

| ID | 규칙 |
|---|---|
| PL01 | `engine: bonedry`는 핀된 커밋의 벤더 바이너리만 쓴다. PATH의 임의 `bonedry`를 실행하지 않는다. 해시를 매니페스트에 기록 |
| PL02 | `motion_clips`·`mocap` 입력은 화이트리스트 스키마 검증을 통과해야 한다. 임의 `.bd` DSL 문자열 실행 금지(결정론·안전) |
| PL03 | 플레이트는 여전히 우리 명세에서 렌더한 것이어야 한다(PV03 상속). BoneDry 예제 씬을 그대로 플레이트로 쓰지 않는다 |
| PL04 | M4 컷은 자동 카메라 지표를 PASS 근거로 쓰지 않는다(시각 QA 필수, DES-35 §6 상속) |
| PL05 | `lip_sync`·표정 모프는 V2V 전이 검증 전까지 실험 축으로만. 기본 경로에서 쓰지 않는다 |
| PL06 | 9:16 세로 규칙(DES-35 §9.6 R9: 주제 ≥ 화면 높이 35%)은 엔진 무관하게 유지 |

## 7.1 B1 스파이크 결과 (2026-12-08, `/tmp/bonedry-check` + `/tmp/spike46`) [실행]

| 판정 항목 | 기준 | 실측 | 결과 |
|---|---|---|---|
| §8.1 명세 카메라 프레임 렌더 | 같은 명세 Blender 대비 궤적 상관 ≥ 0.98 | **logscale 0.9999 · tx 0.9999 · ty 0.9999** (이동량 편차 3.3~6.7%, 조명 차이 오차 범위) | **PASS** |
| §8.2 단색 재질(누수 방지) | 회색 플랫 가능 | 래퍼에서 `base_color` 강제 지정으로 유기체 바이페드 회색 렌더 확인 | PASS |
| §8.3 렌더 속도 | Workbench ~100ms/프레임 대비 | **36~39ms/프레임 @1280×720**(바이페드 포함), 콜드스타트 포함 120프레임 4.3~4.7초. Blender 동일 컷 수십 초+수초 기동 | PASS(2.5~3배) |
| 캐릭터 모션 | 보행 + 추적 카메라 + auto facing | 5초 120프레임: 좌→우 보행·걸음 위상 프레임별 변화·카메라 추적 정상 렌더(`walk_strip.png`) | PASS(시각) |

구현물: `plateforge`(스파이크 래퍼, `/tmp/bonedry-check/plateforge/src/main.rs` 300줄) — camera-spatial-1.0 명세 + extras v1을 직접 읽어 프레임 PNG 출력. 카메라 수학은 `spatial_spec.py`의 `sample`·`project`와 동치(수평 핏 fov 환산, 롤 회전). 발견된 스파이크 수준 결함: (1) 코 마커 없음(RK5 그대로, auto facing의 정면/후면을 플레이트에서 육안 구분 불가 — B2에서 socket 마커 부착 필요), (2) 바닥 체커 범위·조명이 Blender와 다르지만 ORB 궤적에는 영향 없음, (3) 발이 지면에 미세하게 뜨는 프레임 있음(클립 루트 높이, B2에서 ground clamp 확인).

## 8. 미검증 목록 (스파이크가 답해야 할 것)

1. 래퍼에서 임의 카메라(위치·타깃·렌즈·롤)로 프레임 PNG가 나오는가 — `Camera::look_at` 조합 **[코드로 유력, 미실행]**
2. 메시 색상·재질을 단색 회색/고대비로 내릴 수 있는가(누수 방지)
3. 렌더 속도: 720p 프레임당 실측 ms — Blender 0.1초/프레임 대비
4. quadruped(늑대·말) 보행이 실제 컷에서 V2V로 전이되는가 — FOREST GUARDIAN 늑대 컷이 첫 후보
5. 모션 클립을 지정한 플레이트의 복잡 모션(점프·회전·격투)이 V2V에서 유지되는가 — **유료 크레딧 실험**, DES-39 §11.1의 기존 미검증(빠른 액션)과 같은 표에서 측정
6. 카메라 이동량 재현 불안정(2~22%)은 BoneDry로 바꿔도 그대로일 것 — **이 교체는 그 문제를 건드리지 않는다**. PC-1~5(DES-39 §12)와 별개 트랙

## 9. 배치 계획

| 배치 | 범위 | 비용 | 판정 |
|---|---|---|---|
| B1 | `plateforge` 스파이크: 벤더 클론 + 래퍼 크레이트로 명세 카메라 프레임 PNG 1컷 렌더. §8.1~8.3 측정 | 무료 | 카메라 궤적이 Blender 플레이트와 상관 ≥ 0.98 |
| B2 | extras v2 스키마 + `plate.py`의 `engine` 분기 + 회귀 테스트(기존 215+ previs 테스트 무손실) | 무료 | 테스트 통과 |
| B3 | 모션 클립 화이트리스트 + M4 분류 + BN 린트 + `motion-bundle`에 `engine` 기록 | 무료 | 린트 회귀 없음 |
| B4 | 대조 실험: 같은 컷 Blender-stick vs BoneDry-organic 플레이트 → V2V 전이 비교(보행 1, 점프 1, 격투 1, 4족 1) | **유료(크레딧, 컷당 9~42 관측)** | 시각 QA 기록. 전이 실패 클립은 한계 목록에 등록 |
| B5 | 통과한 클립만 기본 어휘에 반영, 문서·SKILL 갱신, DES-35/39 상호 링크 | 무료 | 문서 검사(`doc_check`) 통과 |

원칙: B1이 실패하면 Blender 경로를 유지하고 이 문서는 `rejected`로 닫는다 — 기존 파이프라인은 어떤 경우에도 깨지지 않는다. 복잡 모션의 V2V 전이(B4)가 실패해도 플레이트 엔진 교체(B1~B3)는 독립 가치가 있다.

### 9.1 B2/B3 구현 결과 (2026-12-08)

- **벤더링**: `vendor/bonedry/`에 커밋 핀(`a2cc208`, `VENDORED.md` 참조) + `plateforge` 래퍼 크레이트 동봉, 빌드 바이너리 2.45MB. 이 머신에는 gcc가 없어 zig를 링커로 쓴다(`build_plateforge.sh`가 처리).
- **`plate.py`**: `render_plate(..., engine="bonedry"|"workbench"|"adapter")` — **기본 엔진은 bonedry**로 교체됐다(사용자 결정). Blender 두 경로는 명시적 폴백으로만 생존. 바이너리 해소는 벤더드 빌드 또는 `PLATEFORGE_BIN`, PATH 조회 금지(PL01).
- **pipeline**: `--plate-engine` CLI 인자, `plate_meta.json`에 `engine: BONEDRY|BLENDER_WORKBENCH|BLENDER_ADAPTER` + plateforge sha256 provenance 기록.
- **extras v2**: `extras_schema.py`가 Rust 화이트리스트의 Python 거울 — `motion_clip`/`upper_layer`/`equip`/`rig` 검증, v1 키 무손실 통과. 렌더 시점에도 바이너리가 같은 목록으로 거부(이중 집행, PL02).
- **M4**: `classify_motion`이 복합모션 표지(4족·upper_layer·equip·비보행 클립)를 M4로 분류, `plate_engine_required: bonedry`, 번들 린트 BN10(BONEDRY 아닌 플레이트로 M4를 심으면 FAIL). v2 클립은 `idle_breathe`조차 미세 sway가 있어 `subject_motion=true`(PL04).
- **스파이크 결함 처리**: (1) 코 마커 — socket 부착 고대비 마커로 해소, (2) 지면 뜸 — 클립 루트 ground clamp로 해소, (3) 4족 리그의 재질·스케일 — 리그 자체 rest-pose 높이 기준 스케일 + 경질 링크 메시도 회색 강제로 해소(늑대 트롯 시각 확인).
- **스파이크 이후 추가 구현 확인**: `walk_cycle` 베이스 + `swing_attack` 상체 레이어 + 검 장착이 한 캐릭터에서 동시에 렌더됨(걸으면서 검 휘두르기), 4족 `quadruped_gait`(trot/gallop) 렌더 확인.
- **회귀**: previs 스위트 전체 통과(신규 bonedry 테스트 16개 포함, Fake 러너 패턴은 엔진 무관하게 갱신). 구버전 기본값을 단정하던 테스트 1개는 DES-46 결정에 맞게 재작성.
- **버그 수정**: 단일 키프레임(정적 카메라)에서 plateforge가 패닉하던 언더플로 수정 — 정적 컷은 흔하므로 B2 필수 수정이었다.

잔여: B4(유료 크레딧 V2V 전이 실험 4컷)와 BVH 모캡 임포트의 plateforge 노출(스키마는 예약, 래퍼 미구현 — 필요 시 별도 배치).

### 9.2b 상체 레이어 샘플타임 블렌딩 (애니메 파일럿 중 발견·수정)

DSL의 `additive_layer`는 베이크 시점에 오버레이를 베이스 길이에 스트레칭하고 시간 오프셋이 없다 — "달려가며 베기"의 타격 타이밍을 잡을 수 없었다. plateforge가 base/upper 클립을 분리 보관하고 **샘플타임에 블렌딩**(마스크: spine/chest/head/팔 4링크, 0.12s 페이드로 팝 방지)하도록 변경, `upper_layer.at` 구현. 검증: at=1.9 설계 시 정확히 프레임 45부터 스윙이 시작되고, 러너가 카메라에 가장 가까운 구간에 타격이 놓인다(스트립 시각 확인). world-pose 직접 lerp라 계층 로컬 블렌딩과 미세 차이는 있으나 플레이트 용도로 충분.

### 9.2c 클립 시퀀스(체인) — 샘플타임 스티칭 (2026-12-08)

`motion_clip.sequence`로 콤보 체인 지원: `[{clip, duration?}, ...]` — 원샷은 고유 길이, 보행 계열 루프는 명시 duration 필수. plateforge가 스텝별 클립을 따로 빌드하고 샘플타임에 누적 시작 시각으로 스티칭(경계 0.15s 전링크 크로스페이드). 시퀀스 캐릭터는 베이스 클립 modulo를 건너뛴다 — 초기 구현은 `sample_t`가 베이스 idle 클립 길이로 래핑돼 시간이 진행하지 않는 버그가 있었다(스트립에서 전원 정지로 발견). 검증: idle 1.0 → dodge_roll → run 1.9 + 상체 slash at=3.1 체인이 스트립에서 정확한 프레임에 재생(대기→공중회전→달리기→검 올리기). 시퀀스는 전부 M4 분류. 화이트리스트는 기존과 동일(임의 클립·파라미터 불가), quadruped은 미지원.

### 9.2 원샷 클립 길이 버그 (B4 준비 중 발견·수정)

BoneDry DSL은 `animate(duration=X)`의 X에 모션을 **스트레칭**한다. plateforge가 컷 길이(4~5초)를 넘기면 점프·공격 같은 원샷 클립이 4~5배 슬로모션이 됐다(점프 이륙이 2.5초에 발생하는 것으로 발견). 루프 보행은 `T=stride/speed`로 자체 주기를 만들어 무관. 수정: 원샷은 고유 길이를 쓴다 — jump 1.1s / dodge_roll 1.0s / swing_attack 1.0s / hit_react 0.7s / ragdoll_death duration+0.3s. `at`은 클립 시작 오프셋으로 정상 동작 확인. 수정 후 스트립 검증: 점프 체공·검 올리기→타격→피격 반응이 설계 프레임에 발생.

### 9.3 B4 전이 실험 결과 (2026-12-08, 크레딧 54)

증거: `docs/research/2026-12-08-b4-motion-transfer/`. omni-1.2-flash, 참조 이미지 없음.

| 컷 | 판정 | 비고 |
|---|---|---|
| 보행(대조군) | PASS | 외형·동선·위상 전이 |
| 점프 | PASS | 체공 명확, 단 모델이 액션 타이밍을 클립 내 재배치(드리프트) |
| 격투(검 공격+피격) | 모션 PASS / 외형 FAIL | 검 올리기→타격→피격→검 충돌까지 전이. 단 2인 액션은 회색 마네킹 질감이 그대로 남아 외형 전이 실패 — 참조 이미지/강한 외형 프롬프트 필요(후속 과제) |
| 4족 트롯(늑대) | PASS | 실사 늑대 + 정확한 트롯 위상. FOREST GUARDIAN 류 컷에 사용 가능 |

추가 실험(2026-12-08, 크레딧 24): 애니메 파일럿 — 단인 dodge_roll과 2인 검격 모두 셀 셰이딩 화풍으로 완전 전이. **B4의 다인물 외형 FAIL은 애니메 프롬프트로 해결됨**: 회색 마네킹의 평면 질감이 셀 셰이딩 평면 색과 자연 매핑. 검증된 프롬프트 패턴과 증거는 `docs/research/2026-12-08-anime-action-pilot/`. 잔여: 콤보 체인(컷 분할 필요), 3인 이상, run/gallop/ragdoll 전이, 애니메+무빙 카메라.

다이나믹 반복(2026-12-08, 크레딧 51): 애니메 액션의 박진감 레시피 확정 — 로우앵글 추적 카메라+즉시 액션+근접 통과 동선+사쿠가 프롬프트 문법. r4(공격-회피 페어 안무)와 r5(시퀀스 체인 콤보) 모두 PASS, r5는 모델이 베어진 목봉 쪼개짐을 자발 창작. 증거와 레시피: `docs/research/2026-12-08-anime-action-pilot/`. 나루토식 액션 연출 가능 판정. r6(15cr): **3인 난전 검증 PASS** — 시퀀스 콤보(구르기→돌진→베기)+페어 피격+제3자 진입이 전부 전이, 모델이 넉백 비행과 검 격돌 스파크를 자발 추가. 잔여 벽: 수인 손 연기(구조적 불가), 4인 이상 난전, 카메라 이동량 정밀도.

결론: **복합 모션은 V2V에 살아남는다** — M4 컷에 `previs_v2v`를 권고하는 분류가 실측으로 뒷받침됐다. 잔여 미검증: 다인물 외형 전이 조건, gallop, dodge_roll·ragdoll_death 전이, 모캡(BVH) 클립.

## 10. 명시적으로 하지 않는 것

- Jolteon 패스트레이싱 도입 — 플레이트는 의도적으로 평면 회색이다. 광원 리얼리즘은 V2V 입력이 아니라 프롬프트의 일(DES-39 §1).
- Sculta CAD 통합 — 세트가 복잡해지면 별도 DES. 1차는 프로그램 생성 박스로 충분.
- RL(policy_blend)·게임 엔진 익스포트 — 프리비즈 범위 밖.
- 참조 영상에서 모션 추출(모캡 역추정) — 권리 원칙(DES-35 §8)에 어긋난다. BVH는 우리가 만들거나 라이선스가 확인된 것만.

## 승인 기록

| 날짜 | 전이 | 승인자 | 근거 | 비고 |
|---|---|---|---|---|
| 2026-12-11 | (신규) → `draft` | legacy(소급) | 최초 작성 커밋 ff0fe67 | DES-75 §2.4 소급 기록 |
| 2026-12-11 | `draft` → `review` | legacy(소급) | 설계·구현 정합 확인 | DES-75 §2.4 소급 기록 |
| 2026-12-19 | `review` → `approved` | user | 사용자 지시 "남은 작업들을 전부 진행하자"(2026-12-19, 기존 구현 문서 상태·승인 기록 소급 정비) | DES-75 §2.4 소급 |
| 2026-12-11 | `approved` → `active` | legacy(근거 커밋) | 구현 커밋 ff0fe67 및 회귀 테스트 확인 | DES-75 §2.4 소급 기록 |
