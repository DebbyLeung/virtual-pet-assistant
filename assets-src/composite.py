from PIL import Image
import os, json, sys

SRC = os.path.dirname(os.path.abspath(__file__))
A = os.path.join(SRC, "..", "assets")

# overlay placement: per pose, per item: (center_x%, top%, width%) of rabbit canvas
PLACE = json.loads(sys.argv[1]) if len(sys.argv) > 1 else {}

def load(n):
    return Image.open(os.path.join(A, n)).convert("RGBA")

def compose(pose, head, body):
    base = load(f"mochi-{pose}.webp")
    W, H = base.size
    canvas = Image.new("RGBA", (W, H), (255, 238, 232, 255))
    canvas.alpha_composite(base)
    for item in [body, head]:
        if not item:
            continue
        cx, top, wpc = PLACE[pose][item]
        acc = load(f"acc-{item}.webp")
        w = int(W * wpc / 100)
        acc = acc.resize((w, int(acc.height * w / acc.width)), Image.LANCZOS)
        canvas.alpha_composite(acc, (int(W * cx / 100 - w / 2), int(H * top / 100)))
    return canvas

combos = [
    ("main", "santa", "scarf"), ("main", "lace", "carrot"), ("main", None, None),
    ("main", "santa", "carrot"), ("main", "lace", "scarf"),
    ("pet", "santa", "scarf"), ("feed", "santa", "scarf"), ("reminder", "lace", "carrot"),
]
cols, rows = 4, 2
cw, ch = 380, 590
sheet = Image.new("RGBA", (cols * cw, rows * ch), (255, 255, 255, 255))
for i, (pose, head, body) in enumerate(combos):
    img = compose(pose, head, body)
    img.thumbnail((cw - 10, ch - 10))
    sheet.alpha_composite(img, ((i % cols) * cw + 5, (i // cols) * ch + 5))
sheet.convert("RGB").save(os.path.join(SRC, "composite-test.jpg"), quality=88)
print("ok")
