#!/usr/bin/env python3
"""나레이션 대본 → 문장별 TTS 계획 → 조립 → 쉼 QA. 근거: SNS/90_infra/data/narration-rhythm/P1~P3.
대본 표기(한 줄 = 한 문장/호흡 단위): 줄 앞 `/`=일반 쉼, `//`=핵심 한 줄 앞쉼, `///`=상한 쉼. `**문장**`=핵심 한 줄(앞뒤 쉼 자동).
쉼 표(초, P2): en 일반 .25 / 핵심 앞 .70 뒤 .40 / 상한 1.0, ko 일반 .12 / 핵심 앞 .40 뒤 .40 / 상한 .70. 어떤 쉼도 상한을 넘지 않는다.
명령: plan(비용 없음, cast 명령 출력) | assemble(문장 wav들 조립) | qa(실측 쉼 검증) | render(cast 호출, --approve-spend 필요: 크레딧 소모)."""
import argparse,json,re,shlex,subprocess,sys,tempfile,os
GAP={'en':dict(normal=.25,hl_pre=.70,hl_post=.40,cap=1.0),'ko':dict(normal=.12,hl_pre=.40,hl_post=.40,cap=.70)}
def parse(text):
    units=[]
    for raw in text.splitlines():
        line=raw.strip()
        if not line or line.startswith('#') or re.match(r'^(lang|voice)\s*:',line): continue
        m=re.match(r'^(/{1,3})\s*(.*)$',line); level=len(m.group(1)) if m else 0; body=m.group(2) if m else line
        hl=bool(re.match(r'^\*\*.+\*\*$',body)); body=body.strip('*').strip()
        if body: units.append(dict(text=body,level=level,highlight=hl))
    return units
def meta(text):
    d={'lang':'ko','voice':''}
    for raw in text.splitlines():
        m=re.match(r'^(lang|voice)\s*:\s*(\S+)',raw.strip())
        if m: d[m.group(1)]=m.group(2)
    return d
def plan_gaps(units,lang):
    g=GAP[lang];out=[]
    def pre(u):
        if u['level']==3: return g['cap']
        if u['level']==2 or (u['highlight'] and u['level']==0): return g['hl_pre']
        return g['normal']
    def post(u): return g['hl_post'] if u['highlight'] else g['normal']
    for a,b in zip(units,units[1:]): out.append(round(min(max(post(a),pre(b)),g['cap']),3))
    return out
def cast_cmd(units,i,voice,out):
    c=['cast',units[i]['text'],'--voice-id',voice,'--model','ssfm-v30','--emotion','smart','--remove-silence-ms','0','--format','wav','--out',out]
    if i>0:c+=['--prev-text',units[i-1]['text']]
    if i<len(units)-1:c+=['--next-text',units[i+1]['text']]
    return c
def dur(f): return float(subprocess.check_output(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',f]))
def trim(f):
    """클립 앞뒤 무음을 제거(-45dB). TTS 클립에 남는 0.05~0.1s 무음이 계획 쉼을 어긋나게 하는 것을 막는다."""
    tmp=f+'.trim.wav'
    subprocess.check_call(['ffmpeg','-loglevel','error','-y','-i',f,'-af','silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.02,areverse,silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.02,areverse','-c:a','pcm_s16le',tmp])
    os.replace(tmp,f)
def assemble(files,gaps,out):
    assert len(gaps)==len(files)-1
    tmp=tempfile.mkdtemp();lst=[]
    for i,f in enumerate(files):
        o=f'{tmp}/s{i}.wav';subprocess.check_call(['ffmpeg','-loglevel','error','-y','-i',f,'-ac','1','-ar','44100','-c:a','pcm_s16le',o]);lst.append(o)
        if i<len(gaps):
            g=f'{tmp}/g{i}.wav';subprocess.check_call(['ffmpeg','-loglevel','error','-y','-f','lavfi','-i','anullsrc=r=44100:cl=mono','-t',f'{gaps[i]:.3f}','-c:a','pcm_s16le',g]);lst.append(g)
    open(f'{tmp}/l.txt','w').write(''.join(f"file '{x}'\n" for x in lst))
    subprocess.check_call(['ffmpeg','-loglevel','error','-y','-f','concat','-safe','0','-i',f'{tmp}/l.txt','-c:a','pcm_s16le',out])
def silences(f,noise='-45dB',d=0.05):
    r=subprocess.run(['ffmpeg','-hide_banner','-i',f,'-af',f'silencedetect=noise={noise}:d={d}','-f','null','-'],capture_output=True,text=True).stderr
    st=[float(x) for x in re.findall(r'silence_start: (-?[\d.]+)',r)];du=[float(x) for x in re.findall(r'silence_duration: ([\d.]+)',r)]
    return list(zip(st,du))
def qa(files,gaps,assembled,tol=0.05,edge_max=0.05):
    """각 문장 클립 앞뒤 무음 ≤edge_max, 조립본의 계획 쉼 위치에 실측 무음이 계획 길이 ±tol로 존재."""
    issues=[]
    for f in files:
        d=dur(f)
        for s,l in silences(f,'-40dB',0.03):
            if s<0.02 and l>edge_max: issues.append(f'{os.path.basename(f)}: 앞 무음 {l:.2f}s')
            if s+l>d-0.02 and l>edge_max: issues.append(f'{os.path.basename(f)}: 뒤 무음 {l:.2f}s')
    t=0.0;sil=silences(assembled)
    for i,g in enumerate(gaps):
        t+=dur(files[i]);hit=[(s,l) for s,l in sil if abs(s-t)<0.12]
        if not hit or abs(max(l for _,l in hit)-g)>tol: issues.append(f'쉼 {i+1}: 계획 {g:.2f}s, 실측 {max([l for _,l in hit],default=0):.2f}s')
        t+=g
    return issues
def main():
    ap=argparse.ArgumentParser();sp=ap.add_subparsers(dest='cmd',required=True)
    p=sp.add_parser('plan');p.add_argument('script');p.add_argument('--outdir',default='narration_out')
    r=sp.add_parser('render');r.add_argument('script');r.add_argument('--outdir',default='narration_out');r.add_argument('--approve-spend',action='store_true')
    a=ap.parse_args();t=open(a.script).read();m=meta(t);u=parse(t);g=plan_gaps(u,m['lang'])
    plan=dict(lang=m['lang'],voice=m['voice'],units=u,gaps=g,cmds=[shlex.join(cast_cmd(u,i,m['voice'] or '<VOICE_ID>',f'{a.outdir}/s{i:02d}.wav')) for i in range(len(u))])
    if a.cmd=='plan': print(json.dumps(plan,ensure_ascii=False,indent=1));return
    if not a.approve_spend: sys.exit('render는 Typecast 크레딧을 소모한다. --approve-spend 로 명시 승인 후 실행.')
    if not m['voice']: sys.exit('voice: <id> 필요')
    os.makedirs(a.outdir,exist_ok=True);files=[]
    for i in range(len(u)):
        out=f'{a.outdir}/s{i:02d}.wav';subprocess.check_call(cast_cmd(u,i,m['voice'],out));trim(out);files.append(out)
    assemble(files,g,f'{a.outdir}/narration.wav');iss=qa(files,g,f'{a.outdir}/narration.wav')
    print('QA OK' if not iss else '\n'.join(iss));sys.exit(1 if iss else 0)
if __name__=='__main__': main()
