// Riftz.cpp - Riftz: a time-hole effect for standalone MPCs. Inspired by Freakshow Industries' Pocket Dimension; our own
// design and our own DSP.
//
// SPDX-License-Identifier: MIT
//
// The audio lives in src/riftz_engine.h (shared with the DSP tests), the parameter list and value curves in
// src/riftz_params.h. Signal flow, in one line: input -> 2 s capture buffer -> 8 Hann grains (Size, Halo, Destroy)
// -> tube (X, Y) -> wet, which is fed back into the buffer through a lowpass and a soft clip (Nutrients); Freeze stops
// the write. Dry + wet -> Mix -> Level. BENT adds eight circuit bends that do nothing while Bend is Off.
//
// Threads: none. process() is the only code that touches the engine. prepare() and reset() may arrive on another
// thread while process() runs (host contract), so they only raise flags; the work happens at the start of the next
// block. Effects get no MIDI on the MPC, so there is no MIDI code.

#include "mpc_plugin.h"
#include "gc_preset_report.h"   // the MPC's knobs follow a preset pick
#include "riftz_engine.h"
#include "riftz_params.h"

#include <atomic>
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <memory>
#include <string>
#include <vector>

using namespace riftzp;

class Riftz : public mpc::Plugin
{
public:
    Riftz() : mpc::Plugin(makeInfo()), engine_(new riftz::Engine())
    {
        using namespace mpc;
        auto knob = [&](const char* id, const char* name, float def) { addParam(floatParam(id, name, 0.0f, 1.0f, def, "", 3)); };
        auto flag = [&](const char* id, const char* name, bool def) { addParam(boolParam(id, name, def)); };
        knob("level", "Level", 0.75f);                  // 0: harmless master level
        knob("size", "Size", 0.5f);                     // grain length 20..400 ms
        knob("halo", "Halo", 0.3f);                     // spray: density + position scatter
        knob("destroy", "Destroy", 0.0f);               // forward -> slowed -> reversed -> frozen stutter
        knob("nutrients", "Nutrients", 0.25f);          // regeneration
        knob("tubex", "Tube X", 0.2f);                  // tube drive
        knob("tubey", "Tube Y", 0.3f);                  // tube even <-> odd bias
        flag("freeze", "Freeze", false);                // hold the hole
        knob("mix", "Mix", 0.5f);                       // dry / wet
        knob("spread", "Spread", 0.3f);                 // grain pan spread
        knob("tone", "Tone", 0.6f);                     // feedback lowpass
        flag("tube", "Tube", true);                     // tube in / out
        // BENT page: circuit bends. Plugin-only; every one is inert while Bend is down.
        knob("b_xtal", "Xtal", 0.0f);
        knob("b_finger", "Finger", 0.0f);
        knob("b_worm", "Wormhole", 0.0f);
        knob("b_mirror", "Mirror", 0.0f);
        knob("b_run", "Runaway", 0.0f);
        knob("b_splice", "Splice", 0.0f);
        addParam(choiceParam("b_rail", "Rail", { "15V", "9V", "Starve" }, 0));
        flag("b_bend", "Bend", false);
        flag("engage", "Engage", true);               // 20: footswitch, Off = bypass
        addParam(choiceParam("b_patch", "Patch", { "Norm", "Pre", "Cross" }, 0));   // 21: BENT re-patch (inert while Bend is down)
        if (numParams() != kNumParams) mpc::log("Riftz: parameter count mismatch");
        addPrograms();
    }

    static mpc::PluginInfo makeInfo()
    {
        mpc::PluginInfo info;
        info.name = "Riftz";
        info.vendor = "GreasyCratez";
        info.uniqueId = MPC_FOURCC('R', 'i', 'f', 't');
        info.version = 3020;
        info.isInstrument = false;
        info.numInputs = 2;
        info.numOutputs = 2;
        return info;
    }

    void prepare(double sampleRate, int maxBlockSize) override
    {
        (void)maxBlockSize;
        if (sampleRate != preparedSr_) { preparedSr_ = sampleRate; wantPrepare_.store(true, std::memory_order_release); }
        wantReset_.store(true, std::memory_order_release);
    }
    void reset() override { wantReset_.store(true, std::memory_order_release); }

    void process(mpc::ProcessContext& ctx) override
    {
        riftz::Engine& e = *engine_;
        if (wantPrepare_.exchange(false, std::memory_order_acq_rel))
        {
            e.prepare((float)(preparedSr_ > 0 ? preparedSr_ : 48000.0));      // prepare() clears the hole too
            wantReset_.store(false, std::memory_order_relaxed);
        }
        else if (wantReset_.exchange(false, std::memory_order_acq_rel)) e.resetDsp();

        float v[kNumParams];
        for (int i = 0; i < kNumParams; ++i) v[i] = get(i);
        const riftz::Controls c = riftz::controlsFrom(v);
        float* outL = ctx.outputs[0];
        float* outR = ctx.numOutputs > 1 ? ctx.outputs[1] : ctx.outputs[0];
        const float* inL = (ctx.inputs && ctx.numInputs > 0) ? ctx.inputs[0] : nullptr;
        const float* inR = (ctx.inputs && ctx.numInputs > 1) ? ctx.inputs[1] : inL;
        e.process(inL, inR, outL, outR, ctx.numFrames, c);
    }

    bool formatValue(int index, float v, std::string& out) override
    {
        char b[48];
        auto pct = [&](float x) { std::snprintf(b, sizeof b, "%d%%", (int)std::lround(x * 100.0f)); out = b; return true; };
        switch (index)
        {
            case kLevel: std::snprintf(b, sizeof b, "%+.1f dB", 20.0f * std::log10(std::max(1e-4f, levelGain(v)))); out = b; return true;
            case kSize: std::snprintf(b, sizeof b, "%d ms", (int)std::lround(sizeMs(v))); out = b; return true;
            case kHalo: case kNutrients: case kTubeX: case kMix: case kSpread: return pct(v);
            case kDestroy:
            {
                const Destroy d = destroyOf(v);
                if (d.stutter > 0.0f) std::snprintf(b, sizeof b, "stutter %d%%", (int)std::lround(d.stutter * 100.0f));
                else if (d.rate < -0.02f) std::snprintf(b, sizeof b, "rev %.2fx", -d.rate);
                else if (std::fabs(d.rate) <= 0.02f) std::snprintf(b, sizeof b, "stopped");
                else std::snprintf(b, sizeof b, "%.2fx", d.rate);
                out = b; return true;
            }
            case kTubeY:
                if (v < 0.02f) { out = "odd"; return true; }
                std::snprintf(b, sizeof b, "%d%% even", (int)std::lround(v * 100.0f)); out = b; return true;
            case kTone:
            {
                const float hz = toneHz(v);
                if (hz >= 1000.0f) std::snprintf(b, sizeof b, "%.1f kHz", hz / 1000.0f); else std::snprintf(b, sizeof b, "%d Hz", (int)hz);
                out = b; return true;
            }
            case kBXtal: case kBFinger: case kBWorm: case kBMirror: case kBRun: case kBSplice:
                if (v < 0.005f) { out = "Off"; return true; }
                return pct(v);
            default: return false;
        }
    }

private:
    void addPrograms()
    {
        for (const Program& pr : kPrograms)
        {
            std::vector<float> p(kDefaults, kDefaults + kNumParams);
            for (int k = 0; k < pr.n; ++k) p[(size_t)pr.v[k].p] = pr.v[k].v;
            addProgram(pr.name, p);
        }
    }

    std::unique_ptr<riftz::Engine> engine_;
    std::atomic<bool> wantPrepare_{ true }, wantReset_{ true };
    double preparedSr_ = 48000.0;
};

GC_PLUGIN_ENTRY(Riftz)
