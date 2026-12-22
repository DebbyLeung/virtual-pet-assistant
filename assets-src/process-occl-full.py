#!/usr/bin/env python3
"""Build occl-a/occl-b FULL occlusion regions (user-confirmed 2026-12-22).

Confirmed coverage: (1) both ears whole, base-to-tip, (2) full front
paws/arms over strap/scarf. NO chin region (user: "no need 下巴",
2026-12-22) — the scarf sits over the chin naturally, nothing repaints
the chin over it.

Method: hand-traced region polygons (absolute coords on the shared
512x768 canvas, traced on grid overlays of the real bases) intersected
with the base silhouette; pixels are the base rabbit's own pixels.
Accessories stay complete underneath (no cutouts) — this layer repaints
ears/arms over them. Mask edges that cut through fur (arm top) are
feathered ~1.2px; silhouette edges keep the base alpha. Union with the
previous occl alpha (its paw/ear coverage extends past the polygons),
then the chin band is subtracted back out (dilated a few px so no
feathered fringe survives over the scarf).

Run: python3 assets-src/process-occl-full.py [--write]
Without --write, writes previews to /tmp only. With --write, replaces
client/src/assets/layers/occl-{a,b}.png and exports the checkerboard
preview to exports/occl-ears-paws-checkerboard-preview.png
(checkerboard is preview-only; layer files are transparent PNGs).
"""
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LAYERS = os.path.join(ROOT, "client/src/assets/layers")
W, H = 512, 768

# Region polygons, absolute canvas coords. Ears: polygon bottom edge
# follows the head-top outline so only ear (not forehead) is taken.
# Arms: traced on the drawn arm outline (outer/bottom line + inner line),
# top edge feathered. No chin polygon — scarf over chin, as drawn.
REGIONS = {
    "a": [
        # left ear, whole (tip y14 -> base where it meets head side y~170)
        [(92, 0), (228, 0), (228, 118), (205, 122), (178, 132),
         (155, 150), (142, 172), (128, 178), (92, 178)],
        # right ear, whole
        [(288, 0), (412, 0), (412, 182), (378, 180), (355, 160),
         (332, 138), (312, 126), (288, 120)],
        # left front arm/paw, whole (shoulder -> paw tip y~568)
        [(112, 448), (150, 430), (192, 440), (222, 478), (236, 522),
         (234, 556), (220, 576), (182, 574), (142, 552), (120, 522),
         (108, 484)],
        # right front arm/paw, whole
        [(400, 448), (362, 430), (320, 440), (290, 478), (276, 522),
         (278, 556), (292, 576), (330, 574), (370, 552), (392, 522),
         (404, 484)],
    ],
    "b": [
        # left (upright) ear, whole (tip y23 -> base y~155)
        [(118, 0), (238, 0), (238, 128), (212, 132), (185, 140),
         (158, 152), (140, 160), (118, 160)],
        # right (side) ear, whole incl. white outer part + base y~205
        [(278, 52), (452, 52), (452, 214), (404, 220), (366, 214),
         (338, 202), (318, 178), (300, 150), (286, 118), (278, 92)],
        # far front arm/paw (viewer left), whole
        [(82, 442), (112, 428), (138, 448), (148, 492), (144, 536),
         (128, 558), (100, 552), (82, 522), (74, 480)],
        # near front arm/paw (diagonal), whole
        [(150, 452), (196, 436), (238, 458), (262, 500), (260, 540),
         (238, 560), (196, 556), (162, 536), (144, 500), (142, 472)],
    ],
}

# Chin bands from the previous build, now subtracted (no need 下巴).
CHIN_REMOVED = {
    "a": [(104, 332), (150, 356), (205, 368), (256, 372), (308, 368),
          (362, 356), (408, 332), (404, 360), (360, 382), (308, 392),
          (256, 396), (204, 392), (152, 382), (108, 360)],
    "b": [(82, 330), (128, 356), (185, 370), (238, 374), (292, 368),
          (338, 350), (362, 328), (356, 356), (316, 380), (264, 392),
          (212, 394), (160, 386), (112, 368), (86, 352)],
}


def build(ang: str) -> Image.Image:
    base = Image.open(os.path.join(LAYERS, f"base-{ang}.png")).convert("RGBA")
    old = Image.open(os.path.join(LAYERS, f"occl-{ang}.png")).convert("RGBA")
    mask = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(mask)
    for poly in REGIONS[ang]:
        d.polygon(poly, fill=255)
    mask = mask.filter(ImageFilter.GaussianBlur(1.2))
    m = np.asarray(mask).astype(np.float32) / 255.0
    chin = Image.new("L", (W, H), 0)
    ImageDraw.Draw(chin).polygon(CHIN_REMOVED[ang], fill=255)
    chin = chin.filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.GaussianBlur(1.2))
    c = np.asarray(chin).astype(np.float32) / 255.0
    b = np.asarray(base).astype(np.float32)
    o = np.asarray(old).astype(np.float32)
    # Ears+arms: polygon regions union previous coverage; chin subtracted.
    alpha = np.maximum(b[:, :, 3] * m, o[:, :, 3]) * (1.0 - c)
    out = np.dstack([b[:, :, :3], alpha]).astype(np.uint8)
    # Zero RGB where fully transparent (clean transparent PNG).
    out[alpha < 1] = 0
    return Image.fromarray(out, "RGBA")


def checker(w: int, h: int, cell: int = 16) -> Image.Image:
    img = Image.new("RGB", (w, h), (255, 255, 255))
    d = ImageDraw.Draw(img)
    for y in range(0, h, cell):
        for x in range(0, w, cell):
            if (x // cell + y // cell) % 2:
                d.rectangle([x, y, x + cell - 1, y + cell - 1], fill=(190, 190, 190))
    return img


def main() -> None:
    write = "--write" in sys.argv
    built = {ang: build(ang) for ang in "ab"}
    for ang, img in built.items():
        a = np.asarray(img)[:, :, 3]
        ys, xs = np.where(a > 10)
        print(f"occl-{ang}: alpha>10 {int((a > 10).sum())} px, "
              f"bbox x{xs.min()}-{xs.max()} y{ys.min()}-{ys.max()}")
        if write:
            img.save(os.path.join(LAYERS, f"occl-{ang}.png"))
        else:
            img.save(f"/tmp/occl-{ang}-new.png")
    # Checkerboard preview: real occl layers side by side, labelled.
    prev = checker(W * 2, H + 36)
    for i, ang in enumerate("ab"):
        prev.paste(built[ang], (i * W, 0), built[ang])
    d = ImageDraw.Draw(prev)
    for i, ang in enumerate("ab"):
        d.rectangle([i * W, H, (i + 1) * W, H + 36], fill=(30, 30, 30))
        d.text((i * W + 10, H + 12),
               f"occl-{ang}.png  full ears + arms/paws, no chin  (transparent PNG, checkerboard preview only)",
               fill=(255, 255, 255))
    if write:
        out = os.path.expanduser(
            "exports/occl-ears-paws-checkerboard-preview.png")
        os.makedirs(os.path.dirname(out), exist_ok=True)
        prev.save(out)
        print("preview:", out)
    else:
        prev.save("/tmp/occl-preview.png")
        print("preview: /tmp/occl-preview.png (dry run)")


if __name__ == "__main__":
    main()
