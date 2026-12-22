"""Santa hat layers (2026-12-22, user: "make perfect head a santa then
overlap with ear instead of cut then off"; then "no need to keep back
of hat").

The old head-{a,b}-santa layers were extracted from worn variants, so the
hat itself had an ear-shaped notch cut out of the cone and a flat cut
where it met the head. Now the layer is a PERFECT Santa hat — full cone,
front brim band and pompom, no ear cutout — fitted per angle from the
closet thumbnail art (`client/src/assets/acc-santa.png`, same watercolour
hat). The ears overlap it at render time: santa is tagged
`under-occlusion` in `client/src/layers.ts`, so the occlusion layer
(ear tips + front paw tips, `occl-a.png` / `occl-b.png`) paints over
the hat.

The one part NOT kept is the back of the hat: the tan inner rim inside
the brim oval (below the dark curve that is the front band's lower
edge). On the head that back rim is hidden by the head itself, so the
worn layer drops it; only cone + front band + pompom ship. The closet
thumbnail keeps the complete hat, back included, as the item preview.

A soft contact shadow is baked under the hat, clipped to the base
rabbit silhouette, matching the other accessory layers.

Output: client/src/assets/layers/head-a-santa.png / head-b-santa.png
(transparent PNG, shared 512x768 canvas, background alpha = 0).
"""
import os

import numpy as np
from PIL import Image, ImageFilter

SRC = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(SRC, "..", "client", "src", "assets")
LAYERS = os.path.join(ASSETS, "layers")
CANVAS = (512, 768)

# Per-angle fit of the complete hat: width, vertical squash (the worn hat
# sits flatter than the thumbnail), rotation (deg, + = counter-clockwise),
# top-left paste position on the shared canvas. Tuned by composite test
# against base + occlusion so both ear tips overlap the cone and the brim
# rests on the forehead without covering the eyes.
# 2026-12-22 user: "santa hat x0.8" — widths scaled 0.8 (340->272,
# 330->264) and x/y re-anchored so the brim seat stays on the forehead
# at the same spot (hat shrinks toward the brim, not the pompom);
# verified by composite against base + scarf + occlusion both angles.
FITS = {
    "a": dict(width=272, squash=0.62, angle=0, x=163, y=69),
    "b": dict(width=264, squash=0.62, angle=-6, x=152, y=78),
}


# Front band's lower edge (the dark curve over the inner back rim) in
# cropped-source fractions, traced from acc-santa.png: (x, y) points.
# Everything below this curve between the opening's left edge and the
# brim's right tip is the back of the hat and is removed; the side wrap
# left of the opening and the pompom right of the brim stay.
BACK_RIM_CURVE = [
    (0.060, 0.655), (0.150, 0.660), (0.250, 0.678), (0.400, 0.748),
    (0.500, 0.822), (0.600, 0.895), (0.670, 0.945), (0.705, 0.975),
]


def drop_back_of_hat(acc: Image.Image) -> Image.Image:
    """Remove the inner back rim below the front brim band."""
    arr = np.asarray(acc).astype(np.float32)
    h, w = arr.shape[:2]
    xs = np.array([p[0] for p in BACK_RIM_CURVE]) * w
    ys = np.array([p[1] for p in BACK_RIM_CURVE]) * h
    curve_y = np.interp(np.arange(w), xs, ys)
    yy, xx = np.mgrid[0:h, 0:w]
    in_opening = (xx >= xs[0]) & (xx <= xs[-1])
    # Feather the cut over ~3 source px so the band edge stays soft.
    below = (yy - curve_y[None, :]) / 3.0
    keep = np.where(in_opening, np.clip(1.0 - below, 0.0, 1.0), 1.0)
    arr[..., 3] *= keep
    arr[arr[..., 3] < 1, :3] = 0
    return Image.fromarray(arr.astype(np.uint8), "RGBA")


def complete_hat(fit: dict) -> Image.Image:
    acc = Image.open(os.path.join(ASSETS, "acc-santa.png")).convert("RGBA")
    acc = acc.crop(acc.getchannel("A").getbbox())
    acc = drop_back_of_hat(acc)
    h = round(fit["width"] * acc.height / acc.width * fit["squash"])
    hat = acc.resize((fit["width"], h), Image.LANCZOS)
    if fit["angle"]:
        hat = hat.rotate(fit["angle"], expand=True, resample=Image.BICUBIC)
    layer = Image.new("RGBA", CANVAS, (0, 0, 0, 0))
    layer.alpha_composite(hat, (fit["x"], fit["y"]))
    return layer


def bake_shadow(layer: Image.Image, angle: str) -> Image.Image:
    """Soft contact shadow under the hat, clipped to the base silhouette."""
    base = Image.open(os.path.join(LAYERS, f"base-{angle}.png")).convert("RGBA")
    alpha = np.asarray(layer.getchannel("A")).astype(np.float32)
    shifted = np.zeros_like(alpha)
    shifted[7:, :] = alpha[:-7, :]  # shadow falls just below the hat
    shadow_alpha = Image.fromarray(shifted.astype(np.uint8)).filter(
        ImageFilter.GaussianBlur(6)
    )
    base_alpha = np.asarray(base.getchannel("A")).astype(np.float32) / 255.0
    # Keep the shadow off the hat itself; only where fur shows below it.
    hat_alpha = alpha / 255.0
    s = np.asarray(shadow_alpha).astype(np.float32) / 255.0
    s = s * base_alpha * (1.0 - hat_alpha) * 0.22
    shadow = np.zeros((CANVAS[1], CANVAS[0], 4), dtype=np.uint8)
    shadow[..., 0], shadow[..., 1], shadow[..., 2] = 120, 60, 70
    shadow[..., 3] = np.clip(s * 255, 0, 255).astype(np.uint8)
    out = Image.fromarray(shadow, "RGBA")
    out.alpha_composite(layer)
    return out


for angle, fit in FITS.items():
    layer = bake_shadow(complete_hat(fit), angle)
    # Zero RGB under full transparency (transparent-PNG rule).
    arr = np.asarray(layer).copy()
    arr[arr[..., 3] == 0, :3] = 0
    layer = Image.fromarray(arr, "RGBA")
    path = os.path.join(LAYERS, f"head-{angle}-santa.png")
    layer.save(path)
    print(path, layer.size, "bbox", layer.getchannel("A").getbbox(),
          "corner alpha", arr[0, 0, 3], arr[-1, -1, 3])
print("done")
