// render_demo.cpp - renders docs/demo: a plucked riff dry, then through a few Sitarz programs, into one stereo WAV,
// so the sound can be heard before the plugin is installed. Uses the same engine and programs the plugin ships.
// Build and run (from the project folder):
//   g++ -std=c++17 -O2 -Isrc tests/render_demo.cpp -o build/render_demo && ./build/render_demo build/sitarz-demo.wav
//
// SPDX-License-Identifier: MIT
#include "sitar_engine.h"
#include "sitar_params.h"
#include "sitar_programs.h"

#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <string>
#include <vector>

using namespace stz;
static const float FS = 48000.0f;
using Sig = std::vector<float>;

// A plucked string (Karplus-Strong) at a MIDI note, the same input the DSP tests use.
static void addPluck(Sig& x, int at, float note, float amp, float dur, uint32_t seed)
{
    const int len = std::max(2, (int)std::lround(FS / mtof(note)));
    std::vector<float> d((size_t)len);
    Rng g(seed);
    for (auto& v : d) v = g.bi();
    const int n = (int)(dur * FS);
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

// A minor-pentatonic phrase from `root` (a MIDI note), one pluck every `step` seconds, then a held last note.
static Sig phrase(float root, float step, float tail)
{
    static const float iv[] = { 0, 3, 5, 7, 10, 7, 5, 3, 0, 7 };
    const int n = (int)(sizeof iv / sizeof iv[0]);
    Sig x((size_t)((step * (float)n + tail) * FS), 0.0f);
    for (int k = 0; k < n; ++k)
        addPluck(x, (int)((0.05f + step * (float)k) * FS), root + iv[k], 0.42f, k == n - 1 ? tail : step + 0.4f, 500u + (uint32_t)k * 31u);
    return x;
}

static const stp::ProgDef* prog(const char* name)
{
    for (const auto& p : stp::programs()) if (std::strcmp(p.name, name) == 0) return &p;
    std::fprintf(stderr, "no program %s\n", name);
    return nullptr;
}

int main(int argc, char** argv)
{
    const char* out = argc > 1 ? argv[1] : "sitarz-demo.wav";
    std::vector<float> L, R;
    const int gap = (int)(0.6f * FS);
    auto silence = [&](int n) { L.insert(L.end(), (size_t)n, 0.0f); R.insert(R.end(), (size_t)n, 0.0f); };

    // 1. the phrase dry, in A
    {
        const Sig in = phrase(57, 0.32f, 2.2f);
        for (float v : in) { L.push_back(v); R.push_back(v); }
        silence(gap);
    }
    // 2. programs, each with the key set to the phrase's key (A) and the scale left as the program has it
    struct Seg { const char* name; float pitchRamp; };
    const Seg segs[] = { { "Init", 0 }, { "Soul Sitar", 0 }, { "Psych Raga", 0 }, { "Endless Raga", 0 }, { "Slide Lead", 1 },
                         { "Bent: Backwards Raga", 0 } };
    for (const Seg& sg : segs)
    {
        const stp::ProgDef* p = prog(sg.name);
        if (!p) return 1;
        std::vector<float> v = stp::programValues(*p);
        v[stp::kKey] = 9.0f;  // A
        if (v[stp::kScale] == 0.0f) v[stp::kScale] = 1.0f;  // the phrase is minor
        Settings s = stp::toSettings(v.data());
        Engine e; e.set(s); e.prepare(FS);
        const Sig in = phrase(57, 0.32f, 3.0f);
        const int n = (int)in.size();
        std::vector<float> l((size_t)n), r((size_t)n);
        for (int i = 0; i < n; i += 128)
        {
            const int m = std::min(128, n - i);
            if (sg.pitchRamp > 0.0f)  // rock the PITCH EXP pedal up over the held last note, then back
            {
                const float t = (float)i / FS, held = 0.05f + 0.32f * 9.0f + 0.3f;
                const float u = t < held ? 0.0f : std::min(1.0f, (t - held) / 0.5f) * (t < held + 1.6f ? 1.0f : std::max(0.0f, 1.0f - (t - held - 1.6f) / 0.4f));
                v[stp::kPitchExp] = 127.0f * u;
                s = stp::toSettings(v.data());
                e.set(s);
            }
            e.process(in.data() + i, in.data() + i, l.data() + i, r.data() + i, m);
        }
        L.insert(L.end(), l.begin(), l.end()); R.insert(R.end(), r.begin(), r.end());
        silence(gap);
        std::printf("%-22s %5.1f s\n", sg.name, (float)L.size() / FS);
    }

    // 16-bit stereo WAV
    FILE* f = std::fopen(out, "wb");
    if (!f) return 1;
    const uint32_t frames = (uint32_t)L.size(), dataBytes = frames * 4, rate = (uint32_t)FS, byteRate = rate * 4;
    const uint16_t fmt = 1, ch = 2, align = 4, bits = 16;
    const uint32_t riffSize = 36 + dataBytes, fmtSize = 16;
    std::fwrite("RIFF", 1, 4, f); std::fwrite(&riffSize, 4, 1, f); std::fwrite("WAVEfmt ", 1, 8, f);
    std::fwrite(&fmtSize, 4, 1, f); std::fwrite(&fmt, 2, 1, f); std::fwrite(&ch, 2, 1, f); std::fwrite(&rate, 4, 1, f);
    std::fwrite(&byteRate, 4, 1, f); std::fwrite(&align, 2, 1, f); std::fwrite(&bits, 2, 1, f);
    std::fwrite("data", 1, 4, f); std::fwrite(&dataBytes, 4, 1, f);
    float pk = 0.0f;
    for (uint32_t i = 0; i < frames; ++i)
    {
        pk = std::max(pk, std::max(std::fabs(L[i]), std::fabs(R[i])));
        const int16_t a = (int16_t)std::lround(std::clamp(L[i], -1.0f, 1.0f) * 32767.0f);
        const int16_t b = (int16_t)std::lround(std::clamp(R[i], -1.0f, 1.0f) * 32767.0f);
        std::fwrite(&a, 2, 1, f); std::fwrite(&b, 2, 1, f);
    }
    std::fclose(f);
    std::printf("wrote %s: %.1f s, peak %.2f\n", out, (float)frames / FS, pk);
    return 0;
}
