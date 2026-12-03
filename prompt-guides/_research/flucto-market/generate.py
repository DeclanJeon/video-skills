"""교집합 카드 후보 생성. library-axes.yaml + axis_stats.json + pair_stats.json → candidates.csv
카드 단위 = (출력 계열, 소재, 연출 구조). 길이는 규칙으로 배정(조회수 미사용).
점수 = log10(소재 수요) + 0.3*log10(구조 수요) + 교차 0.15 + 공출현 가점 0.2. 미측정은 계열 중앙값, measured=False."""
import yaml,json,math,csv,collections
A=yaml.safe_load(open('library-axes.yaml'));S=json.load(open('axis_stats.json'))
P={tuple(sorted((a,b))):m for a,b,n,m in json.load(open('pair_stats.json'))}
prior={f:S[f'cat.{f}']['med'] for f in A['families']}
def dem(tag,pr):
    return (S[tag]['med'],True) if tag and tag in S and S[tag]['n']>=8 else (pr,False)
L=lambda x:math.log10(max(x,1000))
LR={s:l for l,ss in A['length_rule'].items() for s in ss}
def length(fam,sk):
    if sk in LR: return LR[sk]
    return 'shorts_vertical' if fam=='ad' else 'mid_horizontal'
EXISTING={('drama','joseon_historical','ink_storybook'),('drama','revenge_cider','narration_stills')}
OUT_KO={'drama':'드라마','ad':'광고','mv':'뮤직비디오','doc':'다큐','long':'롱폼/크리에이터'}
rows=[]
def add(out,src,ck,c,sk,s,cross):
    if c['tag'] and c['tag']==s['tag']: return            # 자기중복
    if (out,ck,sk) in EXISTING: return
    cd,cm=dem(c['tag'],prior[src]); sd,sm=dem(s['tag'],prior[out])
    pair=P.get(tuple(sorted((c['tag'],s['tag']))),0) if c['tag'] and s['tag'] else 0
    lk=length(out,sk)
    rows.append(dict(id=f"{out}.{src}-{ck}.{sk}",out_family=out,src_family=src,content=ck,structure=sk,length=lk,
      title=f"{c['ko']} × {s['ko']}"+(f" → {OUT_KO[out]}" if cross else ''),length_ko=A['length'][lk]['ko'],
      score=round(L(cd)+0.3*L(sd)+(0.15 if cross else 0)+(0.2 if pair>cd else 0),3),
      content_median_views=cd,content_measured=cm,structure_measured=sm,pair_median=pair,
      cross=cross,router_ready=bool(c['router']) and not cross))
for f in A['families']:
    for ck,c in A['content'][f].items():
        for sk,s in A['structure'].items():
            if f in s['fits']: add(f,f,ck,c,sk,s,False)
for x in A['cross']:
    for ck in x['contents']:
        c=A['content'][x['from']][ck]
        for sk,s in A['structure'].items():
            if x['to'] in s['fits']: add(x['to'],x['from'],ck,c,sk,s,True)
import os
json.dump([[r['id'],r['title']] for r in rows],open('combos.json','w'),ensure_ascii=False)
PL=json.load(open('plausibility.json')) if os.path.exists('plausibility.json') else {}
for r in rows:
    p=PL.get(r['id']); r['plausibility']=p
    if p is not None: r['score']=round(r['score']+1.5*(p-0.5),3)
rows=[r for r in rows if r['plausibility'] is None or r['plausibility']>=0.6]
rows.sort(key=lambda r:-r['score'])
pick=[]
for fam,q in A['quota'].items():
    fr=[r for r in rows if r['out_family']==fam]
    nsrc=len({(r['src_family'],r['content']) for r in fr})
    cap=math.ceil(q/nsrc)+2; ccap=math.ceil(q*0.35)
    cc=collections.Counter();sc=collections.Counter();n=0;crossn=0
    for r in fr:
        k=(r['src_family'],r['content'])
        if n>=q or cc[k]>=cap or sc[r['structure']]>=max(8,q//6): continue
        if r['cross'] and crossn>=ccap: continue
        cc[k]+=1;sc[r['structure']]+=1;n+=1;crossn+=r['cross'];pick.append(r)
# 커버리지 보장: 소재(출력=원 계열)당 최소 3장, 연출 구조당 최소 6장. 쿼터를 넘어도 채운다(브릿지가 어떤 소재든 카드를 찾게 하려는 것)
chosen={r['id'] for r in pick}
def fill(keyf,minimum,only_native):
    cnt=collections.Counter(keyf(r) for r in pick)
    keys={keyf(r) for r in rows if (not only_native or not r['cross'])}
    for k in sorted(keys):
        need=minimum-cnt[k]
        for r in rows:
            if need<=0: break
            if keyf(r)==k and r['id'] not in chosen and (not only_native or not r['cross']):
                pick.append(r);chosen.add(r['id']);need-=1
fill(lambda r:(r['out_family'],r['src_family'],r['content']),3,True)
fill(lambda r:r['structure'],6,False)
pick.sort(key=lambda r:-r['score'])
for i,r in enumerate(pick,1): r['rank']=i
w=csv.DictWriter(open('candidates.csv','w',newline=''),fieldnames=['rank']+[k for k in pick[0] if k!='rank']);w.writeheader();w.writerows(pick)
C=collections.Counter
print('combos',len(rows),'selected',len(pick),'unique ids',len({r['id'] for r in pick}))
print(C(r['out_family'] for r in pick));print(C(r['length'] for r in pick))
print('cross',sum(r['cross'] for r in pick),'router_ready',sum(r['router_ready'] for r in pick),'content_measured',sum(r['content_measured'] for r in pick))
for fam in A['quota']:
    print('--',fam);[print(' ',r['rank'],r['score'],r['title'],'|',r['length_ko']) for r in [x for x in pick if x['out_family']==fam][:6]]
