// riftz_params.h - Riftz's parameter list and the value curves shared by the plugin and the DSP tests.
//
// SPDX-License-Identifier: MIT
//
// PARAMETER ORDER IS FROZEN once released (saved projects, the skin, Q-Links and the MPC Sample Knob FX mapping depend
// on it). Only ever append.

#pragma once

#include <cmath>

namespace riftzp {

enum P
{
    kLevel,                                   // 0: output level (the host nudges parameter 0 on every load: harmless)
    kSize, kHalo, kDestroy, kNutrients,       // the hole: grain length, spray, time destruction, regeneration
    kTubeX, kTubeY, kFreeze, kMix,            // the tube (drive, even <-> odd), the hold button, dry / wet
    kSpread, kTone, kTube,                    // secondary: stereo spread, feedback tone, tube in / out
    // BENT page: circuit bends, all inert while Bend is down
    kBXtal, kBFinger, kBWorm, kBMirror, kBRun, kBSplice, kBRail, kBend,
    kEngage,                                  // 20: footswitch, Off = true bypass (added in 0.2.0)
    kBPatch,                                  // 21: BENT re-patch: Norm / Pre / Cross (only while Bend is up)
    kNumParams
};

// LEVEL: 0.75 = unity, the top is +5 dB
inline float levelGain(float v) { const float k = v / 0.75f; return k * k; }
// SIZE: 20 ms .. 400 ms, exponential
inline float sizeMs(float v) { return 20.0f * std::pow(20.0f, v); }
// TONE: the feedback lowpass, 600 Hz .. 12 kHz
inline float toneHz(float v) { return 600.0f * std::pow(20.0f, v); }

// DESTROY: time destruction of the grains' read speed.
//   0 .. 0.35   forward, slowing from 1.0x to 0.3x
//   0.35 .. 0.7 slowed further, through a stop, to reversed at -1.0x
//   0.7 .. 1    frozen stutter: grains start from a held spot (the more, the more held) and play back from reverse
//               through a stall to forward again
struct Destroy { float rate; float stutter; };
inline Destroy destroyOf(float d)
{
    d = d < 0.0f ? 0.0f : (d > 1.0f ? 1.0f : d);
    Destroy r;
    if (d < 0.35f) { r.rate = std::pow(0.3f, d / 0.35f); r.stutter = 0.0f; }
    else if (d < 0.7f) { r.rate = 0.3f - 1.3f * ((d - 0.35f) / 0.35f); r.stutter = 0.0f; }
    else { const float s = (d - 0.7f) / 0.3f; r.rate = -1.0f + 2.0f * s; r.stutter = s; }
    return r;
}

// default values, in parameter order (floats 0..1; Freeze off, Tube on, Rail 15V, Bend off)
constexpr float kDefaults[kNumParams] = {
    0.75f, 0.5f, 0.3f, 0.0f, 0.25f, 0.2f, 0.3f, 0.0f, 0.5f, 0.3f, 0.6f, 1.0f,
    0.0f, 0.0f, 0.0f, 0.0f, 0.0f, 0.0f, 0.0f, 0.0f, 1.0f, 0.0f,
};

// factory programs: only what differs from kDefaults. Shared with the DSP tests.
struct PV { int p; float v; };
struct Program { const char* name; int n; PV v[6]; };
constexpr int kNumPrograms = 14;
constexpr Program kPrograms[kNumPrograms] = {
    { "Init", 0, {} },
    { "Pocket Echo", 5, { { kSize, 0.3f }, { kHalo, 0.0f }, { kNutrients, 0.45f }, { kMix, 0.4f }, { kTube, 0.0f } } },
    { "Slow Leak", 4, { { kSize, 0.6f }, { kHalo, 0.35f }, { kDestroy, 0.22f }, { kNutrients, 0.35f } } },
    { "Backwards Clock", 4, { { kSize, 0.5f }, { kHalo, 0.2f }, { kDestroy, 0.55f }, { kNutrients, 0.4f } } },
    { "Spray Cloud", 6, { { kSize, 0.7f }, { kHalo, 0.9f }, { kDestroy, 0.1f }, { kNutrients, 0.5f }, { kSpread, 0.8f }, { kMix, 0.55f } } },
    { "Stutter Stone", 5, { { kSize, 0.25f }, { kHalo, 0.15f }, { kDestroy, 0.88f }, { kNutrients, 0.2f }, { kMix, 0.6f } } },
    { "Bottomless", 6, { { kSize, 0.8f }, { kHalo, 0.5f }, { kNutrients, 0.85f }, { kTone, 0.35f }, { kMix, 0.6f }, { kLevel, 0.6f } } },
    { "Hot Valve", 5, { { kHalo, 0.3f }, { kDestroy, 0.15f }, { kTubeX, 0.75f }, { kTubeY, 0.55f }, { kLevel, 0.56f } } },
    { "Even Glow", 6, { { kSize, 0.4f }, { kNutrients, 0.4f }, { kTubeX, 0.5f }, { kTubeY, 1.0f }, { kMix, 0.45f }, { kLevel, 0.45f } } },
    { "Dust Devil", 5, { { kSize, 0.15f }, { kHalo, 0.7f }, { kDestroy, 0.3f }, { kNutrients, 0.3f }, { kSpread, 0.9f } } },
    { "Bent: Worm Hole", 5, { { kBend, 1 }, { kBWorm, 0.6f }, { kBMirror, 0.3f }, { kHalo, 0.6f }, { kNutrients, 0.4f } } },
    { "Bent: Clock Rot", 5, { { kBend, 1 }, { kBXtal, 0.55f }, { kBFinger, 0.4f }, { kBSplice, 0.35f }, { kDestroy, 0.2f } } },
    { "Bent: Starved Rail", 6, { { kBend, 1 }, { kBRail, 2 }, { kBRun, 0.3f }, { kNutrients, 0.6f }, { kTubeX, 0.5f }, { kLevel, 0.56f } } },
    { "Bent: Crossed Wires", 6, { { kBend, 1 }, { kBPatch, 2 }, { kNutrients, 0.65f }, { kSpread, 0.9f }, { kHalo, 0.5f }, { kSize, 0.45f } } },
};

}  // namespace riftzp
