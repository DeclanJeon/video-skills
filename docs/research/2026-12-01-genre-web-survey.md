# 영상 장르 웹 조사 (DES-19 수집원 S1-b·S1-d·S4 보강)

- 조사일: 2026-12-01 · 범위: 공개 페이지 읽기만(로그인·제출 없음)
- 수집 방법:
  - 나무위키는 헤드리스 브라우저(Obscura)를 Cloudflare가 차단해서 [O], 사용자의 agbrowse Chrome(Profile 2 창)에서 CDP로 본문 텍스트만 읽었다. 우회 도구는 쓰지 않았다.
  - 위키백과·DramaBox는 Obscura `fetch --eval`로 읽었다.
- 원자료: `/tmp/genre-web/`(임시, 저장소 미포함). 나무위키는 CC BY-NC-SA 2.0 KR이라 원문은 옮기지 않고 **항목명과 구조만** 적는다.
- 표기: [O] 원문에서 확인 · [I] 이 설계의 해석

## 1. 읽은 원문

| 출처 | URL | 얻은 것 |
|---|---|---|
| 나무위키 「장르」 | https://namu.wiki/w/장르 | 장르 기준은 절대적이지 않다는 정의(미학·시점·창작 시대·유통·주제·소비층 등), "~물" 명명 관습, 클리셰와 장르의 구분 |
| 나무위키 「분류:장르」 및 하위 분류 80개(2단계 탐색) | https://namu.wiki/w/분류:장르 | 분류 체계: **주제별 / 소재별(매체·문화·배경·사건·서사·연출·인물·학문) / 매체·문화·젠더별 / 장르별 클리셰** |
| 나무위키 「웹소설/장르」 | https://namu.wiki/w/웹소설/장르 | 웹소설 장르는 **젠더 선호(남성향·여성향) → 카테고리 → 하위 장르(~물) → 태그**의 4단 구조 |
| 나무위키 「웹소설/장르/목록」 | https://namu.wiki/w/웹소설/장르/목록 | 장르명 112개(§3) |
| 나무위키 「웹소설/장르/태그」 | https://namu.wiki/w/웹소설/장르/태그 | 태그 조합으로 작품을 식별하는 방식, 태그가 사실상 장르가 되는 현상 |
| 나무위키 「숏폼 드라마」 | https://namu.wiki/w/숏폼 드라마 | 길이 분류, 마이크로드라마 정의, 국내 플랫폼 목록(§4) |
| 위키백과(영) 「List of genres」 | https://en.wikipedia.org/wiki/List_of_genres | 영화·TV 장르/하위장르 약 100개(§5) |
| 위키백과(한) 「영화 장르」 | https://ko.wikipedia.org/wiki/영화_장르 | 장르 = 관습·도상·배경·서사·인물·배우. 장르가 연출(조명·플래시백)과 음악 관습을 바꾼다는 서술 [O] |
| DramaBox 장르 | https://www.dramaboxdb.com/genres | 세로 숏드라마 장르 태그 50개(§6) |
| ReelShort 홈 | https://www.reelshort.com/ | 제목 어휘 표본(Billionaire, CEO, Baby Daddy, Secret Father 등). 장르 페이지 없음 |

## 2. 핵심 발견 → 설계 반영

1. **장르는 다축 조합이다 [O].** 나무위키 분류도 주제·소재(배경/사건/서사/연출/인물/관계)·매체·문화·젠더를 따로 둔다. DES-19의 다축 설계와 같은 구조다.
2. **AI 드라마의 장르 어휘는 웹소설에서 왔다 [I].** 회귀·빙의·악녀·후회·계약·사이다·신분 숨김 등은 웹소설 하위 장르 이름 그대로 쓰인다. 웹소설 목록을 `subgenre` 시드의 주원천으로 삼는다.
3. **젠더 선호는 독립 축이 필요하다 [O→I].** 웹소설은 남성향(성취·먼치킨·사이다)과 여성향(관계·로맨스를 통한 성취)으로 갈리고, 같은 소재라도 연출 기대가 다르다. → 신규 축 `target_orientation`(`male_oriented`/`female_oriented`/`mixed`).
4. **"숏폼"은 길이 이름이 둘이다 [O].** 업계 일반 용법으로는 회당 10분 내외, 국내 2024년 이후 용법으로는 세로형 1~2분 × 50~80화(= 마이크로드라마)다. 롱폼은 약 60분, 미드폼은 20~30분이다. → DES-19 `length_class`를 회당 길이 기준으로 다시 정의한다(§7).
5. **해외 숏드라마 앱 태그는 트로프 단위다 [O].** DramaBox 50개 태그(CEO, Son-in-Law, Concealed Identity, Werewolf, Rebirth, Contract Marriage …)는 DES-19 §4.3 시드와 대부분 겹친다. 새로 들어온 것은 Divine Tycoon, Underdog Rise, Information Gaps, Strong Female Lead, Toxic Love, Comeback, Soulmate 등이다.
6. **장르가 연출을 바꾼다는 근거 [O].** 위키백과 「영화 장르」에 장르가 조명(누아르의 로우키)·플래시백·음악 관습에 영향을 준다고 나온다. DES-20 카드의 영역 분류(light/edit/music)와 대응한다.

## 3. 웹소설 장르 목록 112개 (나무위키 「웹소설/장르/목록」 목차) [O]

**대분류 — 남성향**: 한국식 이세계물, 미션물, 탑등반물, 게임빙의물, 던전운영물, 헌터물·레이드물, 성좌물, 대체역사물, 게임 판타지, 무협 웹소설, 판타지 웹소설, 정통 판타지, 명가물, 현대 판타지(현대 퓨전 판타지, 현대 이능력물, 좀비물, 아포칼립스물, 기업물, 직업물[스포츠 판타지, 인방물, 전문가물, 연예계물]), SF(스페이스 오페라, 사이버펑크, 스팀펑크, 퓨전펑크, 밀리터리 SF)

**대분류 — 여성향**: 로맨스 판타지(무협 로맨스, 악녀물, 악녀 빙의물, 여주 현판), 오메가버스, 사극 로맨스, 현대 로맨스, 여성향 연예계물(남돌물)

**대분류 — 성향 혼재**: 책빙의물(남성향/여성향), 아카데미물, 일상물·힐링물, 호러(오컬트, 격리 픽션, 코즈믹 호러)

**하위 — 남성향**: 정치물, 귀환물, 천마물, 망나니물, 천재물, 캐빨물, 용사물, 선협소설, 로우 파워물, 정통(향수적 정통 판타지, 정통 무협), 퓨전 무협, 커뮤니티물, 다중빙의물, 카드배틀물, 히어로물, 마법소녀물, 러브 코미디, 캠퍼스물, 동양 판타지, 순애물, 가상 역사 판타지, 남녀역전물, 던전물, 범죄물/피카레스크, 첩보물/현대 용병물, 개파조사물/시조물, 남성향 여주물

**하위 — 여성향**: BL, 계약물, 피폐물, 궁중암투물, 남주물, 팬픽(아이돌 팬픽), 여주판

**하위 — 성향 혼재**: 회귀물, TS물, 가족물(육아물, 아기물), 후회물, 이혼물, 성인 웹소설(제외), 클래스(야만전사물, 네크로맨서물)

**과거 유행(2000년대)**: 차원이동물, 이세계 환생물, 현대인 천재론, 이군깽, 영지물, 기갑물, 어반 판타지, 드래곤물, 현대 갑질물

**태그 예시**: 먼치킨, 상태창, 사이다, 하이 파워, 로우 파워, 노맨스, 후회남, 검은 머리

## 4. 숏폼 드라마 길이·플랫폼 (나무위키 「숏폼 드라마」) [O]

- 길이 용어: 롱폼 ≈ 60분(월화·수목·주말극), 미드폼 ≈ 20~30분(일일극·시트콤), 숏폼 ≈ 10분 내외 이하
- 국내 2024년 이후 "숏폼 드라마"는 흔히 **세로 1~2분 × 50~80화**를 가리킨다. "마이크로 드라마", "숏드라마", "버티컬 드라마"라고도 부른다.
- 특징: 빠른 컷 전환, **매회 클리프행어**, 등장인물 적음, 갈등·관계 진전이 빠름, 중국 원작의 컷 단위 현지 리메이크 관행
- 국내 결제 가능 플랫폼: 드라마박스, 탑릴스, 비글루, 숏챠, Shortime, 펄스픽, KITZ, 레진스낵
- 가로형 숏폼 드라마도 여전히 숏폼에 포함된다.

## 5. 영화·TV 장르 (위키백과 영문 「List of genres」 Film and television 절) [O]

Anthology · Art film/quality TV · **Crime**(Detective, Gong'an, Film noir/neo-noir, Gangster, Heroic bloodshed, Mafia, Yakuza, Heist, Hood, Mystery, Poliziotteschi, Vigilante) · Experimental(Absurdist, Surrealist) · Exploitation · **Gothic**(Gothic romance/sci-fi, Southern/Suburban/Urban gothic) · **Fantasy**(Contemporary, Urban, Dark, High/Epic, Fantasy comedy, Fairy tale, Fantastique, Historical fantasy, Magic realism, Science fantasy) · Miniseries/TV movie · Musical · Police procedural · **Romance**(Gothic, Paranormal, Period, Romance drama, Romantic thriller) · Serial(Dizi, Soap opera, Mystery box, Telenovela, Téléroman) · Social problem/Social thriller · Sports · **Thriller**(Mystery, Political, Psychological, Techno) · **Action/Adventure**(Superhero, Disaster, Girls with guns, Spy, Wuxia, Swashbuckler, Pirate) · **Animation**(Traditional/cel, CGI, Stop motion, Claymation, Puppetry) · **Comedy**(Action comedy, Bromance, Black comedy, Dramedy, Comedy horror, Zom-com, Comedy thriller, Gross-out, Mo lei tau, Mockumentary …) (이하 Horror, SF, War, Western 등은 같은 문서 후반)

위키백과(한) 「영화 장르」 형식·양식: 무성 영화, 흑백 영화, 유성 영화, 특수촬영 영화, 3-D 영화

## 6. DramaBox 장르 태그 50개 [O]

Werewolves, Avenge, Divine Tycoon, Love Triangle, Revenge, Paranormal, Cinderella, Underdog Rise, Son-in-Law, Secret Identity, Second-chance Love, Comedy, Marriage, Mafia, Forbidden Love, Uplifting Series, Strong Female Lead, Romance, CEO, Marriage Before Love, Fantasy, Information Gaps, Soulmate, Concealed Identity, Counterattack, Sweet Love, Suspense, Betrayal, Urban, Turbulent Love, Werewolf, Mystery, Super Power, Enemies to Lovers, Billionaire, Rebirth, Contract Lover, Toxic Love, Wealthy, Humor, True Love, Misunderstanding, Comeback, Toxic Relationship, Contract Marriage, Family, Time Travel, Bitter Love, Destiny, Twisted

## 7. 설계 반영 목록

| 반영 | 문서 |
|---|---|
| `target_orientation` 축 신설 | DES-19 §2.2 |
| `length_class`를 회당 길이 기준으로 재정의(`clip`/`micro_ep`/`short_ep`/`mid_ep`/`long_ep`/`feature`) | DES-19 §2.2, DES-18 예시, DES-21 표집 목표 |
| 웹소설 유래 하위 장르 시드 추가(§3) | DES-19 §4.7 |
| DramaBox 태그 대응(§6) | DES-19 §4.8 |
| 영화·TV 하위장르 시드(§5) | DES-19 §4.9 |
| 나무위키 분류 축과의 대응표 | DES-19 §4.10 |
| 성인물(성인 웹소설, 고수위 태그 등)은 제외 원칙 유지 | DES-19 §1-5 |

## 8. 한계

- 나무위키는 공동 편집 문서라 분류가 편집자 관점에 따라 다르다. 항목명은 **후보**이고, `verified` 승격에는 DES-19 §3.2의 두 출처 규칙을 적용한다.
- 웹소설 장르를 영상 장르로 옮기는 것은 [I]다. 영상으로 만들었을 때 화면 관습이 실제로 다른지는 DES-21 코퍼스 분석으로 확인한다.
- DramaBox 장르 페이지의 첫 화면만 읽었다. 하위 페이지와 다른 앱(ReelShort, ShortMax 등)은 아직 수집하지 않았다.
