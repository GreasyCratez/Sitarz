// DSP tests for src/sitar_engine.h and the factory programs in src/sitar_programs.h (no plugin framework).
// Build: python tools/run_tests.py (or tools/build_all.py). On Linux, tools/check_linux.sh runs it under ASan/UBSan.
//
// What it checks: bypass is the input bit for bit; Bend off is bit-identical whatever the bends say; the 13 sympathetic
// strings ring at their tuned pitches and answer in-key notes far more than off-key ones; DECAY sets the lead's decay;
// the drone freeze holds the strings and the DRONE pedal mutes them at the heel; PITCH EXP bends the lead up its range;
// LEAD TIMBRE adds the buzz; SYM OUT splits the strings to the right; in-place buffers; the defaults and every factory
// program level-matched against bypass, finite, under full scale and not silent; a 30 s fuzz; and a CPU figure.
#include "sitar_engine.h"
#include "sitar_params.h"
#include "sitar_programs.h"

#include <chrono>
#include <cmath>
#include <cstdio>
#include <functional>
#include <memory>
#include <string>
#include <vector>

using namespace stz;
static int fails = 0;
#define CHECK(c, ...) do { if (!(c)) { ++fails; std::printf("FAIL line %d: ", __LINE__); std::printf(__VA_ARGS__); std::printf("\n"); } } while (0)

static float FS = 48000.0f;
static const int B = 128;
using Sig = std::vector<float>;

struct Run
{
    std::unique_ptr<Engine> e{ new Engine() };
    Sig L, R;
    explicit Run(const Settings& s, float fs = FS) { e->set(s); e->prepare(fs); }
    // feed a mono signal (both inputs), or a stereo pair
    void feed(const Sig& inl, const Settings& s, const Sig* inr = nullptr)
    {
        const int n = (int)inl.size();
        L.assign((size_t)n, 0.0f); R.assign((size_t)n, 0.0f);
        for (int i = 0; i < n; i += B)
        {
            const int m = std::min(B, n - i);
            e->set(s);
            e->process(inl.data() + i, (inr ? inr->data() : inl.data()) + i, L.data() + i, R.data() + i, m);
        }
    }
    static float rms(const Sig& x, int from, int to)
    {
        double s = 0;
        from = std::max(0, from); to = std::min((int)x.size(), to);
        for (int i = from; i < to; ++i) s += (double)x[(size_t)i] * x[(size_t)i];
        return (float)std::sqrt(s / std::max(1, to - from));
    }
    float rmsLR(int from, int to) const { const float a = rms(L, from, to), b = rms(R, from, to); return std::sqrt(0.5f * (a * a + b * b)); }
    float peak() const { float p = 0; for (size_t i = 0; i < L.size(); ++i) p = std::max(p, std::max(std::fabs(L[i]), std::fabs(R[i]))); return p; }
    bool finite(float lim = 1.0001f) const
    {
        for (size_t i = 0; i < L.size(); ++i)
            if (!std::isfinite(L[i]) || !std::isfinite(R[i]) || std::fabs(L[i]) > lim || std::fabs(R[i]) > lim) return false;
        return true;
    }
};

static float db(float a) { return 20.0f * std::log10(std::max(a, 1e-9f)); }
static float sec(float s) { return s * FS; }

// A plucked string (Karplus-Strong) at a MIDI note: what a guitar or a sampled pluck into the pedal looks like.
static void addPluck(Sig& x, int at, float note, float amp, float dur, uint32_t seed)
{
    const float hz = mtof(note);
    const int len = std::max(2, (int)std::lround(FS / hz));
    std::vector<float> d((size_t)len);
    Rng g(seed);
    for (auto& v : d) v = g.bi();
    const int n = (int)sec(dur);
    float prev = 0.0f;
    for (int i = 0; i < n && at + i < (int)x.size(); ++i)
    {
        const size_t k = (size_t)(i % len);
        const float y = d[k];
        d[k] = 0.996f * 0.5f * (y + prev);
        prev = y;
        const float fade = i > n - 480 ? (float)(n - i) / 480.0f : 1.0f;
        x[(size_t)(at + i)] += amp * y * fade;
    }
}

// A short riff of plucks (notes as MIDI numbers), one every `step` seconds, then `tail` seconds of silence.
static Sig riff(std::initializer_list<float> notes, float amp, float step = 0.5f, float tail = 0.0f)
{
    Sig x((size_t)sec(step * (float)notes.size() + tail + 0.6f), 0.0f);
    int k = 0;
    for (float nt : notes) { addPluck(x, (int)sec(0.05f + step * (float)k), nt, amp, step + 0.4f, 1000u + (uint32_t)k * 77u); ++k; }
    return x;
}

static Sig sineSig(float hz, float amp, float dur, float start = 0.0f)
{
    Sig x((size_t)sec(dur), 0.0f);
    for (int i = (int)sec(start); i < (int)x.size(); ++i) x[(size_t)i] = amp * std::sin(2.0f * kPi * hz * (float)i / FS);
    return x;
}

// Goertzel power of x[from..to) at hz, Hann-windowed
static double tone(const Sig& x, int from, int to, double hz)
{
    const int n = to - from;
    const double w = 2.0 * 3.141592653589793 * hz / FS, c = 2.0 * std::cos(w);
    double s1 = 0, s2 = 0;
    for (int i = 0; i < n; ++i)
    {
        const double win = 0.5 - 0.5 * std::cos(2.0 * 3.141592653589793 * i / (n - 1));
        const double s0 = x[(size_t)(from + i)] * win + c * s1 - s2;
        s2 = s1; s1 = s0;
    }
    return s1 * s1 + s2 * s2 - c * s1 * s2;
}

// Only one part of the pedal sounding
static Settings only(const char* part)
{
    Settings s;
    s.dry = 0; s.lead = 0; s.sym = 0;
    if (part[0] == 'd') s.dry = 127;
    if (part[0] == 'l') s.lead = 127;
    if (part[0] == 's') s.sym = 127;
    return s;
}

int main()
{
    // ---- 1. bypass is the input, bit for bit
    {
        Settings s; s.engage = false; s.sym = 127; s.drone = true;
        Run r(s);
        Rng g; Sig in((size_t)FS);
        for (auto& v : in) v = 0.5f * g.bi();
        Sig inr = in; for (auto& v : inr) v *= -0.7f;
        r.feed(in, s, &inr);
        bool same = true;
        for (size_t i = 0; i < in.size(); ++i) if (r.L[i] != in[i] || r.R[i] != inr[i]) same = false;
        CHECK(same, "bypass is not bit-exact");
    }
    // ---- 2. Bend off: bit-identical whatever the bends say
    {
        Settings a; a.mod = 4; a.decay = 5;
        Settings b = a;
        b.bBridge = 127; b.bDetune = 90; b.bRunaway = 100; b.bClock = 127; b.bTracker = 127; b.bSwell = 127; b.bTaraf = 2;
        const Sig in = riff({ 57, 60, 64, 62, 59 }, 0.4f, 0.3f, 1.0f);
        Run ra(a), rb(b);
        ra.feed(in, a); rb.feed(in, b);
        bool same = true;
        for (size_t i = 0; i < in.size(); ++i) if (ra.L[i] != rb.L[i] || ra.R[i] != rb.R[i]) same = false;
        CHECK(same, "Bend off is not bit-identical");
        b.bend = true;
        Run rc(b); rc.feed(in, b);
        bool differs = false;
        for (size_t i = 0; i < in.size(); ++i) if (ra.L[i] != rc.L[i]) differs = true;
        CHECK(differs, "Bend on changes nothing");
        CHECK(rc.finite(), "Bend on (everything up) out of range");
    }
    // ---- 3. the strings' tuning: each rings at its note (C major from C3: 13 strings, no doubles)
    {
        Settings s = only("sym"); s.scale = 0; s.key = 0; s.symTimbre = 0; s.q = 4; s.width = 0;
        float notes[kStrings];
        stringNotes(0, 0, 0, notes);
        Run r(s);
        Sig imp((size_t)sec(3.0f), 0.0f);
        for (int i = 0; i < 48; ++i) imp[(size_t)(100 + i)] = 0.9f * (i % 2 ? -1.0f : 1.0f) * (1.0f - (float)i / 48.0f);
        imp[100] = 0.95f;
        r.feed(imp, s);
        float worst = 0.0f;
        for (int k : { 0, 4, 6, 9, 12 })
        {
            const double f0 = mtof(notes[k]);
            CHECK(std::fabs(r.e->stringHz(k) - f0) < 1e-3 * f0, "string %d set to %.2f Hz, wants %.2f", k, r.e->stringHz(k), f0);
            double best = -1, bestHz = f0;
            for (double c = -30.0; c <= 30.0; c += 0.25)
            {
                const double hz = f0 * std::pow(2.0, c / 1200.0);
                const double p = tone(r.L, (int)sec(0.2f), (int)sec(3.0f), hz);
                if (p > best) { best = p; bestHz = hz; }
            }
            const float cents = (float)(1200.0 * std::log2(bestHz / f0));
            worst = std::max(worst, std::fabs(cents));
            CHECK(std::fabs(cents) < 3.0f, "string %d (%.1f Hz) rings %+.1f cents off", k, f0, cents);
        }
        std::printf("  strings in tune: worst of five %.2f cents\n", worst);
        // every scale and key gives 13 strings in the playable range, rising
        for (int sc = 0; sc < kNumScales; ++sc)
            for (int key = 0; key < 12; ++key)
                for (int t = 0; t < 3; ++t)
                {
                    float nt[kStrings];
                    stringNotes(key, sc, t, nt);
                    bool ok = true;
                    for (int k = 0; k < kStrings; ++k) if (!(nt[k] >= 35.0f && nt[k] <= 91.0f)) ok = false;
                    CHECK(ok, "scale %d key %d taraf %d: a string out of range", sc, key, t);
                }
    }
    // ---- 4. sympathy: in-key notes set the strings ringing, off-key ones barely do
    {
        Settings s = only("sym"); s.scale = 0; s.key = 0;
        const Sig inKey = riff({ 55, 60, 64, 67 }, 0.4f, 0.4f, 1.5f), offKey = riff({ 54.5f, 61, 66, 63 }, 0.4f, 0.4f, 1.5f);
        Run a(s), b(s);
        a.feed(inKey, s); b.feed(offKey, s);
        const int t0 = (int)sec(1.8f), t1 = (int)sec(3.2f);
        const float d = db(a.rmsLR(t0, t1)) - db(b.rmsLR(t0, t1));
        std::printf("  sympathy: in-key notes ring the strings %.1f dB more than off-key ones\n", d);
        CHECK(d > 15.0f, "in-key vs off-key only %.1f dB", d);
        // and a held in-key note keeps them ringing after it stops (a T60 of ~6 s at Q 4)
        const float ring = db(a.rmsLR(t0, t1)) - db(Run::rms(inKey, 0, (int)sec(1.6f)));
        CHECK(ring > -45.0f, "strings hardly ring after the notes: %.1f dB", ring);
    }
    // ---- 5. DECAY: the lead's pluck dies away at the set rate whatever the input does
    {
        auto t20 = [&](int decay) {
            Settings s = only("lead"); s.decay = decay; s.leadTimbre = 0;
            Run r(s);
            Sig in = sineSig(220.0f, 0.3f, 4.0f, 0.1f);
            for (int i = (int)sec(0.1f); i < (int)sec(0.103f); ++i) in[(size_t)i] *= 2.0f;   // a pluck edge
            r.feed(in, s);
            const int w = (int)sec(0.01f);
            float ref = 0; int at = 0;
            for (int i = (int)sec(0.1f); i < (int)sec(0.2f); i += w) { const float v = r.rmsLR(i, i + w); if (v > ref) { ref = v; at = i; } }
            for (int i = at; i + w < (int)in.size(); i += w) if (r.rmsLR(i, i + w) < ref * 0.1f) return (float)(i - at) / FS;
            return -1.0f;
        };
        for (int d : { 0, 3, 6 })
        {
            const float want = 2.3026f * decayTau(d), got = t20(d);
            std::printf("  Decay %d: lead -20 dB after %.3f s (law %.3f s)\n", d, got, want);
            CHECK(got > 0.6f * want && got < 1.5f * want + 0.03f, "Decay %d: %.3f s, wants about %.3f s", d, got, want);
        }
    }
    // ---- 6. the drone: freeze holds what rings; without it the strings die away; the DRONE pedal's heel mutes them
    {
        const Sig in = riff({ 57, 60, 64 }, 0.5f, 0.3f, 4.0f);
        auto level = [&](bool drone, float sec0, float sec1) {
            Settings s = only("sym"); s.q = 2; s.scale = 1; s.key = 9;
            Run r(s);
            Sig a(in.begin(), in.begin() + (long)sec(1.0f));
            r.feed(a, s);
            Sig rest(in.begin() + (long)sec(1.0f), in.end());
            if (drone) s.drone = true;
            Run& rr = r;
            rr.feed(rest, s);
            return db(rr.rmsLR((int)sec(sec0), (int)sec(sec1)));
        };
        const float early = level(true, 0.1f, 0.6f), heldLate = level(true, 3.5f, 4.0f), freeLate = level(false, 3.5f, 4.0f);
        std::printf("  drone: held strings %.1f dB 3.4 s later; free strings %.1f dB\n", heldLate - early, freeLate - early);
        CHECK(heldLate - early > -6.0f, "drone does not hold: %.1f dB", heldLate - early);
        CHECK(freeLate - early < -20.0f, "free strings do not die away: %.1f dB", freeLate - early);
        Settings s = only("sym"); s.droneActive = true; s.droneExp = 0;
        Run r(s); r.feed(in, s);
        Settings t = s; t.droneExp = 127;
        Run r2(t); r2.feed(in, t);
        const float mute = db(r.rmsLR(0, (int)in.size())) - db(r2.rmsLR(0, (int)in.size()));
        std::printf("  DRONE pedal heel vs toe: %.1f dB\n", mute);
        CHECK(mute < -60.0f, "DRONE pedal heel leaves %.1f dB", mute);
    }
    // ---- 7. PITCH EXP: toe down bends the lead up the BEND RANGE (an octave here)
    {
        Settings s = only("lead"); s.decay = 9; s.leadTimbre = 0; s.pitchActive = true; s.pitchExp = 127; s.bendRange = 11;
        Sig in = sineSig(220.0f, 0.3f, 1.5f, 0.05f);
        Run r(s); r.feed(in, s);
        const int a = (int)sec(0.6f), b = (int)sec(1.4f);
        const double up = tone(r.L, a, b, 440.0), orig = tone(r.L, a, b, 220.0);
        const float d = (float)(10.0 * std::log10((up + 1e-30) / (orig + 1e-30)));
        std::printf("  bend: an octave up, 440 Hz %.1f dB over 220 Hz\n", d);
        CHECK(d > 12.0f, "bend not an octave up: %.1f dB", d);
        // in tune: two semitones on G3 and an octave on a saw (harmonics), by a fine scan around the wanted pitch
        auto bentTo = [&](float hz, int range, bool saw, float want) {
            Settings t = only("lead"); t.decay = 9; t.leadTimbre = 0; t.pitchActive = true; t.pitchExp = 127; t.bendRange = range;
            Sig x((size_t)sec(1.6f), 0.0f);
            for (int i = (int)sec(0.05f); i < (int)x.size(); ++i)
            {
                const float ph = hz * (float)i / FS;
                x[(size_t)i] = saw ? 0.25f * (2.0f * (ph - std::floor(ph)) - 1.0f) : 0.3f * std::sin(2.0f * kPi * ph);
            }
            Run rr(t); rr.feed(x, t);
            double best = -1, bestHz = want;
            for (double c = -40.0; c <= 40.0; c += 0.25)
            {
                const double f = want * std::pow(2.0, c / 1200.0);
                const double pw = tone(rr.L, (int)sec(0.5f), (int)sec(1.5f), f);
                if (pw > best) { best = pw; bestHz = f; }
            }
            return (float)(1200.0 * std::log2(bestHz / want));
        };
        const float c2 = bentTo(196.0f, 1, false, 220.0f), c12 = bentTo(110.0f, 11, true, 220.0f), c7 = bentTo(146.83f, 6, true, 220.0f);
        std::printf("  bend tuning: +2 st %+.1f cents, +7 st %+.1f cents, +12 st (saw) %+.1f cents\n", c2, c7, c12);
        CHECK(std::fabs(c2) < 3.0f && std::fabs(c7) < 3.0f && std::fabs(c12) < 3.0f, "bend out of tune");
        s.pitchExp = 0;
        Run r2(s); r2.feed(in, s);
        const double u2 = tone(r2.L, a, b, 440.0), o2 = tone(r2.L, a, b, 220.0);
        CHECK(o2 > 30.0 * u2, "heel down still bent");
    }
    // ---- 8. LEAD TIMBRE: the buzz (bridge) adds harmonics
    {
        auto bright = [&](float lt) {
            Settings s = only("lead"); s.leadTimbre = lt; s.decay = 6;
            Run r(s);
            Sig in = sineSig(196.0f, 0.3f, 1.0f, 0.05f);
            r.feed(in, s);
            const int a = (int)sec(0.15f), b = (int)sec(0.65f);
            double h = 0;
            for (int k = 2; k <= 12; ++k) h += tone(r.L, a, b, 196.0 * k);
            return (float)(10.0 * std::log10((h + 1e-30) / (tone(r.L, a, b, 196.0) + 1e-30)));
        };
        const float lo = bright(0), hi = bright(127);
        std::printf("  lead timbre: harmonics %.1f dB (0) -> %.1f dB (127) against the fundamental\n", lo, hi);
        CHECK(hi > lo + 10.0f, "LEAD TIMBRE adds little buzz");
    }
    // ---- 9. SYM OUT: the strings alone on the right; dry and lead on the left
    {
        Settings s; s.symOut = true; s.dry = 0; s.lead = 0; s.sym = 127; s.scale = 0;
        const Sig in = riff({ 60, 64, 67 }, 0.4f, 0.3f, 0.5f);
        Run r(s); r.feed(in, s);
        const float left = Run::rms(r.L, 0, (int)in.size()), right = Run::rms(r.R, 0, (int)in.size());
        CHECK(left < 1e-6f && right > 1e-3f, "SYM OUT: left %.2e, right %.2e", left, right);
    }
    // ---- 10. in place: the same buffer in and out gives the same result
    {
        Settings s; s.mod = 3;
        const Sig in = riff({ 57, 62, 65 }, 0.4f, 0.3f, 0.3f);
        Run a(s); a.feed(in, s);
        Engine e; e.set(s); e.prepare(FS);
        Sig l = in, r = in;
        for (int i = 0; i < (int)in.size(); i += B) { const int m = std::min(B, (int)in.size() - i); e.set(s); e.process(l.data() + i, r.data() + i, l.data() + i, r.data() + i, m); }
        bool same = true;
        for (size_t i = 0; i < in.size(); ++i) if (l[i] != a.L[i] || r[i] != a.R[i]) same = false;
        CHECK(same, "in-place processing differs");
    }
    // ---- 11. level matching against bypass, and every factory program
    {
        // two kinds of input: a plucked riff (guitar / sampled pluck) and a sustained chord stab
        const Sig pl = riff({ 57, 60, 62, 64, 67, 64, 62, 60 }, 0.45f, 0.35f, 1.0f);
        Sig ch = sineSig(220.0f, 0.12f, 3.5f, 0.05f);
        { const Sig b = sineSig(277.18f, 0.12f, 3.5f, 0.05f), c = sineSig(329.63f, 0.12f, 3.5f, 0.05f);
          for (size_t i = 0; i < ch.size(); ++i) ch[i] += b[i] + c[i]; }
        auto rel = [&](const Settings& s, const Sig& in, float* pk) {
            Run r(s); r.feed(in, s);
            if (pk) *pk = std::max(*pk, r.peak());
            return db(r.rmsLR(0, (int)in.size())) - db(Run::rms(in, 0, (int)in.size()));
        };
        float pk = 0;
        const float dp = rel(Settings(), pl, &pk), dc = rel(Settings(), ch, &pk);
        std::printf("  defaults vs bypass: riff %+.1f dB, chord %+.1f dB (peak %.2f)\n", dp, dc, pk);
        CHECK(dp > -2.0f && dp < 2.5f, "defaults riff level %+.1f dB", dp);
        CHECK(dc > -2.0f && dc < 2.5f, "defaults chord level %+.1f dB", dc);
        int n = 0;
        float lo = 99, hi = -99, pmax = 0;
        for (const stp::ProgDef& p : stp::programs())
        {
            const std::vector<float> v = stp::programValues(p);
            Settings s = stp::toSettings(v.data());
            float pkp = 0;
            const float a = rel(s, pl, &pkp), b = rel(s, ch, &pkp);
            Run r(s); r.feed(pl, s);
            const bool fin = r.finite();
            std::printf("    %-24s riff %+5.1f dB  chord %+5.1f dB  peak %.2f\n", p.name, a, b, pkp);
            CHECK(fin, "program %s not finite / over full scale", p.name);
            CHECK(a > -5.0f && a < 4.0f, "program %s riff level %+.1f dB", p.name, a);
            CHECK(b > -5.0f && b < 4.0f, "program %s chord level %+.1f dB", p.name, b);
            CHECK(pkp < 0.92f, "program %s peak %.2f", p.name, pkp);
            CHECK(r.rmsLR(0, (int)pl.size()) > 1e-3f, "program %s is silent", p.name);
            lo = std::min(lo, std::min(a, b)); hi = std::max(hi, std::max(a, b)); pmax = std::max(pmax, pkp);
            ++n;
        }
        std::printf("  %d programs rendered: %+.1f .. %+.1f dB against bypass, peak %.2f\n", n, lo, hi, pmax);
        CHECK(n >= 8 + 3 && n <= 24 + 6, "program count %d", n);
        CHECK(std::string(stp::programs()[0].name) == "Init", "program 0 is not Init");
    }
    // ---- 12. other sample rates: tuned and finite at 44.1 and 96 kHz
    for (float fs : { 44100.0f, 96000.0f })
    {
        FS = fs;
        Settings s; s.sym = 127; s.bend = true; s.bTaraf = 1; s.key = 11;
        Run r(s, fs);
        const Sig in = riff({ 47, 59, 62 }, 0.5f, 0.3f, 0.5f);
        r.feed(in, s);
        CHECK(r.finite(), "%.0f Hz: out of range", fs);
        float nt[kStrings]; stringNotes(11, s.scale, 1, nt);
        CHECK(std::fabs(r.e->stringHz(0) - mtof(nt[0])) < 0.01f, "%.0f Hz: lowest string mistuned", fs);
        FS = 48000.0f;
    }
    // ---- 13. fuzz: random settings every block, 30 s, sometimes hot input
    {
        Settings s;
        Engine e; e.set(s); e.prepare(44100.0f);
        Rng g; std::vector<float> a(512), b(512), oa(512), ob(512);
        bool ok = true;
        auto k127 = [&]() { return 127.0f * g.uni(); };
        for (int blk = 0; blk < 44100 * 30 / 256; ++blk)
        {
            const int m = 1 + (int)(g.uni() * 511.0f);
            if (blk % 5 == 0)
            {
                s.engage = g.uni() < 0.9f; s.dry = k127(); s.lead = k127(); s.sym = k127(); s.leadTimbre = k127(); s.symTimbre = k127();
                s.key = (int)(12 * g.uni()); s.scale = (int)(kNumScales * g.uni()); s.decay = (int)(10 * g.uni());
                s.mod = (int)(10 * g.uni()); s.q = (int)(5 * g.uni()); s.bendRange = (int)(12 * g.uni());
                s.drone = g.uni() < 0.2f; s.pitchExp = k127(); s.pitchActive = g.uni() < 0.4f; s.droneExp = k127();
                s.droneActive = g.uni() < 0.3f; s.symOut = g.uni() < 0.2f; s.mix = k127(); s.width = k127(); s.level = k127();
                s.bend = g.uni() < 0.5f; s.bBridge = k127(); s.bDetune = k127(); s.bRunaway = k127(); s.bClock = k127();
                s.bTracker = k127(); s.bSwell = k127(); s.bTaraf = (int)(3 * g.uni());
                if (g.uni() < 0.02f) e.reset();
            }
            const float amp = g.uni() < 0.05f ? 4.0f : g.uni();
            const bool tonal = g.uni() < 0.5f;
            for (int j = 0; j < m; ++j)
            {
                const float t = tonal ? std::sin(0.05f * (float)(blk * 512 + j)) : g.bi();
                a[(size_t)j] = amp * t; b[(size_t)j] = amp * (tonal ? t : g.bi());
            }
            e.set(s);
            e.process(a.data(), b.data(), oa.data(), ob.data(), m);
            for (int j = 0; j < m; ++j)
            {
                if (!std::isfinite(oa[(size_t)j]) || !std::isfinite(ob[(size_t)j])) ok = false;
                if (s.engage && amp <= 1.0f && (std::fabs(oa[(size_t)j]) > 1.0001f || std::fabs(ob[(size_t)j]) > 1.0001f)) ok = false;
            }
        }
        CHECK(ok, "fuzz: non-finite or over full scale");
    }
    // ---- 14. CPU: the busiest settings, x real time
    {
        Settings s; s.mod = 9; s.pitchActive = true; s.pitchExp = 90; s.bendRange = 11; s.bend = true; s.bRunaway = 60;
        s.bTracker = 100; s.bSwell = 50; s.bBridge = 60;
        Engine e; e.set(s); e.prepare(48000.0f);
        std::vector<float> a(256), b(256), oa(256), ob(256);
        Rng g; for (int j = 0; j < 256; ++j) { a[(size_t)j] = 0.3f * g.bi(); b[(size_t)j] = 0.3f * g.bi(); }
        const int blocks = 48000 * 20 / 256;
        const auto t0 = std::chrono::steady_clock::now();
        for (int i = 0; i < blocks; ++i) { e.set(s); e.process(a.data(), b.data(), oa.data(), ob.data(), 256); }
        const double secs = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
        std::printf("  CPU: 20 s of stereo in %.3f s (%.2f %% of one PC core)\n", secs, 100.0 * secs / 20.0);
    }
    std::printf(fails ? "\n%d FAILED\n" : "\nall DSP tests passed\n", fails);
    return fails ? 1 : 0;
}
