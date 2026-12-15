"""Riftz face geometry, shared by the painter (face_paint.py) and the 3D bake (render_pedal.py). No dependencies.

Face units: 360 wide x 620 tall, origin top left. Our own layout (the freak-lab stompbox of the 0.2 and 0.3 skins, now
a 3D box): the Greasy.wtf mark and the RIFTZ wordmark, a mint panel with six knobs in two rows (SIZE is the big one),
the TUBE 2-way toggle, a picture window with the holed pocket watch, and two footswitches (ENGAGE, FREEZE) each with a lamp.
Model space (Blender): inches, x to the right, y to the back (top of the pedal), z up, origin under the box's centre.
"""
FW, FH = 360, 620
PED_W = 2.90                         # inches across
PED_L = PED_W * FH / FW              # 4.99 long
PED_H = 1.40                         # box height
UNIT = PED_W / FW                    # inches per face unit

COLS = (70, 180, 290)
ROWS = (176, 276)
KNOB_R = 27                          # face units (the cap's widest radius)
HERO_R = 33                          # SIZE, the big dial
# name -> (u, v); columns are the Q-Link columns A, B, C
KNOBS = {"Size": (COLS[0], ROWS[0]), "Halo": (COLS[0], ROWS[1]),
         "Destroy": (COLS[1], ROWS[0]), "Mix": (COLS[1], ROWS[1]),
         "Nutrients": (COLS[2], ROWS[0]), "Tone": (COLS[2], ROWS[1])}
RADIUS = {"Size": HERO_R}
CAPS = {"Size": "red", "Halo": "black", "Destroy": "red", "Mix": "red", "Nutrients": "yellow", "Tone": "yellow"}
PANEL = (28, 122, 332, 336)          # the mint panel behind the knobs: x0, y0, x1, y1
TOGGLE = (96, 368)                   # TUBE: up = tube in, down = clean
PLAQUE = (280, 368)                  # a printed tag
WINDOW = (26, 408, 334, 472)         # the picture window: x0, y0, x1, y1
FS = {"Engage": (95, 556), "Freeze": (265, 556)}      # the footswitches
LED = {"Engage": (95, 495), "Freeze": (265, 495)}     # their lamps
LED_R = 6.4
WORD_BASE, WORD_XH = 90, 40          # wordmark baseline and cap height
JACK_V = 340                         # the side jacks, face units from the top


def model_xy(u, v):
    """Face units -> model x, y."""
    return (u - FW / 2.0) * UNIT, (FH / 2.0 - v) * UNIT
