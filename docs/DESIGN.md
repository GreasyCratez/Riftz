# Riftz design notes

* Capture: stereo circular buffer, 2 s, allocated once for up to 96 kHz in the constructor. Freeze stops the write.
* Grains: fixed pool of 8, Hann table (1024 + lerp), linear-interpolated reads, rate fixed per grain. Spawn interval
  = size / overlap, overlap 2..8 from Halo, gain 1/sqrt(overlap/2). Start lag = size/2 + 5 ms + scatter (Halo^2).
  Every trip is clamped to stay inside the written part of the buffer.
* Destroy curve: `riftzp::destroyOf` (forward 1 -> 0.3x, through a stop to -1x, then a stutter that anchors grain
  starts to a held spot while the rate climbs from -1 to +1).
* Tube: u = g x + bias, y = f(u) - f(bias), f = u/(1+|u|), scaled to unity small-signal gain, 20 Hz DC block.
* Regeneration: gain 1-(1-n)^2 (the loop is short, so it must reach 1), one-pole LP, cubic soft clip (limit 2/3).
* Output ceiling: knee above 0.9, asymptote below 1.0.
* BENT bends are my own inventions for this circuit. Each has its own RNG (`rngB_`); the stock RNG draws three numbers
  per grain whatever the bends do, so Bend Off / zero bends stay bit-identical (tested).
* Skin (0.4.0): the PEDAL page is a baked 3D plate (`tools/render_pedal.py`, Blender, from the print of `tools/face_paint.py` and the positions of `tools/face_geom.py`; results checked in under `tools/chassis/`) with live parts and the Q-Link control deck drawn by `tools/make_skin.py`. BENT is the shared mod bay (`tools/fs_bent.py`, `fs_lab.py`, `fs_art.py`). Q-Links.json is byte-identical to 0.3.2. 0.4.1: pedal and deck lie on a baked butcher-block desk (`tools/desk_wood.py`, `render_pedal.py -- --desk`).
