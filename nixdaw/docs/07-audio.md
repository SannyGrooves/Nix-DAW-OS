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

`"audio": { "server": "jack2", "jackDevice": "hw:0" }` runs the original JACK server instead. It opens the sound card alone, so **only JACK programs have sound**: not the browser, not the desktop. Windows music programs do have sound: their ASIO driver, WineASIO, then plays through this server. Choose it if a program needs a real JACK server. List your cards with `aplay -l`; a USB interface is often `hw:1`.

## Settings for one sound card

For a card that crackles, clicks or drifts. On the page "Audio", under "My sound card". Change one thing at a time. They work with PipeWire; only `implicitFeedback` also works with `jack2`.

1. Start DAW-OS with the card connected and type `wpctl status -n` in the terminal.
2. Find the card under "Devices", such as `alsa_card.usb-Focusrite_Scarlett_2i2_USB-00`.
3. Put a part of that name, such as `Focusrite`, in `soundCard.match`. Leave it empty for every card.

| Setting | Default | What it does |
|---|---|---|
| `soundCard.match` | `""` | the card these settings are for |
| `soundCard.name` | `""` | a name you recognise. Needs `match` |
| `soundCard.headroom` | `0` | extra room in the buffer, 0 to 8192 frames. **Try this first against crackles**, with 256. Adds that much delay |
| `soundCard.periodSize`, `soundCard.periods` | `0` | block size (16 to 2048, doubling) and number of blocks (2, 3, 4, 6, 8 or 16). 0 is automatic |
| `soundCard.neverSleep` | `false` | no click and no lost first note after a silence |
| `soundCard.proAudio` | `false` | every input and output as it is, without stereo pairs |
| `soundCard.irqMode` | `false` | follow the card's own signal, not a timer |
| `soundCard.disableBatch` | `false` | treat a USB card like a built-in one. Can lower its delay |
| `soundCard.rate`, `soundCard.format` | `0`, `""` | always this rate, and `S16LE`, `S24LE` (3 bytes), `S24_32LE` (4 bytes) or `S32LE` |
| `soundCard.implicitFeedback` | `false` | takes the clock from the card's inputs, for USB cards that drift. For all USB cards at once |

`pw-top` shows dropouts in the column ERR. `wpctl inspect NUMBER`, with the number from `wpctl status`, shows the settings in use.

## Extra parts of the sound server

| In `audio.modules` | What you get |
|---|---|
| `noiseRemoval` | "Microphone without noise", an extra microphone to choose in a program |
| `virtualCable` | what one program plays into "Virtual cable", another can record |
| `equalizer` | EasyEffects, a program with an equaliser and other effects for everything you hear |
| `network` | the output "Other computers on the network". Every DAW-OS with this part on plays it. There is no password: everyone in the network can listen and can send sound to you. Opens UDP ports 9875 and 46000 to 47024 |

## Ardour

Start **Ardour (PipeWire JACK)** from the menu and choose the JACK backend. It runs `pw-jack ardour9`, so Ardour talks to PipeWire as if it were JACK.

To change the buffer while running:

```bash
pw-metadata -n settings 0 clock.force-quantum 64     # 0 returns to automatic
```

## Choosing a kernel for audio

Start with `default`. Move to `realtime` only if you still get dropouts after trying a larger buffer, another USB port and closing other programs. `realtime` costs a long local compile and drops the Intel `i915` graphics driver (`03-kernel.md`).

## Your own VST folder

**Audio → Upload VST folder** in the builder takes a whole folder with plug-ins that need no installer. The name of a file does not say which system it is for, so the builder looks inside.

| In the folder | On DAW-OS | When |
|---|---|---|
| Linux VST3 (`.vst3`) | `/run/current-system/sw/lib/vst3/<folder>/` | during the build |
| Linux VST2 (`.so`) | `/run/current-system/sw/lib/vst/<folder>/` | during the build |
| Linux CLAP (`.clap`) | `/run/current-system/sw/lib/clap/<folder>/` | during the build |
| LV2 (`.lv2`) and LADSPA (`.so`) | `/run/current-system/sw/lib/lv2/` and `ladspa/` | during the build |
| Windows VST3, VST2 (`.dll`), CLAP, 64-bit | `~/.wine-vst/drive_c/Program Files/`, and through yabridge in `~/.vst3/yabridge`, `~/.vst/yabridge` and `~/.clap/yabridge` | first sign-in of each user |
| Presets, banks, other libraries | next to the plug-in, as they were | with the plug-in |
| Installers (`.exe`, `.msi`) | offered in the list on the page **Windows programs** | |
| macOS, 32-bit, other processors, AAX, Windows LV2 | left out, and named | |

- NixOS has no `/usr/lib/vst`. The folders above are in `VST3_PATH`, `VST_PATH`, `CLAP_PATH`, `LV2_PATH` and `LADSPA_PATH`, next to `~/.vst3` and the others. A program that does not read those needs `/run/current-system/sw/lib/vst3` in its own list.
- **Libraries.** Linux plug-ins expect libraries in `/usr/lib`. The build points them to the ones of NixOS. After an export the builder names each plug-in that asks for one DAW-OS does not have; that plug-in may not load.
- **The Linux ones are read-only.** A plug-in that writes next to itself, or looks for its data in `/usr/share`, needs its own way of installing.
- **For Windows music programs,** such as FL Studio, choose that in the list: then the plug-ins go in `~/.wine`, or in both.
- **A licence or registry settings** that an installer makes are not there when files are only copied. Use the installer for such a plug-in.
- On the live ISO, the copy for Windows plug-ins is made at every start, into memory, unless **Also when DAW-OS runs from the USB stick** is off. By hand: `nixdaw-plugins folders`.
- Linux plug-ins take about twice their size, because the untouched folder stays on the system for later updates.

Tried with Surge XT 1.3.4: the Linux VST3 and LV2 and, through yabridge, the Windows VST3 were recognised by the plug-in host Carla. They were not played.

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
