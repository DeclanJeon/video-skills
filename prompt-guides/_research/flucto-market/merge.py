import json,glob,csv,collections
seen={};n=0
for f in glob.glob('raw/*.json'):
    d=json.load(open(f))
    for r,v in enumerate(d['videos'],1):
        n+=1
        k=v['id']
        if k in seen: seen[k]['queries'].append(d['_q']);continue
        seen[k]=dict(id=k,url=v.get('originalUrl'),title=v['title'],uploader=v.get('uploader'),views=v.get('view_count'),duration=v.get('duration'),cat=d['_cat'],queries=[d['_q']],rank=r)
rows=list(seen.values())
for r in rows: r['queries']='|'.join(r['queries'])
w=csv.DictWriter(open('videos.csv','w',newline=''),fieldnames=rows[0].keys());w.writeheader();w.writerows(rows)
print(n,len(rows),collections.Counter(r['cat'] for r in rows))
print('shorts<=60s',sum(1 for r in rows if r['duration'] and r['duration']<=60),'null views',sum(1 for r in rows if r['views'] is None))
