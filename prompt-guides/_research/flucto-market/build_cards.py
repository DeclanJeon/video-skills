"""candidates.csv → cards/catalog/*.md (카드마다 verify 블록). 라우터 검증 통과분만 쓴다. 실패는 build_failures.csv."""
import csv,json,re,sys,yaml,collections
from pathlib import Path
from library_defs import C,S
HERE=Path(__file__).resolve().parent; PG=HERE.parent.parent; SK=PG.parent
sys.path.insert(0,str(SK/'video-preproduction-skills/scripts'))
import genre_profile as gp
AX=yaml.safe_load(open(HERE/'library-axes.yaml')); ST=json.load(open(HERE/'axis_stats.json'))
# 수요 태그 조회
tag_of={}
for f,d in AX['content'].items():
    for k,v in d.items(): tag_of[(f,k)]=v['tag']
OUT_NOUN={'ad':'광고 영상','mv':'뮤직비디오','doc':'다큐멘터리','long':'크리에이터 영상'}
LEN={'shorts_vertical':lambda f:f"유튜브 쇼츠 세로 네이티브 9:16 {dict(ad=30,mv=45).get(f,60)}초",
     'mid_horizontal':lambda f:f"유튜브 롱폼 {dict(mv=4,doc=8).get(f,5)}분",
     'long_horizontal':lambda f:f"유튜브 롱폼 {dict(doc=20,mv=6).get(f,15)}분"}
PLAT={'shorts_vertical':'youtube_shorts','mid_horizontal':'youtube_longform','long_horizontal':'youtube_longform'}
LEN_KO={'shorts_vertical':'쇼츠·릴스 세로 (≤60초)','mid_horizontal':'미드폼 (3–10분)','long_horizontal':'롱폼 (10분+)'}
ROUTE_STRUCT={'animation_2d':'R-ANIM-2D','anim_3d':'R-ANIM-3D','webtoon_motion':'R-MOTION-COMIC','narration_stills':'R-STILLS'}
ROUTE_FAM={'ad':'R-LIVE','mv':'R-MV','doc':'R-NARRATION','drama':'R-LIVE'}
def drama_noun(length,content):
    if any(a=='format' for a,_ in C[content].get('expect',[])): return ''
    return {'shorts_vertical':'숏드라마','mid_horizontal':'웹드라마','long_horizontal':'단편영화'}[length]
def expects(d,key):
    if d['kind']=='new': return [('content_kind' if d in C.values() else 'device',key)]
    return list(d['expect'])
def build_row(r):
    out,src,ck,sk,lk=r['out_family'],r['src_family'],r['content'],r['structure'],r['length']
    c,s=C[ck],S[sk]
    noun=drama_noun(lk,ck) if out=='drama' else ('' if out==src else OUT_NOUN[out])
    if out=='drama' and out!=src: noun=drama_noun(lk,ck)
    if out==src and out!='drama': noun=''
    core=' '.join(x for x in [c['phrase'],s['phrase'],noun] if x)
    lp=LEN[lk](out)
    phrase=f"{{한 줄 소재}}로 {core} {lp} 만들어줘 (기획까지)"
    test=re.sub(r"\{[^}]*\}","소재",phrase)
    exp=[]
    for a,v in expects(c,ck)+expects(s,sk):
        if a=='format' and out!=src: continue   # 교차 카드: 출력 형식이 소재의 형식을 대체
        exp.append((a,v))
    # content_kind/device 새 값
    spec={'phrases':[test],'overlays_include':[f"O-PLATFORM:{PLAT[lk]}"],'axes_include':{}}
    for a,v in exp: spec['axes_include'].setdefault(a,[]).append(v)
    route=ROUTE_STRUCT.get(sk) or ('R-ANIM-2D' if ck=='animation_story' else None) or ROUTE_FAM.get(out)
    if route is None:  # long 등: 실제 라우터 판정을 exact_route로 핀 (경로 미검증 금지, 8회차)
        route=gp.build(test)['route']
    spec['route']=route; spec['route_bucket']='exact_route'
    spec['forbidden_routes']=['R-CAPTION-ONLY','R-BRANDED-SHORTS-EDIT']
    if sk=='silent_no_dialog': spec['overlays_include'].append('O-SILENT')
    return phrase,spec
def check(spec):
    g=gp.build(spec['phrases'][0]); errs=[]
    if 'route' in spec and g['route']!=spec['route']: errs.append(f"route {g['route']}!={spec['route']}")
    for o in spec.get('overlays_include',[]):
        if o not in g['overlays']: errs.append(f"overlay 누락 {o}")
    for a,vs in spec.get('axes_include',{}).items():
        if a=='direction.sound': got=[g['axes'].get('direction',{}).get('sound')]
        else: got=g['axes'].get(a,{}).get('values',[])
        for v in vs:
            if v not in got: errs.append(f"{a}={v} 누락(실제 {got})")
    return errs
def main():
    rows=[r for r in csv.DictReader(open(HERE/'candidates.csv')) if not (r['content']=='animation_story' and r['structure'] in ('animation_2d','anim_3d'))]
    ok=collections.defaultdict(list); fail=[]
    for r in rows:
        phrase,spec=build_row(r); errs=check(spec)
        if errs: fail.append((r['rank'],r['id'],r['title'],phrase,'; '.join(errs))); continue
        ok[r['out_family']].append((r,phrase,spec))
    with open(HERE/'build_failures.csv','w',newline='') as f:
        w=csv.writer(f);w.writerow(['rank','id','title','phrase','errors']);w.writerows(fail)
    print('pass',sum(len(v) for v in ok.values()),'fail',len(fail),{k:len(v) for k,v in ok.items()})
    cnt=collections.Counter()
    for _,_,_,_,e in fail:
        for x in e.split('; '): cnt[re.sub(r"\(실제.*","",x)]+=1
    print(cnt.most_common(25))
    return ok
if __name__=='__main__': main()
