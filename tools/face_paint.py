"""The Riftz face print (0.4.0): the flat artwork that is laid on the 3D box by tools/render_pedal.py.

    python tools/face_paint.py            writes tools/chassis/face.png (the texture)

Our own design, not a copy of any product: the freak-lab stompbox of the earlier skins as a cream enamel box under an
ink screen print.
- the Greasy.wtf mark at the top, the RIFTZ wordmark with a mint offset;
- a mint panel with six knobs (SIZE the big one; red, black and yellow caps), a printed scale round every knob and the
  name under it (a standing knob hides what is behind it, never what is under it);
- TUBE, a 2-way toggle: tube in / clean;
- a picture window with the holed pocket watch and its tentacles, two lamps and the ENGAGE and FREEZE footswitches.
Everything is drawn from code with fixed seeds. Nothing is traced or copied. MIT, (c) 2026 GreasyCratez.
"""
import math
import os
import sys

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import face_geom as G  # noqa: E402
import gc_mark  # noqa: E402

K = 5                                                # texture pixels per face unit
FONT_ARCHIVO = os.path.join(HERE, "fonts", "ArchivoBlack-Regular.ttf")
FONT_SEMI = os.path.join(HERE, "fonts", "BarlowSemiCondensed-SemiBold.ttf")
FONT_MED = os.path.join(HERE, "fonts", "BarlowSemiCondensed-Medium.ttf")

CREAM = (232, 227, 208)                              # the enamel (the 3D box uses the same colour)
PAPER = (246, 242, 228)
INK = (34, 40, 38)
MINT = (124, 214, 188)
MINT_D = (70, 158, 132)
RED = (206, 62, 54)
YELLOW = (240, 192, 64)
ICE = (110, 220, 255)


def value_noise(w, h, cell, rng, sx=1.0):
    cw = max(1, int(cell * sx))
    small = rng.random((h // cell + 3, w // cw + 3)).astype(np.float32)
    im = Image.fromarray((small * 255).astype(np.uint8), "L").resize((w + 2 * cw, h + 2 * cell), Image.BICUBIC)
    return np.asarray(im.crop((cw, cell, cw + w, cell + h)), np.float32) / 255.0


def font(path, size):
    return ImageFont.truetype(path, int(round(size * K)))


def P(pts):
    return [(x * K, y * K) for x, y in pts]


class Canvas:
    def __init__(self, base):
        self.im = Image.fromarray(np.clip(base, 0, 255).astype(np.uint8), "RGB").convert("RGBA")
        self.d = ImageDraw.Draw(self.im, "RGBA")

    def refresh(self):
        self.d = ImageDraw.Draw(self.im, "RGBA")

    def text(self, xy, s, size, fill=CREAM, path=FONT_ARCHIVO, track=0.0, anchor="mm"):
        """Tracked text centred (or left / right anchored) on xy, in face units."""
        f = font(path, size)
        ws = [self.d.textlength(ch, font=f) for ch in s]
        total = sum(ws) + track * K * (len(s) - 1)
        x = xy[0] * K - (total / 2 if anchor[0] == "m" else (total if anchor[0] == "r" else 0))
        for ch, w_ in zip(s, ws):
            self.d.text((x, xy[1] * K), ch, font=f, fill=tuple(fill) + (255,), anchor="l" + anchor[1])
            x += w_ + track * K
        return total / K

    def line(self, pts, w=1.0, fill=CREAM, alpha=255):
        self.d.line(P(pts), fill=tuple(fill) + (alpha,), width=max(1, int(round(w * K))), joint="curve")

    def disc(self, cx, cy, r, fill, alpha=255):
        self.d.ellipse([(cx - r) * K, (cy - r) * K, (cx + r) * K, (cy + r) * K], fill=tuple(fill) + (alpha,))

    def ring(self, cx, cy, r, w, fill, alpha=255):
        self.d.ellipse([(cx - r) * K, (cy - r) * K, (cx + r) * K, (cy + r) * K], outline=tuple(fill) + (alpha,),
                       width=max(1, int(round(w * K))))

    def rrect(self, box, r, fill=None, outline=None, w=1.0, alpha=255):
        self.d.rounded_rectangle([v * K for v in box], radius=r * K, fill=None if fill is None else tuple(fill) + (alpha,),
                                 outline=None if outline is None else tuple(outline) + (alpha,), width=max(1, int(round(w * K))))

    def paste_mask(self, mask, xy, fill, alpha=255):
        layer = Image.new("RGBA", mask.size, tuple(fill) + (255,))
        layer.putalpha(mask.point(lambda v: v * alpha // 255))
        self.im.alpha_composite(layer, (int(round(xy[0])), int(round(xy[1]))))
        self.refresh()


# ----------------------------------------------------------------------------------------------------------------
# The ground: cream enamel with a faint orange peel
# ----------------------------------------------------------------------------------------------------------------
def ground():
    w, h = G.FW * K, G.FH * K
    rng = np.random.default_rng(3)
    peel = (value_noise(w, h, 3, rng) - 0.5) * 0.030 + (value_noise(w, h, 40, rng) - 0.5) * 0.05
    v = np.linspace(0, 1, h, dtype=np.float32)[:, None]
    lum = 1.0 + peel - 0.04 * v
    return np.array(CREAM, np.float32)[None, None, :] * lum[..., None]


def banner(c):
    mw = 84
    m = gc_mark.mask(int(mw * K))
    c.paste_mask(m, ((G.FW / 2 - mw / 2) * K, (33 - m.height / K / 2) * K), INK)
    for side in (-1, 1):
        x0 = G.FW / 2 + side * 54
        x1 = G.FW / 2 + side * 128
        c.line([(x0, 33), (x1, 33)], w=0.7, fill=INK, alpha=210)
        c.disc(x1, 33, 1.8, INK, 230)
        c.line([(x0, 29), (x0 + side * 10, 29)], w=0.5, fill=INK, alpha=140)
        c.line([(x0, 37), (x0 + side * 10, 37)], w=0.5, fill=INK, alpha=140)


def pinstripe(c):
    c.rrect([19, 19, G.FW - 19, G.FH - 19], 15, outline=INK, w=0.9, alpha=230)


def wordmark(c):
    word = "RIFTZ"
    f = font(FONT_ARCHIVO, 56)
    ws = [c.d.textlength(ch, font=f) for ch in word]
    track = 3.0 * K
    total = sum(ws) + track * (len(word) - 1)
    x = G.FW * K / 2 - total / 2
    y = G.WORD_BASE * K
    pos = []
    xx = x
    for ch, w_ in zip(word, ws):
        pos.append((xx, w_))
        xx += w_ + track
    # a mint offset behind the ink, then a sliver of light on top
    for (px_, w_), ch in zip(pos, word):
        c.d.text((px_ + 2.6 * K, y + 2.8 * K), ch, font=f, fill=MINT + (255,), anchor="ls", stroke_width=int(0.8 * K))
    for (px_, w_), ch in zip(pos, word):
        c.d.text((px_, y), ch, font=f, fill=INK + (255,), anchor="ls")
    # the time hole: the Z is torn by a diagonal hairline
    zx, zw = pos[-1]
    c.line([(zx / K - 2, G.WORD_BASE - 40), (zx / K + zw / K + 3, G.WORD_BASE + 2)], w=0.8, fill=CREAM)
    c.text((G.FW / 2, G.WORD_BASE + 22), "GRANULAR  TIME  HOLE", 11, INK, track=3.0, path=FONT_SEMI)


def panel(c):
    x0, y0, x1, y1 = G.PANEL
    c.rrect([x0 + 1.5, y0 + 2.5, x1 + 1.5, y1 + 2.5], 12, fill=(150, 150, 130), alpha=120)
    c.rrect([x0, y0, x1, y1], 12, fill=MINT)
    c.rrect([x0, y0, x1, y1], 12, outline=INK, w=1.6)
    c.rrect([x0 + 5, y0 + 5, x1 - 5, y1 - 5], 8, outline=INK, w=0.5, alpha=110)
    for sx in (x0 + 11, x1 - 11):
        for sy in (y0 + 11, y1 - 11):
            c.disc(sx, sy, 2.6, (200, 204, 196))
            c.ring(sx, sy, 2.6, 0.6, INK)
            c.line([(sx - 1.6, sy - 1.0), (sx + 1.6, sy + 1.0)], w=0.5, fill=INK)


def scale_ticks(c, u, v, r, ink, n=9):
    r0 = r + 6.0
    for i in range(n):
        a = math.radians(-150 + 300 * i / (n - 1))
        end = i in (0, n - 1)
        x, y = u + r0 * math.sin(a), v - r0 * math.cos(a)
        c.disc(x, y, 1.55 if end else 1.15, ink, 235)


def knob_scales(c):
    for name, (u, v) in G.KNOBS.items():
        r = G.RADIUS.get(name, G.KNOB_R)
        scale_ticks(c, u, v, r, INK, 11 if name == "Size" else 9)
        label = {"Nutrients": "NUTRIENT"}.get(name, name.upper())
        c.text((u, v + r + 14.5), label, 11.5, INK, track=1.2)


def tube_labels(c):
    tx, ty = G.TOGGLE
    c.ring(tx, ty, 15.5, 0.9, INK, 200)
    c.text((tx + 30, ty - 12), "TUBE", 10.5, INK, anchor="lm", path=FONT_ARCHIVO, track=1.0)
    c.text((tx + 30, ty + 13), "CLEAN", 10.5, INK, anchor="lm", path=FONT_ARCHIVO, track=1.0)
    c.text((tx - 24, ty), "TUBE", 7.5, INK, anchor="rm", path=FONT_SEMI, track=1.0)


def plaque(c):
    u, v = G.PLAQUE
    c.rrect([u - 36, v - 26, u + 36, v + 20], 6, fill=INK)
    c.rrect([u - 33, v - 23, u + 33, v + 17], 4, outline=MINT, w=0.6, alpha=210)
    c.text((u, v - 11), "GC-34", 13, MINT, track=1.6)
    c.line([(u - 26, v + 1), (u + 26, v + 1)], w=0.5, fill=MINT, alpha=150)
    c.text((u, v + 9), "CRATE-DUG FILTH", 5.2, MINT, path=FONT_SEMI, track=0.9)


def gear(c, cx, cy, r, teeth, fill, hole=True):
    pts = []
    for i in range(teeth * 2):
        a = math.pi * i / teeth
        rr = r if i % 2 == 0 else r * 0.74
        pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
        pts.append((cx + rr * math.cos(a + math.pi / (teeth * 2.0)), cy + rr * math.sin(a + math.pi / (teeth * 2.0))))
    c.d.polygon(P(pts), fill=tuple(fill) + (255,))
    if hole:
        c.disc(cx, cy, r * 0.32, PAPER)


def tentacle(c, pts, w0, w1, fill):
    """A tentacle along pts, tapering from w0 to w1, with suckers."""
    n = len(pts)
    for i in range(n - 1):
        t = i / max(1, n - 2)
        w = w0 + (w1 - w0) * t
        c.line([pts[i], pts[i + 1]], w=w, fill=fill)
        c.disc(pts[i][0], pts[i][1], w / 2, fill)
    for i in range(1, n - 1, 2):
        t = i / (n - 1)
        w = w0 + (w1 - w0) * t
        c.disc(pts[i][0], pts[i][1] - 0.2, w * 0.22, PAPER, 235)


def picture(c):
    x0, y0, x1, y1 = G.WINDOW
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    c.rrect([x0, y0, x1, y1], 9, fill=PAPER)
    mask = Image.new("L", c.im.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle([x0 * K, y0 * K, x1 * K, y1 * K], radius=9 * K, fill=255)
    # a halftone swirl pulled into the hole: dot size follows a spiral
    dots = Image.new("RGBA", c.im.size, (0, 0, 0, 0))
    dd = ImageDraw.Draw(dots)
    for yy in np.arange(y0 + 2, y1, 3.6):
        for xx in np.arange(x0 + 2 + (int((yy - y0) / 3.6) % 2) * 1.8, x1, 3.6):
            dx, dy = (xx - cx) / 2.6, (yy - cy)
            ang = math.atan2(dy, dx)
            rad = math.hypot(dx, dy)
            sw = 0.5 + 0.5 * math.sin(3 * ang + rad * 0.20)
            r = 0.15 + 1.35 * sw * min(1.0, rad / 14.0)
            dd.ellipse([(xx - r) * K, (yy - r) * K, (xx + r) * K, (yy + r) * K], fill=INK + (255,))
    dots.putalpha(ImageChops.multiply(dots.getchannel("A"), mask))
    c.im.alpha_composite(dots)
    c.refresh()
    # tentacles out of the hole, then gears either side
    def arm(sg):
        out = []
        for i in range(16):
            t = i / 15.0
            out.append((cx + sg * (27 + 58 * t), cy + 17 - 27 * math.sin(math.pi * t) + 6 * t * t - 9 * t ** 5))
        return out
    t_l, t_r = arm(-1), arm(1)
    for t in (t_l, t_r):
        tentacle(c, t, 7.4, 2.2, INK)
        tentacle(c, [(x, y - 0.5) for x, y in t], 5.8, 1.5, MINT)
    gear(c, x0 + 26, cy - 8, 8.5, 9, INK)
    gear(c, x0 + 42, cy + 15, 5.2, 7, INK)
    gear(c, x1 - 26, cy + 6, 9.5, 10, INK)
    gear(c, x1 - 44, cy - 14, 5.0, 7, INK)
    # the pocket watch: crown, ring, dial, twelve marks, hands, the hole in the middle
    c.rrect([cx - 3.4, cy - 31, cx + 3.4, cy - 22], 2, fill=INK)
    c.ring(cx, cy - 31, 4.2, 1.1, INK)
    c.disc(cx, cy + 1, 27.5, INK)
    c.disc(cx, cy + 1, 25.0, PAPER)
    c.ring(cx, cy + 1, 25.0, 0.7, MINT_D)
    for i in range(12):
        a = math.radians(30 * i)
        r0, r1 = (19.5, 24) if i % 3 == 0 else (21.5, 24)
        c.line([(cx + r0 * math.sin(a), cy + 1 - r0 * math.cos(a)), (cx + r1 * math.sin(a), cy + 1 - r1 * math.cos(a))],
               w=1.5 if i % 3 == 0 else 0.8, fill=INK)
    a = math.radians(300)
    c.line([(cx, cy + 1), (cx + 12 * math.sin(a), cy + 1 - 12 * math.cos(a))], w=1.6, fill=INK)
    a = math.radians(40)
    c.line([(cx, cy + 1), (cx + 17 * math.sin(a), cy + 1 - 17 * math.cos(a))], w=1.0, fill=INK)
    # the hole, a ragged burst with an eye in it
    pts = []
    for i in range(24):
        a = math.tau * i / 24
        rr = 10.5 if i % 2 == 0 else 6.6
        pts.append((cx + rr * math.cos(a), cy + 1 + rr * math.sin(a)))
    c.d.polygon(P(pts), fill=INK + (255,))
    c.disc(cx, cy + 1, 5.6, MINT)
    c.disc(cx, cy + 1, 3.0, INK)
    c.disc(cx - 0.9, cy + 0.2, 0.9, PAPER)
    # the frame
    c.rrect([x0, y0, x1, y1], 9, outline=INK, w=2.6)
    c.rrect([x0 - 3.5, y0 - 3.5, x1 + 3.5, y1 + 3.5], 12, outline=INK, w=0.7, alpha=200)


def footswitch_marks(c):
    for name, (u, v) in G.FS.items():
        c.ring(u, v, 40, 0.9, INK, 200)
        lu, lv = G.LED[name]
        c.disc(lu, lv, G.LED_R + 2.6, (24, 26, 25), 255)
        c.ring(lu, lv, G.LED_R + 2.6, 0.7, CREAM, 230)
        c.text((lu + 14, lv), name.upper(), 9.5, INK, track=1.4, anchor="lm" if name == "Engage" else "lm", path=FONT_ARCHIVO)
    c.text((G.FS["Freeze"][0], G.FS["Freeze"][1] + 58), "", 6, INK)


def paint():
    c = Canvas(ground())
    panel(c)
    picture(c)
    wordmark(c)
    knob_scales(c)
    tube_labels(c)
    plaque(c)
    footswitch_marks(c)
    pinstripe(c)
    c.rrect([108, 15, G.FW - 108, 24], 0, fill=CREAM)       # the stripe stops for the mark
    banner(c)
    return c.im.convert("RGB")


if __name__ == "__main__":
    out_dir = os.path.join(HERE, "chassis")
    os.makedirs(out_dir, exist_ok=True)
    im = paint()
    im.save(os.path.join(out_dir, "face.png"), optimize=True)
    print("face_paint: %dx%d -> %s" % (im.width, im.height, os.path.join(out_dir, "face.png")))
