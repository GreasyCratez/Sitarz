# Sitarz: design notes

An electric-sitar effect modelled on the **Electro-Harmonix Ravish Sitar** type of pedal (a polyphonic sitar emulator:
a plucked, bendable LEAD voice with a buzzing bridge, plus a bank of SYMPATHETIC strings tuned to a key and scale).
Asked for by the user on 2026-12-14 ("suggest some effect that is not currently listed on OpenMPC or SampleMod that is
popular and unique ... then build it, follow our handbook"). Name **Sitarz** proposed by Claude, **not yet confirmed by
the user**. uid `Strz`, BENT REV **GC-64** (saffron mask, a sitar in the copper). Built on the Scrubz 0.1.3 shell
(no threads, no host calls, deferred prepare / reset on the audio thread, pedal-style preset hold with a staged-state
handshake, the preset-to-host parameter push from `gc_preset_report.h`).

## Why this effect

Checked 2026-12-14: the OpenMPC catalog (open-mpc/mpc-vst-plugins main, 524 entries), SampleMods (2wenty2wo/samplemods
main: 87 Knob FX, 22 plugins), the Z-Series FX pack listed there (574 effects, about 125 pedal models) and all 63
GreasyCratez repos. Rotary, vibe, talk box, wah, organ, multi-head echo, shimmer, freeze and reverse are all taken;
**no sitar effect is listed anywhere**. Closest: Hybridz has a "sitar drone" program (a tracking synth) and one
OpenMPC instrument has sympathetic strings; neither is an effect on your own audio.

Popular: the pedal has been in production since 2011 and is still stocked by the big US retailers; Premier Guitar gave
it 4 of 5 ([review](https://www.premierguitar.com/gear/electro-harmonix-ravish-sitar-pedal-review)). The electric
sitar is all over late-60s and 70s soul and pop (the Box Tops, B.J. Thomas, the Stylistics, the Delfonics, the
Spinners, Stevie Wonder; [Wikipedia, "Electric sitar"](https://en.wikipedia.org/wiki/Electric_sitar)), the records
beatmakers dig for, so a sitar on an MPC insert lands right in the crate.

## Sources

- The maker's manual: [ravish-manual.pdf](https://www.ehx.com/wp-content/uploads/2021/01/ravish-manual.pdf) (controls,
  ranges, defaults, the drone and expression behaviour, the scales). Reference only; nothing copied.
- **TONE3000**: not useful here. The pedal's sound is a pluck envelope and strings that ring and decay after the note:
  time-varying, so neither an IR (linear, time-invariant) nor a NAM capture (a near-static nonlinearity) can hold it.
- Sitar construction (13 taraf strings, the jawari bridge, Sa-Pa tanpura tuning, Bhairav / Kafi / Yaman thaats):
  general knowledge, cross-checked against the Wikipedia articles "Sitar" and "Thaat".
- All DSP is original.

## What the manual says, and what we did with it

| Pedal | Manual | Sitarz |
|---|---|---|
| DRY / LEAD / SYMPATHETIC LEVEL | three level knobs onto MAIN OUT, off at minimum; DRY and LEAD up to +2 dB, SYMPATHETIC up to +6 dB | the same ranges, square law in between (an audio taper). Defaults 76 / 88 / 72 (our reading: the lead sits on top, the strings under it) |
| LEAD voice | a plucked sitar note for every note you play, with the sitar's buzz | an onset detector (a 0.5 ms follower against a slower one, 1.8 x) starts a pluck; the note's level is the input's peak at the pluck times our own exponential decay, whatever the input does. Then the **bridge**: a one-sided wall that the waveform folds back from (first-order antiderivative anti-aliasing), so loud early cycles buzz and the buzz dies before the note. Then a **sweep**: a resonant state-variable filter whose centre falls with the pluck from bright (1.2 to 5.2 kHz) to warm (450 Hz), the sitar's "zing". A loudness follower (40 ms) holds the lead at the plucked level so the sweep and buzz shape the tone, not the volume |
| LEAD TIMBRE | duller to brighter and buzzier | how close the bridge sits to the pluck's peak (0.85 to 0.25 of it), how much buzz is heard (15 to 100 %), the sweep's top (1.2 to 5.2 kHz) and its band-pass share |
| SYMPATHETIC strings | strings tuned to KEY and SCALE that ring when you play their notes | **13 waveguide strings** (a sitar carries 11 to 17 taraf strings): a delay line, the bridge contact and a one-pole loss filter in each loop, fed from the input band-passed 100 Hz to 5 kHz. Tuned from the key upwards in the octave of C3; a scale too short to fill 13 strings starts again from the bottom, 4 cents sharp, as doubled taraf strings are. They ring only where the input has energy at their pitches: measured 22 dB more ring for an in-key note than an off-key one |
| SYM TIMBRE | the strings' tone | the bridge contact inside each loop (the jawari): energy moves to high partials while a string swings wide, then settles |
| KEY x SCALE | 12 keys; Major, Minor, Exotic (the manual: major with a flat second and sixth) | the same three (Exotic = Bhairav), plus ours: Kafi (Dorian), Yaman (Lydian), minor pentatonic and Sa-Pa (the tanpura's two notes) |
| DECAY 0..9 | the lead's decay, default 3 | a time constant of 50 ms x 80^(d/9): T60 0.35 s at 0, 1.5 s at 3 (default), 27.6 s at 9. Measured to -20 dB: 0.130 / 0.490 / 2.110 s at 0 / 3 / 6 (the law says 0.115 / 0.496 / 2.138 s) |
| MODULATION 0..9 | the strings' movement, like a tanpura; default 0 | a slow random drift of each string's tuning and level: 0 off, 1..9 = 0.06 to 3 Hz, 3 to 14 cents deep (our reading) |
| Q 0..4 | natural to synthetic and sharp; default 4 | the lead sweep's resonance (0.7 to 5.0) and how long and pure the strings ring (T60 1.4 to 6 s) |
| PITCH BEND (expression jack) | bends the lead up, range 1 semitone to an octave, default 2 | a **pitch-synchronous** two-grain shifter in the lead only, switched in while bent. A YIN tracker (on a 12 kHz copy every 10 ms, refined at full rate) finds the input's period, and every grain jump is a whole number of periods, so a played note keeps its phase and bends exactly. Measured: +0.0 cents at +2, +7 and +12 semitones; an octave bend puts 440 Hz 57 dB over the 220 Hz input. Chords and noise fall back to a 40 ms window |
| DRONE (preset footswitch held) | holding the footswitch freezes the sympathetic strings | the DRONE footswitch latches (a touch screen cannot hold): the input is cut from the strings and their losses lifted, so they hold what they were ringing. Measured: held at -5.4 dB after 4 s, against -80.3 dB free |
| DRONE expression jack | fades the strings in, then freezes them | heel = strings muted, toe = SYMPATHETIC LEVEL; rocking it up from the heel freezes them (a small hysteresis). Measured: heel -107.5 dB |
| SYMPATHETIC OUT jack | the strings alone on their own output | SYM OUT switch: left = dry + lead, right = the strings alone (the MPC has one stereo insert) |
| 10 presets | a preset selector and save | PRESET W (live) and 1..9, X; SAVE stores the live settings in the selected slot, choosing a slot recalls it until you touch a knob (the house pedal-style hold). Slots are saved with the project. 24 factory programs on top |
| 36 kHz internal rate | the pedal runs its DSP at 36,082 Hz | we run at the MPC's rate (44.1 / 48 / 96 kHz tested) |

Ours, not on the pedal: **LEVEL** (param 0, square law, 100 = unity, +4.2 dB at 127), **MIX** (0 = the input, 127 =
the pedal) and **WIDTH** (the strings spread across the stereo field: low strings near the middle, alternating sides,
wider as they go up).

Not in Sitarz: MIDI (the MPC gives effects no MIDI; automate the parameters), tempo sync (nothing in the pedal is
timed to a beat), the pedal's three-character display (the screen shows the values), the factory-reset gesture.

## BENT (REV GC-64)

The pedal's DSP board after a circuit bender got to it. BEND off = the stock pedal, bit for bit (tested).

| Bend | Board | What it does |
|---|---|---|
| Bridge | trimpot on the bridge-contact reference | the bridge filed flat: the lead's wall moves almost onto the signal and the strings' contact goes hard, a ring-mod snarl |
| Detune | lead lifted on the tuning table's EEPROM | each string knocked off by its own fixed amount, up to 60 cents |
| Runaway | bodge wire from the output to the strings | string loop gain past unity: the strings swell on their own, held by the soft ceiling |
| Clock | trimpot across the crystal | the wet path held for up to 12 samples with no filtering: aliasing |
| Tracker | jumper on the tracker input | each pluck may jump an octave up or down, a fifth or a twelfth |
| Swell | envelope cap turned round | the pluck envelope runs backwards: notes swell in over twice the decay time, then stop |
| Taraf | three taped jumpers | Stock, Octaves (Sa and Pa in four octaves), Chromatic |

## Levels (house rule)

`tests/dsp_test.cpp` against bypass, on a plucked riff and a chord made by Karplus-Strong: defaults -0.1 dB (riff) and
-1.4 dB (chord), peak 0.40; every program -3.7 .. +2.6 dB, highest peak 0.73. Every program is finite, under full
scale and not silent at 48 kHz; the strings stay in tune and finite at 44.1 and 96 kHz.

## CPU

PC: about 4.3 % of one core (20 s of stereo in 0.86 s) with everything in, the shifter bending. host_sim: 0.62 % of a
block on average. String tuning and modulation run at one step per 16 samples, the lead
filter's coefficients one per 8, the pitch tracker every 10 ms and only while bending. Not measured on the MPC yet.

## Face (0.2.0, 2026-12-14: the 3D pedal)

The user asked for the family's 3D style and for the face to follow the pedal Sitarz is modelled on. Route: handbook
`references/pedal-3d-process.md`. Reference: a straight-on product photo (kept outside the repo in
`briefs/Sitarz-ref/`, never shipped). `tools/face_geom.py` holds the positions measured off it,
`tools/face_paint.py` paints the flat print, `tools/render_pedal.py` (Blender 5.1, optional) bakes
`tools/chassis/pedal.png` and `anchors.json`, `tools/make_skin.py` draws the live parts and the deck.

| Part | The real pedal | Ours |
|---|---|---|
| Enclosure | landscape die-cast box, white enamel, side jacks | the same proportions (5.75 x 4.75 in), white enamel with a clear coat, two jacks left, three right |
| Field | pale green inside a maroon keyline, henna-style line art, a tag round the encoder | the same scheme; every paisley, rosette and vine drawn from code (seed 64) |
| Knobs | five black knobs with a fine knurl and a white line, in a row; LEVELS and TIMBRE headings | the same five as lathe-turned geometry (44 flutes), live white pointers in the plate's perspective |
| Encoder | a large smooth white knob (MODE / PRESET) | a white knob that is PRESET, with a maroon pointer (ours: the real one has none) |
| Mode lamps | KEY / DCY / MOD under the encoder | left out; the tag carries PRESET |
| Display | two red seven-segment digits | live: left digit KEY (C d E F G A b, the point lit for a sharp), right digit DECAY 0..9 |
| Scale ladder | SHARP, MAJOR, MINOR, EXOTIC with amber lamps | our seven scales (no SHARP row: the display's point does that), one live amber lamp |
| Wordmark | the product name in a maroon script with a tan shadow, a monument drawn behind it | "Sitarz" in our own broad-nib script, a peacock eye on the i; behind it a sitar with a record for its gourd |
| Top of the tag | a sacred syllable | a peacock feather's eye |
| Footswitches | two, hex nut, PRESET (hold: drone) and BYPASS | DRONE and BYPASS, the same hardware |
| Lamps | green by the left switch, red STATUS | DRONE green, STATUS red (led_glow.py adds the halo) |
| Maker's logo | bottom centre | the Greasy.wtf mark |

Still different, on purpose or by limit: one word instead of two lines; the knurl is fine and barely reads at screen
size; the ladder's lettering is about 7 px (the deck shows SCALE in full); the pedal's small PRESET lamp is left out.
The deck: dark rosewood, black knurled knobs for levels and timbres, ivory knobs for what the white knob sets on the
real pedal (KEY, SCALE, PRESET, DECAY). MORE has its own deck page with a notes card in the face's green.
The reference photo was not saved as a file (only a screenshot for measuring), so `face_compare.py` was not run.

Not seen on an MPC screen yet. The 12-frame KEY, 10-frame DECAY and 7-frame SCALE Image strips are bound to choice
parameters; the desktop editor draws the right frame at the defaults, other values are unchecked.

## Desk and margins (0.2.1, 2026-12-31)

Both pedal pages lie on the butcher-block desk (handbook `references/desk-and-margins.md`). The pedal is at 95 %
(camera 29.6 -> 31.2 in); the deck is placed from the plate's right edge, under the pedal plate in drawing order. Face
knob cells are 76 px (were 84) so neighbours do not overlap at the smaller size. BENT is unchanged.

## Face (0.1.0, replaced)

Drawn in `tools/make_skin.py`; the BENT board in `tools/bent_spec.py` with the family's `tools/bent_board.py`. Ours,
not a copy of the pedal's panel:

- a lacquered teak box with a thin brass inlay and a small paisley in each corner, cream print;
- brass knobs for the levels (DRY, LEAD, SYMPATHETIC; PRESET and DECAY smaller), peacock-teal knobs for the timbres,
  bone knobs for KEY and SCALE with a dark pointer; KEY's and PRESET's values glow amber like the pedal's display;
- the wordmark "sitarz" in Archivo Black, brass, hanging from a brass headline bar the way Devanagari letters hang
  from the shirorekha; the dot of the i is a peacock feather's eye;
- thirteen thin sympathetic strings run behind the wordmark over a bone bridge and nut;
- DRONE (amber) and ENGAGE (red) LEDs over two chrome footswitches, the crate mark between them;
- MORE (second press of PEDAL): the outboard controls in three columns, STRINGS, PITCH EXP and DRONE EXP.

The BENT page draws its labels in Bahnschrift and Consolas on Windows; elsewhere `make_skin.py` points it at stand-ins
(Barlow Semi Condensed, DejaVu Sans Mono), so a build off Windows looks slightly different on that page only.
