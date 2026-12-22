import numpy as np
from PIL import Image
import os

SRC = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(SRC, "..", "assets")

def key(path):
    im = Image.open(path).convert("RGB")
    a = np.asarray(im).astype(np.int16)
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    m = np.minimum(r, b) - g  # magenta dominance; bg ~255, subject <40
    alpha = np.clip((110 - m) / 70.0, 0, 1)
    # despill semi-transparent fringe
    rgb = a.astype(np.float32)
    spill = (alpha > 0) & (alpha < 1)
    excess = np.maximum(0, np.minimum(r, b) - g - 30)
    rgb[..., 0] -= np.where(spill, excess * 0.8, 0)
    rgb[..., 2] -= np.where(spill, excess * 0.8, 0)
    out = np.dstack([np.clip(rgb, 0, 255), alpha * 255]).astype(np.uint8)
    return Image.fromarray(out, "RGBA")

def quadrants(im):
    w, h = im.size
    return {
        "tl": im.crop((0, 0, w // 2, h // 2)),
        "tr": im.crop((w // 2, 0, w, h // 2)),
        "bl": im.crop((0, h // 2, w // 2, h)),
        "br": im.crop((w // 2, h // 2, w, h)),
    }

def trim(im, pad=6):
    bbox = im.getchannel("A").point(lambda v: 255 if v > 12 else 0).getbbox()
    if not bbox:
        return im
    x0, y0, x1, y1 = bbox
    x0 = max(0, x0 - pad); y0 = max(0, y0 - pad)
    x1 = min(im.width, x1 + pad); y1 = min(im.height, y1 + pad)
    return im.crop((x0, y0, x1, y1))

poses_sheet = key(os.path.join(SRC, "media-generation-edit-the-first-image-into-a-2x-0-e819ce00-489f-4789-8b18-949a3a6f4db0.webp"))
acc_sheet = key(os.path.join(SRC, "media-generation-watercolour-kawaii-2-5d-illust-0-94b590e7-65cf-43f3-8aab-164f6e20769e.webp"))

from collections import deque
def largest(im):
    a=np.asarray(im)
    mask=a[...,3]>12
    h,w=mask.shape
    seen=np.zeros_like(mask)
    best=[]
    ys,xs=np.where(mask)
    pts=set(zip(ys.tolist(),xs.tolist()))
    while pts:
        seed=pts.pop(); comp=[seed]; q=deque([seed]); seen[seed]=True
        while q:
            y,x=q.popleft()
            for dy,dx in ((1,0),(-1,0),(0,1),(0,-1)):
                n=(y+dy,x+dx)
                if n in pts:
                    pts.discard(n); comp.append(n); q.append(n)
        if len(comp)>len(best): best=comp
    keep=np.zeros_like(mask)
    for y,x in best: keep[y,x]=True
    out=a.copy(); out[~keep,3]=0
    return Image.fromarray(out,"RGBA")

pq = quadrants(poses_sheet)
poses = {"main": trim(largest(pq["tl"])), "pet": trim(largest(pq["tr"])), "feed": trim(largest(pq["bl"])), "reminder": trim(largest(pq["br"]))}
# common canvas: center-x, bottom-aligned
W = max(p.width for p in poses.values())
H = max(p.height for p in poses.values())
print("pose canvas", W, H, {k: p.size for k, p in poses.items()})
for name, p in poses.items():
    canvas = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    canvas.alpha_composite(p, ((W - p.width) // 2, H - p.height))
    canvas.save(os.path.join(OUT, f"mochi-{name}.webp"), quality=90)

aq = quadrants(acc_sheet)
accs = {
    "santa": trim(aq["tl"]).transpose(Image.FLIP_LEFT_RIGHT),
    "lace": trim(aq["tr"]),
    "scarf": trim(aq["bl"]),
    "carrot": trim(aq["br"]),
}
for name, p in accs.items():
    print(name, p.size)
    p.save(os.path.join(OUT, f"acc-{name}.webp"), quality=90)
print("done")
