import json,subprocess,hashlib,os,concurrent.futures as cf
RAW='raw2'; os.makedirs(RAW,exist_ok=True)
Q=[(p,q) for p in ['tiktok'] for q in ["drama skit","pov storytelling","plot twist short","horror short","comedy skit","product ad","ugc ad","music video","dance challenge","mini documentary","storytime","asmr","korean drama","ai video","cinematic edit","revenge story","love story","history facts","science explained","mukbang"]]
Q+=[('youtube',q) for q in ["#shorts drama","#shorts plot twist","#shorts horror","#shorts comedy skit","#shorts ad commercial","#shorts music video","#shorts documentary","#shorts story","#shorts asmr","#shorts history","#shorts science","#shorts ai film","#shorts 사이다","#shorts 반전","#shorts 썰","#shorts 공포","#shorts 광고","#shorts 뮤비","#shorts 다큐","#shorts 웹드라마"]]
def run(a):
    p,q=a;f=f"{RAW}/{p}-{hashlib.md5(q.encode()).hexdigest()[:10]}.json"
    if os.path.exists(f): return p,q,'cached'
    try:
        r=subprocess.run(['flucto','search',q,'--platform',p,'--limit','50','--json'],capture_output=True,text=True,timeout=120)
        d=json.loads(r.stdout);d['_cat']='short';d['_q']=q;d['_p']=p
        json.dump(d,open(f,'w'),ensure_ascii=False);return p,q,d.get('status'),len(d.get('videos',[])),[s.get('status') for s in d.get('sources',[])]
    except Exception as e: return p,q,'ERR',str(e)[:100]
with cf.ThreadPoolExecutor(3) as ex:
    for r in ex.map(run,Q): print(r,flush=True)
