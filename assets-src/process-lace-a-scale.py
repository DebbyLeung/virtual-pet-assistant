"""Scale ONLY the Angle A lace hair band to 0.8x, centred on the head.

User 2026-12-22: Angle A lace correct but resize to 0.8 of original
(keep centred on head, over ears). Regenerates the flat-fitted A
layer from lace-sheet-2026-12-22.webp (process-lace-new.py) so
reruns never double-scale, then shrinks the band about its own
bbox centre — same centre on the head, still over-occlusion
(band on top of ears). Closet thumbnail scaled the same way.
Angle B is process-lace-b-refit.py; run it after this to refresh
the real A/B composite export.
"""
import importlib.util
import os

import numpy as np
from PIL import Image

SRC = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(SRC, "..", "client", "src", "assets")
SCALE = 0.8

spec = importlib.util.spec_from_file_location(
    "lace_new", os.path.join(SRC, "process-lace-new.py"))
lace_new = importlib.util.module_from_spec(spec)
spec.loader.exec_module(lace_new)


def scale_about_centre(layer: Image.Image) -> Image.Image:
    bb = layer.getchannel("A").point(lambda v: 255 if v > 16 else 0).getbbox()
    crop = layer.crop(bb)
    small = crop.resize((round(crop.width * SCALE),
                         round(crop.height * SCALE)), Image.LANCZOS)
    out = Image.new("RGBA", layer.size, (0, 0, 0, 0))
    cx, cy = (bb[0] + bb[2]) / 2, (bb[1] + bb[3]) / 2
    out.alpha_composite(small, (round(cx - small.width / 2),
                                round(cy - small.height / 2)))
    return out


def main() -> None:
    sheet = np.asarray(
        Image.open(lace_new.SHEET).convert("RGB")).astype(np.float32)
    y0, y1, width, x, y = lace_new.FITS["a"]
    sprite = lace_new.extract(sheet, y0, y1)
    layer = scale_about_centre(lace_new.fit("a", sprite, width, x, y))
    path = os.path.join(ASSETS, "layers", "head-a-lace.png")
    layer.save(path)
    bb = layer.getchannel("A").point(lambda v: 255 if v > 16 else 0).getbbox()
    print(path, layer.size, "bbox", bb, os.path.getsize(path) // 1024, "KB")

    thumb = sprite.resize((498, round(sprite.height * 498 / sprite.width)),
                          Image.LANCZOS)
    canvas = Image.new("RGBA", thumb.size, (0, 0, 0, 0))
    canvas.alpha_composite(thumb)
    tpath = os.path.join(ASSETS, "acc-lace.png")
    scale_about_centre(canvas).save(tpath)
    print(tpath, canvas.size)


if __name__ == "__main__":
    main()
