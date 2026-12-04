import cv2, numpy as np, sys, json
def load(p):
    c=cv2.VideoCapture(p); out=[]; i=0
    while True:
        ok,f=c.read()
        if not ok or i>=120: break
        g=cv2.cvtColor(cv2.resize(f,(160,90),interpolation=cv2.INTER_AREA),cv2.COLOR_BGR2GRAY).astype(np.float32)
        g=cv2.GaussianBlur(g,(0,0),2)
        gx=cv2.Sobel(g,cv2.CV_32F,1,0); gy=cv2.Sobel(g,cv2.CV_32F,0,1)
        out.append(np.hypot(gx,gy)); i+=1
    return out
def ncc(a,b):
    a=a-a.mean(); b=b-b.mean(); return float((a*b).sum()/(np.linalg.norm(a)*np.linalg.norm(b)+1e-9))
A=load(sys.argv[1]); B=load(sys.argv[2]); n=min(len(A),len(B))
same=[ncc(A[i],B[i]) for i in range(n)]
# control: V2V frame vs plate frame offset by 24 frames (1s) -> how much does correlation fall if camera were off
ctrl=[ncc(A[i],B[min(i+24,n-1)]) for i in range(n-24)]
print(json.dumps({"frames":n,"edge_ncc_mean":round(np.mean(same),3),"edge_ncc_min":round(min(same),3),"edge_ncc_p10":round(float(np.percentile(same,10)),3),"control_offset_1s_mean":round(np.mean(ctrl),3)}))
