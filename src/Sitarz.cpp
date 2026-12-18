// Sitarz.cpp - Sitarz: an electric-sitar pedal for standalone MPCs, modelled on the polyphonic sitar-emulator pedal
// type: a plucked, bendable LEAD voice with a buzzing bridge and 13 SYMPATHETIC strings tuned to a key and scale, every
// control on the pedal's own ranges, plus our own output level, mix, string width and a BENT page of bends.
//
// SPDX-License-Identifier: MIT
//
// The DSP lives in src/sitar_engine.h, the parameter list in src/sitar_params.h (both shared with the tests). This file
// feeds the engine and does what the pedal's microcontroller does: the ten preset slots (and W, the knobs as they are)
// and the two expression jacks.
//
// Threads: built the MoodRing 0.1.3 / Scrubz way. Sitarz never calls the host (bar the preset report after a program
// pick, gc_preset_report.h), never writes its own parameters and starts no threads:
//   * LEDs are drawn by the skin straight from the footswitch parameters.
//   * SAVE acts on any change of its parameter (each touch flips it), so nothing has to reset it.
//   * A preset slot works like the pedal's: loading one changes the sound, not the knobs. Each stored value plays until
//     its control is moved, then the control takes over (the pedal's blinking PRESET LED: "modified but still
//     loaded"). Turning the selector to W unloads it (updatePresetHold, audio thread only).
//   * prepare()/reset() can arrive on the UI thread while process() runs (host contract), so they only raise a flag
//     and the engine is reset at the start of the next block, on the audio thread.
//
// MIDI: the pedal has none, and the MPC gives effects no MIDI, so there is no MIDI code.

#include "mpc_plugin.h"
#include "gc_preset_report.h"   // the MPC's knobs follow a preset pick
#include "sitar_engine.h"
#include "sitar_params.h"
#include "sitar_programs.h"

#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <string>
#include <thread>   // std::this_thread::yield only: Sitarz starts no threads
#include <vector>

using namespace stp;

namespace {
constexpr int kSlots = 10;   // the pedal's presets 1..9 and X
}

class Sitarz : public mpc::Plugin
{
public:
    Sitarz() : mpc::Plugin(makeInfo())
    {
        using namespace mpc;
        auto knob = [&](const char* id, const char* name, int idx) { addParam(floatParam(id, name, 0.0f, 127.0f, defaultValue(idx), "", 0)); };
        auto choice = [&](const char* id, const char* name, std::vector<std::string> c, int idx) { addParam(choiceParam(id, name, std::move(c), (int)defaultValue(idx))); };
        // param 0: LEVEL (ours; the pedal has three level knobs but no master, and the host nudges parameter 0 on load)
        knob("level", "Level", kLevel);              // output level, square law: 100 = unity, 127 = +4.2 dB
        // the pedal face
        knob("dry", "Dry", kDry);                   // the input on MAIN OUT: off .. +2 dB
        knob("lead", "Lead", kLead);                 // the plucked lead voice: off .. +2 dB
        knob("sym", "Sympathetic", kSym);           // the sympathetic strings: off .. +6 dB
        knob("leadtimbre", "Lead Timbre", kLeadTimbre);    // the lead's buzz: duller and rounder .. sharper and buzzier
        knob("symtimbre", "Sym Timbre", kSymTimbre);      // the same for the strings
        choice("key", "Key", { "C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B" }, kKey);
        choice("scale", "Scale", { "Major", "Minor", "Exotic", "Kafi", "Yaman", "Penta", "Sa-Pa" }, kScale);
        addParam(intParam("decay", "Decay", 0, 9, (int)defaultValue(kDecay)));             // the lead's decay, 0 shortest .. 9 longest (default 3)
        addParam(intParam("mod", "Modulation", 0, 9, (int)defaultValue(kMod)));          // the strings' drift (tanpura), 0 = off
        addParam(intParam("q", "Q", 0, 4, (int)defaultValue(kQ)));                     // natural .. synthetic and sharp (default 4)
        choice("bendrange", "Bend Range", { "1", "2", "3", "4", "5", "6", "7", "8", "9", "10", "11", "Oct" }, kBendRange);
        addParam(boolParam("drone", "Drone", false));              // PRESET footswitch held: the strings frozen (latched)
        addParam(boolParam("engage", "Engage", defaultValue(kEngage) > 0.5f));             // BYPASS footswitch
        choice("preset", "Preset", { "W", "1", "2", "3", "4", "5", "6", "7", "8", "9", "X" }, kPreset);
        // outboard
        { Param p = boolParam("save", "Save", false); p.automatable = false; addParam(p); }
        knob("pitchexp", "Pitch Exp", kPitchExp);         // the PITCH EXP pedal: heel = no bend, toe = the full BEND RANGE up
        addParam(boolParam("pitchon", "Pitch Exp On", false));
        knob("droneexp", "Drone Exp", kDroneExp);         // the DRONE EXP pedal: heel = strings muted, toe = SYMPATHETIC LEVEL
        addParam(boolParam("droneon", "Drone Exp On", false));
        addParam(boolParam("symout", "Sym Out", false));           // SYMPATHETIC OUT plugged: strings alone on the right
        knob("mix", "Mix", kMix);                  // ours: 0 = the input, 127 = the pedal
        knob("width", "Width", kWidth);               // ours: how far the strings spread across the stereo field
        // BENT page: bends on the DSP board. Plugin-only; all inert while Bend is down (the stock pedal, bit for bit).
        knob("b_bridge", "Bridge", kBBridge);            // the bridge filed flat: the buzz turns to a ring-mod snarl
        knob("b_detune", "Detune", kBDetune);            // the taraf knocked out of tune, each string its own way
        knob("b_runaway", "Runaway", kBRunaway);          // the string loops past unity: they swell on their own
        knob("b_clock", "Clock", kBClock);              // the DSP clock starved: the wet path aliases
        knob("b_tracker", "Tracker", kBTracker);          // the pitch tracker slips: plucks jump octaves and fifths
        knob("b_swell", "Swell", kBSwell);              // the pluck envelope wired backwards: notes swell in
        choice("b_taraf", "Taraf", { "Stock", "Octaves", "Chromatic" }, kBTaraf);   // the taraf restrung
        addParam(boolParam("b_bend", "Bend", false));              // the master toggle: down = stock
        if (numParams() != kNumParams) mpc::log("Sitarz: parameter count mismatch");
        for (int i = 0; i < numParams() && i < kNumParams; ++i)
            if (param(i).def != defaultValue(i)) mpc::log("Sitarz: parameter default mismatch");

        addPrograms();
        engine_.prepare(48000.0f);   // coefficients ready even if a host skipped prepare(); redone on the audio thread
        for (int i = 0; i < kNumParams; ++i) { eff_[i].store(getNormalised(i)); held_[i].store(false); }
        for (int k = 0; k < kSlots; ++k) loadFactorySlot(k);   // slots 1..9 and X start filled, like a pedal with presets
    }

    void prepare(double sampleRate, int /*maxBlockSize*/) override
    {
        pendingFs_.store(sampleRate > 1000.0 ? sampleRate : 48000.0, std::memory_order_release);
        resetPending_.store(true, std::memory_order_release);
    }

    void reset() override { resetPending_.store(true, std::memory_order_release); }

    void process(mpc::ProcessContext& ctx) override
    {
        const double newFs = pendingFs_.exchange(0.0, std::memory_order_acq_rel);
        if (newFs > 0.0) { fs_ = newFs; engine_.prepare((float)fs_); resetPending_.store(true); }
        if (resetPending_.exchange(false, std::memory_order_acq_rel)) audioReset();
        int ready = kStageReady;
        if (stage_.compare_exchange_strong(ready, kStageReading, std::memory_order_acq_rel))
        {
            applyStaged();
            stage_.store(kStageIdle, std::memory_order_release);
        }
        updatePresetHold();

        const int n = ctx.numFrames;
        if (ctx.numInputs < 1 || ctx.numOutputs < 1 || !ctx.inputs || !ctx.outputs) return;
        const float* inL = ctx.inputs[0];
        const float* inR = ctx.numInputs > 1 ? ctx.inputs[1] : ctx.inputs[0];
        float* outL = ctx.outputs[0];
        float* outR = ctx.numOutputs > 1 ? ctx.outputs[1] : ctx.outputs[0];
        if (!inL || !outL || n <= 0) return;
        if (!inR) inR = inL;
        if (!outR) outR = outL;

        float v[kNumParams];
        for (int i = 0; i < kNumParams; ++i) v[i] = eff(i);
        const stz::Settings s = toSettings(v);
        engine_.set(s);
        if (outR == outL)
        {
            // mono output: process into a scratch right channel so the in-place contract holds for both
            for (int done = 0; done < n;)
            {
                const int blk = std::min(kChunk, n - done);
                engine_.process(inL + done, inR + done, outL + done, scratch_, blk);
                done += blk;
            }
            return;
        }
        engine_.process(inL, inR, outL, outR, n);
    }

    bool formatValue(int index, float v, std::string& out) override
    {
        char buf[48];
        const int iv = (int)std::lround(v);
        auto pct = [&](float x) { std::snprintf(buf, sizeof buf, "%d %%", (int)std::lround(x / 127.0f * 100.0f)); return std::string(buf); };
        auto db = [&](float g) {
            if (g <= 1e-6f) return std::string("Off");
            std::snprintf(buf, sizeof buf, "%+.1f dB", 20.0 * std::log10((double)g));
            return std::string(buf);
        };
        switch (index)
        {
            case kLevel: out = db(stz::outGain(v)); return true;
            case kDry: out = db(stz::dryGain(v)); return true;
            case kLead: out = db(stz::leadGain(v)); return true;
            case kSym: out = db(stz::symGain(v)); return true;
            case kLeadTimbre: case kSymTimbre: case kWidth: out = pct(v); return true;
            case kMix:
                if (iv >= 127) out = "Pedal";
                else if (iv <= 0) out = "Input";
                else out = pct(v);
                return true;
            case kDecay:
            {
                const double t60 = 6.91 * (double)stz::decayTau(iv);
                std::snprintf(buf, sizeof buf, t60 < 1.0 ? "%d (%.2f s)" : "%d (%.1f s)", iv, t60);
                out = buf; return true;
            }
            case kMod:
                if (iv <= 0) { out = "Off"; return true; }
                std::snprintf(buf, sizeof buf, "%d (%.2f Hz)", iv, (double)stz::modRate(iv));
                out = buf; return true;
            case kPitchExp:
            {
                const int r = stz::bendSemis(getInt(kBendRange));
                std::snprintf(buf, sizeof buf, "+%.2f st", (double)(stz::n127(v) * (float)r));
                out = buf; return true;
            }
            case kDroneExp: out = iv <= 0 ? "Muted" : pct(v); return true;
            case kBBridge: case kBDetune: case kBRunaway: case kBClock: case kBTracker: case kBSwell:
                out = iv <= 0 ? "Off" : pct(v); return true;
            case kSave: out = ""; return true;
            default: break;
        }
        if (index < kNumParams && param(index).kind == mpc::Param::Kind::Float)
        {
            std::snprintf(buf, sizeof buf, "%d", iv);
            out = buf; return true;
        }
        return false;
    }

    // ----- preset slots: saved with the project ---------------------------------------------------------------
    // "STZ1" | u32 nParams | 10 x slot {u8 valid, f32 x n} | held {u8 x n} | held values {f32 x n}
    void saveExtraState(std::vector<uint8_t>& out) override
    {
        out.clear();
        auto put = [&](const void* p, size_t n) { const uint8_t* b = (const uint8_t*)p; out.insert(out.end(), b, b + n); };
        const uint32_t magic = kMagic, np = kNumParams;
        put(&magic, 4); put(&np, 4);
        for (const SlotA& sl : slots_)
        {
            const uint8_t valid = sl.valid.load() ? 1 : 0;
            put(&valid, 1);
            for (const auto& v : sl.v) { const float f = v.load(); put(&f, 4); }
        }
        for (const auto& h : held_) { const uint8_t b = h.load() ? 1 : 0; put(&b, 1); }
        for (const auto& e : eff_) { const float f = e.load(); put(&f, 4); }
    }

    void loadExtraState(const uint8_t* data, size_t size) override
    {
        uint32_t magic = 0, np = 0;
        if (data == nullptr || size < 8) return;
        std::memcpy(&magic, data, 4); std::memcpy(&np, data + 4, 4);
        if (magic != kMagic || np == 0 || np > (uint32_t)kNumParams) return;
        const size_t slotBytes = 1 + sizeof(float) * np;
        if (size < 8 + kSlots * slotBytes + np * (1 + sizeof(float))) return;
        for (;;)
        {
            int st = stage_.load(std::memory_order_acquire);
            if (st != kStageReading && stage_.compare_exchange_weak(st, kStageWriting, std::memory_order_acq_rel)) break;
            std::this_thread::yield();
        }
        size_t pos = 8;
        for (int k = 0; k < kSlots; ++k)
        {
            staged_.valid[k] = data[pos] != 0; pos += 1;
            for (int i = (int)np; i < kNumParams; ++i) staged_.v[k][i] = getNormalised(i);
            std::memcpy(staged_.v[k], data + pos, sizeof(float) * np); pos += sizeof(float) * np;
        }
        for (int i = 0; i < kNumParams; ++i) staged_.held[i] = i < (int)np && data[pos + i] != 0;
        pos += np;
        for (int i = (int)np; i < kNumParams; ++i) staged_.heldV[i] = getNormalised(i);
        std::memcpy(staged_.heldV, data + pos, sizeof(float) * np);
        stage_.store(kStageReady, std::memory_order_release);
    }

private:
    static constexpr uint32_t kMagic = 0x315A5453;   // "STZ1"
    static constexpr int kChunk = 256;
    struct SlotA { std::atomic<bool> valid; std::atomic<float> v[kNumParams]; };
    struct Staged { bool valid[kSlots]; float v[kSlots][kNumParams]; bool held[kNumParams]; float heldV[kNumParams]; };

    static mpc::PluginInfo makeInfo()
    {
        mpc::PluginInfo i;
        i.name = "Sitarz";
        i.vendor = "GreasyCratez";
        i.uniqueId = MPC_FOURCC('S', 't', 'r', 'z');   // == "uid" in plugin.json
        i.version = 1000;
        i.isInstrument = false;
        i.numInputs = 2;
        i.numOutputs = 2;
        i.sendsMidi = false;   // the pedal has no MIDI; the MPC gives effects none (host contract)
        i.wantsMidi = false;
        i.tailSamples = 6 * 48000;   // the strings ring for up to about 6 s (Q 4)
        return i;
    }

    // What a preset stores (the maker's manual): the five knobs plus KEY, DECAY, MODULATION, Q and PITCH BEND.
    static bool inPreset(int i)
    {
        return i == kDry || i == kLead || i == kSym || i == kLeadTimbre || i == kSymTimbre || i == kKey || i == kScale
               || i == kDecay || i == kMod || i == kQ || i == kBendRange;
    }

    float eff(int i) const { return param(i).toPlain(eff_[i].load(std::memory_order_relaxed)); }

    // Audio thread only. The preset slots, the pedal's way (see the header comment).
    void updatePresetHold()
    {
        const int pr = std::clamp(getInt(kPreset), 0, kSlots);
        const float sv = getNormalised(kSave);
        if (sv != lastSave_)
        {
            lastSave_ = sv;
            if (pr >= 1)
            {
                SlotA& sl = slots_[pr - 1];
                for (int i = 0; i < kNumParams; ++i) sl.v[i].store(inPreset(i) ? eff_[i].load() : 0.0f);
                sl.valid.store(true);
            }
        }
        if (pr != lastPreset_)
        {
            lastPreset_ = pr;
            const bool recall = pr >= 1 && slots_[pr - 1].valid.load();
            for (int i = 0; i < kNumParams; ++i)
            {
                const bool hold = recall && inPreset(i);
                held_[i].store(hold);
                if (hold) { eff_[i].store(slots_[pr - 1].v[i].load()); heldAt_[i] = getNormalised(i); }
            }
        }
        for (int i = 0; i < kNumParams; ++i)
        {
            const float cur = getNormalised(i);
            if (held_[i].load(std::memory_order_relaxed))
            {
                if (cur == heldAt_[i]) continue;
                held_[i].store(false, std::memory_order_relaxed);
            }
            eff_[i].store(cur, std::memory_order_relaxed);
        }
    }

    void audioReset()
    {
        engine_.reset();
        lastSave_ = getNormalised(kSave);
        // A reset (transport, load, sample-rate change) must not unload a recalled slot: the held values and the
        // selector stay as they are. A slot already selected when the first block runs is recalled by
        // updatePresetHold, because lastPreset_ starts at W.
        for (int i = 0; i < kNumParams; ++i)
            if (!held_[i].load()) eff_[i].store(getNormalised(i));
    }

    void applyStaged()
    {
        for (int k = 0; k < kSlots; ++k)
        {
            for (int i = 0; i < kNumParams; ++i) slots_[k].v[i].store(staged_.v[k][i]);
            slots_[k].valid.store(staged_.valid[k]);
            if (!staged_.valid[k]) loadFactorySlot(k);   // an older project that never saved this slot: the factory sound
        }
        for (int i = 0; i < kNumParams; ++i)
        {
            const bool hold = staged_.held[i] && inPreset(i);
            held_[i].store(hold);
            if (hold) { eff_[i].store(staged_.heldV[i]); heldAt_[i] = getNormalised(i); }
        }
        lastPreset_ = std::clamp(getInt(kPreset), 0, kSlots);   // the restored hold stands; do not recall over it
    }

    // Slot k (0 = preset 1 .. 9 = X) holds factory program k + 1 (Soul Sitar .. Glass Harp) until the user SAVEs over it.
    // Only what a preset stores is kept (inPreset); the rest of the program is left to the knobs.
    void loadFactorySlot(int k)
    {
        const auto& list = programs();
        const size_t pi = std::min((size_t)k + 1, list.size() - 1);
        const std::vector<float> pv = programValues(list[pi]);
        for (int i = 0; i < kNumParams; ++i)
            slots_[k].v[i].store(inPreset(i) ? param(i).toNormalised(pv[(size_t)i]) : 0.0f);
        slots_[k].valid.store(true);
    }

    // ----- factory programs (src/sitar_programs.h, shared with the tests) ---------------------------------------
    void addPrograms()
    {
        for (const ProgDef& p : programs())
        {
            const std::vector<float> v = programValues(p);
            addProgram(p.name, v);
        }
    }

    stz::Engine engine_;
    double fs_ = 48000.0;
    float scratch_[kChunk] = {};
    // deferred prepare / reset (set from any thread, done on the audio thread)
    std::atomic<double> pendingFs_{ 0.0 };
    std::atomic<bool> resetPending_{ true };
    // preset slots
    SlotA slots_[kSlots];
    std::atomic<float> eff_[kNumParams];
    std::atomic<bool> held_[kNumParams];
    float heldAt_[kNumParams] = {};
    float lastSave_ = 0.0f;
    int lastPreset_ = 0;
    enum { kStageIdle, kStageWriting, kStageReady, kStageReading };
    Staged staged_{};
    std::atomic<int> stage_{ kStageIdle };
};

GC_PLUGIN_ENTRY(Sitarz)
