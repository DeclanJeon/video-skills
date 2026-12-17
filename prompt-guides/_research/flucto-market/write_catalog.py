import json,collections,sys
from pathlib import Path
import build_cards as B
ok=B.main()
PG=B.PG; out=PG/'cards'/'catalog'; out.mkdir(parents=True,exist_ok=True)
KO={'drama':'드라마','ad':'광고','mv':'뮤직비디오','doc':'다큐','long':'롱폼·크리에이터'}
ORDER=['drama','ad','mv','doc','long']
def demand(r):
    v=int(float(r['content_median_views']))
    return f"소재 수요 중앙 조회수 약 {v:,}회 ({'YouTube 검색 표본 실측' if r['content_measured']=='True' else '표본 부족 — 계열 중앙값 대체, 추정'}). 점수 {r['score']} (기준일 2026-12, status: {'verified' if r['content_measured']=='True' else 'unverified'})"
import hashlib,re
MARK=re.compile(r"\n<!-- generated-sha: ([0-9a-f]{12}) -->\n?$")
def body_sha(body): return hashlib.sha256(body.encode('utf-8')).hexdigest()[:12]
def edited(path,new_body):
    """사람이 고친 카드인가. 마커가 있으면 본문 해시와 비교, 없으면(구버전 생성물) 새 생성 본문과 같을 때만 자동 생성으로 본다."""
    t=path.read_text(encoding='utf-8'); m=MARK.search(t)
    if m is None: return t.rstrip("\n")!=new_body.rstrip("\n")
    return body_sha(t[:m.start()].rstrip("\n"))!=m.group(1)
idx=[];skipped=[];written=0
for f in ORDER: (out/f).mkdir(parents=True,exist_ok=True)
for f in ORDER:
    for r,phrase,spec in sorted(ok[f],key=lambda x:int(x[0]['rank'])):
        c,s=B.C[r['content']],B.S[r['structure']]
        spec=dict(spec); spec['id']=r['id']
        ax=', '.join(f"{a}={'/'.join(v)}" for a,v in spec['axes_include'].items())
        L=[f"# {r['title']}","",
           f"`{r['id']}` · {KO[f]} · 길이: {B.LEN_KO[r['length']]} · 대장 No.{r['rank']}","",
           "**복붙 문장**",f"> {phrase}","",
           f"**연출 포인트**: {c['note']}. {s['note']}.","",
           f"**수요 근거**: {demand(r)}","",
           f"**기대 결과**: route `{spec['route']}` · {' '.join('`'+o+'`' for o in spec['overlays_include'])} · {ax}","",
           f"<!-- verify: {json.dumps(spec,ensure_ascii=False)} -->",""]
        fn=f"{f}/{r['id']}.md"
        body='\n'.join(L)
        if (out/fn).exists() and edited(out/fn,body):
            skipped.append(fn)
        else:
            (out/fn).write_text(body.rstrip("\n")+f"\n\n<!-- generated-sha: {body_sha(body.rstrip(chr(10)))} -->\n",encoding='utf-8'); written+=1
        idx.append((f,r['rank'],r['title'],fn))
# 인덱스
I=["# 카드 카탈로그 인덱스\n"]
for f in ORDER:
    I.append(f"\n## {KO[f]} ({sum(1 for x in idx if x[0]==f)})\n")
    I+= [f"- {rk}. [{t}]({fn})" for ff,rk,t,fn in idx if ff==f]
(out/'INDEX.md').write_text('\n'.join(I)+'\n',encoding='utf-8')
live={fn for _,_,_,fn in idx}
orphans=sorted(str(p.relative_to(out)) for f in ORDER for p in (out/f).glob('*.md') if str(p.relative_to(out)) not in live)
print({f:len(ok[f]) for f in ORDER},sum(len(v) for v in ok.values()),'written',written)
if skipped: print('사람이 고친 카드 — 덮어쓰지 않음:',*skipped,sep='\n  ')
if orphans: print('후보에서 빠진 카드(삭제하지 않음, 검토 필요):',*orphans,sep='\n  ')
