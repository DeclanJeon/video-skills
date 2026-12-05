import cv2, numpy as np, json
X="proj_x/04_board/previs/"
flat={"C (retest, 30%)":"proj_c/04_board/previs/S01-C01/v2v_S01-C01.mp4","V1 (30%)":X+"S01-C11/v2v_S01-C11.mp4","V2 (30%)":X+"S01-C12/v2v_S01-C12.mp4",
      "V3 (30%)":X+"S01-C13/v2v_S01-C13.mp4","M (45%)":X+"S01-C14/v2v_S01-C14.mp4","B (no size sentence)":"proj/04_board/previs/S01-C01/v2v_S01-C01.mp4"}
F_PX=35/36*1280
def exp_x(n): t=n/119; return 640+F_PX*(-2.2+4.4*t)/(6-1.4*t)
def load(p):
    cap=cv2.VideoCapture(p); o=[]
    while True:
        ok,f=cap.read()
        if not ok: break
        o.append(f)
    return o
def win_flat(img):                               # validated earlier: light-blue window
    hsv=cv2.cvtColor(img,cv2.COLOR_BGR2HSV)
    m=((hsv[...,0]>=95)&(hsv[...,0]<=110)&(hsv[...,1]>20)&(hsv[...,1]<90)&(hsv[...,2]>200)); ys,xs=np.nonzero(m)
    return None if len(xs)<2000 else (float(np.percentile(xs,99)-np.percentile(xs,1)), float(np.percentile(ys,99)-np.percentile(ys,1)))
def jacket_flat(img):                            # validated earlier: strict orange
    hsv=cv2.cvtColor(img,cv2.COLOR_BGR2HSV)
    m=((hsv[...,0]>=5)&(hsv[...,0]<=20)&(hsv[...,1]>150)&(hsv[...,2]>150)); ys,xs=np.nonzero(m)
    return float(np.median(xs)) if len(xs)>=500 else None
def growth(series):
    pts=[(n,v) for n,v in series if v is not None]
    if len(pts)<6: return None
    f=np.polyfit([n for n,_ in pts],[v for _,v in pts],1); return round((np.polyval(f,100)/np.polyval(f,0)-1)*100,1)
res={}
idx=list(range(0,101,10))
for k,p in flat.items():
    fr=load(p); ws=[(n,win_flat(fr[n])) for n in idx]
    jx=[(n,jacket_flat(fr[n])) for n in idx]; g=[(n,x) for n,x in jx if x is not None]
    err=float(np.mean([abs(x-exp_x(n)) for n,x in g])); corr=float(np.corrcoef([x for _,x in g],[exp_x(n) for n,_ in g])[0,1])
    sat=[float((cv2.cvtColor(fr[n],cv2.COLOR_BGR2HSV)[...,1]/255<0.12).mean()) for n in idx]
    res[k]={"detector":"flat (light-blue window, strict orange)","window_growth_w_pct":growth([(n,None if w is None else w[0]) for n,w in ws]),
            "window_growth_h_pct":growth([(n,None if w is None else w[1]) for n,w in ws]),"jacket_err_px":round(err,1),"jacket_corr":round(corr,4),
            "low_sat_ratio":round(float(np.mean(sat)),3)}
# 3D profile (D): bright low-saturation window rectangle, brown-orange jacket; lower confidence, different detector
fr=load(X+"S01-C15/v2v_S01-C15.mp4")
def win3d(img):
    hsv=cv2.cvtColor(img,cv2.COLOR_BGR2HSV); H,W=hsv.shape[:2]
    m=((hsv[...,2]>158)&(hsv[...,1]<95)).astype(np.uint8); m[int(H*.55):]=0
    m=cv2.morphologyEx(m,cv2.MORPH_OPEN,np.ones((5,5),np.uint8)); n,lab,st,_=cv2.connectedComponentsWithStats(m)
    if n<2: return None
    i=1+int(np.argmax(st[1:,cv2.CC_STAT_AREA])); x,y,w,h,a=st[i]; return (w,h) if a>3000 else None
def jacket3d(img):
    hsv=cv2.cvtColor(img,cv2.COLOR_BGR2HSV); H,W=hsv.shape[:2]
    m=((hsv[...,0]>=4)&(hsv[...,0]<=22)&(hsv[...,1]>120)&(hsv[...,2]>95)); m[:int(H*.18)]=0; m[int(H*.60):]=0; ys,xs=np.nonzero(m)
    return float(np.median(xs)) if len(xs)>800 else None
ws=[(n,win3d(fr[n])) for n in idx]; jx=[(n,jacket3d(fr[n])) for n in idx]; g=[(n,x) for n,x in jx if x is not None]
sat=[float((cv2.cvtColor(fr[n],cv2.COLOR_BGR2HSV)[...,1]/255<0.12).mean()) for n in idx]
res["D (3D refs, 30%)"]={"detector":"3d (bright low-sat window box height; brown-orange jacket) - lower confidence",
    "window_growth_w_pct":None,"window_growth_h_pct":growth([(n,None if w is None else float(w[1])) for n,w in ws]),
    "jacket_err_px":round(float(np.mean([abs(x-exp_x(n)) for n,x in g])),1),"jacket_corr":round(float(np.corrcoef([x for _,x in g],[exp_x(n) for n,_ in g])[0,1]),4),
    "low_sat_ratio":round(float(np.mean(sat)),3)}
for k,v in res.items(): print(f"{k:24s}", v["window_growth_w_pct"], v["window_growth_h_pct"], v["jacket_err_px"], v["jacket_corr"], v["low_sat_ratio"])
json.dump(res,open("metrics_all.json","w"),indent=1,ensure_ascii=False)
base=[res[k] for k in ("C (retest, 30%)","V1 (30%)","V2 (30%)","V3 (30%)")]
for key in ("window_growth_w_pct","window_growth_h_pct"):
    v=np.array([b[key] for b in base]); print(key,"baseline n=4 (30pct sentence): mean %.1f sd %.1f min %.1f max %.1f"%(v.mean(),v.std(ddof=1),v.min(),v.max()))
