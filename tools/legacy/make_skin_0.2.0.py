#!/usr/bin/env python3
"""Writes the touch-screen skin of Riftz for standalone MPC, and offline previews of every page.

    python tools/make_skin.py <build/params.json> <skins dir> [--preview <dir>] [--screenshot <png>]

Everything is drawn here with Pillow (no stored art):

    <skins dir>/TUI.json        two pages: PEDAL (the upright stompbox you play) and BENT (the circuit-bent board)
    <skins dir>/Q-Links.json    which parameter each Q-Link knob drives on each page
    <skins dir>/*.png           backgrounds, the film-strip knob, the two buttons, the BENT art
    <preview dir>/*.png         each page at default settings, with its Q-Link frames (not shipped)

The look is GreasyCratez "true colors" done clean: graphite cards, bone print, red as the one accent, smooth black
knobs with a red arc. No textures. The motif is a small pocket watch with a hole through it (header, and large on the
right of the face). Q-Links are vertical columns of four, knobs above switches, the most used column on the left:

    HOLE  Halo, Destroy, Size, Freeze      TUBE  Nutrients, Tone, Tube X, Tube Y      OUT  Mix, Level, Spread, Tube

BENT (REV GC-34, toxic mint) is drawn by tools/bent_board.py (the family's shared board, identical to MoodRing's) from
tools/bent_spec.py; its Q-Links are two columns of four. tools/build_all.py writes <build/params.json> first.
"""

import argparse
import json
import math
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
SDK = os.path.abspath(os.environ.get("MPC_SDK") or os.path.join(PROJ, "..", ".."))
sys.path.insert(0, HERE)
sys.path.insert(1, os.path.join(SDK, "tools"))   # gen_ui (bent_board.tui_page builds its widgets with it)

from PIL import Image, ImageDraw, ImageFont  # noqa: E402

import bent_board  # noqa: E402  the BENT page: the family's shared board
import bent_spec   # noqa: E402  what is on Riftz's board (and its two-column layout)

FONT = os.path.join(HERE, "fonts", "BarlowSemiCondensed-SemiBold.ttf")
FONT_M = os.path.join(HERE, "fonts", "BarlowSemiCondensed-Medium.ttf")

BG = "ff141518"          # behind the panels
FOCUS = "ffffffff"       # focus ring
VALUE_COL = "ffeeece6"   # live value text (bone)
KNOB_FRAMES = 101
KNOB = 84                # film-strip frame size
BTN = (120, 108)         # footswitches and the toggle (name, LED / lever, all in one image)
GRAPHITE, CARD, EDGE = (20, 21, 24), (31, 32, 36), (58, 60, 66)
BONE, RED, DIM = (238, 236, 230), (226, 38, 43), (150, 149, 144)
MARGIN = 4


# --------------------------------------------------------------------------------------------
# JSON writing. The MPC reads keys in order and some objects carry two "version" keys, so the
# file is written by hand rather than with json.dump.
# --------------------------------------------------------------------------------------------

class Pairs(list):
    """An object written from (key, value) pairs, so a key can appear twice."""


def emit(obj, indent=0):
    pad, pad2 = " " * indent, " " * (indent + 1)
    if isinstance(obj, Pairs) or type(obj).__name__ == "Obj":   # gen_ui.Obj (from bent_board): ordered pairs
        items = list(obj)
    elif isinstance(obj, dict):
        items = list(obj.items())
    elif isinstance(obj, (list, tuple)):
        if not obj:
            return "[]"
        return "[\n" + ",\n".join(pad2 + emit(v, indent + 1) for v in obj) + "\n" + pad + "]"
    elif isinstance(obj, bool):
        return "true" if obj else "false"
    elif isinstance(obj, (int, float)):
        return repr(obj)
    else:
        return json.dumps(obj, ensure_ascii=False)
    if not items:
        return "{}"
    return "{\n" + ",\n".join(pad2 + json.dumps(k) + ": " + emit(v, indent + 1) for k, v in items) + "\n" + pad + "}"


def rect_str(r):
    return " ".join("%g" % v for v in r)


def bounds(r, focus="No", invalid="Show", when="Always"):
    return {"version": 1, "acceptsHWFocus": focus, "showWhenDataModelInvalid": invalid,
            "whenVisible": when, "boundsType": "Absolute", "bounds": rect_str(r)}


def entry(name, kind, data, r, remap=(), **kw):
    return {"version": 2,
            "componentData": {"version": 1, "name": name, "type": kind, "data": data},
            "handle remapping": {"version": 1, "map": [{"key": k, "value": v} for k, v in remap]},
            "bounds": bounds(r, **kw)}


def component(actions, children, colour="00000000"):
    side = {"version": 1, "colour": colour, "image": ""}
    return {"version": 2, "actions": actions,
            "backgroundData": {"version": 1, "focussed": dict(side), "unfocussed": dict(side)},
            "ignoreMousePresses": False, "disableCoarseDataWheel": False, "componentsData": children}


def action(on, handler, extra=""):
    return {"version": 1, "onAction": on, "handler": handler, "handleName": "Data", "additionalData": extra}


def focus_ring(w, h):
    return entry("focus", "Focus", {"version": 1, "backgroundColour": "14ffffff", "outlineColour": FOCUS,
                                    "backgroundInset": 2.0, "outlineThickness": 1.5}, (0, 0, w, h), when="WhenFocussed")


def value_label(colour, height):
    return {"version": 1,
            "textStyle": {"version": 1, "font": {"version": 1, "name": "Titillium Web", "style": "SemiBold", "height": float(height)},
                          "colour": colour, "justification": "horizontallyCentred verticallyCentred", "case": "Original"},
            "type": "Value", "handleName": "Data"}


def button(on, off, handle="Data", button_id=1, group=1):
    return {"version": 2, "onImage": on, "offImage": off, "buttonId": button_id, "numButtonsInGroup": group,
            "handleName": handle, "gestureBehaviour": "Instant"}


def overlay(kind, data_pairs, colour=BG):
    lost = {"version": 1, "onAction": "Focus Lost", "handler": "Focus Lost", "handleName": "Focus Lost", "additionalData": ""}
    data = Pairs([("version", data_pairs[0]), ("version", 1), ("actions", [lost])] + data_pairs[1:])
    comp = component([], [entry("overlay", kind, data, (0, 0, 1280, 800))], colour)
    comp["ignoreMousePresses"] = True
    return comp




# --------------------------------------------------------------------------------------------
# Drawing (Pillow, supersampled)
# --------------------------------------------------------------------------------------------

K = 2   # backgrounds are drawn at 2x and scaled down


def font(size, medium=False):
    return ImageFont.truetype(FONT_M if medium else FONT, int(round(size * K)))


def text(d, xy, s, size, fill, anchor="la", medium=False):
    d.text((xy[0] * K, xy[1] * K), s, font=font(size, medium), fill=fill, anchor=anchor)


def rrect(d, box, r, fill=None, outline=None, width=1.0):
    d.rounded_rectangle([v * K for v in box], radius=r * K, fill=fill, outline=outline, width=max(1, int(round(width * K))))


def ellipse(d, cx, cy, r, fill=None, outline=None, width=1.0):
    d.ellipse([(cx - r) * K, (cy - r) * K, (cx + r) * K, (cy + r) * K], fill=fill, outline=outline,
              width=max(1, int(round(width * K))))


def line(d, a, b, fill, width=1.0):
    d.line([a[0] * K, a[1] * K, b[0] * K, b[1] * K], fill=fill, width=max(1, int(round(width * K))))


def pocket_watch(d, cx, cy, R, hole_bg, body=(38, 39, 44)):
    """A pocket watch with a round hole through it (the motif). Coordinates in 1x units; `hole_bg` is what shows through."""
    ellipse(d, cx, cy - R * 1.2, R * 0.22, outline=BONE, width=R * 0.07)                      # bow
    d.rectangle([(cx - R * 0.13) * K, (cy - R * 1.04) * K, (cx + R * 0.13) * K, (cy - R * 0.92) * K], fill=DIM)   # crown
    ellipse(d, cx, cy, R, fill=body, outline=BONE, width=R * 0.07)                            # case
    ellipse(d, cx, cy, R * 0.86, outline=EDGE, width=max(1.0, R * 0.02))
    for i in range(12):                                                                       # ticks
        a = math.radians(i * 30 - 90)
        r0 = R * (0.70 if i % 3 == 0 else 0.76)
        line(d, (cx + math.cos(a) * r0, cy + math.sin(a) * r0), (cx + math.cos(a) * R * 0.82, cy + math.sin(a) * R * 0.82),
             RED if i == 0 else BONE, max(1.0, R * (0.045 if i % 3 == 0 else 0.025)))
    for ang, ln, w in ((-60, 0.46, 0.06), (35, 0.64, 0.045)):                                  # hands
        a = math.radians(ang)
        line(d, (cx, cy), (cx + math.cos(a) * R * ln, cy + math.sin(a) * R * ln), BONE, R * w)
    ellipse(d, cx, cy, R * 0.07, fill=RED)
    hx, hy, hr = cx + R * 0.46, cy + R * 0.40, R * 0.34                                       # the hole
    ellipse(d, hx, hy, hr, fill=hole_bg, outline=BONE, width=R * 0.07)
    ellipse(d, hx, hy, hr * 0.62, outline=RED, width=max(1.0, R * 0.025))


def new_page(h=628):
    im = Image.new("RGB", (1280 * K, h * K), GRAPHITE)
    return im, ImageDraw.Draw(im)


def finish(im):
    return im.resize((im.width // K, im.height // K), Image.LANCZOS)


def knob_strip():
    """KNOB_FRAMES frames stacked vertically: a smooth black knob, a bone pointer, a red arc round it."""
    S = 4
    n = 96 * S                                  # drawn on a 96 px frame, scaled to KNOB
    strip = Image.new("RGBA", (KNOB, KNOB * KNOB_FRAMES), (0, 0, 0, 0))
    c = n / 2
    for k in range(KNOB_FRAMES):
        v = k / (KNOB_FRAMES - 1)
        im = Image.new("RGBA", (n, n), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        ra = 43 * S
        box = [c - ra, c - ra, c + ra, c + ra]
        d.arc(box, 135, 405, fill=(62, 44, 46), width=5 * S)
        if v > 0.004:
            d.arc(box, 135, 135 + 270 * v, fill=RED, width=5 * S)
        rb = 35 * S                                                                 # the body, shaded from a top-left light
        for i in range(16):
            t = i / 15
            r = rb * (1 - t * 0.78)
            sh = 12 + int(36 * t)
            ox, oy = -t * 6 * S, -t * 7 * S
            d.ellipse([c - r + ox, c - r + oy, c + r + ox, c + r + oy], fill=(sh, sh + 1, sh + 5, 255))
        d.ellipse([c - rb, c - rb, c + rb, c + rb], outline=(70, 72, 78, 255), width=S)
        a = math.radians(135 + 270 * v)
        d.line([c + math.cos(a) * 11 * S, c + math.sin(a) * 11 * S, c + math.cos(a) * 29 * S, c + math.sin(a) * 29 * S],
               fill=BONE + (255,), width=int(3.4 * S))
        for e in (11, 29):
            d.ellipse([c + math.cos(a) * e * S - 1.7 * S, c + math.sin(a) * e * S - 1.7 * S,
                       c + math.cos(a) * e * S + 1.7 * S, c + math.sin(a) * e * S + 1.7 * S], fill=BONE + (255,))
        strip.paste(im.resize((KNOB, KNOB), Image.LANCZOS), (0, k * KNOB))
    return strip


def button_image(kind, label, on):
    """kind 'foot': chrome footswitch with an LED above it; 'toggle': a 2-way toggle lever (up = on). Name on top."""
    S = 4
    w, h = BTN
    im = Image.new("RGBA", (w * S, h * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    f = ImageFont.truetype(FONT, 18 * S)
    d.text((w * S / 2, 9 * S), label, font=f, fill=(BONE if on else DIM) + (255,), anchor="mm")
    cx = w * S / 2
    if kind == "foot":
        if on:
            for r, a in ((15, 40), (11, 90)):
                d.ellipse([cx - r * S, 30 * S - r * S, cx + r * S, 30 * S + r * S], fill=RED + (a,))
        d.ellipse([cx - 6 * S, 30 * S - 6 * S, cx + 6 * S, 30 * S + 6 * S], fill=(RED if on else (70, 40, 42)) + (255,),
                  outline=(10, 10, 12, 255), width=S)
        cy = 76 * S
        d.ellipse([cx - 36 * S, cy - 36 * S, cx + 36 * S, cy + 36 * S], fill=(16, 16, 18, 255))             # well
        for i in range(14):
            t = i / 13
            r = 33 * S * (1 - t * 0.72)
            g = 110 + int(110 * t) - (0 if on else 25)
            d.ellipse([cx - r - t * 3 * S, cy - r - t * 4 * S, cx + r - t * 3 * S, cy + r - t * 4 * S], fill=(g, g + 2, g + 6, 255))
        d.ellipse([cx - 33 * S, cy - 33 * S, cx + 33 * S, cy + 33 * S], outline=(60, 62, 68, 255), width=S)
    else:
        cy = 68 * S
        d.ellipse([cx - 24 * S, cy - 24 * S, cx + 24 * S, cy + 24 * S], fill=(120, 122, 128, 255), outline=(40, 40, 44, 255), width=2 * S)
        d.ellipse([cx - 15 * S, cy - 15 * S, cx + 15 * S, cy + 15 * S], fill=(26, 26, 30, 255))
        ty = cy - 36 * S if on else cy + 36 * S
        d.line([cx, cy, cx, ty], fill=(190, 192, 198, 255), width=9 * S)
        d.ellipse([cx - 9 * S, ty - 9 * S, cx + 9 * S, ty + 9 * S], fill=(BONE if on else (170, 168, 162)) + (255,), outline=(60, 60, 64, 255), width=S)
    return im.resize((w, h), Image.LANCZOS)


# --------------------------------------------------------------------------------------------
# The RIFT page: three cards of four, and the watch
# --------------------------------------------------------------------------------------------

# the pedal: three strips (columns) of controls, an outboard column beside it
PEDAL = (24, 24, 640, 596)          # x, y, w, h of the enclosure
COLS = (130, 344, 558)              # strip centres
ROW_Y = (116, 246, 376)             # the three knob rows; the footswitch row is at 504
CELL_W, CELL_H, FOOT_H = 200, 130, 108
STRIPS = [
    ["Halo", "Destroy", "Size", "Freeze"],
    ["Nutrients", "Tube X", "Tube Y", "Tube"],
    ["Mix", "Level", "Tone", "Engage"],
]
OUTBOARD = ["Spread"]
BUTTONS = {"Freeze": ("foot", "FREEZE"), "Engage": ("foot", "ENGAGE"), "Tube": ("toggle", "TUBE")}


def screw(d, x, y):
    ellipse(d, x, y, 9, fill=(52, 54, 60), outline=(96, 98, 104), width=1.5)
    line(d, (x - 6, y - 3), (x + 6, y + 3), (18, 18, 20), 2.0)


def jack(d, x, label):
    rrect(d, (x - 20, 6, x + 20, 30), 6, fill=(150, 152, 158), outline=(60, 62, 68), width=1.5)
    rrect(d, (x - 11, 12, x + 11, 30), 4, fill=(24, 24, 26))
    text(d, (x, 42), label, 13, DIM, anchor="mm", medium=True)


class Skin:
    def __init__(self, params):
        self.params = params["params"]
        self.index = {p["name"]: p["index"] for p in self.params}
        self.defs = {}

    def p(self, name):
        return self.params[self.index[name]]

    def definitions(self):
        defs = [{"key": k, "value": v} for k, v in self.defs.items()]
        defs.append({"key": "knob overlay", "value": overlay("KnobOverlay", [
            2, ("overlayType", "Knob With Header"), ("scaleType", "Linear"), ("polarityType", "Unipolar"),
            ("showMinusSign", True), ("handleName", "Data")])})
        defs.append({"key": "menu overlay", "value": overlay("MenuOverlay", [1, ("withNumbers", False), ("handleName", "Data")])})
        return defs


def touch_actions(double_click=True):
    acts = [action("Mouse Down", "Q-Link")]
    if double_click:
        acts.append(action("Double Click", "Show Overlay", "knob overlay"))
    acts.append(action("Enter Pressed", "Show Overlay", "knob overlay"))
    return acts


def face_page(skin):
    """Returns dict: background (PIL), entries, groups (Q-Link rects), columns (parameter names), mock (preview items)."""
    im, d = new_page()
    px, py, pw, ph = PEDAL
    jack(d, 120, "INPUT")
    jack(d, 344, "9V DC")
    jack(d, 568, "OUTPUT")
    rrect(d, (px, py, px + pw, py + ph), 34, fill=(34, 35, 39), outline=(78, 80, 86), width=3)
    rrect(d, (px + 8, py + 8, px + pw - 8, py + ph - 8), 28, outline=(22, 23, 26), width=1.5)
    for sx, sy in ((px + 26, py + 26), (px + pw - 26, py + 26), (px + 26, py + ph - 26), (px + pw - 26, py + ph - 26)):
        screw(d, sx, sy)
    text(d, (344, 74), "RIFTZ", 46, BONE, anchor="mm")
    pocket_watch(d, 218, 80, 17, (34, 35, 39))
    text(d, (344, 106), "GREASYCRATEZ", 14, DIM, anchor="mm", medium=True)
    entries = [entry("background", "Image", {"version": 2, "imageType": "Regular", "colour": "0", "image": "bg_pedal.png"}, (0, 0, 1280, 628))]
    mock, groups, columns = [], [], []

    def place(name, cell, i):
        par = skin.p(name)
        cx, cy, cw, ch = cell
        if name in BUTTONS:
            kind, label = BUTTONS[name]
            bx, by = (cw - BTN[0]) / 2, (ch - BTN[1]) / 2
            on, off = "btn_%s_on.png" % name.lower().replace(" ", ""), "btn_%s_off.png" % name.lower().replace(" ", "")
            comp = "btn_" + name.lower()
            skin.defs.setdefault(comp, component(touch_actions(False), [focus_ring(cw, ch), entry("button", "Button", button(on, off), (bx, by) + BTN)]))
            mock.append(dict(sprite=on if par["default"] >= 0.5 else off, r=[cx + bx, cy + by] + list(BTN)))
        else:
            kx, ky = (cw - KNOB) / 2, 24
            text(d, (cx + cw / 2, cy + 12), name.upper(), 19, BONE, anchor="mm")
            vr = (30, ky + KNOB - 1, cw - 60, 22)
            skin.defs.setdefault("knob_cell", component(touch_actions(), [
                focus_ring(cw, ch),
                entry("knob", "Knob", {"version": 2, "knobType": "FilmStrip", "filmStrip": "knob.png", "numFrames": KNOB_FRAMES,
                                       "invert": False, "handleName": "Data"}, (kx, ky, KNOB, KNOB)),
                entry("value", "Label", value_label(VALUE_COL, 21), vr)]))
            comp = "knob_cell"
            mock.append(dict(frame=round(par["default"] * (KNOB_FRAMES - 1)), r=[cx + kx, cy + ky, KNOB, KNOB]))
            mock.append(dict(text=par["display"], r=[cx + vr[0], cy + vr[1], vr[2], vr[3]]))
        entries.append(entry(name, comp, {"version": 1, "handleName": "Data"}, cell,
                             [("Data", "Parameter %d" % skin.index[name])], focus="Yes", invalid="Hide"))

    for c, names in zip(COLS, STRIPS):
        rects = []
        for i, name in enumerate(names):
            cell = (c - CELL_W / 2, ROW_Y[i] if i < 3 else 506, CELL_W, CELL_H if i < 3 else FOOT_H)
            rects.append(cell)
            place(name, cell, i)
        x0, y0 = min(r[0] for r in rects), min(r[1] for r in rects)
        x1, y1 = max(r[0] + r[2] for r in rects), max(r[1] + r[3] for r in rects)
        groups.append([x0 - MARGIN, y0 - MARGIN, x1 - x0 + 2 * MARGIN, y1 - y0 + 2 * MARGIN])
        columns.append(names)
    # the outboard panel beside the pedal: what the stompbox does not have on its face, and the watch
    rrect(d, (692, 24, 1256, 620), 20, fill=CARD, outline=EDGE)
    text(d, (712, 44), "OUTBOARD", 22, RED)
    text(d, (1236, 52), "NOT ON THE STOMPBOX", 14, DIM, anchor="rm", medium=True)
    line(d, (710, 68), (1238, 68), EDGE, 1.0)
    cell = (712, 84, CELL_W, CELL_H)
    place("Spread", cell, 0)
    groups.append([cell[0] - MARGIN, cell[1] - MARGIN, cell[2] + 2 * MARGIN, cell[3] + 2 * MARGIN])
    columns.append(OUTBOARD)
    pocket_watch(d, 1050, 360, 112, CARD)
    text(d, (1090, 560), "A HOLE IN TIME", 24, BONE, anchor="mm")
    text(d, (1090, 590), "CRATE-DUG FILTH \u2022 MADE FOR MPC", 14, DIM, anchor="mm", medium=True)
    return dict(bg=finish(im), entries=entries, groups=groups, columns=columns, mock=mock)


# --------------------------------------------------------------------------------------------
# Q-Links, BENT, writing
# --------------------------------------------------------------------------------------------

def qlink_map(skin, groups, direction="Column"):
    """groups[g][i] is the i-th control of the g-th bank of four (a column, top to bottom)."""
    out = {}
    for g in range(4):
        for i in range(4):
            name = groups[g][i] if g < len(groups) and i < len(groups[g]) else None
            q = (13 + g - 4 * i) if direction == "Column" else (13 - 4 * g + i)
            out[q] = skin.index[name] if name else -1
    return {"Q-Link %d" % q: out[q] for q in range(1, 17)}


def build(params_path):
    with open(params_path, encoding="utf-8") as fh:
        skin = Skin(json.load(fh))
    face = face_page(skin)
    tabs = [{"version": 1, "tabName": "PEDAL", "fnKeyIndex": 0, "fnKeySubIndex": 0,
             "componentDefinition": component([], face["entries"], BG),
             "qlinkBoundsData": [rect_str(g) for g in face["groups"]]}]
    replacements = []
    for p in skin.params:
        if p["kind"] == "bool":
            replacements.append({"key": "Parameter %d" % p["index"], "value": ["Off", "On"]})
        elif p["kind"] == "choice":
            replacements.append({"key": "Parameter %d" % p["index"], "value": list(p["choices"])})
    tui = {"pageData": {"version": 1,
                        "componentDefinitions": {"version": 2, "importFiles": [], "localComponentDefinitions": skin.definitions()},
                        "replacementStrings": replacements,
                        "info": {"version": 1, "type": "CompleteDescription"},
                        "tabs": tabs}}
    qlinks = {"version": 4, "info": {"version": 1, "type": "CompleteDescription"},
              "Screen Mode Q-Links": {"version": 4, "map": [
                  {"Tab": 1, "SubTab": 1, "Bank Direction": "Column", "Q-Links": qlink_map(skin, face["columns"])}]},
              "Program Mode Q-Links": qlink_map(skin, face["columns"])}
    return skin, face, tui, qlinks


def add_bent(skin, tui, qlinks):
    """The BENT tab (F2): the circuit-bent board, its eight controls, two Q-Link columns."""
    def H(name):
        return "Parameter %d" % skin.index[name]

    defs, children, rects = bent_board.tui_page(bent_spec.SPEC, H)
    for name, dd in defs.items():
        skin.defs.setdefault(name, dd)
    background = entry("background", "Image", {"version": 2, "imageType": "Regular", "colour": "0", "image": "bg_bent.png"},
                       (0, 0, 1280, 628))
    page = tui["pageData"]
    page["componentDefinitions"]["localComponentDefinitions"] = skin.definitions()
    page["tabs"].append({"version": 1, "tabName": "BENT", "fnKeyIndex": 1, "fnKeySubIndex": 0,
                         "componentDefinition": component([], [background] + children, BG),
                         "qlinkBoundsData": rects})
    qlinks["Screen Mode Q-Links"]["map"].append(
        {"Tab": 2, "SubTab": 1, "Bank Direction": "Column",
         "Q-Links": qlink_map(skin, bent_spec.qlink_columns(bent_spec.SPEC), "Column")})


def bent_images():
    images = {"bg_bent.png": bent_board.render_page(bent_spec.SPEC)}
    images.update(bent_board.make_assets(bent_spec.SPEC))
    return images


def write_skin(tui, qlinks, images, out):
    if os.path.isdir(out):
        shutil.rmtree(out)
    os.makedirs(out)
    with open(os.path.join(out, "TUI.json"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(emit(tui) + "\n")
    with open(os.path.join(out, "Q-Links.json"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(emit(qlinks) + "\n")
    for f, im in sorted(images.items()):
        im.save(os.path.join(out, f), optimize=True)
    tabs = tui["pageData"]["tabs"]
    controls = sum(len(t["componentDefinition"]["componentsData"]) - 1 for t in tabs)
    print("skin: %d controls on %d tabs, %d images -> %s" % (controls, len(tabs), len(images), out))


def render_face(face, knob, buttons):
    im = face["bg"].convert("RGBA")
    dr = ImageDraw.Draw(im, "RGBA")
    f = ImageFont.truetype(FONT, 25)
    for m in face["mock"]:
        x, y, w, h = m["r"]
        if "frame" in m:
            im.alpha_composite(knob.crop((0, m["frame"] * KNOB, KNOB, (m["frame"] + 1) * KNOB)), (int(round(x)), int(round(y))))
        elif "sprite" in m:
            im.alpha_composite(buttons[m["sprite"]], (int(round(x)), int(round(y))))
        else:
            dr.text((x + w / 2, y + h / 2), m["text"], font=f, fill=BONE, anchor="mm")
    for g in face["groups"]:
        x, y, w, h = g
        dr.rounded_rectangle([x, y, x + w, y + h], radius=8, outline=(255, 162, 26, 255), width=3)
    return im


def render_bent(bent):
    im = bent_board.page_with_widgets(bent["bg_bent.png"], bent_spec.SPEC, bent, bent_spec.DEMO)
    draw = ImageDraw.Draw(im)
    for r in bent_spec._qlink_rects():
        x, y, w, h = (float(v) for v in r.split())
        draw.rounded_rectangle([x, y, x + w, y + h], radius=8, outline=(255, 162, 26, 255), width=3)
    return im


def main():
    ap = argparse.ArgumentParser(description="Write the skin of Riftz.")
    ap.add_argument("params", help="build/params.json (host_sim dump)")
    ap.add_argument("out", help="skins folder to write (TUI.json, Q-Links.json, images)")
    ap.add_argument("--preview", help="folder for the page previews")
    ap.add_argument("--screenshot", help="1280 x 640 catalog screenshot of the RIFT page")
    a = ap.parse_args()
    if not os.path.isfile(a.params):
        sys.exit("make_skin: %s is missing (run python tools/build_all.py)" % a.params)

    skin, face, tui, qlinks = build(a.params)
    add_bent(skin, tui, qlinks)
    bent = bent_images()
    knob = knob_strip()
    buttons = {}
    for nm, (kind, label) in (("freeze", ("foot", "FREEZE")), ("engage", ("foot", "ENGAGE")), ("tube", ("toggle", "TUBE"))):
        for state in ("on", "off"):
            buttons["btn_%s_%s.png" % (nm, state)] = button_image(kind, label, state == "on")
    images = {"bg_pedal.png": face["bg"].convert("RGB"), "knob.png": knob}
    images.update(buttons)
    for f in bent:
        if f in images:
            sys.exit("make_skin: BENT image %s clashes" % f)
    images.update(bent)
    write_skin(tui, qlinks, images, a.out)

    if a.preview or a.screenshot:
        rift = render_face(face, knob, buttons)
        if a.preview:
            os.makedirs(a.preview, exist_ok=True)
            rift.convert("RGB").save(os.path.join(a.preview, "Riftz - PEDAL.png"))
            render_bent(bent).convert("RGB").save(os.path.join(a.preview, "Riftz - BENT.png"))
            print("previews -> %s" % a.preview)
        if a.screenshot:
            shot = Image.new("RGB", (1280, 640), tuple(int(BG[i:i + 2], 16) for i in (2, 4, 6)))
            shot.paste(rift.convert("RGB"), (0, 6))
            os.makedirs(os.path.dirname(os.path.abspath(a.screenshot)), exist_ok=True)
            shot.save(a.screenshot)
            print("screenshot -> %s" % a.screenshot)


if __name__ == "__main__":
    main()
