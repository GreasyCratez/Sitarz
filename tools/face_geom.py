"""Sitarz face geometry, shared by the painter (face_paint.py) and the 3D bake (render_pedal.py). No dependencies.

Face units: 700 wide x 578 tall, origin top left: a landscape box, as the pedal Sitarz is modelled on. Positions were
measured off a straight-on product photo (briefs/Sitarz-ref/photo_front.jpg, not shipped): five knobs in a row across
the top, a larger white knob in a tag at the top right, a two-digit display, a ladder of scale lamps, a footswitch in
each lower corner with a lamp beside it.
Model space (Blender): inches, x to the right, y to the back (top of the pedal), z up, origin under the box's centre.
"""
FW, FH = 700, 578
PED_W = 5.75                         # inches across
PED_L = PED_W * FH / FW              # 4.75 deep
PED_H = 1.50                         # box height
UNIT = PED_W / FW                    # inches per face unit

KNOB_V = 130
KNOB_R = 40                          # face units (the skirt's radius)
# name -> (u, v): LEVELS (Dry, Lead, Sympathetic), TIMBRE (Lead Timbre, Sym Timbre)
KNOBS = {"Dry": (63, KNOB_V), "Lead": (178, KNOB_V), "Sympathetic": (292, KNOB_V),
         "Lead Timbre": (407, KNOB_V), "Sym Timbre": (521, KNOB_V)}
BIG = ("Preset", (634, 124))         # the white knob in the tag
BIG_R = 45
TAG = (582, 14, 686, 176)            # the maroon tag round the white knob: left, top, right, bottom of its block
TAG_TIP = 226                        # ... and the point of its pendant

# the display: two seven-segment digits (KEY, with a point for a sharp; DECAY)
DIGITS = {"Key": (440, 222, 492, 292), "Decay": (498, 222, 550, 292)}
# the scale ladder: one lamp per scale, top to bottom
SCALES = ("MAJOR", "MINOR", "EXOTIC", "KAFI", "YAMAN", "PENTA", "SA-PA")
LADDER = (506, 314, 612)             # left, top, right
LADDER_PITCH = 15.4
LADDER_LAMP_U = 520
LADDER_LAMP_R = 4.6


def ladder_v(i):
    return LADDER[1] + LADDER_PITCH * (i + 0.5)


FS = {"Drone": (128, 484), "Engage": (575, 484)}           # footswitches
LEDS = {"Drone": (255, 470), "Engage": (447, 470)}         # their lamps (green, red)
LED_R = 8.5
WORD_BASE, WORD_XH = 376, 66         # wordmark baseline and x-height
WORD_X = 44                          # its left edge
MARK_C = (351, 524)                  # the Greasy.wtf mark, bottom centre
JACKS_L = (236, 356)                 # side jacks, face units from the top
JACKS_R = (236, 316, 396)


def model_xy(u, v):
    """Face units -> model x, y."""
    return (u - FW / 2.0) * UNIT, (FH / 2.0 - v) * UNIT


# seven-segment digit: polygons in the unit square of a digit's box (x right, y down), slanted like the real thing
def seg_polys():
    x0, x1, y0, ym, y1, th, g = 10.0, 38.0, 8.0, 35.0, 62.0, 6.6, 1.0

    def h(xa, xb, y):
        return [(xa, y), (xa + th / 2, y - th / 2), (xb - th / 2, y - th / 2), (xb, y), (xb - th / 2, y + th / 2), (xa + th / 2, y + th / 2)]

    def v(x, ya, yb):
        return [(x, ya), (x + th / 2, ya + th / 2), (x + th / 2, yb - th / 2), (x, yb), (x - th / 2, yb - th / 2), (x - th / 2, ya + th / 2)]

    segs = {"a": h(x0 + g, x1 - g, y0), "g": h(x0 + g, x1 - g, ym), "d": h(x0 + g, x1 - g, y1),
            "f": v(x0, y0 + g, ym - g), "b": v(x1, y0 + g, ym - g), "e": v(x0, ym + g, y1 - g), "c": v(x1, ym + g, y1 - g)}
    n = 14
    import math
    segs["dp"] = [(45.5 + 3.3 * math.cos(k * math.tau / n), 62.0 + 3.3 * math.sin(k * math.tau / n)) for k in range(n)]
    return {k: [((x + (35.0 - y) * 0.09) / 52.0, y / 70.0) for x, y in pts] for k, pts in segs.items()}


SEG_CHARS = {"0": "abcdef", "1": "bc", "2": "abged", "3": "abgcd", "4": "fgbc", "5": "afgcd", "6": "afgedc", "7": "abc",
             "8": "abcdefg", "9": "abfgcd", "C": "adef", "D": "bcdeg", "E": "adefg", "F": "aefg", "G": "acdef",
             "A": "abcefg", "B": "cdefg"}
