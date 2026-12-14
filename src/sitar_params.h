// sitar_params.h - Sitarz parameter list.
//
// SPDX-License-Identifier: MIT
//
// PARAMETER ORDER IS FROZEN once released (saved projects, the skin, the Q-Links and the MPC Sample Knob FX mapping
// depend on it). Only ever append.
//
// The sitar-emulator pedal this is modelled on has no MIDI. Its five knobs are plain pots (0..127 here, full turn), and
// the values its MODE encoder sets are kept on the pedal's own scales, as its two-digit display shows them: KEY (12
// keys), the three scales, DECAY 0..9, MODULATION 0..9, Q 0..4 and PITCH BEND 1..11 semitones or an octave.

#pragma once

namespace stp {

enum P
{
    // --- param 0: LEVEL (ours; the host nudges parameter 0 on every load: an output level is harmless) ------------
    kLevel,
    // --- the pedal face: the three level knobs, the two timbre knobs, then what the MODE encoder sets ------------
    kDry, kLead, kSym,                         // DRY LEVEL, LEAD LEVEL, SYMPATHETIC LEVEL
    kLeadTimbre, kSymTimbre,                   // LEAD TIMBRE, SYMPATHETIC TIMBRE
    kKey, kScale,                              // KEY mode: the key and the scale (Major / Minor / Exotic, + ours)
    kDecay, kMod, kQ, kBendRange,              // DECAY 0..9, MODULATION 0..9, Q 0..4, PITCH BEND range
    kDrone, kEngage, kPreset,                  // PRESET footswitch held (freeze), BYPASS footswitch, preset 1..X / W
    // --- outboard: the jacks, the preset save, and ours -----------------------------------------------------------
    kSave,                                     // the encoder held 3 s: save the sound into the selected preset
    kPitchExp, kPitchActive,                   // PITCH EXP jack: the pedal's position; plugged in or not
    kDroneExp, kDroneActive,                   // DRONE EXP jack: the pedal's position; plugged in or not
    kSymOut,                                   // SYMPATHETIC OUT jack plugged: the strings alone on the right
    kMix, kWidth,                              // ours: input / pedal mix, stereo width of the strings
    // --- BENT page: bends on the DSP board, all inert while Bend is down ------------------------------------------
    kBBridge, kBDetune, kBRunaway, kBClock, kBTracker, kBSwell, kBTaraf, kBend,
    kNumParams
};

}  // namespace stp
