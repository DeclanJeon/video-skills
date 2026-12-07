#!/usr/bin/env python3
"""Describe an awarded-film corpus without genre comparison or causal claims.
Drop-in candidate for video-skills/genre-kb/tools/."""
import argparse,json,statistics,time
from pathlib import Path

def load(p):
    try:return json.loads(Path(p).read_text(encoding='utf-8'))
    except Exception:return None

def q(vals):
    vals=sorted(float(x) for x in vals if isinstance(x,(int,float)))
    if not vals:return {}
    def pct(p):
        i=(len(vals)-1)*p;lo=int(i);hi=min(len(vals)-1,lo+1);f=i-lo
        return round(vals[lo]*(1-f)+vals[hi]*f,4)
    return {'n':len(vals),'p25':pct(.25),'p50':pct(.5),'p75':pct(.75),'mean':round(statistics.mean(vals),4)}

def dist_value(summary,key,value):
    cov=summary.get('vision_coverage') or 1
    for x in (summary.get('distributions') or {}).get(key) or []:
        if x.get('value')==value:return (x.get('share',0) or 0)/max(0.01,cov)
    return 0

def features(summary):
    return {
      'asl_s':summary.get('asl_s'),'shot_count':summary.get('shot_count'),'duration_s':summary.get('duration_s'),
      'cu_like_share':sum(dist_value(summary,'shot_size',x) for x in ['cu','ecu','mcu']),
      'wide_like_share':sum(dist_value(summary,'shot_size',x) for x in ['ls','mls','fs']),
      'insert_share':dist_value(summary,'shot_size','insert'),
      'low_key_share':dist_value(summary,'lighting_key','low_key'),
      'high_contrast_share':dist_value(summary,'lighting_contrast','high'),
      'warm_share':dist_value(summary,'color_temperature','warm'),
      'cool_share':dist_value(summary,'color_temperature','cool'),
      'static_image_motion_share':dist_value(summary,'image_motion_class','static_or_locked_proxy'),
      'push_pull_image_motion_share':dist_value(summary,'image_motion_class','push_in_proxy')+dist_value(summary,'image_motion_class','pull_back_proxy'),
      'hard_cut_proxy_share':dist_value(summary,'transition_proxy','hard_cut_proxy'),
      'silence_ratio':(summary.get('sound_global') or {}).get('silence_ratio'),
      'speech_segments':(summary.get('transcript') or {}).get('segment_count'),
    }

def describe(manifest_path):
    m=load(manifest_path);rows=[]
    for f in (m or {}).get('films') or []:
        s=load(f['summary_path'])
        if not s:continue
        rows.append({'film':f['film'],'vision_coverage':s.get('vision_coverage'),**features(s)})
    keys=[k for k in rows[0] if k not in ('film','vision_coverage')] if rows else []
    stats={k:q([r.get(k) for r in rows]) for k in keys}
    prevalence={}
    for k in keys:
        vals=[r.get(k) for r in rows if isinstance(r.get(k),(int,float))]
        prevalence[k]={'ge_0.2':sum(1 for v in vals if v>=.2),'ge_0.35':sum(1 for v in vals if v>=.35),'n':len(vals)}
    return {'created_at':time.strftime('%Y-%m-%d %H:%M:%S'),'corpus_type':(m or {}).get('corpus_type'),'film_count':len(rows),'metrics':stats,'prevalence':prevalence,'films':rows,'publication_rule':'describe only; no winning-causality or genre-discrimination claim without a control group'}

def main():
    ap=argparse.ArgumentParser();ap.add_argument('manifest');ap.add_argument('out')
    a=ap.parse_args();r=describe(a.manifest);Path(a.out).parent.mkdir(parents=True,exist_ok=True);Path(a.out).write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({'films':r['film_count'],'out':a.out},ensure_ascii=False))
if __name__=='__main__':main()
