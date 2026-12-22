import numpy as np
from PIL import Image, ImageFilter
import os

SRC = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(SRC, "..", "client", "src", "assets")

SHEETS = {
    "main": "media-generation-create-a-clean-3x3-character-s-0-0dec7996-8af3-48cc-b3b4-9bbde0ba859d.webp",
    "pet": "media-generation-create-a-clean-3x3-character-s-0-24e47264-2b03-4824-8f5d-93d30b0c356e.webp",
    "feed": "media-generation-create-a-clean-3x3-character-s-0-6ef13d7c-2bb7-4fc7-8ff7-1a05519c51be.webp",
    "reminder": "media-generation-create-a-clean-3x3-character-s-0-218474c2-2f08-4161-b84a-764c4ec0765f.webp",
}
HEADS = ["none", "lace", "santa"]   # rows
BODIES = ["none", "scarf", "carrot"]  # cols


def key(im):
    """Magenta chroma-key with despill (same as process.py)."""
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


def cells(sheet):
    w, h = sheet.size
    cw, ch = w // 3, h // 3
    return [[sheet.crop((c * cw, r * ch, (c + 1) * cw, (r + 1) * ch))
             for c in range(3)] for r in range(3)]


def fix_main_lace(grid):
    """Middle-row scarf/carrot cells wrongly also wear the Santa hat.
    Paste the lace-only cell's head top (same row, same alignment) over them."""
    head_src = grid[1][0]
    for col in (1, 2):
        target = grid[1][col].copy()
        mask = Image.new("L", target.size, 0)
        px = np.zeros((target.height, target.width), dtype=np.uint8)
        px[:158, :] = 255
        px[:205, 445:] = 255  # clear pom-pom remnant right of the bow
        mask = Image.fromarray(px).filter(ImageFilter.GaussianBlur(6))
        target.paste(head_src, (0, 0), mask)
        grid[1][col] = target


def fix_pet_lace(grid):
    """Middle-row lace cells show a red cap sliver under the patting hand.
    Recolour those red pixels to warm white fur, keeping shading."""
    for col in range(3):
        im = grid[1][col].convert("RGB")
        a = np.asarray(im).astype(np.float32)
        r, g, b = a[..., 0], a[..., 1], a[..., 2]
        yy, xx = np.mgrid[0:a.shape[0], 0:a.shape[1]]
        red = (r > 140) & (g < 115) & (b < 115) & (r - g > 70) & (yy < 175) & (xx < 340)
        lum = np.clip((0.35 * r + 0.45 * g + 0.2 * b) / 150.0, 0.82, 1.04)
        fur = np.stack([248 * lum, 240 * lum, 233 * lum], axis=-1)
        a[red] = fur[red]
        grid[1][col] = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


for pose, fname in SHEETS.items():
    sheet = Image.open(os.path.join(SRC, fname)).convert("RGB")
    grid = cells(sheet)
    if pose == "main":
        fix_main_lace(grid)
    if pose == "pet":
        fix_pet_lace(grid)
    for r, head in enumerate(HEADS):
        for c, body in enumerate(BODIES):
            out = key(grid[r][c])
            path = os.path.join(OUT, f"mochi-{pose}-{head}-{body}.webp")
            out.save(path, quality=90)
            print(path, out.size, os.path.getsize(path) // 1024, "KB")
print("done")
