"""Extract the confirmed carrot cross-body bag sheet (2026-12-22,
<source-image>
58cc516e-b21d-46e7-a105-b08a0decd8c0.webp; left = Angle A item, right =
Angle B item, checkerboard preview background + labels) into the real
body layers body-a-carrot.png / body-b-carrot.png on the shared 512x768
canvas. No regeneration: pixels come from the confirmed sheet only.

The old body-*-carrot layers did not match the sheet (tiny carrot, cut
strap fragments), so they are replaced. Each item is extracted complete
(full strap loop + bag, no cutout); placement puts the strap diagonally
across the torso with the bag at the hip, and the occlusion layer
(occl-a/b, z 40 over body-under z 20) paints the full front paws/arms
over the strap.
"""
import os

import numpy as np
from PIL import Image
from scipy import ndimage

SRC = os.path.dirname(os.path.abspath(__file__))
SHEET = os.path.expanduser(
    "~/<source-image>"
    "media-generation-create-carrot-cross-body-bag-a-0-"
    "58cc516e-b21d-46e7-a105-b08a0decd8c0.webp"
)
OUT = os.path.join(SRC, "..", "client", "src", "assets", "layers")


def extract(panel: Image.Image) -> Image.Image:
    """Key out the baked checkerboard (low saturation, bright) and keep
    the largest connected component (the complete bag + strap loop)."""
    # Drop the label strip at the bottom of each panel.
    panel = panel.crop((0, 0, panel.width, int(panel.height * 0.88)))
    a = np.asarray(panel.convert("RGB")).astype(np.int16)
    mx = a.max(axis=2)
    mn = a.min(axis=2)
    sat = mx - mn
    # Checker squares: sat ~0-8, value ~190/255. Bag/strap/greens are
    # saturated or dark. Smooth alpha across the boundary.
    alpha = np.clip((sat - 14) / 16.0, 0, 1)
    alpha = np.where(mx < 170, 1.0, alpha)  # dark strap outline/shadow side
    alpha = np.clip(alpha, 0, 1)
    solid = alpha > 0.5
    labels, n = ndimage.label(solid)
    if n > 1:
        sizes = ndimage.sum(solid, labels, range(1, n + 1))
        keep = labels == (int(np.argmax(sizes)) + 1)
        # Grow back into the anti-aliased fringe of the kept component.
        keep = ndimage.binary_dilation(keep, iterations=2)
        alpha = np.where(keep, alpha, 0)
    # Erode 1px to remove the grey checker fringe baked into edges.
    alpha = np.where(ndimage.binary_erosion(alpha > 0.5, iterations=2), alpha, 0)
    # Kill remaining checker-coloured pixels outright (low saturation,
    # bright) — they are the dotted grey fringe along the strap.
    alpha = np.where((sat < 20) & (mx > 150), 0, alpha)
    # Decontaminate the anti-aliased fringe: edge pixels are blends of
    # the item with the grey checker (~210); un-blend so no grey halo
    # survives on the white rabbit.
    rgb = a.astype(np.float32)
    fringe = (alpha > 0.02) & (alpha < 0.98)
    if fringe.any():
        aa = np.clip(alpha[fringe], 0.25, 1)[:, None]
        rgb[fringe] = np.clip((rgb[fringe] - (1 - aa) * 210.0) / aa, 0, 255)
    # Fill checker-eaten notches along the strap edge: close the solid
    # mask, make filled pixels opaque, colour them from the nearest
    # solid pixel.
    solid = alpha > 0.5
    closed = ndimage.binary_closing(solid, iterations=2)
    filled = closed & ~solid
    if filled.any():
        _, inds = ndimage.distance_transform_edt(
            ~solid, return_indices=True)
        rgb[filled] = rgb[inds[0][filled], inds[1][filled]]
        alpha = np.where(filled, 1.0, alpha)
    out = np.dstack([rgb, alpha * 255]).astype(np.uint8)
    im = Image.fromarray(out, "RGBA")
    bbox = im.getchannel("A").point(lambda v: 255 if v > 12 else 0).getbbox()
    return im.crop(bbox)


def place(item: Image.Image, rotate_deg: float, target_h: int,
          cx: int, cy: int) -> Image.Image:
    """Scale (and optionally rotate) the complete item onto 512x768,
    centred at (cx, cy)."""
    if rotate_deg:
        item = item.rotate(rotate_deg, expand=True, resample=Image.BICUBIC)
    scale = target_h / item.height
    item = item.resize(
        (max(1, round(item.width * scale)), target_h), Image.LANCZOS)
    canvas = Image.new("RGBA", (512, 768), (0, 0, 0, 0))
    canvas.alpha_composite(item, (cx - item.width // 2, cy - item.height // 2))
    return canvas


def main() -> None:
    sheet = Image.open(SHEET).convert("RGB")
    w, h = sheet.size
    item_a = extract(sheet.crop((0, 0, w // 2, h)))
    item_b = extract(sheet.crop((w // 2, 0, w, h)))
    print("extracted A", item_a.size, "B", item_b.size)

    # Angle A item is drawn with a vertical loop (front angle): strap up
    # the viewer's left side to the shoulder, bag at the left hip; the
    # left front paw overlaps the strap/bag top via occl-a.
    layer_a = place(item_a, rotate_deg=0, target_h=392, cx=168, cy=538)
    # Angle B item is already diagonal (bag lower-left, loop upper-right):
    # bag at the front hip, strap up to the viewer's right shoulder.
    layer_b = place(item_b, rotate_deg=0, target_h=388, cx=296, cy=516)

    for name, layer in (("body-a-carrot.png", layer_a),
                        ("body-b-carrot.png", layer_b)):
        path = os.path.join(OUT, name)
        layer.save(path)
        bbox = layer.getchannel("A").point(lambda v: 255 if v > 12 else 0).getbbox()
        print(path, layer.size, bbox, os.path.getsize(path) // 1024, "KB")


if __name__ == "__main__":
    main()
