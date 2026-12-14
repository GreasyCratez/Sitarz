// sitar_engine.h - Sitarz DSP: an electric-sitar pedal (modelled on the polyphonic sitar-emulator pedal type: a plucked,
// bendable LEAD voice with a buzzing bridge, plus a bank of SYMPATHETIC strings tuned to a key and scale), plus a BENT
// page of circuit bends.
//
// SPDX-License-Identifier: MIT
//
// Header-only and free of the plugin framework so tests/dsp_test.cpp can drive it directly. Knob values are the pedal's
// own ranges (levels and timbres 0..127, DECAY 0..9, MODULATION 0..9, Q 0..4, as the pedal's display shows them). All DSP
// is original; every time constant the maker's manual does not give is our reading and is listed in docs/DESIGN.md.
//
// Signal path (the manual: a DRY path, a LEAD voice and a SYMPATHETIC voice, three level knobs onto MAIN OUT, the
// sympathetic voice alone on SYMPATHETIC OUT):
//
//   in L/R -> mono excitation x (L+R)/2, high-passed at 60 Hz
//     LEAD  x -> [PITCH bend: pitch-synchronous two-grain shifter, only while bent] -> PLUCK SHAPER (an onset detector starts a pluck; the
//              note then follows our own exponential decay, DECAY 0..9, whatever the input does: short = plucked,
//              long = sustained up to +18 dB) -> BRIDGE (a one-sided contact: the waveform folds back where it meets
//              the bridge, so loud early cycles buzz and the buzz dies before the note; LEAD TIMBRE = how close the
//              bridge sits and how much of the buzz you hear) -> SWEEP (a resonant state-variable filter whose centre
//              follows the pluck from bright down to warm: the sitar's "zing"; Q 0..4 = its resonance) -> DC block
//     SYMS  x -> band-pass (100 Hz .. 5 kHz) -> 13 waveguide strings (delay + bridge contact + loss filter), tuned to
//              KEY x SCALE from the octave above C3. They ring wherever the input has energy at their pitches.
//              SYMPATHETIC TIMBRE = the bridge contact inside each string loop (energy shifts to high partials while a
//              string swings wide, then settles: the jawari). Q = how long and pure they ring. MODULATION 0..9 = a
//              slow random drift of tuning and level per string (the tanpura's shimmer). DRONE / the DRONE expression
//              pedal freezes them (input cut off, losses lifted). Strings are spread across the stereo field (WIDTH).
//   MAIN  DRY x dry level (+2 dB max) + LEAD x lead level (+2 dB max) + SYMS x sym level (+6 dB max)
//         SYM OUT (the jack, ours as a switch): left = dry + lead, right = the strings alone
//   -> MIX (ours: 0 = the input, 127 = the pedal) -> x LEVEL (ours) -> soft ceiling -> BYPASS (10 ms fade; bypassed =
//      the input bit for bit)
//
// CPU: string tuning and modulation run at a control rate of one step per 16 samples; the lead filter's coefficients
// one step per 8. The audio path is a few multiply-adds per string.

#pragma once

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstring>

namespace stz {

constexpr float kPi = 3.14159265358979f;
constexpr int kStrings = 13;            // a sitar carries 11 to 17 sympathetic strings (the maker's manual)
constexpr int kStrLen = 4096;           // per string: 96 kHz / 32.7 Hz (C1, the lowest a bend can reach) fits
constexpr int kShLen = 8192;            // pitch shifter buffer (power of two)
constexpr int kCR = 16;                 // string control rate divider
constexpr int kNumScales = 7;
constexpr int kNumKeys = 12;
#ifndef STZ_COUPLE
#define STZ_COUPLE 0.007f
#endif
constexpr float kCouple = STZ_COUPLE;        // how strongly the input drives the strings (the bridge coupling)
#ifndef STZ_LEADCAL
#define STZ_LEADCAL 1.0f
#endif
constexpr float kLeadCal = STZ_LEADCAL;      // the lead voice against the input, before LEAD LEVEL

// ----------------------------------------------------------------------------------------------------------------
// Knob laws
// ----------------------------------------------------------------------------------------------------------------
inline float clamp127(float v) { return std::clamp(v, 0.0f, 127.0f); }
inline float n127(float v) { return clamp127(v) / 127.0f; }
// The three level knobs, as the manual gives them: off fully counter-clockwise, DRY and LEAD +2 dB at full, SYMPATHETIC
// +6 dB at full. Square law in between (an audio-taper pot).
inline float dryGain(float v) { const float t = n127(v); return 1.2589254f * t * t; }
inline float leadGain(float v) { const float t = n127(v); return 1.2589254f * t * t; }
inline float symGain(float v) { const float t = n127(v); return 1.9952623f * t * t; }
// LEVEL (ours, param 0): square law, 100 = unity, 127 = +4.2 dB.
inline float outGain(float v) { const float s = clamp127(v) / 100.0f; return s * s; }
// DECAY 0..9: the lead's pluck time constant, 50 ms .. 4 s (default 3 = 215 ms: a T60 of about 1.5 s).
inline float decayTau(int d) { return 0.05f * std::pow(80.0f, (float)std::clamp(d, 0, 9) / 9.0f); }
// Q 0..4: the lead sweep filter's resonance and the sympathetic strings' ring and purity.
inline float leadQ(int q) { static const float t[5] = { 0.7f, 1.2f, 2.0f, 3.2f, 5.0f }; return t[std::clamp(q, 0, 4)]; }
inline float symT60(int q) { static const float t[5] = { 1.4f, 2.1f, 3.0f, 4.2f, 6.0f }; return t[std::clamp(q, 0, 4)]; }
inline float symLoss(int q) { static const float t[5] = { 0.42f, 0.32f, 0.23f, 0.15f, 0.08f }; return t[std::clamp(q, 0, 4)]; }
// MODULATION 0..9: 0 = still; 1..9 = 0.06 Hz .. 3 Hz drift, 3 .. 14 cents deep.
inline float modRate(int m) { return m <= 0 ? 0.0f : 0.06f * std::pow(50.0f, (float)(std::clamp(m, 1, 9) - 1) / 8.0f); }
inline float modCents(int m) { return m <= 0 ? 0.0f : 3.0f + 11.0f * (float)(std::clamp(m, 1, 9) - 1) / 8.0f; }
// PITCH BEND range: index 0..11 = 1..12 semitones (the pedal shows 12 as "O", an octave). Upward only.
inline int bendSemis(int idx) { return std::clamp(idx, 0, 11) + 1; }

// Scales, as semitones above the key. The first three are the pedal's (Exotic = Bhairav, the manual's "major with a
// flat second and flat sixth"); the rest are ours.
inline int scaleNotes(int scale, int* out)
{
    static const int major[] = { 0, 2, 4, 5, 7, 9, 11 };
    static const int minor[] = { 0, 2, 3, 5, 7, 8, 10 };
    static const int exotic[] = { 0, 1, 4, 5, 7, 8, 11 };     // Bhairav
    static const int kafi[] = { 0, 2, 3, 5, 7, 9, 10 };       // Kafi (Dorian)
    static const int yaman[] = { 0, 2, 4, 6, 7, 9, 11 };      // Yaman (Lydian)
    static const int penta[] = { 0, 3, 5, 7, 10 };            // minor pentatonic
    static const int sapa[] = { 0, 7 };                       // Sa and Pa: the tanpura's drone
    const int* s = major; int n = 7;
    switch (std::clamp(scale, 0, kNumScales - 1))
    {
        case 0: s = major; n = 7; break;
        case 1: s = minor; n = 7; break;
        case 2: s = exotic; n = 7; break;
        case 3: s = kafi; n = 7; break;
        case 4: s = yaman; n = 7; break;
        case 5: s = penta; n = 5; break;
        default: s = sapa; n = 2; break;
    }
    for (int i = 0; i < n; ++i) out[i] = s[i];
    return n;
}

// The 13 string pitches (MIDI note numbers, fractional) for a key, scale and BENT tuning (0 stock, 1 octaves, 2
// chromatic). Stock: the scale's notes upwards from the key in the octave of C3 (MIDI 48..59). A scale too short to fill
// 13 strings within two and a half octaves starts again from the bottom, 4 cents sharp, as doubled taraf strings are.
inline void stringNotes(int key, int scale, int taraf, float* notes)
{
    const float base = 48.0f + (float)std::clamp(key, 0, 11);
    if (taraf == 2)
    {
        for (int i = 0; i < kStrings; ++i) notes[i] = base + (float)i;
        return;
    }
    int deg[8];
    int n = 0;
    if (taraf == 1) { deg[0] = 0; deg[1] = 7; n = 2; }
    else n = scaleNotes(scale, deg);
    const float lowest = taraf == 1 ? base - 12.0f : base;
    int k = 0;
    float detune = 0.0f;
    while (k < kStrings)
    {
        for (int oct = 0; oct < 4 && k < kStrings; ++oct)
            for (int j = 0; j < n && k < kStrings; ++j)
            {
                const float m = lowest + 12.0f * (float)oct + (float)deg[j];
                if (m > base + 31.0f) { oct = 4; break; }
                notes[k++] = m + detune;
            }
        detune += 0.04f;
    }
}

inline float mtof(float m) { return 440.0f * std::pow(2.0f, (m - 69.0f) / 12.0f); }

// ----------------------------------------------------------------------------------------------------------------
struct Settings
{
    bool engage = true;
    float dry = 76.0f, lead = 88.0f, sym = 72.0f;            // levels
    float leadTimbre = 64.0f, symTimbre = 64.0f;
    int key = 0, scale = 1;
    int decay = 3, mod = 0, q = 4, bendRange = 1;
    bool drone = false;                                       // the PRESET footswitch held: freeze (latched here)
    float pitchExp = 0.0f; bool pitchActive = false;          // PITCH EXP jack
    float droneExp = 0.0f; bool droneActive = false;          // DRONE EXP jack
    bool symOut = false;                                      // SYMPATHETIC OUT jack plugged
    float mix = 127.0f, width = 80.0f, level = 100.0f;        // ours
    // BENT (all inert while bend is false)
    bool bend = false;
    float bBridge = 0.0f, bDetune = 0.0f, bRunaway = 0.0f, bClock = 0.0f, bTracker = 0.0f, bSwell = 0.0f;
    int bTaraf = 0;
};

// one-pole smoothing coefficient for a time constant in seconds
inline float onePole(float sec, float fs) { return sec <= 0.0f ? 0.0f : std::exp(-1.0f / (sec * fs)); }

// The bridge contact: a one-sided wall at c. Below it the string is free; where it would cross, it folds back.
// |fold(u)| <= |u| for every u, so a string loop through it can only lose energy.
inline float fold(float u, float c) { return u < c ? u : 2.0f * c - u; }
inline float foldAnti(float u, float c) { return u < c ? 0.5f * u * u : 2.0f * c * u - 0.5f * u * u - c * c; }

class Rng
{
public:
    explicit Rng(uint32_t s = 22222u) : s_(s ? s : 1u) {}
    uint32_t next() { s_ ^= s_ << 13; s_ ^= s_ >> 17; s_ ^= s_ << 5; return s_; }
    float uni() { return (float)(next() >> 8) * (1.0f / 16777216.0f); }            // 0..1
    float bi() { return uni() * 2.0f - 1.0f; }                                       // -1..1
    void seed(uint32_t s) { s_ = s ? s : 1u; }
private:
    uint32_t s_;
};

// ----------------------------------------------------------------------------------------------------------------
class Engine
{
public:
    Engine() { prepare(48000.0f); }

    void prepare(float fs)
    {
        fs_ = fs > 1000.0f ? fs : 48000.0f;
        hpA_ = onePole(1.0f / (2.0f * kPi * 60.0f), fs_);
        exHpA_ = onePole(1.0f / (2.0f * kPi * 100.0f), fs_);
        exLpA_ = onePole(1.0f / (2.0f * kPi * 5000.0f), fs_);
        dcA_ = onePole(1.0f / (2.0f * kPi * 20.0f), fs_);
        fastAtk_ = onePole(0.0005f, fs_); fastRel_ = onePole(0.010f, fs_);
        slowAtk_ = onePole(0.030f, fs_); slowRel_ = onePole(0.120f, fs_);
        leadAtk_ = onePole(0.001f, fs_); leadRel_ = onePole(0.030f, fs_);
        pkAtk_ = onePole(0.002f, fs_); pkRel_ = onePole(0.050f, fs_);
        agcA_ = onePole(0.040f, fs_);
        gainSm_ = onePole(0.003f, fs_);
        parSm_ = onePole(0.020f, fs_);
        holdoff_ = (int)(0.05f * fs_);
        peakWin_ = (int)(0.012f * fs_);
        shW_ = std::min(0.040f * fs_, (float)(kShLen - 8));
        dec_ = std::max(1, (int)std::lround(fs_ / 12000.0f));
        fadeStep_ = 1.0f / (0.010f * fs_);
        reset();
    }

    void reset()
    {
        std::memset(str_, 0, sizeof(str_));
        std::memset(sh_, 0, sizeof(sh_));
        shWr_ = 0; shMix_ = 0.0f;
        resetGrains();
        std::memset(decBuf_, 0, sizeof(decBuf_));
        decW_ = 0; decN_ = 0; decAcc_ = 0.0f; decSince_ = 0; period_ = 0.0f; misses_ = 0;
        hpS_ = hpX_ = exH_ = exHx_ = exL_ = 0.0f;
        eFast_ = eSlow_ = eLead_ = ePk_ = 0.0f;
        rU_ = rY_ = 0.0f; gc_ = 1.0f;
        peak_ = 0.0f; age_ = 1 << 30; hold_ = 0; leadG_ = 0.0f;
        ic1_ = ic2_ = 0.0f; u1_ = 0.0f;
        dcX_ = dcY_ = 0.0f;
        crCount_ = 0; svfCount_ = 0;
        freezeSm_ = 0.0f; frozenByExp_ = false;
        engageFade_ = cur_.engage ? 1.0f : 0.0f;
        trackShift_ = 0.0f;
        holdS_ = 0; holdL_ = holdR_ = 0.0f;
        rng_.seed(22222u);
        for (int i = 0; i < kStrings; ++i) { modCur_[i] = modTgt_[i] = 0.0f; ampCur_[i] = ampTgt_[i] = 0.0f; modTimer_[i] = 0.0f; }
        gD_ = dryGain(cur_.dry); gL_ = leadGain(cur_.lead);
        gS_ = symGain(cur_.sym) * (cur_.droneActive ? n127(cur_.droneExp) : 1.0f);
        gMix_ = n127(cur_.mix); gOut_ = outGain(cur_.level);
        retune(true);
    }

    void set(const Settings& s)
    {
        const bool tuneChange = s.key != cur_.key || s.scale != cur_.scale || s.q != cur_.q
                                || (s.bend ? s.bTaraf : 0) != (cur_.bend ? cur_.bTaraf : 0)
                                || (s.bend ? s.bDetune : 0.0f) != (cur_.bend ? cur_.bDetune : 0.0f);
        cur_ = s;
        if (tuneChange) retune(false);
    }

    const Settings& settings() const { return cur_; }
    float stringHz(int i) const { return hz_[i]; }

    // in-place safe: each frame's inputs are read before its outputs are written
    void process(const float* inL, const float* inR, float* outL, float* outR, int n)
    {
        const Settings& s = cur_;
        const bool bend = s.bend;
        // targets for the smoothed gains
        const float tD = dryGain(s.dry), tL = leadGain(s.lead), tMix = n127(s.mix), tOut = outGain(s.level);
        float tS = symGain(s.sym);
        // the DRONE expression pedal: heel mutes the strings, toe-down = SYMPATHETIC LEVEL; rocking it up from the heel
        // freezes what is ringing (the manual: "fade in and freeze")
        const float dexp = n127(s.droneExp);
        if (s.droneActive)
        {
            tS *= dexp;
            if (!frozenByExp_ && dexp > 0.03f) frozenByExp_ = true;
            else if (frozenByExp_ && dexp <= 0.015f) frozenByExp_ = false;
        }
        else frozenByExp_ = false;
        const bool freeze = s.drone || frozenByExp_;
        const float tFreeze = freeze ? 1.0f : 0.0f;
        // lead parameters
        const float tauS = decayTau(s.decay);
        const float decK = std::exp(-1.0f / (tauS * fs_));
        const float lt = n127(s.leadTimbre);
        float cf = 0.85f - 0.6f * lt;                         // where the bridge sits, relative to the pluck's peak
        const float buzzMix = 0.15f + 0.85f * lt;
        const float bBridge = bend ? n127(s.bBridge) : 0.0f;
        if (bBridge > 0.0f) cf *= 1.0f - 0.92f * bBridge;
        const float bSwell = bend ? n127(s.bSwell) : 0.0f;
        const float bTracker = bend ? n127(s.bTracker) : 0.0f;
        const float bClock = bend ? n127(s.bClock) : 0.0f;
        const int clockDiv = 1 + (int)std::lround(11.0f * bClock);
        const float fHi = 1200.0f + 4000.0f * lt, fLo = 450.0f;
        const float kq = 1.0f / leadQ(s.q);
        const float bpAmt = 0.6f + 0.6f * lt;
        // pitch bend (upward only), plus the TRACKER bend's per-pluck jumps
        const float bendSt = s.pitchActive ? n127(s.pitchExp) * (float)bendSemis(s.bendRange) : 0.0f;
        // string loop
        const float st = n127(s.symTimbre);
        float symC = 0.35f - 0.3f * st;
        float symA = 0.6f * st;
        if (bBridge > 0.0f) { symC *= 1.0f - 0.95f * bBridge; symA = std::max(symA, bBridge); }
        const float bRun = bend ? n127(s.bRunaway) : 0.0f;
        const float swellT = 2.0f * tauS;

        for (int i = 0; i < n; ++i)
        {
            const float xl = inL[i], xr = inR[i];
            // smoothed controls
            gD_ = tD + parSm_ * (gD_ - tD);
            gL_ = tL + parSm_ * (gL_ - tL);
            gS_ = tS + parSm_ * (gS_ - tS);
            gMix_ = tMix + parSm_ * (gMix_ - tMix);
            gOut_ = tOut + parSm_ * (gOut_ - tOut);
            freezeSm_ = tFreeze + parSm_ * (freezeSm_ - tFreeze);

            // ---- excitation: mono, high-passed at 60 Hz
            const float m = 0.5f * (xl + xr);
            hpS_ = hpA_ * (hpS_ + m - hpX_); hpX_ = m;
            const float x = hpS_;

            // ---- string control rate: tuning drift (MODULATION), loss filter, loop gain
            if (crCount_ <= 0) { crCount_ = kCR; controlStrings(s, freezeSm_, bRun); }
            --crCount_;

            // ---- onset detector and pluck envelope
            const float ax = std::fabs(x);
            eFast_ = ax > eFast_ ? ax + fastAtk_ * (eFast_ - ax) : ax + fastRel_ * (eFast_ - ax);
            eSlow_ = ax > eSlow_ ? ax + slowAtk_ * (eSlow_ - ax) : ax + slowRel_ * (eSlow_ - ax);
            ePk_ = ax > ePk_ ? ax + pkAtk_ * (ePk_ - ax) : ax + pkRel_ * (ePk_ - ax);
            if (hold_ > 0) --hold_;
            if (hold_ == 0 && eFast_ > 1.8f * eSlow_ + 1e-6f && eFast_ > 0.003f)
            {
                hold_ = holdoff_; age_ = 0; peak_ = ePk_; env_ = 1.0f;
                trackShift_ = 0.0f;
                if (bTracker > 0.0f && rng_.uni() < 0.8f * bTracker)
                {
                    static const float jumps[4] = { 12.0f, -12.0f, 7.0f, 19.0f };
                    trackShift_ = jumps[rng_.next() & 3u];
                }
            }
            if (age_ < peakWin_) peak_ = std::max(peak_, ePk_);
            float p = 0.0f;
            if (age_ < (1 << 29))
            {
                env_ *= decK;
                p = env_;
                if (bSwell > 0.0f)
                {
                    const float t = (float)age_ / fs_;
                    float sw = t < swellT ? (t / swellT) * (t / swellT) : std::max(0.0f, 1.0f - (t - swellT) * 100.0f);
                    p = (1.0f - bSwell) * p + bSwell * sw;
                }
                ++age_;
                if (env_ < 1e-5f && (bSwell <= 0.0f || (float)age_ / fs_ > swellT + 0.02f)) age_ = 1 << 30;
            }

            // ---- lead: pitch bend (shifter in only while bent)
            const float semis = bendSt + trackShift_;
            float sx = x;
            sh_[shWr_ & (kShLen - 1)] = x;
            const float wantSh = std::fabs(semis) > 0.001f ? 1.0f : 0.0f;
            if (wantSh > 0.0f || shMix_ > 0.0f)
            {
                shMix_ += wantSh > shMix_ ? fadeStep_ * 0.5f : -fadeStep_ * 0.5f;
                shMix_ = std::clamp(shMix_, 0.0f, 1.0f);
                trackPitch(x);
                const float y = shift(std::pow(2.0f, semis / 12.0f));
                sx = x + shMix_ * (y - x);
            }
            else { decN_ = 0; decAcc_ = 0.0f; }
            ++shWr_;

            // ---- lead: pluck shaper. The note's amplitude is the pluck's peak times our decay, whatever the input
            // does (a sustainer when DECAY is longer than the input's own note, a gate when it is shorter).
            const float as = std::fabs(sx);
            eLead_ = as > eLead_ ? as + leadAtk_ * (eLead_ - as) : as + leadRel_ * (eLead_ - as);
            float gT = 0.0f;
            if (eLead_ > 3e-4f && p > 0.0f) gT = std::min(peak_ * p / std::max(eLead_, 1e-4f), 4.0f);
            leadG_ = gT + gainSm_ * (leadG_ - gT);
            const float u = sx * leadG_;
            // ---- the bridge: fold where the string meets it (first-order antiderivative anti-aliasing)
            const float c = std::max(peak_ * cf, 1e-4f);
            float fu;
            const float du = u - u1_;
            if (std::fabs(du) > 1e-6f) fu = (foldAnti(u, c) - foldAnti(u1_, c)) / du;
            else fu = fold(0.5f * (u + u1_), c);
            u1_ = u;
            const float bz = u + buzzMix * (fu - u);
            // ---- the sweep: a state-variable filter whose centre follows the pluck down
            if (svfCount_ <= 0)
            {
                svfCount_ = 8;
                const float fc = std::min(fLo * std::pow(fHi / fLo, std::pow(std::min(p, 1.0f), 0.6f)), 0.42f * fs_);
                const float g = std::tan(kPi * fc / fs_);
                a1_ = 1.0f / (1.0f + g * (g + kq)); a2_ = g * a1_; a3_ = g * a2_;
            }
            --svfCount_;
            const float v3 = bz - ic2_;
            const float v1 = a1_ * ic1_ + a2_ * v3;
            const float v2 = ic2_ + a2_ * ic1_ + a3_ * v3;
            ic1_ = 2.0f * v1 - ic1_; ic2_ = 2.0f * v2 - ic2_;
            float lead = v2 + bpAmt * v1;
            dcY_ = dcA_ * (dcY_ + lead - dcX_); dcX_ = lead; lead = dcY_;
            // the sweep and the buzz shape the tone, not the loudness: hold the lead at the plucked level
            rU_ = u * u + agcA_ * (rU_ - u * u);
            rY_ = lead * lead + agcA_ * (rY_ - lead * lead);
            if (rY_ > 1e-12f && rU_ > 1e-12f)
            {
                const float gT2 = std::clamp(std::sqrt(rU_ / rY_), 0.25f, 4.0f);
                gc_ = gT2 + agcA_ * (gc_ - gT2);
            }
            lead *= gc_ * kLeadCal;

            // ---- sympathetic strings
            exH_ = exHpA_ * (exH_ + x - exHx_); exHx_ = x;
            exL_ = exH_ + exLpA_ * (exL_ - exH_);
            const float inG = (1.0f - freezeSm_) * kCouple;
            const float e = exL_ * inG;
            float sl = 0.0f, sr = 0.0f;
            for (int k = 0; k < kStrings; ++k)
            {
                StringV& sv = str_[k];
                float rp = (float)sv.w - sv.len;
                if (rp < 0.0f) rp += (float)kStrLen;
                const int i0 = (int)rp;
                const float fr = rp - (float)i0;
                const float a = sv.buf[i0 & (kStrLen - 1)], b = sv.buf[(i0 + 1) & (kStrLen - 1)];
                const float y = a + fr * (b - a);
                // bridge contact in the loop (the jawari), symmetric about the string's rest: both sides of the swing
                const float yb = y + symA * ((y >= 0.0f ? fold(y, symC) : -fold(-y, symC)) - y);
                sv.z = (1.0f - sv.loss) * yb + sv.loss * sv.z;
                if (std::fabs(sv.z) < 1e-15f) sv.z = 0.0f;
                float v = sv.g * sv.z + e;
                if (bRun > 0.0f) v = softClip(v);
                else if (std::fabs(v) > 1.5f) v = softClip(v);
                sv.buf[sv.w & (kStrLen - 1)] = v;
                ++sv.w;
                const float o = y * (1.0f + ampCur_[k]);
                sl += o * sv.panL; sr += o * sv.panR;
            }
            const float symL = sl * 0.9f * gS_, symR = sr * 0.9f * gS_;

            // ---- mixer
            const float leadO = lead * gL_;
            float wl, wr;
            if (s.symOut) { const float dm = 0.5f * (xl + xr) * gD_; wl = dm + leadO; wr = symL + symR; }
            else { wl = xl * gD_ + leadO + symL; wr = xr * gD_ + leadO + symR; }
            // BENT clock: the DSP's clock starved: the wet path is held for several samples (no filtering: aliasing)
            if (clockDiv > 1)
            {
                if (holdS_ <= 0) { holdS_ = clockDiv; holdL_ = wl; holdR_ = wr; }
                --holdS_;
                wl = holdL_; wr = holdR_;
            }
            const float inMl = s.symOut ? 0.5f * (xl + xr) : xl, inMr = s.symOut ? 0.0f : xr;
            float ol = (inMl + gMix_ * (wl - inMl)) * gOut_;
            float orr = (inMr + gMix_ * (wr - inMr)) * gOut_;
            ol = ceiling(ol); orr = ceiling(orr);
            // ---- bypass: 10 ms fade; fully bypassed = the input bit for bit
            const float tgt = s.engage ? 1.0f : 0.0f;
            if (engageFade_ != tgt)
            {
                engageFade_ += tgt > engageFade_ ? fadeStep_ : -fadeStep_;
                engageFade_ = std::clamp(engageFade_, 0.0f, 1.0f);
            }
            if (engageFade_ <= 0.0f) { outL[i] = xl; outR[i] = xr; }
            else if (engageFade_ >= 1.0f) { outL[i] = ol; outR[i] = orr; }
            else { outL[i] = xl + engageFade_ * (ol - xl); outR[i] = xr + engageFade_ * (orr - xr); }
        }
    }

private:
    struct StringV
    {
        float buf[kStrLen];
        int w;
        float len, z, g, loss, panL, panR;
    };

    static float softClip(float v)
    {
        // linear to 0.5, then a tanh-like knee to 1.0
        const float a = std::fabs(v);
        if (a <= 0.5f) return v;
        const float t = (a - 0.5f) * 2.0f;
        const float y = 0.5f + 0.5f * (t / (1.0f + t));
        return v < 0.0f ? -y : y;
    }

    static float ceiling(float v)
    {
        // transparent below 0.89 (-1 dBFS), a smooth knee that never passes 0.99
        const float a = std::fabs(v);
        if (a <= 0.89f) return v;
        const float t = (a - 0.89f) / 0.10f;
        const float y = 0.89f + 0.10f * (t / (1.0f + t));
        return v < 0.0f ? -y : y;
    }

    // ---- the bend: a two-grain delay-line shifter whose grain jumps are whole periods of the input ------------------
    // A plain two-tap shifter jumps its read point by a fixed window, so a steady note comes out mistuned by up to half
    // the grain rate (an octave up through a 40 ms window: up to 12 Hz). Here every jump is a whole number of the
    // input's periods (tracked below), so a played note keeps its phase across the jump and bends exactly. Aperiodic
    // input (noise, chords) falls back to the 40 ms window. Each grain runs from delay a to delay b with a sin^2 weight
    // that is zero at both ends; the two are kept half a grain apart and their sum is normalised.
    void resetGrains()
    {
        gd_[0] = 2.0f + shW_; ga_[0] = 2.0f + shW_; gb_[0] = 2.0f;
        gd_[1] = 2.0f + 0.5f * shW_; ga_[1] = 2.0f + shW_; gb_[1] = 2.0f;
    }

    // a jump of about `want` samples that is a whole number of periods (or `want` when there is no period)
    float periodJump(float want, float most) const
    {
        if (period_ <= 0.0f) return std::min(want, most);
        float k = std::max(1.0f, std::round(want / period_));
        while (k > 1.0f && k * period_ > most) k -= 1.0f;
        const float j = k * period_;
        return j <= most ? j : std::min(want, most);
    }

    float shift(float r)
    {
        const float rate = r - 1.0f;                       // the delay changes by -rate per sample
        const float maxD = (float)kShLen - 8.0f;
        float out = 0.0f, wsum = 0.0f;
        for (int g = 0; g < 2; ++g)
        {
            const int o = 1 - g;
            const float lo = std::min(ga_[g], gb_[g]), hi = std::max(ga_[g], gb_[g]);
            gd_[g] -= rate;
            if (rate > 0.0f && gd_[g] <= lo)
            {
                // bending up: the delay ran down to the grain's end; jump back up by whole periods
                const float remO = std::fabs(gd_[o] - gb_[o]);
                const float want = std::clamp(2.0f * remO, 0.6f * shW_, 1.4f * shW_);
                const float j = periodJump(want, maxD - 2.0f - gd_[g]);
                ga_[g] = gd_[g] + j; gb_[g] = std::max(2.0f, gd_[g] + j - want);
                gd_[g] = ga_[g];
            }
            else if (rate < 0.0f && gd_[g] >= hi)
            {
                // bending down: the delay ran up to the grain's end; jump back down by whole periods
                const float remO = std::fabs(gd_[o] - gb_[o]);
                const float want = std::clamp(2.0f * remO, 0.6f * shW_, 1.4f * shW_);
                const float j = periodJump(gd_[g] - 2.0f, gd_[g] - 2.0f);
                ga_[g] = gd_[g] - j; gb_[g] = std::min(maxD, ga_[g] + want);
                gd_[g] = ga_[g];
            }
            else if (rate == 0.0f || gd_[g] < 2.0f || gd_[g] > maxD) { resetGrains(); return x0(); }
            const float span = std::fabs(gb_[g] - ga_[g]);
            const float ph = span > 1.0f ? std::clamp(std::fabs(gd_[g] - ga_[g]) / span, 0.0f, 1.0f) : 0.0f;
            const float w = std::sin(kPi * ph);
            const float ww = w * w;
            out += ww * readSh(gd_[g]);
            wsum += ww;
        }
        return out / std::max(wsum, 0.3f);
    }
    float x0() const { return sh_[shWr_ & (kShLen - 1)]; }

    // Period of the input (in samples, 0 when there is none): YIN's difference function on a 12 kHz copy every 10 ms,
    // then refined at the full rate around the best lag. Runs only while the shifter is in.
    void trackPitch(float x)
    {
        decAcc_ += x;
        if (++decN_ < dec_) return;
        decBuf_[decW_ & (kDecLen - 1)] = decAcc_ / (float)dec_;
        ++decW_; decN_ = 0; decAcc_ = 0.0f;
        if (++decSince_ < 120) return;
        decSince_ = 0;
        constexpr int W = 192, maxLag = 230, minLag = 11;   // 52 .. 1090 Hz
        const int base = decW_ - (W + maxLag);
        auto at = [&](int i) { return decBuf_[(base + i) & (kDecLen - 1)]; };
        float energy = 0.0f;
        for (int j = 0; j < W; ++j) energy += at(j) * at(j);
        float found = 0.0f;
        if (energy > 1e-6f * (float)W)
        {
            float d[maxLag + 2];
            float run = 0.0f;
            d[0] = 1.0f;
            int best = -1;
            for (int t = 1; t <= maxLag + 1; ++t)
            {
                float acc = 0.0f;
                for (int j = 0; j < W; ++j) { const float df = at(j) - at(j + t); acc += df * df; }
                run += acc;
                d[t] = run > 0.0f ? acc * (float)t / run : 1.0f;
            }
            for (int t = minLag; t <= maxLag; ++t)
                if (d[t] < 0.2f)
                {
                    while (t + 1 <= maxLag && d[t + 1] < d[t]) ++t;
                    best = t;
                    break;
                }
            if (best > 0) found = refinePeriod((float)best * (float)dec_);
        }
        if (found > 0.0f) { period_ = found; misses_ = 0; }
        else if (++misses_ > 3) period_ = 0.0f;
    }

    // full-rate refinement: the difference function at every lag within one decimation step, with a parabola
    float refinePeriod(float guess) const
    {
        const int W = std::min((int)(0.012f * fs_), 1024);
        const int g0 = (int)std::lround(guess), span = dec_ + 1;
        const int lagMax = g0 + span + 1;
        if (W + lagMax + 4 >= kShLen) return guess;
        auto at = [&](int i) { return sh_[(shWr_ - i) & (kShLen - 1)]; };
        float bestV = 1e30f, prevV = 0.0f, nextV = 0.0f;
        int bestL = g0;
        float vals[64];
        const int n = std::min(2 * span + 3, 64);
        for (int k = 0; k < n; ++k)
        {
            const int lag = std::max(2, g0 - span - 1 + k);
            float acc = 0.0f;
            for (int j = 0; j < W; ++j) { const float df = at(j) - at(j + lag); acc += df * df; }
            vals[k] = acc;
            if (acc < bestV) { bestV = acc; bestL = k; }
        }
        if (bestL <= 0 || bestL >= n - 1) return (float)std::max(2, g0 - span - 1 + bestL);
        prevV = vals[bestL - 1]; nextV = vals[bestL + 1];
        const float den = prevV - 2.0f * bestV + nextV;
        const float off = den > 0.0f ? 0.5f * (prevV - nextV) / den : 0.0f;
        return (float)std::max(2, g0 - span - 1 + bestL) + std::clamp(off, -0.5f, 0.5f);
    }

    float readSh(float d) const
    {
        float rp = (float)shWr_ - d;
        while (rp < 0.0f) rp += (float)kShLen;
        const int i0 = (int)rp;
        const float fr = rp - (float)i0;
        const float a = sh_[i0 & (kShLen - 1)], b = sh_[(i0 + 1) & (kShLen - 1)];
        return a + fr * (b - a);
    }

    // phase delay (samples) of the one-pole loss filter y = (1-a)x + a y1 at w rad/sample
    static float lossDelay(float a, float w)
    {
        const float ph = std::atan2(a * std::sin(w), 1.0f - a * std::cos(w));
        return ph / w;
    }
    static float lossMag(float a, float w)
    {
        return (1.0f - a) / std::sqrt(1.0f - 2.0f * a * std::cos(w) + a * a);
    }

    void retune(bool hard)
    {
        float notes[kStrings];
        stringNotes(cur_.key, cur_.scale, cur_.bend ? cur_.bTaraf : 0, notes);
        const float det = cur_.bend ? n127(cur_.bDetune) : 0.0f;
        // the DETUNE bend: each string knocked off by its own fixed amount, up to 60 cents
        static const float offs[kStrings] = { 0.8f, -0.55f, 0.3f, -0.95f, 0.65f, -0.2f, 1.0f, -0.7f, 0.15f, -0.4f, 0.9f, -0.85f, 0.45f };
        for (int k = 0; k < kStrings; ++k)
        {
            base_[k] = notes[k] + det * 0.6f * offs[k];
            if (hard) { str_[k].w = kStrLen / 2; }
        }
        setPans(cur_.width);
        controlStrings(cur_, freezeSm_, cur_.bend ? n127(cur_.bRunaway) : 0.0f);
    }

    // the strings across the stereo field: low strings near the middle, alternating sides, wider as they go up
    void setPans(float widthKnob)
    {
        const float width = n127(widthKnob);
        for (int k = 0; k < kStrings; ++k)
        {
            const float pos = (k % 2 ? -1.0f : 1.0f) * (0.25f + 0.75f * (float)k / (float)(kStrings - 1)) * width;
            const float th = (pos + 1.0f) * 0.25f * kPi;
            str_[k].panL = std::cos(th); str_[k].panR = std::sin(th);
        }
        lastWidth_ = widthKnob;
    }

    void controlStrings(const Settings& s, float frz, float bRun)
    {
        if (s.width != lastWidth_) setPans(s.width);
        const float rate = modRate(s.mod), cents = modCents(s.mod);
        const float dt = (float)kCR / fs_;
        const float glide = rate > 0.0f ? 1.0f - std::exp(-dt * rate * 4.0f) : 0.05f;
        const float t60 = symT60(s.q);
        const float lossBase = symLoss(s.q);
        const float loss = lossBase + (0.02f - lossBase) * frz;
        for (int k = 0; k < kStrings; ++k)
        {
            if (rate > 0.0f)
            {
                modTimer_[k] -= dt * rate;
                if (modTimer_[k] <= 0.0f)
                {
                    modTimer_[k] += 0.6f + 0.8f * rng_.uni();
                    modTgt_[k] = rng_.bi();
                    ampTgt_[k] = 0.25f * rng_.bi();
                }
            }
            else { modTgt_[k] = 0.0f; ampTgt_[k] = 0.0f; }
            modCur_[k] += glide * (modTgt_[k] - modCur_[k]);
            ampCur_[k] += glide * (ampTgt_[k] - ampCur_[k]);
            if (rate <= 0.0f && std::fabs(modCur_[k]) < 1e-6f) { modCur_[k] = 0.0f; ampCur_[k] = 0.0f; }
            const float note = base_[k] + modCur_[k] * cents * 0.01f;
            const float f0 = std::min(mtof(note), 0.2f * fs_);
            hz_[k] = f0;
            const float w = 2.0f * kPi * f0 / fs_;
            StringV& sv = str_[k];
            sv.loss = loss;
            float len = fs_ / f0 - lossDelay(loss, w);
            sv.len = std::clamp(len, 2.0f, (float)(kStrLen - 4));
            // loop gain for the wanted T60 at the string's pitch, never above unity anywhere (DC passes the loss
            // filter at 1). Frozen: the losses lifted, the strings hold. RUNAWAY: past unity, held by the soft clip.
            const float want = std::pow(10.0f, -3.0f / (f0 * t60));
            float g = std::min(want / lossMag(loss, w), 0.9995f);
            g += (0.99999f - g) * frz;
            if (bRun > 0.0f) g = g + bRun * (1.006f - g);
            sv.g = g;
        }
    }

    Settings cur_;
    float fs_ = 48000.0f;
    // strings
    StringV str_[kStrings];
    float base_[kStrings] = {}, hz_[kStrings] = {};
    float modCur_[kStrings] = {}, modTgt_[kStrings] = {}, ampCur_[kStrings] = {}, ampTgt_[kStrings] = {}, modTimer_[kStrings] = {};
    float lastWidth_ = -1.0f;
    int crCount_ = 0;
    // pitch shifter
    float sh_[kShLen];
    int shWr_ = 0;
    float shMix_ = 0.0f, shW_ = 1920.0f, trackShift_ = 0.0f;
    float gd_[2] = {}, ga_[2] = {}, gb_[2] = {};
    static constexpr int kDecLen = 512;
    float decBuf_[kDecLen];
    int dec_ = 4, decW_ = 0, decN_ = 0, decSince_ = 0, misses_ = 0;
    float decAcc_ = 0.0f, period_ = 0.0f;
    // filters / followers
    float hpA_ = 0, hpS_ = 0, hpX_ = 0, exHpA_ = 0, exH_ = 0, exHx_ = 0, exLpA_ = 0, exL_ = 0, dcA_ = 0, dcX_ = 0, dcY_ = 0;
    float fastAtk_ = 0, fastRel_ = 0, slowAtk_ = 0, slowRel_ = 0, leadAtk_ = 0, leadRel_ = 0, gainSm_ = 0, parSm_ = 0;
    float eFast_ = 0, eSlow_ = 0, eLead_ = 0, peak_ = 0, env_ = 0, leadG_ = 0, ePk_ = 0, pkAtk_ = 0, pkRel_ = 0;
    float rU_ = 0, rY_ = 0, gc_ = 1, agcA_ = 0;
    int age_ = 1 << 30, hold_ = 0, holdoff_ = 2400, peakWin_ = 384;
    // lead filter
    float ic1_ = 0, ic2_ = 0, a1_ = 1, a2_ = 0, a3_ = 0, u1_ = 0;
    int svfCount_ = 0;
    // mixer state
    float gD_ = 0, gL_ = 0, gS_ = 0, gMix_ = 1, gOut_ = 1, freezeSm_ = 0;
    bool frozenByExp_ = false;
    float engageFade_ = 1.0f, fadeStep_ = 1.0f / 480.0f;
    int holdS_ = 0;
    float holdL_ = 0, holdR_ = 0;
    Rng rng_;
};

}  // namespace stz
