#!/usr/bin/env python3
"""Riftz skin (0.2.1, gothic Y2K futurism): the Freakshow wave's shared kit (tools/fs_y2k.py) fed this plugin's SPEC.

PEDAL  the pedal upright on the left (deep teal translucent plastic, blue chrome rim, three lancet strips), the OUTBOARD window on
       the right (the holed pocket watch on its CRT). Q-Link columns, top to bottom:
         A  SIZE, HALO, ENGAGE (footswitch)
         B  DESTROY, MIX, TUBE (2-way lever)
         C  NUTRIENTS, TONE, FREEZE (footswitch)
         D  TUBE X, TUBE Y, SPREAD, LEVEL         (outboard window)
BENT   the circuit-bent board (tools/bent_board.py + tools/bent_spec.py), unchanged.

The 0.2.0 skin script is kept in tools/legacy/ for reference.
Usage:  make_skin.py <build/params.json> <out skins dir> [--preview <dir>] [--screenshot <png>]
"""
import fs_y2k

SPEC = dict(
    product="Riftz",
    params=["Level", "Size", "Halo", "Destroy", "Nutrients", "Tube X", "Tube Y", "Freeze", "Mix", "Spread", "Tone",
            "Tube", "Xtal", "Finger", "Wormhole", "Mirror", "Runaway", "Splice", "Rail", "Bend", "Engage"],
    choices={"Rail": ["15V", "9V", "Starve"]},
    bools=["Freeze", "Tube", "Bend", "Engage"],
    paint=(8, 44, 36),                  # deep teal
    accent=(70, 255, 172),              # toxic mint
    mascot="watch",
    wordmark="Riftz",
    word_w=270,
    tagline="GRANULAR TIME HOLE",
    rev="GC-34",
    face=[dict(knobs=["Size", "Halo"], foot="Engage"),
          dict(knobs=["Destroy", "Mix"], toggle="Tube"),
          dict(knobs=["Nutrients", "Tone"], foot="Freeze")],
    legends={"Tube": ["CLEAN", "TUBE"]},
    labels={"Engage": "ENGAGE", "Freeze": "FREEZE", "Nutrients": "NUTRIENT", "Tube X": "TUBE X", "Tube Y": "TUBE Y"},
    outboard=dict(title="TIMEHOLE.EXE", crt_h=150, gap=4,
                  display=dict(kind="art", caption="> HOLE IN TIME: OPEN"),
                  columns=[dict(label="TUBE / OUT", items=["Tube X", "Tube Y", "Spread", "Level"])]),
    status_l="GC-34 // CRATE-DUG FILTH",
    demo={"Engage": 1, "Freeze": 0, "Tube": 1},
)

if __name__ == "__main__":
    fs_y2k.run(SPEC)
