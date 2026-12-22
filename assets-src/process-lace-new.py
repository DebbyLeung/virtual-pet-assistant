"""Install the 2026-12-22 lace ribbon headband sheet into the Space.

Source: lace-sheet-2026-12-22.webp — complete pink/white lace band with
bow, Angle A on top / Angle B below, baked checkerboard preview
background, NO ear cutout (user rule: make the complete item, then the
under-occlusion ear layer overlaps it).

Extraction: the checkerboard is warm-neutral (R-G ~ 2-4) while the lace
is pink (R-G > 11), so R-G seeds the mask; largest component + hole
fill gives the whole band. Neutral pixels inside the mask are checker
showing through pale lace — their luminance is compressed to ivory so
no grey squares survive. Each angle is fitted onto the shared 512x768
canvas over the head curve with a soft contact shadow clipped to the
base silhouette. Also writes the closet thumbnail from Angle A.

Head equip is exclusive (santa XOR lace, one `head` field); this script
only replaces the lace layers/thumbnail and never touches santa.
"""
import os

import numpy as np
from PIL import Image, ImageFilter
from scipy import ndimage

SRC = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(SRC, "..", "client", "src", "assets")
SHEET = os.path.join(SRC, "lace-sheet-2026-12-22.webp")

# angle -> (sheet y0, sheet y1, fitted width, x, y) on the 512x768 canvas
FITS = {
    "a": (0, 760, 300, 98, 68),
    "b": (800, 1520, 310, 90, 82),
}


def extract(sheet: np.ndarray, y0: int, y1: int) -> Image.Image:
    crop = sheet[y0:y1]
    r, g, b = crop[..., 0], crop[..., 1], crop[..., 2]
    rg = r - g
    seed = rg > 11
    closed = ndimage.binary_closing(seed, structure=np.ones((5, 5)), iterations=1)
    lab, n = ndimage.label(closed)
    sizes = ndimage.sum_labels(closed, lab, range(1, n + 1))
    mask = lab == (np.argmax(sizes) + 1)  # the band, not the label pill
    mask = ndimage.binary_fill_holes(mask)
    mask = ndimage.binary_closing(mask, structure=np.ones((7, 7)), iterations=1)
    mask = ndimage.binary_fill_holes(mask)
    alpha = np.clip(ndimage.gaussian_filter(mask.astype(np.float32), 1.2) * 1.15, 0, 1)
    # Decontaminate neutral checker pixels inside the mask -> ivory lace.
    lum = 0.299 * r + 0.587 * g + 0.114 * b
    neutral = np.clip((16 - rg) / 12, 0, 1)
    t = np.clip((lum - 150) / 105, 0, 1)
    ivory = np.dstack([248 + 7 * t, 232 + 18 * t, 234 + 18 * t])
    rgb = crop * (1 - neutral[..., None] * 0.92) + ivory * (neutral[..., None] * 0.92)
    out = np.dstack([np.clip(rgb, 0, 255), alpha * 255]).astype(np.uint8)
    im = Image.fromarray(out, "RGBA")
    bb = im.getchannel("A").point(lambda v: 255 if v > 16 else 0).getbbox()
    return im.crop(bb)


def fit(angle: str, sprite: Image.Image, width: int, x: int, y: int) -> Image.Image:
    height = round(sprite.height * width / sprite.width)
    sp = sprite.resize((width, height), Image.LANCZOS)
    layer = Image.new("RGBA", (512, 768), (0, 0, 0, 0))
    # Contact shadow: silhouette blurred, offset down, clipped to base.
    base = Image.open(os.path.join(OUT, "layers", f"base-{angle}.png"))
    sil = Image.new("RGBA", sp.size, (150, 80, 95, 255))
    sil.putalpha(
        sp.getchannel("A").point(lambda v: int(v * 0.38)).filter(ImageFilter.GaussianBlur(3))
    )
    shadow = Image.new("RGBA", (512, 768), (0, 0, 0, 0))
    shadow.alpha_composite(sil, (x, y + 5))
    arr = np.array(shadow)
    base_alpha = np.array(base.getchannel("A")).astype(float) / 255
    arr[..., 3] = (arr[..., 3].astype(float) * base_alpha).astype(np.uint8)
    layer.alpha_composite(Image.fromarray(arr, "RGBA"))
    layer.alpha_composite(sp, (x, y))
    return layer


def main() -> None:
    sheet = np.asarray(Image.open(SHEET).convert("RGB")).astype(np.float32)
    for angle, (y0, y1, width, x, y) in FITS.items():
        sprite = extract(sheet, y0, y1)
        layer = fit(angle, sprite, width, x, y)
        path = os.path.join(OUT, "layers", f"head-{angle}-lace.png")
        layer.save(path)
        bb = layer.getchannel("A").point(lambda v: 255 if v > 16 else 0).getbbox()
        print(path, layer.size, "bbox", bb, os.path.getsize(path) // 1024, "KB")
        if angle == "a":
            thumb = sprite.resize((498, round(sprite.height * 498 / sprite.width)), Image.LANCZOS)
            tpath = os.path.join(OUT, "acc-lace.png")
            thumb.save(tpath)
            print(tpath, thumb.size, os.path.getsize(tpath) // 1024, "KB")


if __name__ == "__main__":
    main()
