# Audio and DAWs

## Done

- PipeWire for ALSA, PulseAudio and JACK programs, at 48 kHz with a 128-frame buffer.
- Realtime priority and locked memory for the `audio` group.
- Ardour, Carla, qpwgraph, LSP, Calf and Surge XT.
- DAW mode, which tunes the machine while a music program runs.
- WineASIO for Windows DAWs.

## How it is built

| Part | File |
| --- | --- |
| PipeWire, limits, DAWs, plug-in paths | `nixdaw/modules/audio.nix` |
| DAW mode | `nixdaw/pkgs/nixdaw-tuning/dawmode.py` |
| DAW mode service | `nixdaw/modules/performance.nix` |
| WineASIO | `nixdaw/modules/windows.nix` |

DAW mode looks every 2 seconds for REAPER, FL Studio, Ableton Live, Cubase, Nuendo, Ardour, or a name in `tuning.extraDaws`. While one runs it:

- sets the processor to `performance`;
- limits wake-up delay to 10 µs;
- raises sound interrupt threads to priority 90;
- turns the NMI watchdog off.

It puts the earlier values back when the last program closes. Control it with `nixdaw-dawmode status | on | off | auto`. More: [guide 07](../nixdaw/docs/07-audio.md) and [guide 08](../nixdaw/docs/08-performance.md).

## To do

- [ ] Play and record with a real USB or PCI audio interface.
- [ ] Record eight tracks for 30 minutes at 128 frames without a dropout.
- [ ] Run REAPER (Linux version). Set `"unfree": true` and add `"reaper"` to `audio.daws`; only that the setting evaluates was checked.
- [ ] Try FL Studio under Wine. Image-Line does not support it.
- [x] Ableton Live and Cubase need changed Wine builds: both are choices in the builder, compiled during the build.
- [ ] Try Ableton Live and Cubase with those Wines. It needs a licence for each.
- [ ] Check DAW mode's processor speed settings on real hardware. The emulator has none.
- [ ] Put buffer size and sample rate within reach on the desktop.
- [ ] Decide on a real `jack2` server as an option, as the design asks.
- [ ] Add x42 and Dragonfly Reverb plug-ins, and fuller codecs (`ffmpeg-full`).
- [ ] Test FireWire and older sound cards, if you need them.
