// sitar_programs.h - Sitarz parameter defaults and factory programs, and how a full set of parameter values becomes
// engine settings. Shared by the plugin (src/Sitarz.cpp) and the tests, so the tests render the programs that ship.
//
// SPDX-License-Identifier: MIT

#pragma once

#include "sitar_engine.h"
#include "sitar_params.h"

#include <algorithm>
#include <cmath>
#include <initializer_list>
#include <vector>

namespace stp {

// Every parameter's default, on its plain scale (knobs 0..127; choices and ints as their index; toggles 0 / 1).
inline float defaultValue(int i)
{
    switch (i)
    {
        case kLevel: return 100.0f;
        case kDry: return 76.0f;
        case kLead: return 88.0f;
        case kSym: return 72.0f;
        case kLeadTimbre: case kSymTimbre: return 64.0f;
        case kKey: return 0.0f;           // C
        case kScale: return 1.0f;         // Minor
        case kDecay: return 3.0f;         // the manual's default
        case kMod: return 0.0f;
        case kQ: return 4.0f;             // the manual's default
        case kBendRange: return 1.0f;     // 2 semitones, the manual's default
        case kEngage: return 1.0f;
        case kMix: return 127.0f;
        case kWidth: return 80.0f;
        default: return 0.0f;
    }
}

struct KV { int p; float v; };
struct ProgDef { const char* name; std::vector<KV> kv; };

// Key 0 C .. 11 B. Scale 0 Major, 1 Minor, 2 Exotic (Bhairav), 3 Kafi, 4 Yaman, 5 Penta, 6 Sa-Pa. Decay / Mod 0..9,
// Q 0..4. Bend Range index 0 = 1 semitone .. 11 = an octave. Program 0 is a working, engaged pedal (Knob FX).
inline const std::vector<ProgDef>& programs()
{
    static const std::vector<ProgDef> list = {
        // the manual's quick start: DECAY 3, Q 4, no modulation; plays with the six Knob FX knobs
        { "Init", {} },
        { "Soul Sitar", { { kDry, 70 }, { kLead, 100 }, { kSym, 54 }, { kLeadTimbre, 84 }, { kSymTimbre, 50 }, { kDecay, 2 },
                             { kQ, 3 }, { kScale, 0 } } },
        { "Psych Raga", { { kDry, 64 }, { kLead, 92 }, { kSym, 92 }, { kLeadTimbre, 96 }, { kSymTimbre, 90 }, { kScale, 2 },
                             { kKey, 2 }, { kDecay, 5 }, { kMod, 3 }, { kLevel, 94 } } },
        { "Tanpura Bed", { { kDry, 104 }, { kLead, 0 }, { kSym, 100 }, { kSymTimbre, 76 }, { kScale, 6 }, { kMod, 2 }, { kQ, 4 },
                              { kWidth, 110 } } },
        { "Bollywood Chop", { { kDry, 72 }, { kLead, 96 }, { kSym, 70 }, { kLeadTimbre, 100 }, { kSymTimbre, 70 }, { kScale, 2 },
                                 { kKey, 9 }, { kDecay, 3 }, { kMod, 2 } } },
        { "Dusty Loop Sitar", { { kDry, 88 }, { kLead, 70 }, { kSym, 60 }, { kLeadTimbre, 56 }, { kSymTimbre, 40 }, { kDecay, 4 },
                                   { kQ, 2 }, { kMod, 1 } } },
        { "Bhairav Morning", { { kDry, 66 }, { kLead, 90 }, { kSym, 84 }, { kLeadTimbre, 80 }, { kSymTimbre, 80 }, { kScale, 2 },
                                  { kKey, 4 }, { kDecay, 6 }, { kMod, 1 }, { kLevel, 96 } } },
        { "Desert Drone", { { kDry, 72 }, { kLead, 60 }, { kSym, 104 }, { kSymTimbre, 84 }, { kScale, 1 }, { kKey, 2 }, { kDecay, 7 },
                               { kMod, 4 }, { kWidth, 120 }, { kLevel, 90 } } },
        { "Buzz Lead", { { kDry, 40 }, { kLead, 112 }, { kSym, 50 }, { kLeadTimbre, 127 }, { kSymTimbre, 60 }, { kDecay, 3 },
                            { kQ, 4 } } },
        { "Soft Sympathy", { { kDry, 106 }, { kLead, 0 }, { kSym, 64 }, { kSymTimbre, 30 }, { kQ, 2 }, { kMod, 1 } } },
        { "Glass Harp", { { kDry, 70 }, { kLead, 74 }, { kSym, 88 }, { kLeadTimbre, 20 }, { kSymTimbre, 10 }, { kScale, 4 },
                             { kKey, 7 }, { kDecay, 8 }, { kQ, 4 }, { kMod, 2 }, { kLevel, 96 } } },
        { "Kafi Evening", { { kDry, 70 }, { kLead, 90 }, { kSym, 80 }, { kLeadTimbre, 72 }, { kSymTimbre, 70 }, { kScale, 3 },
                               { kKey, 5 }, { kDecay, 4 }, { kMod, 2 } } },
        { "Endless Raga", { { kDry, 74 }, { kLead, 80 }, { kSym, 96 }, { kSymTimbre, 80 }, { kScale, 2 }, { kDecay, 9 }, { kMod, 3 },
                               { kLevel, 90 } } },
        { "Slide Lead", { { kDry, 50 }, { kLead, 100 }, { kSym, 60 }, { kLeadTimbre, 90 }, { kDecay, 5 }, { kBendRange, 1 },
                             { kPitchActive, 1 } } },
        { "Synth Sitar", { { kDry, 40 }, { kLead, 116 }, { kSym, 82 }, { kLeadTimbre, 110 }, { kSymTimbre, 100 }, { kDecay, 2 },
                              { kQ, 4 }, { kLevel, 106 } } },
        { "Natural Sitar", { { kDry, 80 }, { kLead, 84 }, { kSym, 70 }, { kLeadTimbre, 70 }, { kSymTimbre, 60 }, { kDecay, 3 },
                                { kQ, 0 }, { kMod, 1 } } },
        { "Split Strings", { { kDry, 84 }, { kLead, 84 }, { kSym, 96 }, { kSymOut, 1 }, { kMod, 2 } } },
        { "Drone Swell Pedal", { { kDry, 80 }, { kLead, 80 }, { kSym, 110 }, { kDroneActive, 1 }, { kDroneExp, 0 }, { kMod, 2 },
                                    { kLevel, 96 } } },
        // the BENT page
        { "Bent: Broken Bridge", { { kDry, 72 }, { kLead, 96 }, { kSym, 80 }, { kLeadTimbre, 100 }, { kBend, 1 }, { kBBridge, 90 },
                                      { kLevel, 92 } } },
        { "Bent: Runaway Taraf", { { kDry, 88 }, { kLead, 70 }, { kSym, 60 }, { kScale, 6 }, { kBend, 1 }, { kBRunaway, 70 },
                                      { kMod, 2 }, { kLevel, 94 } } },
        { "Bent: Starved Clock", { { kDry, 64 }, { kLead, 96 }, { kSym, 80 }, { kBend, 1 }, { kBClock, 64 }, { kLevel, 92 } } },
        { "Bent: Octave Slips", { { kDry, 60 }, { kLead, 100 }, { kSym, 70 }, { kDecay, 4 }, { kBend, 1 }, { kBTracker, 80 } } },
        { "Bent: Backwards Raga", { { kDry, 56 }, { kLead, 104 }, { kSym, 86 }, { kScale, 2 }, { kDecay, 4 }, { kBend, 1 },
                                       { kBSwell, 110 } } },
        { "Bent: Chromatic Cloud", { { kDry, 86 }, { kLead, 70 }, { kSym, 100 }, { kMod, 3 }, { kBend, 1 }, { kBTaraf, 2 },
                                        { kBDetune, 50 } } },
    };
    return list;
}

// A program's full set of plain values.
inline std::vector<float> programValues(const ProgDef& p)
{
    std::vector<float> v((size_t)kNumParams);
    for (int i = 0; i < kNumParams; ++i) v[(size_t)i] = defaultValue(i);
    for (const KV& x : p.kv) v[(size_t)x.p] = x.v;
    return v;
}

// Plain parameter values -> engine settings (what the plugin does every block).
inline stz::Settings toSettings(const float* v)
{
    auto I = [&](int i) { return (int)std::lround(v[i]); };
    auto B = [&](int i) { return v[i] >= 0.5f; };
    stz::Settings s;
    s.engage = B(kEngage);
    s.dry = v[kDry]; s.lead = v[kLead]; s.sym = v[kSym];
    s.leadTimbre = v[kLeadTimbre]; s.symTimbre = v[kSymTimbre];
    s.key = std::clamp(I(kKey), 0, 11);
    s.scale = std::clamp(I(kScale), 0, stz::kNumScales - 1);
    s.decay = std::clamp(I(kDecay), 0, 9);
    s.mod = std::clamp(I(kMod), 0, 9);
    s.q = std::clamp(I(kQ), 0, 4);
    s.bendRange = std::clamp(I(kBendRange), 0, 11);
    s.drone = B(kDrone);
    s.pitchExp = v[kPitchExp]; s.pitchActive = B(kPitchActive);
    s.droneExp = v[kDroneExp]; s.droneActive = B(kDroneActive);
    s.symOut = B(kSymOut);
    s.mix = v[kMix]; s.width = v[kWidth]; s.level = v[kLevel];
    s.bend = B(kBend);
    s.bBridge = v[kBBridge]; s.bDetune = v[kBDetune]; s.bRunaway = v[kBRunaway]; s.bClock = v[kBClock];
    s.bTracker = v[kBTracker]; s.bSwell = v[kBSwell]; s.bTaraf = std::clamp(I(kBTaraf), 0, 2);
    return s;
}

}  // namespace stp
