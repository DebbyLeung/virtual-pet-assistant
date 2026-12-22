"""Repair lace variants: slice the two 3x2 lace sheets (rows=poses,
cols=none/scarf/carrot), chroma-key magenta, and fit each cell onto the
512x768 canvas at the exact bbox the old lace asset occupied, so switching
head items does not change rabbit size/position. Also cleans acc-lace
(stray blob removed, trimmed, pink edge strengthened)."""
import numpy as np
from PIL import Image, ImageEnhance
import os

SRC = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(SRC, "..", "client", "src", "assets")

SHEETS = {
    ("main", "pet"): "media-generation-create-a-clean-3-column-by-2-r-0-6a9b1d37-6089-4a80-8253-f2a275d05713.webp",
    ("feed", "reminder"): "media-generation-create-a-clean-3-column-by-2-r-0-58f7c520-2c91-473e-adab-25e0893429c2.webp",
}
BODIES = ["none", "scarf", "carrot"]


def key(im):
    a = np.asarray(im.convert("RGB")).astype(np.int16)
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    m = np.minimum(r, b) - g
    alpha = np.clip((110 - m) / 70.0, 0, 1)
    rgb = a.astype(np.float32)
    spill = (alpha > 0) & (alpha < 1)
    excess = np.maximum(0, np.minimum(r, b) - g - 30)
    rgb[..., 0] -= np.where(spill, excess * 0.8, 0)
    rgb[..., 2] -= np.where(spill, excess * 0.8, 0)
    out = np.dstack([np.clip(rgb, 0, 255), alpha * 255]).astype(np.uint8)
    return Image.fromarray(out, "RGBA")


def alpha_bbox(im):
    return im.getchannel("A").point(lambda v: 255 if v > 12 else 0).getbbox()


for poses, fname in SHEETS.items():
    sheet = Image.open(os.path.join(SRC, fname)).convert("RGB")
    w, h = sheet.size
    cw, ch = w // 3, h // 2
    for r, pose in enumerate(poses):
        for c, body in enumerate(BODIES):
            cell = key(sheet.crop((c * cw, r * ch, (c + 1) * cw, (r + 1) * ch)))
            bb = alpha_bbox(cell)
            sprite = cell.crop(bb)
            path = os.path.join(OUT, f"mochi-{pose}-lace-{body}.webp")
            old_bb = alpha_bbox(Image.open(path).convert("RGBA"))
            tw, th = old_bb[2] - old_bb[0], old_bb[3] - old_bb[1]
            scale = min(tw / sprite.width, th / sprite.height)
            sprite = sprite.resize(
                (max(1, round(sprite.width * scale)), max(1, round(sprite.height * scale))),
                Image.LANCZOS,
            )
            canvas = Image.new("RGBA", (512, 768), (0, 0, 0, 0))
            x = old_bb[0] + (tw - sprite.width) // 2
            y = old_bb[3] - sprite.height  # bottom-aligned like the old asset
            canvas.alpha_composite(sprite, (x, y))
            canvas.save(path, quality=90)
            print(path, canvas.size, alpha_bbox(canvas), os.path.getsize(path) // 1024, "KB")

# acc-lace closet thumbnail: keep largest component, trim, deepen pink edge.
from collections import deque

acc_path = os.path.join(OUT, "acc-lace.webp")
acc = Image.open(acc_path).convert("RGBA")
a = np.array(acc)
mask = a[..., 3] > 12
h, w = mask.shape
pts = set(map(tuple, np.argwhere(mask)))
best = []
while pts:
    seed = pts.pop()
    comp = [seed]
    q = deque([seed])
    while q:
        y, x = q.popleft()
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            n = (y + dy, x + dx)
            if n in pts:
                pts.discard(n)
                comp.append(n)
                q.append(n)
    if len(comp) > len(best):
        best = comp
keep = np.zeros_like(mask)
for y, x in best:
    keep[y, x] = True
a[~keep, 3] = 0
acc = Image.fromarray(a, "RGBA").crop(alpha_bbox(Image.fromarray(a, "RGBA")))
acc = ImageEnhance.Color(acc).enhance(1.35)
acc = ImageEnhance.Contrast(acc).enhance(1.05)
acc.save(acc_path, quality=90)
print(acc_path, acc.size, os.path.getsize(acc_path) // 1024, "KB")
print("done")
