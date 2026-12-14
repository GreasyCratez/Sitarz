"""bent_spec.py - Sitarz's BENT page: the sitar pedal's DSP board after a circuit bender got to it (drawn by
tools/bent_board.py, the family's shared board; this file only says what is on Sitarz's board).

The board is a small DSP pedal: a DSP chip runs the lead voice and the thirteen string loops, a microcontroller tracks
the plucks and reads the encoder, an EEPROM holds the presets and the string tuning table, a crystal clocks the DSP, a
codec does the converters, an envelope cap sets the pluck's shape and an op-amp buffers the jacks. The bends:
  BRIDGE   a trimpot on the bridge-contact reference    -> the bridge filed flat: the buzz turns to a snarl
  DETUNE   a lead lifted on the tuning table's EEPROM    -> the taraf knocked out of tune, each string its own way
  RUNAWAY  a bodge wire from the output to the strings   -> the string loops past unity: they swell on their own
  CLOCK    a trimpot across the crystal                  -> the DSP's clock starved: the wet path aliases
  TRACKER  a jumper on the tracker's input               -> the pitch tracker slips: plucks jump octaves and fifths
  SWELL    the envelope cap turned round                 -> the pluck envelope runs backwards: notes swell in
  TARAF    three taped jumpers on the tuning table       -> Stock, Octaves (Sa and Pa only), Chromatic
  BEND     the toggle that switches all of it in (down = the stock pedal)
Saffron solder mask, a sitar in the copper (gourd, long neck, frets, pegs, the drone strings), REV GC-64.

Q-Links in COLUMNS (the house direction): left column (bank 1) Bridge, Detune, Runaway, Clock; right column (bank 2)
Tracker, Swell, Taraf, BEND. The two-column layout, the saffron mask and the sitar are registered here at import, so
bent_board.py stays identical to the master.
"""

import math

import bent_board as bb

# ---- Sitarz's own mask and mascot (added to the shared board's tables at import)
bb.MASKS.setdefault("saffron", dict(sub=(60, 22, 4), pour=(184, 86, 14), hi=(204, 102, 22), hi2=(232, 136, 44),
                                    hatch=(226, 128, 40), panel=(34, 12, 2), line=(250, 236, 214),
                                    dim=(244, 220, 190), edge=(40, 14, 2), bevel=(214, 112, 30)))

_mascot_mask = bb.mascot_mask


def _sitar_mask(kind, x, y, s=1.0):
    """A sitar lying along the board: the round gourd (tumba) with its carved rim, the long neck with raised frets,
    the pegbox with tuning pegs, a second small gourd under the top of the neck, and the strings in gold."""
    if kind != "sitar":
        return _mascot_mask(kind, x, y, s)
    from PIL import Image, ImageDraw
    m = Image.new("L", (bb.W * bb.K, bb.H * bb.K), 0)
    d = ImageDraw.Draw(m)
    extras, dots = [], []

    def T(px, py):
        return (x + px * s, y + py * s)

    def ell(cx, cy, rx, ry, fill=255):
        a = T(cx, cy)
        bb._ell(d, a[0], a[1], rx * s, ry * s, fill)

    def rrect(x0, y0, x1, y1, r, fill=255):
        (ax, ay), (bx, by) = T(x0, y0), T(x1, y1)
        d.rounded_rectangle([bb.P(ax), bb.P(ay), bb.P(bx), bb.P(by)], radius=bb.P(r * s), fill=fill)

    ell(52, 60, 50, 48)                                   # the gourd
    ell(52, 60, 34, 32, 0); ell(52, 60, 30, 28)           # its carved rim (a ring cut, then filled back)
    rrect(84, 52, 290, 70, 6)                             # the neck
    rrect(286, 46, 330, 76, 8)                            # the pegbox
    ell(262, 92, 18, 17)                                  # the small upper gourd
    rrect(256, 66, 268, 80, 2)                            # its post
    for px in (296, 310, 324):                            # pegs, top and bottom
        rrect(px - 3, 30, px + 3, 46, 2); ell(px, 28, 5, 5)
        rrect(px - 3, 76, px + 3, 90, 2); ell(px, 92, 5, 5)
    for k in range(9):                                    # frets, cut through the neck
        fx = 108 + k * 18
        rrect(fx - 1.2, 52, fx + 1.2, 70, 1, 0)
    # the strings (gold): two main ones along the neck, the drone strings fanning off the bridge
    extras.append(([T(26, 58), T(300, 58)], 1.8))
    extras.append(([T(26, 64), T(300, 64)], 1.8))
    for k in range(5):
        extras.append(([T(30, 50 + k * 4), T(70, 52 + k * 3)], 1.0))
    extras.append(([T(36, 44), T(36, 78)], 3.0))          # the bridge
    for k in range(4):
        dots.append((T(118 + k * 40, 49)[0], T(118 + k * 40, 49)[1], 2.0 * s))   # the side pegs of the taraf
    return m, extras, dots


bb.mascot_mask = _sitar_mask

# ---- the two-column layout (registered into the shared board at import) --------------------------------------
COL_X = (40, 962)                 # left / right column of panels
ROW_Y = (44, 186, 328, 470)       # the four panels of a column, top to bottom


def _slot_box(row, col):
    return COL_X[row], ROW_Y[col], bb.SLOT_W, bb.SLOT_H


def _qlink_rects():
    return ["%d %d %d %d" % (x - 6, ROW_Y[0] - 6, bb.SLOT_W + 12, ROW_Y[3] + bb.SLOT_H - ROW_Y[0] + 12) for x in COL_X]


bb.slot_box = _slot_box
bb.qlink_rects = _qlink_rects
bb.SLOT_X = list(COL_X)


def qlink_columns(spec):
    """The two Q-Link banks as columns, top to bottom (parameter names)."""
    return [[c["param"] for c in spec["top"]], [c["param"] for c in spec["bottom"]]]


LPAD = bb.SLOT_W + 14
RPAD = -14


def lpad(k):
    return (COL_X[0] + LPAD, ROW_Y[k] + bb.SLOT_H + 14)


def rpad(k):
    return (COL_X[1] + RPAD, ROW_Y[k] - 14)


# ---- the parts -------------------------------------------------------------------------------------------------
DSP = (500, 100)         # the DSP chip: lead voice and string loops
MCU = (500, 214)         # the microcontroller: pluck tracker, encoder, display
ROM = (720, 104)         # the EEPROM: presets and the tuning table (DETUNE, TARAF)
XTAL = (660, 214)        # the DSP's crystal (CLOCK)
CODEC = (720, 300)       # the converters
ENVC = (420, 334)        # the envelope cap (SWELL): turned round
OPA = (560, 350)         # the jack buffer op-amp
BRG = (620, 252)         # BRIDGE's trimpot on the contact reference
TRK = (420, 214)         # TRACKER's jumper on the tracker input
OUTP = (440, 500)        # the output pad (RUNAWAY's bodge starts here)


def parts(d, lyr):
    _ = lyr
    bb.dip(d, DSP[0], DSP[1], 14, 140, 48, ["DSP", "24-BIT"], print_size=14)
    bb.silk_text(d, (DSP[0] - 92, DSP[1] - 14), "U1", 14)
    bb.dip(d, MCU[0], MCU[1], 14, 120, 44, ["MCU", "TRACK"], print_size=14)
    bb.silk_text(d, (MCU[0] - 82, MCU[1] - 14), "U2", 14)
    bb.dip(d, ROM[0], ROM[1], 8, 96, 40, ["EEPROM", "TUNE"], print_size=13)
    bb.silk_text(d, (ROM[0] + 56, ROM[1] - 14), "U3", 14)
    bb.crystal(d, XTAL[0], XTAL[1], "24.576")
    bb.silk_text(d, (XTAL[0] - 30, XTAL[1] - 34), "Y1", 13)
    bb.dip(d, CODEC[0], CODEC[1], 8, 96, 40, ["CODEC"], print_size=13)
    bb.silk_text(d, (CODEC[0] + 56, CODEC[1] - 14), "U4", 14)
    bb.electrolytic(d, ENVC[0], ENVC[1], 16, "10u", col=(110, 30, 40))
    bb.silk_text(d, (ENVC[0] - 22, ENVC[1] - 40), "ENV", 12)
    bb.dip(d, OPA[0], OPA[1], 8, 80, 36, ["OP-AMP"], print_size=12)
    bb.silk_text(d, (OPA[0] + 48, OPA[1] - 6), "U5", 13)
    bb.trimpot(d, BRG[0], BRG[1], 24, 30)
    bb.silk_text(d, (BRG[0] - 22, BRG[1] + 20), "BRDG", 12)
    bb.solder_joint(d, TRK[0], TRK[1], 6)
    bb.silk_text(d, (TRK[0] - 18, TRK[1] + 12), "TRK", 12)
    bb.solder_joint(d, OUTP[0], OUTP[1], 8)
    bb.silk_text(d, (OUTP[0] - 16, OUTP[1] + 14), "OUT", 12)
    bb.resistor(d, 380, 470, 420)
    bb.silk_text(d, (410, 436), "R9", 13)


def on_tape(d, lyr):
    _ = lyr
    # TARAF: three taped jumpers on the tuning table (Stock, Octaves, Chromatic)
    for x, label, col in ((640, "STK", (196, 120, 40)), (724, "OCT", (40, 60, 150)), (808, "CHR", (200, 60, 50))):
        bb.film_box(d, x, 540, 46, 24, label, col)
        bb.leads(d, (x - 12, 552), (x - 16, 564), 2)
        bb.leads(d, (x + 12, 552), (x + 16, 564), 2)


PRODUCT = "Sitarz"
TABS = ["PEDAL", "BENT"]
ACTIVE = 1
DEMO = {"Bridge": (0.35, "35 %"), "Detune": (0.25, "25 %"), "Runaway": (0.0, "Off"), "Clock": (0.2, "20 %"),
        "Tracker": (0.5, "50 %"), "Swell": (0.0, "Off"), "Taraf": (1, ""), "Bend": (1, "")}

SPEC = dict(
    mask="saffron",
    title="SITARZ",
    rev="REV GC-64",
    mascot=("sitar", 590, 378, 0.95),
    seed=64,
    top=[
        dict(kind="knob", param="Bridge", name="Bridge", pad_dx=LPAD, to=(BRG[0] - 16, BRG[1] + 6),
             path=bb.route_hv(lpad(0), (BRG[0] - 16, BRG[1] + 6))),
        dict(kind="knob", param="Detune", name="Detune", pad_dx=LPAD, to=(ROM[0] - 40, ROM[1] + 26),
             path=bb.route_hv(lpad(1), (ROM[0] - 40, ROM[1] + 26))),
        dict(kind="knob", param="Runaway", name="Runaway", pad_dx=LPAD, to=(OUTP[0] + 14, OUTP[1] - 14),
             path=bb.route_hv(lpad(2), (OUTP[0] + 14, OUTP[1] - 14))),
        dict(kind="knob", param="Clock", name="Clock", pad_dx=LPAD, to=(XTAL[0] - 34, XTAL[1] + 14),
             path=bb.route_hv(lpad(3), (XTAL[0] - 34, XTAL[1] + 14))),
    ],
    bottom=[
        dict(kind="knob", param="Tracker", name="Tracker", pad_dx=RPAD, to=(MCU[0] + 66, MCU[1] + 10),
             path=bb.route_hv(rpad(0), (MCU[0] + 66, MCU[1] + 10))),
        dict(kind="knob", param="Swell", name="Swell", pad_dx=RPAD, to=(CODEC[0] + 54, CODEC[1] + 10),
             path=bb.route_hv(rpad(1), (CODEC[0] + 54, CODEC[1] + 10))),
        dict(kind="seg", param="Taraf", name="Taraf", options=["Stock", "Octaves", "Chromatic"]),
        dict(kind="toggle", param="Bend", name="BEND"),
    ],
    traces=[
        [(DSP[0] + 72, DSP[1]), (ROM[0] - 50, ROM[1])],                                  # DSP -> EEPROM
        [(MCU[0] + 62, MCU[1] - 8), (600, MCU[1] - 8), (600, DSP[1] + 14), (DSP[0] + 72, DSP[1] + 14)],   # tracker -> DSP
        [(XTAL[0] - 30, XTAL[1]), (MCU[0] + 62, MCU[1] + 8)],                            # crystal -> MCU / DSP clock
        [(CODEC[0] - 50, CODEC[1]), (640, CODEC[1]), (640, BRG[1] + 20)],                # codec -> bridge ref
        [(OPA[0] + 42, OPA[1]), (CODEC[0] - 50, CODEC[1] + 12)],                          # op-amp -> codec
        [(DSP[0] - 72, DSP[1] + 8), (420, DSP[1] + 8), (420, MCU[1] - 8), (MCU[0] - 62, MCU[1] - 8)],   # chain
    ],
    parts=parts,
    tape=[(724, 544, 262, 46, 0.8, 64), (ENVC[0] + 10, ENVC[1] + 26, 80, 24, -4.0, 18)],
    on_tape=on_tape,
    wires=[
        ((OUTP[0] + 8, OUTP[1] + 4), (520, 470), (560, 140), (DSP[0] + 40, DSP[1] + 26), (226, 60, 60)),   # RUNAWAY: out -> strings
        ((TRK[0] + 4, TRK[1] + 4), (380, 280), (360, 330), (ENVC[0] - 12, ENVC[1] + 6), (240, 200, 40)),   # TRACKER jumper
        ((XTAL[0] + 20, XTAL[1] + 14), (700, 250), (690, 270), (CODEC[0] - 30, CODEC[1] - 20), (236, 236, 236)),   # CLOCK
    ],
    leads=[],
    glue=[(BRG[0], BRG[1] + 2, 30, 24)],
    kapton=[(ROM[0] - 30, ROM[1] + 34, 56, 14, 6, 21)],
    notes=[
        (640, 40, "tuning table scrambled", 19, -2),
        (336, 258, "bridge filed flat", 19, 3),
        (468, 466, "strings fed back", 19, -3),
        (780, 196, "clock starved", 19, 3),
        (336, 160, "tracker slips", 19, -2),
        (452, 392, "env cap backwards", 19, -3),
        (616, 488, "taraf restrung", 19, -3, bb.PAINT_RED),
        (866, 566, "flip it", 20, -5),
    ],
    arrows=[[(904, 578), (926, 568), (950, 556)]],
    skulls=[(1150, 120, 10)],
    stars=[(372, 52), (944, 440)],
    tag=(856, 330),
    legend=(360, 570),
)
