"""Remote: upscale a video frame-by-frame with a Real-ESRGAN family model; audio copied."""
import sys, subprocess, hashlib, json, os, urllib.request, time
import numpy as np, torch
from spandrel import ModelLoader
MODELS = {"realesr-general-x4v3": ("https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.5.0/realesr-general-x4v3.pth",
                                   "8dc7edb9ac80ccdc30c3a5dca6616509367f05fbc184ad95b731f05bece96292"),
          "RealESRGAN_x4plus": ("https://github.com/xinntao/Real-ESRGAN/releases/download/v0.1.0/RealESRGAN_x4plus.pth",
                                "4fa0d38905f75ac06eb49a7951b426670021be3018265fd191d2125df9d682f1")}
src, dst, name, scale = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4])
url, digest = MODELS[name]
path = f"/content/{name}.pth"
if not os.path.exists(path): urllib.request.urlretrieve(url, path)
assert hashlib.sha256(open(path, "rb").read()).hexdigest() == digest, "model hash mismatch"
model = ModelLoader().load_from_file(path).cuda().eval().half()
probe = json.loads(subprocess.run(["ffprobe","-v","error","-select_streams","v:0","-show_entries","stream=width,height,r_frame_rate","-of","json",src],capture_output=True,text=True,check=True).stdout)["streams"][0]
w, h, rate = probe["width"], probe["height"], probe["r_frame_rate"]
ow, oh = w*scale, h*scale
dec = subprocess.Popen(["ffmpeg","-v","error","-i",src,"-f","rawvideo","-pix_fmt","rgb24","-"],stdout=subprocess.PIPE)
enc = subprocess.Popen(["ffmpeg","-v","error","-y","-f","rawvideo","-pix_fmt","rgb24","-s",f"{ow}x{oh}","-r",rate,"-i","-","-i",src,
                        "-map","0:v","-map","1:a?","-c:v","libx264","-crf","14","-preset","medium","-pix_fmt","yuv420p","-c:a","copy",dst],stdin=subprocess.PIPE)
n, t = 0, time.time()
with torch.no_grad():
    while True:
        buf = dec.stdout.read(w*h*3)
        if len(buf) < w*h*3: break
        x = torch.frombuffer(bytearray(buf), dtype=torch.uint8).view(h, w, 3).permute(2,0,1)[None].cuda().half().div(255)
        y = model(x)
        if y.shape[-1] != ow:
            y = torch.nn.functional.interpolate(y, size=(oh, ow), mode="bicubic", align_corners=False)
        enc.stdin.write(y.clamp(0,1).mul(255).round().byte()[0].permute(1,2,0).contiguous().cpu().numpy().tobytes())
        n += 1
enc.stdin.close(); enc.wait(); dec.wait()
assert enc.returncode == 0 and dec.returncode == 0
print(json.dumps({"frames": n, "seconds": round(time.time()-t, 2), "out": [ow, oh], "model": name, "model_sha256": digest}))
