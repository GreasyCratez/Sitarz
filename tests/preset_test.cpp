// preset_test.cpp - the PRESET selector: factory slots, recall, release on a knob move, SAVE, unload with W.
// Built and run by tools/run_tests.py (-I../../framework is added there).
#include "../src/Sitarz.cpp"
#include <cstdio>

static int fails = 0;
#define CHECK(c, ...) do { if (!(c)) { ++fails; std::printf("FAIL line %d: ", __LINE__); std::printf(__VA_ARGS__); std::printf("\n"); } } while (0)

static unsigned rngState = 12345;
static float rnd() { rngState = rngState * 1664525u + 1013904223u; return ((rngState >> 8) & 0xFFFF) / 32768.0f - 1.0f; }

// plays a decaying noise pluck every 0.25 s for ~1 s, returns the output energy
static double render(Sitarz& p)
{
    rngState = 12345;   // the same input every time, so energies compare
    double e = 0;
    const int n = 128;
    float inL[n], inR[n], oL[n], oR[n];
    const float* ins[2] = { inL, inR };
    float* outs[2] = { oL, oR };
    for (int blk = 0; blk < 400; ++blk)
    {
        for (int i = 0; i < n; ++i)
        {
            const int t = blk * n + i;
            const float env = (t % 12000) < 2000 ? std::exp(-(float)(t % 12000) / 500.0f) : 0.0f;
            inL[i] = inR[i] = 0.4f * rnd() * env;
        }
        mpc::ProcessContext ctx;
        ctx.inputs = ins; ctx.outputs = outs; ctx.numInputs = 2; ctx.numOutputs = 2; ctx.numFrames = n; ctx.sampleRate = 48000.0;
        p.process(ctx);
        for (int i = 0; i < n; ++i) e += (double)oL[i] * oL[i] + (double)oR[i] * oR[i];
    }
    return e;
}

int main()
{
    Sitarz p;
    p.prepare(48000.0, 128);
    const int P = stp::kPreset;
    p.set(P, 0);
    const double w = render(p);
    CHECK(w > 0, "W is silent");

    for (int slot = 1; slot <= 10; ++slot)
    {
        Sitarz q; q.prepare(48000.0, 128);
        q.set(P, (float)slot);
        const double e = render(q);
        CHECK(std::fabs(e - w) > 1e-3 * w, "slot %d sounds the same as W (empty slot?)", slot);
    }

    // moving a held knob hands control back
    Sitarz ref; ref.prepare(48000.0, 128); render(ref);
    const double wSettled = render(ref);   // the knobs, after the start-up transient
    p.set(P, 1);
    render(p);
    const double s1 = render(p);
    p.set(stp::kDry, 0.0f);
    const double s1b = render(p);
    CHECK(std::fabs(s1 - s1b) > 1e-3 * s1, "moving Dry did not change the sound while slot 1 was held");

    // W unloads the slot
    p.set(stp::kDry, 76.0f);
    p.set(P, 0);
    const double w2 = render(p);
    render(p);   // let the previous sound ring out
    const double w3 = render(p);
    CHECK(std::fabs(w3 - wSettled) < 0.03 * wSettled, "W after a slot is not the knobs again (%g vs %g, slot was %g)", w3, wSettled, s1);
    (void)w2;

    // SAVE writes the live knobs into the selected slot (pick it, turn knobs, save, leave, come back)
    Sitarz r; r.prepare(48000.0, 128);
    r.set(P, 2); render(r);
    r.set(stp::kLead, 0.0f); r.set(stp::kDry, 127.0f);
    render(r);
    const double before = render(r);
    r.set(stp::kSave, 1.0f);
    render(r);
    r.set(P, 0); r.set(stp::kLead, 100.0f); r.set(stp::kDry, 60.0f);
    render(r); render(r);
    r.set(P, 2);
    render(r);
    const double after = render(r);
    CHECK(std::fabs(after - before) < 0.1 * before, "recalled saved slot differs from the sound saved (%g vs %g)", after, before);

    // a reset (transport / load) must not unload a recalled slot
    Sitarz t; t.prepare(48000.0, 128);
    t.set(P, 0); render(t);
    t.set(P, 3); render(t);
    const double h1 = render(t);
    t.reset(); render(t);
    const double h2 = render(t);
    CHECK(std::fabs(h1 - h2) < 0.1 * h1, "a reset dropped the recalled slot (%g vs %g)", h1, h2);

    std::printf(fails ? "\n%d FAILED\n" : "\npreset tests passed\n", fails);
    return fails ? 1 : 0;
}
