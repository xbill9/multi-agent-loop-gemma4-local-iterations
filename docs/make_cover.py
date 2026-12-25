"""The article cover: one pencil sharpened a little more each time, ending as a stub in its own shavings. No text."""
import hashlib
import math
import os
import random

from PIL import Image, ImageDraw

S = 2
PAPER, INK, BLUE, ORANGE, GREY, WHITE, WOOD, PINK = ("#f6f1e7", "#2b2f36", "#2f6fdb", "#e2622b", "#dcd4c5", "#ffffff",
                                                     "#ecc48f", "#e9a3a0")


def draw(W, H):
    im = Image.new("RGB", (W * S, H * S), PAPER)
    d = ImageDraw.Draw(im)

    def poly(pts, fill, line=True):
        pts = [(x * S, y * S) for x, y in pts]
        d.polygon(pts, fill=fill)
        if line:
            d.line(pts + [pts[0]], fill=INK, width=4 * S, joint="curve")

    table = H - 84
    d.rectangle((0, table * S, W * S, H * S), fill=GREY)
    rnd = random.Random(4)

    def shavings(cx, n, spread):
        for _ in range(n):
            x, y, r = cx + rnd.uniform(-spread, spread), table + rnd.uniform(-2, 30), rnd.uniform(15, 25)
            a = rnd.uniform(150, 260)
            box = [(x - r) * S, (y - r * .7) * S, (x + r) * S, (y + r * .7) * S]
            d.chord(box, a, a + 230, fill=WOOD, outline=INK, width=3 * S)
            d.arc([box[0] + 5 * S, box[1] + 5 * S, box[2] - 5 * S, box[3] - 5 * S], a, a + 230, fill=ORANGE, width=4 * S)

    def pencil(cx, top, cone, colour, lead):
        w = 46
        body = top + cone
        poly([(cx - w, body), (cx + w, body), (cx + w, table - 48), (cx - w, table - 48)], colour)
        for k in (-1, 1):
            d.line([((cx + k * w / 3) * S, (body + 4) * S), ((cx + k * w / 3) * S, (table - 50) * S)], fill=INK, width=2 * S)
        d.rectangle([(cx - w) * S, (table - 48) * S, (cx + w) * S, (table - 28) * S], fill=WHITE, outline=INK, width=4 * S)
        d.rectangle([(cx - w) * S, (table - 28) * S, (cx + w) * S, (table + 6) * S], fill=PINK, outline=INK, width=4 * S)
        if cone:
            f = lead / cone
            t = 0 if lead > 30 else 9  # a blunt tip after one turn
            poly([(cx - w, body)] + [(cx - w + i * w * 2 / 3, body + (12 if i % 2 else 0)) for i in range(1, 3)]
                 + [(cx + w, body), (cx + t, top), (cx - t, top)], WOOD)
            poly([(cx - t, top), (cx + t, top), (cx + t + (w - t) * f, top + lead), (cx - t - (w - t) * f, top + lead)], INK, False)
        else:
            d.ellipse([(cx - w) * S, (body - 15) * S, (cx + w) * S, (body + 15) * S], fill=WOOD, outline=INK, width=4 * S)
            d.ellipse([(cx - 11) * S, (body - 5) * S, (cx + 11) * S, (body + 5) * S], fill=INK)

    xs = [W * f for f in (.14, .36, .60, .85)]
    cy = 228
    for k in range(16):  # rays behind the one to stop at
        a = math.pi * k / 8 + .1
        if math.sin(a) > .8:
            continue
        d.line([((xs[1] + 128 * math.cos(a)) * S, (cy - 70 + 118 * math.sin(a)) * S),
                ((xs[1] + 160 * math.cos(a)) * S, (cy - 70 + 148 * math.sin(a)) * S)], fill=ORANGE, width=7 * S)
    pencil(xs[0], 78, 0, BLUE, 0)
    pencil(xs[1], 84, 106, ORANGE, 36)
    pencil(xs[2], 206, 106, BLUE, 36)
    pencil(xs[3], table - 176, 106, BLUE, 36)
    shavings(xs[1] + 92, 3, 26)
    shavings(xs[2] + 118, 9, 62)
    shavings(xs[3] - 108, 14, 70)
    shavings(xs[3] + 98, 9, 48)
    return im.resize((W, H), Image.LANCZOS)


for name, size in (("devto-cover", (1376, 578)), ("builder-cover", (1200, 675))):
    here = os.path.dirname(os.path.abspath(__file__))
    tmp = os.path.join(here, name + ".tmp.jpg")
    draw(*size).save(tmp, quality=90)
    with open(tmp, "rb") as f:
        out = f"{name}.{hashlib.sha256(f.read()).hexdigest()[:8]}.jpg"
    os.replace(tmp, os.path.join(here, out))
    print(out)
