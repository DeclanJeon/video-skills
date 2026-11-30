# Higgsfield Short Drama 장르 조사 (DES-19 수집원 S1-a)

- 조사일: 2026-12-01 · 조사자: Pi 세션 · 범위: 읽기 전용(생성·과금·업로드 없음)
- 방법:
  1. agbrowse Chrome(`~/.agbrowse-declan`)의 **Profile 2** 로그인 세션으로 `https://higgsfield.ai/ko/short-drama` 화면을 확인했다.
  2. Higgsfield MCP `get_preset_instructions`로 `/short-drama` 워크플로와 참조 문서(`styles`, `script`, `clips`, `auto-edit`)를 열람했다.
- 저작권·약관: 워크플로 문서는 Higgsfield 내부 지침이다. 이 노트에는 **구조 사실과 요약만** 적고 원문은 옮기지 않는다.

## 1. 결론

1. **Higgsfield Short Drama에는 장르 선택지나 장르 분류가 없다 [O].** 화면은 대본 업로드, Claude/ChatGPT 연결, 프로젝트 목록뿐이다. 프로젝트 목록 탭에도 장르 필터가 없다. 워크플로 본문에서 `genre`는 0회 등장한다.
2. 장르는 두 곳에서만 **간접적으로** 쓰인다.
   - **룩(look) 추천**: 대본의 장르·시대·톤에 맞는 룩 1개를 추천하고 대안 2개를 제시한다. 기본값은 실사 시네마틱이다.
   - **자동 편집의 이름 카드 디자인**: 시리즈의 장르와 화면 색에서 카드 스타일을 정한다.
3. 연출 규칙(훅·컷 밀도·클립 길이 등)은 **장르와 무관한 공통 규칙**이다. 즉 공급자 쪽에도 "장르별 연출"은 비어 있고, 이 설계(DES-18~21)가 채우려는 바로 그 공백이다.
4. 따라서 장르 전수 목록은 S1-a로는 얻을 수 없다. **S1-b(마이크로드라마 앱 카테고리)와 S2(YouTube 제목 코퍼스)가 주 수집원**이 된다.

## 2. 룩 목록 (매체 × 장르 적합) [O, 요약]

| style_id | 종류 | 적합 장르(요약) | 이 설계의 대응 |
|---|---|---|---|
| `realism_cinematic` | 실사 | 전 장르, 기본값 | `medium_family=live_action`, `direction.texture=cinematic` |
| `kdrama` | 실사 | 학교·첫사랑·청춘·가족 | `culture_style=k_drama` × `coming_of_age`/`first_love` |
| `k_drama` | 실사 | 세련된 현대 로맨스·오피스·재벌 | `culture_style=k_drama` × `ceo_romance`/`office_romance` |
| `romcom` | 실사 | 가벼운 로맨스·코미디 | `subgenre=romcom` |
| `nineties` | 실사 | 90년대 배경 또는 90년대 감성 | `style_era=y1990s_*` 또는 `era=y1990s` (DES-19의 분리 근거와 일치) |
| `dark_academia` | 실사 | 고딕·미스터리·뱀파이어·고택 | `visual_aesthetic` 후보 `dark_academia` 신설 |
| `anime` | 2D | 액션·판타지·학원 로맨스 | `anim_style=shonen_action`/`shojo_romance` |
| `painted_25d` | 2D | 잔잔한 판타지·동화·조용한 드라마 | `anim_style` 후보 `painted_25d` 신설 |
| `classic_2d` | 2D | 가족·뮤지컬·고전 모험 | `anim_style` 후보 `classic_2d_feature` 신설 |
| `painterly_2d` | 2D | 민담·서정·역사 | `anim_style=hand_painted_pastoral` 계열 |
| `furry` | 3D | 동물 캐릭터 | `anim_style` 후보 `anthropomorphic_3d` 신설 |
| `classic_3d` | 3D | 코미디·가족·모험 | `anim_style=stylized_family_3d` |
| `painterly_3d` | 3D | 에픽 판타지·스팀펑크·스타일 액션 | `anim_style` 후보 `painterly_3d` 신설 |
| `cgi` | 3D | 선협·수련·궁중·판타지 로맨스 | `anim_style` 후보 `glossy_cgi_xianxia` 신설 |
| `noir_3d` | 3D | 범죄·복수·다크 글래머 | `anim_style` 후보 `noir_3d` 신설 |

시사점: 공급자도 **"장르 → 매체·룩"을 먼저 정하고 나머지 연출은 공통 규칙**으로 처리한다. 이 설계는 그 위에 장르별 연출 지시층(DES-20)을 더한다.

## 3. 장르 무관 공통 규칙에서 참고할 구조 [O, 요약]

카드의 `format:micro_drama` / `platform:*` seed 지시 후보로 쓴다. 수치는 공급자 규칙이지 코퍼스 관측이 아니므로 `confidence: I`, 출처 `S1-a`로 표시한다.

- 회차 상한(약 3분)과 클립 길이 범위, 15초마다 클립 1개 수준의 밀도
- 훅 두 종류: **지위 훅**(신분·관계 역전 순간)과 **스펙터클 훅**(능력·변신 같은 볼거리). 훅은 첫 클립에 두고, 설정 샷 직후 가장 격한 행동·대사 한가운데서 시작한다.
- 컷 강조의 상한 규칙(일정 시간마다 강조 1회 등)으로 강조 남발을 막는다.
- 대본의 작가 쪽 구분(회차 제목, "다음 화에")은 고정 경계로 다루고, 클리프행어를 위해 임의로 자르지 않는다.
- 미성년자 보호: 노출 없음, 로맨스 연출 금지.

## 4. 후속

- DES-19 §3.1 S1-a 상태를 `완료(장르 분류 없음)`로 바꾸고, 룩 대응을 `anim_style`/`visual_aesthetic` 후보에 반영한다.
- S1-b 수집(ReelShort, DramaBox, ShortMax 등 공개 카테고리)을 장르 전수 파악의 주 경로로 올린다.
