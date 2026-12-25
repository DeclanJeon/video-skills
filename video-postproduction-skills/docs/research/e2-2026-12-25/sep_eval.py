import numpy as np, soundfile as sf, glob, json
r=lambda p: sf.read(p)[0]
v,b,m=r('voice.wav'),r('bgm.wav'),r('mix.wav')
d=r(glob.glob('*(Vocals)*.wav')[0]); i=r(glob.glob('*(Instrumental)*.wav')[0])
n=min(map(len,(v,b,m,d,i))); v,b,m,d,i=(x[:n] for x in (v,b,m,d,i))
def sisdr(e,t):
    e=e.ravel()-e.mean(); t=t.ravel()-t.mean()
    p=t*(e@t)/(t@t)
    return 10*np.log10((p@p)/((e-p)@(e-p)))
db=lambda x:20*np.log10(np.sqrt(np.mean(x**2))+1e-12)
print(json.dumps(dict(dur_s=n/44100, mix_to_voice=sisdr(m,v), dlg=sisdr(d,v), S1=sisdr(d,v)-sisdr(m,v),
 mix_to_bgm=sisdr(m,b), res=sisdr(i,b), S2=sisdr(i,b)-sisdr(m,b), S3_null_dbfs=db(m-(d+i)), peak=dict(mix=float(abs(m).max()),dlg=float(abs(d).max()),res=float(abs(i).max()))),indent=1))
