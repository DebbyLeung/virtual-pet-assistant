#!/usr/bin/env python3
"""Angle B becomes a true three-quarter rabbit (user: save B as 底圖).

Source storyboard (user-confirmed B):
  <source-image>
The central rabbit only is extracted as a real transparent PNG
cutout (alpha channel, background alpha = 0; checkerboard is only a
preview background and is never baked into any asset) — baked
checkerboard, labels, dashed leader lines, petals and text never enter
the app. Face identity is the storyboard rabbit's own pixels (only the
pink leader-line dashes crossing the fur are inpainted).

Angle A (base-a + A layers) is untouched. The old front-facing B layers
are backed up once to assets-src/layers-front-b/ and the existing B
accessory/prop artwork (lace, Santa, scarf, carrot bag, petting hand,
reminder calendar) is refitted to the new B geometry by
scale/rotate/translate, so accessory identity/colours are preserved and
nothing is regenerated per combination. Occlusion (ear tips + front
paws) and the pet paw layers are extracted from the new base itself, so
the bag strap never covers the paws (袋唔遮手). All layers share the
512x768 canvas; the new base bbox sits at x68-446, y22-750, matching
Angle A's footprint.
"""
import shutil
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy import ndimage

ROOT = Path(__file__).resolve().parent.parent
L = ROOT / "client/src/assets/layers"
BACKUP = ROOT / "assets-src/layers-front-b"
STORYBOARD = Path.home() / (
    "<source-image>"
    "media-generation-create-storyboard-preview-on-b-0-"
    "bcdc5116-2a44-426c-940b-3af15eaabd89.webp"
)
W, H = 512, 768
B_FILES = [
    "base-b.webp", "head-b-lace.webp", "head-b-santa.webp",
    "body-b-scarf.webp", "body-b-carrot.webp", "occl-b.webp",
    "prop-hand-b.webp", "prop-paws-b.webp", "prop-pawtips-b.webp",
    "prop-calendar.webp",
]


def save(img, name):
    # Real transparent PNG (alpha background = 0). Checkerboard is only
    # ever a preview background, never baked into an asset.
    png_name = name.replace(".webp", ".png")
    arr = np.array(img)
    arr[arr[:, :, 3] == 0, :3] = 0
    Image.fromarray(arr, "RGBA").save(L / png_name, optimize=True)
    print("wrote", png_name, img.getchannel("A").getbbox())


# --- 0. one-time backup of the old front-facing B layers ---
BACKUP.mkdir(exist_ok=True)
for name in B_FILES:
    if not (BACKUP / name).exists():
        shutil.copy2(L / name, BACKUP / name)
        print("backed up", name)


def load_old(name):
    return Image.open(BACKUP / name).convert("RGBA")


# --- 1. extract the storyboard rabbit (transparent cutout) ---
box = (280, 460, 930, 1640)  # generous crop around the central rabbit
crop = np.array(
    Image.open(STORYBOARD).convert("RGB").crop(box)).astype(np.int16)
r, g, b = crop[:, :, 0], crop[:, :, 1], crop[:, :, 2]
spread = (np.maximum(np.maximum(r, g), b)
          - np.minimum(np.minimum(r, g), b))
checker = (spread <= 7) & (np.minimum(np.minimum(r, g), b) > 222)
lab, _ = ndimage.label(checker)
border = set(np.unique(np.concatenate(
    [lab[0, :], lab[-1, :], lab[:, 0], lab[:, -1]]))) - {0}
fg = ~np.isin(lab, list(border))
deep = (r - g > 55) & (g < 175) & (r > 140)  # label text / leader lines
fg2 = fg & ~ndimage.binary_dilation(deep, iterations=2)
lab2, n2 = ndimage.label(fg2)
sizes = ndimage.sum(np.ones_like(lab2), lab2, range(1, n2 + 1))
mask = lab2 == (1 + int(np.argmax(sizes)))  # rabbit = largest component
mask = ndimage.binary_opening(
    ndimage.binary_closing(mask, iterations=2), iterations=2)
# fill small enclosed holes (pale inner-ear/fur pockets), keep real gaps
inv = ~mask
labh, nh = ndimage.label(inv)
borderh = set(np.unique(np.concatenate(
    [labh[0, :], labh[-1, :], labh[:, 0], labh[:, -1]]))) - {0}
for i in range(1, nh + 1):
    if i not in borderh and (labh == i).sum() < 3000:
        mask[labh == i] = True
lab3, n3 = ndimage.label(mask)
sizes = ndimage.sum(np.ones_like(lab3), lab3, range(1, n3 + 1))
mask = lab3 == (1 + int(np.argmax(sizes)))


def seg_dist(p1, p2):
    yy, xx = np.mgrid[0:mask.shape[0], 0:mask.shape[1]]
    x1, y1 = p1[0] - box[0], p1[1] - box[1]
    x2, y2 = p2[0] - box[0], p2[1] - box[1]
    dx, dy = x2 - x1, y2 - y1
    t = np.clip(((xx - x1) * dx + (yy - y1) * dy) / (dx * dx + dy * dy), 0, 1)
    return np.hypot(xx - (x1 + t * dx), yy - (y1 + t * dy))


# pink leader-line dashes crossing the fur -> inpaint (interior only, so
# diffusion never pulls checkerboard into the silhouette edge)
pinkish = (r - g > 16) & (r > 170)
bad = np.zeros_like(mask)
for p1, p2, rad in [((250, 802), (392, 852), 7), ((740, 722), (930, 718), 7),
                    ((615, 1185), (905, 1028), 7), ((240, 1295), (405, 1242), 8),
                    ((845, 1342), (955, 1328), 7)]:
    bad |= (seg_dist(p1, p2) < rad) & pinkish
bad |= ndimage.binary_dilation(deep, iterations=3)
bad &= ndimage.binary_erosion(mask, iterations=7)
# repair the cheek notch where the face leader line cut the silhouette
patch = Image.new("L", mask.shape[::-1], 0)
ImageDraw.Draw(patch).polygon(
    [(332 - box[0], 826 - box[1]), (400 - box[0], 846 - box[1]),
     (400 - box[0], 864 - box[1]), (336 - box[0], 852 - box[1])], fill=255)
patch_m = np.array(patch).astype(bool) & ndimage.binary_dilation(mask, iterations=14)
mask |= patch_m
bad |= patch_m & ndimage.binary_erosion(mask, iterations=3)
# manual cut: checker pocket between the feet under the belly
cut = Image.new("L", mask.shape[::-1], 0)
ImageDraw.Draw(cut).polygon(
    [(505 - box[0], 1528 - box[1]), (592 - box[0], 1542 - box[1]),
     (574 - box[0], 1562 - box[1]), (582 - box[0], 1612 - box[1]),
     (478 - box[0], 1592 - box[1])], fill=255)
mask &= ~np.array(cut).astype(bool)
bad &= mask

rgb = crop.astype(np.float32)
rgb[~mask] = np.array([252, 242, 236], np.float32)
known = ~bad
for _ in range(80):
    if known.all():
        break
    s = np.zeros_like(rgb)
    c = np.zeros(mask.shape, np.float32)
    for dy, dx in [(1, 0), (-1, 0), (0, 1), (0, -1)]:
        sh = np.roll(rgb, (dy, dx), (0, 1))
        kh = np.roll(known, (dy, dx), (0, 1))
        s += sh * kh[:, :, None]
        c += kh
    fill = (~known) & (c > 0)
    rgb[fill] = s[fill] / c[fill][:, None]
    known |= fill
blur = np.array(Image.fromarray(rgb.astype(np.uint8)).filter(
    ImageFilter.GaussianBlur(3))).astype(np.float32)
m = np.array(Image.fromarray((bad * 255).astype(np.uint8)).filter(
    ImageFilter.GaussianBlur(4))).astype(np.float32) / 255.0
rgb = rgb * (1 - m[:, :, None]) + blur * m[:, :, None]
alpha = ndimage.binary_erosion(mask, iterations=2).astype(np.float32) * 255
alpha = np.array(Image.fromarray(alpha.astype(np.uint8)).filter(
    ImageFilter.GaussianBlur(1.1))).astype(np.float32)
extract = Image.fromarray(
    np.dstack([np.clip(rgb, 0, 255), alpha]).astype(np.uint8), "RGBA")

# fit onto the shared canvas: bbox height 728, x68-446, y22-750
bb = extract.getchannel("A").getbbox()
rabbit = extract.crop(bb)
scale = 728 / rabbit.height
rabbit = rabbit.resize(
    (round(rabbit.width * scale), 728), Image.LANCZOS)
base_b = Image.new("RGBA", (W, H), (0, 0, 0, 0))
base_b.alpha_composite(rabbit, (68, 22))
save(base_b, "base-b.webp")
base_alpha = np.array(base_b)[:, :, 3]


# --- 2. refit existing accessory/prop artwork to the new geometry ---
def refit(img, center, sx, sy=None, rotate=0.0, clip_shadow=True):
    """Scale/rotate a layer's artwork and centre it at `center`.

    rotate is PIL degrees (positive = counter-clockwise). Baked contact
    shadows (low alpha) are clipped to a dilated base silhouette so no
    shadow blob floats over the background; opaque parts (bag, hat tip,
    bow) may still sit outside the body as before.
    """
    sy = sx if sy is None else sy
    art = img.crop(img.getchannel("A").getbbox())
    art = art.resize((max(1, round(art.width * sx)),
                      max(1, round(art.height * sy))), Image.LANCZOS)
    if rotate:
        art = art.rotate(rotate, resample=Image.BICUBIC, expand=True)
    out = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    out.alpha_composite(
        art, (round(center[0] - art.width / 2),
              round(center[1] - art.height / 2)))
    if clip_shadow:
        arr = np.array(out).astype(np.float32)
        sil = Image.fromarray(base_alpha).filter(ImageFilter.MaxFilter(37))
        inside = np.array(sil).astype(np.float32) / 255.0
        low = arr[:, :, 3] < 115
        arr[:, :, 3] = np.where(
            low, arr[:, :, 3] * np.clip(inside * 1.6, 0, 1), arr[:, :, 3])
        out = Image.fromarray(arr.astype(np.uint8))
    return out


# head: band/hat follow the tilted crown (right side lower)
save(refit(load_old("head-b-lace.webp"), (230, 174), 0.92, 0.95, -11),
     "head-b-lace.webp")
save(refit(load_old("head-b-santa.webp"), (292, 156), 1.12, 1.12, -10),
     "head-b-santa.webp")
# body: scarf wraps the narrower three-quarter neck, tail on the right;
# carrot bag strap from the left shoulder to the bag on the right hip
save(refit(load_old("body-b-scarf.webp"), (238, 428), 0.84, 0.92, -5),
     "body-b-scarf.webp")
save(refit(load_old("body-b-carrot.webp"), (282, 535), 0.96, 0.96, -6),
     "body-b-carrot.webp")
# prop: calendar centred on the belly (the feed-carrot pose was removed
# with the もち tab's 食事/遊ぶ actions, 2026-12-22; its old artwork
# stays only in the layers-front-b backup)
save(refit(load_old("prop-calendar.webp"), (262, 505), 0.96, 0.96, -4,
           clip_shadow=False), "prop-calendar.webp")


# --- 3. occlusion + paw layers extracted from the new base ---
def base_patch(polygons, feather):
    mimg = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(mimg)
    for poly in polygons:
        d.polygon(poly, fill=255)
    if feather:
        mimg = mimg.filter(ImageFilter.GaussianBlur(feather))
    arr = np.array(base_b).astype(np.float32)
    arr[:, :, 3] *= np.array(mimg).astype(np.float32) / 255.0
    return Image.fromarray(arr.astype(np.uint8))


ear_polys = [
    [(165, 25), (215, 25), (232, 95), (225, 145), (160, 150), (148, 90)],
    [(330, 160), (360, 95), (415, 68), (428, 105), (395, 165), (355, 175)],
]
# tight paw shapes only, so the bag strap stays visible between/below
# the paws while the paws themselves sit over it
paw_polys = [
    [(88, 450), (122, 438), (142, 475), (138, 520), (105, 535), (86, 505)],
    [(140, 470), (185, 448), (222, 480), (205, 525), (155, 535), (132, 505)],
]
save(base_patch(ear_polys + paw_polys, 2), "occl-b.webp")
# pet: belly/paws under body accessories (identical to base, feathered)
save(base_patch([[(80, 420), (360, 400), (400, 560), (360, 650),
                  (110, 650), (75, 540)]], 18), "prop-paws-b.webp")
# pet: paw tips over the bag strap / scarf fringe (袋唔遮手)
save(base_patch(paw_polys, 2), "prop-pawtips-b.webp")


# --- 4. petting hand refitted to the new crown + contact shadow ---
hand = refit(Image.open(L / "prop-hand.png").convert("RGBA"),
             (292, 128), 0.96, 0.96, -6, clip_shadow=False)
harr = np.array(hand).astype(np.float32)
alpha_img = Image.fromarray(harr[:, :, 3].astype(np.uint8))
closed = alpha_img.filter(ImageFilter.MaxFilter(11)).filter(
    ImageFilter.MinFilter(11))
filled = np.array(closed) > np.array(alpha_img)
harr[:, :, 3] = np.maximum(harr[:, :, 3], np.array(closed).astype(np.float32))
harr[filled, :3] = np.array([250, 224, 204], np.float32)
hand = Image.fromarray(harr.astype(np.uint8))
sil_union = np.maximum.reduce([
    base_alpha,
    np.array(Image.open(L / "head-b-santa.png").convert("RGBA"))[:, :, 3],
    np.array(Image.open(L / "head-b-lace.png").convert("RGBA"))[:, :, 3],
])
shadow_alpha = np.zeros((H, W), np.float32)
shadow_alpha[10:, :] = harr[:-10, :, 3]
shadow_alpha = np.array(Image.fromarray(
    shadow_alpha.astype(np.uint8)).filter(
    ImageFilter.GaussianBlur(7))).astype(np.float32)
clip = np.array(Image.fromarray(sil_union).filter(
    ImageFilter.GaussianBlur(4))).astype(np.float32) / 255.0
shadow = np.zeros((H, W, 4), np.uint8)
shadow[:, :, 0], shadow[:, :, 1], shadow[:, :, 2] = 146, 88, 92
shadow[:, :, 3] = (shadow_alpha * clip * 0.22).astype(np.uint8)
out = Image.fromarray(shadow)
out.alpha_composite(hand)
save(out, "prop-hand-b.webp")
print("done")
