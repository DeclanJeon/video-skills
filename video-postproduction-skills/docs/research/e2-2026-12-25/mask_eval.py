import sys,time,json,glob,numpy as np,torch
from PIL import Image
from sam2.build_sam import build_sam2_video_predictor
s=sys.argv[1]; pts=np.array(json.loads(sys.argv[2]),np.float32)
p=build_sam2_video_predictor('configs/sam2.1/sam2.1_hiera_t.yaml','/home/declan/.venvs/pp-e2/models/sam2.1_hiera_tiny.pt',device='cpu')
t=time.time(); masks={}
with torch.inference_mode():
    st=p.init_state(s)
    p.add_new_points_or_box(st,frame_idx=0,obj_id=1,points=pts,labels=np.ones(len(pts),np.int32))
    for f,_,logits in p.propagate_in_video(st): masks[f]=(logits[0,0]>0).numpy()
el=time.time()-t; n=len(masks)
iou=[(masks[i]&masks[i+1]).sum()/max(1,(masks[i]|masks[i+1]).sum()) for i in range(n-1)]
area=[float(masks[i].mean()) for i in range(n)]
print(json.dumps(dict(clip=s,frames=n,empty=sum(a==0 for a in area),iou_mean=float(np.mean(iou)),iou_min=float(np.min(iou)),iou_min_at=int(np.argmin(iou)),area_range=[min(area),max(area)],elapsed_s=round(el,1),s_per_frame=round(el/n,2))))
tiles=[]
for i in np.linspace(0,n-1,12).astype(int):
    im=np.array(Image.open(f'{s}/{i:05d}.jpg').convert('RGB'),float); m=masks[i]
    im[m]=im[m]*.45+np.array([255,0,200])*.55
    tiles.append(Image.fromarray(im.astype(np.uint8)).resize((270,480)))
sheet=Image.new('RGB',(270*6,960))
for k,x in enumerate(tiles): sheet.paste(x,(270*(k%6),480*(k//6)))
sheet.save(f'{s}_mask_sheet.jpg')
