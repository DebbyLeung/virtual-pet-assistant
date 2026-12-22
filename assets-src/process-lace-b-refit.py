"""Refit ONLY the Angle B lace hair band to the three-quarter head.

User 2026-12-22: "hair band angle a is correct, angle b incorrect".
Angle A (head-a-lace.png) is never touched by this script.

The B sprite from lace-sheet-2026-12-22.webp is a flat frontal band;
fitted flat it floated: bow frontal/symmetric, tail hanging in air
right of the cheek, far tip outside the head silhouette. Here the
same lace pixels are thin-plate-spline warped onto the B skull:
band arc follows the crown and crosses IN FRONT of both ear bases
(over-occlusion, band on top of ears), far end wraps to the head
silhouette, bow sits turned at the near-ear base with its right
loop raised toward the flopped near ear, tail drapes down the
right cheek inside the silhouette instead of floating.

Approved fix 2026-12-22 (review of B: left end floated over the
cheek, bow bigger than A, left band thicker): the refit layer is
then scaled to 0.8x about the crown point (250, 135) — the same
0.8x Angle A got in process-lace-a-scale.py, so the bow matches
A's size — and shifted 8px left so the far (left) end tucks into
the head edge instead of ending mid-cheek / floating past the
silhouette. Band stays over-occlusion (on top of both ears).
Regenerates from the sheet every run, so reruns never double-scale.

Also exports the real composite (base + occl + lace, A | B) to
exports/lace-real-layer-ab.png.
"""
import importlib.util
import os

import numpy as np
from PIL import Image, ImageDraw

SRC = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(SRC, "..", "client", "src", "assets", "layers")

spec = importlib.util.spec_from_file_location(
    "lace_new", os.path.join(SRC, "process-lace-new.py"))
lace_new = importlib.util.module_from_spec(spec)
spec.loader.exec_module(lace_new)

# source (flat-fitted B lace) -> dest (refit to B skull), canvas coords
PAIRS = [
    # band centerline: far tip wraps to silhouette -> bow
    ((95, 228), (112, 206)), ((120, 196), (134, 180)),
    ((150, 169), (156, 162)), ((185, 146), (194, 144)),
    ((220, 133), (234, 134)), ((255, 130), (272, 132)),
    ((280, 138), (296, 136)),
    # band top edge
    ((105, 205), (120, 186)), ((140, 160), (150, 152)),
    ((185, 130), (196, 124)), ((230, 118), (238, 116)),
    ((265, 117), (278, 116)),
    # band bottom edge
    ((130, 202), (134, 198)), ((170, 173), (176, 170)),
    ((210, 154), (216, 152)), ((250, 147), (256, 146)),
    # bow turned at near-ear base: right loop up toward ear,
    # tail pulled in to hug the right cheek
    ((332, 140), (330, 138)),   # knot
    ((272, 105), (268, 100)),   # left loop tip
    ((285, 168), (288, 166)),   # left loop bottom
    ((305, 85), (298, 82)),     # bow top
    ((398, 140), (388, 122)),   # right loop tip
    ((375, 128), (366, 104)),   # right loop top
    ((390, 245), (362, 238)),   # tail tip
    ((345, 205), (338, 198)),   # tail inner edge
    ((365, 180), (356, 176)),   # tail outer mid
    # identity anchors
    ((0, 0), (0, 0)), ((512, 0), (512, 0)),
    ((0, 420), (0, 420)), ((512, 420), (512, 420)),
    ((256, 420), (256, 420)), ((0, 210), (0, 210)),
]


def warp(im: np.ndarray, pairs) -> np.ndarray:
    """Inverse thin-plate-spline warp, premultiplied-alpha safe."""
    src = np.array([p[0] for p in pairs], float)
    dst = np.array([p[1] for p in pairs], float)
    n = len(dst)
    diff = dst[:, None, :] - dst[None, :, :]
    r2 = (diff ** 2).sum(-1)
    K = np.where(r2 > 0, r2 * np.log(np.maximum(r2, 1e-12)), 0)
    P = np.hstack([np.ones((n, 1)), dst])
    A = np.zeros((n + 3, n + 3))
    A[:n, :n] = K; A[:n, n:] = P; A[n:, :n] = P.T
    W = np.linalg.solve(A + np.eye(n + 3) * 1e-6,
                        np.vstack([src, np.zeros((3, 2))]))
    h, w = im.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w].astype(float)
    pts = np.stack([xx.ravel(), yy.ravel()], 1)
    diff = pts[:, None, :] - dst[None, :, :]
    r2 = (diff ** 2).sum(-1)
    K = np.where(r2 > 0, r2 * np.log(np.maximum(r2, 1e-12)), 0)
    mapped = np.hstack([K, np.ones((len(pts), 1)), pts]) @ W
    sx, sy = mapped[:, 0].reshape(h, w), mapped[:, 1].reshape(h, w)
    x0, y0 = np.floor(sx).astype(int), np.floor(sy).astype(int)
    fx, fy = sx - x0, sy - y0
    lf = im.astype(float)
    lf[..., :3] *= lf[..., 3:4] / 255  # premultiply
    out = np.zeros_like(lf)
    for dx, dy, wt in [(0, 0, (1 - fx) * (1 - fy)), (1, 0, fx * (1 - fy)),
                       (0, 1, (1 - fx) * fy), (1, 1, fx * fy)]:
        xi, yi = np.clip(x0 + dx, 0, w - 1), np.clip(y0 + dy, 0, h - 1)
        valid = ((x0 + dx >= 0) & (x0 + dx < w)
                 & (y0 + dy >= 0) & (y0 + dy < h))[..., None]
        out += lf[yi, xi] * wt[..., None] * valid
    a = np.maximum(out[..., 3:4], 1)
    out[..., :3] = np.clip(out[..., :3] * 255 / a, 0, 255)
    return np.clip(out, 0, 255).astype(np.uint8)


SCALE = 0.8            # same 0.8x as Angle A -> bow size matches A
ANCHOR = (250, 135)    # crown point the band arc shrinks toward
SHIFT_X = -8           # tuck the left end into the head edge


def scale_about(layer: Image.Image) -> Image.Image:
    bb = layer.getchannel("A").point(lambda v: 255 if v > 16 else 0).getbbox()
    crop = layer.crop(bb)
    small = crop.resize((round(crop.width * SCALE),
                         round(crop.height * SCALE)), Image.LANCZOS)
    out = Image.new("RGBA", layer.size, (0, 0, 0, 0))
    ox = round(ANCHOR[0] + SCALE * (bb[0] - ANCHOR[0])) + SHIFT_X
    oy = round(ANCHOR[1] + SCALE * (bb[1] - ANCHOR[1]))
    out.alpha_composite(small, (ox, oy))
    return out


def main() -> None:
    sheet = np.asarray(
        Image.open(lace_new.SHEET).convert("RGB")).astype(np.float32)
    y0, y1, width, x, y = lace_new.FITS["b"]
    flat = lace_new.fit("b", lace_new.extract(sheet, y0, y1), width, x, y)
    refit = scale_about(Image.fromarray(warp(np.array(flat), PAIRS), "RGBA"))
    path = os.path.join(OUT, "head-b-lace.png")
    refit.save(path)
    bb = refit.getchannel("A").point(lambda v: 255 if v > 16 else 0).getbbox()
    print(path, refit.size, "bbox", bb, os.path.getsize(path) // 1024, "KB")

    # Real composite export: base + occlusion + lace (over ears), A | B.
    sheet_im = Image.new("RGBA", (1024, 820), (255, 255, 255, 255))
    for i, angle in enumerate("ab"):
        c = Image.new("RGBA", (512, 768), (255, 243, 236, 255))
        for name in (f"base-{angle}", f"occl-{angle}", f"head-{angle}-lace"):
            c.alpha_composite(Image.open(os.path.join(OUT, name + ".png")))
        sheet_im.alpha_composite(c, (512 * i, 52))
    d = ImageDraw.Draw(sheet_im)
    d.text((20, 15), "Angle A lace (0.8x)", fill=(0, 0, 0))
    d.text((532, 15), "Angle B lace (refit, 0.8x, left end tucked)", fill=(0, 0, 0))
    export = os.path.expanduser("exports/lace-real-layer-ab.png")
    sheet_im.convert("RGB").save(export)
    print("composite", export)


if __name__ == "__main__":
    main()
