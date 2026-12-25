# 컬러 파이프라인·룩 프리셋·HDR/Log 처리 가이드

> 출처 표기: `vidmoat/skills`(`CC-BY-4.0`)의 작업 순서·3-way Lift/Gamma/Gain 룩 기준과 `kajisho5/ffmpeg-skill`(`MIT`)의 HDR/Log/BT.601 함정 가드를 로컬 `color_ops.py` 및 `edit_ops.py` 계약에 맞춰 정리했다([리서치 통합 02](../../docs/research/open-source-editing-synthesis-02.md)).

## 1. 5단계 그레이딩 순서 (순서 위반 금지)

잘못된 노출과 화이트밸런스 위에 "시네마틱 LUT"를 먼저 얹는 것이 AI/실사 혼합 영상이 탁하고 붉게 무너지는 가장 흔한 원인이다. 반드시 아래 순서를 지킨다.

1. **기술적 입력 변환 (Input Conform):**
   - HDR(`smpte2084` PQ / `arib-std-b67` HLG, BT.2020) → `tonemap_hdr` (`hable` 기본, 하이라이트 보존 시 `mobius`).
   - Log(`S-Log3`, `V-Log`, `C-Log`, `D-Log`) → 기술적 Rec.709 변환 LUT 선적용.
   - `BT.601` 태그 소스(`smpte170m`/`bt470bg`) → 픽셀 매트릭스를 `BT.709`로 실제 변환(단순 라벨 변경 `retag`만으로는 색이 틀어짐).
2. **컷별 보정 (Per-Shot Balance):**
   - 각 클립의 화이트밸런스(색온도/틴트)·노출·대비 편차를 개별적으로 바로잡는다.
3. **컷 간 매칭 (Shot-to-Shot Match):**
   - 평균값이 아니라 **가장 상태가 좋은 히어로 컷(Reference)** 에 맞춰 나머지 컷을 정렬한다 (`postproduction.py finish` `op="shot_match"` → `17³ .cube` LUT 생성·적용 + ΔE 감소 검증).
   - 인접 컷 `color_qa` 기준: **평균 Lab `ΔE76 <= 8.0`**, 기본 클리핑 `<= 5%`(누아르/호러 등 의도적 로우키 프로파일은 `GENRE_LOOKS` 예외 허용).
4. **공통 크리에이티브 룩 (Shared Look):**
   - 모든 컷이 맞은 뒤 절제된 단일 룩을 적용한다 (`op="color_balance"` 또는 `apply_lut` tetrahedral 보간).
5. **피부톤·제품 정체성 보호 & 최종 QC:**
   - 채도 대신 중간톤 피부에 친화적인 Lift/Gain 분리를 쓰고, `color_qa` + `contact_sheet`로 암부 뭉개짐/하이라이트 클리핑을 확인한다.

## 2. 대표 룩 & 3-Way Lift / Gamma / Gain 수치 `[craft-convention]`

`op="color_balance"`는 ASC/DaVinci 스타일 `pow(clamp((v * gain) + lift * (1 - v), 0, 1), 1 / gamma)` 수식으로 `17³ .cube` LUT를 생성·적용한 뒤 `contrast`/`saturation`과 `BT.709` 태그를 결합한다.

| 룩 이름 | `lift` `(R,G,B)` | `gamma` `(R,G,B)` | `gain` `(R,G,B)` | `contrast` | `saturation` | 메모 |
|---|---|---|---|---:|---:|---|
| Neutral | `(0.0, 0.0, 0.0)` | `(1.0, 1.0, 1.0)` | `(1.0, 1.0, 1.0)` | `1.00` | `1.00` | 기본 기준점 |
| Teal & Orange | `(0.0, 0.02, 0.045)` | `(1.0, 1.0, 1.0)` | `(1.05, 1.0, 0.97)` | `1.12` | `1.05` | 암부 시안 + 하이라이트 웜; 중간톤 피부톤 보존 |
| Film / Cinematic | `(0.0, 0.0, 0.0)` | `(1.0, 1.0, 1.0)` | `(1.0, 1.0, 1.0)` | `1.12` | `0.92` | 영화 룩은 **채도를 낮추고 대비를 높이는** 방향 |
| Matte / Faded | `(0.06, 0.06, 0.06)` | `(1.0, 1.0, 1.0)` | `(0.98, 0.98, 0.98)` | `0.98` | `0.90` | 블랙을 `~6%` 들어 올린 빈티지 매트 |

- **주의:** `lift`는 `0.05`만 올려도 블랙이 `5%` 회색으로 들뜬다. `0.01~0.04` 단위 미세 조정부터 시작한다.

### 내장 `GENRE_LOOKS` (`postproduction/color_ops.py`)

| 프로파일 ID | RGB Scale | RGB Offset | 기본 `max_clip_pct` |
|---|---|---|---:|
| `docu_neutral` | `(1.00, 1.00, 1.00)` | `(0.00, 0.00, 0.00)` | `5.0%` |
| `noir_lowkey` | `(0.85, 0.87, 0.92)` | `(-0.06, -0.05, -0.03)` | `16.0%` |
| `horror_cold` | `(0.82, 0.90, 1.02)` | `(-0.05, -0.03, 0.01)` | `18.0%` |
| `kdrama_warm` | `(1.04, 1.01, 0.95)` | `(0.02, 0.01, -0.01)` | `5.0%` |
| `cf_crisp` | `(1.06, 1.05, 1.04)` | `(0.01, 0.01, 0.01)` | `5.0%` |
| `anime_vibrant` | `(1.08, 1.06, 1.08)` | `(0.02, 0.01, 0.02)` | `6.0%` |

## 3. HDR10 / HLG / Log 판별 및 함정

- **10-bit ≠ HDR:** `10-bit`은 컨테이너 속성이고 `HDR`은 색공간/전달함수 속성이다. `color-probe`로 `color_transfer`(`smpte2084` / `arib-std-b67`)와 `color_primaries`(`bt2020`)를 직접 확인한다.
- **Log 영상 주의:** 카메라 Log(S-Log, V-Log, D-Log)는 종종 `SDR / BT.709` 태그를 달고 있어 태그만 보면 정상처럼 보이지만 실제 화면은 회색으로 뜬다. 히스토그램/컨택트 시트로 저대비 평탄화를 확인한 뒤 기술적 LUT를 먼저 건다.
- **대용량 HDR 톤맵 성능:** 4K HDR 전체 파일을 먼저 톤맵하지 말고 **컷을 먼저 자른 뒤** `tonemap_hdr`을 적용한다. 로컬 FFmpeg에 `zscale`/`tonemap` 필터가 없으면 `tonemap_hdr`은 정직하게 `ContractError("environment", ...)`로 차단하며, SDR인 척 우회 인코딩하지 않는다.
- **모순 태그 금지:** 미확인/충돌 색 태그를 조용히 `Rec.709 PASS`로 표기하지 않는다.
- **프리↔포스트 팔레트 정본(DES-98):** 참조 스틸·5~6 스와치·블랙 플로어 거동·의상 변색 메모를 함께 맞출 때는 [color-palette-cards.yaml](../../../references/color-palette-cards.yaml)을 참조한다.

## 4. `postproduction.py finish` 실행 예시

```json
{
  "op": "color_balance",
  "source": "08_post/work/matched.mp4",
  "output": "08_post/work/graded.mp4",
  "lift": [0.0, 0.02, 0.045],
  "gamma": [1.0, 1.0, 1.0],
  "gain": [1.05, 1.0, 0.97],
  "contrast": 1.12,
  "saturation": 1.05
}
```
```json
{
  "op": "tonemap_hdr",
  "source": "07_takes/iphone_hdr.mov",
  "output": "08_post/work/iphone_sdr.mp4",
  "tonemap_method": "hable"
}
```
