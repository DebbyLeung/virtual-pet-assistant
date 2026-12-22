"""Re-angle the carrot cross-body bag layers per rabbit angle (2026-12-22,
user: "not in correct angle").

The previous layers (process-carrot-sheet.py) placed the confirmed sheet
item whole: Angle A showed the strap as a vertical loop floating on the
chest, Angle B showed the bag flat/frontal on the belly with the strap
loop floating outside the body. Neither matched the rabbit's angle.

This script reuses ONLY pixels from the confirmed sheet item (bag +
strap texture, via process-carrot-sheet.extract) and warps them to each
angle's geometry:

  Angle A (front): bag flat/frontal beside the LEFT hip, strap one
    CLEAN STRAIGHT diagonal from the right shoulder down to the bag
    (2026-12-22 user: "bag need straighter stripe" — no belly curve,
    no horizontal run, constant width), clipped to the base silhouette
    at the shoulder so it tucks behind it.
  Angle B (three-quarter): bag turned with the body at the near SIDE
    hip — perspective-narrowed, top edge foreshortened and rotated to
    the hip curve; strap the same clean straight diagonal from the far
    shoulder to the bag, constant width (no torso wrap curve/taper).

Both stay `under-occlusion`: occl-a/occl-b (full front arms/paws, z 40)
paint over the strap where it crosses the paws. A soft contact shadow
is baked under strap+bag, clipped to the base silhouette.

Outputs: client/src/assets/layers/body-{a,b}-carrot.png (512x768,
transparent) and the real-layer composite test
exports/carrot-lace-real-layer-test.png
(base + body-*-carrot + occl-* + head-*-lace, exactly the app stack:
carrot under-occlusion, lace over-occlusion on top of the ears).
"""
import importlib.util
import math
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy import ndimage
from scipy.spatial import cKDTree

SRC = os.path.dirname(os.path.abspath(__file__))
LAYERS = os.path.join(SRC, "..", "client", "src", "assets", "layers")
TEST_OUT = os.path.expanduser("exports/carrot-lace-real-layer-test.png")

spec = importlib.util.spec_from_file_location(
    "carrot_sheet", os.path.join(SRC, "process-carrot-sheet.py"))
sheet_mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sheet_mod)


def placed_items() -> tuple[Image.Image, Image.Image]:
    """The previous whole-item placements, rebuilt in memory as the
    pixel source for bag + strap texture (nothing regenerated)."""
    sheet = Image.open(sheet_mod.SHEET).convert("RGB")
    w, h = sheet.size
    item_a = sheet_mod.extract(sheet.crop((0, 0, w // 2, h)))
    item_b = sheet_mod.extract(sheet.crop((w // 2, 0, w, h)))
    return (
        sheet_mod.place(item_a, rotate_deg=0, target_h=392, cx=168, cy=538),
        sheet_mod.place(item_b, rotate_deg=0, target_h=388, cx=296, cy=516),
    )


def segment_bag(layer: Image.Image) -> Image.Image:
    """Carrot bag + leafy greens only. Bag body = strong orange,
    largest component; greens are yellow-green (r~g, both >> b) just
    above the bag top. Combined mask grown to include the painted
    outline; the strap above the greens is excluded."""
    a = np.asarray(layer).astype(np.int16)
    r, g, b, alpha = a[:, :, 0], a[:, :, 1], a[:, :, 2], a[:, :, 3]
    orange = (r > 160) & (r - g > 45) & (b < 140) & (alpha > 12)
    labels, n = ndimage.label(orange)
    sizes = ndimage.sum(orange, labels, range(1, n + 1))
    body = labels == (int(np.argmax(sizes)) + 1)
    ys, xs = np.where(body)
    top, cx = ys.min(), (xs.min() + xs.max()) // 2
    leaf = (g > 105) & (b < 115) & (r > 85) & (np.abs(r - g) < 50) \
        & (g - b > 55) & (alpha > 12)
    yy, xx = np.mgrid[0:a.shape[0], 0:a.shape[1]]
    leaf &= (yy > top - 48) & (yy < top + 14) & (np.abs(xx - cx) < 42)
    mask = ndimage.binary_dilation(body | leaf, iterations=4) & (alpha > 12)
    labels, n = ndimage.label(mask)
    sizes = ndimage.sum(mask, labels, range(1, n + 1))
    mask = labels == (int(np.argmax(sizes)) + 1)
    mask = ndimage.binary_fill_holes(mask)
    out = np.asarray(layer).copy()
    out[~mask] = 0
    im = Image.fromarray(out, "RGBA")
    return im.crop(im.getchannel("A").getbbox())


def strap_texture(layer: Image.Image, box: tuple[int, int, int, int]) -> Image.Image:
    """A straight run of the sheet strap, cleaned to a solid ribbon
    strip (fringe filled from the nearest strap pixel)."""
    crop = layer.crop(box)
    a = np.asarray(crop).copy()
    solid = a[:, :, 3] > 128
    # Keep the central band of the strand; drop checker fringe columns.
    cols = np.where(solid.mean(axis=0) > 0.6)[0]
    a = a[:, cols.min():cols.max() + 1]
    solid = a[:, :, 3] > 128
    fleck = (a[:, :, 1].astype(int) - a[:, :, 2].astype(int) > 32) & (a[:, :, 1] > 88)
    solid &= ~fleck
    _, inds = ndimage.distance_transform_edt(~solid, return_indices=True)
    a[:, :, :3] = a[inds[0], inds[1], :3]
    a[:, :, 3] = 255
    return Image.fromarray(a, "RGBA")



def bilinear(img: np.ndarray, xs: np.ndarray, ys: np.ndarray) -> np.ndarray:
    """Sample RGBA float array img at float coords (xs, ys); 0 outside."""
    h, w = img.shape[:2]
    x0 = np.floor(xs).astype(int)
    y0 = np.floor(ys).astype(int)
    fx = xs - x0
    fy = ys - y0
    out = np.zeros(xs.shape + (4,), dtype=np.float32)
    for dx, dy, weight in ((0, 0, (1 - fx) * (1 - fy)), (1, 0, fx * (1 - fy)),
                           (0, 1, (1 - fx) * fy), (1, 1, fx * fy)):
        xi, yi = x0 + dx, y0 + dy
        valid = (xi >= 0) & (xi < w) & (yi >= 0) & (yi < h)
        vals = img[np.clip(yi, 0, h - 1), np.clip(xi, 0, w - 1)]
        out += vals * (weight * valid)[:, :, None]
    return out


def ribbon(tex: Image.Image, path: list[tuple[float, float]],
           w_start: float, w_end: float) -> Image.Image:
    """Warp the strap texture along a polyline path (Catmull-Rom
    smoothed), width tapering w_start -> w_end. Texture tiles with
    mirroring along the length so the watercolour grain continues."""
    pts = []
    ext = [path[0]] + path + [path[-1]]
    for i in range(len(ext) - 3):
        p0, p1, p2, p3 = ext[i:i + 4]
        for t in np.linspace(0, 1, 40, endpoint=False):
            pts.append(tuple(
                0.5 * ((2 * p1[k]) + (-p0[k] + p2[k]) * t
                       + (2 * p0[k] - 5 * p1[k] + 4 * p2[k] - p3[k]) * t * t
                       + (-p0[k] + 3 * p1[k] - 3 * p2[k] + p3[k]) * t ** 3)
                for k in (0, 1)))
    pts.append(path[-1])
    # Resample evenly by arc length.
    seg = [math.hypot(pts[i + 1][0] - pts[i][0], pts[i + 1][1] - pts[i][1])
           for i in range(len(pts) - 1)]
    total = sum(seg)
    n = max(8, int(total / 6))
    samples, acc, j = [], 0.0, 0
    for i in range(n + 1):
        target = total * i / n
        while j < len(seg) - 1 and acc + seg[j] < target:
            acc += seg[j]
            j += 1
        f = 0 if seg[j] == 0 else (target - acc) / seg[j]
        samples.append((pts[j][0] + (pts[j + 1][0] - pts[j][0]) * f,
                        pts[j][1] + (pts[j + 1][1] - pts[j][1]) * f))
    # Inverse-map: each output pixel takes the nearest path sample;
    # u = arc length (texture tiles mirrored), v = signed offset
    # across the strap width.
    samples_np = np.array(samples)
    arc = np.linspace(0, total, n + 1)
    tangents = np.gradient(samples_np, axis=0)
    tangents /= np.linalg.norm(tangents, axis=1, keepdims=True) + 1e-9
    normals = np.stack([-tangents[:, 1], tangents[:, 0]], axis=1)
    halfs = (w_start + (w_end - w_start) * np.linspace(0, 1, n + 1)) / 2
    pad = int(max(w_start, w_end)) + 4
    x_lo = max(0, int(samples_np[:, 0].min()) - pad)
    x_hi = min(512, int(samples_np[:, 0].max()) + pad + 1)
    y_lo = max(0, int(samples_np[:, 1].min()) - pad)
    y_hi = min(768, int(samples_np[:, 1].max()) + pad + 1)
    yy, xx = np.mgrid[y_lo:y_hi, x_lo:x_hi]
    _, idx = cKDTree(samples_np).query(
        np.stack([xx.ravel(), yy.ravel()], axis=1))
    idx = idx.reshape(xx.shape)
    rel_x = xx - samples_np[idx, 0]
    rel_y = yy - samples_np[idx, 1]
    v = rel_x * normals[idx, 0] + rel_y * normals[idx, 1]
    along = rel_x * tangents[idx, 0] + rel_y * tangents[idx, 1]
    half = halfs[idx]
    u = arc[idx] + along
    period = tex.height * 2
    u_mod = np.mod(u, period)
    u_tex = np.where(u_mod < tex.height, u_mod, period - u_mod)
    v_tex = (v / (2 * half) + 0.5) * (tex.width - 1)
    tex_np = np.asarray(tex).astype(np.float32)
    sampled = bilinear(tex_np, v_tex, u_tex)
    # Anti-aliased strap edges; square ends (tucked under shoulder/bag).
    edge = np.clip(half - np.abs(v) + 0.5, 0, 1)
    inside = (u >= -0.5) & (u <= total + 0.5)
    sampled[:, :, 3] *= edge * inside
    out = np.zeros((768, 512, 4), dtype=np.uint8)
    out[y_lo:y_hi, x_lo:x_hi] = np.clip(sampled, 0, 255).astype(np.uint8)
    return Image.fromarray(out, "RGBA")


def perspective_bag(bag: Image.Image, width_scale: float,
                    top_scale: float, rotate_deg: float) -> Image.Image:
    """Turn the bag with the three-quarter body: narrower overall, top
    edge foreshortened more than the belly of the bag, then rotated to
    sit on the haunch curve."""
    w = max(1, round(bag.width * width_scale))
    bag = bag.resize((w, bag.height), Image.LANCZOS)
    pad = 30
    canvas = Image.new("RGBA", (w + pad * 2, bag.height + pad * 2), (0, 0, 0, 0))
    inset = w * (1 - top_scale) / 2
    # Inverse map: top edge inset by `inset`, widening to full width
    # at the bottom (foreshortening of the turned bag plane).
    yy, xx = np.mgrid[0:canvas.height, 0:canvas.width]
    f = (yy - pad) / bag.height
    ins = inset * (1 - np.clip(f, 0, 1))
    src_x = (xx - pad - ins) / np.maximum(w - 2 * ins, 1) * (w - 1)
    src_y = f * (bag.height - 1)
    sampled = bilinear(np.asarray(bag).astype(np.float32), src_x, src_y)
    valid = (f >= 0) & (f <= 1) & (src_x >= 0) & (src_x <= w - 1)
    sampled[:, :, 3] *= valid
    turned = Image.fromarray(np.clip(sampled, 0, 255).astype(np.uint8), "RGBA")
    return turned.rotate(rotate_deg, expand=True, resample=Image.BICUBIC)


def compose(base_name: str, strap: Image.Image, bag: Image.Image,
            bag_xy: tuple[int, int], clip_strap_to_base: bool) -> Image.Image:
    base = Image.open(os.path.join(LAYERS, base_name)).convert("RGBA")
    base_alpha = np.asarray(base)[:, :, 3]
    if clip_strap_to_base:
        # Shoulder end tucks behind the silhouette; the short run from
        # the body edge to the bag (outside the silhouette) is kept by
        # only clipping the upper part of the strap.
        s = np.asarray(strap).copy()
        keep = ndimage.binary_dilation(base_alpha > 12, iterations=2)
        upper = np.zeros_like(keep)
        upper[:470, :] = True
        s[upper & ~keep] = 0
        strap = Image.fromarray(s, "RGBA")
    layer = Image.new("RGBA", (512, 768), (0, 0, 0, 0))
    layer.alpha_composite(strap)
    layer.alpha_composite(bag, bag_xy)
    # Baked contact shadow under strap+bag, clipped to the rabbit.
    shadow = Image.new("RGBA", (512, 768), (0, 0, 0, 0))
    sil = layer.getchannel("A").point(lambda v: 90 if v > 12 else 0)
    shadow.paste(Image.new("RGBA", (512, 768), (120, 70, 80, 255)),
                 (3, 6), sil)
    shadow.putalpha(sil.transform((512, 768), Image.AFFINE, (1, 0, -3, 0, 1, -6))
                    .filter(ImageFilter.GaussianBlur(4)))
    sh = np.asarray(shadow).copy()
    sh[base_alpha <= 12] = 0
    out = Image.new("RGBA", (512, 768), (0, 0, 0, 0))
    out.alpha_composite(Image.fromarray(sh, "RGBA"))
    out.alpha_composite(layer)
    return out


def main() -> None:
    placed_a, placed_b = placed_items()
    bag_a = segment_bag(placed_a)
    bag_b = segment_bag(placed_b)
    # Straight runs of the sheet strap: A left strand, B diagonal strand
    # (sampled across its width via a rotated crop is unnecessary — the
    # A strand texture is the same strap; reuse it for both angles).
    tex = strap_texture(placed_a, (112, 430, 142, 575))
    print("bag A", bag_a.size, "bag B", bag_b.size, "strap tex", tex.size)

    # --- Angle A (front): bag flat beside left hip, diagonal strap ---
    # Bag keeps its frontal drawing; hung at the left hip, overlapping
    # the body edge, greens up at hip height, tip above the foot.
    bag_a_xy = (50, 552)
    bag_top_a = (bag_a_xy[0] + bag_a.width * 0.62, bag_a_xy[1] + 62)  # buried in bag body
    # One straight shoulder->hip diagonal, constant width; the paw
    # occlusion hides the middle run, visible ends stay collinear.
    strap_a = ribbon(tex, [
        (414, 360),          # over the right shoulder (clipped to base)
        bag_top_a,           # straight into the bag top at the left hip
    ], w_start=16, w_end=16)
    layer_a = compose("base-a.png", strap_a, bag_a, bag_a_xy, True)

    # --- Angle B (three-quarter): bag turned at the side hip ---
    bag_b_turned = perspective_bag(bag_b, width_scale=0.74,
                                   top_scale=0.78, rotate_deg=-10)
    bag_b_turned = bag_b_turned.crop(bag_b_turned.getchannel("A").getbbox())
    bag_b_xy = (56, 558)
    bag_top_b = (bag_b_xy[0] + bag_b_turned.width * 0.55, bag_b_xy[1] + 66)  # buried in bag body
    # Same clean straight diagonal, constant width (no wrap/taper).
    strap_b = ribbon(tex, [
        (354, 376),          # over the far shoulder (clipped to base)
        bag_top_b,           # straight into the side-hip bag top
    ], w_start=16, w_end=16)
    layer_b = compose("base-b.png", strap_b, bag_b_turned, bag_b_xy, True)

    for name, layer in (("body-a-carrot.png", layer_a),
                        ("body-b-carrot.png", layer_b)):
        path = os.path.join(LAYERS, name)
        layer.save(path)
        bbox = layer.getchannel("A").point(lambda v: 255 if v > 12 else 0).getbbox()
        print(path, layer.size, bbox, os.path.getsize(path) // 1024, "KB")

    # --- Real layer test: exactly the app stack for this item ---
    panels = []
    for ang, label in (("a", "A  base + carrot + occl + lace-over-ears"),
                       ("b", "B  base + carrot + occl + lace-over-ears")):
        panel = Image.new("RGBA", (512, 768), (255, 250, 245, 255))
        for f in (f"base-{ang}.png", f"body-{ang}-carrot.png",
                  f"occl-{ang}.png", f"head-{ang}-lace.png"):
            panel.alpha_composite(
                Image.open(os.path.join(LAYERS, f)).convert("RGBA"))
        panels.append((label, panel))
    test = Image.new("RGB", (512 * 2 + 24, 768 + 56), (255, 250, 245))
    draw = ImageDraw.Draw(test)
    for i, (label, panel) in enumerate(panels):
        x = 8 + i * (512 + 8)
        draw.text((x + 6, 14), label, fill=(91, 58, 58))
        test.paste(panel.convert("RGB"), (x, 48))
    test.save(TEST_OUT)
    print("test", TEST_OUT, test.size)


if __name__ == "__main__":
    main()
