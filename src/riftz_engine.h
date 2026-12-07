// riftz_engine.h - the Riftz DSP: a 2 s capture "hole" read by a pool of 8 grains, a tube, and regeneration.
//
// SPDX-License-Identifier: MIT
//
// Signal flow (stereo):
//
//   in --+--------------------------------------------------------------> dry ---+
//        |                                                                        |
//        +--(+)--> circular capture buffer (2 s) --> 8 grains (Hann) --> wet --> tube --> wet out --> mix --> level
//             ^                  (Freeze stops the write)                                |
//             +------ Nutrients: clip3( lowpass(wet) ) * gain <------------------------+
//
//   SIZE      grain length 20..400 ms
//   HALO      spray: more grains overlapping (2..8) and the start position scattered into the past
//   DESTROY   read speed: forward, slowed, stopped, reversed, then a frozen stutter (riftzp::destroyOf)
//   NUTRIENTS the wet signal fed back into the hole through a gentle lowpass (TONE) and a soft clip
//   TUBE X/Y  x/(1+|x|) saturator: X = drive, Y = bias (0 = symmetric, odd harmonics; 1 = lopsided, even harmonics)
//   SPREAD    grains pan against each other
//
// BENT (inert while Bend is down; every bend has its own RNG so the stock random sequence never changes):
//   XTAL      the capture clock pot: input held for 1..21 samples before it is written (aliasing)
//   FINGER    a finger on the timing cap: each grain's speed jitters
//   WORM      wormholes: grains start anywhere in the 2 s
//   MIRROR    grains flip direction at random
//   RUN       the feedback gain pushed past 1 (the soft clip keeps it bounded)
//   SPLICE    grain windows go square: tape-splice clicks
//   RAIL      the supply: 15V stock, 9V (tube driven harder), STARVE (harder still, grains drop out)
//   PATCH     re-patch cables: NORM = stock. PRE = the tube moves in front of the hole (the capture buffer records the
//             tubed input, the wet out skips the tube; needs Tube in). CROSS = the Nutrients feedback crosses channels
//             (left's wet feeds the right hole and the other way round; needs Nutrients > 0 and different L / R).
//
// Realtime: everything is allocated in the constructor. No locks, no I/O, no per-sample transcendentals.
// Denormals: a 1e-15 offset in the loop keeps the decaying tails away from them.

#pragma once

#include "riftz_params.h"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <vector>

namespace riftz {

struct Controls
{
    float level = 1.0f;          // linear gain
    float size = 0.5f, halo = 0.3f, destroy = 0.0f, nutrients = 0.25f;
    float tubeX = 0.2f, tubeY = 0.3f, mix = 0.5f, spread = 0.3f, tone = 0.6f;
    bool freeze = false, tubeOn = true;
    bool engage = true;          // footswitch: off = true bypass (5 ms ramp)
    bool bend = false;
    float bXtal = 0, bFinger = 0, bWorm = 0, bMirror = 0, bRun = 0, bSplice = 0;
    int bRail = 0;
    int bPatch = 0;              // 0 Norm, 1 Pre, 2 Cross
};

// parameter values (riftzp order, plain values) -> the engine's controls; the plugin and the tests use the same one
inline Controls controlsFrom(const float* v)
{
    using namespace riftzp;
    Controls c;
    c.level = levelGain(v[kLevel]);
    c.size = v[kSize]; c.halo = v[kHalo]; c.destroy = v[kDestroy]; c.nutrients = v[kNutrients];
    c.tubeX = v[kTubeX]; c.tubeY = v[kTubeY]; c.mix = v[kMix]; c.spread = v[kSpread]; c.tone = v[kTone];
    c.freeze = v[kFreeze] >= 0.5f;
    c.tubeOn = v[kTube] >= 0.5f;
    c.bend = v[kBend] >= 0.5f;
    c.engage = v[kEngage] >= 0.5f;
    if (c.bend)
    {
        c.bXtal = v[kBXtal]; c.bFinger = v[kBFinger]; c.bWorm = v[kBWorm]; c.bMirror = v[kBMirror];
        c.bRun = v[kBRun]; c.bSplice = v[kBSplice]; c.bRail = (int)(v[kBRail] + 0.5f);
        c.bPatch = std::max(0, std::min(2, (int)(v[kBPatch] + 0.5f)));
    }
    return c;
}

struct Rng
{
    uint32_t s = 0x9E3779B9u;
    explicit Rng(uint32_t seed = 0x9E3779B9u) : s(seed ? seed : 1u) {}
    inline uint32_t next() { s ^= s << 13; s ^= s >> 17; s ^= s << 5; return s; }
    inline float uni() { return (float)(next() >> 8) * (1.0f / 16777216.0f); }   // [0, 1)
};

class Engine
{
public:
    static constexpr int kGrains = 8;
    static constexpr int kMaxRate = 96000;                       // buffer capacity: 2 s at up to 96 kHz
    static constexpr int kCap = 2 * kMaxRate;
    static constexpr int kHann = 1024;

    Engine() : bufL_((size_t)kCap + 4, 0.0f), bufR_((size_t)kCap + 4, 0.0f), hann_((size_t)kHann + 2)
    {
        for (int i = 0; i <= kHann + 1; ++i)
            hann_[(size_t)i] = 0.5f - 0.5f * std::cos(6.28318530717958647f * (float)std::min(i, kHann) / (float)kHann);
        prepare(48000.0f);
    }

    void prepare(float sr)
    {
        sr_ = sr < 8000.0f ? 8000.0f : sr;
        n_ = std::min(kCap, (int)(2.0f * sr_));
        hpR_ = 1.0f - 6.2831853f * 20.0f / sr_;
        resetDsp();
    }

    void resetDsp()
    {
        std::fill(bufL_.begin(), bufL_.end(), 0.0f);
        std::fill(bufR_.begin(), bufR_.end(), 0.0f);
        for (auto& g : g_) g.on = false;
        w_ = 0; spawn_ = 0.0f; anchorW_ = 0; anchorSet_ = false;
        lpL_ = lpR_ = 0.0f;
        hpXL_ = hpYL_ = hpXR_ = hpYR_ = 0.0f;
        dryG_ = wetG_ = -1.0f; levG_ = -1.0f; engG_ = -1.0f;
        holdCnt_ = 0; heldL_ = heldR_ = 0.0f;
        rng_ = Rng(0x1234ABCDu);
        rngB_ = Rng(0x0BADF00Du);
    }

    // inL / inR may be null (silence); outputs may alias the inputs.
    void process(const float* inL, const float* inR, float* outL, float* outR, int n, const Controls& c)
    {
        // ---- block-rate setup ---------------------------------------------------------------------------------
        const float sizeS = std::max(64.0f, 0.001f * riftzp::sizeMs(clamp01(c.size)) * sr_);
        const float halo = clamp01(c.halo);
        const float overlap = 2.0f + 6.0f * halo;
        const float spawnIv = sizeS / overlap;
        const float amp = 1.0f / std::sqrt(overlap * 0.5f);
        const riftzp::Destroy dz = riftzp::destroyOf(c.destroy);
        const float spread = clamp01(c.spread);
        const bool bend = c.bend;
        const float bXtal = bend ? clamp01(c.bXtal) : 0.0f, bFinger = bend ? clamp01(c.bFinger) : 0.0f;
        const float bWorm = bend ? clamp01(c.bWorm) : 0.0f, bMirror = bend ? clamp01(c.bMirror) : 0.0f;
        const float bRun = bend ? clamp01(c.bRun) : 0.0f, bSplice = bend ? clamp01(c.bSplice) : 0.0f;
        const int rail = bend ? std::max(0, std::min(2, c.bRail)) : 0;
        const int patch = bend ? std::max(0, std::min(2, c.bPatch)) : 0;
        const bool patchPre = patch == 1 && c.tubeOn, patchCross = patch == 2;
        const int holdN = 1 + (int)(bXtal * 20.0f);
        float g = 1.0f + 11.0f * clamp01(c.tubeX) * clamp01(c.tubeX);
        if (rail == 1) g *= 1.6f; else if (rail == 2) g *= 2.4f;
        const float bias = 0.8f * clamp01(c.tubeY);
        const float biasF = bias / (1.0f + bias);
        const float biasSlope = (1.0f + bias) * (1.0f + bias);
        const float makeup = std::pow(g, 0.6f);
        const float tubeScale = makeup * biasSlope / g;
        const float nu = clamp01(c.nutrients);
        const float fbGain = (1.0f - (1.0f - nu) * (1.0f - nu)) * (1.0f + 0.5f * bRun);   // 0 .. 1 (the loop is short: it needs to reach 1)
        const float lpA = 1.0f - std::exp(-6.2831853f * riftzp::toneHz(clamp01(c.tone)) / sr_);
        const float mix = clamp01(c.mix);
        const float dryT = std::sqrt(1.0f - mix), wetT = std::sqrt(mix), levT = c.level;
        if (dryG_ < 0.0f) { dryG_ = dryT; wetG_ = wetT; levG_ = levT; }
        const float sm = 0.004f;
        const float engT = c.engage ? 1.0f : 0.0f, engStep = 1.0f / (0.005f * sr_);
        if (engG_ < 0.0f) engG_ = engT;
        const bool frozen = c.freeze;
        const float N = (float)n_;

        for (int i = 0; i < n; ++i)
        {
            const float xl = inL ? inL[i] : 0.0f;
            const float xr = inR ? inR[i] : (inL ? inL[i] : 0.0f);

            // ---- capture clock (XTAL bend): hold the input for a few samples
            float cl = xl, cr = xr;
            if (holdN > 1)
            {
                if (holdCnt_ <= 0) { heldL_ = xl; heldR_ = xr; holdCnt_ = holdN; }
                --holdCnt_;
                cl = heldL_; cr = heldR_;
            }

            // ---- new grain
            spawn_ -= 1.0f;
            if (spawn_ <= 0.0f)
            {
                spawnGrain(sizeS, amp, dz, spread, halo, frozen, bFinger, bWorm, bMirror, rail);
                spawn_ += spawnIv * (1.0f + 0.5f * halo * (rng_.uni() * 2.0f - 1.0f));
            }

            // ---- read the grains
            float wl = 0.0f, wr = 0.0f;
            for (auto& gr : g_)
            {
                if (!gr.on) continue;
                const float ph = (float)gr.age * gr.invLen * (float)kHann;
                const int hi = (int)ph;
                const float hf = ph - (float)hi;
                float win = hann_[(size_t)hi] + (hann_[(size_t)hi + 1] - hann_[(size_t)hi]) * hf;
                if (bSplice > 0.0f) win = std::min(1.0f, win * (1.0f + bSplice * 6.0f));
                const int i0 = (int)gr.pos;
                const float f = gr.pos - (float)i0;
                const int i1 = i0 + 1 >= n_ ? 0 : i0 + 1;
                const float a = win * gr.amp;
                wl += a * gr.gl * (bufL_[(size_t)i0] + (bufL_[(size_t)i1] - bufL_[(size_t)i0]) * f);
                wr += a * gr.gr * (bufR_[(size_t)i0] + (bufR_[(size_t)i1] - bufR_[(size_t)i0]) * f);
                gr.pos += gr.rate;
                if (gr.pos >= N) gr.pos -= N; else if (gr.pos < 0.0f) gr.pos += N;
                if (++gr.age >= gr.len) gr.on = false;
            }

            // ---- tube
            if (c.tubeOn && !patchPre)
            {
                wl = tube(wl, g, bias, biasF, tubeScale, hpXL_, hpYL_);
                wr = tube(wr, g, bias, biasF, tubeScale, hpXR_, hpYR_);
            }

            // ---- regeneration into the hole, and the write
            if (!frozen)
            {
                lpL_ += lpA * (wl - lpL_ + 1e-15f);
                lpR_ += lpA * (wr - lpR_ + 1e-15f);
                if (patchPre)                                     // PATCH Pre: the tube sits in front of the hole
                {
                    cl = tube(cl, g, bias, biasF, tubeScale, hpXL_, hpYL_);
                    cr = tube(cr, g, bias, biasF, tubeScale, hpXR_, hpYR_);
                }
                // PATCH Cross: both lowpasses are updated above, so the crossed return needs no extra delay
                bufL_[(size_t)w_] = cl + clip3(patchCross ? lpR_ : lpL_) * fbGain;
                bufR_[(size_t)w_] = cr + clip3(patchCross ? lpL_ : lpR_) * fbGain;
                if (++w_ >= n_) w_ = 0;
            }

            // ---- mix, level, ceiling
            dryG_ += sm * (dryT - dryG_); wetG_ += sm * (wetT - wetG_); levG_ += sm * (levT - levG_);
            float oL = ceiling((xl * dryG_ + wl * wetG_) * levG_);
            float oR = ceiling((xr * dryG_ + wr * wetG_) * levG_);
            if (engG_ != engT)                                    // the footswitch: a 5 ms ramp between the effect and the dry input
                engG_ = engG_ < engT ? std::min(engT, engG_ + engStep) : std::max(engT, engG_ - engStep);
            if (engG_ < 1.0f) { oL = xl + (oL - xl) * engG_; oR = xr + (oR - xr) * engG_; }
            outL[i] = oL;
            outR[i] = oR;
        }
    }

private:
    struct Grain
    {
        bool on = false;
        float pos = 0.0f, rate = 1.0f, invLen = 0.0f, amp = 1.0f, gl = 1.0f, gr = 1.0f;
        int age = 0, len = 0;
    };

    static inline float clamp01(float v) { return v < 0.0f ? 0.0f : (v > 1.0f ? 1.0f : v); }
    // a soft clip with a hard limit of 2/3
    static inline float clip3(float x) { x = x < -1.0f ? -1.0f : (x > 1.0f ? 1.0f : x); return x - x * x * x * (1.0f / 3.0f); }
    // below 0.9 untouched, above it a smooth knee that stays under 1.0
    static inline float ceiling(float x)
    {
        const float a = std::fabs(x);
        if (a <= 0.9f) return x;
        const float e = a - 0.9f;
        const float y = 0.9f + 0.0999f * e / (0.1f + e);
        return x < 0.0f ? -y : y;
    }
    // the tube: f(g x + b) - f(b), f(u) = u / (1 + |u|), scaled back to unity small-signal gain, then a 20 Hz DC block
    inline float tube(float x, float g, float bias, float biasF, float scale, float& hx, float& hy) const
    {
        const float u = g * x + bias;
        const float y = (u / (1.0f + std::fabs(u)) - biasF) * scale;
        const float o = y - hx + hpR_ * hy;
        hx = y; hy = o;
        return o;
    }

    void spawnGrain(float sizeS, float amp, const riftzp::Destroy& dz, float spread, float halo, bool frozen,
                    float bFinger, float bWorm, float bMirror, int rail)
    {
        // the stock path draws exactly these three numbers per grain, whatever the bends do
        const float uScatter = rng_.uni(), uPan = rng_.uni();
        (void)rng_.uni();
        Grain* gp = nullptr;
        for (auto& x : g_) if (!x.on) { gp = &x; break; }
        if (!gp) return;
        const int len = std::max(16, (int)sizeS);
        float rate = dz.rate;
        float ampG = amp;
        if (bFinger > 0.0f) rate *= 1.0f + bFinger * 0.3f * (rngB_.uni() * 2.0f - 1.0f);
        if (bMirror > 0.0f && rngB_.uni() < bMirror) rate = -rate;
        if (rail == 2 && rngB_.uni() < 0.25f) ampG = 0.0f;
        rate = std::max(-1.5f, std::min(1.5f, rate));

        const float N = (float)n_;
        const float guard = 64.0f;
        const float lagBase = 0.5f * sizeS + 0.005f * sr_;
        float lag = lagBase + halo * halo * uScatter * 0.6f * N;
        if (dz.stutter > 0.0f)
        {
            float age = (float)(w_ - anchorW_);
            if (age < 0.0f) age += N;
            if (!anchorSet_ || age > 0.45f * N) { anchorW_ = w_; anchorSet_ = true; age = 0.0f; }
            lag += dz.stutter * ((lagBase + age) - lag);
        }
        else anchorSet_ = false;
        if (bWorm > 0.0f && rngB_.uni() < bWorm) lag = guard + rngB_.uni() * (N - 2.0f * guard);
        // keep the whole trip inside the written part of the buffer
        const float delta = (frozen ? -rate : 1.0f - rate) * (float)len;
        const float lo = std::min(lag, lag + delta);
        if (lo < guard) lag += guard - lo;
        const float hi = std::max(lag, lag + delta);
        if (hi > N - guard) lag -= hi - (N - guard);
        lag = std::max(lag, guard);
        float pos = (float)w_ - lag;
        if (pos < 0.0f) pos += N;
        if (pos >= N) pos -= N;

        const float pan = (uPan * 2.0f - 1.0f) * spread;
        Grain& gg = *gp;
        gg.on = true; gg.pos = pos; gg.rate = rate; gg.age = 0; gg.len = len; gg.invLen = 1.0f / (float)len;
        gg.amp = ampG; gg.gl = pan > 0.0f ? 1.0f - pan : 1.0f; gg.gr = pan < 0.0f ? 1.0f + pan : 1.0f;
    }

    std::vector<float> bufL_, bufR_, hann_;
    Grain g_[kGrains];
    float sr_ = 48000.0f, hpR_ = 0.9974f;
    int n_ = 96000, w_ = 0, anchorW_ = 0, holdCnt_ = 0;
    bool anchorSet_ = false;
    float spawn_ = 0.0f, lpL_ = 0, lpR_ = 0, hpXL_ = 0, hpYL_ = 0, hpXR_ = 0, hpYR_ = 0;
    float dryG_ = -1, wetG_ = -1, levG_ = -1, heldL_ = 0, heldR_ = 0, engG_ = -1;
    Rng rng_, rngB_;
};

}  // namespace riftz
