import json,subprocess,sys,hashlib,concurrent.futures as cf,os,time
RAW='flucto-market/raw'
Q={
'drama':["로맨스 단편 드라마","스릴러 단편영화","공포 단편영화","복수극 사이다 드라마","웹드라마 로맨틱코미디","미스터리 추리 단편","SF 단편영화","가족 드라마 단편","시대극 사극 단편","느와르 단편영화","코미디 콩트 단편","학원물 웹드라마","판타지 AI 단편영화","AI 드라마 숏폼","sci-fi short film","horror short film","romance short film","thriller short film","crime noir short film","comedy sketch","micro drama series","vertical drama reelshort"],
'ad':["감성 광고 영상","브랜드 필름 캠페인","화장품 광고 영상","자동차 광고 영상","패션 브랜드 영상","식품 음료 광고","UGC 광고 영상","제품 촬영 광고 영상","AI 생성 광고","celebrated commercial ad","product commercial cinematic","brand film storytelling","super bowl ad","fashion film","perfume commercial","tech product launch video"],
'mv':["뮤직비디오 연출","kpop 뮤직비디오","인디 뮤직비디오 스토리","lyric video 리릭비디오","AI music video","cinematic music video","performance video 퍼포먼스 영상","live session video","conceptual music video"],
'doc':["다큐멘터리 영상","미스터리 다큐","역사 다큐 영상","자연 다큐","인물 다큐 휴먼","범죄 다큐","사회 고발 다큐","documentary short","true crime documentary","video essay","explainer documentary","문화사 영상 에세이"],
'long':["브이로그 롱폼","스토리텔링 롱폼 영상","사연 영상 사이다","미스터리 썰 영상","경제 설명 영상","과학 설명 영상","영화 리뷰 요약","shorts 유튜브 쇼츠 바이럴","1분 쇼츠 스토리","tiktok storytelling","reels 릴스 숏폼 연출","faceless youtube channel","AI 영상 채널","애니메이션 스토리 영상","ASMR 영상","먹방 영상","여행 시네마틱 영상","challenge 챌린지 영상","reaction 영상","interview 인터뷰 영상"],
}
def run(a):
    cat,q=a
    f=f"{RAW}/{hashlib.md5(q.encode()).hexdigest()[:10]}.json"
    if os.path.exists(f): return q,'cached'
    try:
        r=subprocess.run(['flucto','search',q,'--platform','youtube','--limit','50','--json'],capture_output=True,text=True,timeout=90)
        d=json.loads(r.stdout); d['_cat']=cat; d['_q']=q
        json.dump(d,open(f,'w'),ensure_ascii=False); return q,d.get('status'),len(d.get('videos',[]))
    except Exception as e: return q,'ERR',str(e)[:80]
jobs=[(c,q) for c,l in Q.items() for q in l]
with cf.ThreadPoolExecutor(4) as ex:
    for r in ex.map(run,jobs): print(r,flush=True)
