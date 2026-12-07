#!/usr/bin/env python3
"""Build a genre-kb-style manifest for the Higgsfield awarded-AI-film corpus.
Drop-in candidate for video-skills/genre-kb/tools/. Reads film-summary.json files; does not copy media."""
import argparse,json,hashlib,time
from pathlib import Path

def load(p):
    try:return json.loads(Path(p).read_text(encoding='utf-8'))
    except Exception:return None

def sha(p):
    h=hashlib.sha256();h.update(Path(p).read_bytes());return h.hexdigest()

def build(root):
    root=Path(root);films=[]
    for p in sorted((root/'09_merged').glob('*/film-summary.json')):
        s=load(p)
        if not s:continue
        films.append({'film':s['film'],'summary_path':str(p),'summary_sha256':sha(p),'shot_count':s.get('shot_count'),'duration_s':s.get('duration_s'),'vision_coverage':s.get('vision_coverage'),'category':None,'source':'higgsfield_talent_contest_2026'})
    return {'corpus_type':'awarded_ai_film','control_group':None,'created_at':time.strftime('%Y-%m-%d %H:%M:%S'),'source_root':str(root),'films':films,'limitations':['all films are winners; no non-winning control group','vision labels are single-pass inferred labels','image motion is 2D proxy, not a camera solve']}

def main():
    ap=argparse.ArgumentParser();ap.add_argument('analysis_root');ap.add_argument('out')
    a=ap.parse_args();m=build(a.analysis_root);Path(a.out).parent.mkdir(parents=True,exist_ok=True);Path(a.out).write_text(json.dumps(m,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({'films':len(m['films']),'out':a.out},ensure_ascii=False))
if __name__=='__main__':main()
