"""The Sitarz face print (0.2.0): the flat artwork that is laid on the 3D box by tools/render_pedal.py.

    python tools/face_paint.py            writes tools/chassis/face.png (the texture)

The layout follows the sitar pedal Sitarz is modelled on (measured off a product photo, tools/face_geom.py): a white
box, a pale green field inside a maroon keyline, fine henna line art all over it, a row of five knobs under LEVELS and
TIMBRE, a white knob in a maroon tag at the top right, a two-digit display, a ladder of scale lamps, a big maroon
script wordmark with a tan shadow, a footswitch in each lower corner.
What is ours: every stroke of the henna (paisleys, rosettes and vines drawn from code with fixed seeds), the script
"Sitarz" (drawn with a broad-nib pen from our own letter paths), the sitar that lies behind the word with a record for
its gourd, a peacock feather's eye in the tag, the Greasy.wtf mark at the bottom. Nothing is traced or copied; no
maker's name, logo or artwork. MIT, (c) 2026 GreasyCratez.
"""
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import face_geom as G  # noqa: E402
import gc_mark  # noqa: E402

K = 5                                                # texture pixels per face unit
FONT_MONT = os.path.join(HERE, "fonts", "Montserrat-VF.ttf")

WHITE = (232, 231, 224)                              # the enamel (the 3D box uses the same colour)
GREEN = (203, 221, 176)                              # the printed field
HENNA = (146, 168, 116)                              # the line art, one shade under the field
HENNA_TAN = (184, 172, 122)
MAROON = (112, 26, 32)
RED = (164, 34, 42)
TAN = (196, 182, 142)                                # the wordmark's shadow, the sitar behind it
INK = (44, 22, 20)                                   # the small lettering
CREAM = (240, 232, 208)
PEACOCK = [(176, 160, 58), (32, 150, 128), (30, 78, 176), (16, 22, 70)]


def value_noise(w, h, cell, rng):
    small = rng.random((h // cell + 3, w // cell + 3)).astype(np.float32)
    im = Image.fromarray((small * 255).astype(np.uint8), "L").resize((w + 2 * cell, h + 2 * cell), Image.BICUBIC)
    return np.asarray(im.crop((cell, cell, cell + w, cell + h)), np.float32) / 255.0


_FONTS = {}


def font(size, weight="Bold"):
    key = (int(round(size * K)), weight)
    if key not in _FONTS:
        f = ImageFont.truetype(FONT_MONT, key[0])
        f.set_variation_by_name(weight)
        _FONTS[key] = f
    return _FONTS[key]


def P(pts):
    return [(x * K, y * K) for x, y in pts]


class Canvas:
    def __init__(self, base):
        self.im = Image.fromarray(np.clip(base, 0, 255).astype(np.uint8), "RGB").convert("RGBA")
        self.d = ImageDraw.Draw(self.im, "RGBA")

    def refresh(self):
        self.d = ImageDraw.Draw(self.im, "RGBA")

    def text(self, xy, s, size, fill=INK, track=0.0, anchor="mm", weight="Bold"):
        """Tracked text centred (or left / right anchored) on xy, in face units."""
        f = font(size, weight)
        ws = [self.d.textlength(ch, font=f) for ch in s]
        total = sum(ws) + track * K * (len(s) - 1)
        x = xy[0] * K - (total / 2 if anchor[0] == "m" else (total if anchor[0] == "r" else 0))
        for ch, w_ in zip(s, ws):
            self.d.text((x, xy[1] * K), ch, font=f, fill=tuple(fill) + (255,), anchor="l" + anchor[1])
            x += w_ + track * K
        return total / K

    def vtext(self, xy, s, size, fill=INK, track=0.6, ccw=True):
        """Text turned a quarter turn (reading upwards when ccw), centred on xy."""
        f = font(size)
        ws = [self.d.textlength(ch, font=f) for ch in s]
        total = int(sum(ws) + track * K * (len(s) - 1)) + 8
        hh = int(size * K * 1.5)
        t = Image.new("RGBA", (total, hh), (0, 0, 0, 0))
        td = ImageDraw.Draw(t)
        x = 4.0
        for ch, w_ in zip(s, ws):
            td.text((x, hh / 2), ch, font=f, fill=tuple(fill) + (255,), anchor="lm")
            x += w_ + track * K
        t = t.rotate(90 if ccw else -90, expand=True)
        self.im.alpha_composite(t, (int(xy[0] * K - t.width / 2), int(xy[1] * K - t.height / 2)))
        self.refresh()

    def line(self, pts, w=1.0, fill=INK, alpha=255):
        self.d.line(P(pts), fill=tuple(fill) + (alpha,), width=max(1, int(round(w * K))), joint="curve")

    def disc(self, cx, cy, r, fill, alpha=255):
        self.d.ellipse([(cx - r) * K, (cy - r) * K, (cx + r) * K, (cy + r) * K], fill=tuple(fill) + (alpha,))

    def ring(self, cx, cy, r, w, fill, alpha=255):
        self.d.ellipse([(cx - r) * K, (cy - r) * K, (cx + r) * K, (cy + r) * K], outline=tuple(fill) + (alpha,),
                       width=max(1, int(round(w * K))))

    def rrect(self, box, r, fill=None, outline=None, w=1.0, alpha=255):
        self.d.rounded_rectangle([v * K for v in box], radius=r * K, fill=None if fill is None else tuple(fill) + (alpha,),
                                 outline=None if outline is None else tuple(outline) + (alpha,), width=max(1, int(round(w * K))))

    def poly(self, pts, fill, alpha=255):
        self.d.polygon(P(pts), fill=tuple(fill) + (alpha,))

    def paste_mask(self, mask, xy, fill, alpha=255):
        layer = Image.new("RGBA", mask.size, tuple(fill) + (255,))
        layer.putalpha(mask.point(lambda v: v * alpha // 255))
        self.im.alpha_composite(layer, (int(round(xy[0])), int(round(xy[1]))))
        self.refresh()


# ----------------------------------------------------------------------------------------------------------------
# The ground: white enamel, the green field, the maroon keyline with its tag
# ----------------------------------------------------------------------------------------------------------------
FIELD = (13, 13, G.FW - 13, G.FH - 13)
FIELD_R = 24


def tag_outline():
    """The tag round the white knob: a block with a pendant that ends in a point (a cusped arch upside down)."""
    l, t, r, b = G.TAG
    cx = (l + r) / 2.0
    pts = [(l, t), (r, t), (r, b)]
    for k in range(1, 13):                                   # right cusp, in to the point
        a = k / 12.0
        pts.append((r - (r - cx) * (a ** 2.3), b + (G.TAG_TIP - b) * a))
    for k in range(11, -1, -1):
        a = k / 12.0
        pts.append((l + (cx - l) * (a ** 2.3), b + (G.TAG_TIP - b) * a))
    return pts


def ground():
    w, h = G.FW * K, G.FH * K
    rng = np.random.default_rng(3)
    peel = (value_noise(w, h, 3, rng) - 0.5) * 0.020 + (value_noise(w, h, 40, rng) - 0.5) * 0.030
    v = np.linspace(0, 1, h, dtype=np.float32)[:, None]
    lum = 1.0 + peel - 0.03 * v
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).rounded_rectangle([c * K for c in FIELD], radius=FIELD_R * K, fill=255)
    f = (np.asarray(m.filter(ImageFilter.GaussianBlur(0.4 * K)), np.float32) / 255.0)[..., None]
    col = np.array(WHITE, np.float32)[None, None, :] * (1 - f) + np.array(GREEN, np.float32)[None, None, :] * f
    return col * lum[..., None], m


# ----------------------------------------------------------------------------------------------------------------
# Henna: paisleys, rosettes, vines (all ours)
# ----------------------------------------------------------------------------------------------------------------
def teardrop(cx, cy, s, rot, scale=1.0, shift=0.0, n=72, curl=1.0):
    """A paisley outline: a teardrop whose tip curls over. s = half length in face units."""
    pts = []
    cr, sr = math.cos(rot), math.sin(rot)
    for i in range(n + 1):
        t = math.tau * i / n
        x = math.cos(t)
        y = math.sin(t) * math.sin(t / 2.0) ** 1.5 * 0.92
        x, y = x * scale - shift, y * scale
        a = curl * max(0.0, x) ** 2
        x, y = x * math.cos(a) - y * math.sin(a) - 0.18 * a, x * math.sin(a) + y * math.cos(a)
        pts.append((cx + s * (x * cr - y * sr), cy + s * (x * sr + y * cr)))
    return pts


def paisley(c, cx, cy, s, rot, rng, ink):
    curl = 0.9 if rng.random() < 0.5 else -0.9
    outer = teardrop(cx, cy, s, rot, curl=curl)
    c.line(outer, w=0.75, fill=ink, alpha=235)
    c.line(teardrop(cx, cy, s, rot, 0.76, 0.14, curl=curl), w=0.55, fill=ink, alpha=220)
    c.line(teardrop(cx, cy, s, rot, 0.50, 0.30, curl=curl), w=0.55, fill=ink, alpha=220)
    cr, sr = math.cos(rot), math.sin(rot)
    fx, fy = cx - 0.42 * s * cr, cy - 0.42 * s * sr          # a small flower in the round end
    for k in range(6):
        a = rot + k * math.tau / 6
        c.disc(fx + 0.11 * s * math.cos(a), fy + 0.11 * s * math.sin(a), 0.052 * s, ink, 230)
    c.disc(fx, fy, 0.04 * s, ink, 230)
    for i in range(4, len(outer) - 6, 5):                    # scallops round the outside
        x0, y0 = outer[i]
        x1, y1 = outer[i + 1]
        nx, ny = (y1 - y0), -(x1 - x0)
        nl = math.hypot(nx, ny) or 1.0
        sign = 1.0 if (x0 - cx) * nx + (y0 - cy) * ny > 0 else -1.0
        c.disc(x0 + sign * nx / nl * 0.085 * s, y0 + sign * ny / nl * 0.085 * s, 0.036 * s, ink, 220)


def rosette(c, cx, cy, r, rng, ink):
    n = int(rng.integers(8, 13))
    ph = rng.random() * math.tau
    pts = []
    for i in range(241):
        a = math.tau * i / 240
        rr = r * (0.60 + 0.40 * abs(math.sin(n * (a + ph) / 2.0)) ** 0.75)
        pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    c.line(pts, w=0.65, fill=ink, alpha=230)
    c.ring(cx, cy, r * 0.56, 0.55, ink, 220)
    c.ring(cx, cy, r * 0.30, 0.55, ink, 220)
    for k in range(n):
        a = ph + (k + 0.5) * math.tau / n
        c.disc(cx + r * 0.43 * math.cos(a), cy + r * 0.43 * math.sin(a), r * 0.045, ink, 225)
    for k in range(2 * n):
        a = ph + k * math.pi / n
        c.disc(cx + r * 1.13 * math.cos(a), cy + r * 1.13 * math.sin(a), r * 0.032, ink, 200)
    c.disc(cx, cy, r * 0.10, ink, 225)


def vine(c, x, y, rng, ink):
    a = rng.random() * math.tau
    bend = (rng.random() - 0.5) * 0.14
    pts = [(x, y)]
    for i in range(int(rng.integers(26, 48))):
        a += bend
        x += 2.2 * math.cos(a)
        y += 2.2 * math.sin(a)
        pts.append((x, y))
        if i % 6 == 3:                                       # a leaf either side
            for sgn in (-1, 1):
                la = a + sgn * 1.0
                tip = (x + 6.0 * math.cos(la), y + 6.0 * math.sin(la))
                mid = (x + 3.4 * math.cos(la + sgn * 0.5), y + 3.4 * math.sin(la + sgn * 0.5))
                c.line([(x, y), mid, tip], w=0.5, fill=ink, alpha=215)
                c.line([(x, y), (x + 3.4 * math.cos(la - sgn * 0.4), y + 3.4 * math.sin(la - sgn * 0.4)), tip], w=0.5, fill=ink, alpha=215)
    c.line(pts, w=0.6, fill=ink, alpha=220)


def henna(field_mask):
    """The line art as its own layer, cut to the green field."""
    w, h = G.FW * K, G.FH * K
    lay = Canvas(np.zeros((h, w, 3), np.float32))
    lay.im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    lay.refresh()
    rng = np.random.default_rng(64)
    placed = []
    for _ in range(2400):
        s = float(rng.uniform(17, 44))
        x, y = float(rng.uniform(10, G.FW - 10)), float(rng.uniform(10, G.FH - 10))
        if any(math.hypot(x - px, y - py) < (s + ps) * 0.76 for px, py, ps in placed):
            continue
        placed.append((x, y, s))
        ink = HENNA if rng.random() < 0.72 else HENNA_TAN
        if rng.random() < 0.58:
            paisley(lay, x, y, s, float(rng.uniform(0, math.tau)), rng, ink)
        else:
            rosette(lay, x, y, s * 0.74, rng, ink)
    for _ in range(70):
        vine(lay, float(rng.uniform(10, G.FW - 10)), float(rng.uniform(10, G.FH - 10)), rng, HENNA)
    a = np.asarray(lay.im.getchannel("A"), np.float32) * (np.asarray(field_mask, np.float32) / 255.0)
    lay.im.putalpha(Image.fromarray(a.astype(np.uint8), "L"))
    return lay.im


# ----------------------------------------------------------------------------------------------------------------
# The script wordmark: our own letter paths, written with a broad-nib pen
# ----------------------------------------------------------------------------------------------------------------
# strokes in x-heights (x right, y up from the baseline); each letter: (advance, [stroke, ...], [ball terminals])
LETTERS = {
    "S": (1.16, [[(1.04, 1.40), (0.96, 1.64), (0.66, 1.76), (0.36, 1.64), (0.27, 1.34), (0.48, 1.02), (0.80, 0.70), (0.90, 0.38),
                  (0.72, 0.09), (0.38, 0.00), (0.10, 0.14), (0.02, 0.40), (0.16, 0.56), (0.34, 0.48)]], [(1.02, 1.36, 0.11)]),
    "i": (0.60, [[(-0.10, 0.40), (0.10, 0.74), (0.25, 1.00)], [(0.26, 1.00), (0.24, 0.58), (0.24, 0.24), (0.34, 0.03), (0.52, 0.09), (0.70, 0.40)]], []),
    "t": (0.66, [[(0.31, 1.62), (0.27, 1.00), (0.25, 0.30), (0.36, 0.03), (0.56, 0.09), (0.76, 0.40)], [(-0.04, 0.96), (0.30, 1.02), (0.68, 0.97)]], []),
    "a": (1.14, [[(0.83, 0.84), (0.64, 0.99), (0.38, 0.98), (0.14, 0.72), (0.10, 0.34), (0.28, 0.04), (0.52, 0.14), (0.72, 0.52), (0.83, 0.98)],
                 [(0.84, 1.00), (0.81, 0.56), (0.82, 0.22), (0.93, 0.03), (1.10, 0.09), (1.26, 0.40)]], []),
    "r": (0.86, [[(-0.10, 0.40), (0.10, 0.74), (0.25, 1.00)], [(0.26, 1.00), (0.25, 0.50), (0.24, 0.00)],
                 [(0.25, 0.56), (0.38, 0.86), (0.58, 1.00), (0.76, 0.95), (0.82, 0.82)]], [(0.80, 0.80, 0.095)]),
    "z": (1.00, [[(0.02, 0.84), (0.18, 1.00), (0.44, 0.93), (0.78, 1.00)], [(0.78, 1.00), (0.44, 0.52), (0.08, 0.02)],
                 [(0.08, 0.02), (0.32, 0.15), (0.58, 0.03), (0.84, -0.02), (1.06, 0.10), (1.22, 0.36)]], []),
}
NIB, NIB_ANGLE, HAIR, SLANT = 0.27, math.radians(38), 0.075, 0.24


def catmull(pts, per=22):
    out = []
    p = [pts[0]] + list(pts) + [pts[-1]]
    for i in range(1, len(p) - 2):
        p0, p1, p2, p3 = p[i - 1], p[i], p[i + 1], p[i + 2]
        for k in range(per):
            t = k / per
            t2, t3 = t * t, t * t * t
            out.append(tuple(0.5 * ((2 * p1[j]) + (-p0[j] + p2[j]) * t + (2 * p0[j] - 5 * p1[j] + 4 * p2[j] - p3[j]) * t2 +
                                    (-p0[j] + 3 * p1[j] - 3 * p2[j] + p3[j]) * t3) for j in (0, 1)))
    out.append(tuple(pts[-1]))
    return out


def script_mask(word, xh):
    """The word as an "L" mask. xh = x-height in pixels. Returns (mask, baseline y, x of the i's stem, x-height top y)."""
    pad = int(xh * 0.5)
    width = int(sum(LETTERS[ch][0] for ch in word) * xh + xh * 1.2) + 2 * pad
    height = int(xh * 2.4) + 2 * pad
    base = pad + int(xh * 1.95)
    m = Image.new("L", (width, height), 0)
    d = ImageDraw.Draw(m)
    nx, ny = math.cos(NIB_ANGLE) * NIB / 2, math.sin(NIB_ANGLE) * NIB / 2
    x0 = pad + xh * 0.1
    i_x = 0.0

    def px(q):
        return (x0 + (q[0] + SLANT * q[1]) * xh, base - q[1] * xh)

    for ch in word:
        adv, strokes, balls = LETTERS[ch]
        for st in strokes:
            c = catmull(st)
            for a, b in zip(c, c[1:]):
                q0, q1, q2, q3 = px((a[0] - nx, a[1] - ny)), px((a[0] + nx, a[1] + ny)), px((b[0] + nx, b[1] + ny)), px((b[0] - nx, b[1] - ny))
                d.polygon([q0, q1, q2, q3], fill=255)
                d.polygon([q0, q1, q3, q2], fill=255)                # the same quad when the stroke crosses the nib's line
                d.line([q0, q1], fill=255, width=max(2, int(HAIR * xh * 0.8)))
            hr = HAIR * xh / 2
            for q in c:
                x, y = px(q)
                d.ellipse([x - hr, y - hr, x + hr, y + hr], fill=255)
        for bx, by, br in balls:
            x, y = px((bx, by))
            d.ellipse([x - br * xh, y - br * xh, x + br * xh, y + br * xh], fill=255)
        if ch == "i":
            i_x = px((0.27, 1.42))[0]
        x0 += adv * xh
    m = m.filter(ImageFilter.GaussianBlur(xh * 0.022)).point(lambda v: max(0, min(255, int((v - 104) * 5.5))))
    return m, base, i_x, base - xh


def peacock_eye(c, cx, cy, r):
    """A peacock feather's eye: gold, teal, blue, navy, off-centre like the real one."""
    for k, (col, f, dy) in enumerate(zip(PEACOCK, (1.0, 0.78, 0.54, 0.30), (0.0, 0.06, 0.14, 0.20))):
        c.d.ellipse([(cx - r * f * 0.82) * K, (cy - r * f + r * dy) * K, (cx + r * f * 0.82) * K, (cy + r * f + r * dy) * K],
                    fill=tuple(col) + (255,))


def sitar(c):
    """Behind the word, in the shadow's tan: a sitar lying across the face, a record for its gourd."""
    gx, gy, gr = 112.0, 398.0, 40.0
    hx, hy = 418.0, 244.0
    dx, dy = hx - gx, hy - gy
    ln = math.hypot(dx, dy)
    ux, uy = dx / ln, dy / ln
    px_, py_ = -uy, ux
    c.line([(gx, gy), (hx, hy)], w=12.0, fill=TAN)                              # the neck
    c.disc(hx, hy, 6.0, TAN)
    for t, r in ((0.80, 15.0),):                                                # the upper gourd, under the neck
        c.disc(gx + ux * ln * t + px_ * 15.0, gy + uy * ln * t + py_ * 15.0, r, TAN)
    for k in range(5):                                                          # pegs
        t = ln - 6 - k * 11.0
        sgn = 1 if k % 2 else -1
        bx, by = gx + ux * t, gy + uy * t
        c.line([(bx, by), (bx + sgn * px_ * 15.0, by + sgn * py_ * 15.0)], w=2.6, fill=TAN)
        c.disc(bx + sgn * px_ * 16.0, by + sgn * py_ * 16.0, 3.4, TAN)
    c.disc(gx, gy, gr, TAN)                                                     # the gourd: a record
    for r in np.arange(gr * 0.44, gr * 0.95, 2.4):
        c.ring(gx, gy, float(r), 0.5, GREEN, 150)
    c.ring(gx, gy, gr * 0.36, 0.9, GREEN, 230)
    c.disc(gx, gy, 2.2, GREEN)
    for k in range(20):                                                         # frets
        t = gr + 12 + k * (ln - gr - 70) / 19.0
        bx, by = gx + ux * t, gy + uy * t
        c.line([(bx - px_ * 6.0, by - py_ * 6.0), (bx + px_ * 6.0, by + py_ * 6.0)], w=0.8, fill=GREEN, alpha=235)
    for off in (-3.0, -1.0, 1.0, 3.0):                                          # strings
        c.line([(gx + px_ * off, gy + py_ * off), (hx + px_ * off, hy + py_ * off)], w=0.4, fill=GREEN, alpha=210)


def wordmark(c):
    xh = int(G.WORD_XH * K)
    m, base, i_x, xtop = script_mask("Sitarz", xh)
    wx, wy = int(G.WORD_X * K), int(G.WORD_BASE * K - base)
    c.paste_mask(m, (wx + int(5.0 * K), wy + int(4.6 * K)), TAN)                 # the shadow, down and to the right
    yy = np.mgrid[0:m.height, 0:m.width][0].astype(np.float32)
    t = np.clip((yy - (base - xh * 1.7)) / (xh * 1.9), 0, 1)[..., None]
    rgb = np.array(RED, np.float32)[None, None, :] * (1 - t) + np.array(MAROON, np.float32)[None, None, :] * t
    lay = Image.fromarray(np.concatenate([rgb, np.asarray(m, np.float32)[..., None]], -1).astype(np.uint8), "RGBA")
    c.im.alpha_composite(lay, (wx, wy))
    c.refresh()
    ex, ey = (wx + i_x) / K, (wy + xtop) / K - 0.40 * G.WORD_XH
    c.disc(ex + 1.2, ey + 1.4, 9.4, TAN)
    peacock_eye(c, ex, ey, 9.0)


# ----------------------------------------------------------------------------------------------------------------
# Parts of the print
# ----------------------------------------------------------------------------------------------------------------
def flourish(c, x, y, side, ink=INK):
    """The curl either side of a heading: a spiral that runs out into a wave."""
    cx = x + side * 11.0
    pts = []
    for i in range(48):
        t = i / 47.0
        a = math.pi * 0.5 + t * math.tau * 1.25
        r = 1.0 + 4.6 * t
        pts.append((cx + side * r * math.cos(a), y + 0.5 - r * math.sin(a)))
    ex, ey = pts[-1]
    for i in range(1, 22):
        t = i / 21.0
        pts.append((ex + side * 21.0 * t, ey - 5.0 * math.sin(t * math.pi) * (1 - 0.5 * t) + 3.6 * t))
    c.line(pts, w=1.2, fill=ink)
    c.disc(pts[-1][0], pts[-1][1], 1.3, ink)


def headings(c):
    for title, cx in (("LEVELS", G.KNOBS["Lead"][0]), ("TIMBRE", (G.KNOBS["Lead Timbre"][0] + G.KNOBS["Sym Timbre"][0]) / 2.0)):
        w = c.text((cx, 40), title, 12.5, INK, track=1.8)
        for side in (-1, 1):
            flourish(c, cx + side * (w / 2 + 1), 40, side)


KNOB_NAMES = {"Dry": "DRY", "Lead": "LEAD", "Sympathetic": "SYMPATHETIC", "Lead Timbre": "LEAD", "Sym Timbre": "SYMPATHETIC"}


def knob_labels(c):
    for name, (u, v) in G.KNOBS.items():
        c.text((u, v + G.KNOB_R + 19), KNOB_NAMES[name], 10.5, INK, track=1.0)


def tag(c):
    pts = tag_outline()
    l, t, r, b = G.TAG
    c.poly(pts, GREEN)
    c.rrect([l, t, r, b], 0, fill=MAROON)
    c.line(pts + [pts[0]], w=2.6, fill=MAROON)
    c.line([(l + 5, t + 30), (r - 5, t + 30)], w=0.7, fill=CREAM, alpha=170)
    cx = (l + r) / 2.0
    peacock_eye(c, cx, t + 15, 9.5)
    c.ring(cx, t + 16.5, 12.0, 0.6, CREAM, 200)
    c.text((cx, b + 14), "PRESET", 10.0, MAROON, track=1.0)
    for k in (-1, 0, 1):
        c.disc(cx + k * 8, b + 28 - abs(k) * 2.5, 1.6, MAROON)


def display(c):
    polys = G.seg_polys()
    for name, (u0, v0, u1, v1) in G.DIGITS.items():
        c.rrect([u0 - 1.5, v0 - 1.5, u1 + 1.5, v1 + 1.5], 2.5, fill=(58, 60, 56))
        c.rrect([u0, v0, u1, v1], 2.0, fill=(26, 5, 6))
        for key, pts in polys.items():
            c.poly([(u0 + x * (u1 - u0), v0 + y * (v1 - v0)) for x, y in pts], (58, 12, 13))
    (ku0, _, ku1, kv1), (du0, _, du1, _) = G.DIGITS["Key"], G.DIGITS["Decay"]
    c.text(((ku0 + ku1) / 2.0, kv1 + 11), "KEY", 9.5, INK, track=1.0)
    c.text(((du0 + du1) / 2.0, kv1 + 11), "DECAY", 9.5, INK, track=1.0)
    c.text((du1 + 9, G.DIGITS["Decay"][1] + 35), "SCALE", 9.5, INK, track=1.0, anchor="lm")
    c.poly([(du1 + 22, 265), (du1 + 28, 265), (du1 + 25, 271)], INK)


def ladder(c):
    l, t, r = G.LADDER
    n = len(G.SCALES)
    btm = t + n * G.LADDER_PITCH
    c.rrect([l, t, r, btm], 4.0, fill=GREEN)
    for i in range(n):
        if i % 2 == 1:
            c.rrect([l + 0.5, t + i * G.LADDER_PITCH, r - 0.5, t + (i + 1) * G.LADDER_PITCH], 0, fill=TAN, alpha=120)
    for i in range(1, n):
        c.line([(l, t + i * G.LADDER_PITCH), (r, t + i * G.LADDER_PITCH)], w=0.6, fill=INK)
    c.rrect([l, t, r, btm], 4.0, outline=INK, w=1.1)
    for i, word in enumerate(G.SCALES):
        v = G.ladder_v(i)
        c.disc(G.LADDER_LAMP_U, v, G.LADDER_LAMP_R + 1.1, (70, 44, 20))
        c.disc(G.LADDER_LAMP_U, v, G.LADDER_LAMP_R, (176, 108, 34))
        c.disc(G.LADDER_LAMP_U - 1.2, v - 1.3, 1.5, (226, 168, 92))
        c.text((G.LADDER_LAMP_U + 12, v), word, 10.0, INK, track=0.9, anchor="lm")


def footswitch_marks(c):
    (du, dv), (eu, ev) = G.FS["Drone"], G.FS["Engage"]
    c.text((du, dv + 53), "DRONE", 11.0, INK, track=1.0)
    c.text((du, dv + 65), "FREEZE THE STRINGS", 7.2, INK, track=0.7)
    c.text((eu, ev + 55), "BYPASS", 11.0, INK, track=1.0)
    lu, lv = G.LEDS["Drone"]
    c.text((lu - G.LED_R - 9, lv), "DRONE", 10.5, INK, track=1.0, anchor="rm")
    lu, lv = G.LEDS["Engage"]
    c.text((lu + G.LED_R + 9, lv), "STATUS", 10.5, INK, track=1.0, anchor="lm")


def side_labels(c):
    c.vtext((24, G.JACKS_L[0]), "SYM OUT", 8.6)
    c.vtext((24, G.JACKS_L[1]), "MAIN OUT", 8.6)
    c.vtext((G.FW - 24, G.JACKS_R[0]), "PITCH", 8.6)
    c.vtext((G.FW - 24, G.JACKS_R[1]), "DRONE", 8.6)
    c.vtext((G.FW - 24, G.JACKS_R[2]), "INST.", 8.6)
    c.vtext((G.FW - 35, (G.JACKS_R[0] + G.JACKS_R[1]) / 2.0), "EXP", 8.6)
    y0, y1 = G.JACKS_R[0] - 16, G.JACKS_R[1] + 16
    c.line([(G.FW - 29, y0), (G.FW - 31, y0 + 3), (G.FW - 31, y1 - 3), (G.FW - 29, y1)], w=0.7, fill=INK)


def mark(c):
    mw = 150
    m = gc_mark.mask(int(mw * K))
    c.paste_mask(m, ((G.MARK_C[0] - mw / 2) * K, G.MARK_C[1] * K - m.height / 2), MAROON)


def clear_patch(c, field, box, blur=5.0, strength=0.86):
    """Fade the henna under small lettering so it reads at a glance (a soft patch of bare field)."""
    m = Image.new("L", c.im.size, 0)
    ImageDraw.Draw(m).rounded_rectangle([v * K for v in box], radius=6 * K, fill=int(255 * strength))
    m = m.filter(ImageFilter.GaussianBlur(blur * K))
    c.im.paste(field, (0, 0), m)
    c.refresh()


def paint():
    base, field_mask = ground()
    c = Canvas(base)
    bare = c.im.copy()
    c.im.alpha_composite(henna(field_mask))
    c.refresh()
    # bare patches under the lettering that is read while playing
    for name, (u, v) in G.KNOBS.items():
        clear_patch(c, bare, [u - 42, v + G.KNOB_R + 11, u + 42, v + G.KNOB_R + 27])
    clear_patch(c, bare, [110, 31, 246, 49])
    clear_patch(c, bare, [396, 31, 532, 49])
    clear_patch(c, bare, [434, 296, 556, 310], blur=3.0)
    clear_patch(c, bare, [70, 528, 186, 558])
    clear_patch(c, bare, [528, 530, 622, 548])
    clear_patch(c, bare, [196, 461, 240, 479], blur=3.0)
    clear_patch(c, bare, [462, 461, 512, 479], blur=3.0)
    clear_patch(c, bare, [270, 506, 432, 544], blur=6.0, strength=0.7)
    clear_patch(c, bare, [16, 190, 32, 400], blur=3.0)
    clear_patch(c, bare, [G.FW - 42, 196, G.FW - 16, 420], blur=3.0)
    sitar(c)
    wordmark(c)
    c.rrect(list(FIELD), FIELD_R, outline=MAROON, w=2.6)
    tag(c)
    headings(c)
    knob_labels(c)
    display(c)
    ladder(c)
    footswitch_marks(c)
    side_labels(c)
    mark(c)
    for name, (lu, lv) in G.LEDS.items():
        c.ring(lu, lv, G.LED_R + 3.4, 0.8, INK, 200)
    return c.im.convert("RGB")


if __name__ == "__main__":
    out_dir = os.path.join(HERE, "chassis")
    os.makedirs(out_dir, exist_ok=True)
    im = paint()
    im.save(os.path.join(out_dir, "face.png"), optimize=True)
    print("face_paint: %dx%d -> %s" % (im.width, im.height, os.path.join(out_dir, "face.png")))
