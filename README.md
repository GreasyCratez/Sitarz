# Sitarz

![Sitarz](docs/screenshots/sitarz.png)

Sitarz is an electric-sitar insert effect for standalone Akai MPCs, in the style of a polyphonic electric-sitar
pedal. Play anything into it (a guitar, a bass line, a sample, a synth) and every note gets a plucked sitar LEAD voice
with a buzzing bridge, which you can bend up with an expression pedal. Behind it, 13 SYMPATHETIC strings tuned to a key
and scale ring along with the notes that belong to them, like the taraf strings of a real sitar. A DRONE footswitch
freezes the strings into a tanpura bed, and MODULATION makes them drift and breathe.

![Sitarz, PEDAL page](docs/skin-preview/Sitarz%20-%20PEDAL%20(clean).png)

The first screen shows the pedal as a 3D object on the left and a control deck on the right. On the pedal: five
knobs (LEVELS: DRY, LEAD, SYMPATHETIC; TIMBRE: LEAD, SYMPATHETIC), the white PRESET knob, a two-digit display (left
digit the KEY, its point lit for a sharp; right digit the DECAY), a ladder of lamps for the SCALE, and the DRONE and
BYPASS footswitches with a lamp each. The deck repeats every control with its name and value, one Q-Link bank per
column. Press PEDAL again for MORE: the settings the pedal keeps behind its MODE encoder and its jacks (MODULATION,
Q, the bend range, both expression pedals, the sympathetic out, the preset save) plus our own LEVEL, MIX and WIDTH.
The BENT page holds seven circuit bends.

Not affiliated with or endorsed by the makers of the original hardware.

**Status: 0.2.1, look only.** Tested on the MPC Key 61 (MPC OS 3.11.0.12, see `tested.json`) and on the computer
(DSP tests pass, validator 0 errors, host_sim PASS, desktop editor snapshot of every tab). Not tested on other MPC models
or on the MPC Sample. Please report what you hear (see Contact). Identity (uid, parameter order) is fixed from this release on.

## Requirements

* An MPC with MPC OS 3.10.1 or later.
* On the MPC, set **Preferences > Enhancements (Beta) > Enable Enhancements** and **External Plugin Support**.

## Install

1. Copy the folder `GreasyCratez - VST - Sitarz` into the folder `VST2 Plugins` at the root of an MPC drive.
2. Restart the MPC.
3. Add Sitarz as an insert effect: **External VST Plugins > GreasyCratez > Sitarz**.

To remove Sitarz, delete the folder.

## MPC Sample (Knob FX)

Sitarz also runs on the MPC Sample as a Knob FX. You need firmware 1.4.0 or later. Set **MIDI Config > Dev
Enhancements (Beta) > Custom Plug-In Support**. Install Sitarz through the microSD card in SD Card Access mode. The
MPC Sample shows no plugin pages. The other controls keep the values of the loaded program.

| Knob | Without Shift | With Shift |
|---|---|---|
| 1 | Lead | Buzz (Lead Timbre) |
| 2 | Strings (Sympathetic) | Key |
| 3 | Mix | Decay |

## The controls

| Control | What it does |
|---|---|
| DRY | Your input: off at the left, unity at about 113, up to +2 dB. |
| LEAD | The plucked sitar voice: off at the left, up to +2 dB over your input. |
| SYMPATHETIC | The 13 sympathetic strings: off at the left, up to +6 dB. |
| LEAD TIMBRE | Dull to bright and buzzy: how hard the bridge buzzes and how bright the pluck's sweep starts. |
| SYM TIMBRE | The strings' tone: soft and round at the left, a bright jangling buzz at the right. |
| KEY | The key the strings are tuned to, C to B. |
| SCALE | Major, Minor and Exotic (major with a flat 2nd and 6th, the Bhairav scale), like the pedal; plus ours: Kafi, Yaman, minor pentatonic and Sa-Pa (just the root and fifth, a tanpura). Strings ring only for notes in the key and scale. |
| PRESET | W (the live knobs) and the pedal's ten slots 1 to 9 and X. Picking a slot recalls it until you turn a knob. |
| DECAY | 0 to 9: how long each plucked note rings, 0.35 s to about 28 s (default 3, 1.5 s). |
| DRONE | Freezes the sympathetic strings: they hold what they were ringing and stop listening to the input. Latching (the pedal's is held down). |
| BYPASS | On / off. Bypass is clean: the input passes untouched. |
| MODULATION | 0 to 9: the strings drift in pitch and level like a tanpura, slow to fast. 0 = still. |
| Q | 0 to 4: soft and natural to sharp and synthetic. The pluck's resonance and how long the strings ring. |
| BEND RANGE | How far the PITCH EXP pedal bends the lead: 1 to 11 semitones or an octave (default 2). |
| PITCH EXP + PEDAL IN | The pitch-bend expression pedal. Turn PEDAL IN on, then PITCH EXP heel = no bend, toe = the full BEND RANGE up. Only the lead bends; a played note bends in tune. Map PITCH EXP to a Q-Link or automate it. |
| DRONE EXP + PEDAL IN | The drone expression pedal. With PEDAL IN on, the heel mutes the strings and rocking it up fades them in, then freezes them. |
| SYM OUT | The pedal's separate strings output. Off: everything on both sides. On: dry and lead on the left, the strings alone on the right, for splitting in a mixer. |
| SAVE | Stores the live settings into the selected PRESET slot (1 to X). Slots are saved with the project. |
| LEVEL (ours) | Output level, 100 = unity. |
| MIX (ours) | The input against the pedal: 0 = the input only, 127 = the pedal only. |
| WIDTH (ours) | How far the strings spread across the stereo field. |

24 programs: Init (the manual's quick start), then Soul Sitar, Psych Raga, Tanpura Bed, Bollywood Chop, Dusty Loop
Sitar, Bhairav Morning, Desert Drone, Buzz Lead, Soft Sympathy, Glass Harp, Kafi Evening, Endless Raga, Slide Lead,
Synth Sitar, Natural Sitar, Split Strings and Drone Swell Pedal, and six Bent programs (Broken Bridge, Runaway Taraf,
Starved Clock, Octave Slips, Backwards Raga, Chromatic Cloud). Every program is level-matched to the dry signal
(-3.7 to +2.6 dB). Picking a program moves the knobs on the screen to its values.

## Pages and Q-Links

Touch a control to put its Q-Link bank on the four Q-Link knobs. Each bank is one column of the screen, top to bottom.

| Page | Banks (each bank one column, top to bottom) |
|---|---|
| PEDAL | Dry, Lead Timbre, Scale · Lead, Key, Preset · Sympathetic, Sym Timbre, Decay · Drone, Engage |
| MORE (press PEDAL again) | Modulation, Q, Width, Level · Bend Range, Pitch Exp, Pitch Exp On, Mix · Drone Exp, Drone Exp On, Sym Out |
| BENT | Bridge, Detune, Runaway, Clock · Tracker, Swell, Taraf, Bend |

In Program mode the Q-Links hold Level, Dry, Lead, Sympathetic · Lead Timbre, Sym Timbre, Key, Scale · Decay,
Modulation, Q, Bend Range · Drone, Engage, Pitch Exp, Mix. SAVE is touch only.

## What works, what does not

* Works (tested on the computer, `tests/dsp_test.cpp`): the strings are in tune with the key (0.00 cents off);
  an in-key note sets them ringing 22 dB more than an off-key one; DECAY 0 / 3 / 6 fall to -20 dB in 0.13 / 0.49 /
  2.1 s, matching the decay law; the drone holds the strings at -5.4 dB after 4 s (-80 dB without it), and the drone
  pedal's heel mutes them (-107 dB); the pitch bend lands +0.0 cents off at +2, +7 and +12 semitones, and an octave
  bend puts the octave 57 dB over the note; bypass bit-exact, BENT off bit-identical, 30 s of random settings with
  no NaN or overs, in tune and finite at 44.1, 48 and 96 kHz. host_sim PASS (the preset slots are saved with the
  project and come back on reload). Saving and recalling a slot by hand is not tested yet.
* Not like the pedal: the DRONE footswitch latches (a touch screen cannot hold); there are no expression jacks inside
  the MPC, so the pedals are parameters (PITCH EXP, DRONE EXP) to put on a Q-Link or automate; the sympathetic out is
  the right side of the insert; the pedal runs its DSP at 36 kHz, Sitarz at the MPC's rate.
* Every time constant the manual does not give (the bridge, the sweep, the modulation speed and depth, the string ring
  times, the level curves) is our reading; `docs/DESIGN.md` lists them.
* The bend follows one note at a time. A chord bends too, but less cleanly.

## CPU

About 4.3 % of one PC core with everything on and the bend in use (20 s of stereo in 0.86 s); host_sim measures 0.6 %
of a block on average. Not measured on the MPC yet; expect more than a simple effect, as 13 strings, the pluck and the
pitch tracker all run at once.

## BENT

The pedal's DSP board after a circuit bender got to it (REV GC-64). Bend down = the stock pedal, bit for bit.

| Bend | What it does |
|---|---|
| Bridge | The bridge filed flat: the buzz goes hard and metallic, a ring-mod snarl on the lead and the strings. |
| Detune | The tuning table scrambled: each string knocked off by its own amount, up to 60 cents. |
| Runaway | The output fed back into the strings: they swell up on their own and hang there. |
| Clock | The clock starved: the pedal's voice drops in sample rate, grainy and aliased. |
| Tracker | The note tracker slips: plucks jump an octave up or down, a fifth or a twelfth. |
| Swell | The envelope cap backwards: notes swell in instead of plucking, then stop. |
| Taraf | The strings restrung: Stock, Octaves (root and fifth in four octaves), Chromatic. |

## Look

Laid out like the sitar pedal Sitarz is modelled on, drawn and modelled from scratch: a landscape white-enamel box,
a pale green field of henna line art inside a maroon keyline, five black knurled knobs, a white knob in a maroon tag,
a red two-digit display, a ladder of scale lamps, two hex-nut footswitches. Ours: every stroke of the henna (paisleys,
rosettes and vines from code), the script wordmark "Sitarz" written with a broad-nib pen from our own letter paths
(a peacock feather's eye for the dot of the i), the sitar lying behind the word with a record for its gourd, and the
Greasy.wtf mark. The pedal is a path-traced render of our own Blender model (`tools/render_pedal.py`, print from
`tools/face_paint.py`); the control deck is dark rosewood with the Q-Link columns. No maker's name, logo or artwork.

## Contact

Found a bug? Open an issue here with the plugin version, your MPC model and MPC OS version.
Anything else: [support@greasy.wtf](mailto:support@greasy.wtf). New releases and announcements:
[Discord](https://greasy.wtf/discord). Made something with it? We love being tagged:
[X @GreasyCratez](https://x.com/GreasyCratez) · [Instagram @greasy.wtf](https://instagram.com/greasy.wtf),
or post it in #show-and-tell on [Discord](https://greasy.wtf/discord).
All GreasyCratez plugins: [greasy.wtf/cratez](https://greasy.wtf/cratez) and [mpcplug.com](https://mpcplug.com).
The plugins are free. [Leave a tip](https://ko-fi.com/greazy).

## Licence

MIT, Copyright (c) 2026 GreasyCratez. Fonts: OFL (`tools/fonts/`). All DSP is original; the original pedal's manual
was used as a reference only.

## Changes

* **0.2.1** (2026-12-31): look only. The pedal and its control deck lie on a butcher-block desk. Sound, parameters and
  Q-Links are unchanged.
* **0.2.0** (2026-12-18): first public release. Skin:  The pedal as a 3D object with live knob pointers, a working KEY / DECAY display
  and SCALE ladder; a control deck with the Q-Link columns (MORE now has its own deck page). Sound, parameters and
  Q-Link assignments unchanged (`Q-Links.json` is byte-identical to 0.1.0).
* **0.1.0** (2026-12-14): first build, never released.
