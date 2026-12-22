#!/usr/bin/env python3
"""撫でる (pet) moves to Angle B (user request 2026-12-22).

Angle B base was the reminder rabbit with the calendar erased, so its belly
is blank and a pink calendar-top remnant sits at the chest — hidden by the
calendar/carrot props in feed/reminder, but exposed in the pet pose. This:
  1. erases the pink remnant from base-b (also fixes lace+carrot feed),
  2. makes prop-paws-b: Angle A belly + front paws, tone-matched and
     feathered inside the B silhouette, worn UNDER body accessories,
  3. makes prop-pawtips-b: Angle A paw tips worn OVER body accessories so
     the carrot-bag strap never covers the paws (user rule: 袋唔遮手),
  4. makes prop-hand-b: the petting hand refitted to the B head (crown is
     ~8px lower), red specks cleaned, soft contact shadow clipped to the
     rabbit/head-accessory silhouette.
Main stays Angle A; feed/reminder stay Angle B unchanged otherwise.
"""
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
L = ROOT / "client/src/assets/layers"
W, H = 512, 768


def load(name):
    return Image.open(L / name).convert("RGBA")


def save(img, name):
    img.save(L / name, "WEBP", quality=92, method=6)
    print("wrote", name)


def shift(img, dx, dy):
    out = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    out.alpha_composite(img, (dx, dy))
    return out


# --- 1. base-b: erase pink calendar-top remnant at the chest ---
base_b = np.array(load("base-b.webp")).astype(np.float32)
r, g, b, a = [base_b[:, :, i] for i in range(4)]
pink = (a > 10) & (r - g > 24) & (r > 165)
pink[:352] = False
pink[448:] = False
pink[:, :115] = False
pink[:, 395:] = False
# dilate 3px so the anti-aliased pink edge goes too
for _ in range(3):
    d = pink.copy()
    d[1:, :] |= pink[:-1, :]; d[:-1, :] |= pink[1:, :]
    d[:, 1:] |= pink[:, :-1]; d[:, :-1] |= pink[:, 1:]
    pink = d & (a > 10)
orig = base_b.copy()
# transparent pixels carry magenta garbage RGB in the webp — never sample
# or blur them; paint them fur-coloured first
base_b[base_b[:, :, 3] < 10, :3] = np.array([250, 240, 234], np.float32)
orig[orig[:, :, 3] < 10, :3] = np.array([250, 240, 234], np.float32)
for y in range(352, 448):
    row = np.where(pink[y])[0]
    if len(row) == 0:
        continue
    x0, x1 = row.min(), row.max()

    def sample(xs):
        ok = [x for x in xs if 0 <= x < W and orig[y, x, 3] > 200 and not pink[y, x]]
        if not ok:
            return np.array([250, 240, 234], np.float32)
        return np.median(orig[y, ok, :3], axis=0)

    left = sample(range(x0 - 30, x0 - 3))
    right = sample(range(x1 + 4, x1 + 31))
    t = np.linspace(0, 1, x1 - x0 + 1)[:, None]
    base_b[y, x0:x1 + 1, :3] = left[None, :] * (1 - t) + right[None, :] * t
# feather: blur the filled area, blend by distance from the pink mask edge
mask = Image.fromarray((pink * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(5))
m = (np.array(mask).astype(np.float32) / 255.0)[..., None]
blurred = np.array(Image.fromarray(base_b.astype(np.uint8)).filter(ImageFilter.GaussianBlur(6))).astype(np.float32)
base_b[:, :, :3] = orig[:, :, :3] * (1 - m) + blurred[:, :, :3] * m
base_b_img = Image.fromarray(base_b.astype(np.uint8))
save(base_b_img, "base-b.webp")

# --- 2. prop-paws-b: A belly + front paws under B body accessories ---
base_a = np.array(load("base-a.webp")).astype(np.float32)
bb = np.array(base_b_img).astype(np.float32)
# tone-match: shift A patch colours by (B belly median - A belly median)
reg = (slice(470, 610), slice(150, 360))
off = np.median(bb[reg[0], reg[1], :3].reshape(-1, 3), axis=0) - np.median(
    base_a[reg[0], reg[1], :3].reshape(-1, 3), axis=0)
print("tone offset", off)
patch = base_a.copy()
patch[:, :, :3] = np.clip(patch[:, :, :3] + off[None, None, :], 0, 255)
# feathered rounded-rect window over the paw/belly area, kept inside the
# B silhouette (eroded) so no outline mismatch shows
win = np.zeros((H, W), np.float32)
win[398:622, 102:414] = 1.0
win = np.array(Image.fromarray((win * 255).astype(np.uint8)).filter(
    ImageFilter.GaussianBlur(22))).astype(np.float32) / 255.0
sil = Image.fromarray((bb[:, :, 3] > 10).astype(np.uint8) * 255).filter(
    ImageFilter.GaussianBlur(9))
inside = np.clip((np.array(sil).astype(np.float32) / 255.0 - 0.55) / 0.45, 0, 1)
patch[:, :, 3] = win * inside * 255
save(Image.fromarray(patch.astype(np.uint8)), "prop-paws-b.webp")

# --- 3. prop-pawtips-b: A paw tips over the bag strap / scarf fringe ---
occl_a = np.array(load("occl-a.webp"))
occl_a[:430, :, 3] = 0  # drop the ear components, keep paw tips only
tips = shift(Image.fromarray(occl_a), 6, 4)  # B body sits a touch wider/lower
save(tips, "prop-pawtips-b.webp")

# --- 4. prop-hand-b: hand refitted to the B head + contact shadow ---
hand = np.array(load("prop-hand.webp")).astype(np.float32)
r, g, b, a = [hand[:, :, i] for i in range(4)]
# the hand alpha has pinholes that show the hat/fur beneath as red/grey
# dots — close them morphologically (max then min filter), edges untouched
alpha_img = Image.fromarray(hand[:, :, 3].astype(np.uint8))
closed = alpha_img.filter(ImageFilter.MaxFilter(11)).filter(ImageFilter.MinFilter(11))
hand[:, :, 3] = np.maximum(hand[:, :, 3], np.array(closed).astype(np.float32))
# pinhole RGB is garbage too; repaint newly-filled pixels skin-coloured
filled = np.array(closed) > np.array(alpha_img)
hand[filled, :3] = np.array([250, 224, 204], np.float32)
hand_img = shift(Image.fromarray(hand.astype(np.uint8)), 5, 7)
# contact shadow: hand silhouette dropped 10px, blurred, clipped to the
# rabbit + head-accessory silhouette so no blob floats over the background
sil_union = np.maximum.reduce([
    np.array(base_b_img)[:, :, 3],
    np.array(load("head-b-santa.webp"))[:, :, 3],
    np.array(load("head-b-lace.webp"))[:, :, 3],
])
shadow_alpha = np.array(shift(hand_img, 0, 8))[:, :, 3].astype(np.float32)
shadow_alpha = np.array(Image.fromarray(shadow_alpha.astype(np.uint8)).filter(
    ImageFilter.GaussianBlur(7))).astype(np.float32)
clip = np.array(Image.fromarray(sil_union).filter(ImageFilter.GaussianBlur(4))).astype(np.float32) / 255.0
shadow = np.zeros((H, W, 4), np.uint8)
shadow[:, :, 0], shadow[:, :, 1], shadow[:, :, 2] = 146, 88, 92
shadow[:, :, 3] = (shadow_alpha * clip * 0.22).astype(np.uint8)
out = Image.fromarray(shadow)
out.alpha_composite(hand_img)
save(out, "prop-hand-b.webp")
print("done")
