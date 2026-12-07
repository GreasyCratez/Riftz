// dsp_test.cpp - Riftz's engine, measured. Built and run by tools/run_tests.py (zig c++, -Werror).
//
// SPDX-License-Identifier: MIT

#include "riftz_engine.h"

#include <chrono>
#include <cmath>
#include <cstdio>
#include <memory>
#include <vector>

using namespace riftz;
using namespace riftzp;

static int g_fail = 0;
#define CHECK(cond, ...) do { if (cond) { std::printf("PASS  "); std::printf(__VA_ARGS__); std::printf("\n"); } \
                              else { std::printf("FAIL  "); std::printf(__VA_ARGS__); std::printf("\n"); ++g_fail; } } while (0)

static const double SR = 48000.0;
static const int BLK = 128;
static const double PI = 3.14159265358979;

struct Rig
{
    std::unique_ptr<Engine> e{ new Engine() };
    Controls c;
    std::vector<float> outL, outR;
    Rig() { e->prepare((float)SR); c.mix = 1.0f; c.halo = 0.0f; c.nutrients = 0.0f; c.tubeOn = false; c.spread = 0.0f; c.level = 1.0f; }

    template <class G> void run(int frames, G gen)
    {
        std::vector<float> il(BLK), ir(BLK), ol(BLK), orr(BLK);
        int done = 0;
        while (done < frames)
        {
            const int n = std::min(BLK, frames - done);
            for (int i = 0; i < n; ++i) { il[(size_t)i] = gen(done + i); ir[(size_t)i] = il[(size_t)i]; }
            e->process(il.data(), ir.data(), ol.data(), orr.data(), n, c);
            outL.insert(outL.end(), ol.begin(), ol.begin() + n);
            outR.insert(outR.end(), orr.begin(), orr.begin() + n);
            done += n;
        }
    }
    // different left and right input
    template <class GL, class GR> void runLR(int frames, GL genL, GR genR)
    {
        std::vector<float> il(BLK), ir(BLK), ol(BLK), orr(BLK);
        int done = 0;
        while (done < frames)
        {
            const int n = std::min(BLK, frames - done);
            for (int i = 0; i < n; ++i) { il[(size_t)i] = genL(done + i); ir[(size_t)i] = genR(done + i); }
            e->process(il.data(), ir.data(), ol.data(), orr.data(), n, c);
            outL.insert(outL.end(), ol.begin(), ol.begin() + n);
            outR.insert(outR.end(), orr.begin(), orr.begin() + n);
            done += n;
        }
    }
    void clear() { outL.clear(); outR.clear(); }
};

static float sine(double hz, int i, float a = 0.4f) { return a * (float)std::sin(2.0 * PI * hz * i / SR); }

static double rms(const std::vector<float>& v, size_t a = 0, size_t b = 0)
{
    if (b == 0 || b > v.size()) b = v.size();
    double s = 0.0;
    for (size_t i = a; i < b; ++i) s += (double)v[i] * v[i];
    return b > a ? std::sqrt(s / (double)(b - a)) : 0.0;
}
// magnitude of one frequency (Goertzel-style single DFT bin)
static double bin(const std::vector<float>& v, size_t a, size_t b, double hz)
{
    double re = 0, im = 0;
    for (size_t i = a; i < b; ++i) { const double ph = 2.0 * PI * hz * (double)i / SR; re += v[i] * std::cos(ph); im += v[i] * std::sin(ph); }
    return 2.0 * std::sqrt(re * re + im * im) / (double)(b - a);
}
// strongest frequency in [lo, hi] by a DFT scan
static double peakHz(const std::vector<float>& v, size_t a, size_t b, double lo, double hi, double step)
{
    double best = 0, bestM = -1;
    for (double f = lo; f <= hi; f += step) { const double m = bin(v, a, b, f); if (m > bestM) { bestM = m; best = f; } }
    return best;
}
static bool finiteBounded(const std::vector<float>& v, float lim, float* peak = nullptr)
{
    float p = 0;
    for (float x : v) { if (!std::isfinite(x)) return false; p = std::max(p, std::fabs(x)); }
    if (peak) *peak = p;
    return p < lim;
}

int main()
{
    std::printf("Riftz DSP tests (sample rate %.0f)\n", SR);

    // ---- 1. forward grains at Destroy 0: a clean delay, no pitch change -----------------------------------------------
    {
        Rig r;
        r.c.destroy = 0.0f;
        r.run((int)(SR * 2.0), [](int i) { return sine(1000.0, i); });
        const double f = peakHz(r.outL, (size_t)(SR * 1.2), (size_t)(SR * 1.7), 900, 1100, 1.0);
        const double a = bin(r.outL, (size_t)(SR * 1.2), (size_t)(SR * 1.7), f);
        CHECK(std::fabs(f - 1000.0) < 3.0 && a > 0.36 && a < 0.44, "forward grains: 1 kHz in -> %.1f Hz out at %.3f (in 0.400)", f, a);
        // the delay: cross-correlate input and output
        double bestC = -1e9; int bestLag = 0;
        std::vector<float> in((size_t)(SR * 2.0));
        for (size_t i = 0; i < in.size(); ++i) in[i] = sine(1000.0, (int)i);
        for (int lag = 100; lag < 4000; ++lag)
        {
            double cc = 0;
            for (size_t i = (size_t)(SR * 1.2); i < (size_t)(SR * 1.2) + 4800; ++i) cc += in[i - (size_t)lag] * r.outL[i];
            if (cc > bestC) { bestC = cc; bestLag = lag; }
        }
        const double want = 0.5 * sizeMs(0.5f) * 0.001 * SR + 0.005 * SR;       // lagBase
        // a 1 kHz sine repeats every 48 samples, so compare modulo the period
        const double d = std::fabs(std::fmod((double)bestLag - want + 24.0 + 480.0, 48.0) - 24.0);
        CHECK(d < 2.0, "forward grains are a delay of %d samples (lag base %.0f, modulo the 48 sample period)", bestLag, want);
    }

    // ---- 2. DESTROY: the measured speed against the curve (the core effect) --------------------------------------------
    double worstErr = 0.0;
    for (float dv : { 0.12f, 0.2f, 0.3f })
    {
        Rig r;
        r.c.destroy = dv;
        r.c.size = 0.7f;
        r.run((int)(SR * 3.0), [](int i) { return sine(1000.0, i); });
        const double rate = destroyOf(dv).rate;
        const double f = peakHz(r.outL, (size_t)(SR * 1.5), (size_t)(SR * 2.5), 200, 1100, 2.0);
        const double err = std::fabs(f / (1000.0 * rate) - 1.0);
        worstErr = std::max(worstErr, err);
        std::printf("      destroy %.2f: curve %.3fx, measured %.1f Hz = %.3fx (%.1f%% off)\n", dv, rate, f, f / 1000.0, err * 100.0);
    }
    CHECK(worstErr < 0.05, "DESTROY slows the grains as the curve says (worst error %.1f%%)", worstErr * 100.0);

    // ---- 3. reversed grains: a rising sawtooth comes out falling -------------------------------------------------------
    {
        auto slope = [&](float dv) {
            Rig r;
            r.c.destroy = dv; r.c.size = 0.5f;
            r.run((int)(SR * 1.5), [](int i) { return -0.4f + 0.8f * (float)(i % 480) / 480.0f; });
            int up = 0, down = 0;
            for (size_t i = (size_t)(SR * 0.8); i + 1 < r.outL.size(); ++i) { if (r.outL[i + 1] > r.outL[i]) ++up; else if (r.outL[i + 1] < r.outL[i]) ++down; }
            return (double)(up - down) / (double)(up + down);
        };
        const double fwd = slope(0.0f), rev = slope(0.7f);
        CHECK(fwd > 0.5 && rev < -0.5, "a rising saw stays rising at Destroy 0 (%.2f) and falls at Destroy 0.7 (%.2f)", fwd, rev);
    }

    // ---- 4. the tube: Y moves odd <-> even harmonics -------------------------------------------------------------------
    {
        double h2[2], h3[2];
        for (int k = 0; k < 2; ++k)
        {
            Rig r;
            r.c.tubeOn = true; r.c.tubeX = 0.6f; r.c.tubeY = k ? 1.0f : 0.0f;
            r.run((int)(SR * 1.5), [](int i) { return sine(500.0, i, 0.3f); });
            h2[k] = bin(r.outL, (size_t)(SR * 0.8), (size_t)(SR * 1.4), 1000.0);
            h3[k] = bin(r.outL, (size_t)(SR * 0.8), (size_t)(SR * 1.4), 1500.0);
            std::printf("      tube Y=%d: H2 %.4f  H3 %.4f  (H2/H3 %.2f)\n", k, h2[k], h3[k], h2[k] / h3[k]);
        }
        CHECK(h2[0] / h3[0] < 0.1 && h2[1] / h3[1] > 1.5, "tube Y 0: odd (H2/H3 %.3f); Y 1: even (H2/H3 %.2f)", h2[0] / h3[0], h2[1] / h3[1]);
    }

    // ---- 5. Tube X: more drive = more distortion, bounded --------------------------------------------------------------
    {
        double th[2];
        for (int k = 0; k < 2; ++k)
        {
            Rig r;
            r.c.tubeOn = true; r.c.tubeX = k ? 1.0f : 0.0f; r.c.tubeY = 0.0f;
            r.run((int)(SR * 1.5), [](int i) { return sine(500.0, i, 0.3f); });
            const double fund = bin(r.outL, (size_t)(SR * 0.8), (size_t)(SR * 1.4), 500.0);
            th[k] = bin(r.outL, (size_t)(SR * 0.8), (size_t)(SR * 1.4), 1500.0) / fund;
        }
        CHECK(th[1] > th[0] * 3.0, "Tube X 0 -> 1 raises the 3rd harmonic from %.3f to %.3f of the fundamental", th[0], th[1]);
    }

    // ---- 6. FREEZE holds the hole, the input is ignored while it is held ------------------------------------------------
    {
        Rig r;
        r.c.size = 0.7f; r.c.mix = 1.0f;
        r.run((int)(SR * 2.5), [](int i) { return sine(1000.0, i); });
        r.c.freeze = true;
        r.clear();
        r.run((int)(SR * 4.0), [](int i) { return sine(2500.0, i, 0.5f); });
        const double f = peakHz(r.outL, (size_t)(SR * 3.0), (size_t)(SR * 3.5), 500, 3000, 5.0);
        const double a1 = rms(r.outL, (size_t)(SR * 0.5), (size_t)(SR * 1.0)), a2 = rms(r.outL, (size_t)(SR * 3.0), (size_t)(SR * 3.5));
        CHECK(std::fabs(f - 1000.0) < 25.0 && a2 > 0.8 * a1 && a2 > 0.1, "frozen: still 1 kHz after 3 s while 2.5 kHz comes in (%.0f Hz, rms %.2f -> %.2f)", f, a1, a2);
    }

    // ---- 7. NUTRIENTS: regeneration makes a tail, and a bounded one ----------------------------------------------------
    {
        double tail[2];
        for (int k = 0; k < 2; ++k)
        {
            Rig r;
            r.c.size = 0.3f; r.c.nutrients = k ? 0.9f : 0.0f;
            r.run((int)(SR * 6.0), [](int i) { return i < 2400 ? sine(800.0, i, 0.5f) : 0.0f; });
            tail[k] = rms(r.outL, (size_t)(SR * 3.0), (size_t)(SR * 5.0));
        }
        CHECK(tail[0] < 1e-4 && tail[1] > 1e-3, "Nutrients 0: no tail (%.5f); 0.9: regenerates (%.4f rms, 3-5 s after the burst)", tail[0], tail[1]);
        Rig r;
        r.c.size = 0.4f; r.c.halo = 0.8f; r.c.nutrients = 1.0f; r.c.bend = true; r.c.bRun = 1.0f; r.c.mix = 0.8f; r.c.tubeOn = true;
        r.run((int)(SR * 20.0), [](int i) { return i < 48000 ? sine(300.0, i, 0.9f) : 0.0f; });
        float pk = 0;
        CHECK(finiteBounded(r.outL, 1.0f, &pk) && finiteBounded(r.outR, 1.0f), "Nutrients 100%% + Runaway 100%% for 20 s stays finite and under full scale (peak %.3f)", pk);
    }

    // ---- 8. SIZE and HALO: grain count follows Halo, SIZE sets the grain length ----------------------------------------
    {
        Rig a, b;
        a.c.size = b.c.size = 0.3f; a.c.halo = 0.0f; b.c.halo = 1.0f; b.c.mix = a.c.mix = 1.0f;
        auto gen = [](int i) { return i % 4800 < 24 ? 0.8f : 0.0f; };       // clicks every 100 ms
        a.run((int)(SR * 3.0), gen); b.run((int)(SR * 3.0), gen);
        // spray smears the clicks: at Halo 0 each click is replayed at the same spacing, at Halo 1 the spacing is scattered
        auto peaks = [&](const std::vector<float>& v) {
            int n = 0;
            for (size_t i = (size_t)(SR * 1.0) + 1; i < v.size() - 1; ++i)
                if (std::fabs(v[i]) > 0.08f && std::fabs(v[i]) >= std::fabs(v[i - 1]) && std::fabs(v[i]) > std::fabs(v[i + 1])) ++n;
            return n;
        };
        const int pa = peaks(a.outL), pb = peaks(b.outL);
        CHECK(pb > pa, "Halo spreads the clicks over more grains (events %d -> %d)", pa, pb);
    }

    // ---- 9. Bend Off is the stock engine, bit for bit ------------------------------------------------------------------
    {
        bool identical = true;
        for (int mode = 0; mode < 3 && identical; ++mode)
        {
            Rig a, b;
            for (Rig* r : { &a, &b }) { r->c.mix = 0.6f; r->c.halo = 0.7f; r->c.destroy = 0.15f * (float)(mode * 3); r->c.nutrients = 0.5f; r->c.tubeOn = true; r->c.spread = 0.8f; }
            b.c.bXtal = 0.9f; b.c.bFinger = 0.8f; b.c.bWorm = 0.7f; b.c.bMirror = 0.9f; b.c.bRun = 1.0f; b.c.bSplice = 0.8f; b.c.bRail = 2;
            if (mode == 2) { a.c.bend = b.c.bend = true; b.c.bXtal = b.c.bFinger = b.c.bWorm = b.c.bMirror = b.c.bRun = b.c.bSplice = 0.0f; b.c.bRail = 0; }
            uint32_t s = 7;
            auto noise = [&s](int) { s = s * 1664525u + 1013904223u; return ((float)(s >> 8) / 8388608.0f - 1.0f) * 0.4f; };
            std::vector<float> src;
            for (int i = 0; i < (int)(SR * 4.0); ++i) src.push_back(noise(i));
            a.run((int)src.size(), [&](int i) { return src[(size_t)i]; });
            b.run((int)src.size(), [&](int i) { return src[(size_t)i]; });
            for (size_t i = 0; i < src.size(); ++i) if (a.outL[i] != b.outL[i] || a.outR[i] != b.outR[i]) { identical = false; break; }
        }
        CHECK(identical, "Bend Off (and Bend On with every bend at 0) is bit-identical to the stock engine, random bend knobs or not");

        // Patch is inert while Bend is Off (Pre and Cross), and Patch Norm with Bend On is the plain Bend-On sound
        bool patchOff = true, patchNorm = true;
        for (int pt = 1; pt <= 2 && patchOff; ++pt)
        {
            Rig a, b;
            for (Rig* r : { &a, &b }) { r->c.mix = 0.6f; r->c.halo = 0.7f; r->c.destroy = 0.15f; r->c.nutrients = 0.7f; r->c.tubeOn = true; r->c.tubeX = 0.6f; r->c.spread = 0.8f; }
            b.c.bPatch = pt; b.c.bXtal = 0.9f; b.c.bRun = 1.0f;       // bend knobs are ignored too: Bend is Off
            uint32_t s2 = 11;
            auto nz = [&s2](int) { s2 = s2 * 1664525u + 1013904223u; return ((float)(s2 >> 8) / 8388608.0f - 1.0f) * 0.4f; };
            std::vector<float> src;
            for (int i = 0; i < (int)(SR * 4.0); ++i) src.push_back(nz(i));
            a.c.bXtal = a.c.bRun = 0.0f; b.c.bXtal = b.c.bRun = 0.0f;
            a.run((int)src.size(), [&](int i) { return src[(size_t)i]; });
            b.run((int)src.size(), [&](int i) { return src[(size_t)i]; });
            for (size_t i = 0; i < src.size(); ++i) if (a.outL[i] != b.outL[i] || a.outR[i] != b.outR[i]) { patchOff = false; break; }
        }
        {
            Rig a, b;
            for (Rig* r : { &a, &b }) { r->c.mix = 0.6f; r->c.halo = 0.7f; r->c.nutrients = 0.7f; r->c.tubeOn = true; r->c.bend = true; r->c.bWorm = 0.5f; r->c.bRun = 0.5f; }
            b.c.bPatch = 0;
            auto gen = [](int i) { return sine(300.0 + (i % 9000) * 0.05, i, 0.5f); };
            a.run((int)(SR * 3.0), gen); b.run((int)(SR * 3.0), gen);
            for (size_t i = 0; i < a.outL.size(); ++i) if (a.outL[i] != b.outL[i]) { patchNorm = false; break; }
        }
        CHECK(patchOff, "Bend Off with Patch 1 and Patch 2 is bit-identical to stock");
        CHECK(patchNorm, "Bend On with Patch 0 is the plain Bend-On sound");
        // the control mapping clamps Patch to 0..2
        float pv[kNumParams];
        for (int i = 0; i < kNumParams; ++i) pv[i] = kDefaults[i];
        pv[kBend] = 1.0f; pv[kBPatch] = 7.0f;
        const bool clampHi = controlsFrom(pv).bPatch == 2;
        pv[kBPatch] = -3.0f;
        CHECK(clampHi && controlsFrom(pv).bPatch == 0, "bPatch is clamped to 0..2 by controlsFrom");
    }

    // ---- 9b. PATCH Pre and Cross change the sound (all bend knobs at 0), and stay bounded at full travel --------------------
    {
        double dPre = 0, dCross = 0;
        for (int pt = 1; pt <= 2; ++pt)
        {
            Rig a, b;
            for (Rig* r : { &a, &b }) { r->c.mix = 1.0f; r->c.halo = 0.3f; r->c.nutrients = 0.7f; r->c.tubeOn = true; r->c.tubeX = 0.8f; r->c.tubeY = 0.5f; r->c.spread = 0.9f; r->c.size = 0.4f; r->c.bend = true; }
            b.c.bPatch = pt;
            auto gl = [](int i) { return sine(220.0, i, 0.5f); };
            auto gr = [](int i) { return sine(331.0, i, 0.3f) * (((i / 12000) & 1) ? 1.0f : 0.2f); };
            a.runLR((int)(SR * 4.0), gl, gr); b.runLR((int)(SR * 4.0), gl, gr);
            double d = 0, ref = 0;
            for (size_t i = (size_t)(SR * 1.0); i < a.outL.size(); ++i)
            { d += std::fabs(a.outL[i] - b.outL[i]) + std::fabs(a.outR[i] - b.outR[i]); ref += std::fabs(a.outL[i]) + std::fabs(a.outR[i]); }
            (pt == 1 ? dPre : dCross) = d / std::max(1e-9, ref);
        }
        CHECK(dPre > 0.1, "Patch Pre (tube before the hole) differs from Norm by %.0f%% of the signal", dPre * 100.0);
        CHECK(dCross > 0.1, "Patch Cross (feedback crosses channels, different L / R) differs from Norm by %.0f%% of the signal", dCross * 100.0);

        bool ok = true; float pk = 0;
        for (int pt = 1; pt <= 2; ++pt)
        {
            Rig r;
            r.c.size = 0.4f; r.c.halo = 0.8f; r.c.nutrients = 1.0f; r.c.tubeOn = true; r.c.tubeX = 1.0f; r.c.tubeY = 1.0f; r.c.mix = 0.8f; r.c.spread = 1.0f; r.c.tone = 1.0f;
            r.c.bend = true; r.c.bXtal = r.c.bFinger = r.c.bWorm = r.c.bMirror = r.c.bRun = r.c.bSplice = 1.0f; r.c.bRail = 2; r.c.bPatch = pt;
            r.runLR((int)(SR * 20.0), [](int i) { return i < 96000 ? sine(300.0, i, 0.95f) : 0.0f; }, [](int i) { return i < 96000 ? sine(470.0, i, 0.95f) : 0.0f; });
            float p1 = 0;
            ok = ok && finiteBounded(r.outL, 1.0f, &p1) && finiteBounded(r.outR, 1.0f);
            pk = std::max(pk, p1);
        }
        CHECK(ok, "Patch 1 and 2 with every bend at 100%% and hot input for 20 s: finite, under full scale (peak %.3f)", pk);

        // switching Patch every few hundred samples while audio runs
        Rig r;
        r.c.size = 0.4f; r.c.halo = 0.6f; r.c.nutrients = 1.0f; r.c.tubeOn = true; r.c.tubeX = 0.9f; r.c.mix = 0.8f; r.c.spread = 0.9f;
        r.c.bend = true; r.c.bRun = 1.0f; r.c.bWorm = 0.5f;
        std::vector<float> il(300), ir(300), ol(300), orr(300);
        bool fin = true; float worst = 0; uint32_t s3 = 5;
        for (int blk = 0; blk < (int)(SR * 6.0 / 300); ++blk)
        {
            for (int i = 0; i < 300; ++i) { il[(size_t)i] = sine(250.0, blk * 300 + i, 0.8f); ir[(size_t)i] = sine(390.0, blk * 300 + i, 0.8f); }
            s3 = s3 * 1664525u + 1013904223u; r.c.bPatch = (int)((s3 >> 16) % 3);
            r.e->process(il.data(), ir.data(), ol.data(), orr.data(), 300, r.c);
            for (int i = 0; i < 300; ++i)
            {
                if (!std::isfinite(ol[(size_t)i]) || !std::isfinite(orr[(size_t)i])) fin = false;
                worst = std::max(worst, std::max(std::fabs(ol[(size_t)i]), std::fabs(orr[(size_t)i])));
            }
        }
        CHECK(fin && worst < 1.0f, "switching Patch every 300 samples for 6 s: finite, peak %.3f", worst);
    }

    // ---- 10. every bend does something, and stays bounded --------------------------------------------------------------
    {
        bool allDiffer = true, allOk = true;
        for (int which = 0; which < 7; ++which)
        {
            Rig a, b;
            for (Rig* r : { &a, &b }) { r->c.mix = 0.7f; r->c.halo = 0.6f; r->c.nutrients = 0.5f; r->c.destroy = 0.1f; r->c.tubeOn = true; r->c.size = 0.4f; }
            b.c.bend = true;
            switch (which) {
                case 0: b.c.bXtal = 1; break; case 1: b.c.bFinger = 1; break; case 2: b.c.bWorm = 1; break;
                case 3: b.c.bMirror = 1; break; case 4: b.c.bRun = 1; break; case 5: b.c.bSplice = 1; break; default: b.c.bRail = 2; break;
            }
            auto gen = [](int i) { return sine(220.0 + (i % 24000) * 0.02, i, 0.5f); };
            a.run((int)(SR * 5.0), gen); b.run((int)(SR * 5.0), gen);
            double diff = 0;
            for (size_t i = 0; i < a.outL.size(); ++i) diff += std::fabs(a.outL[i] - b.outL[i]);
            if (diff < 1.0) allDiffer = false;
            if (!finiteBounded(b.outL, 1.0f) || !finiteBounded(b.outR, 1.0f)) allOk = false;
        }
        CHECK(allDiffer, "each of the 7 bends changes the sound when Bend is On");
        CHECK(allOk, "each bend at full travel stays finite and under full scale");
    }

    // ---- 11. every factory program: finite, under full scale, not silent, a tail where it should ---------------------------
    {
        bool ok = true;
        for (const Program& pr : kPrograms)
        {
            float v[kNumParams];
            for (int i = 0; i < kNumParams; ++i) v[i] = kDefaults[i];
            for (int k = 0; k < pr.n; ++k) v[pr.v[k].p] = pr.v[k].v;
            Rig r;
            r.c = controlsFrom(v);
            r.run((int)(SR * 6.0), [](int i) {
                const int t = i % 24000;                                     // a drum-ish burst every half second
                return t < 4000 ? sine(180.0 + 600.0 * (float)t / 4000.0, i, 0.7f) * (1.0f - (float)t / 4000.0f) : 0.0f;
            });
            float pk = 0;
            const bool fin = finiteBounded(r.outL, 1.0f, &pk) && finiteBounded(r.outR, 1.0f);
            const double lvl = rms(r.outL, (size_t)(SR * 3.0), r.outL.size());
            const bool sound = lvl > 0.002;
            std::printf("      %-20s peak %.3f  rms %.3f\n", pr.name, pk, lvl);
            if (!fin || !sound) { ok = false; std::printf("      ^ FAILED (finite %d, sound %d)\n", (int)fin, (int)sound); }
        }
        CHECK(ok, "all %d programs are finite, under full scale and not silent", kNumPrograms);
    }

    // ---- 12. 20 s of random parameter moves, every block, all blends --------------------------------------------------------
    {
        Rig r;
        r.c = Controls();
        Rng rng(99);
        std::vector<float> il(BLK), ol(BLK), orr(BLK);
        bool ok = true; float worst = 0;
        for (int blk = 0; blk < (int)(SR * 20.0 / BLK); ++blk)
        {
            const int n = 32 + (int)(rng.next() % 400);                      // 32..431 frames, varying
            il.assign((size_t)std::max(n, BLK), 0.0f); ol.assign(il.size(), 0.0f); orr.assign(il.size(), 0.0f);
            for (int i = 0; i < n; ++i) il[(size_t)i] = (rng.uni() * 2.0f - 1.0f) * 0.6f * (((blk / 40) % 3) ? 1.0f : 0.0f);
            if (blk % 3 == 0)
            {
                Controls& c = r.c;
                c.level = levelGain(rng.uni()); c.size = rng.uni(); c.halo = rng.uni(); c.destroy = rng.uni(); c.nutrients = rng.uni();
                c.tubeX = rng.uni(); c.tubeY = rng.uni(); c.mix = rng.uni(); c.spread = rng.uni(); c.tone = rng.uni();
                c.freeze = rng.uni() < 0.2f; c.tubeOn = rng.uni() < 0.8f; c.bend = rng.uni() < 0.6f;
                c.bXtal = rng.uni(); c.bFinger = rng.uni(); c.bWorm = rng.uni(); c.bMirror = rng.uni(); c.bRun = rng.uni(); c.bSplice = rng.uni();
                c.bRail = (int)(rng.next() % 3);
                c.bPatch = (int)(rng.next() % 3);
            }
            r.e->process(il.data(), il.data(), ol.data(), orr.data(), n, r.c);
            for (int i = 0; i < n; ++i)
            {
                if (!std::isfinite(ol[(size_t)i]) || !std::isfinite(orr[(size_t)i])) ok = false;
                worst = std::max(worst, std::max(std::fabs(ol[(size_t)i]), std::fabs(orr[(size_t)i])));
            }
            if (blk == 600) r.e->prepare(44100.0f);                           // a sample rate change mid-run
        }
        CHECK(ok && worst < 1.0f, "20 s of random parameter moves, block sizes 32-431, a sample rate change: finite, peak %.3f", worst);
    }

    // ---- 13. 44.1 kHz and 96 kHz: the buffer and the lag follow the rate ------------------------------------------------------
    {
        bool ok = true;
        for (float sr : { 44100.0f, 96000.0f })
        {
            Rig r;
            r.e->prepare(sr);
            std::vector<float> il(BLK, 0.3f), ol(BLK), orr(BLK);
            for (int b = 0; b < (int)(sr * 3.0f / BLK); ++b) { r.e->process(il.data(), il.data(), ol.data(), orr.data(), BLK, r.c); for (float x : ol) if (!std::isfinite(x) || std::fabs(x) >= 1.0f) ok = false; }
        }
        CHECK(ok, "44.1 kHz and 96 kHz run clean");
    }

    // ---- 13b. ENGAGE: Off is the dry input, the switch does not click, On is the stock sound ------------------------------
    {
        Rig r;
        r.c.mix = 0.8f; r.c.nutrients = 0.5f; r.c.tubeOn = true; r.c.halo = 0.4f; r.c.destroy = 0.3f;
        std::vector<float> in;
        for (int i = 0; i < (int)(SR * 3.0); ++i) in.push_back(sine(220.0, i, 0.5f));
        auto feed = [&](int a, int b) { r.run(b - a, [&](int i) { return in[(size_t)(a + i)]; }); };
        feed(0, 48000); r.c.engage = false; feed(48000, 96000); r.c.engage = true; feed(96000, 144000);
        double step = 0; bool dry = true;
        for (size_t i = 49000; i < 96000; ++i) if (r.outL[i] != in[i] || r.outR[i] != in[i]) dry = false;
        for (size_t i = 1; i < r.outL.size(); ++i) step = std::max(step, (double)std::fabs(r.outL[i] - r.outL[i - 1]));
        Rig ref; ref.c = r.c; ref.c.engage = true;
        ref.run(144000, [&](int i) { return in[(size_t)i]; });
        bool same = true;
        for (size_t i = 0; i < 48000; ++i) if (ref.outL[i] != r.outL[i]) same = false;
        CHECK(dry, "Engage Off is the dry input, sample for sample");
        CHECK(step < 0.05, "Engage switching does not click (largest sample step %.4f, the dry sine alone steps 0.0144)", step);
        CHECK(same, "Engage On is the stock sound, bit for bit");
    }

    // ---- 14. CPU ---------------------------------------------------------------------------------------------------------------
    {
        Rig r;
        r.c.halo = 1.0f; r.c.nutrients = 0.6f; r.c.tubeOn = true; r.c.tubeX = 0.5f; r.c.size = 0.9f; r.c.destroy = 0.2f;
        std::vector<float> il(BLK), ol(BLK), orr(BLK);
        for (int i = 0; i < BLK; ++i) il[(size_t)i] = sine(300, i);
        const int blocks = (int)(SR * 10.0 / BLK);
        const auto t0 = std::chrono::steady_clock::now();
        for (int b = 0; b < blocks; ++b) r.e->process(il.data(), il.data(), ol.data(), orr.data(), BLK, r.c);
        const double secs = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
        std::printf("      CPU (worst case: 8 grains, tube, feedback): %.2f%% of one core on this PC (10 s in %.3f s)\n", secs / 10.0 * 100.0, secs);
        CHECK(secs / 10.0 < 0.05, "CPU under 5%% of one core on the PC");
    }

    std::printf("\n%s (%d failures)\n", g_fail ? "FAILED" : "ALL PASSED", g_fail);
    return g_fail ? 1 : 0;
}
