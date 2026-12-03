import json,glob,csv,re,statistics as st,itertools,collections,yaml
Y=yaml.safe_load(open('../../../video-preproduction-skills/concept-benchmark/references/genre-aliases.yaml'))['aliases']
# 보조 사전: 라우터에 없는 비드라마 장르·연출 신호
EXTRA={
 'ad_type':{'perfume_beauty':['perfume','향수','cosmetic','화장품','beauty','뷰티','skincare','lipstick'],'auto':['car ','자동차','bmw','mercedes','hyundai','tesla','porsche','audi'],'food_bev':['coca','pepsi','beer','맥주','food','음료','burger','mcdonald','coffee','커피','라면'],'tech':['iphone','apple','samsung','galaxy','launch','keynote','tech'],'fashion':['fashion','패션','gucci','chanel','dior','nike','adidas','prada'],'superbowl':['super bowl','슈퍼볼'],'ugc':['ugc'],'ai_ad':['ai ad','ai 광고','ai commercial','ai generated ad']},
 'mv_type':{'performance':['performance','퍼포먼스','dance practice','안무','choreography','live stage'],'live_session':['live session','라이브','live at','acoustic','unplugged','tiny desk'],'story_mv':['story ver','스토리','drama ver','short film','mv drama','뮤비 드라마'],'lyric':['lyric','가사'],'ai_mv':['ai music video','ai mv','suno','udio'],'kpop':['kpop','k-pop','bts','blackpink','newjeans','aespa','ive','twice','stray kids','seventeen','le sserafim']},
 'doc_type':{'history':['history','역사','조선','고려','ancient','war ','전쟁','empire','제국'],'nature':['nature','자연','animal','동물','wildlife','ocean','바다'],'true_crime':['true crime','실화','사건','murder','살인','serial killer','범죄','case'],'human':['인물','휴먼','life of','삶','인생','story of'],'investigative':['고발','탐사','investigation','exposed','scandal'],'science':['science','과학','universe','우주','physics','quantum','brain','뇌'],'economy':['경제','economy','money','돈','부자','stock','주식','투자'],'mystery':['미스터리','mystery','unsolved','미해결','괴담','unexplained','conspiracy']},
 'device':{'pov':['pov','1인칭','시점'],'twist':['반전','twist','plot twist','ending'],'one_take':['one take','원테이크','oner','single shot'],'found_footage':['found footage','cctv','bodycam','블랙박스','파운드'],'asmr':['asmr'],'reaction':['reaction','리액션','반응'],'recap':['요약','결말','줄거리','recap','explained','ending explained','몰아보기'],'silent':['no dialogue','대사 없는','무성','silent'],'challenge':['challenge','챌린지'],'mukbang':['mukbang','먹방'],'animation':['animation','애니메이션','animated','3d','2d'],'ai':[' ai ','ai ','인공지능','sora','veo','kling','runway','midjourney'],'vertical':['#shorts','shorts','쇼츠','세로'],'storytime':['썰','사연','storytime','실화'],'cinematic':['cinematic','시네마틱','4k','anamorphic'],'interview':['interview','인터뷰'],'sketch':['콩트','skit','sketch','상황극'],'compilation':['compilation','모음','몰아보기','best of'],'how_to':['how to','tutorial','튜토리얼','방법','하는 법'],'countdown':['top 10','top10','순위','best 5','가지'] }}
def norm(s): return re.sub(r'\s+','',s.lower())
TAG=[]
for ax,vals in list(Y.items())+list(EXTRA.items()):
    for v,al in vals.items():
        for a in al:
            a2=norm(a)
            if len(a2)>=2: TAG.append((ax,v,a2))
rows={};
for f in glob.glob('raw/*.json')+glob.glob('raw2/*.json'):
    d=json.load(open(f))
    for x in d.get('videos',[]):
        k=(x.get('platform'),x['id'])
        if k in rows: rows[k]['q'].add(d['_q']);continue
        rows[k]=dict(platform=x.get('platform'),id=x['id'],url=x.get('originalUrl'),title=x['title'],uploader=x.get('uploader'),views=x.get('view_count'),duration=x.get('duration'),cat=d['_cat'],q={d['_q']})
for r in rows.values():
    t=norm(' '+r['title']+' ')
    tags=set()
    for ax,v,a in TAG:
        if a in t:
            if ax=='mv_type' and r['cat'] not in ('mv','short'): continue
            if ax=='ad_type' and r['cat'] not in ('ad','short'): continue
            if ax=='doc_type' and r['cat']=='mv': continue
            tags.add(f'{ax}.{v}')
    # 짧은 영문 오탐 방지: 'mv','2d','3d','sf','cf' 등은 단어 경계 요구
    r['tags']=sorted(tags)
    d=r['duration']; r['len']='short<=90s' if d and d<=90 else 'mid<=10m' if d and d<=600 else 'long>10m' if d else 'unknown'
rows=list(rows.values())
with open('videos_all.csv','w',newline='') as w:
    c=csv.writer(w);c.writerow(['platform','id','url','title','uploader','views','duration','len','cat','queries','tags'])
    for r in rows:c.writerow([r['platform'],r['id'],r['url'],r['title'],r['uploader'],r['views'],r['duration'],r['len'],r['cat'],'|'.join(sorted(r['q'])),'|'.join(r['tags'])])
V=lambda xs:[x['views'] for x in xs if x['views'] is not None]
by=collections.defaultdict(list)
for r in rows:
    for t in r['tags']+['len.'+r['len'],'cat.'+r['cat']]: by[t].append(r)
stats={t:dict(n=len(xs),med=int(st.median(V(xs))) if V(xs) else 0,p75=int(st.quantiles(V(xs),n=4)[2]) if len(V(xs))>=4 else 0) for t,xs in by.items()}
json.dump(stats,open('axis_stats.json','w'),ensure_ascii=False,indent=0)
pair=collections.defaultdict(list)
for r in rows:
    for a,b in itertools.combinations(sorted(r['tags']),2):
        if a.split('.')[0]!=b.split('.')[0] or a.startswith('device'): pair[(a,b)].append(r)
P=[(a,b,len(xs),int(st.median(V(xs)))) for (a,b),xs in pair.items() if len(xs)>=4 and V(xs)]
P.sort(key=lambda x:-x[3]);json.dump(P,open('pair_stats.json','w'),ensure_ascii=False)
print('rows',len(rows),collections.Counter(r['platform'] for r in rows),collections.Counter(r['len'] for r in rows))
print('untagged',sum(1 for r in rows if not r['tags']))
for t,s in sorted(stats.items(),key=lambda x:-x[1]['med']):
    if s['n']>=8: print(f"{t:40s} n={s['n']:4d} med={s['med']:>10,}")
