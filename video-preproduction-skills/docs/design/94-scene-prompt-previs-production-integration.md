# 94 — 씬 프롬프트·프리비즈·프로덕션 생성 통합 계약 (`DES-94`)

- 문서 ID: `DES-94` · 상태: `draft` · 작성일: 2026-12-24
- 결정: 2026-12-24 Declan, **A안 통합 설계** — `scene_prompt_compile.py`를 씬 프롬프트 정본으로 확장하되, production이 읽는 sidecar/refplan/GMF 계약은 유지한다
- 상위/연계: [DES-35](35-previs-v2v-camera-lock-contract.md) · [DES-37](37-generation-manifest-and-reference-plan.md) · [DES-39](39-previs-guided-motion-bundle.md) · [DES-46](46-bonedry-plate-and-complex-motion-contract.md) · [DES-47](47-provider-doc-sync-and-model-prompt-compiler.md) · [DES-60](60-previs-first-class-clip-and-provider-neutral-motion-transfer.md) · [DES-93](93-model-cards-and-daily-sync.md)
- 범위: 씬/컷별 영상 프롬프트 생성, 컷별 프리비즈 plate 제작·검증, 그 plate를 생성 입력에 연결, production에서 실제 클립 생성, QA·handoff·post까지 이어지는 설계. 임의의 트렌드 영상을 캐릭터에 입히는 독립형 사용자 기능은 이 문서의 범위가 아니라 별도 후속 기능이다.

## 1. 문제

현재 저장소에는 필요한 부품이 많지만, **두 개의 프롬프트 체계와 두 개의 생성 체계가 아직 하나의 생산 계약으로 닫히지 않았다.**

### 1.1 이미 구현된 것

1. **씬 프롬프트 컴파일러(DES-93)**
   `video-preproduction-skills/scripts/scene_prompt_compile.py`는 보드·`SCR.md`·바이블·`scene-direction.json`과 모델 카드를 읽어 모델별 제출 프롬프트를 만든다. 대사 원문과 컷 커버리지를 검사하고, 출력은 `06_prompt/VPR-<id>.md`, `VPR-<id>.map.json`, `VPR-<id>.<model>.compiled.txt`다.

2. **기존 production 패킷 체계(DES-37 및 `prompt_assemble`)**
   `cp2/prompt_assemble.py`는 `VPR-nn.md` + `VPR-nn.map.json` + `VPR-nn.refplan.json` + `06_prompt/batch.json`을 만들고, `generation_manifest.py freeze`가 이를 GMF로 동결한다. production은 이 계약을 기준으로 prompt/에셋 바이트와 참조 누락을 막는다.

3. **프리비즈 plate → motion bundle → PV GEN(DES-35/39/60)**
   `previs_v2v`는 plate를 만들고 `motion-bundle.json`/`v2v_prompt.txt`를 검증한 뒤 `gen-map.json`/`gen-refplan.json`을 합성한다. `generation_manifest.py`는 이를 단독 GEN `PV-<cut>`으로 동결하고, production Clip은 `generation_mode: video_edit`와 `previs_bundle`을 받는다.

4. **production 그래프 연결**
   `production/canvas_graph.py`는 `motion_transfer`/`previs_v2v`/`camera_lock` 등을 `video_edit`으로 정규화하고, refplan의 `camera_motion` role을 video modality로 읽어 `motion_video` 포트에 연결한다.

### 1.2 아직 닫히지 않은 구조 결함

| # | 결함 | 코드 근거 | 영향 |
|---|---|---|---|
| G1 | DES-93 컴파일러의 `.map.json`은 production sidecar가 아니다. `id/gen/model/duration/cuts/references`만 있고 `shots`, `audio_path`, `voice_references`, `generation_mode`, `references`의 production 의미가 없다 | `scene_prompt_compile.write_outputs` | GMF `compile_state`가 필요로 하는 Clip을 만들 수 없다 |
| G2 | DES-93 컴파일러는 `.refplan.json`을 만들지 않는데, 기존 파일을 `_stale/`로 옮긴다. `keep`에 `.refplan.json`이 없다 | `scene_prompt_compile.write_outputs` | 기존 production 계약을 파괴할 수 있다. **최우선 수정 대상** |
| G3 | DES-93 참조는 파일 경로 스캔이다. 원장의 `asset@vN`, sha256, rights/consent, imports/excludes, slot budget을 모른다 | `_ref`, `select_refs` | RP 계약·GMF reference_assets·production binding과 연결되지 않는다 |
| G4 | DES-93은 video reference와 previs plate를 전혀 다루지 않는다. 카드의 `video_references`를 읽어도 참조 선택·태그·prompt 역할 선언이 없다 | `select_refs`는 `image_references`만 처리 | 프리비즈를 쓰는 씬을 만들 수 없다 |
| G5 | `edit` family는 `compilable: false`라서 Genjutsu/Kling Motion Control용 edit 프롬프트를 만들 수 없다 | `references/model-cards/families.yaml` | 실제 모션 트랜스퍼 모델을 선택해도 프롬프트 계약이 없다 |
| G6 | 기존 `previs_v2v`는 PV 단독 컷 단위로는 잘 연결되지만, DES-93의 씬 단위 컴파일러와 입력·참조·프롬프트 정본이 다르다 | `previs_v2v/bundle.py`, `gen_sidecar.py` vs `scene_prompt_compile.py` | 같은 캐릭터/장소/대사/장면 문장이 두 경로에서 따로 관리된다 |
| G7 | 현재 plate의 `imports/excludes`가 너무 좁다. `identity/costume/face`만 제외하고 color/light/background를 명시적으로 제외하지 않는다 | `previs_v2v/gen_sidecar.py` | 회색 프록시의 색·조명·배경이 결과로 새어 나올 위험을 계약적으로 못 막는다 |
| G8 | GMF는 `GmfGen.target_model`을 지원하지만 production `Clip`에는 target model이 없고, `compile_state`도 이를 provider_params로 전달하지 않는다. canvas graph도 batch 전체의 단일 `target_model`을 쓴다 | `generation_manifest.py`, `production/models.py`, `canvas_graph.py` | GEN/PV별 다른 모델을 쓰는 설계가 실행 단계에서 깨진다 |
| G9 | `video_edit` 하나가 “비디오를 참조하는 guided generation”과 “비디오를 원본으로 편집하는 motion transfer”를 구분하지 못한다 | `canvas_graph._normalize_mode`, host adapters | Newtake `intent=reference`와 `intent=edit`, Higgsfield 생성형 참조와 Genjutsu edit을 잘못 매핑할 수 있다 |
| G10 | 모델 카드의 `video_references`는 입력 개수 제원이지, 그 비디오가 카메라/모션 가이드로 해석된다는 의미 검증이 아니다 | `references/model-cards/cards/*.json` | 스펙상 비디오를 넣을 수 있어도 previs가 실제로 따라가는지는 미검증이다 |
| G11 | production core는 offline prepare까지만 닫혀 있고, 실제 host submit은 여전히 previs 패키지의 host adapters에 따로 있다 | `production/bindings.py`, `previs_v2v/hosts/*` | production이 만든 정확한 Prepared packet과 실제 제출 payload가 갈라질 수 있다 |
| G12 | 완성된 previs 결과 클립 reuse는 `previs_import.evaluate`가 `ready/pending`만 판정하고 production 승인 흐름으로 연결되지 않는다 | `previs_v2v/previs_import.py` | 같은 컷을 또 생성하거나, 반대로 부적절한 결과를 조용히 재사용할 위험이 있다 |
| G13 | DES-93 모델 카드는 Higgsfield 카탈로그 네임스페이스지만, production `Capability`는 account/transport/model 단위의 호스트 실행 제원이다. 같은 base model이라도 Higgsfield/Flow/Dreamina/Newtake 구현과 파라미터가 다를 수 있다 | `references/model-cards/cards`, `production/models.Capability`, `references/host-recipes/*` | 카드만 보고 실행 가능 모델로 착각하거나, prompt grammar와 실제 host key/비용/제한이 어긋날 수 있다 |

### 1.3 현재 구현물의 처분

| 구성 요소 | 처분 | 이유/방식 |
|---|---|---|
| `scene_prompt_compile.py` | **확장해 정본으로 사용** | shot-level 씬 프롬프트·모델 카드·sync 검증은 유지하고, IR/asset catalog/production emit을 추가한다 |
| `references/model-cards/cards` + `families.yaml` | **유지·확장** | 제원 카드는 sync 정본. family에는 `previs_profile`와 edit prompt profile을 추가한다 |
| `cp2/prompt_assemble.py` | **레거시 호환/점진적 대체** | 음성·접합·키프레임·batch 계약 지식이 많다. 한 번에 삭제하지 않고 packaging 로직을 새 IR/emitter로 옮긴다 |
| `cp2/refplanner.py` + `refplan_check.py` | **유지** | reference ordering·slot budget·RP 검사는 production 계약의 핵심이다 |
| `previs_v2v/planner.py`, `plate.py`, `bundle.py` | **유지·보강** | plate와 QA는 그대로 사용하고, colour key/expanded excludes/scene-direction 연결을 추가한다 |
| `previs_v2v/gen_sidecar.py` | **대체 또는 emitter 내부화** | 현재 PV bridge 역할은 유지하되, 장기적으로는 같은 generation-unit emitter가 PV sidecar/refplan을 만든다 |
| `generation_manifest.py` | **수정** | batch packet이 normal+previs를 모두 포함하게 하고, unit별 model/host/compiled bytes를 freeze한다 |
| `production/bindings.py` | **수정** | target_model mismatch와 `previs_usage` 없는 previs clip을 차단한다 |
| `production/canvas_graph.py` | **수정** | per-node model과 `previs_usage` 기반 host intent mapping을 지원한다 |
| `previs_v2v/hosts/*` | **executor adapter로 재배치/재사용** | gflow/dreamina/newtake 지식은 재사용하되, production Prepared packet을 입력으로 받게 한다 |
| `prompt_batch_check.py`, `stage_gate.py`, `stage_bridge.py` | **유지·라우팅 추가** | 배치 검증과 게이트는 유지하고, previs 요청 문구/자동 배정을 추가한다 |
| `previs_import.py` | **연결** | 판정 로직은 유지하고 reuse approval bridge를 붙인다 |

## 2. 용어와 경계

| 용어 | 정의 | 소유 단계 |
|---|---|---|
| 컷(cut) | 보드 `index.csv`의 최소 서사/편집 단위 | 프리프로덕션 |
| 씬(scene) | 연속된 컷들의 창작 단위. 이 문서에서는 보통 GEN보다 큰 단위 | 프리프로덕션 |
| GEN / generation unit | 실제 유료 생성 1회를 준비하는 단위. 일반적으로 `VPR-nn`, previs 컷은 `PV-<cut>` | 프리→프로 경계 |
| plate | 카메라 경로·타이밍·피사체 위치/방향만 담은 회색/컬러 프록시 프리비즈 영상 | 프리프로덕션 |
| motion bundle | plate + 선택된 정지 참조 + 모션 프롬프트 + QA 증거의 동결 묶음 | 프리프로덕션 |
| guided generation | 생성형 모델이 plate를 video reference로 받아 카메라/모션을 따라가며 새 장면을 생성하는 방식 | production |
| motion transfer | edit/motion-control 모델이 plate를 source video로 받아 원본 움직임을 보존한 채 외형을 교체하는 방식 | production |
| production sidecar | `VPR-nn.map.json` 또는 `previs/<cut>/gen-map.json`. GMF compile-state가 읽는 구조화 계약 | 프리 산출, 프로 입력 |
| refplan | 각 참조의 delivery/role/imports/excludes/upload order를 정한 계약 | 프리 산출, 프로 입력 |
| Prepared packet | production이 오프라인으로 검증한 제출 요청. 실제 submit은 executor가 수행 | production |

핵심 경계는 변하지 않는다.

- **프리프로덕션은 plate와 입력 계약을 만든다.**
- **프로덕션은 그 계약을 사용해 생성한다.**
- **포스트프로덕션은 선택된 take를 편집·믹스한다.**
- 프로덕션은 프리가 승인하지 않은 에셋을 새로 만들거나, 계획된 참조를 임의로 빼거나, 프롬프트를 고치지 않는다.

## 3. 결정

> **D1. 씬 프롬프트의 정본은 DES-93 계열의 `scene_prompt_compile`이다.** 기존 `prompt_assemble`의 8블록 IR은 새 설계의 정본이 아니라 마이그레이션 대상으로 둔다.
>
> **D2. production 입력 계약의 정본은 계속 sidecar + refplan + GMF다.** 새 컴파일러는 반드시 production-compatible `.map.json`, `.refplan.json`, `batch.json`을 함께 출력한다. 출력하지 못하면 기존 파일을 `_stale`로 옮기지 않고 실패한다.
>
> **D3. previs 컷은 항상 단독 generation unit `PV-<cut>`이다.** 다중 컷 GEN에 섞지 않는다(PBG02 유지). plate가 입력으로 연결되지 않는 previs 생성은 기본적으로 금지다.
>
> **D4. previs 사용 방식은 둘로 분리한다.** `guided_generate`(plate는 motion/camera reference)와 `motion_transfer`(plate는 source video)는 서로 다른 프롬프트·호스트 매핑·검증 규칙을 갖는다. production mode는 당분간 둘 다 `video_edit`로 유지하되, `provider_params.previs_usage`로 구분한다.
>
> **D5. 모델 카드 제원과 실제 의미 검증을 분리한다.** `video_references.max`가 있어도 그 비디오를 카메라/모션 가이드로 따르는지는 `video_reference_semantics`와 `verified` 증거가 있어야 한다. 없으면 추정하지 않고 unsupported/미검증으로 보고한다.
>
> **D6. 유료 생성 전에는 QA4 + GMF + 크레딧 승인을 통과해야 한다.** 새 컴파일러가 아무리 좋아도 이 게이트를 우회하지 않는다.
>
> **D7. 현재 마이그레이션 slice에서는 opt-in이다.** 장기 정본은 `scene_prompt_compile`이지만, 아직 payload/provider-param 생성, host-specific binding, edit/guided previs profile, keyframe/FLF/sonic/narration parity가 없으므로 기존 프로젝트의 기본 writer를 바꾸지 않는다. opt-in 플래그가 없는 프로젝트는 `prompt_assemble`을 계속 사용한다.

## 4. 목표 end-to-end 흐름

```text
01_story/SCR.md + speech-timing
02_bible/*
04_board/index.csv + previs intent/CAM spec/extras
05_sheet refs/panels
06_prompt/scene-direction.json
references/model-cards/cards + families.yaml
        │
        ▼
[U1] generation unit partition
     - normal cuts → VPR-nn units
     - render_mode=previs_v2v cut → PV-<cut> unit
     - shared dialogue/cut coverage 검증
        │
        ▼
[U2] asset catalog resolution
     - ledger current asset@vN + sha256 + rights/consent
     - role/imports/excludes 후보 생성
        │
        ├── normal unit ───────────────────────────────┐
        │                                              ▼
        │                                   [P1] scene prompt writer
        │                                   모델 family grammar로
        │                                   FORMAT/CONTINUITY/REFS/
        │                                   CAST/SPACE/SHOTS/AUDIO 작성
        │
        └── previs unit ───────────────────────────────┐
                                                       ▼
                                            [P2] plate/bundle 확인
                                            plate sha256, fps, AR,
                                            duration, QA4(BN) 통과
                                                       │
                                           ┌───────────┴───────────┐
                                           ▼                       ▼
                                  guided_generate           motion_transfer
                                  full scene prompt +       edit-task prompt +
                                  previs role statement     source-video preservation
                                           │                       │
                                           └───────────┬───────────┘
                                                       ▼
[U3] production emit
     VPR/PV .md + .compiled.txt + production .map.json + .refplan.json + batch.json
        │
        ▼
[U4] QA4 + prompt/refplan/batch 검사
        │
        ▼
[U5] generation_manifest freeze
     GMF: exact prompt/map/refplan/asset bytes + PV units + scope_revision
        │
        ▼
[U6] credit report + user approval
        │
        ▼
[U7] compile-state → production State/Clip
        │
        ▼
[U8] prepare_request
     capability/authority/bindings/mode_reference_caps 검증
        │
        ▼
[U9] host executor
     Prepared packet → host-specific call envelope/CLI/MCP submit
        │
        ▼
[U10] observe/review/take/selection → handoff → post intake → timeline
```

## 5. 입력 소스와 소유권

| 입력 | 정본 | 필수성 | 소유 부서/단계 |
|---|---|---|---|
| 컷 시간·순서·대사 ID·render_mode·previs_ref | `04_board/index.csv` | 필수 | storyboard/director |
| 대사 원문·타이밍 | `01_story/SCR.md`의 `speech-timing` block과 `meta` | 대사 있으면 필수 | writer |
| 인물/의상/장소/소품 설명 | `02_bible/*.md` 또는 JSON 바이블 | 필요한 경우 필수 | bible/department |
| 연출 의도 | `06_prompt/scene-direction.json`의 `cuts`/`gens` | 필수 | director + prompt engineer |
| 카메라·동선 명세 | `04_board/previs/specs/<CAM>.json` + `.extras.json` | previs 컷 필수 | cinematographer/action director |
| 참조 이미지/영상/음성 | 원장 `ledger.json` current `asset@vN` + sha256 | 참조로 쓰는 모든 자산 | director(단일 writer) |
| 모델 제원 | `references/model-cards/cards/<id>.json` | 필수 | model sync |
| 모델 문법·규칙 | `references/model-cards/families.yaml` | 필수 | 사람 관리 |
| 실행 의미 검증 | `video_reference_semantics`/로컬 검증 기록 | previs 라우팅에 필수 | 사람 + 실제 pilot |

`scene-direction.json`은 최소한 아래를 유지한다.

```json
{
  "model": "seedance_2_6",
  "host": "newtake",
  "models": {"GEN-05": "happy_wan", "PV-S01-C03": "hf_mult_motion_control"},
  "resolution": "720p",
  "aspect": "16:9",
  "cuts": {"S01-C01": {"camera": "", "action": "", "performance": "", "sfx": ""}},
  "gens": {"GEN-01": {"handoff": "", "space": "", "end": "", "ban": "", "notes": []}},
  "no_lipsync": ["CHR-15"],
  "extra_cast": {"S01-C01": ["CHR-02"]}
}
```

previs 컷에는 같은 `cuts.<cut>` 필드가 들어가야 한다. 단지 motion transfer에서는 전체 씬 프롬프트가 아니라 edit-task 프롬프트의 beat/appearance/performance 입력으로 변환될 뿐이다.

## 6. Generation Unit IR (`generation-unit/1`)

새 컴파일러는 파일을 쓰기 전에 모든 생성 단위를 내부적으로 이 구조로 정규화한다. 디버깅·비교를 위해 `06_prompt/<unit>.unit.json`으로도 남길 수 있지만, production 정본은 여전히 map/refplan/GMF다.

```json
{
  "format": "generation-unit/1",
  "id": "PV-S01-C03",
  "source_gen": "GEN-01",
  "cuts": ["S01-C03"],
  "kind": "previs_motion_transfer",
  "generation_mode": "video_edit",
  "previs_usage": "source_edit",
  "prompt_card": "hf_mult_motion_control",
  "target_model": "hf_mult_motion_control",
  "host": "higgsfield",
  "duration_s": 5.0,
  "fps": 24,
  "aspect": "16:9",
  "resolution": "720p",
  "prompt": {"path": "06_prompt/PV-S01-C03.hf_mult_motion_control.compiled.txt"},
  "references": [
    {
      "asset": "REF-S01-C03-plate@v1",
      "role": "camera_motion",
      "modality": "video",
      "slot_index": 1,
      "imports": ["camera_motion", "composition", "pose", "action"],
      "excludes": ["identity", "face", "costume", "color", "lighting", "background", "material", "text"],
      "path": "04_board/previs/S01-C03/plate_S01-C03.mp4",
      "sha256": "…"
    },
    {
      "asset": "REF-CHR-01-front@v1",
      "role": "identity_ref",
      "modality": "image",
      "slot_index": 1,
      "imports": ["identity", "face"],
      "excludes": ["background", "pose", "composition", "text"],
      "path": "05_sheet/REF/REF-CHR-01-front.png",
      "sha256": "…"
    }
  ],
  "audio": {"audio_path": "separate", "dialogue_ids": ["D012"], "native_generation": false},
  "motion": {
    "class": "M2",
    "plate_asset": "REF-S01-C03-plate@v1",
    "bundle": "04_board/previs/S01-C03/motion-bundle.json",
    "conflict_priority": "plate_motion_then_visual_refs"
  },
  "provenance": {"compiler": "scene-prompt-compile/2", "card_sha256": "…", "families_sha256": "…"}
}
```

### 6.1 IR 불변 조건

1. 모든 보드 컷은 정확히 한 generation unit에 속한다.
2. `render_mode=previs_v2v` 컷은 항상 단독 unit이다.
3. unit의 모든 참조는 원장 current `asset@vN`과 sha256을 가진다. 파일 경로만 있는 참조는 production emit으로 진행할 수 없다.
4. previs unit은 plate 참조를 반드시 하나만 가진다. plate가 없거나 연결되지 않으면 `unsupported`로 차단한다. 명시적 사용자 degradation 승인이 있는 경우만 예외다.
5. previs unit의 `previs_usage`는 `motion_reference` 또는 `source_edit` 중 하나다. previs unit인데 없으면 host adapter가 임의 추론하지 못하게 prepare에서 차단한다. normal unit에는 이 필드를 두지 않는다.
6. 같은 unit 안에서 같은 모달리티/슬롯 인덱스를 중복 사용하지 않는다.
7. 대사가 generation audio로 만들어지는 경우라야 prompt에 대사 생성 지시를 넣는다. `separate`면 prompt에는 립싱크/발화 정보만 최소한으로 넣고 실제 음성 제작은 production Wave 2/post로 간다.

### 6.2 모델 identity와 host binding

모델 이름을 하나의 문자열로만 쓰지 않는다. 최소한 세 가지를 분리한다.

| 필드 | 의미 | 예시 |
|---|---|---|
| `prompt_card` | DES-93 카드/가족 문법을 고르는 카드 id | `hf_mult_motion_control`, `seedance_2_6` |
| `host` / `transport` | 실제 제출 경로. production `Capability.transport`과 같은 값으로 해석한다 | `higgsfield`, `gflow`, `dreamina`, `newtake` |
| `target_model` | 그 host에서 실제로 제출하는 exact model key. production `Capability.model`과 일치해야 한다 | `hf_mult_motion_control`, `omni-human-1.5`, host별 Seedance key |

`scene-direction.models`는 사용자가 고른 **의도 모델**로 보고, 우선 `prompt_card`로 해석한다. emitter는 `model_bindings`(또는 host recipe/facts)에서 `(prompt_card, host) -> target_model`을 찾는다. binding이 없으면 같은 이름의 다른 모델로 추정하지 않고 compile error다.

```yaml
# references/model-bindings.yaml (새 정본 후보)
- prompt_card: hf_mult_motion_control
  host: higgsfield
  target_model: hf_mult_motion_control
  status: unverified
- prompt_card: seedance_2_6
  host: newtake
  target_model: <newtake exact key>
  status: unverified
- prompt_card: seedance_2_6
  host: gflow
  target_model: <gflow exact key>
  status: unsupported   # 현재 gflow registry에 Seedance가 없으면 이렇게 명시
```

이 binding은 prompt 카드가 실제 실행 capability를 대신하지 않게 한다. 예를 들어 Higgsfield 카드에 `video_references.max=10`이 있어도 gflow endpoint가 이미지 5장까지만 받으면 production cap은 5다. 반대로 Higgsfield 카드가 49장을 허용해도 Newtake/Dreamina 구현이 더 적게 받으면 그 값이 실제 cap이다. 따라서 freeze/RP/QA는 항상 **host-specific capability**를 사용하고, 카드 값은 그 capability의 상한 후보 또는 문법 근거로만 쓴다.

## 7. 씬/컷 분할과 previs 라우팅

### 7.1 unit partition 알고리즘

1. 보드 행을 `t_start` 순으로 정렬한다.
2. previs 컷을 먼저 분리한다. 각 행은 `PV-<cut>` unit이다.
3. 남은 normal 컷은 기존 board `gen` 열과 연속성을 기준으로 묶되, 모델 최대 길이를 넘으면 컷 경계에서만 나눈다.
4. 같은 대사가 걸친 컷은 생성 오디오 기준으로 나누지 않는다. 다만 previs 단독 unit 때문에 시각 생성은 나뉠 수밖에 없으면, 그 대사의 `audio_owner`를 post로 정하고 관련 컷 모두 `cut_audio_path=separate`로 만든다. 이 경우 어느 generation prompt도 그 대사를 실제로 말하게 하지 않는다.
5. normal unit은 기존 paradigm router(`t2v/i2v/flf2v/keyframe_multi/r2v`)를 계속 사용할 수 있다. 단, scene compiler는 그 결정을 소비할 뿐 새로 추론하지 않는다.
6. previs unit은 아래 라우팅 표를 따른다.

### 7.2 previs 라우팅 표

| 조건 | kind | production mode | plate 역할 | 프롬프트 | 기본 오디오 |
|---|---|---|---|---|---|
| 모델이 edit/motion-control 계열이고 source video 의미가 검증됨 (`hf_mult_motion_control`, `kling3_0_motion_control` 등) | `previs_motion_transfer` | `video_edit` | source video | edit-task prompt | `separate` |
| 생성형 모델이 video reference를 받고, 그 참조가 camera/motion 가이드로 해석된다는 증거가 있음 (`seedance`, `magi`, `happy_wan` 등 단 실제 검증 필요) | `previs_guided_generate` | `video_edit` | motion/camera reference | full scene prompt + previs role block | v1은 `separate`; 검증 후 native opt-in |
| video reference 입력은 있으나 의미가 unknown/unverified | `unsupported` | — | — | — | — |
| video reference 입력이 없음 | `unsupported` 또는 명시적 degradation | normal mode | 연결 안 됨 | camera text fallback | 기존 정책 |

중요: `seedance_2_6` 등의 카드에 `video_references.max`가 있어도 그것만으로 `previs_guided_generate`가 되지는 않는다. 카드에는 “몇 개 넣을 수 있는가”가 있고, 우리가 필요한 것은 “그 비디오를 카메라/타이밍/피사체 동선의 조건으로 쓰는가”다. 이 의미는 family/profile의 `video_reference_semantics`와 실제 pilot으로 확인한다.

### 7.3 길이 제한

- plate 최소 길이는 기존 `MIN_CLIP_S=3.0`을 유지한다.
- 모델 최대 길이보다 긴 컷은 `plate.plan_segments`가 split plan을 보고한다. 그러나 컷을 실제로 나누는 결정은 생성기가 아니라 보드/콘티 소유자다. 연속성과 접합을 모르는 채 자동으로 쪼개지 않는다.
- edit 모델이 source duration 상속형이면 output duration을 별도로 주지 않고 plate duration을 검증한다. Genjutsu의 duration/AR 파라미터는 현재 카드에 없으므로 이를 임의로 만들지 않는다.

### 7.4 video-reference capability evidence schema

모델 카드의 raw spec과 별도로, previs 라우팅에는 아래 필드를 가진 capability row가 필요하다. 이 표는 아직 검증 데이터가 아니라 **검증해야 할 스키마와 초기 후보**다.

```yaml
- model: hf_mult_motion_control
  video_reference_semantics: edit_source        # edit_source | guided_reference | transform_only | unknown
  evidence_level: higgsfield_catalog            # vendor_spec | higgsfield_catalog | creator_report | local_verified | unverified
  source_video_required: true
  max_video_refs: 1
  max_image_refs: 49
  source_duration_policy: inherits_source       # fixed | inherits_source | bounded_output | unknown
  max_source_duration_s: 30                     # research conflict 있음: 반드시 실측
  output_resolution: [480p, 720p, 1080p]
  reference_order_semantics: modality_namespaces # modality_namespaces | left_order | unknown
  prompt_limit_chars: null
  native_audio: unknown
  credit_cost: unknown
  verified: false
```

초기 후보를 현재 카드와 조사 메모 기준으로 정리하면 다음과 같다. **전부 실제 생성 검증 전이다.** 2026-12-25 구현 ruling에서는 `edit_source`에 한해 direct vendor/catalog schema가 source-video 의무와 reference 입출력 계약을 직접 증명하는 경우 offline production artifact compile/freeze 근거로 쓸 수 있다. 이 경우에도 row는 `verified=false`를 유지하며, live submit 가능성·출력 품질·카메라 조건 효과를 실측했다고 보고하지 않는다.

| model | 카드상 video/image refs | 카드상 duration | 후보 semantics | 상태 |
|---|---:|---|---|---|
| `hf_mult_motion_control` | 1 / 49 | 카드 없음 | `edit_source` | Genjutsu 조사상 source video 필수. duration·audio·cost 실측 필요 |
| `hf_mult_motion_control_flash` | 1 / 10 | 출력 ≤15s라는 조사 메모 | `edit_source` | Lite 제한과 블로그 기술이 충돌. 실측 필요 |
| `kling3_0_motion_control` | 1 / 1 | 카드 없음 | `edit_source` | image 1장뿐이라 복잡한 씬은 부적합일 수 있음 |
| `seedance_2_6` | 10 / 30 | 4–30s | `guided_reference` 후보 | video refs가 camera/motion conditioning인지 실측 필요 |
| `seedance_2_6_flash` | 5 / 10 | 4–30s | `guided_reference` 후보 | 동일 |
| `happy_wan` / `happy_wan_prime` | 10 / 50 | 2–45s | `guided_reference` 후보 | Newtake `happywan`은 2026-12-25 W25 1컷 합성 pilot에서 narrow local evidence 확보. 단 ordering/cost는 미해결 |
| `magi_2` | 5 / 10 | 4–30s | `guided_reference` 후보 | previs 결함을 메운다는 제작자 보고. 실제 재현 필요 |
| `muse_video_2_0` | 5 / 20 | 4–30s | `guided_reference` 후보 | previs 시 카메라 서술 생략 규칙 확인 필요 |
| `wan3_0` / `wan3_0_prime` | 5 / 10 | 1–30s | `guided_reference` 후보 | coarse-blockout 문구 사례 있음. 실측 필요 |
| `kling4_0` | 5 / 10 | 3–30s | unknown | video reference 의미 불명. 추정 금지 |
| gflow omni류 | host endpoint 최대 5 image refs + source video | 모델별 3–15s 등 | `edit_source`/guided 불명 | 현재 adapter는 있지만 semantic과 모델명 해석을 facts로 고정해야 함 |

`verified=false`인 guided/unknown row는 planner가 “가능”으로 표시하지 않고 `unsupported_unverified`로 보고한다. `edit_source`라도 `creator_report`/`unverified` 증거만 있으면 차단한다. 실제 low-cost pilot을 통과한 row만 `local_verified`로 올린다.

## 8. 영상 프롬프트 생성 설계

### 8.1 normal scene prompt

normal unit은 현재 DES-93의 block 구조를 유지한다.

```text
[FORMAT]
[CONTINUITY IN]
[REFERENCE ROLES]
[CAST LOCK]
[SPACE & LIGHT]
[SHOTS]
[END FRAME]
[AUDIO]
[DO NOT]
```

필수 성질:

1. 모든 컷이 정확히 한 SHOT 또는 명시적 sub-shot에 포함된다.
2. 모든 대사는 `SCR.md` `speech-timing` 원문과 정확히 한 번만 일치한다.
3. 짧은 컷은 앞 SHOT에 묶되 컷 ID와 시간 경계를 숨기지 않는다.
4. 참조 이미지는 태그 번호와 역할 문장이 정확히 대응한다.
5. family writer의 tag/dialogue/sfx 문법을 사용한다.
6. 모델 카드와 family rule 위반은 block, 창작자 경험 규칙은 warn이다.
7. `AUDIO`에는 BGM 금지를 항상 포함한다. BGM/OST는 post 또는 production audio Wave 2의 소유다.

normal/previs 공통으로 사용하는 참조 역할의 기본 의미는 아래와 같다. 실제 imports/excludes는 unit kind와 충돌 규칙에 따라 emitter가 결정한다.

| role | modality | normal unit에서의 용도 | previs unit에서의 용도 |
|---|---|---|---|
| `identity_ref` | image | 얼굴·정체성·체형 고정 | 동일. plate에서 identity를 가져오지 못하게 한다 |
| `costume_ref` | image | 의상·재질 고정 | 동일. plate의 프록시 형태/색과 분리한다 |
| `location_ref`/`set_ref` | image | 공간 구조·조명·색감 고정 | 공간의 시각적 외형만 제공. 카메라/구도는 plate가 우선 |
| `prop_state` | image | 소품 형태와 상태 고정 | 동일 |
| `storyboard_ref`/`start_continuity` | image | 시작 구도·스타일·연속성 | plate와 충돌하지 않는 범위로 제한하거나 생략 |
| `first_frame`/`last_frame`/`keyframe_ref` | image | i2v/flf2v/keyframe 생성 조건 | previs plate가 이미 temporal conditioning이면 중복 사용 여부를 모델별로 검증 |
| `camera_motion` | video | 보드 `motion_ref`가 있으면 참조 동작 영상 | **plate의 기본 role**. video slot 1 |
| `voice_sample`/`speech_video` | audio/video | native/hybrid speech의 화자 음성 고정 | v1 previs는 `separate`라 보통 사용하지 않음. native opt-in 시에만 추가 |
| `audio_ref`/`music_rhythm_ref` | audio | 승인된 리듬/분위기 참조. BGM 자체는 post 소유 | 동일하게 제한적으로만 사용 |

`voice_sample`/`speech_video`는 sidecar의 일반 `references[]`가 아니라 `voice_references` 계약으로 선언하고, RP6이 refplan의 voice rows와 대조한다. 따라서 emitter는 음성 참조를 일반 visual refs와 같은 배열에 섞지 않는다.

### 8.2 previs guided generation prompt

`guided_generate`는 normal scene prompt를 버리지 않는다. 장면의 사건·대사·연기·공간은 여전히 필요하다. 여기에 previs 역할 블록을 추가하고, 모델 family별로 카메라/타이밍 서술 중복을 조정한다.

공통 블록 예시:

```text
[PREVIS VIDEO ROLE]
<<<video_1>>> is a coarse-blockout reference. Follow it exactly for camera position,
camera movement, lens perspective, timing, subject placement, size in frame, facing direction
and when each subject moves. Do not copy how it looks.
Colour key: the red capsule is @Image1 (<character name>); the blue block is @Image4 (<location/prop>).
No coloured block, grey blockout geometry, checker floor, stripe or facing dot may appear in the result.
```

family별 차이:

| family/profile | 카메라·타이밍 텍스트 정책 | 근거/주의 |
|---|---|---|
| `seedance25` | previs 역할 문장 + 사건별 행동은 유지. 카메라는 중복 서술하더라도 모순되지 않게 한 줄 요약만 허용 | 제작자 경험상 Seedance는 previs 결함까지 충실히 따라가므로 plate 품질이 중요 |
| `magi`/`muse` | previs가 있으면 카메라 무브와 타이밍을 다시 서술하지 않는 것을 기본값으로 한다 | 조사 보고서의 벤더 스킬 권장 |
| `happy_wan`/`wan3` | coarse-blockout 문장과 colour key를 유지. 액션/재질/물리는 텍스트로 보강 | Wan/Seedance 계열 조사 예시 |
| `kling` | 카드가 video reference를 지원하는 경우에만. `@Video1` 문법 사용. 지원하지 않는 모델은 unsupported | Kling 4.5처럼 비디오 참조가 없는 모델 존재 |
| unknown/unverified | 차단 | 추정 금지 |

`families.yaml`에는 이를 위해 family별 `previs_profile`을 추가한다.

```yaml
previs_profile:
  video_tag: '<<<video_1>>>'
  image_tag_style: '@Image{n}'
  camera_text_policy: omit_when_video_ref   # omit_when_video_ref | concise | full
  needs_colour_key: true
  forbidden_words: [Blender, render, mannequin, placeholder]
  blockout_negative_required: true
  verified: false
```

### 8.3 previs motion transfer/edit prompt

`motion_transfer`는 full scene prompt가 아니다. plate는 “참고 영상”이 아니라 **편집 원본**이므로, 프롬프트는 원본 보존과 교체 범위를 잠그는 edit-task prompt다.

복잡한 경우의 정규 블록:

```text
TASK
Edit <<<video_1>>>. Replace every grey proxy/blockout subject and environment with the referenced characters,
wardrobe, props and location. Preserve the source video exactly.

ACTIVE REFERENCES
@Image 1 is the identity/face reference for <character>. Use it only for identity and face.
@Image 2 is the costume reference for <character>. Use it only for wardrobe and material.
@Image 3 is the location reference. Use it only for architecture, lighting and palette.

SOURCE VIDEO
Everything else stays exactly as in <<<video_1>>>: body movement, positions, facing, camera movement,
framing, cuts, timing and rhythm. Do not copy the grey proxy look.

BEAT GUIDE
0.0–2.4s: <what happens in the plate, from scene-direction/CAM spec>.
2.4–5.0s: <next beat>.

SETTING
<grounding, scale, lighting, atmosphere from scene-direction and bible>.

EXPRESSION / PERFORMANCE
<performance notes, only when visible in the shot>.

AUDIO
Generate no new music or dialogue. Any generated audio will be discarded; final speech and mix are separate.
```

짧은 프롬프트가 더 안전한 모델이면 6블록을 압축할 수 있지만, 아래 네 가지는 절대 생략하지 않는다.

1. source video를 정확히 따른다는 문장
2. 회색/블록아웃 외형을 복사하지 않는다는 문장
3. 각 이미지 참조의 단일 역할
4. 인물·사물 추가 금지

`edit` family는 normal scene prompt 기준으로 계속 `compilable: false`일 수 있다. 대신 별도 `edit_prompt_profile`을 둔다. “씬 프롬프트를 만들 수 없다”와 “edit prompt를 만들 수 없다”를 구분한다.

### 8.4 참조 역할과 충돌 우선순위

previs unit에서 충돌 규칙은 고정한다.

| 속성 | 1순위 | 2순위 | 비고 |
|---|---|---|---|
| 카메라 경로/렌즈/타이밍 | plate | 없음 | 텍스트가 plate와 충돌하면 안 된다 |
| 피사체 위치·크기·방향·동선 | plate | scene-direction | plate가 정본 |
| 얼굴/정체성 | identity reference | bible text | plate 금지 |
| 의상/재질 | costume reference | bible text | plate 금지 |
| 공간 구조/조명/색감 | location/set reference | scene-direction/bible | plate 금지 |
| 구도/시작 상태 | plate | storyboard panel | panel이 plate를 뒤집지 못한다 |
| 스타일/분위기 | lookdev/bible + refs | scene-direction | plate 색은 프록시일 뿐 |

따라서 plate의 기본 refplan 선언은 다음으로 확장한다.

```json
{
  "role": "camera_motion",
  "imports": ["camera_motion", "composition", "pose", "action"],
  "excludes": ["identity", "face", "costume", "color", "lighting", "background", "material", "text"]
}
```

스토리보드 패널은 normal unit에서는 composition/pose/camera를 안내할 수 있지만, previs unit에서는 plate와 충돌하지 않도록 visual/style/조명 보조로 제한하거나 아예 올리지 않는다. 올리는 경우 prompt에 “camera/timing conflicts are resolved in favour of the video reference”를 명시한다.

### 8.5 colour key 설계

현재 plate spec은 subject/object의 `color_rgba`를 지원하지만, prompt가 사람에게 읽히는 색 이름과 매핑하는 계약은 없다. 다음을 추가한다.

1. CAM spec 작성기는 주체별 색을 고정 팔레트에서 배정한다: red, blue, green, yellow, magenta, cyan, orange, white, black.
2. `plate_meta.json`에 `colour_key`를 기록한다.
3. bundle은 colour key를 identity/location/prop reference와 연결한다.
4. prompt writer는 `<색> <도형> is <image tag>` 문장을 만든다.
5. 색이 9개를 넘으면 plate를 나누거나 텍스트 anchor로 강등하고, 조용히 색을 재사용하지 않는다.

## 9. 프리비즈 제작·검증·연결

### 9.1 프리 단계

1. `previs_planner`가 CAM spec/extras/previs-intent를 읽고 M0–M4와 verdict를 기록한다.
2. M1/M2/M4는 previs 후보, M3는 `accepted_risk` 없이는 i2v/fallback 권고, M0는 not_needed다.
3. cinematographer/action director가 CAM spec과 extras를 확정한다.
4. `plate` 단계는 BoneDry/Blender/Three.js 엔진으로 plate를 렌더링하고 fps/aspect/duration/no-audio/provenance를 검증한다.
5. plate는 원장에 `REF-<cut>-plate`로 등록된다. 등록 전에는 번들을 만들 수 없다.
6. `bundle` 단계는 plate sha256, 참조 후보, motion class, prompt, dropped refs, accepted_risk를 `motion-bundle.json`에 고정한다.
7. QA4(BN01–BN12)가 통과해야만 production emit/freeze로 진행한다.

### 9.2 bundle 입력 자동화

현재 `bundle-input.json`의 `subjects`와 `appearance`는 사람이 쓴다. 이는 유지하되, 새 컴파일러는 이 파일을 중복 정본으로 두지 않는다.

- `subjects`의 id/action/facing은 scene-direction과 CAM spec의 초안을 사람이 검토한 값이어야 한다.
- `appearance`는 bible/lookdev의 승인 문장을 참조한다.
- 새 IR은 bundle의 내용을 읽되, 캐릭터/의상/장소 설명을 다시 발명하지 않고 같은 asset catalog를 사용한다.

장기적으로는 `bundle-input.json`을 `scene-direction.json`의 previs section으로 흡수한다. 단기적으로는 기존 QA를 깨지 않기 위해 양쪽을 읽고 불일치를 차단한다.

### 9.3 production 연결

previs unit의 refplan은 최소한 아래 순서를 지킨다.

1. video slot 1: plate (`camera_motion`)
2. image slots: identity → costume → location/set → prop → panel/style/environment
3. audio slots: voice sample/speech video가 있는 경우만. v1 previs는 보통 사용하지 않는다

`uploads`는 이 순서를 그대로 고정한다. host executor는 순서를 바꾸지 않는다. 모델 태그는 모달리티별 네임스페이스를 따른다. 예를 들어 Genjutsu에서는 video가 `<<<video_1>>>`, image가 `@Image 1` 또는 카드/프로파일이 정한 형태다. 이미지 슬롯 수와 비디오 슬롯 수를 합쳐 하나의 번호로 추정하지 않는다.

## 10. production-compatible emit 계약

새 컴파일러는 내부 IR에서 다음 파일을 만든다. normal unit 예시는 `VPR-01`, previs unit 예시는 `PV-S01-C03`이다.

| 파일 | 역할 | 비고 |
|---|---|---|
| `06_prompt/VPR-01.md` | 사람 검토용 프롬프트 문서 | 참조 순서와 프롬프트 포함 |
| `06_prompt/VPR-01.<model>.compiled.txt` | 실제 제출 프롬프트 바이트 | GMF가 sha256 고정 |
| `06_prompt/VPR-01.map.json` | production sidecar | 기존 schema 유지 |
| `06_prompt/VPR-01.refplan.json` | reference plan | RP 검사 대상 |
| `06_prompt/PV-<cut>.md` / `.compiled.txt` / `.map.json` / `.refplan.json` | previs production 입력 | 기존 `04_board/previs/<cut>/gen-*`과의 호환은 §14 참조 |
| `06_prompt/batch.json` | freeze 입력 packet 목록 | normal+previs 모두 포함 |

### 10.1 production sidecar 필수 필드

```json
{
  "gen": "PV-S01-C03",
  "generation_mode": "video_edit",
  "duration_s": 5.0,
  "aspect": "16:9",
  "audio_path": "separate",
  "shots": [
    {"cut": "S01-C03", "t": [0, 5.0], "cut_audio_path": "separate", "has_speech": true,
     "segments": [{"seg": "S01-C03.b1", "t": [0, 5.0], "dialogue": ["D012"], "speaker": "CHR-01", "onscreen": true}]}
  ],
  "references": [
    {"ref": "REF-S01-C03-plate@v1", "asset": "REF-S01-C03-plate@v1", "role": "camera_motion",
     "slot_index": 1, "imports": ["camera_motion", "composition", "pose", "action"],
     "excludes": ["identity", "face", "costume", "color", "lighting", "background", "material", "text"]},
    {"ref": "REF-CHR-01-front@v1", "asset": "REF-CHR-01-front@v1", "role": "identity_ref",
     "slot_index": 1, "imports": ["identity", "face"],
     "excludes": ["background", "pose", "composition", "text"]}
  ],
  "voice_references": {},
  "previs_bundle": "04_board/previs/S01-C03/motion-bundle.json",
  "previs_usage": "source_edit",
  "prompt_card": "hf_mult_motion_control",
  "target_model": "hf_mult_motion_control",
  "host": "higgsfield",
  "motion_class": "M2"
}
```

`references`는 두 가지를 함께 담는다. ① predecessor clip 연결(`attach: prev_tail`/`prev_ref`/`prev_tail_video`)과 ② refplan이 전달하는 design asset 선언이다. plate는 predecessor take가 아니므로 `attach` 없는 design asset 선언으로 들어간다. `compile_state`는 predecessor attachment만 `Clip.references`로 변환하지만, RP6은 sidecar `references`와 refplan `elements`의 design asset 집합·role·imports·excludes가 정확히 일치할 것을 요구한다. 따라서 production emitter는 둘을 같은 IR에서 생성해야 하며, 어느 한쪽에만 참조를 적으면 안 된다.

### 10.2 refplan 필수 성질

1. `delivery: reference`인 모든 row는 `asset`, `role`, `imports`, `excludes`, `slot_index`를 가진다.
2. plate는 `role: camera_motion`, video slot 1이다.
3. `slot_budget`은 모달리티별 계획 사용량을 정확히 담고, 검증된 모델 capability cap을 넘지 않아야 한다.
4. `uploads`는 제출 순서를 고정한다.
5. 제외된 참조는 `dropped`와 `delivered_as`를 남기거나 refplan에 없으면 안 된다. 조용한 누락 금지.
6. `panel_plan`은 previs unit에서도 남긴다. plate가 framing을 잠그므로 panel을 올리지 않은 이유를 `not_applicable`로 명시할 수 있다.

### 10.3 stale 정책

현재 `write_outputs`는 keep 목록에 없는 `VPR-nn*`을 `_stale`로 옮긴다. 이는 위험하다. 새 정책:

1. 새 map/refplan/batch를 모두 쓰는 데 성공하기 전에는 어떤 기존 production artifact도 이동하지 않는다.
2. `.refplan.json`이 아직 없는 transitional compiler는 stale sweep을 하지 않는다.
3. stale sweep은 같은 unit id의 **완전한 replacement set**이 만들어진 후에만 수행한다.
4. `batch.json`은 점진적으로 수정하지 않고 매번 전체 compile에서 결정론적으로 다시 쓴다.

## 11. GMF·production State 연결

### 11.1 freeze 입력

`batch.json`은 normal과 previs를 모두 포함한다.

```json
{
  "batch_id": "project",
  "index": "04_board/index.csv",
  "runtime_s": "30",
  "target_model": "seedance_2_6",
  "target_host": "newtake",
  "packets": [
    {"gen": "GEN-01", "prompt": "06_prompt/VPR-01.md", "map": "06_prompt/VPR-01.map.json", "refplan": "06_prompt/VPR-01.refplan.json", "compiled_txt": "06_prompt/VPR-01.seedance_2_6.compiled.txt", "prompt_card": "seedance_2_6", "target_model": "<newtake exact key>", "host": "newtake"},
    {"gen": "PV-S01-C03", "prompt": "06_prompt/PV-S01-C03.md", "map": "06_prompt/PV-S01-C03.map.json", "refplan": "06_prompt/PV-S01-C03.refplan.json", "compiled_txt": "06_prompt/PV-S01-C03.hf_mult_motion_control.compiled.txt", "prompt_card": "hf_mult_motion_control", "target_model": "hf_mult_motion_control", "host": "higgsfield"}
  ]
}
```

`freeze`는 더 이상 previs만 따로 `_previs_gens`로 합성하지 않아도 되게 만드는 것이 목표다. migration 동안은 두 경로를 모두 지원하되, 최종적으로는 batch packet 목록이 유일한 입력이어야 한다. 그래야 normal/previs가 같은 QA·해시·asset freeze 규칙을 지나간다.

migration 중에는 같은 `PV-<cut>`이 batch packet과 `_previs_gens` 양쪽에 들어가는 것을 허용하지 않는다. `freeze`는 GEN id 중복을 hard error로 거부해야 한다. 장기 목표 상태에서는 `_previs_gens`의 독자 합성을 제거하고, previs bundle QA 통과 여부는 batch packet을 만들기 전의 stage gate와 freeze 내부 검사가 같은 증거 파일로 확인한다.

### 11.2 compile-state 요구사항

`compile_state`는 각 GEN/PV를 production Clip으로 변환한다. 이번 설계에서 반드시 보강할 것:

1. `target_model`을 `provider_params.target_model`에 넣는다.
2. `host`를 `provider_params.host`에 넣고, production prepare에서는 이를 `Capability.transport`과 대조한다.
3. `prompt_card`와 binding evidence를 `provider_params.prompt_card`/`provider_params.model_binding`에 넣는다.
4. `previs_usage`를 그대로 유지한다.
5. `generation_mode`와 `Capability.mode` 불일치는 prepare에서 차단한다(일부는 이미 있음).
6. `provider_params.target_model`과 `Capability.model` 불일치도 prepare에서 차단한다.
7. reference ordering과 modality count는 refplan 기준 그대로 bindings와 대조한다.

### 11.3 mixed-model 배치

한 프로젝트가 normal scene에는 Seedance를, previs motion transfer에는 Genjutsu를 쓰는 것을 정상 경로로 지원한다. 따라서 batch 전체 `target_model`은 display/default일 뿐이고, unit별 model이 정본이다.

- batch-level model이 있어도 unit-level model이 우선한다.
- unit-level model이 없으면 batch-level을 쓴다.
- 둘 다 없으면 generic으로 추정하지 않고 compile error다.

## 12. production 실행 설계

production core는 지금처럼 offline prepare를 유지한다. 새로 필요한 것은 Prepared packet을 실제 host로 옮기는 **단일 executor seam**이다.

```text
production prepare_request(state, clip_id, capability, authority, bindings)
        │  prepared request_hash + prompt bytes + ordered bindings + provider_params
        ▼
production_executor.prepare_host_call(prepared, host_profile)
        │  host별 exact payload 생성, bytes/순서/hash 대조
        ▼
user credit/upload approval 확인
        ▼
host executor submit (gflow CLI / dreamina CLI / Newtake MCP / Higgsfield adapter)
        │  receipt + native ids + output locator
        ▼
observe output bytes → hash/probe → attempt/take evidence
        ▼
review/QA → selection → handoff → post intake
```

### 12.1 executor가 지켜야 할 규칙

1. executor는 prompt를 다시 쓰지 않는다. Prepared packet의 prompt 바이트만 사용한다.
2. 참조 파일은 Prepared binding 순서와 sha256을 그대로 사용한다.
3. native reference id가 필요하면 업로드 receipt를 Binding으로 먼저 기록하고, submit payload의 id 순서가 그것과 정확히 일치해야 한다.
4. `previs_usage=motion_reference`와 `source_edit`는 host별로 다르게 매핑한다.
5. submit 실패/응답 손실 시에는 같은 idempotency key와 원래 요청을 조회한다. 새 key로 재생성하지 않는다.
6. 결과 파일이 생겨도 probe/hash/사람 또는 기계 QA 전에는 accepted take로 간주하지 않는다.

### 12.2 host 매핑 원칙

| host | guided_generate | motion_transfer | 현재 상태 |
|---|---|---|---|
| gflow | 미정. omni video edit이 guided generation인지 source edit인지 실제 검증 필요 | `gflow video edit` 어댑터 있음 | 실행 가능하지만 모델/참조 5장 제한 |
| dreamina | `m2v`/reference 매핑 후보. 실제 CLI 스키마 검증 필요 | video_edit → m2v로 매핑하는 어댑터 있음 | 실전 검증 필요 |
| Newtake | `intent=reference` 후보 | `intent=edit` 또는 native Switch 후보. generic edit과 Switch는 다름 | envelope만 생성, MCP dispatch 필요 |
| Higgsfield | 생성형 video reference 모델 사용 가능성 | Genjutsu/Kling Motion Control | 전용 adapter 없음. 이번 설계의 주요 추가 후보 |

`video_edit`라는 내부 모드만 보고 host intent를 정하면 안 된다. 예를 들어 Newtake에서 guided generation은 `reference`가 맞을 수 있고, motion transfer는 `edit` 또는 별도 Switch가 맞을 수 있다. 따라서 어댑터 입력에는 반드시 `previs_usage`가 있어야 한다.

## 13. QA와 게이트

### 13.1 무료 프리 게이트

| 게이트 | 검사 |
|---|---|
| plate 검사 | fps/aspect/duration/no-audio/provenance, PLT01–PLT04 |
| bundle 검사 | BN01–BN12, plate sha256, refs sha256, prompt lint, accepted risk |
| scene compile 검사 | 모델 카드 제원, family rules, 컷/대사 sync, reference caps |
| RP 검사 | delivery/role/imports/excludes/upload order/원장 해시 |
| batch 검사 | 모든 보드 컷 정확히 1 unit, previs 컷 누락 없음, mixed audio 정책 |
| GMF freeze | prompt/map/refplan/asset bytes 동결, credit binding 준비 |

### 13.2 유료 생성 전 게이트

1. host adapter `validate` 통과
2. mode/reference caps 통과
3. 업로드 권한과 인물/음성 consent 확인
4. 크레딧 report와 GMF sha256 일치
5. 사용자 승인 원문 기록
6. prepared request hash와 host payload hash 일치

### 13.3 생성 후 QA

| QA | 내용 |
|---|---|
| 파일 검증 | output bytes 존재, sha256, duration/fps/AR/codec probe |
| motion QA | plate와 결과의 카메라 경로/타이밍 비교. 기존 camera_match 사용 |
| identity QA | 얼굴/정체성이 identity reference와 일치하는가 |
| costume/location QA | 의상/장소/소품이 지정 참조에서 왔는가 |
| blockout leak QA | grey blockout, stripe, checker floor, facing dot, capsule 형태가 남았는가 |
| sync QA | guided/native audio를 쓰는 경우 대사 sync. v1 previs separate면 생성 오디오는 사용하지 않는다 |
| continuity QA | 앞뒤 컷 join/end frame/start frame 계약 |
| 사람 시각 QA | 자동 PASS가 없으면 필수. 증거 파일/비교 이미지 필요 |

#### 13.3.1 previs generation QA report 계약(W20 구현)

`origin="generated"`인 previs take는 production `Review.previs_qa`에 `previs-generation-qa/1` report를 pin하지 않으면 accept할 수 없다. report schema와 validator의 정본은 `video-production-skills/production/previs_qa.py`이고, offline builder는 `scripts/previs_generation_qa.py`다. report는 다음을 exact hash/identity로 묶는다.

- clip id, take id, take asset sha256
- 원래 `Prepared.request_hash`와 plate asset sha256
- 실제 decoded probe(duration/fps/resolution/audio/codec 증거)
- plate 대비 camera/motion 비교 결과와 hash-bound comparison image
- 사람 시각 verdict(`PASS`/`REVIEW`/`FAIL`), 사람 시각 evidence pin, reference role에서 파생된 exact visual checklist

`ACCEPTED`와 `CONDITIONAL` production 결정은 사람 시각 verdict `PASS`와 모든 필수 checklist `true`를 요구한다. `REVIEW`는 미완료 상태이므로 최종 accept/reject 결정의 근거가 될 수 없다. camera match와 blockout/identity 관련 기계 지표는 auxiliary evidence이며, 단독 semantic approval이 아니다. 사람 시각 evidence는 comparison image를 reuse할 수 있지만 반드시 hash-bound pin이어야 한다. builder의 report/comparison 출력 경로는 서로 달라야 하며 prepared/take/evidence 입력 artifact를 덮어쓸 수 없다.

이 enforcement는 원격 생성 attempt가 있는 generated take에만 적용한다. `approved_reuse`는 originating `Prepared` request hash가 없으므로 같은 report를 강제하지 않고, 기존 explicit reuse grant와 W21 reuse approval bridge가 담당한다. previs라는 이유만으로 production handoff/post intake의 일반 검수 계약을 우회하지 않는다.

### 13.4 post 게이트

선택된 take는 일반 클립과 동일하게 handoff → post intake로 간다. previs라고 해서 별도 사이드 채널로 가지 않는다. speech/SFX/BGM이 `separate`인 컷은 post가 대사·음향을 합성/믹스한다.

## 14. 호환과 마이그레이션

### 14.1 기존 `04_board/previs/<cut>/gen-map.json` 경로

현재 DES-60 구현은 previs 폴더에 `gen-map.json`/`gen-refplan.json`을 쓴다. 새 설계의 정본은 `06_prompt/PV-<cut>.map.json`/`PV-<cut>.refplan.json`이다. 바로 바꾸면 기존 테스트와 재개 프로젝트가 깨지므로 두 단계로 간다.

1. **M1 호환기:** 새 컴파일러가 `06_prompt` 정본을 쓰고, previs 폴더에는 pointer 또는 동일 바이트 사본을 둔다. `generation_manifest`는 둘 중 하나를 읽되 해시가 다르면 차단한다.
2. **M2 정리기:** freeze/compile-state/canvas가 `06_prompt`만 읽게 한 뒤 previs 폴더 사본을 폐기한다. plate/bundle evidence만 previs 폴더에 남긴다.

### 14.2 legacy 프로젝트

- 기존 `prompt_assemble` 프로젝트는 그대로 열 수 있어야 한다.
- 새 compile을 한 번 실행하면 legacy VPR은 replacement set이 완성된 unit만 교체한다.
- legacy `previs-v2v-manifest.json`이 있는 컷은 `previs_import.evaluate`로 reuse 후보를 판정한다.
- 자동 reuse는 금지다. `ready`라도 사용자 승인 후 명시적 grant가 있어야 한다.

### 14.3 direct consumer motion transfer와의 구분

이 문서는 “씬을 만들기 위해 프리비즈 plate를 쓰는” 설계다. 사용자가 임의의 트렌드 영상을 올려 “이 모션을 내 캐릭터에 입혀줘”라고 하는 기능은 같은 edit adapter를 재사용할 수 있지만 별도 route가 필요하다. 그 route는 원본 영상의 권리/동의, duration/AR, identity reference, output ownership을 따로 검사해야 한다. 이 문서의 previs 경로가 있다고 해서 그 기능이 자동으로 열리는 것은 아니다.


### 14.4 migration decision gate — 2026-12-24 결정

Task 8 비교 fixture는 `qa/test_des94_scene_emitter_freeze.py`의 실제 QA4/freeze fixture를 그대로 사용하고, legacy는 `prompt_assemble.assemble_project_prompts`를 같은 보드·ledger·scene-direction 입력에 대해 실행했다. 비교 결과는 `qa/test_des94_migration_comparison.py`에 회귀 테스트로 고정했다.

| 비교 항목 | DES-94 scene emitter | legacy `prompt_assemble` |
|---|---|---|
| QA4 `error/unverified` | 0건 | 4건 (`L6`, `L17`: registered direction source 미기록) |
| `refplan_check` error | 0건 | 0건 |
| GMF freeze | 통과 | QA4 미정으로 `GmfError` |
| normal batch GEN | `GEN-01` | `GEN-01` |
| visual references | 4개 — identity, location, storyboard panel 2개 | 2개 — identity, location만 |
| exact compiled bytes | 있음 | 있음 |
| payload/provider params | 아직 없음 | 있음 |
| model/host identity | `seedance_2_6_flash` + `newtake` + `prompt_card` 유지 | provider-doc 철자 `seedance-2.6-flash`, host는 `newtake_canvas`, `prompt_card` 없음 |
| previs 통합 | batch는 중복 없이 normal만 쓰고 freeze가 `PV-<cut>`를 합성 | previs row를 normal prompt에서 제외하지만 production packet 계약은 아직 미통합 |
| 기능 범위 | scene-direction 중심의 좁은 r2v 경로 | keyframe/FLF/sonic/narration/legacy harvest 범위가 넓음 |

legacy가 낸 “submission text drops action” 경고는 이번 fixture에서는 내용 손실의 직접 증거로 쓰지 않는다. 실제 compiled text에는 action이 남아 있지만 `@imageN` inline binding이 문자열을 가로막아 legacy의 exact-substring 휴리스틱이 오작동한다. 다만 이 경고는 legacy 쪽 self-check가 reference-bound prompt에서 brittle하다는 별도 evidence다.

**결정: 현재 slice에서는 scene compiler를 기본 production writer로 승격하지 않는다. opt-in으로 둔다.**

의미는 다음과 같다.

1. `prompt_assemble`을 이 slice에서 제거하거나 deprecate하지 않는다.
2. 기존 프로젝트에 `06_prompt/scene-direction.json`이 있다는 이유만으로 writer를 자동 전환하지 않는다.
3. orchestrator/CLI는 명시적 `production_writer: "scene_prompt_compile"`(또는 동등한 명시 플래그)가 있을 때만 새 emitter를 선택한다.
4. 플래그가 없거나 새 emitter가 지원하지 않는 paradigm/family/host가 필요하면 legacy `prompt_assemble` 또는 사람 검토 경로를 사용한다.
5. 새 emitter가 production replacement set을 만들지 못하면 기존 output을 sweep하지 않고 실패한다.

**기본 writer 승격 조건**은 아래가 모두 충족된 때다.

- payload/provider params 또는 executor envelope parity가 있다(W12/W14).
- `(prompt_card, host) -> target_model` exact binding과 host-specific verified capability table이 있다(W12/W17).
- edit/guided previs profile과 unsupported 차단이 구현됐다(W06–W11).
- keyframe/FLF/sonic/narration/CTY/LGT 등 legacy 기능 parity 또는 명시적 unsupported/error 정책이 있다.
- mixed normal+previs fake-host E2E가 handoff/post까지 통과한다(AT10).
- 기존 프로젝트용 migration command가 baseline/refplan/ledger를 파괴하지 않음을 검증한다.

그 전까지의 실무 판단은 “scene-direction이 있는 신규 r2v 씬에서는 새 emitter를 우선 검토하되, production 기본값은 바꾸지 않는다”이다.

## 15. 실패·폴백·재사용 정책

### 15.1 previs 연결 실패

아래 경우는 기본적으로 freeze/prepare를 차단한다.

- plate 미등록 또는 sha256 불일치
- QA4 미통과
- 모델이 video reference semantics unknown
- plate가 model 최대 source duration을 초과
- 이미지 참조가 cap 초과
- edit 모델인데 source video가 정확히 1개가 아님

명시적 degradation fallback은 가능하나, 그것은 더 이상 previs 기반 생성이 아니다. 따라서 사용자에게 “이 컷은 plate를 사용하지 않고 카메라 텍스트만으로 생성한다”는 사실을 따로 승인받아야 한다. 기본 경로에서는 사용하지 않는다.

### 15.2 생성 실패

- 안전필터/WAF/consent/selector drift/다운로드 실패는 host adapter가 분류한다.
- 응답 손실이나 unknown 상태에서는 같은 idempotency key로 원래 task를 조회한다.
- 같은 입력 재시도는 허용하되, 입력 바이트가 하나라도 다르면 새 승인/새 GMF다.

### 15.3 기존 결과 reuse

`previs_import.evaluate`의 결과를 production 진입 시 표로 보여준다.

| 상태 | 의미 | action |
|---|---|---|
| `ready` | 카메라 QA PASS, 파일 해시 일치, 사람 시각 QA 증거 있음 | 사용자에게 “재사용 / 재생성” 선택 |
| `pending` | 증거 부족 또는 hash mismatch | 재사용 불가. 원인 보고 |
| `missing` | 결과 없음 | 새 생성 필요 |

사용자가 reuse를 승인하면 exact output hash에 대한 grant를 만들고 production `approved_reuse` take로 등록한다. 자동 승인하지 않는다.

## 16. 구현 작업 목록

우선순위는 실제 위험과 의존성 순서다.

### P0 — 계약 파괴 방지와 정합성 확보

| ID | 작업 | 완료 조건 |
|---|---|---|
| W01 | `scene_prompt_compile.write_outputs`의 stale sweep 중단 또는 refplan을 keep/emit 전까지 이동 금지 | 기존 refplan이 있는 fixture에서 compile 후에도 production artifact가 남는 테스트 |
| W02 | `generation-unit/1` 내부 IR 도입 | normal/previs fixture가 같은 IR로 정규화됨 |
| W03 | ledger-backed asset catalog 작성 | 모든 참조가 `asset@vN` + sha256 + role/imports/excludes로 해석됨 |
| W04 | mixed unit partition 구현 | previs 컷은 `PV-<cut>` 단독 unit, normal 컷은 VPR unit으로 분할 |
| W05 | production emitter 작성 | `.map.json`, `.refplan.json`, `batch.json`을 기존 schema로 출력하고 `refplan_check` 통과 |

### P1 — previs prompt/model routing

| ID | 작업 | 완료 조건 |
|---|---|---|
| W06 | family별 `previs_profile` 추가 | seedance/magi/muse/wan/kling별 camera text policy와 tag grammar가 데이터로 존재 |
| W07 | edit family용 `edit_prompt_profile`/writer 추가 | Genjutsu 6-section prompt와 short form 생성 테스트 |
| W08 | plate `imports/excludes` 확장 | color/lighting/background/material/text 제외가 refplan에 고정됨 |
| W09 | colour key 계약 추가 | plate_meta→bundle→prompt의 색 매핑 테스트 |
| W10 | `previs_usage` 추가 | guided/source_edit이 IR→sidecar→compile_state→Prepared까지 유지됨 |
| W11 | no-video-support 차단 | video ref 없는 모델 선택 시 freeze가 unsupported로 실패하고 silent fallback 없음 |

### P1 — production 실행 정합성

| ID | 작업 | 완료 조건 |
|---|---|---|
| W12 | per-unit prompt_card/target_model/host binding 전달 | `(prompt_card, host) -> target_model` binding이 있을 때만 compile되고, `compile_state` provider_params·canvas node·Capability가 모두 일치 |
| W13 | canvas graph host 매핑 수정 | `previs_usage`에 따라 Newtake reference/edit 등 intent를 다르게 생성 |
| W14 | production executor seam 설계/구현 | Prepared packet → host call envelope 변환 테스트. executor는 prompt/순서를 변경하지 않음 |
| W15 | Higgsfield adapter 여부 결정 및 구현 | 선택한 host에서 Genjutsu 또는 guided model submit envelope 검증 |
| W16 | Newtake native Switch 필요 여부 결정 | generic edit으로 충분한지, native `motion_transfer`가 필요한지 문서화. 필요하면 별도 adapter |

### P1 — 검증 데이터와 QA

| ID | 작업 | 완료 조건 |
|---|---|---|
| W17 | verified host-specific video_edit/video-reference capability table 작성 | `(host,target_model)`별 refs, duration, aspect, resolution, audio, cost, prompt limit, ordering semantics, prompt_card binding, evidence level 포함 |
| W18 | 프리비즈 참조 payload acceptance test | plate가 video slot 1, identity/costume/location image refs가 정확한 순서와 sha256으로 들어감 |
| W19 | mixed E2E fake-host test | normal 2컷 + previs 1컷이 freeze→prepare→fake submit→take→handoff→post까지 통과 |
| W20 | 생성 후 QA 체크리스트 구현(구현됨) | camera match, identity, blockout leak, duration/probe, 사람 시각 증거 필수. `previs-generation-qa/1` report가 generated previs take acceptance에 hash-bound로 강제됨 |

### P2 — 운영 UX와 하드닝

| ID | 작업 | 완료 조건 |
|---|---|---|
| W21 | reuse approval bridge(구현됨) | `scripts/previs_reuse_bridge.py` + `project_pre_to_pro.py` `previs_reuse_candidates`가 `ready`/`pending`/`missing`을 읽기 전용 표시하고, 명시적 사용자 quote+evidence로만 `approved_reuse` 번들을 생성 |
| W22 | 사용자-facing routing 문구 정리 | “컷별 프리비즈 먼저 만들어줘”, “카메라 무빙 프리비즈로 생성해줘” 등이 previs route로 감 |
| W23 | `motion_transfer.scrub()` tuple 재귀 수정 | tuple 안 secret-like 값이 마스킹되는 테스트 |
| W24 | DES-83 테스트 import collision 수정 | `production.py`/`production` shadowing 없이 focused tests collection 통과 |
| W25 | 실제 1컷 저비용 pilot | 사용자 승인, 1 cut, 2–3초/720p/캐릭터 1명. 모션 반영·identity·blockout leak·크레딧 기록 확인 |

## 17. 수용 테스트

설계가 구현됐다고 말하려면 최소한 아래가 통과해야 한다.

| ID | 테스트 |
|---|---|
| AT01 | mixed fixture(normal 3컷 + previs 1컷)에서 모든 보드 컷이 정확히 한 unit에 들어가고, previs는 `PV-<cut>` 단독 unit이다 |
| AT02 | PV unit refplan의 video slot 1이 plate이고 role은 `camera_motion`, imports/excludes가 DES-94 규칙과 같다 |
| AT03 | Genjutsu motion transfer prompt는 full scene hard-cut prompt가 아니라 edit-task prompt이며 `<<<video_1>>>` 보존 문장을 포함한다 |
| AT04 | guided generation prompt는 normal scene blocks를 유지하면서 previs role block과 colour key를 포함한다 |
| AT05 | video reference semantics가 unknown인 모델은 plate를 조용히 빼지 않고 unsupported로 차단한다 |
| AT06 | compile 결과 production `.map.json`/`.refplan.json`/`batch.json`이 존재하고 `refplan_check`와 GMF freeze를 통과한다 |
| AT07 | compile 전후에 기존 refplan이 `_stale`로 사라지지 않는다 |
| AT08 | unit별 다른 모델이 production provider_params와 canvas node에 유지된다 |
| AT09 | host executor payload의 prompt sha256과 참조 순서가 Prepared packet과 정확히 같다 |
| AT10 | fake host E2E에서 결과 클립이 attempt→take→selection→handoff→post intake에 도달한다 |
| AT11 | reuse `ready`는 자동 채택되지 않고 사용자 승인 grant 후에만 사용된다 |
| AT12 | tuple 안 secret은 scrub된다 |
| AT13 | 실제 pilot에서는 plate 카메라/동선이 눈으로 확인 가능하게 반영되고, 회색/스트라이프/체커 바닥이 결과에 남지 않는다 |

## 18. 열린 결정

### 18.0 실행 어댑터 결정 기록

2026-12-25 W15 결정: Higgsfield Genjutsu는 별도 prepaid REST adapter나 legacy `previs_v2v` host registration으로 구현하지 않고, production executor의 MCP `generate_video` unsubmitted envelope profile로 구현한다. 이유는 Genjutsu가 Higgsfield MCP의 direct `generate_video` 모델이고, production이 이미 exact Prepared packet과 binding evidence를 소유하기 때문이다.

실행 경계는 다음 순서로만 열린다.

1. `media_upload`가 presigned upload URL을 반환한다.
2. 클라이언트가 실제 bytes를 URL에 PUT한다.
3. `media_confirm`이 confirmed media ID를 반환한다.
4. confirmed media/job ID만 `medias[].value`에 들어간 `generate_video` envelope를 제출한다.

현재 slice는 이 네트워크 순서를 실행하지 않는다. 로컬 프로젝트 경로나 https URL은 Higgsfield media 입력으로 받지 않고 fail-closed로 거부한다. legacy `previs_v2v` host registry에는 upload-confirmation bridge가 없는 동안 Higgsfield를 등록하지 않는다. 즉 이 결정은 Genjutsu envelope을 검증 가능하게 만드는 것이지, 기본 실행 host를 Higgsfield로 확정하는 것은 아니다.

2026-12-25 W16 결정: Newtake에서 `previs_usage=source_edit`인 motion transfer는 generic `generate_video intent=edit`와 동치로 보지 않는다. 현재 Newtake tool contract에는 dedicated Switch가 별도로 존재한다.

- `validate_switch_request` / `create_switch` / `read_switch` / `run_switch`가 `newtake-switch-h3`, `newtake-switch-sd25` 모델과 `motion_transfer`, `object_warp` 모드를 명시한다.
- Switch 입력은 정확히 하나의 `videoNodeId`와 ordered `imageNodeIds`다. duration과 aspect ratio는 source metadata에서 파생한다.
- generic `generate_video intent=edit`는 “source video를 변경한다”는 intent일 뿐, 실행 모드는 gateway와 모델 schema가 고른다. 이 contract만으로 plate의 카메라·타이밍·동선 보존이 보장된다고 해석하지 않는다.
- `object_warp`는 객체 교체 계약이므로 plate motion transfer 대체재가 아니다.

따라서 Newtake를 motion-transfer host로 선택하면 native Switch adapter가 필요하다. guided generation(`previs_usage=motion_reference`)은 Switch가 아니라 generic `intent=reference` 경로를 유지한다. Switch execution은 `validate_switch_request` → `create_switch(run=false)` 준비 → 사용자 승인/검토 증거 확인 → `run_switch` → durable `task_status` 순서여야 하며, canvas receipt를 생성 완료로 취급하지 않는다. 현재 배포 contract는 new Switch writes가 기본 비활성화라고 명시하므로, 별도 adapter와 admission이 열리기 전까지 Newtake `source_edit`는 실행 가능 host로 보고하지 않는다. 이 slice는 read-only contract 조사만 수행했고 canvas write, upload, generation, credit spend는 실행하지 않았다.

2026-12-25 W25 pilot 기록: Newtake `happywan`(`happy_wan` prompt card) `mixed2video`/`intent=reference`로 synthetic 1컷 3초 480P 생성 1회를 실행했다. 결과는 `TERMINAL_READY/SUCCEEDED`였고 retry는 없었다. agent visual review 기준 시각 증거는 plate의 left→center→left/turn blocking과 rightward tracking-camera feel가 결과에 눈으로 확인 가능하게 반영됐고, 캐릭터 identity와 meadow/path location이 유지됐으며 checkerboard/회색 capsule/red dot/blue stripe/frame-number/blockout world leakage가 없었다. 증거 패키지는 `video-preproduction-skills/docs/research/2026-12-25-des94-happywan-guided-pilot/`에 있다.

이 결과는 narrow evidence다. 복잡한 실제 plate, 더 긴 컷, 다른 해상도/종횡비, 오디오, 여러 인물/소품까지 일반화하지 않는다. 정확한 크레딧 비용은 Newtake MCP `task_status`/`read_node`/`inspect_media`/`account_user`에 노출되지 않았고 브라우저 로그인 세션도 확보되지 않아 `credit_cost=unknown`으로 유지한다. 별도 human confirmation은 아직 기록되지 않았다. 또한 `mixedListOrder`가 image 2개를 video보다 앞에 둔 상태에서도 성공했지만, prompt가 positional reference를 쓰지 않았으므로 host reference-ordering semantics는 증명하지 못했다. 따라서 capability row는 `verified=true`, `evidence_level=local_verified`로 기록하되 `reference_order_semantics=unknown`을 유지한다. 이 row는 ordering semantics와 guided full-scene compiler integration이 닫히기 전까지 guided compile을 자동으로 열지 않는다.

아직 사용자 결정 또는 실측이 필요한 사항이다.

1. **기본 실행 host**: `gflow`가 가장 완성도가 높지만 참조 5장 제한이 있다. Genjutsu를 쓰려면 Higgsfield adapter가 필요하다. Newtake는 MCP dispatch 연결이 필요하다. 어떤 host를 첫 실전 대상으로 할지 결정해야 한다.
2. **guided native audio 허용 여부**: v1 previs는 generated audio를 버리고 `separate`로 가는 것이 안전하다. Seedance/MAGI 등에서 native speech 검증이 끝나면 opt-in으로 연다.
3. **Higgsfield Genjutsu 우선인가, guided Seedance 우선인가**: Genjutsu는 움직임 고정에 강해 보이지만 audio/씬 생성 자유도가 낮다. Seedance guided는 씬 프롬프트와 오디오 확장성이 있지만 previs 준수가 미검증이다.
4. **Newtake native Switch adapter 구현 시기**: `source_edit`에는 native Switch가 필요하다고 결정했다(§18.0). 남은 것은 채택 여부가 아니라 adapter 구현, review evidence, deployment admission을 여는 시점이다.
5. **장기 스키마 정리**: `video_edit`를 `video_conditioned`와 `video_edit_source`로 분리할지 여부. 당분간은 `previs_usage`로 해결하고, 계약이 안정되면 production mode 자체를 정리할 수 있다.

## 19. 이 설계가 바꾸지 않는 것

1. previs plate는 프로덕션이 만드는 것이 아니라 프리프로덕션이 만든다.
2. previs 컷은 production에서 필요 없는 것이 아니라 plate를 핵심 입력으로 사용한다.
3. production은 프리 승인 바이트만 사용한다.
4. 유료 생성·외부 업로드·게시는 사용자 승인 없이 진행하지 않는다.
5. 완성된 previs 결과는 자동 재사용하지 않는다.
6. 모델 카드 sync는 스펙 동기화일 뿐 품질/의미 검증이 아니다.

## 승인 기록

| 날짜 | 전이 | 승인자 | 근거 | 비고 |
|---|---|---|---|---|
| 2026-12-24 | (신규) → `draft` | user | 사용자 지시 “꼼꼼하게…현재 구현되어있는것들을 바탕으로…전부 설계하자” 및 A안 선택 | 구현 전 설계 |
