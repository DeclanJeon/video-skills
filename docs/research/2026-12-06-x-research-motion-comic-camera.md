# X(Twitter) 리서치 — 모션코믹 레퍼런스와 카메라 컨트롤 (2026-12-06)

- 목적: DES-25(모션코믹) 칸 노출 밴드 실측 근거, DES-39(프리비즈) 카메라 지시 기법 커뮤니티 사례
- 방법: flucto 1.29.0 `search --platform twitter --x-cookies`(native-auth 로그인 검색)
- 세션 확보: 사용자 승인하에 본인 Chrome 프로필의 x.com 쿠키를 키링 복호화로 추출(`~/.cache/flucto-x/cookies.txt`, 권한 600). 토큰 값은 어디에도 기록하지 않음

## 0. 도구 관찰 (재현 정보)

- X 익명 검색은 차단됨(Google 인증 페이지, DDG 403, Bing 비스코프). 로그인 세션 필수
- yt-dlp `--cookies-from-browser`는 이 환경에서 실패한다: Chrome이 `chrome_libsecret_os_crypt_password_v2` 스키마를 쓰는데 yt-dlp 2026.11.24는 찾지 못함("no key found"). 시스템 python3 `secretstorage`로 v2 키를 얻고, DB v24+의 32바이트 sha256(host_key) 접두어를 벗겨야 복호화된다
- native-auth 검색은 첫 성공 후 연속 질의에서 급격히 레이트 리밋된다("did not render results in time" / "no video posts"). 같은 쿼리 재시도도 실패. **질의 간 수분 간격 필요**
- 검색 결과의 URL은 `url`이 아니라 `originalUrl` 키에 있다

## 1. 모션코믹 레퍼런스 (수집 완료)

검색어 "motion comic making of panels parallax" — native-auth 성공, 3건:

| 포스트 | 저자 | 길이 | 조회 | 로컬 |
|---|---|---|---|---|
| status/2103316237342368202 | @goldwing_zoome | 17.2s | 1013 | `2026-12-06-x-motion-comic-refs/goldwing - こんにちは動画…mp4` |
| status/2092562408728600673 | @goldwing_zoome | 17.3s | — | 같은 폴더 |
| status/2071918672201834835 | @Korgamiai | 10.1s | 1884 | 같은 폴더 |

공통점: 셋 모두 **AI 생성 모션코믹**(MiniMax H3 등). goldwing은 포스트 본문에 전체 제작 프롬프트를 싣는 관행("プロンプトは以下です") — 다만 `flucto info`는 제목을 잘라 전문을 주지 못해 프롬프트 전문은 미확보. Korgamiai는 "see comments for workflow / REFERENCES Image 1: Storyboard / choreography / timing"이라고 적어 **스토리보드 이미지를 참조로 넣는 제작 방식**을 쓴다(프리비즈 번들과 같은 패밀리).

### 1.1 칸 노출 시간 실측 (ffmpeg scene≥0.35)

| 클립 | 구간(초) | 해석 |
|---|---|---|
| Korgamiai 10.1s | 0.75 / 5.96 / 3.39 | 짧은 오프닝 후 긴 칸 1개 + 마무리 |
| goldwing1 17.3s | 3.29 / 2.0 / ~5.9 / 이후 11~15초대에 0.1~0.4초 몽타주 다수 | 앞은 밴드 근처, 뒤는 고밀도 몽타주 |
| goldwing2 17.3s | 3.75~4.1 전환군, 7.8~8.7군, 10.5~11.2군, 13~15초대 미세 전환군 | 같은 이분산 패턴 |

**발견**: 노출 시간이 이분산(bimodal)이다 — 느린 칸 2~6초 + 몽타주 구간 0.1~0.4초. DES-25의 "칸당 2~4초 단일 밴드"는 이 코퍼스에서는 성립하지 않는다. 다만 표본 3건·AI 생성물만·2인 제작자라 일반화 불가. **인간 제작 모션코믹(유튜브 making-of) 표본이 추가로 필요**하며, 그 전까지 밴드는 [U]로 남긴다.

장면 감지 한계: threshold 0.35는 패럴랙스처럼 서서히 변하는 칸 전환을 놓친다(goldwing1의 5.9초 구간은 미검출 전환 가능). 정밀 측정은 시각 확인 필요.

## 2. 카메라 컨트롤 (미확보)

질의 5건("veo", "veo 3.1 camera", "veo camera movement", "veo camera motion control image to video prompt", "veo3 camera control") 모두 레이트 리밋 또는 0건. X 커뮤니티 기법은 이번 세션에 확보하지 못했다. 다음 세션에서 질의 간격을 두고 재시도하거나, 알려진 포스트 URL을 직접 제공받는 경로가 빠르다.

간접 증거 하나: Korgamiai 포스트 제목의 "REFERENCES Image 1: Storyboard / choreography / timing"은 **이미지 참조로 카메라·동선·타이밍을 고정하는 워크플로**가 실전에서 쓰인다는 것을 보인다. DES-39의 번들 접근(패널+참조 이미지)과 같은 방향이다.

## 3. 설계 반영안

### DES-25(모션코믹)
- §5 열린 항목 갱신: 단일 2~4초 밴드 가설은 표본 3건에서 기각됨. 이분산(느린 칸/몽타주) 모델로 개정 후보. 인간 제작 코퍼스 확보 전까지 [U] 유지
- `panel_lint` 설계 시 밴드 검사는 error가 아니라 info/warning으로, 몽타주 구간(대사 없는 연속 전환)을 별도 분류해야 한다는 근거 확보

### DES-39(프리비즈 카메라)
- X 직접 사례는 미확보. 커뮤니티 기법 조사는 미완 과제로 남김(§9.4 실험 계획과 병합)
- 프롬프트 개선 실험(A2)은 근거 없이 문장을 바꾸지 않고, G8식 측정 하에 조건 대조로만 진행한다는 원칙 재확인
