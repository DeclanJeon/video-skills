import json,subprocess,hashlib,os,concurrent.futures as cf
RAW='raw2'
Q=["1분 드라마","쇼츠 드라마 반전","짧은 공포 영상","1분 공포","짧은 광고 아이디어","재밌는 광고 쇼츠","쇼츠 상황극","커플 상황극","직장인 공감 상황극","학교 상황극 쇼츠","반전 영상 쇼츠","AI 쇼츠 영상","역사 쇼츠","과학 쇼츠","동물 다큐 쇼츠","요리 쇼츠","제품 리뷰 쇼츠","뷰티 튜토리얼 쇼츠","운동 쇼츠","댄스 쇼츠","pov shorts","skit shorts","horror shorts story","satisfying shorts","life hack shorts","animation shorts story","ai generated short film","funny commercial shorts","mini vlog shorts","motivational shorts"]
def run(q):
    f=f"{RAW}/yt3-{hashlib.md5(q.encode()).hexdigest()[:10]}.json"
    if os.path.exists(f): return q,'cached'
    try:
        r=subprocess.run(['flucto','search',q,'--platform','youtube','--limit','50','--json'],capture_output=True,text=True,timeout=120)
        d=json.loads(r.stdout);d['_cat']='short';d['_q']=q;d['_p']='youtube'
        json.dump(d,open(f,'w'),ensure_ascii=False);v=d.get('videos',[])
        return q,d.get('status'),len(v),sum(1 for x in v if (x.get('duration') or 999)<=90)
    except Exception as e: return q,'ERR',str(e)[:100]
with cf.ThreadPoolExecutor(4) as ex:
    for r in ex.map(run,Q): print(r,flush=True)
