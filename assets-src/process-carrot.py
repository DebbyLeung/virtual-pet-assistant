"""Repair carrot-bag variants: slice the two 3x2 carrot sheets
(rows=poses, cols=none/lace/santa heads, all carrot body), chroma-key
magenta, fit each cell onto the 512x768 canvas at the exact bbox the old
carrot asset occupied."""
import numpy as np
from PIL import Image
import os

SRC = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(SRC, "..", "client", "src", "assets")

SHEETS = {
    ("main", "pet"): "media-generation-create-a-clean-3-column-by-2-r-0-2a60139f-afc9-4f64-8548-83eabc000719.webp",
    ("feed", "reminder"): "media-generation-create-a-clean-3-column-by-2-r-0-7f894765-40dc-43b2-8471-57eedfab35a9.webp",
}
HEADS = ["none", "lace", "santa"]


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
        for c, head in enumerate(HEADS):
            cell = key(sheet.crop((c * cw, r * ch, (c + 1) * cw, (r + 1) * ch)))
            sprite = cell.crop(alpha_bbox(cell))
            path = os.path.join(OUT, f"mochi-{pose}-{head}-carrot.webp")
            old_bb = alpha_bbox(Image.open(path).convert("RGBA"))
            tw, th = old_bb[2] - old_bb[0], old_bb[3] - old_bb[1]
            scale = min(tw / sprite.width, th / sprite.height)
            sprite = sprite.resize(
                (max(1, round(sprite.width * scale)), max(1, round(sprite.height * scale))),
                Image.LANCZOS,
            )
            canvas = Image.new("RGBA", (512, 768), (0, 0, 0, 0))
            x = old_bb[0] + (tw - sprite.width) // 2
            y = old_bb[3] - sprite.height
            canvas.alpha_composite(sprite, (x, y))
            canvas.save(path, quality=90)
            print(path, canvas.size, alpha_bbox(canvas), os.path.getsize(path) // 1024, "KB")
print("done")

# --- head consistency pass ---
# The generated carrot sheets drew the lace bow smaller/paler (and flipped
# side on feed/reminder) and flipped the Santa pom on main/pet vs the
# none/scarf variants. Paste each head from the matching *-none variant
# (same pose) over the carrot body, erasing the old head first, so lace /
# Santa look identical across body items. Offsets align head alpha; cuts sit
# at the neck (feed cut keeps the held carrot greens).
CUTS = {("main", "lace"): 300, ("pet", "lace"): 320, ("feed", "lace"): 285,
        ("reminder", "lace"): 330, ("main", "santa"): 365, ("pet", "santa"): 365,
        ("feed", "santa"): 285, ("reminder", "santa"): 330}
OFFSETS = {("main", "lace"): (-9, 0), ("main", "santa"): (-14, 0),
           ("pet", "lace"): (33, 0), ("pet", "santa"): (2, 0),
           ("feed", "lace"): (-53, 0), ("feed", "santa"): (-51, 0),
           ("reminder", "lace"): (-14, 0), ("reminder", "santa"): (-12, 0)}
for (pose, head), cut in CUTS.items():
    src = np.asarray(Image.open(os.path.join(OUT, f"mochi-{pose}-{head}-none.webp")).convert("RGBA")).astype(np.float32)
    tgt = np.asarray(Image.open(os.path.join(OUT, f"mochi-{pose}-{head}-carrot.webp")).convert("RGBA")).astype(np.float32)
    dx, dy = OFFSETS[(pose, head)]
    shifted = np.zeros_like(src)
    y0, y1 = max(0, dy), min(768, 768 + dy)
    x0, x1 = max(0, dx), min(512, 512 + dx)
    shifted[y0:y1, x0:x1] = src[y0 - dy:y1 - dy, x0 - dx:x1 - dx]
    mask = np.zeros((768, 512), dtype=np.float32)
    mask[:cut] = 1
    mask[cut - 40:cut] = np.linspace(1, 0, 40, dtype=np.float32)[:, None]
    out = tgt.copy()
    erase = np.zeros((768, 512), bool)
    erase[:cut - 40] = True
    feather = np.zeros((768, 512), bool)
    feather[cut - 40:cut] = True
    erase |= feather & ~(shifted[:, :, 3] > 200)
    out[erase] = 0
    m = (shifted[:, :, 3] / 255.0) * mask
    for c in range(3):
        out[:, :, c] = shifted[:, :, c] * m + out[:, :, c] * (1 - m)
    out[:, :, 3] = np.maximum(out[:, :, 3], shifted[:, :, 3] * mask)
    path = os.path.join(OUT, f"mochi-{pose}-{head}-carrot.webp")
    Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), "RGBA").save(path, quality=90)
    print("head-comp", path)
