import cv2, numpy as np, sys, json
def frames(p, step):
    c=cv2.VideoCapture(p); out=[]; i=0
    while True:
        ok,f=c.read()
        if not ok or i>=120: break
        if i%step==0: out.append(cv2.cvtColor(cv2.resize(f,(640,360)),cv2.COLOR_BGR2GRAY))
        i+=1
    return out
def traj(fr):
    orb=cv2.ORB_create(2000); bf=cv2.BFMatcher(cv2.NORM_HAMMING,crossCheck=True)
    # chain consecutive-frame similarity transforms -> cumulative log-scale, rotation, tx, ty
    cum=np.array([0.,0.,0.,0.]); res=[cum.copy()]; inl=[1.0]
    for a,b in zip(fr[:-1],fr[1:]):
        ka,da=orb.detectAndCompute(a,None); kb,db=orb.detectAndCompute(b,None)
        if da is None or db is None or len(ka)<8 or len(kb)<8: res.append(cum.copy()); inl.append(0); continue
        m=bf.match(da,db)
        if len(m)<8: res.append(cum.copy()); inl.append(0); continue
        pa=np.float32([ka[x.queryIdx].pt for x in m]); pb=np.float32([kb[x.trainIdx].pt for x in m])
        M,mask=cv2.estimateAffinePartial2D(pa,pb,method=cv2.RANSAC,ransacReprojThreshold=3)
        if M is None: res.append(cum.copy()); inl.append(0); continue
        s=np.hypot(M[0,0],M[1,0]); r=np.arctan2(M[1,0],M[0,0])
        cum=cum+np.array([np.log(s),r,M[0,2],M[1,2]]); res.append(cum.copy()); inl.append(float(mask.mean()))
    return np.array(res), np.array(inl)
step=4
A,ia=traj(frames(sys.argv[1],step)); B,ib=traj(frames(sys.argv[2],step))
names=["logscale","rot","tx","ty"]; out={}
for k,n in enumerate(names):
    a,b=A[:,k],B[:,k]; rng=max(np.ptp(a),1e-6)
    out[n]={"plate_total":float(a[-1]),"v2v_total":float(b[-1]),
            "corr":float(np.corrcoef(a,b)[0,1]) if np.std(a)>1e-9 and np.std(b)>1e-9 else None,
            "rmse_over_plate_range":float(np.sqrt(np.mean((a-b)**2))/rng)}
out["inlier_mean"]={"plate":float(ia.mean()),"v2v":float(ib.mean())}
print(json.dumps(out,indent=1))
