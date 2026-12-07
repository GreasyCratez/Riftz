"""bent_spec.py - Riftz's BENT page: what goes on the toxic-mint board (drawn by tools/bent_board.py, the family's
shared board; this file only says what is on this plugin's board).

The board is the time hole itself: U1 is the 2 s capture RAM, U2 the grain engine, U3 the window ROM, V1 a little glass
tube, and Y1 the capture clock. Somebody has been at it with a soldering iron and a finger. The bends:
  XTAL      a pot across the capture crystal Y1                       -> the input is held for up to 21 samples
                                                                         before it is written (aliasing, lo-fi)
  FINGER    a finger on the timing cap C3                             -> every grain's speed wobbles
  WORMHOLE  a bodge wire on the RAM address lines                     -> grains start anywhere in the 2 seconds
  MIRROR    the DIR pin of the grain engine shorted to a noise line   -> grains flip direction at random
  RUNAWAY   the feedback trimmer VR1 wound past its stop             -> regeneration gain up to 1.5 (soft clipped)
  SPLICE    a razor across the window ROM U3                          -> grain windows go square: splice clicks
  RAIL      the supply: 15V stock / 9V (tube driven harder) / STARVE (harder still, grains drop out)
  BEND      the toggle that switches all of it in (down = the stock effect)
Toxic mint solder mask, a pocket watch with a hole through it in the copper, REV GC-34. The mint mask and the watch
are registered here, not in bent_board.py, so that file stays identical in every plugin (MoodRing's copy is the
master).

Q-Links in COLUMNS (the house direction, 2026-12-05). The master bent_board.py still draws two rows of four panels;
this file registers a two-column layout at run time (the way The Lost Hertz does), so bent_board.py stays byte-identical:
  left column  (Q-Link bank 1, spec "top")     Xtal, Finger, Wormhole, Mirror     (the four big bends)
  right column (Q-Link bank 2, spec "bottom")  Runaway, Splice, Rail, BEND        (BEND last, bottom right)
"""

import math

import bent_board as bb

# ---- toxic mint solder mask and the watch (added to the shared board's tables at import) ---------------------------
bb.MASKS.setdefault("mint", dict(sub=(6, 40, 30), pour=(16, 112, 86), hi=(24, 134, 104), hi2=(52, 170, 134),
                                 hatch=(46, 164, 128), panel=(5, 24, 19), line=(214, 244, 232), dim=(188, 236, 218),
                                 edge=(4, 28, 22), bevel=(40, 142, 112)))

_mascot_mask = bb.mascot_mask


def _watch_mask(kind, x, y, s=1.0):
    """A pocket watch with a round hole through it (Riftz's mascot). Drawn in a 220 x 190 box."""
    if kind != "watch":
        return _mascot_mask(kind, x, y, s)
    from PIL import Image, ImageDraw
    m = Image.new("L", (bb.W * bb.K, bb.H * bb.K), 0)
    d = ImageDraw.Draw(m)
    extras, dots = [], []

    def T(px, py):
        return (x + px * s, y + py * s)

    def ell(cx, cy, rx, ry, fill=255):
        ax, ay = T(cx, cy)
        bb._ell(d, ax, ay, rx * s, ry * s, fill)

    def rect(x0, y0, x1, y1, fill=255):
        (ax, ay), (bx, by) = T(x0, y0), T(x1, y1)
        d.rectangle([bb.P(ax), bb.P(ay), bb.P(bx), bb.P(by)], fill=fill)

    ell(110, 28, 22, 22); ell(110, 28, 12, 12, 0)                    # the bow
    rect(98, 44, 122, 58)                                            # the crown
    ell(110, 122, 82, 82)                                            # the case
    ell(110, 122, 70, 70, 0)                                         # the dial (cut out, ticks in gold)
    ell(110, 122, 6, 6)                                              # the arbor
    ell(160, 152, 30, 30, 0)                                         # the hole, right through the case
    for i in range(12):                                              # ticks
        a = math.radians(i * 30 - 90)
        r0 = 56 if i % 3 == 0 else 61
        extras.append(([T(110 + math.cos(a) * r0, 122 + math.sin(a) * r0), T(110 + math.cos(a) * 66, 122 + math.sin(a) * 66)], 2.0))
    extras.append(([T(110, 122), T(92, 82)], 3.0))                   # hands
    extras.append(([T(110, 122), T(134, 134)], 3.0))
    for k in range(5):                                               # what falls out of the hole
        dots.append((T(160 + (k - 2) * 7, 196 + k * 4)[0], T(160 + (k - 2) * 7, 196 + k * 4)[1], (3.4 - k * 0.5) * s))
    return m, extras, dots


bb.mascot_mask = _watch_mask

# ---- the two-column layout (registered into the shared board at import) --------------------------------------
COL_X = (40, 962)                 # left / right column of panels
ROW_Y = (44, 186, 328, 470)       # the four panels of a column, top to bottom


def _slot_box(row, col):
    """row 0 = the left column (spec "top"), row 1 = the right column (spec "bottom"); col = place, top to bottom."""
    return COL_X[row], ROW_Y[col], bb.SLOT_W, bb.SLOT_H


def _qlink_rects():
    """One tall rectangle per Q-Link bank (each column of four panels)."""
    return ["%d %d %d %d" % (x - 6, ROW_Y[0] - 6, bb.SLOT_W + 12, ROW_Y[3] + bb.SLOT_H - ROW_Y[0] + 12) for x in COL_X]


bb.slot_box = _slot_box
bb.qlink_rects = _qlink_rects
bb.SLOT_X = list(COL_X)           # the via stitching along the top and bottom edges skips these x ranges


def qlink_columns(spec):
    """The two Q-Link banks as columns, top to bottom (parameter names)."""
    return [[c["param"] for c in spec["top"]], [c["param"] for c in spec["bottom"]]]


LPAD = bb.SLOT_W + 14             # left column: gold pads at x = 332, 14 px under each panel
RPAD = -14                        # right column: x = 948, 14 px over each panel


def lpad(k):
    return (COL_X[0] + LPAD, ROW_Y[k] + bb.SLOT_H + 14)


def rpad(k):
    return (COL_X[1] + RPAD, ROW_Y[k] - 14)


# ---- the parts -------------------------------------------------------------------------------------------------
U1 = (478, 112)          # capture RAM (WORMHOLE: the address lines)
U2 = (790, 112)          # grain engine (MIRROR: the DIR pin)
U3 = (790, 292)          # window ROM (SPLICE)
V1 = (584, 420)          # the glass tube
Y1 = (418, 240)          # capture crystal (XTAL)
C3 = (610, 262)          # timing cap (FINGER: two body contacts)
VR1 = (890, 410)         # feedback trimmer (RUNAWAY)
U4 = (470, 392)          # noise source (MIRROR)
HDR = ((590, 232), (640, 232))   # the body contacts by C3


def glass_tube(d, x, y):
    """A little glass valve from above: envelope, plates, a glow, the pins."""
    d.ellipse([bb.P(x - 50), bb.P(y - 50), bb.P(x + 50), bb.P(y + 50)], fill=(18, 40, 34), outline=(150, 210, 190), width=bb.PW(2))
    d.ellipse([bb.P(x - 42), bb.P(y - 42), bb.P(x + 42), bb.P(y + 42)], outline=(70, 120, 104), width=bb.PW(1))
    d.rounded_rectangle([bb.P(x - 18), bb.P(y - 28), bb.P(x + 18), bb.P(y + 28)], radius=bb.P(6), outline=(190, 196, 192), width=bb.PW(2))
    d.line(bb.pts([(x, y - 28), (x, y + 28)]), fill=(190, 196, 192), width=bb.PW(2))
    d.ellipse([bb.P(x - 5), bb.P(y - 5), bb.P(x + 5), bb.P(y + 5)], fill=(255, 150, 60))
    for k in range(9):
        a = math.radians(k * 40 + 20)
        d.ellipse([bb.P(x + math.cos(a) * 62 - 4), bb.P(y + math.sin(a) * 62 - 4), bb.P(x + math.cos(a) * 62 + 4), bb.P(y + math.sin(a) * 62 + 4)],
                  fill=bb.GOLD, outline=bb.GOLD_LO, width=bb.PW(1))


def parts(d, lyr):
    _ = lyr
    bb.dip(d, U1[0], U1[1], 28, 196, 56, ["62256", "HOLE RAM 2s"], print_size=14)
    bb.silk_text(d, (U1[0] - 98, U1[1] - 72), "U1  A0-A14  2 SEC", 13)
    bb.dip(d, U2[0], U2[1], 40, 236, 62, ["GRAINX8", "8 HANN GRAINS"], print_size=15)
    bb.silk_text(d, (U2[0] - 118, U2[1] + 54), "U2  DIR  RATE", 13)
    bb.dip(d, U3[0], U3[1], 28, 196, 56, ["27C256", "HANN ROM"], print_size=14)
    bb.silk_text(d, (U3[0] - 98, U3[1] + 44), "U3  WINDOW", 13)
    bb.crystal(d, Y1[0], Y1[1], "48.000")
    bb.silk_text(d, (Y1[0] - 34, Y1[1] + 18), "Y1 CAPTURE", 13)
    bb.film_box(d, C3[0], C3[1], 46, 20, "C3 100n")
    for x, y in HDR:
        bb.body_contact(d, x, y)
    bb.dip(d, U4[0], U4[1], 14, 110, 46, ["74HC14", "NOISE"], print_size=12)
    glass_tube(d, V1[0], V1[1])
    bb.silk_text(d, (V1[0] - 30, V1[1] + 76), "V1  12AX7", 13)
    bb.trimpot(d, VR1[0], VR1[1], 26, 30)
    bb.silk_text(d, (VR1[0] - 34, VR1[1] - 36), "VR1 REGEN", 13)
    bb.electrolytic(d, 402, 330, 15, "C4 47u")
    bb.resistor(d, 700, 776, 408)
    bb.silk_text(d, (712, 420), "R7", 13)


SPEC = dict(
    mask="mint",
    title="RIFTZ",
    rev="REV GC-34",
    mascot=("watch", 640, 410, 0.62),
    seed=34,
    top=[
        dict(kind="knob", param="Xtal", name="Xtal", pad_dx=LPAD, to=(Y1[0] - 24, Y1[1]),
             path=bb.route_hv(lpad(0), (Y1[0] - 24, Y1[1]))),
        dict(kind="knob", param="Finger", name="Finger", pad_dx=LPAD, to=HDR[0],
             path=[lpad(1), (372, lpad(1)[1]), (388, lpad(1)[1] - 16), (388, 226), (404, 210), (560, 210),
                   (HDR[0][0], 222), HDR[0]]),
        dict(kind="knob", param="Wormhole", name="Wormhole", pad_dx=LPAD, to=(U1[0] - 40, U1[1] + 43),
             path=[lpad(2), (372, lpad(2)[1]), (388, lpad(2)[1] - 16), (388, 176), (404, 160), (U1[0] - 40, 160),
                   (U1[0] - 40, U1[1] + 43)]),
        dict(kind="knob", param="Mirror", name="Mirror", pad_dx=LPAD, to=(U4[0] - 30, U4[1] + 23),
             path=bb.route_hv(lpad(3), (U4[0] - 30, U4[1] + 23))),
    ],
    bottom=[
        dict(kind="knob", param="Runaway", name="Runaway", pad_dx=RPAD, to=(VR1[0], VR1[1] - 13),
             path=[rpad(0), (930, rpad(0)[1]), (930, 300), (914, 316), (VR1[0] + 10, 316), (VR1[0], VR1[1] - 13)]),
        dict(kind="knob", param="Splice", name="Splice", pad_dx=RPAD, to=(U3[0] + 60, U3[1] + 36),
             path=[rpad(1), (U3[0] + 90, rpad(1)[1]), (U3[0] + 74, rpad(1)[1] - 16), (U3[0] + 60, U3[1] + 36)]),
        dict(kind="seg", param="Rail", name="Rail", options=["15V", "9V", "STRV"]),
        dict(kind="toggle", param="Bend", name="BEND"),
    ],
    traces=[
        [(U1[0] + 108, U1[1] - 12), (U2[0] - 128, U2[1] - 12)],                  # RAM <-> grain engine bus
        [(U1[0] + 108, U1[1] + 2), (U2[0] - 128, U2[1] + 2)],
        [(U1[0] + 108, U1[1] + 16), (U2[0] - 128, U2[1] + 16)],
        [(U3[0] - 108, U3[1] - 6), (686, U3[1] - 6), (702, U3[1] - 22), (702, U2[1] + 50)],   # ROM -> grain engine
        [(U2[0] + 128, U2[1]), (930, U2[1]), (946, U2[1] + 16), (946, 200)],      # grain engine -> out
        [(V1[0] + 50, V1[1] - 10), (700, V1[1] - 10), (716, V1[1] - 26), (716, 330)],    # tube -> feedback
        [(VR1[0] - 14, VR1[1]), (V1[0] + 52, V1[1] + 10)],
    ],
    parts=parts,
    tape=[(520, 330, 58, 15, 32, 5), (700, 470, 48, 13, -24, 6), (860, 480, 38, 12, 68, 7)],
    wires=[
        ((U1[0] - 46, U1[1] + 36), (U1[0] - 56, 164), (U1[0] + 26, 170), (U1[0] + 38, U1[1] + 36), (240, 200, 40)),   # WORMHOLE: A3 -> A9
        ((HDR[1][0], HDR[1][1] - 10), (650, 200), (680, 180), (U2[0] - 70, U2[1] + 36), (236, 236, 236)),
        ((VR1[0] - 10, VR1[1] + 10), (850, 450), (780, 470), (V1[0] + 40, V1[1] + 36), (60, 160, 236)),
    ],
    leads=[((U2[0] - 60, U2[1] + 43), (U4[0] + 30, U4[1] - 23), 90, 200, (220, 40, 40), 60)],     # MIRROR: DIR to a noise line
    glue=[(U3[0] + 44, U3[1] + 30, 16, 11)],
    kapton=[(U1[0] + 70, U1[1] - 44, 40, 16, -14, 21)],
    sticker=(800, 500),
    notes=[
        (420, 200, "pot the clock", 19, -3),
        (570, 200, "finger on it", 19, 3),
        (400, 160, "jump the lines", 19, -4),
        (700, 214, "flip it", 19, 4),
        (770, 224, "past the stop", 18, 6),
        (850, 262, "razor", 18, -3),
        (520, 330, "starve it", 18, -4),
        (872, 586, "kill it", 20, -5),
    ],
    arrows=[[(844, 500), (900, 470), (946, 440)], [(918, 600), (938, 598), (954, 586)]],
    skulls=[(436, 300, 10)],
    stars=[(360, 300), (940, 520)],
    tag=(400, 452),
    legend=(360, 524),
)

PRODUCT = "Riftz"
DEMO = {"Xtal": (0.3, "30 %"), "Finger": (0.2, "20 %"), "Wormhole": (0.55, "55 %"), "Mirror": (0.0, "Off"),
        "Runaway": (0.4, "40 %"), "Splice": (0.35, "35 %"), "Rail": (1, ""), "Bend": (1, "")}
