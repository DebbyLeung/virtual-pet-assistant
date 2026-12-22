#!/usr/bin/env python3
"""2-angle layer system (user-confirmed diagram 2026-12-22).

Angle A (front) = former main pose set; Angle B (three-quarter) = former
reminder pose set with the baked calendar erased from the base. Poses are
differentiated only by occlusion prop layers extracted from the retired
per-pose occlusion layers: petting hand (pet), held carrot (feed),
calendar (reminder). Face/body/accessory layers exist per angle only.
"""
import shutil
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
L = ROOT / "client/src/assets/layers"


def load(name):
    return Image.open(L / name).convert("RGBA")


def save(img, name):
    img.save(L / name, "WEBP", quality=92, method=6)
    print("wrote", name)


def keep_region(img, x0=0, y0=0, x1=512, y1=768):
    a = np.array(img)
    mask = np.zeros(a.shape[:2], bool)
    mask[y0:y1, x0:x1] = True
    a[~mask, 3] = 0
    return Image.fromarray(a)


# --- Angle A: former main set, renamed ---
for src, dst in [
    ("base-main.webp", "base-a.webp"),
    ("head-main-lace.webp", "head-a-lace.webp"),
    ("head-main-santa.webp", "head-a-santa.webp"),
    ("body-main-scarf.webp", "body-a-scarf.webp"),
    ("body-main-carrot.webp", "body-a-carrot.webp"),
    ("occl-main.webp", "occl-a.webp"),
    # --- Angle B accessories/occlusion ears: former reminder set ---
    ("head-reminder-lace.webp", "head-b-lace.webp"),
    ("head-reminder-santa.webp", "head-b-santa.webp"),
    ("body-reminder-scarf.webp", "body-b-scarf.webp"),
    ("body-reminder-carrot.webp", "body-b-carrot.webp"),
]:
    shutil.copyfile(L / src, L / dst)
    print("copied", dst)

# occl-b: reminder ears (top) + front paws transplanted from occl-main so a
# paw sits over the carrot-bag strap; calendar/carrot props composite above
# the paws and hide them where they would clash.
save(keep_region(load("occl-reminder.webp"), y1=210), "occl-b.webp")

# --- Angle B base: reminder base with baked calendar erased ---
base = np.array(load("base-reminder.webp")).astype(np.float32)
x0, x1, y0, y1 = 88, 428, 398, 622
orig = base.copy()
for y in range(y0, y1):
    sil = np.where(orig[y, :, 3] > 10)[0]
    lx, rx = sil.min(), sil.max()
    left = np.median(orig[y, lx + 8 : lx + 30, :3], axis=0)
    right = np.median(orig[y, rx - 30 : rx - 8, :3], axis=0)
    t = np.linspace(0, 1, x1 - x0)[:, None]
    base[y, x0:x1, :3] = left[None, :] * (1 - t) + right[None, :] * t
fy = np.minimum(np.arange(y1 - y0), np.arange(y1 - y0)[::-1]) / 14.0
fx = np.minimum(np.arange(x1 - x0), np.arange(x1 - x0)[::-1]) / 14.0
m = np.clip(np.minimum(fy[:, None], fx[None, :]), 0, 1)[..., None]
blurred = np.array(Image.fromarray(base.astype(np.uint8)).filter(ImageFilter.GaussianBlur(7))).astype(np.float32)
base[y0:y1, x0:x1, :3] = blurred[y0:y1, x0:x1, :3]
base[y0:y1, x0:x1, :3] = orig[y0:y1, x0:x1, :3] * (1 - m) + base[y0:y1, x0:x1, :3] * m
save(Image.fromarray(base.astype(np.uint8)), "base-b.webp")

# --- Prop: petting hand (from occl-pet, hand component only) ---
hand = np.array(load("occl-pet.webp"))
r, g, b, a = [hand[:, :, i].astype(int) for i in range(4)]
skin = (a > 10) & (r > 180) & (r - b > 25) & (g - b > 12)
yy, xx = np.mgrid[0:768, 0:512]
skin &= (yy < 210) & (xx > 120)
# keep only the largest connected component (the hand; drops ear tip/specks)
from collections import deque
seen = np.zeros_like(skin); best = []
for sy, sx in zip(*np.where(skin)):
    if seen[sy, sx]:
        continue
    comp, dq = [], deque([(sy, sx)]); seen[sy, sx] = True
    while dq:
        cy, cx = dq.popleft(); comp.append((cy, cx))
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            ny, nx = cy + dy, cx + dx
            if 0 <= ny < 768 and 0 <= nx < 512 and skin[ny, nx] and not seen[ny, nx]:
                seen[ny, nx] = True; dq.append((ny, nx))
    if len(comp) > len(best):
        best = comp
skin = np.zeros_like(skin)
for cy, cx in best:
    skin[cy, cx] = True
hand[~skin, 3] = 0
hand_img = Image.fromarray(hand)
hand_img = hand_img.filter(ImageFilter.GaussianBlur(0.6))
# restore alpha strength lost to blur on interior
ha = np.array(hand_img)
ha[:, :, 3] = np.maximum(ha[:, :, 3], (skin * 255).astype(np.uint8))
save(Image.fromarray(ha), "prop-hand.webp")

# --- Prop: calendar + holding paws (from occl-reminder, drop ears) ---
save(keep_region(load("occl-reminder.webp"), y0=380), "prop-calendar.webp")

# --- Prop: held carrot (full carrot from base-feed + paws from occl-feed) ---
feed = np.array(load("base-feed.webp"))
r, g, b, a = [feed[:, :, i].astype(int) for i in range(4)]
orange = (a > 10) & (r > 140) & (r - b > 70) & (r >= g)
olive = (a > 10) & (r > 110) & (g > 100) & (r - b > 55) & (g - b > 45) & (b < 150)
carrot_mask = (orange | olive) & (yy > 275) & (yy < 535) & (xx > 155) & (xx < 325)
# dilate 2px to keep the painted outline
for _ in range(2):
    d = carrot_mask.copy()
    d[1:, :] |= carrot_mask[:-1, :]; d[:-1, :] |= carrot_mask[1:, :]
    d[:, 1:] |= carrot_mask[:, :-1]; d[:, :-1] |= carrot_mask[:, 1:]
    carrot_mask = d & (a > 10)
carrot = feed.copy()
carrot[~carrot_mask, 3] = 0
carrot_img = Image.fromarray(carrot)
# paws from occl-feed lower component (near-white blobs either side)
occl_feed = np.array(load("occl-feed.webp"))
r2, g2, b2, a2 = [occl_feed[:, :, i].astype(int) for i in range(4)]
paw_mask = (a2 > 10) & (r2 > 225) & (g2 > 215) & (yy > 330) & (yy < 462)
occl_feed[~paw_mask, 3] = 0
carrot_img.alpha_composite(Image.fromarray(occl_feed))
save(carrot_img, "prop-carrot.webp")
print("done")
