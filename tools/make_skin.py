#!/usr/bin/env python3
"""Riftz skin (0.3.0, freak lab hardware): the Freakshow wave's shared kit (tools/fs_lab.py + tools/fs_art.py)
and its BENT page kit (tools/fs_bent.py), fed this plugin's SPEC.

PEDAL  the main unit on the left (cream box, mint panel, the holed pocket watch in the picture window),
       the side module on the right (the watch on its monitor, bar faders, tentacles from the hole in time).
       Q-Link columns, top to bottom:
         A  SIZE (hero dial), HALO, ENGAGE (key)
         B  DESTROY, MIX, TUBE (2-way slide switch)
         C  NUTRIENT, TONE, FREEZE (key)
         D  TUBE X, TUBE Y, SPREAD, LEVEL (side module, bar faders)
BENT   the mod bay (tools/fs_bent.py): the lid off, six bend knobs with label-maker notes, and the patch module.
       Q-Link columns, top to bottom:
         A  XTAL, FINGER, WORMHOLE
         B  MIRROR, RUNAWAY, SPLICE
         C  RAIL (3-way slide switch), PATCH (the cable: NORM / PRE / CROSS), BEND (the master, bottom right)

Older skin scripts are kept in tools/legacy/ for reference.
Usage:  make_skin.py <build/params.json> <out skins dir> [--preview <dir>] [--screenshot <png>]
"""
import fs_lab

SPEC = dict(
    product="Riftz",
    params=["Level", "Size", "Halo", "Destroy", "Nutrients", "Tube X", "Tube Y", "Freeze", "Mix", "Spread", "Tone",
            "Tube", "Xtal", "Finger", "Wormhole", "Mirror", "Runaway", "Splice", "Rail", "Bend", "Engage", "Patch"],
    choices={"Rail": ["15V", "9V", "Starve"], "Patch": ["Norm", "Pre", "Cross"]},
    bools=["Freeze", "Tube", "Bend", "Engage"],
    theme=dict(body=(230, 226, 210), bezel=(34, 40, 38), panel=(124, 214, 188), module=(152, 160, 142), hood=(32, 36, 34),
               lcd=(120, 255, 200), streaks=[(255, 80, 160), (90, 255, 200)], lamp=(255, 70, 60), lamps={"Freeze": (110, 220, 255)},
               icons="dots",
               knobs=[((44, 40, 42), (232, 226, 208)), ((44, 40, 42), (214, 70, 60)), ((44, 40, 42), (240, 196, 70))],
               hero=((236, 230, 212), (214, 70, 60)), crt=(200, 236, 216),
               creature=("tentacle", [(110, 196, 160), (250, 214, 200)])),
    mascot="watch",
    wordmark="Riftz",
    tagline="GRANULAR TIME HOLE",
    bent=dict(
        rev="GC-34",
        cols=[["Xtal", "Finger", "Wormhole"], ["Mirror", "Runaway", "Splice"]],
        notes={"Xtal": "POT THE CLOCK", "Finger": "FINGER ON IT", "Wormhole": "JUMP THE LINES", "Mirror": "FLIP IT", "Runaway": "PAST THE STOP", "Splice": "RAZOR"},
        switch=dict(param="Rail", options=["15V", "9V", "STRV"], note="STARVE IT"),
        patch=dict(param="Patch", options=["NORM", "PRE", "CROSS"], jacks=[("TUBE", "HOLE"), ("L", "R")], note="TIME LOOP",
                   screens=[
                       dict(chain=["IN", "HOLE", "GRAINS", "TUBE", "OUT"], arcs=[("TUBE", "HOLE", "FB")], text=["STOCK", "WIRING"]),
                       dict(chain=["IN", "TUBE*", "HOLE", "GRAINS", "OUT"], arcs=[("GRAINS", "HOLE", "FB")], text=["TUBE", "BEFORE", "THE HOLE", "(TUBE ON)"]),
                       dict(chain=["IN", "HOLE", "GRAINS", "TUBE", "OUT"], arcs=[("TUBE", "HOLE", "L/R", "hot")], text=["FEEDBACK", "CROSSES", "L <-> R", "(NEEDS", "NUTRIENT)"])]),
        bend="Bend", bend_note="KILL IT", tank="FROM THE HOLE"),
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
    fs_lab.run(SPEC)
