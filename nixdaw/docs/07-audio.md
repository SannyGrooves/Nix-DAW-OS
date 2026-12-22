# Audio workstation settings

## What is set up

| Part | Setting |
|---|---|
| Sound server | PipeWire, serving ALSA, PulseAudio and JACK programs; or `jack2` |
| Default buffer | `audio.quantum` = 128 frames at `audio.rate` = 48000 Hz (about 2.7 ms per buffer) |
| Allowed range | 32 to 2048 frames |
| Realtime rights | Users in the `audio` group: priority up to 95, unlimited locked memory |
| CPU | `performance` all the time, or with `automatic` only while a DAW runs ([`08-performance.md`](08-performance.md#maximum-performance-the-default)) |
| Kernel | `preempt=full`, `threadirqs`, `rcu_nocbs=all` |
| Programs | Ardour, Carla, qpwgraph (patch bay), LSP, Calf, Surge XT, x42, Dragonfly Reverb |
| Codecs | FFmpeg with FLAC, MP3, Opus, AAC and H.264 |

The buffer figure is one buffer's length, not the measured round trip through your audio interface. **No latency was measured**: there was no audio hardware.

**In a virtual machine PipeWire raises the buffer to at least 1024 frames by itself.** This is expected. On real hardware the profile's value applies. Check with:

```bash
pw-metadata -n settings
pw-top            # live buffer sizes and errors (xruns)
```

Latency tuning, DAW mode, ASIO for Windows DAWs and how to measure your computer are in [`08-performance.md`](08-performance.md).

## PipeWire or jack2

PipeWire is the default and suits most people: a DAW, the browser and Windows programs all have sound at the same time, and JACK programs work without changes.

`"audio": { "server": "jack2", "jackDevice": "hw:0" }` runs the original JACK server instead. It opens the sound card alone, so **only JACK programs have sound**: not the browser, not the desktop. Choose it if a program needs a real JACK server. List your cards with `aplay -l`; a USB interface is often `hw:1`.

## Ardour

Start **Ardour (PipeWire JACK)** from the menu and choose the JACK backend. It runs `pw-jack ardour9`, so Ardour talks to PipeWire as if it were JACK.

To change the buffer while running:

```bash
pw-metadata -n settings 0 clock.force-quantum 64     # 0 returns to automatic
```

## Choosing a kernel for audio

Start with `default`. Move to `realtime` only if you still get dropouts after trying a larger buffer, another USB port and closing other programs. `realtime` costs a long local compile and drops the Intel `i915` graphics driver (`03-kernel.md`).

## Windows VST plugins

yabridge needs its own older Wine (9.21), so it has a separate folder, `~/.wine-vst`, and the command `wine-vst`. This older Wine does not use `ntsync`.

```bash
wine-vst ~/Downloads/SynthSetup.exe
yabridgectl add "$HOME/.wine-vst/drive_c/Program Files/Common Files/VST3"
yabridgectl sync
```

Then rescan plugins in the DAW. No Windows plugin was tried while preparing this, and plugins with strong copy protection often do not work.

## Not included

Proprietary DAWs (set `"unfree": true` and add them to `audio.daws`), and hardware control-panel software that exists only for Windows.
