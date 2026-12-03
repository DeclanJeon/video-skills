"""라우터 확장 설치(멱등): taxonomy.ext.yaml 새 축 2개, genre-aliases.yaml 별칭·함의, genre_profile.CARD."""
import re
from pathlib import Path
from library_defs import C,S
R=Path('../../../video-preproduction-skills'); REF=R/'concept-benchmark/references'
MARK='# [library-expansion]'
IMPL={'ad_type':'format.cf','mv_type':'format.music_video','doc_type':'format.short_doc'}
IMPL_ONE={'video_essay':'format.explainer','movie_recap':'format.explainer','how_to':'format.explainer','countdown':'format.explainer'}
def q(s): return "'"+s.replace("'","''")+"'"
# taxonomy
t=(REF/'concept-taxonomy.ext.yaml').read_text()
if MARK not in t:
    groups={}
    for k,v in C.items():
        if v['kind']=='new': groups.setdefault(v['group'],[]).append(k)
    ax=f"{MARK} content_kind/device\n- id: content_kind\n  select: one\n  required: false\n  groups:\n"
    for g,ks in groups.items(): ax+=f"  - id: {g}\n    items:\n"+''.join(f"    - id: {k}\n" for k in ks)
    ax+="- id: device\n  select: many\n  max: 2\n  required: false\n  groups:\n  - id: device\n    items:\n"+''.join(f"    - id: {k}\n" for k,v in S.items() if v['kind']=='new')
    t=t.replace("add_items:\n",ax+"add_items:\n",1)
    t=t.replace("new_axes:\n","- content_kind\n- device\nnew_axes:\n",1) if False else t
    t=re.sub(r"(selection_order_append:\n(?:- \w+\n)+)",lambda m:m.group(1)+"- content_kind\n- device\n",t,1)
    (REF/'concept-taxonomy.ext.yaml').write_text(t)
# aliases
a=(REF/'genre-aliases.yaml').read_text()
if MARK not in a:
    sec=f"  {MARK}\n  content_kind:\n"
    for k,v in C.items():
        if v['kind']=='new': sec+=f"    {k}: [{', '.join(v['aliases'])}]\n"
    sec+="  device:\n"
    for k,v in S.items():
        if v['kind']=='new': sec+=f"    {k}: [{', '.join(v['aliases'])}]\n"
    a=a.replace("implies:\n",sec+"implies:\n",1)
    imp=''
    for k,v in C.items():
        if v['kind']!='new': continue
        t_=IMPL.get(v['group']) or IMPL_ONE.get(k)
        if t_: imp+=f"  content_kind.{k}: [{t_}]\n"
    a=a.replace("negative: {}",imp+"negative: {}",1)
    (REF/'genre-aliases.yaml').write_text(a)
g=(R/'scripts/genre_profile.py').read_text()
if '"device": 2' not in g:
    g=g.replace('CARD = {"genre": 2, "subgenre": 3, "platform": 2}','CARD = {"genre": 2, "subgenre": 3, "platform": 2, "device": 2}',1)
    (R/'scripts/genre_profile.py').write_text(g)
print('installed')
