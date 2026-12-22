#!/usr/bin/env python3
"""Layer system extraction (user-confirmed 2026-12-22).

Refactors the 36 baked pose x head x body variants into composited layers
so the face is pixel-identical across every equip combination:

  base-{pose}          locked base rabbit (the none/none variant)
  head-{pose}-lace     transparent lace headband layer (contact shadow baked)
  head-{pose}-santa    transparent Santa hat layer (no lace band, shadow baked)
  body-{pose}-scarf    transparent scarf layer (wrap + shadow baked)
  body-{pose}-carrot   transparent carrot-bag layer (strap + bag, shadow baked)
  occl-{pose}          occlusion layer from the BASE pixels (ears, paws,
                       petting hand, held carrot / calendar) composited on
                       top so paws sit over the strap, the hand over the
                       head item, ears tuck the band ends, etc.

Accessory pixels are segmented out of the single-accessory variants
(lace-none, santa-none, none-scarf, none-carrot) by colour + diff against
the locked base, restricted to each accessory's region so drifted face
pixels can never enter a layer. All layers share the 512x768 canvas.
Sources live in assets-src/variants/ (moved out of the client bundle).
"""
import os
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy import ndimage as ndi

SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "variants")
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                   "..", "client", "src", "assets", "layers")
os.makedirs(OUT, exist_ok=True)
W, H = 512, 768
YY, XX = np.mgrid[0:H, 0:W]
POSES = ["main", "pet", "feed", "reminder"]
EAR_POLYS = {
    "main": [[(108, 124), (104, 72), (126, 20), (158, 15), (188, 60),
              (197, 124), (162, 110), (130, 116)],
             [(317, 124), (325, 60), (350, 15), (382, 20), (406, 72),
              (405, 124), (372, 114), (340, 110)]],
    "pet": [[(20, 208), (8, 122), (44, 88), (94, 104), (129, 164),
             (121, 216), (72, 202)],
            [(247, 162), (261, 78), (299, 57), (332, 92), (339, 162),
             (296, 146)]],
}
EAR_POLYS["feed"] = EAR_POLYS["main"]
EAR_POLYS["reminder"] = EAR_POLYS["main"]


def load(name):
    return np.asarray(Image.open(os.path.join(SRC, name)).convert("RGBA")).astype(np.int16)


def dilate(mask, it):
    return ndi.binary_dilation(mask, iterations=it) if it else mask


def clean(mask, min_area=250, close=2):
    mask = ndi.binary_closing(mask, iterations=close)
    mask = ndi.binary_fill_holes(mask)
    lab, n = ndi.label(mask)
    if n == 0:
        return mask
    sizes = ndi.sum(mask, lab, range(1, n + 1))
    keep = np.zeros_like(mask)
    for i, s in enumerate(sizes, 1):
        if s >= min_area:
            keep[lab == i] = True
    return keep


def feather(mask, blur=1.6):
    im = Image.fromarray((mask * 255).astype(np.uint8))
    return np.asarray(im.filter(ImageFilter.GaussianBlur(blur))).astype(np.float32) / 255.0


def ellipse(cx, cy, rx, ry):
    return ((XX - cx) / rx) ** 2 + ((YY - cy) / ry) ** 2 <= 1


def polygon(points):
    im = Image.new("L", (W, H), 0)
    ImageDraw.Draw(im).polygon(points, fill=255)
    return np.asarray(im) > 0


def diff_mask(src, base, thresh=26):
    both = (src[..., 3] > 128) & (base[..., 3] > 128)
    d = np.max(np.abs(src[..., :3] - base[..., :3]), axis=2)
    return both & (d > thresh)


def make_layer(src, mask, base, shadow_dy=7, shadow_alpha=0.30, blur=1.6):
    """Accessory pixels + baked contact shadow (silhouette offset down,
    clipped to the base rabbit so it lands on fur, never floats)."""
    a = feather(mask, blur) * (src[..., 3].astype(np.float32) / 255.0)
    # shadow silhouette: mask shifted down, blurred, clipped to base alpha
    sh = np.zeros_like(mask)
    if shadow_dy > 0:
        sh[shadow_dy:, :] = mask[:-shadow_dy, :]
    sh_a = feather(sh, 5.0) * shadow_alpha * (base[..., 3].astype(np.float32) / 255.0)
    sh_a = np.minimum(sh_a, 1.0 - a)  # accessory pixels win over their shadow
    out = np.zeros((H, W, 4), np.float32)
    out[..., 0] = src[..., 0] * a + 96 * sh_a
    out[..., 1] = src[..., 1] * a + 58 * sh_a
    out[..., 2] = src[..., 2] * a + 52 * sh_a
    out[..., 3] = (a + sh_a) * 255
    # un-premultiply-ish: where shadow only, colour is the shadow colour
    only_sh = (a < 0.02) & (sh_a > 0.01)
    out[only_sh, 0], out[only_sh, 1], out[only_sh, 2] = 96, 58, 52
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), "RGBA")


def save(im, name):
    path = os.path.join(OUT, name)
    im.save(path, quality=92)
    print(name, im.size, os.path.getsize(path) // 1024, "KB")


# Per-pose region limits (canvas 512x768). Head layers never reach the eyes.
HEAD_YMAX = {"main": 192, "pet": 240, "feed": 212, "reminder": 210}
LACE_YMIN = {"main": 55, "pet": 60, "feed": 92, "reminder": 92}

for pose in POSES:
    base = load(f"mochi-{pose}-none-none.webp")
    save(Image.fromarray(base.astype(np.uint8), "RGBA"), f"base-{pose}.webp")
    r_b, g_b, b_b = base[..., 0], base[..., 1], base[..., 2]
    base_alpha = base[..., 3] > 128

    # ---------- Santa hat: silhouette polygon (red + white trim/pom,
    # NO lace band). Polygon hugs the hat outline so the white trim and
    # its contact shadow come with it; feathered edge sits in fur. ----------
    src = load(f"mochi-{pose}-santa-none.webp")
    hat_poly = {
        "main": [(192, 166), (206, 110), (258, 72), (340, 60), (404, 88),
                 (428, 132), (436, 166), (414, 182), (392, 164), (330, 172),
                 (248, 168), (204, 172)],
        "pet": [(118, 208), (118, 148), (152, 92), (228, 66), (312, 78),
                (352, 122), (362, 188), (338, 210), (318, 176), (250, 182),
                (176, 206), (146, 222)],
        "feed": [(182, 186), (198, 118), (258, 80), (348, 70), (424, 96),
                 (452, 142), (458, 178), (432, 196), (408, 178), (332, 192),
                 (244, 196), (198, 200)],
        "reminder": [(192, 182), (212, 116), (272, 84), (360, 76), (432, 102),
                     (460, 146), (466, 180), (440, 198), (416, 180), (342, 190),
                     (256, 192), (208, 196)],
    }[pose]
    mask = polygon(hat_poly)
    for ep in EAR_POLYS[pose]:
        mask &= ~dilate(polygon(ep), 2)
    save(make_layer(src, mask, base, shadow_dy=8, shadow_alpha=0.26),
         f"head-{pose}-santa.webp")

    # ---------- Lace headband: band-strip polygon (bow + lace band).
    # Strip hugs the band so its pale lace edge stays distinct from fur
    # instead of sinking in; ear occlusion tucks the ends. ----------
    src = load(f"mochi-{pose}-lace-none.webp")
    lace_poly = {
        # bow top-right, band arc across forehead
        "main": [(116, 158), (128, 112), (186, 90), (252, 82), (262, 66),
                 (318, 62), (368, 82), (392, 116), (394, 152), (352, 140),
                 (268, 128), (186, 130), (132, 166)],
        # diagonal band, bow centre under the petting hand
        "pet": [(104, 248), (110, 168), (152, 104), (214, 76), (292, 72),
                (336, 104), (330, 148), (262, 138), (196, 150), (150, 206),
                (128, 252)],
        # bow left, band arc to the right
        "feed": [(122, 198), (124, 140), (152, 106), (214, 102), (252, 112),
                 (330, 112), (390, 130), (396, 170), (338, 156), (252, 150),
                 (196, 168), (158, 204)],
        "reminder": [(122, 198), (124, 140), (152, 106), (214, 102), (252, 112),
                     (330, 112), (390, 130), (396, 170), (338, 156), (252, 150),
                     (196, 168), (158, 204)],
    }[pose]
    strip = polygon(lace_poly)
    r, g, b = src[..., 0], src[..., 1], src[..., 2]
    sat = np.max(src[..., :3], 2) - np.min(src[..., :3], 2)
    lace_px = ((r - g > 22) | (sat > 34) | diff_mask(src, base, 16)) & strip
    mask = clean(dilate(lace_px, 4) & dilate(strip, 3), min_area=180, close=3)
    for ep in EAR_POLYS[pose]:
        mask &= ~dilate(polygon(ep), 2)
    if pose in ("feed", "reminder"):
        # inner-ear pink fragments below the ear polygons at both band ends
        ear_pink = (r > 232) & (g > 158) & (r - g < 82) & (YY < 182) & (XX > 332)
        mask &= ~dilate(ear_pink & strip, 3)
        mask &= ~polygon([(120, 106), (192, 106), (186, 156), (148, 148), (126, 138)])  # left inner-ear fragment behind bow
        mask = clean(mask, min_area=180, close=2)
    mask = dilate(mask, 2)
    boosted = src.copy()
    boosted[..., 0] = np.clip(src[..., 0] + 14, 0, 255)
    boosted[..., 1] = np.clip(src[..., 1] - 16, 0, 255)
    boosted[..., 2] = np.clip(src[..., 2] - 6, 0, 255)
    layer = make_layer(boosted, mask, base, shadow_dy=7, shadow_alpha=0.42)
    # distinct lace edge: soft pink-brown outline just outside the band
    edge = dilate(mask, 3) & ~mask
    arr = np.asarray(layer).astype(np.float32)
    ea = feather(edge, 1.4) * 0.55 * (base[..., 3].astype(np.float32) / 255.0)
    ea = np.minimum(ea, 1.0 - arr[..., 3] / 255.0)
    arr[..., 0] += 196 * ea; arr[..., 1] += 120 * ea; arr[..., 2] += 128 * ea
    arr[..., 3] += ea * 255
    save(Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGBA"),
         f"head-{pose}-lace.webp")

    # ---------- Scarf: red/green wrap + tail ----------
    src = load(f"mochi-{pose}-none-scarf.webp")
    r, g, b = src[..., 0], src[..., 1], src[..., 2]
    red = (r > 95) & (r - g > 48) & (r - b > 30) & ~((r > 205) & (g > 132))
    green = (g > 62) & (g - r > 10) & (g - b > 4) & (r < 200)
    zone = (YY > {"main": 305, "pet": 342, "feed": 335, "reminder": 330}[pose]) & (YY < 545)
    core = (red | green) & zone & (src[..., 3] > 128)
    sat = np.max(src[..., :3], 2) - np.min(src[..., :3], 2)
    mask = core | (diff_mask(src, base, 28) & dilate(core, 15) & zone & (sat > 30) & ~((r > 205) & (g > 132)))
    mask = clean(mask, min_area=500, close=3)
    save(make_layer(src, mask, base, shadow_dy=8, shadow_alpha=0.28),
         f"body-{pose}-scarf.webp")

    # ---------- Carrot bag: black strap + orange bag beside body ----------
    src = load(f"mochi-{pose}-none-carrot.webp")
    r, g, b = src[..., 0], src[..., 1], src[..., 2]
    dark = (np.max(src[..., :3], 2) < 105) & (YY > 300)          # strap
    orange = (r > 185) & (r - g > 55) & (g - b > 25) & (YY > 300)  # bag
    green_top = (g > 95) & (g - r > 25) & (YY > 300)
    if pose == "feed":
        # held carrot (mouth, y<480 centre) must not enter the bag layer;
        # bag is the lower-right orange mass only.
        orange &= (XX > 330) & (YY > 500)
        green_top &= (XX > 330) & (YY > 500)
    if pose == "reminder":
        orange &= XX > 380
        green_top &= XX > 380
    core = (dark | orange | green_top) & (src[..., 3] > 128)
    # keep strap/bag components only (drop eyes/nose specks etc.)
    mask = clean(core | (dilate(core, 3) & diff_mask(src, base, 40) & (YY > 300)),
                 min_area=350, close=2)
    layer = make_layer(src, mask, base, shadow_dy=7, shadow_alpha=0.38)

    # Strap must reach the body edge (source rabbit is narrower in
    # main/pet/feed): extend the strap line to the base silhouette with a
    # painted segment in strap colours, under the paw occlusion.
    ext = {
        "main": ((390, 340), (410, 328)),
        "pet": ((416, 330), (436, 318)),
        "feed": None,
        "reminder": None,
    }[pose]
    if ext:
        d = ImageDraw.Draw(layer)
        (x0, y0), (x1, y1) = ext
        d.line([(x0, y0), (x1, y1)], fill=(52, 42, 40, 255), width=12)
        d.line([(x0, y0 - 4), (x1, y1 - 4)], fill=(96, 82, 76, 255), width=4)
    connector = {"main": ((126, 556), (244, 472), (258, 452)),
                 "pet": ((130, 554), (248, 474), (262, 450))}.get(pose)
    if connector:
        # source strap is occluded by the narrower source rabbit's paws;
        # repaint the hidden run so it emerges below the base paws to the
        # bag and disappears behind the paw tops (occlusion covers the join)
        d = ImageDraw.Draw(layer)
        mid = ((connector[0][0] + connector[1][0]) // 2 - 14,
               (connector[0][1] + connector[1][1]) // 2 + 12)
        d.line([connector[0], mid, connector[1]], fill=(52, 42, 40, 255), width=11, joint="curve")
        d.line([connector[2], connector[1]], fill=(52, 42, 40, 255), width=12)
        d.line([(connector[0][0], connector[0][1] - 3),
                (connector[1][0], connector[1][1] - 3)],
               fill=(96, 82, 76, 255), width=3)
        layer = layer.filter(ImageFilter.GaussianBlur(0.7))
    # Clip: strap stays on the body silhouette (no floating dash outside),
    # bag beside the body is exempt.
    arr = np.asarray(layer).astype(np.float32)
    bag_zone = dilate(orange | green_top, 10)
    keep = base_alpha | bag_zone
    arr[..., 3] *= feather(keep, 1.2)
    if pose in ("main", "pet"):
        shifted = np.zeros_like(arr); shifted[:, 14:, :] = arr[:, :-14, :]
        blend = np.clip((205 - XX) / 30.0, 0, 1)[..., None]
        arr = shifted * blend + arr * (1 - blend)
    elif pose == "feed":
        shifted = np.zeros_like(arr); shifted[:, :-12, :] = arr[:, 12:, :]
        blend = np.clip((XX - 320) / 30.0, 0, 1)[..., None]
        arr = shifted * blend + arr * (1 - blend)
    layer = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGBA")
    save(layer, f"body-{pose}-carrot.webp")

    # ---------- Occlusion layer: base pixels (ears / paws / hand / held) ----------
    occ = np.zeros((H, W), bool)
    if pose in ("main", "feed", "reminder"):
        # ears only (exact base silhouette inside ear-shaped polygons);
        # bottom edge curves across the ear base so band/hat tuck under.
        for ep in EAR_POLYS[pose]:
            occ |= polygon(ep)
    if pose == "main":
        occ |= ellipse(214, 498, 46, 52) | ellipse(304, 498, 46, 52)  # paws
        occ |= polygon([(172, 472), (214, 440), (259, 464), (304, 440),
                        (352, 472), (346, 522), (178, 522)])  # paw tops over strap
        occ |= ellipse(252, 468, 32, 28)  # strap end tucks behind paw top
    elif pose == "pet":
        for ep in EAR_POLYS[pose]:
            occ |= polygon(ep)                                         # ears
        skin_base = (r_b > 200) & (r_b - g_b > 16) & (g_b - b_b > 10) & (YY < 235)
        occ |= dilate(skin_base & base_alpha, 3)                       # petting hand
        occ |= ellipse(214, 500, 46, 52) | ellipse(304, 500, 46, 52)  # paws
        occ |= polygon([(172, 474), (214, 442), (259, 466), (304, 442),
                        (352, 474), (346, 524), (178, 524)])  # paw tops over strap
        occ |= ellipse(256, 470, 32, 28)  # strap end tucks behind paw top
    elif pose == "feed":
        held = ((r_b > 185) & (r_b - g_b > 55) & (YY > 270) & (YY < 490)) | \
               ((g_b > 95) & (g_b - r_b > 25) & (YY > 260) & (YY < 380))
        occ |= dilate(held & base_alpha, 3)                            # held carrot
        occ |= ellipse(196, 436, 42, 52) | ellipse(314, 436, 42, 52)  # paws
    elif pose == "reminder":
        occ |= polygon([(122, 378), (350, 390), (378, 578), (120, 556)])  # calendar
        occ |= ellipse(136, 526, 36, 46) | ellipse(366, 526, 42, 48)      # paws
    occ &= base_alpha
    out = base.astype(np.float32).copy()
    out[..., 3] = feather(occ, 2.2) * (base[..., 3].astype(np.float32) / 255.0) * 255
    save(Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), "RGBA"),
         f"occl-{pose}.webp")

# Main pose shares feed/reminder head geometry; reuse their matched
# accessory layers (bow-left lace, full Santa hat) instead of the main
# variant's undersized, drifted band/hat.
for src_name, dst_name, dx, dy in [("head-feed-lace.webp", "head-main-lace.webp", 0, -4),
                                   ("head-reminder-santa.webp", "head-main-santa.webp", 8, -6)]:
    im = Image.open(os.path.join(OUT, src_name)).convert("RGBA")
    shifted = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    shifted.alpha_composite(im, (dx, dy))
    save(shifted, dst_name)
print("done")
