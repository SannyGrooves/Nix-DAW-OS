# Low latency and DAW mode

The aim is audio that does not crackle at a small buffer. That needs the processor to answer the sound card on time, every time.

## Is a special kernel needed?

No. Ubuntu's `linux-lowlatency` is the ordinary Ubuntu kernel built and booted differently, and the stock NixOS 6.18 kernel already has those build options:

| Build option | What it allows |
|---|---|
| `CONFIG_HZ=1000` | a 1 ms timer tick |
| `CONFIG_PREEMPT_DYNAMIC` | choosing full preemption at boot |
| `CONFIG_IRQ_FORCED_THREADING` | `threadirqs` |
| `CONFIG_NO_HZ_FULL` | stopping the tick on busy cores |
| `CONFIG_RCU_NOCB_CPU` | moving RCU callbacks out of soft interrupts |
| `CONFIG_CPU_ISOLATION` | reserving cores (not used here) |

So the image keeps the stock kernel, updates arrive ready built, and only boot and runtime settings change. Ubuntu itself has said it plans to retire the separate flavour in favour of settings on the generic kernel ([Ubuntu Discourse](https://discourse.ubuntu.com/t/fine-tuning-the-ubuntu-24-04-kernel-for-low-latency-throughput-and-power-efficiency/44834)).

## What Windows calls DPCs

Linux has no DPCs. The same job, work that an interrupt leaves for a moment later, is done by these:

| Windows | Linux | What the image does |
|---|---|---|
| Interrupt service routine | interrupt handler | `threadirqs`: it runs as a thread with a priority |
| DPC | softirq and tasklet | handled after their interrupt's thread; DAW mode puts sound interrupts first |
| DPC used as a timer | timer softirq, high-resolution timer | unchanged |
| Deferred clean-up | RCU callbacks | `rcu_nocbs=all`: ordinary threads do it |
| Latency monitor tool | `nixdaw-latency-check` | rates per second and wake-up times |

A threaded interrupt can be outranked by audio work, which a DPC never can. That is the main difference.

## Settings

Set in `modules/performance.nix`.

### Maximum performance (the default)

`"tuning": { "power": "maximum" }` keeps these on from start to shutdown, with or without a DAW:

| Setting | Why |
|---|---|
| Governor and energy preference `performance` | no delay while the clock speed goes up |
| `intel_idle.max_cstate=1`, `processor.max_cstate=1`, wake-up limit of 10 µs | no deep processor sleep (C-states above C1) |
| `usbcore.autosuspend=-1` | USB interfaces are never suspended |
| Sound card power saving off | no click or delay when sound starts |
| `pcie_aspm.policy=performance` | no sleep on the PCI Express link |
| Sound interrupts at priority 90 | sound cards are served first |

It uses more power and makes more heat. On a laptop, choose `automatic`: then the same things happen only while a DAW runs, except the boot settings, which are left out.

`"idlePolling": true` also turns C1 off (`idle=poll`). The processor then never rests. It can be **slower**, because the other cores leave less room for turbo speed. Use it only when the Latency Checker shows a real gain.

### Used

| Setting | When | Why |
|---|---|---|
| `preempt=full` | always | urgent work interrupts the kernel sooner |
| `threadirqs` | always | interrupt handlers get priorities |
| `rcu_nocbs=all` | always | RCU callbacks run in threads, not in soft interrupts |
| `vm.compaction_proactiveness=0` | always | no memory reshuffling in the background |
| `vm.swappiness=10` | always | samples and plugins stay in memory |
| Realtime priority 95, unlimited locked memory, nice -19 for group `audio` | always | DAWs and Wine can ask for priority |
| Processor governor and energy preference `performance` | DAW mode, or always with `maximum` | full clock speed without ramp-up delay |
| Wake-up limit of 10 µs (`/dev/cpu_dma_latency`) | DAW mode | cores do not sleep deeply between buffers |
| Sound interrupt threads at priority 90 | DAW mode | sound cards, USB and FireWire are served before audio processing (83 to 88) |
| NMI watchdog off | DAW mode | one periodic interrupt less |

### Not used

| Setting | Why not |
|---|---|
| `nohz_full=all` | Off by default: it changed little here (below), and it makes every switch between a program and the kernel cost more. `"tickless": true` turns it on |
| `rcutree.enable_rcu_lazy=1` | saves power, does not lower latency |
| `mitigations=off`, `split_lock_detect=off` | switch off security or safety checks |
| `lru_gen/min_ttl_ms=1000` | when memory is full, this kills a program sooner; it could be the DAW |
| Smaller `vm.dirty_ratio` | default kept: its effect on recording was not tested |
| Kernel samepage merging off | already off |
| Cores reserved with `isolcpus` | the DAW cannot use a reserved core unless it is told to |
| `PREEMPT_RT` | available as `"kernel": "realtime"`; long compile, no Intel `i915` (`03-kernel.md`) |
| `sched_ext` schedulers | not evaluated |

### What the two larger settings changed

The same image booted three times. Soft interrupts per second on two processors, with timer interrupts in brackets:

| Load | `threadirqs preempt=full` | plus `rcu_nocbs=all` | plus `nohz_full=all` |
|---|---|---|---|
| Idle desktop | 872 (1910) | 340 (1951) | 368 (1796) |
| Two busy cores | 717 (1943) | 222 (1958) | 194 (1795) |
| One busy core and a timer every 1.3 ms | 475 (2210) | 171 (2191) | 137 (1964) |

`rcu_nocbs=all` cut soft interrupts to about a third, almost all of it RCU work (426, 504 and 278 per second down to under 40). The work still happens, in threads that audio can outrank. These are single 30-second runs in an emulator without hardware virtualisation: the direction is clear, the exact figures will differ on a real PC.

## DAW mode

A small service looks every 2 seconds for a music program. When one runs, it applies the settings marked "DAW mode". When the last one closes, it puts the earlier values back.

| Program | Recognised by file name |
|---|---|
| REAPER | `reaper` (Linux) or `reaper.exe` |
| FL Studio | `FL64.exe`, `FL.exe` |
| Ableton Live | `Ableton Live ... .exe` |
| Cubase, Nuendo | `Cubase14.exe`, `Nuendo13.exe` and so on |
| Ardour | `ardour`, `ardour-9.x` |
| Bitwig Studio, Studio One, Waveform, Renoise | `bitwig-studio`, `Studio One.exe`, `Waveform13`, `renoise` |
| LMMS, Zrythm, Qtractor, Hydrogen, Audacity, Guitarix, Mixxx, Giada, SonoBus, JackTrip, Jamulus | their own name, such as `lmms` |
| Sonic Pi, SuperCollider, Pure Data | `sonic-pi`, `scide`, `scsynth`, `supernova`, `pd` |

```bash
nixdaw-dawmode status    # is it on, why, and what was changed
nixdaw-dawmode on        # on until you say otherwise
nixdaw-dawmode off       # off even while a DAW runs
nixdaw-dawmode auto      # back to automatic (also after a restart)
```

In `profile.json`:

```json
"tuning": { "dawMode": true, "tickless": false, "extraDaws": ["my-synth"] }
```

`extraDaws` adds program names. With `"dawMode": false` DAWs are not looked for: with `maximum` everything stays on, with `automatic` only the clock speed stays at `performance`.

## Using more than one core

Each DAW divides its own work between cores. The system cannot do that for it. DAW mode makes sure the cores are awake and fast, which also matters because a chain of plugins on one track runs on one core ([Ableton](https://help.ableton.com/hc/en-us/articles/209067649)). Check these once:

| DAW | Setting |
|---|---|
| FL Studio | Options > Audio settings: **Multithreaded generator processing**, **Multithreaded mixer processing**, **Smart disable** ([manual](https://www.image-line.com/support/FLHelp/html/app_wiz2.htm)) |
| Ableton Live | Live uses several cores by itself, one thread per signal chain, so split heavy work over several tracks ([Ableton](https://help.ableton.com/hc/en-us/articles/209067649)) |
| Cubase, Nuendo | Studio > Studio Setup > Audio System: **Activate Multi Processing**, **ASIO-Guard** ([Steinberg](https://helpcenter.steinberg.de/hc/en-us/articles/206103564)). In Cubase 16 the guard level is under Edit > Settings > Audio > Advanced |
| REAPER | Options > Preferences > Audio > Buffering: auto-detect the number of threads, **Anticipative FX processing** on ([wiki](https://www.cockos.com/wiki/index.php/Preferences_Audio_Buffering)) |

Spread the work over tracks and buses. One very heavy serial chain cannot be split.

## Getting the DAWs to run

| DAW | How | Limits |
|---|---|---|
| REAPER | Linux version: add `"reaper"` to `audio.daws`, set `"unfree": true`. The image links it to PipeWire | best supported choice |
| FL Studio | install the Windows version with `nixdaw-wine` | not supported by Image-Line |
| Ableton Live 12 | choose the [Wine for Ableton Live](05-windows-and-sdk.md#wine-for-ableton-live-or-cubase) in the builder | community project, not supported by Ableton |
| Cubase 14 to 16 | choose the [Wine for Cubase](05-windows-and-sdk.md#wine-for-ableton-live-or-cubase) in the builder | not supported by Steinberg; Nuendo untested |

None of these four was installed or run while preparing this. For REAPER, the image's package setting was only checked to evaluate.

## ASIO for Windows DAWs

The image includes [WineASIO](https://github.com/wineasio/wineasio), registered in `~/.wine` the first time `nixdaw-wine` runs. In the DAW's audio settings choose **WineASIO**. It is 64-bit only.

The buffer size is PipeWire's. To change it while running:

```bash
pw-metadata -n settings 0 clock.force-quantum 256    # 0 returns to automatic
```

Start low (128), and go up if you hear crackles. For another Wine folder, register once:

```bash
WINEPREFIX=~/other-prefix nixdaw-wine --version
```

## Measure your own computer

Open **Latency Checker** in the menu. It asks for `sudo`, measures for about a minute, and opens a report in the browser. Start your heaviest project first; an idle computer looks better than it is. Reports are kept in `~/latency-reports/`.

The same from a terminal:

```bash
sudo nixdaw-latency-check --seconds 60
sudo nixdaw-latency-check --seconds 30 --html report.html
```

### The icon next to the clock

The image puts a Latency Checker icon in the system tray. Click it to run a check. Right-click it for:

| Entry | What it shows or does |
|---|---|
| Softirqs ... per second | the DPC-like and hardware interrupt rates, measured when the menu opens |
| Last check | the result, the buffer length and the time of the newest report |
| Most DPCs | the thread and the driver at the top of that report |
| Check latency now | opens a terminal and runs a new check |
| Open last report | opens the newest report in the browser |
| Quit | removes the icon until the next login |

The icon measures nothing while its menu is closed, so it does not add to the delays it is there to find. It does not count DPCs per thread itself, because that needs `sudo`.

To build an image without it, clear the **Latency Checker** tick box under "Tools in the system tray" in the builder, or set `"tray": { "latencyChecker": false }` in `profile.json`. The menu entry stays.

### What the report shows

It follows the path of one buffer: hardware interrupt, ISR, DPC, then the program and the audio buffer.

| Part | What is measured |
|---|---|
| Hardware interrupt | interrupts per second, from `/proc/interrupts` |
| ISR | each interrupt handler: how often and how long |
| DPC | softirqs: the count, the longest, and their type |
| Threads by DPC count | for each process and thread, the DPCs that ran in it |
| What queued the DPCs | the driver or thread that asked for each one |
| App thread | how late a realtime thread wakes on each core |
| Audio buffer | buffer length in ms, dropouts during the test, open sound card streams |

**Linux has no DPCs.** A DPC is a Windows term for work that an interrupt handler puts off. Linux calls its version a softirq, and that is what is counted here.

**A thread is where a DPC ran, not always why.** A DPC often runs inside whichever thread the interrupt happened to stop, and most run on idle cores. For the cause, read "What queued the DPCs". Because this image uses `threadirqs`, many drivers appear there as their own thread, for example `irq/24-xhci_hcd`.

The buffer length is calculated, not a measured round trip. A round trip also includes the converters in your interface and needs a loopback cable to measure.

### If it is too slow

The report suggests what to try for what it found. In general, in this order: a larger buffer; mains power; another USB port without a hub; Wi-Fi and Bluetooth off; processor power saving off in the firmware settings; `"kernel": "realtime"`.

## Working on it

| File | Holds |
|---|---|
| `modules/performance.nix` | boot and memory settings, the DAW mode service |
| `pkgs/nixdaw-tuning/dawmode.py` | which programs count as a DAW, what DAW mode changes and puts back |
| `pkgs/nixdaw-tuning/latency_check.py` | the measuring tool: collects and prints |
| `pkgs/nixdaw-tuning/dpc.py` | DPC tracing, and which thread and driver each one belongs to |
| `pkgs/nixdaw-tuning/audio_latency.py` | buffer length, dropouts, suggestions |
| `pkgs/nixdaw-tuning/report_html.py` | the report page |
| `pkgs/nixdaw-tuning/latency_report.sh` | what the menu entry runs |
| `pkgs/nixdaw-tuning/tests/` | unit tests; no root and no audio hardware needed |
| `modules/tray.nix` | whether the tray icon is in the image, and its autostart |
| `pkgs/latency-tray/` | the tray icon (C++ and Qt) and its tests |
| `modules/windows.nix` | WineASIO and its registration |
| `tests/asio-probe/` | small Windows ASIO program the boot test runs as a stand-in DAW |

Run the unit tests (they also run whenever the image is built, and a failure stops the build):

```bash
cd pkgs/nixdaw-tuning && python3 -m unittest discover -s tests
```

**Add a DAW for everyone:** add a line to `DAWS` in `dawmode.py`. The pattern must match the whole file name. Add a test beside the others first, so you see it fail. For your own image only, use `tuning.extraDaws`.

**Add a DAW mode setting:** make the change in `Tuner.apply`, undo it in `Tuner.restore`, and test both against the fake file tree in `tests/test_dawmode.py`. `apply` runs every 2 seconds, so it must be safe to repeat. The service has only the right to change priorities (`CAP_SYS_NICE`) and can write `/proc` and `/sys`; a setting that needs more will fail without an error message, so check it on a running image.

**Try a boot setting:** press `e` in the boot menu, add or remove a word on the kernel line, boot, and compare the output of `sudo nixdaw-latency-check --seconds 60` with the same project playing. Nothing is saved. To keep the setting, add it to `boot.kernelParams` in `performance.nix`.

**After any change:** `git add` new files, then `scripts/test-iso.sh`.

## What was checked, and what was not

Checked in the booted test ISO, in an emulator without hardware virtualisation:

- The boot and memory settings are in force.
- DAW mode switches on for a program called `reaper` and for a Windows test program called `FL64.exe` run through Wine. Sound interrupt threads go from priority 50 to 90 and back, and the wake-up limit is set and released.
- `nixdaw-dawmode on`, `off` and `auto` work for the desktop user.
- WineASIO opens, its audio thread is realtime (priority 83), and about 4200 of 4200 expected buffers arrived in 90 seconds, at the 1024-frame buffer a virtual machine forces. It also works in a second Wine folder and when Wine is started without `nixdaw-wine`.
- The latency check runs and times wake-ups.
- The Latency Checker counts DPCs with none lost, names the busiest thread, gets PipeWire's figures under `sudo`, and leaves no tracing buffer behind. Its menu entry makes a report.
- The tray icon starts with the desktop. Its menu shows the rates and the last result, and **Check latency now** makes a new report. Right-click and **Open last report** were also tried by hand.
- The unit tests for DAW mode, the latency check and the tray icon pass.

Not checked:

- **Real latency.** There was no audio hardware, and the emulator's wake-up times (several milliseconds) say nothing about a PC.
- **Processor speed control.** The emulator has none, so the governor and energy preference are covered only by unit tests.
- **The DAWs themselves.** REAPER, FL Studio, Ableton Live and Cubase were not run; stand-ins were. The REAPER package setting was only evaluated, not built.
- **USB audio interfaces**, FireWire, and laptops on battery.
- The `realtime` kernel was not rebuilt with these settings.
