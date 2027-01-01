#!/usr/bin/env python3
"""Sitarz skin: writes Plugin Skins (TUI.json, Q-Links.json, every PNG) from code, plus screen previews.

0.2.0: the pedal as a 3D object (handbook references/pedal-3d-process.md, the route of Junkz, Howlz and Chirpz 0.2.0).
tools/chassis/pedal.png is a path-traced colour plate of our own model (tools/render_pedal.py, Blender; the print is
tools/face_paint.py), laid out like the sitar pedal Sitarz is modelled on: a landscape white-enamel box, a pale green
field of henna line art inside a maroon keyline, five black knurled knobs (LEVELS: Dry, Lead, Sympathetic; TIMBRE: Lead,
Sympathetic), a white PRESET knob in a maroon tag, a two-digit red display, a ladder of scale lamps, the script wordmark,
two hex-nut footswitches (DRONE, BYPASS) with a lamp each, the Greasy.wtf mark. The plate and its anchors.json are
checked in, so this script needs only Pillow and numpy. Live on the pedal: the six knob pointers (film strips drawn in
the plate's perspective from the anchors), the display (left digit KEY, with its point lit for a sharp; right digit
DECAY), the scale ladder, both lamps and both footswitches.

The CONTROL DECK on the right holds the Q-Link columns. PEDAL (fnKey 0, first press): A Dry / Lead Timbre / Scale,
B Lead / Key / Preset, C Sympathetic / Sym Timbre / Decay, D Drone / Engage. MORE (fnKey 0, second press):
E Modulation / Q / Width / Level, F Bend Range / Pitch Exp / Pitch Exp On / Mix, G Drone Exp / Drone Exp On / Sym Out
(+ SAVE, a button, no Q-Link). Both show the same pedal. BENT (fnKey 1): tools/bent_board.py + tools/bent_spec.py,
untouched. Q-Links.json is byte-identical to 0.1.0.

0.2.1: both pedal pages lie on the butcher-block desk (tools/chassis/desk.png, tools/desk_wood.py) with wood showing
round the deck; the pedal is at 95 %. BENT is untouched.

No maker name, logo, product name or copied artwork anywhere.

Usage:  make_skin.py <build/params.json> <out skins dir> [--preview <dir>] [--marker-font <path, mock-ups only>]
"""

import argparse
import json
import math
import os
import shutil
import sys
import tempfile

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.environ.get("MPC_SDK") or os.path.join(HERE, "..", "..", ".."), "tools"))
from gen_ui import (Obj, obj, dump_json, entry, component_definition, action, knob_filmstrip_data,  # noqa: E402
                    button_data, knob_overlay_data, menu_overlay_data, overlay_component)
import face_geom as G  # noqa: E402
import bent_board  # noqa: E402  the BENT page, shared look across the GreasyCratez family
import bent_spec   # noqa: E402  (registers Sitarz's saffron mask and sitar mascot)

FONT_SEMI = os.path.join(HERE, "fonts", "BarlowSemiCondensed-SemiBold.ttf")
FONT_MED = os.path.join(HERE, "fonts", "BarlowSemiCondensed-Medium.ttf")
FONT_MONT = os.path.join(HERE, "fonts", "Montserrat-VF.ttf")
FONT_ARCHIVO = os.path.join(HERE, "fonts", "ArchivoBlack-Regular.ttf")


def _font_shim():
    """bent_board.py draws its board text in Windows' Bahnschrift and Consolas (the family is built on Windows). Away
    from Windows those files are missing, so point the board at stand-ins from tools/fonts and the system: the BENT page
    then renders anywhere, and on Windows nothing changes."""
    if os.path.isfile(os.path.join(bent_board.SYS_FONTS, "bahnschrift.ttf")):
        return
    mono = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"
    monob = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"
    sub = {"bahnschrift.ttf": FONT_SEMI, "consola.ttf": mono if os.path.isfile(mono) else FONT_MED,
           "consolab.ttf": monob if os.path.isfile(monob) else FONT_SEMI}
    d = tempfile.mkdtemp(prefix="sitarz_fonts_")
    for name, src in sub.items():
        shutil.copyfile(src, os.path.join(d, name))
    bent_board.SYS_FONTS = d


_font_shim()


# ------------------------------------------------------------------------------------------------------------------
# Parameters: a mirror of src/sitar_params.h (checked against build/params.json)
# ------------------------------------------------------------------------------------------------------------------
PARAMS = ["Level", "Dry", "Lead", "Sympathetic", "Lead Timbre", "Sym Timbre", "Key", "Scale", "Decay", "Modulation", "Q",
          "Bend Range", "Drone", "Engage", "Preset", "Save", "Pitch Exp", "Pitch Exp On", "Drone Exp", "Drone Exp On",
          "Sym Out", "Mix", "Width", "Bridge", "Detune", "Runaway", "Clock", "Tracker", "Swell", "Taraf", "Bend"]
P = {n: i for i, n in enumerate(PARAMS)}
# Parameters with a list of choices (filled from build/params.json in main()). host_sim guesses "choice" for any knob
# whose text takes few values, so only these are taken as menus.
MENU_PARAMS = ["Key", "Scale", "Decay", "Modulation", "Bend Range", "Preset", "Taraf"]
CHOICES = {}
BOOLS = ["Drone", "Engage", "Save", "Pitch Exp On", "Drone Exp On", "Sym Out", "Bend"]


def H(name):
    return "Parameter %d" % P[name]


def font(path, size):
    return ImageFont.truetype(path, size)


def mont(size, weight="Medium"):
    f = ImageFont.truetype(FONT_MONT, size)
    f.set_variation_by_name(weight)
    return f


def rgba(rgb, a=255):
    return tuple(rgb) + (a,)


def argb(rgb, a=255):
    return "%02x%02x%02x%02x" % (a, rgb[0], rgb[1], rgb[2])


def mix(c1, c2, t):
    return tuple(int(round(c1[i] + (c2[i] - c1[i]) * t)) for i in range(3))


def tracked(d, xy, text, fnt, fill, track=1.5, anchor="mm"):
    """Text with letter spacing. anchor 'mm' = centred on xy."""
    widths = [d.textlength(ch, font=fnt) for ch in text]
    total = sum(widths) + track * (len(text) - 1)
    x = xy[0] - total / 2 if anchor[0] == "m" else (xy[0] - total if anchor[0] == "r" else xy[0])
    asc, desc = fnt.getmetrics()
    y = xy[1] - (asc + desc) / 2 + desc * 0.35 if anchor[1] == "m" else xy[1]
    for ch, w_ in zip(text, widths):
        d.text((x, y), ch, font=fnt, fill=fill)
        x += w_ + track
    return total


def downsample(im, w, h):
    return im.resize((w, h), Image.LANCZOS)


def linear(w, h, c1, c2, angle_deg=90):
    """Linear gradient; angle 90 = top to bottom, 0 = left to right."""
    a = math.radians(angle_deg)
    dx, dy = math.cos(a), math.sin(a)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    p = xx * dx + yy * dy
    t = (p - p.min()) / max(1e-6, p.max() - p.min())
    c1, c2 = np.array(c1, np.float32), np.array(c2, np.float32)
    arr = c1[None, None, :] + (c2 - c1)[None, None, :] * t[..., None]
    return Image.fromarray(np.clip(arr + 0.5, 0, 255).astype(np.uint8), "RGB")


def glaze(im, shape, box_or_pts, fill, width=0):
    """Composite a translucent ellipse / line / polygon over an RGBA image; returns the new image."""
    ov = Image.new("RGBA", im.size, (0, 0, 0, 0))
    od = ImageDraw.Draw(ov)
    if shape == "ellipse":
        od.ellipse(box_or_pts, fill=fill)
    elif shape == "line":
        od.line(box_or_pts, fill=fill, width=width)
    else:
        od.polygon(box_or_pts, fill=fill)
    return Image.alpha_composite(im, ov)


def hex_points(cx, cy, r, rot=0.0):
    return [(cx + r * math.cos(math.radians(60 * k + rot)), cy + r * math.sin(math.radians(60 * k + rot))) for k in range(6)]


def metal(big, cx, cy, r, base=168, amp=70, lobes=2, rot=-35.0, spin=True, seed=1, tint=(1.0, 1.0, 1.02)):
    """Polished or spun metal disc (RGBA, big x big): brightness swings round the angle (the room reflected in it),
    a lit top-left, fine concentric spin lines."""
    yy, xx = np.mgrid[0:big, 0:big].astype(np.float32)
    dx, dy = xx - cx, yy - cy
    rr = np.sqrt(dx * dx + dy * dy)
    ang = np.arctan2(dy, dx)
    b = base + amp * np.cos(lobes * (ang - math.radians(rot)))
    b += 22 * np.cos(ang - math.radians(-135))                         # top-left light
    if spin:
        rng = np.random.default_rng(seed)
        rings = rng.normal(0, 1, 4096).astype(np.float32)
        idx = np.clip((rr / max(r, 1) * 4000).astype(np.int32), 0, 4095)
        b += 7 * rings[idx]
    b = np.clip(b, 0, 255)
    rgb = np.stack([b * tint[0], b * tint[1], b * tint[2]], -1)
    a = np.clip((r - rr) * 1.5, 0, 1) * 255
    arr = np.concatenate([np.clip(rgb, 0, 255), a[..., None]], -1).astype(np.uint8)
    return Image.fromarray(arr, "RGBA")


def knob_strip(size, base, lit, frames=127, sweep=300.0, pointer=(252, 252, 250)):
    """The pedal's anodised-aluminium knob from above, lit from the top left: a knurled skirt (a fine diamond knurl with
    bright ticks on the lit side), a bevel, a smooth spun top with a concentric sheen and a white line pointer from the
    centre across the rim (the pointer's colour is a parameter: dark on the cream knobs, cream on the dark ones). Height map style: every pixel gets a shade from the light, then a colour from the shade."""
    big = size * SS
    c = big / 2
    R = big * 0.455
    yy, xx = np.mgrid[0:big, 0:big].astype(np.float32)
    dx, dy = xx - c, yy - c
    rr = np.sqrt(dx * dx + dy * dy)
    ang = np.arctan2(dy, dx)
    rn = rr / R
    L = np.cos(ang - math.radians(-135))                       # +1 towards the light (top left)
    # skirt
    n_k = 54
    pat = 0.5 * (np.cos(n_k * ang + 24 * rn) + np.cos(n_k * ang - 24 * rn))
    lit_w = np.clip(L * 0.5 + 0.55, 0, 1.2)
    s_sk = 0.78 + 0.26 * L + 0.17 * pat * (0.55 + 0.45 * lit_w)
    s_sk += 0.34 * np.clip(pat - 0.50, 0, 1) * lit_w                       # bright ticks catch the light
    s_sk -= 0.30 * np.clip((rn - 0.93) / 0.07, 0, 1) * (1.15 - 0.6 * lit_w)    # rolled-off outer edge
    # top face
    t = np.clip(rn / 0.80, 0, 1)
    rng = np.random.default_rng(7)
    rings = rng.normal(0, 1, 2048).astype(np.float32)
    ridx = np.clip((rn * 2000).astype(np.int32), 0, 2047)
    s_top = 1.0 + 0.20 * L * t + 0.11 * np.cos(2 * (ang + math.radians(38))) * t ** 2 + 0.018 * rings[ridx]
    s_top += 0.018 * np.cos(rn * 60)
    bevel = np.clip((rn - 0.725) / 0.075, 0, 1)                           # the chamfer between top and skirt
    s_top += bevel * (0.46 * L - 0.04)
    shade = np.where(rn > 0.80, s_sk, s_top)
    shade = np.where(np.abs(rn - 0.80) < 0.012, 0.50, shade)               # the gap line between top and skirt
    base_a = np.array(base, np.float32)
    lit_a = np.array(lit, np.float32)
    dark_a = base_a * 0.18
    sh = shade[..., None]
    col = np.where(sh < 1.0, dark_a + (base_a - dark_a) * np.clip((sh - 0.2) / 0.8, 0, 1),
                   base_a + (lit_a - base_a) * np.clip((sh - 1.0) / 0.45, 0, 1))
    col += np.clip(sh - 1.45, 0, 1) * 160                                  # specular
    a = np.clip((R - rr) * 1.4, 0, 1) * 255
    body = Image.fromarray(np.concatenate([np.clip(col, 0, 255), a[..., None]], -1).astype(np.uint8), "RGBA")
    shadow = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).ellipse([c - R + big * 0.025, c - R + big * 0.06, c + R + big * 0.045, c + R + big * 0.085],
                                   fill=(30, 24, 16, 120))
    shadow = shadow.filter(ImageFilter.GaussianBlur(big * 0.03))
    ground = Image.alpha_composite(shadow, body)
    d0 = ImageDraw.Draw(ground)
    d0.ellipse([c - R, c - R, c + R, c + R], outline=tuple(int(v * 0.35) for v in base) + (200,), width=max(1, int(SS * 0.8)))
    strip = Image.new("RGBA", (size, size * frames), (0, 0, 0, 0))
    for fi in range(frames):
        v = fi / (frames - 1)
        an = math.radians(-90 - sweep / 2 + sweep * v)
        im = ground.copy()
        ux, uy = math.cos(an), math.sin(an)
        px, py = -uy, ux
        half = big * 0.036

        def quad(r0, r1, hw, ox=0.0, oy=0.0):
            return [(c + ux * r0 + px * hw + ox, c + uy * r0 + py * hw + oy), (c + ux * r1 + px * hw + ox, c + uy * r1 + py * hw + oy),
                    (c + ux * r1 - px * hw + ox, c + uy * r1 - py * hw + oy), (c + ux * r0 - px * hw + ox, c + uy * r0 - py * hw + oy)]
        dd = ImageDraw.Draw(im)
        dd.polygon(quad(R * 0.02, R * 0.90, half + SS * 0.9, SS * 0.7, SS * 0.9), fill=tuple(int(v * 0.30) for v in base) + (150,))   # slot shade
        dd.polygon(quad(R * 0.02, R * 0.90, half), fill=tuple(pointer) + (255,))                                                    # the white pointer
        dd.line([(c + ux * R * 0.04 + px * half * 0.55, c + uy * R * 0.04 + py * half * 0.55),
                 (c + ux * R * 0.88 + px * half * 0.55, c + uy * R * 0.88 + py * half * 0.55)], fill=tuple(min(255, v + 30) for v in pointer) + (255,), width=max(1, SS // 2))
        strip.paste(downsample(im, size, size), (0, fi * size))
    return strip


def stomp(size, pressed=False):
    """A round chrome footswitch from above, as on the pedal: a washer, a knurled collar, a dark gap, a polished bezel and a
    brushed, slightly domed cap. (The real pedal's collar is a hex nut; the brief asks for round.)"""
    big = size * SS
    c = big / 2
    im = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    sh = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse([c - big * 0.47 + SS * 2, c - big * 0.47 + SS * 5, c + big * 0.47 + SS * 2, c + big * 0.47 + SS * 5],
                               fill=(40, 32, 20, 130))
    im = Image.alpha_composite(im, sh.filter(ImageFilter.GaussianBlur(big * 0.03)))
    im = Image.alpha_composite(im, metal(big, c, c, big * 0.485, base=160, amp=54, lobes=2, rot=-40, spin=False))   # washer
    d = ImageDraw.Draw(im)
    d.ellipse([c - big * 0.485, c - big * 0.485, c + big * 0.485, c + big * 0.485], outline=(96, 94, 92, 255), width=SS)
    im = Image.alpha_composite(im, metal(big, c, c, big * 0.43, base=196, amp=60, lobes=3, rot=-30, spin=False))     # collar
    d = ImageDraw.Draw(im)
    for k in range(72):                                                                                              # its knurl
        a = 2 * math.pi * k / 72
        lit = math.cos(a + math.radians(135))
        col = (255, 255, 255, int(40 + 90 * max(0.0, lit))) if k % 2 == 0 else (60, 60, 64, int(60 + 60 * max(0.0, -lit)))
        d.line([(c + math.cos(a) * big * 0.395, c + math.sin(a) * big * 0.395), (c + math.cos(a) * big * 0.428, c + math.sin(a) * big * 0.428)],
               fill=col, width=max(1, int(SS * 0.7)))
    d.ellipse([c - big * 0.43, c - big * 0.43, c + big * 0.43, c + big * 0.43], outline=(90, 90, 94, 255), width=SS)
    d.ellipse([c - big * 0.375, c - big * 0.375, c + big * 0.375, c + big * 0.375], fill=(44, 44, 48, 255))          # the gap
    im = Image.alpha_composite(im, metal(big, c, c, big * 0.355, base=158, amp=74, lobes=2, rot=140, spin=False))
    d = ImageDraw.Draw(im)
    d.ellipse([c - big * 0.355, c - big * 0.355, c + big * 0.355, c + big * 0.355], outline=(84, 84, 90, 255), width=SS)
    dy = SS * 2 if pressed else 0
    capr = big * (0.285 if not pressed else 0.27)
    d.ellipse([c - capr - SS * 2, c - capr - SS * 2 + dy, c + capr + SS * 2, c + capr + SS * 2 + dy], fill=(80, 80, 86, 255))
    im = Image.alpha_composite(im, metal(big, c, c + dy, capr, base=216, amp=30, lobes=2, rot=-40, spin=True, seed=3))
    sheen = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ImageDraw.Draw(sheen).ellipse([c - capr * 0.62, c - capr * 0.70 + dy, c + capr * 0.05, c - capr * 0.10 + dy], fill=(255, 255, 255, 70))
    im = Image.alpha_composite(im, sheen.filter(ImageFilter.GaussianBlur(capr * 0.12)))
    return downsample(im, size, size)


def toggle_disc(big, c, pos, cy=None, vertical=False):
    """Mini toggle from above: knurled ring nut, hex nut, bushing, chrome bat (pos -1 / 0 / 1; vertical: +1 = up)."""
    cy = c if cy is None else cy
    im = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    sh = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse([c - big * 0.44 + SS * 2, cy - big * 0.44 + SS * 4, c + big * 0.44 + SS * 2, cy + big * 0.44 + SS * 4],
                               fill=(30, 24, 16, 110))
    im = Image.alpha_composite(im, sh.filter(ImageFilter.GaussianBlur(SS * 3)))
    ring_r = big * 0.44
    im = Image.alpha_composite(im, metal(big, c, cy, ring_r, base=150, amp=45, lobes=1, rot=-135, spin=False))
    d = ImageDraw.Draw(im)
    for k in range(64):                                   # the knurl
        a = 2 * math.pi * k / 64
        lit = math.cos(a + math.radians(135))
        col = (255, 255, 255, int(50 + 70 * max(0.0, lit))) if k % 2 == 0 else (30, 30, 34, int(80 + 60 * max(0.0, -lit)))
        d.line([(c + math.cos(a) * ring_r * 0.78, cy + math.sin(a) * ring_r * 0.78),
                (c + math.cos(a) * ring_r * 0.99, cy + math.sin(a) * ring_r * 0.99)], fill=col, width=max(1, int(SS * 0.9)))
    d.ellipse([c - ring_r, cy - ring_r, c + ring_r, cy + ring_r], outline=(40, 40, 44, 220), width=SS)
    hx = hex_points(c, cy, big * 0.34, 0)
    m = Image.new("L", (big, big), 0)
    ImageDraw.Draw(m).polygon(hx, fill=255)
    nut = metal(big, c, cy, big * 0.34, base=180, amp=55, lobes=1, rot=-135, spin=False)
    nut.putalpha(ImageChops.multiply(nut.getchannel("A"), m))
    im = Image.alpha_composite(im, nut)
    d = ImageDraw.Draw(im)
    d.polygon(hx, outline=(70, 70, 76, 255))
    im = Image.alpha_composite(im, metal(big, c, cy, big * 0.20, base=170, amp=60, lobes=1, rot=-135, spin=False))
    d = ImageDraw.Draw(im)
    d.ellipse([c - big * 0.12, cy - big * 0.12, c + big * 0.12, cy + big * 0.12], fill=(34, 32, 36, 255))
    tip = (c, cy - pos * big * 0.27) if vertical else (c + pos * big * 0.27, cy)
    if pos:
        for k in range(16, 0, -1):
            t = k / 16
            w_ = big * (0.06 + 0.035 * (1 - t))
            px_ = c + (tip[0] - c) * t
            py_ = cy + (tip[1] - cy) * t
            col = mix((252, 252, 252), (120, 120, 128), 0.2 + 0.55 * (1 - t))
            d.ellipse([px_ - w_, py_ - w_, px_ + w_, py_ + w_], fill=rgba(col))
    ball = metal(big, tip[0], tip[1], big * (0.095 if pos else 0.125), base=200, amp=50, lobes=1, rot=-135, spin=False)
    im = Image.alpha_composite(im, ball)
    return glaze(im, "ellipse", [tip[0] - big * 0.05, tip[1] - big * 0.065, tip[0] + big * 0.0, tip[1] - big * 0.02], (255, 255, 255, 210))


def frame(img, k, frames):
    hh = img.height // frames
    return img.crop((0, k * hh, img.width, (k + 1) * hh))




FONT_NAME = "Titillium Web"


def label(kind, colour, height, just="horizontallyCentred verticallyCentred", style="SemiBold", text=None, handle="Data"):
    pairs = [("version", 1),
             ("textStyle", obj(("version", 1),
                               ("font", obj(("version", 1), ("name", FONT_NAME), ("style", style), ("height", float(height)))),
                               ("colour", colour), ("justification", just), ("case", "Original"))),
             ("type", kind), ("handleName", handle)]
    if text is not None:
        pairs.append(("text", text))
    return Obj(pairs)


def focus_child(w, h, accent=(255, 255, 255)):
    return entry("focus", "Focus", obj(("version", 1), ("backgroundColour", "18ffffff"), ("outlineColour", argb(accent)),
                                       ("backgroundInset", 2.0), ("outlineThickness", 1.0)),
                 "0 0 %d %d" % (w, h), "No", "Show", "WhenFocussed")


def acts(overlay, qlink=True, double_click=True):
    a = []
    if qlink:
        a.append(action("Mouse Down", "Q-Link", "Data", ""))
    if double_click:
        a.append(action("Double Click", "Show Overlay", "Data", overlay))
    a.append(action("Enter Pressed", "Show Overlay", "Data", overlay))
    return a


def check_params(params_json):
    with open(params_json, encoding="utf-8") as f:
        params = json.load(f)["params"]
    names = [p["name"] for p in params]
    if names != PARAMS:
        for i, (a, b) in enumerate(zip(names, PARAMS)):
            if a != b:
                sys.exit('make_skin: parameter %d is "%s", the skin expects "%s"' % (i, a, b))
        sys.exit("make_skin: the plugin has %d parameters, the skin expects %d" % (len(names), len(PARAMS)))
    for p in params:
        if p["name"] in MENU_PARAMS:
            if not p.get("choices"):
                sys.exit('make_skin: "%s" should list its choices in params.json' % p["name"])
            CHOICES[p["name"]] = list(p["choices"])


# ------------------------------------------------------------------------------------------------------------------
# Palette: the pedal's own (white enamel, pale green field, maroon print), the deck a dark rosewood panel
# ------------------------------------------------------------------------------------------------------------------
W, HT = 1280, 628
SS = 4
PS = 3
INK = (52, 20, 22)                        # card ink
CREAM = (244, 236, 214)
CREAM_DIM = (178, 162, 142)
GOLD = (232, 180, 88)
MAROON = (128, 30, 38)
MAROON_LINE = (164, 48, 56)
VALUE = (248, 242, 226)
PAPER = (203, 221, 176)                   # the notes card: the face's green field
KNOB_BASE, KNOB_LIT = (30, 30, 32), (112, 112, 118)
IVORY_BASE, IVORY_LIT = (212, 208, 196), (255, 253, 246)
IVORY_POINTER = (70, 22, 26)
LAMP = {"Drone": (70, 232, 120), "Engage": (255, 64, 56)}
SEG_RED = (255, 62, 44)
AMBER = (255, 178, 52)

CHASSIS = os.path.join(HERE, "chassis")
with open(os.path.join(CHASSIS, "anchors.json"), encoding="utf-8") as _f:
    ANCH = json.load(_f)
FACE_S = 76                               # a face knob's film strip cell (pointer only)
FACE_UP = 34                              # the cap's centre is this far below the cell's top

MARGIN = 26                               # wood showing round the deck
GAP = 22                                  # wood between the pedal and the deck


def _pedal_right():
    """The pedal's right-most solid pixel on the screen (its side jack), read off the plate."""
    a = np.asarray(Image.open(os.path.join(CHASSIS, "pedal.png")).convert("RGBA"))[..., 3]
    return int(np.where((a > 200).any(axis=0))[0].max())


# The deck: right of the pedal, on the desk
PX, PY = _pedal_right() + GAP, MARGIN
PW, PH = W - MARGIN - PX, HT - 2 * MARGIN
QPAD = 6
CELL_W = 150
VAL_W, VAL_H = 132, 24
# PEDAL deck: four columns of up to three rows
PCOL_X0, PCOL_PITCH = PX + 22, 172
P_ROWS, P_CELL_H, P_KNOB = tuple(PY + 66 + 150 * i for i in range(3)), 140, 72
P_NAME_Y, P_VAL_Y = 92, 106
# MORE deck: three columns of four rows, the notes card on the right
COL_X0, COL_PITCH = PX + 18, 168
CARD = (PX + 522, PY + 26, PW - 534, PH - 52)
O_ROWS, O_CELL_H, O_KNOB = tuple(PY + 80 + 117 * i for i in range(4)), 110, 56
O_NAME_Y, O_VAL_Y = 72, 86


def font(path, size):
    return ImageFont.truetype(path, int(round(size)))


def smooth(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def grid(w, h):
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    return xx + 0.5, yy + 0.5


def to_img(rgb, alpha=None):
    a = np.clip(rgb, 0, 255).astype(np.uint8)
    if alpha is None:
        return Image.fromarray(a, "RGB")
    return Image.fromarray(np.dstack([a, (np.clip(alpha, 0, 1) * 255).astype(np.uint8)]), "RGBA")


def value_noise(w, h, cell, rng, sx=1.0):
    cw = max(1, int(cell * sx))
    small = rng.random((h // cell + 3, w // cw + 3)).astype(np.float32)
    im = Image.fromarray((small * 255).astype(np.uint8), "L").resize((w + 2 * cw, h + 2 * cell), Image.BICUBIC)
    return np.asarray(im.crop((cw, cell, cw + w, cell + h)), np.float32) / 255.0


class Print:
    """Everything printed on the deck, drawn at 3x and reduced."""

    def __init__(self, w, h):
        self.w, self.h = w, h
        self.im = Image.new("RGBA", (w * PS, h * PS), (255, 255, 255, 0))
        self.d = ImageDraw.Draw(self.im)

    def text(self, xy, s, size, fill=CREAM, track=1.0, anchor="mm", path=FONT_SEMI):
        return tracked(self.d, (xy[0] * PS, xy[1] * PS), s, font(path, size * PS), rgba(fill), track * PS, anchor) / PS

    def line(self, pts, width=2.0, fill=CREAM):
        self.d.line([(x * PS, y * PS) for x, y in pts], fill=rgba(fill), width=max(1, int(round(width * PS))))

    def rect(self, box, fill=CREAM, radius=0.0, outline=None, width=1.0):
        b = [v * PS for v in box]
        if outline is not None:
            self.d.rounded_rectangle(b, radius=radius * PS, outline=rgba(outline), width=max(1, int(round(width * PS))))
        else:
            self.d.rounded_rectangle(b, radius=radius * PS, fill=rgba(fill))

    def flat(self):
        return downsample(self.im, self.w, self.h)


def deck_panel(w, h, seed=9):
    """The deck: dark rosewood with a fine grain, a maroon hairline frame and a thin gold line inside it."""
    rng = np.random.default_rng(seed)
    v = np.linspace(0, 1, h, dtype=np.float32)[:, None]
    grain = value_noise(w, h, 2, rng, sx=14.0) - 0.5
    lum = 1.0 + 0.20 * grain + 0.10 * (value_noise(w, h, 70, rng) - 0.5) - 0.18 * v
    top, bot = np.array((50, 24, 26), np.float32), np.array((20, 9, 10), np.float32)
    col = (top[None, None, :] * (1 - v[..., None]) + bot[None, None, :] * v[..., None]) * lum[..., None]
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, w - 1, h - 1], radius=16, fill=255)
    im = to_img(col).convert("RGBA")
    im.putalpha(m)
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([1, 1, w - 2, h - 2], radius=15, outline=(84, 56, 54, 255), width=2)
    d.rounded_rectangle([9, 9, w - 10, h - 10], radius=11, outline=rgba(MAROON_LINE), width=2)
    d.rounded_rectangle([14, 14, w - 15, h - 15], radius=8, outline=rgba(GOLD, 80), width=1)
    return im


def screw(size):
    big = size * SS
    c = big / 2
    im = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    im = Image.alpha_composite(im, metal(big, c, c, big * 0.46, base=150, amp=60, lobes=1, rot=-135, spin=False))
    d = ImageDraw.Draw(im)
    d.ellipse([c - big * 0.46, c - big * 0.46, c + big * 0.46, c + big * 0.46], outline=(40, 40, 44, 255), width=SS)
    for a in (35, 125):
        t = math.radians(a)
        d.line([(c - math.cos(t) * big * 0.30, c - math.sin(t) * big * 0.30), (c + math.cos(t) * big * 0.30, c + math.sin(t) * big * 0.30)],
               fill=(36, 36, 40, 255), width=int(big * 0.09))
    return downsample(im, size, size)


def paper_card(w, h, seed=31):
    """The notes card: the pedal's own green field as paper, a maroon hairline frame."""
    rng = np.random.default_rng(seed)
    s = value_noise(w, h, 1, rng, sx=3.0) - 0.5
    v = np.linspace(0, 1, h, dtype=np.float32)[:, None]
    lum = 1.0 + 0.04 * s + 0.04 * (value_noise(w, h, 50, rng) - 0.5) - 0.05 * v
    col = np.array(PAPER, np.float32)[None, None, :] * lum[..., None]
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, w - 1, h - 1], radius=8, fill=255)
    im = to_img(col).convert("RGBA")
    im.putalpha(m)
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([5, 5, w - 6, h - 6], radius=5, outline=rgba(MAROON, 230), width=2)
    return im


def value_slot(w, h):
    """The window a live value sits in: a recessed black slot with a silver lower lip."""
    big = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(big)
    d.rounded_rectangle([0, 0, w * SS - 1, h * SS - 1], radius=5 * SS, fill=(6, 6, 7, 255), outline=(90, 92, 98, 255), width=SS)
    d.line([(6 * SS, h * SS - 2 * SS), (w * SS - 6 * SS, h * SS - 2 * SS)], fill=(150, 152, 158, 120), width=SS)
    d.line([(6 * SS, 2 * SS), (w * SS - 6 * SS, 2 * SS)], fill=(0, 0, 0, 200), width=SS * 2)
    return downsample(big, w, h)


# ------------------------------------------------------------------------------------------------------------------
# Live parts on the rendered pedal (positions from tools/chassis/anchors.json)
# ------------------------------------------------------------------------------------------------------------------
FACE_KNOBS = ("Dry", "Lead", "Sympathetic", "Lead Timbre", "Sym Timbre", "Preset")
# knob -> (pointer colour, side colour, the top's radius as a share of the skirt's, how far the line runs down the side)
FACE_POINTER = {"Preset": ((70, 22, 26, 255), (104, 46, 50), 0.62, 1.16)}
BLACK_POINTER = ((250, 250, 246, 255), (214, 214, 212), 0.68, 1.10)


def face_origin(name):
    """Top left of a face knob's film strip cell on the screen."""
    c = ANCH["knobs"][name]["c"]
    return int(round(c[0] - FACE_S / 2.0)), int(round(c[1] - FACE_UP))


def face_pointer_strip(name, frames=127, sweep=300.0):
    """The line on a rendered knob: along the cap's top, then down its side where that side faces the camera.
    The cap's plane comes from projected points, so the line turns in the plate's own perspective."""
    a_ = ANCH["knobs"][name]
    c = np.array(a_["c"])
    ex, ey, ez = np.array(a_["ex"]) - c, np.array(a_["ey"]) - c, np.array(a_["ez"]) - c
    ox, oy = face_origin(name)
    strip = Image.new("RGBA", (FACE_S, FACE_S * frames), (0, 0, 0, 0))
    ink, side_ink, top_r, drop = FACE_POINTER.get(name, BLACK_POINTER)

    def px(rho, ang, down=0.0):
        v = c + ex * (rho * math.sin(ang)) + ey * (rho * math.cos(ang)) + ez * down
        return ((v[0] - ox) * SS, (v[1] - oy) * SS)

    wd = 3.2 * SS
    for fi in range(frames):
        ang = math.radians(-sweep / 2 + sweep * fi / (frames - 1))
        im = Image.new("RGBA", (FACE_S * SS, FACE_S * SS), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        top = [px(0.14, ang), px(top_r, ang)]
        d.line(top, fill=ink, width=int(wd))
        for q in top:
            d.ellipse([q[0] - wd / 2, q[1] - wd / 2, q[0] + wd / 2, q[1] + wd / 2], fill=ink)
        facing = -math.cos(ang)                                   # > 0: that side of the knob looks at the camera
        if facing > 0.02:
            al = int(255 * min(1.0, facing / 0.30))
            side = [px(top_r + 0.12, ang, 0.06), px(0.95, ang, 0.24), px(0.975, ang, drop)]
            lay = Image.new("RGBA", im.size, (0, 0, 0, 0))
            ImageDraw.Draw(lay).line(side, fill=tuple(side_ink) + (al,), width=int(wd * 0.9), joint="curve")
            im.alpha_composite(lay)
        strip.paste(downsample(im, FACE_S, FACE_S), (0, fi * FACE_S))
    return strip


def lamp_box(name):
    """The lamp's cell: its lens, a little room for the glow that led_glow.py adds."""
    L = ANCH["leds"][name]
    r = math.hypot(L["ex"][0] - L["c"][0], L["ex"][1] - L["c"][1])
    n = int(math.ceil(r * 2.0)) + 6
    return int(round(L["c"][0] - n / 2.0)), int(round(L["c"][1] - n / 2.0)), n, n, r


def lamp_strip(name):
    """Two frames: dark (nothing drawn, the plate's own lens shows) and lit (the lens glows)."""
    x, y, n, _, r = lamp_box(name)
    col = LAMP[name]
    big = n * SS
    c = big / 2
    lit = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    d = ImageDraw.Draw(lit)
    rr = r * SS * 1.04
    d.ellipse([c - rr, c - rr, c + rr, c + rr], fill=rgba(col))
    d.ellipse([c - rr * 0.62, c - rr * 0.62, c + rr * 0.62, c + rr * 0.62], fill=rgba(mix(col, (255, 255, 255), 0.55)))
    d.ellipse([c - rr * 0.60, c - rr * 0.78, c - rr * 0.05, c - rr * 0.30], fill=(255, 255, 255, 170))
    strip = Image.new("RGBA", (n, n * 2), (0, 0, 0, 0))
    strip.paste(downsample(lit, n, n), (0, n))
    return strip


def fs_box(name):
    f = ANCH["footswitch"][name]
    x0, x1 = int(f["left"][0]) - 2, int(f["right"][0]) + 3
    y0, y1 = int(f["top"][1]) - 2, int(f["bottom"][1]) + 3
    return x0, y0, x1 - x0, y1 - y0


def digit_box(name):
    q = ANCH["digits"][name]
    xs = [q[k][0] for k in ("tl", "tr", "bl", "br")]
    ys = [q[k][1] for k in ("tl", "tr", "bl", "br")]
    x0, y0 = int(math.floor(min(xs))) - 3, int(math.floor(min(ys))) - 3
    return x0, y0, int(math.ceil(max(xs))) + 3 - x0, int(math.ceil(max(ys))) + 3 - y0


def digit_chars(name):
    """What each choice shows: (character, point lit). KEY: the note's letter, the point for a sharp. DECAY: 0..9."""
    return [(ch[0].upper(), "#" in ch) for ch in CHOICES[name]]


def digit_strip(name):
    """One lit seven-segment digit per choice, drawn in the plate's perspective over the printed (unlit) digit."""
    q = ANCH["digits"][name]
    tl, tr, bl = np.array(q["tl"]), np.array(q["tr"]), np.array(q["bl"])
    x0, y0, w, h = digit_box(name)
    polys = G.seg_polys()
    chars = digit_chars(name)
    strip = Image.new("RGBA", (w, h * len(chars)), (0, 0, 0, 0))
    for fi, (ch, point) in enumerate(chars):
        segs = list(G.SEG_CHARS[ch]) + (["dp"] if point else [])
        big = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
        d = ImageDraw.Draw(big)
        for s in segs:
            pts = []
            for u, v in polys[s]:
                p = tl + (tr - tl) * u + (bl - tl) * v
                pts.append(((p[0] - x0) * SS, (p[1] - y0) * SS))
            d.polygon(pts, fill=rgba(SEG_RED))
        glow = big.filter(ImageFilter.GaussianBlur(SS * 1.6))
        glow.putalpha(glow.getchannel("A").point(lambda v_: int(v_ * 0.55)))
        core = Image.new("RGBA", big.size, (0, 0, 0, 0))
        core.paste((255, 176, 150, 255), (0, 0), big.getchannel("A").filter(ImageFilter.MinFilter(2 * (SS // 2) + 1)))
        glow.alpha_composite(big)
        glow.alpha_composite(core)
        strip.paste(downsample(glow, w, h), (0, fi * h))
    return strip


def ladder_box():
    pts = ANCH["ladder"]
    r = max(math.hypot(p["ex"][0] - p["c"][0], p["ex"][1] - p["c"][1]) for p in pts)
    pad = int(math.ceil(r * 2.6)) + 1
    x0 = int(math.floor(min(p["c"][0] for p in pts))) - pad
    y0 = int(math.floor(min(p["c"][1] for p in pts))) - pad
    x1 = int(math.ceil(max(p["c"][0] for p in pts))) + pad
    y1 = int(math.ceil(max(p["c"][1] for p in pts))) + pad
    return x0, y0, x1 - x0, y1 - y0, r


def ladder_strip():
    """One frame per scale: that scale's lamp lit amber on the ladder (the others stay as printed)."""
    x0, y0, w, h, r = ladder_box()
    pts = ANCH["ladder"]
    strip = Image.new("RGBA", (w, h * len(pts)), (0, 0, 0, 0))
    for fi, p in enumerate(pts):
        big = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
        cx, cy = (p["c"][0] - x0) * SS, (p["c"][1] - y0) * SS
        rr = r * SS
        halo = Image.new("RGBA", big.size, (0, 0, 0, 0))
        ImageDraw.Draw(halo).ellipse([cx - rr * 2.0, cy - rr * 2.0, cx + rr * 2.0, cy + rr * 2.0], fill=rgba(AMBER, 150))
        big.alpha_composite(halo.filter(ImageFilter.GaussianBlur(rr * 0.7)))
        d = ImageDraw.Draw(big)
        d.ellipse([cx - rr * 1.08, cy - rr * 1.08, cx + rr * 1.08, cy + rr * 1.08], fill=rgba(AMBER))
        d.ellipse([cx - rr * 0.62, cy - rr * 0.62, cx + rr * 0.62, cy + rr * 0.62], fill=rgba(mix(AMBER, (255, 255, 255), 0.6)))
        strip.paste(downsample(big, w, h), (0, fi * h))
    return strip


# ------------------------------------------------------------------------------------------------------------------
# Deck hardware
# ------------------------------------------------------------------------------------------------------------------
STATE = {"Drone": ("FROZEN", "FREE"), "Engage": ("ENGAGED", "BYPASSED"), "Pitch Exp On": ("PLUGGED IN", "NO PEDAL"),
         "Drone Exp On": ("PLUGGED IN", "NO PEDAL"), "Sym Out": ("STRINGS RIGHT", "MIXED"), "Save": ("TO PRESET SLOT", "TO PRESET SLOT")}
STOMPS = ("Drone", "Engage")
MOMENTARY = ("Save",)


def key_of(p):
    return p.lower().replace(" ", "_")


def push_button(size):
    """SAVE: a small round ivory push button in a chrome collar."""
    big = size * SS
    c = big / 2
    im = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    sh = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse([c - big * 0.44 + SS * 2, c - big * 0.44 + SS * 4, c + big * 0.44 + SS * 2, c + big * 0.44 + SS * 4],
                               fill=(20, 8, 8, 130))
    im = Image.alpha_composite(im, sh.filter(ImageFilter.GaussianBlur(SS * 3)))
    im = Image.alpha_composite(im, metal(big, c, c, big * 0.44, base=170, amp=58, lobes=2, rot=-40, spin=False))
    d = ImageDraw.Draw(im)
    d.ellipse([c - big * 0.44, c - big * 0.44, c + big * 0.44, c + big * 0.44], outline=(70, 70, 76, 255), width=SS)
    d.ellipse([c - big * 0.33, c - big * 0.33, c + big * 0.33, c + big * 0.33], fill=(40, 36, 36, 255))
    im = Image.alpha_composite(im, metal(big, c, c, big * 0.30, base=226, amp=14, lobes=1, rot=-135, spin=False, tint=(1.0, 0.985, 0.94)))
    return glaze(downsample(im, size, size), "ellipse", [size * 0.30, size * 0.26, size * 0.50, size * 0.42], (255, 255, 255, 90))


def switch_img(param, on, ch, val_y):
    """A deck switch cell: the hardware seen from above, its state printed in a value slot under the printed name."""
    im = Image.new("RGBA", (CELL_W, ch), (0, 0, 0, 0))
    if param in STOMPS:
        im.alpha_composite(stomp(80, pressed=on), ((CELL_W - 80) // 2, 2))
    elif param in MOMENTARY:
        im.alpha_composite(push_button(60), ((CELL_W - 60) // 2, 6))
    else:
        big = 64 * SS
        t = downsample(toggle_disc(big, big / 2, 1 if on else -1, vertical=True), 64, 64)
        im.alpha_composite(t, ((CELL_W - 64) // 2, 8 if ch > 120 else 2))
    im.alpha_composite(value_slot(VAL_W, VAL_H), ((CELL_W - VAL_W) // 2, val_y))
    p = Print(CELL_W, ch)
    lit = on and param not in MOMENTARY
    word = STATE[param][0 if on else 1]
    col = (LAMP[param] if param in STOMPS else GOLD) if lit else CREAM_DIM
    p.text((CELL_W / 2, val_y + VAL_H / 2), word, 17 if len(word) < 13 else 15.5, col, track=1.4 if len(word) < 13 else 0.8, path=FONT_SEMI)
    im.alpha_composite(p.flat())
    return im


# ------------------------------------------------------------------------------------------------------------------
# Layout table: every live control, shared by TUI.json and the previews
# ------------------------------------------------------------------------------------------------------------------
# Q-Link columns (one bank per column, Bank Direction "Column": each column read top to bottom); unchanged since 0.1.0
FACE_COLS = [["Dry", "Lead Timbre", "Scale"], ["Lead", "Key", "Preset"], ["Sympathetic", "Sym Timbre", "Decay"],
             ["Drone", "Engage"]]
MORE_COLS = [("STRINGS", ["Modulation", "Q", "Width", "Level"]),
             ("PITCH EXP", ["Bend Range", "Pitch Exp", "Pitch Exp On", "Mix"]),
             ("DRONE EXP", ["Drone Exp", "Drone Exp On", "Sym Out", "Save"])]
MORE_QCOLS = [[p for p in c if p != "Save"] for _, c in MORE_COLS]
NAMES = {"Dry": "DRY", "Lead": "LEAD", "Sympathetic": "SYMPATHETIC", "Lead Timbre": "LEAD TIMBRE", "Sym Timbre": "SYM TIMBRE",
         "Key": "KEY", "Scale": "SCALE", "Preset": "PRESET", "Decay": "DECAY", "Drone": "DRONE", "Engage": "BYPASS",
         "Modulation": "MODULATION", "Q": "Q", "Width": "WIDTH", "Level": "LEVEL", "Bend Range": "BEND RANGE",
         "Pitch Exp": "PITCH EXP", "Pitch Exp On": "PEDAL IN", "Mix": "MIX", "Drone Exp": "DRONE EXP", "Drone Exp On": "PEDAL IN",
         "Sym Out": "SYM OUT", "Save": "SAVE"}
IVORY_KNOBS = ("Key", "Scale", "Preset", "Decay")     # what the pedal's white knob sets


def pcol_x(c):
    return PCOL_X0 + c * PCOL_PITCH


def mcol_x(c):
    return COL_X0 + c * COL_PITCH + QPAD + (COL_PITCH - 10 - 2 * QPAD - CELL_W) // 2


def face_widgets():
    wg = []
    for p in FACE_KNOBS:
        x, y = face_origin(p)
        wg.append(dict(kind="face", param=p, x=x, y=y, cw=FACE_S, ch=FACE_S, strip="face_%s.png" % key_of(p)))
    for p in ("Key", "Decay"):
        x, y, w, h = digit_box(p)
        wg.append(dict(kind="lamp", param=p, x=x, y=y, cw=w, ch=h, strip="seg_%s.png" % key_of(p), frames=len(CHOICES[p]), tag="digit"))
    x, y, w, h, _ = ladder_box()
    wg.append(dict(kind="lamp", param="Scale", x=x, y=y, cw=w, ch=h, strip="ladder_scale.png", frames=len(CHOICES["Scale"]), tag="ladder"))
    for p in STOMPS:
        x, y, w, h, _ = lamp_box(p)
        wg.append(dict(kind="lamp", param=p, x=x, y=y, cw=w, ch=h, strip="led_%s.png" % key_of(p), frames=2, tag="lamp"))
    for p in STOMPS:
        x, y, w, h = fs_box(p)
        wg.append(dict(kind="button", param=p, x=x, y=y, cw=w, ch=h, on="stomp_clear_%s.png" % key_of(p),
                       off="stomp_clear_%s.png" % key_of(p), tag="footswitch"))
    return wg


def deck_knob(p, x, y, cw, ch, size, ky, strip, val_y, name_y, col):
    return dict(kind="knob", param=p, x=x, y=y, cw=cw, ch=ch, kx=(cw - size) // 2, ky=ky, size=size, strip=strip, val_y=val_y,
                name_y=name_y, col=col)


def pedal_deck():
    wg = []
    for c, params in enumerate(FACE_COLS):
        for r, p in enumerate(params):
            x, y = pcol_x(c), P_ROWS[r]
            if p in STATE:
                wg.append(dict(kind="button", param=p, x=x, y=y, cw=CELL_W, ch=P_CELL_H, on="deck_%s_on.png" % key_of(p),
                               off="deck_%s_off.png" % key_of(p), tag="deck", col=c, name_y=P_NAME_Y))
            else:
                wg.append(deck_knob(p, x, y, CELL_W, P_CELL_H, P_KNOB, 4, "knob_deck_ivory.png" if p in IVORY_KNOBS else "knob_deck.png",
                                    P_VAL_Y, P_NAME_Y, c))
    return wg


def more_deck():
    wg = []
    for c, (_, params) in enumerate(MORE_COLS):
        for r, p in enumerate(params):
            x, y = mcol_x(c), O_ROWS[r]
            if p in STATE:
                wg.append(dict(kind="button", param=p, x=x, y=y, cw=CELL_W, ch=O_CELL_H, on="more_%s_on.png" % key_of(p),
                               off="more_%s_off.png" % key_of(p), tag="deck", col=c, name_y=O_NAME_Y))
            else:
                wg.append(deck_knob(p, x, y, CELL_W, O_CELL_H, O_KNOB, 2, "knob_out.png", O_VAL_Y, O_NAME_Y, c))
    return wg


def column_rects(deck):
    rects = []
    for c in sorted({wd["col"] for wd in deck}):
        boxes = [(wd["x"], wd["y"], wd["cw"], wd["ch"]) for wd in deck if wd["col"] == c]
        l = min(b[0] for b in boxes) - QPAD
        t = min(b[1] for b in boxes) - QPAD
        r = max(b[0] + b[2] for b in boxes) + QPAD
        btm = max(b[1] + b[3] for b in boxes) + QPAD
        rects.append("%d %d %d %d" % (l, t, r - l, btm - t))
    return rects


def pedal_qrects():
    return column_rects(pedal_deck())


def more_qrects():
    return column_rects(more_deck())


def build_qlinks():
    def qmap_cols(cols):
        """Column c of the 4 x 4 grid, read top to bottom (Q-Links 13, 9, 5, 1 for the first)."""
        m = {}
        for c, params in enumerate(cols):
            for r, p in enumerate(params):
                m[13 + c - 4 * r] = P[p]
        return Obj(("Q-Link %d" % q, m.get(q, -1)) for q in range(1, 17))

    entries = [obj(("Tab", 1), ("SubTab", 1), ("Bank Direction", "Column"), ("Q-Links", qmap_cols(FACE_COLS))),
               obj(("Tab", 1), ("SubTab", 2), ("Bank Direction", "Column"), ("Q-Links", qmap_cols(MORE_QCOLS))),
               obj(("Tab", 2), ("SubTab", 1), ("Bank Direction", "Column"),
                   ("Q-Links", qmap_cols(bent_spec.qlink_columns(bent_spec.SPEC))))]
    prog = qmap_cols([["Level", "Dry", "Lead", "Sympathetic"], ["Lead Timbre", "Sym Timbre", "Key", "Scale"],
                      ["Decay", "Modulation", "Q", "Bend Range"], ["Drone", "Engage", "Pitch Exp", "Mix"]])
    return obj(("version", 4), ("info", obj(("version", 1), ("type", "CompleteDescription"))),
               ("Screen Mode Q-Links", obj(("version", 4), ("map", entries))),
               ("Program Mode Q-Links", prog))


# ------------------------------------------------------------------------------------------------------------------
# The pages
# ------------------------------------------------------------------------------------------------------------------
MORE_CARD = [("H", "NOTES"),
             ("G", ""),
             ("H2", "STRINGS"),
             ("T", "MODULATION: the strings"),
             ("T", "drift, like a tanpura."),
             ("T", "Q: soft to sharp ring."),
             ("G", ""),
             ("H2", "PEDALS"),
             ("T", "PEDAL IN: an expression"),
             ("T", "pedal is plugged in."),
             ("T", "BEND RANGE: the bend at"),
             ("T", "the toe, 1 st to an octave."),
             ("T", "DRONE EXP: the heel"),
             ("T", "mutes the strings."),
             ("G", ""),
             ("H2", "OUTPUT"),
             ("T", "SYM OUT: the strings"),
             ("T", "alone on the right."),
             ("T", "SAVE: stores the knobs"),
             ("T", "in the PRESET slot."),
             ("G", ""),
             ("T", "WIDTH, MIX and LEVEL are"),
             ("T", "ours, not on the pedal."),
             ("G", ""),
             ("T", "PEDAL: back to the pedal.")]


def card_print(p, lines):
    x0, y0, cw, ch = CARD
    y = y0 + 36
    for kind, t in lines:
        if kind == "H":
            p.text((x0 + 14, y), t, 22, INK, track=1.6, anchor="lm", path=FONT_ARCHIVO)
            y += 26
        elif kind == "H2":
            w_ = p.text((x0 + 14, y), t, 15, MAROON, track=1.8, anchor="lm", path=FONT_ARCHIVO)
            p.line([(x0 + 14 + w_ + 8, y), (x0 + cw - 14, y)], width=1.2, fill=MAROON)
            y += 24
        elif kind == "T":
            p.text((x0 + 14, y), t, 15.5, INK, track=0.2, anchor="lm", path=FONT_SEMI)
            y += 21
        else:
            y += 9


def desk():
    """Behind everything: the butcher-block desk, lit like the pedal (tools/chassis/desk.png, render_pedal.py --desk)."""
    im = Image.open(os.path.join(CHASSIS, "desk.png")).convert("RGBA")
    if im.size != (W, HT):
        raise ValueError("tools/chassis/desk.png must be %dx%d" % (W, HT))
    return im


def lay_panel(im, pan, x, y):
    """Lay the deck on the desk: a tight contact shadow and a wider soft one, thrown right and down like the pedal's."""
    a = pan.getchannel("A")
    for dx, dy, blur, alpha in ((2, 3, 2.5, 150), (7, 10, 13, 115)):
        sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
        sh.paste((18, 10, 4, alpha), (x + dx, y + dy), a)
        im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(blur)))
    im.alpha_composite(pan, (x, y))


def draw_page(sub):
    """sub 0: PEDAL deck, 1: MORE deck. The same rendered pedal on the left of both."""
    plate = Image.open(os.path.join(CHASSIS, "pedal.png")).convert("RGBA")
    if plate.size != (W, HT):
        raise ValueError("tools/chassis/pedal.png must be %dx%d" % (W, HT))
    im = desk()
    im.alpha_composite(plate)                    # before the deck: its shadow must not dim the deck's labels
    lay_panel(im, deck_panel(PW, PH), PX, PY)
    sc = screw(14)
    for sx, sy in ((PX + 20, PY + 20), (PX + PW - 20, PY + 20), (PX + 20, PY + PH - 20), (PX + PW - 20, PY + PH - 20)):
        im.alpha_composite(sc, (sx - 7, sy - 7))
    deck = pedal_deck() if sub == 0 else more_deck()
    p = Print(W, HT)
    for wd in deck:
        if wd["kind"] == "knob":
            im.alpha_composite(value_slot(VAL_W, VAL_H), (wd["x"] + (CELL_W - VAL_W) // 2, wd["y"] + wd["val_y"]))
        p.text((wd["x"] + CELL_W / 2, wd["y"] + wd["name_y"]), NAMES[wd["param"]], 16, CREAM, track=1.4, path=FONT_ARCHIVO)
    title = "THE PEDAL" if sub == 0 else "MORE"
    left = (PCOL_X0 + 6) if sub == 0 else (COL_X0 + 16)
    right = (pcol_x(3) + CELL_W + 6) if sub == 0 else (COL_X0 + 3 * COL_PITCH - 14)
    p.text((left, PY + 32), title, 26, CREAM, track=2.0, anchor="lm", path=FONT_ARCHIVO)
    p.text((right, PY + 34), "Q-LINK COLUMNS", 15, CREAM_DIM, track=1.8, anchor="rm", path=FONT_SEMI)
    p.line([(left - 6, PY + 50), (right, PY + 50)], width=1.2, fill=MAROON_LINE)
    if sub == 0:
        cx = pcol_x(3) + CELL_W / 2
        fy = P_ROWS[1] + P_CELL_H + QPAD + 24
        p.text((cx, fy), "FOOTSWITCHES", 15, GOLD, track=1.8, path=FONT_SEMI)
        for i, t in enumerate(("DRONE FREEZES WHAT", "THE STRINGS ARE", "RINGING: PLAY OVER IT", "LIKE A TANPURA.")):
            p.text((cx, fy + 26 + i * 21), t, 15, CREAM_DIM, track=0.8, path=FONT_SEMI)
        p.text((left, PY + 529), "KEY AND DECAY SHOW ON THE PEDAL'S DISPLAY (A POINT = SHARP), SCALE ON ITS LADDER.", 15, CREAM_DIM,
               track=0.8, anchor="lm", path=FONT_SEMI)
        p.text((left, PY + 550), "GREASYCRATEZ", 15, CREAM_DIM, track=2.6, anchor="lm", path=FONT_SEMI)
    else:
        for c, (t, _) in enumerate(MORE_COLS):
            p.text((mcol_x(c) + CELL_W / 2, PY + 63), t, 15, GOLD, track=1.8, path=FONT_SEMI)
        x0, y0, cw, ch = CARD
        shc = Image.new("RGBA", (W, HT), (0, 0, 0, 0))
        ImageDraw.Draw(shc).rounded_rectangle([x0 + 3, y0 + 6, x0 + cw + 3, y0 + ch + 6], radius=10, fill=(0, 0, 0, 150))
        im.alpha_composite(shc.filter(ImageFilter.GaussianBlur(5)))
        im.alpha_composite(paper_card(cw, ch), (x0, y0))
        card_print(p, MORE_CARD)
    im.alpha_composite(p.flat())
    return im


# ------------------------------------------------------------------------------------------------------------------
# TUI
# ------------------------------------------------------------------------------------------------------------------
def knob_cell_name(wd):
    return "deck_%s_%d_%d" % (wd["strip"].split(".")[0], wd["ch"], wd["val_y"])


def knob_cell_def(wd):
    w, h = wd["cw"], wd["ch"]
    children = [focus_child(w, h),
                entry("knob", "Knob", knob_filmstrip_data(wd["strip"], 127), "%d %d %d %d" % (wd["kx"], wd["ky"], wd["size"], wd["size"]),
                      "No", "Show", "Always"),
                entry("value", "Label", label("Value", argb(VALUE), 18.0), "%d %d %d %d" % ((w - VAL_W) // 2, wd["val_y"] - 1, VAL_W, VAL_H),
                      "No", "Show", "Always")]
    overlay = "menu overlay" if wd["param"] in CHOICES else "knob overlay"
    return component_definition(acts(overlay), children, "00000000")


def face_def(wd):
    """A live knob on the pedal itself: the pointer film strip only (its value shows on the deck)."""
    w, h = wd["cw"], wd["ch"]
    children = [focus_child(w, h),
                entry("knob", "Knob", knob_filmstrip_data(wd["strip"], 127), "0 0 %d %d" % (w, h), "No", "Show", "Always")]
    overlay = "menu overlay" if wd["param"] in CHOICES else "knob overlay"
    return component_definition(acts(overlay), children, "00000000")


def cell_name(wd):
    return "face_%s" % wd["strip"].split(".")[0] if wd["kind"] == "face" else knob_cell_name(wd)


def lamp_def_strip(wd):
    return obj(("version", 2), ("imageType", "FilmStrip"), ("colour", "0"), ("image", wd["strip"]),
               ("numFrames", wd["frames"]), ("handleName", "Data"))


def children_for(widgets, cell_defs):
    ch = []
    for wd in widgets:
        p = wd["param"]
        remap = [("Data", H(p))]
        bounds = "%d %d %d %d" % (wd["x"], wd["y"], wd["cw"], wd["ch"])
        if wd["kind"] == "button":
            ch.append(entry("%s %s" % (p, wd["tag"]), "Button", button_data(wd["on"], wd["off"], 1, 1), bounds, "No", "Hide", "Always",
                            remap=remap))
        elif wd["kind"] == "lamp":
            ch.append(entry("%s %s" % (p, wd["tag"]), "Image", lamp_def_strip(wd), bounds, "No", "Hide", "Always", remap=remap))
        else:
            name = cell_name(wd)
            if name not in cell_defs:
                cell_defs[name] = knob_cell_def(wd) if wd["kind"] == "knob" else face_def(wd)
            ch.append(entry(p + (" pedal" if wd["kind"] == "face" else ""), name, obj(("version", 1), ("handleName", "Data")),
                            bounds, "Yes", "Hide", "Always", remap=remap))
    return ch


def build_tui():
    cell_defs = {}
    bgc = "ff120c0a"
    pages = [("PEDAL", 0, 0, face_widgets() + pedal_deck(), "bg_pedal.png", pedal_qrects()),
             ("MORE", 0, 1, face_widgets() + more_deck(), "bg_more.png", more_qrects())]
    tabs = []
    for name, fk, sub, widgets, bg, rects in pages:
        ch = children_for(widgets, cell_defs)
        tabs.append(obj(("version", 1), ("tabName", name), ("fnKeyIndex", fk), ("fnKeySubIndex", sub),
                        ("componentDefinition", component_definition([], ch, "ff5e4330", bg_image=bg)),
                        ("qlinkBoundsData", rects)))
    defs = list(cell_defs.items())
    defs.append(("knob overlay", overlay_component("KnobOverlay", knob_overlay_data(False), bgc)))
    defs.append(("menu overlay", overlay_component("MenuOverlay", menu_overlay_data(), bgc)))
    bdefs, bchildren, brects = bent_board.tui_page(bent_spec.SPEC, H)
    defs.extend(bdefs.items())
    tabs.append(obj(("version", 1), ("tabName", "BENT"), ("fnKeyIndex", 1), ("fnKeySubIndex", 0),
                    ("componentDefinition", component_definition([], bchildren, bgc, bg_image="bg_bent.png")),
                    ("qlinkBoundsData", brects)))
    replacements = []
    for n, chs in CHOICES.items():
        replacements.append(obj(("key", H(n)), ("value", list(chs))))
    for n in BOOLS:
        if n not in CHOICES and n != "Save":
            replacements.append(obj(("key", H(n)), ("value", ["Off", "On"])))
    page = obj(("version", 1),
               ("componentDefinitions", obj(("version", 2), ("importFiles", []),
                                            ("localComponentDefinitions", [obj(("key", k), ("value", v)) for k, v in defs]))),
               ("replacementStrings", replacements),
               ("info", obj(("version", 1), ("type", "CompleteDescription"))),
               ("tabs", tabs))
    return obj(("pageData", page))


# ------------------------------------------------------------------------------------------------------------------
# Previews: the defaults the plugin reports
# ------------------------------------------------------------------------------------------------------------------
DEMO = {"Level": 100, "Dry": 76, "Lead": 88, "Sympathetic": 72, "Lead Timbre": 64, "Sym Timbre": 64, "Key": 0, "Scale": 1,
        "Decay": 3, "Modulation": 0, "Q": 4, "Bend Range": 1, "Drone": 0, "Engage": 1, "Preset": 0, "Pitch Exp": 0,
        "Pitch Exp On": 0, "Drone Exp": 0, "Drone Exp On": 0, "Sym Out": 0, "Mix": 127, "Width": 80}
KNOB_RANGE = {"Q": (0, 4)}
DEMO_TEXT = {"Level": "+0.0 dB", "Dry": "-6.9 dB", "Lead": "-4.4 dB", "Sympathetic": "-3.9 dB", "Lead Timbre": "50 %",
             "Sym Timbre": "50 %", "Q": "4", "Pitch Exp": "+0.00 st", "Drone Exp": "Muted", "Mix": "Pedal", "Width": "63 %"}


def norm_of(p):
    v = DEMO.get(p, 0)
    if p in CHOICES:
        return v / max(1, len(CHOICES[p]) - 1)
    if p in BOOLS:
        return float(v)
    lo, hi = KNOB_RANGE.get(p, (0, 127))
    return (v - lo) / (hi - lo)


def render_preview(bg, widgets, assets, qrects=()):
    im = bg.copy()
    d = ImageDraw.Draw(im, "RGBA")
    vf = font(FONT_SEMI, 18)
    for wd in widgets:
        p, k = wd["param"], wd["kind"]
        if k == "face":
            im.alpha_composite(frame(assets[wd["strip"]], int(round(norm_of(p) * 126)), 127), (wd["x"], wd["y"]))
        elif k == "lamp":
            n = wd["frames"]
            im.alpha_composite(frame(assets[wd["strip"]], int(round(norm_of(p) * (n - 1))), n), (wd["x"], wd["y"]))
        elif k == "knob":
            im.alpha_composite(frame(assets[wd["strip"]], int(round(norm_of(p) * 126)), 127), (wd["x"] + wd["kx"], wd["y"] + wd["ky"]))
            txt = DEMO_TEXT.get(p) or (CHOICES[p][DEMO.get(p, 0)] if p in CHOICES else str(DEMO.get(p, "")))
            tracked(d, (wd["x"] + wd["cw"] / 2.0, wd["y"] + wd["val_y"] + VAL_H / 2.0), txt, vf, rgba(VALUE), track=0.3)
        else:
            im.alpha_composite(assets[wd["on"] if norm_of(p) >= 0.5 else wd["off"]], (wd["x"], wd["y"]))
    for qr in qrects:
        x, y, w, h = map(int, qr.split())
        d.rounded_rectangle([x, y, x + w, y + h], radius=10, outline=(255, 162, 26, 255), width=3)
    return im


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("params")
    ap.add_argument("out")
    ap.add_argument("--preview")
    ap.add_argument("--marker-font", default="sedgwick", help="sedgwick (ships) or a path to a font for mock-ups only")
    a = ap.parse_args()
    if a.marker_font != "sedgwick":
        bent_board.set_marker_font("slopdogz", a.marker_font)
    check_params(a.params)
    if os.path.isdir(a.out):
        shutil.rmtree(a.out)
    os.makedirs(a.out)
    assets = {}

    def save(name, im):
        assets[name] = im
        im.save(os.path.join(a.out, name), optimize=True)

    for p in FACE_KNOBS:
        save("face_%s.png" % key_of(p), face_pointer_strip(p))
    for p in ("Key", "Decay"):
        save("seg_%s.png" % key_of(p), digit_strip(p))
    save("ladder_scale.png", ladder_strip())
    for p in STOMPS:
        save("led_%s.png" % key_of(p), lamp_strip(p))
        x, y, w, h = fs_box(p)
        save("stomp_clear_%s.png" % key_of(p), Image.new("RGBA", (w, h), (0, 0, 0, 0)))
    save("knob_deck.png", knob_strip(P_KNOB, KNOB_BASE, KNOB_LIT))
    save("knob_deck_ivory.png", knob_strip(P_KNOB, IVORY_BASE, IVORY_LIT, pointer=IVORY_POINTER))
    save("knob_out.png", knob_strip(O_KNOB, KNOB_BASE, KNOB_LIT))
    for wd in pedal_deck():
        if wd["kind"] == "button":
            p = wd["param"]
            save(wd["on"], switch_img(p, True, P_CELL_H, P_VAL_Y))
            save(wd["off"], switch_img(p, False, P_CELL_H, P_VAL_Y))
    for wd in more_deck():
        if wd["kind"] == "button":
            p = wd["param"]
            save(wd["on"], switch_img(p, True, O_CELL_H, O_VAL_Y))
            save(wd["off"], switch_img(p, False, O_CELL_H, O_VAL_Y))
    bg_pedal = draw_page(0)
    bg_more = draw_page(1)
    bg_pedal.convert("RGB").save(os.path.join(a.out, "bg_pedal.png"), optimize=True)
    bg_more.convert("RGB").save(os.path.join(a.out, "bg_more.png"), optimize=True)
    bg_bent = bent_board.render_page(bent_spec.SPEC)
    bg_bent.save(os.path.join(a.out, "bg_bent.png"), optimize=True)
    for n, im in bent_board.make_assets(bent_spec.SPEC).items():
        save(n, im)
    with open(os.path.join(a.out, "TUI.json"), "w", encoding="utf-8", newline="\n") as f:
        f.write(dump_json(build_tui()) + "\n")
    with open(os.path.join(a.out, "Q-Links.json"), "w", encoding="utf-8", newline="\n") as f:
        f.write(dump_json(build_qlinks()) + "\n")
    if a.preview:
        os.makedirs(a.preview, exist_ok=True)
        fw = face_widgets()
        render_preview(bg_pedal, fw + pedal_deck(), assets, pedal_qrects()).convert("RGB").save(os.path.join(a.preview, "Sitarz - PEDAL.png"))
        render_preview(bg_pedal, fw + pedal_deck(), assets).convert("RGB").save(os.path.join(a.preview, "Sitarz - PEDAL (clean).png"))
        render_preview(bg_more, fw + more_deck(), assets, more_qrects()).convert("RGB").save(os.path.join(a.preview, "Sitarz - MORE.png"))
        bent_board.page_with_widgets(bg_bent, bent_spec.SPEC, assets, bent_spec.DEMO).convert("RGB").save(
            os.path.join(a.preview, "Sitarz - BENT.png"))
    total = sum(os.path.getsize(os.path.join(a.out, n)) for n in os.listdir(a.out))
    print("make_skin: %d files, %.1f KB" % (len(os.listdir(a.out)), total / 1024))


if __name__ == "__main__":
    main()
