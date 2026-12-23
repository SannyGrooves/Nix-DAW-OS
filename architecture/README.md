# DAW-OS system architecture

Also as a PDF: [DAW-OS System Architecture.pdf](DAW-OS%20System%20Architecture.pdf)

## At a glance

DAW-OS is a NixOS 26.11 system for music production: one flake in `nixdaw/` builds it, and one file, `profile.json`, configures it. This document describes commit [36b99ba](https://github.com/SannyGrooves/Nix-DAW-OS/commit/36b99ba) of 23 December 2026. The project calls itself early: it has been tested in virtual machines, not on a real PC.

| Part | What it is | Folder |
| --- | --- | --- |
| Operating system | NixOS modules for kernel, audio, tuning, Windows programs, desktop and theme | `nixdaw/modules` |
| System builds | Live ISO, test ISO and installed system | `nixdaw/hosts` |
| Own programs | Tuning and latency tools, installers, tray icon, icon themes, kernel module | `nixdaw/pkgs` |
| ISO DAW Builder | Local web app that writes `profile.json` and exports the ISO | `nixdaw/tools/studio` |
| Later design | A Windows NT layer in the kernel (`impossible.ko`), not built | `docs/` |

## System schematic tree

The running system has eight layers. The right-hand column names the file in `nixdaw/` that defines each one.

```text
DAW-OS (x86_64-linux, NixOS 26.11)
│
├─ 1 Hardware support                               modules/hardware.nix
│    ├─ redistributable firmware, Intel and AMD microcode
│    ├─ graphics with 32-bit libraries
│    ├─ Bluetooth (also Bluetooth MIDI)
│    └─ fwupd firmware updates
│
├─ 2 Boot                                           hosts/
│    ├─ live ISO: GRUB (UEFI) or isolinux (BIOS)
│    └─ installed: systemd-boot with boot counting (UEFI), GRUB (BIOS)
│
├─ 3 Kernel                                         modules/kernel.nix
│    ├─ default (NixOS kernel) | latest | realtime (compiled locally)
│    ├─ modules: ntsync, nixdaw (/proc/nixdaw, an example)
│    ├─ boot parameters                             modules/performance.nix
│    └─ sysctl: vm.swappiness, vm.compaction_proactiveness
│
├─ 4 System services
│    ├─ NetworkManager, host name, time, keyboard   modules/base.nix
│    ├─ nixdaw-dawmode.service (sandboxed root)     modules/performance.nix
│    ├─ rtkit, realtime limits for group audio      modules/audio.nix
│    ├─ persistent journal, watchdog, oomd          modules/impossible.nix
│    └─ installed only: Nix GC, scrub, smartd, zram hosts/installed.nix
│
├─ 5 Audio                                          modules/audio.nix
│    ├─ PipeWire for ALSA, PulseAudio and JACK, or a JACK 2 server
│    ├─ clock: 48000 Hz, 128 frames (limits 32 to 2048)
│    ├─ Carla, qpwgraph, a2jmidid, FFADO, FFmpeg
│    ├─ DAWs and plug-ins named in profile.json
│    └─ search paths for CLAP, LADSPA, LV2, VST, VST3
│
├─ 6 Windows programs                               modules/windows.nix
│    ├─ Wine 11, started through nixdaw-wine
│    ├─ WineASIO -> PipeWire JACK
│    ├─ yabridge with its own prefix ~/.wine-vst
│    ├─ binfmt_misc: programs starting "MZ" run in Wine
│    ├─ Install Windows plug-ins (window and nixdaw-plugins)
│    └─ first-start installs: winetricks parts, silent installers
│
├─ 7 Desktop                                        modules/desktop.nix
│    ├─ KDE Plasma 6, Plasma Login Manager
│    ├─ global theme org.nixdaw.win11 (taskbar layout)
│    ├─ file manager: rustyfiles or Dolphin         modules/files.nix
│    ├─ icons, colours, fonts, cursor, terminal     modules/theme.nix
│    └─ name, logo, wallpaper, boot pictures        modules/branding.nix
│
└─ 8 Own tools                                      pkgs/
     ├─ nixdaw-dawmode
     ├─ nixdaw-latency-check, nixdaw-latency-report
     ├─ nixdaw-latency-tray (icon next to the clock) modules/tray.nix
     ├─ daw-os-install (live ISO only)              hosts/iso.nix
     └─ impossible-vm (flake package, not installed)
```

## Repository tree

All code that gets built is in `nixdaw/`; most other folders hold design, research material or web pages.

```text
Nix-DAW-OS/
├─ nixdaw/                     the working system
│  ├─ flake.nix, flake.lock    3 systems, extra packages, kernel dev shell
│  ├─ profile.json             the user's settings
│  ├─ VERSION                  builder version (1.3.2)
│  ├─ lib/
│  │  ├─ profile.nix           defaults and checks for profile.json
│  │  ├─ looks.json            fonts and cursors that can be chosen
│  │  └─ outside-file.nix      files Nix knows by checksum only
│  ├─ modules/                 13 NixOS modules (see the system tree)
│  ├─ hosts/                   iso.nix, test.nix, installed.nix
│  ├─ pkgs/
│  │  ├─ nixdaw-tuning/        DAW mode, latency and DPC checker (Python)
│  │  ├─ latency-tray/         tray icon (C++, Qt 6)
│  │  ├─ rustyfiles/           the file manager, built from source; "Show in folder" bridge (Python)
│  │  ├─ plugin-installer/     window (C++, Qt 6) and nixdaw-plugins (Python)
│  │  ├─ daw-os-install/       disk installer (Python)
│  │  ├─ branding/             draws boot, splash, wallpaper and logo art
│  │  ├─ win11-look/           Plasma global theme and taskbar layout
│  │  ├─ icons/                daw-os.zip, daw-os-glass.zip
│  │  ├─ kmod-nixdaw/          example kernel module (C)
│  │  └─ selawik.nix, impossible-vm.nix
│  ├─ tools/studio/            ISO DAW Builder: Python server, one HTML page
│  ├─ installer/               installs the builder: linux/, windows/ (WSL)
│  ├─ scripts/                 build, test, release, packaging
│  ├─ tests/                   boot test, install test, ASIO probe
│  ├─ branding/, payload/      your pictures and Windows programs
│  ├─ patches/                 impossiblesdk-wine.patch (for the SDK)
│  └─ docs/                    guides 01 to 08, hardware checklist
├─ docs/                       design of a larger system (NT layer), not built
├─ reference/                  Impossible OS and SDK PDFs, WSL guides
├─ site/                       web page about DAW-OS
├─ DAW OS icons/, logo/, backgrounds/   artwork
├─ todo/, report.md            work log and open items
├─ development-prompt*.md      briefs for an AI coding agent
├─ README.md, ARCHITECTURE.md, CHANGELOG.md, features.md
└─ .github/workflows/check.yml tests and system evaluation on GitHub
```

## Build pipeline

One settings file feeds the flake, and an export is boot tested before the ISO is copied out.

```text
INPUTS
flake.lock           nixpkgs 26.11, theme SDK, base16.nix, fromYaml
profile.json         checked and completed by lib/profile.nix
branding/, payload/  your pictures and Windows programs (tracked by git)
plug-in installers   not in git: added to the Nix store by checksum

EVALUATION (flake.nix)
nixosSystem( ./modules + one host )
├─ iso        hosts/iso.nix
├─ iso-test   hosts/iso.nix + hosts/test.nix   (never publish)
└─ installed  hosts/installed.nix

EXPORT (tools/studio/pipeline.py export)
 1 preflight       Nix present, enough disk space, folder writable
 2 save            git add, so the flake can see new files
 3 check           evaluate the configuration
 4 store plug-ins  nix-store --add-fixed sha256
 5 build           packages from the binary cache; squashfs zstd
                   (level 19 = release, level 3 = fast); ISO image
 6 boot test       tests/smoke.py in QEMU: full | quick | none
                   a failure stops the export unless overridden
 7 publish         copy to .part, fsync, re-read the SHA-256, rename
 8 record          <iso>.sha256, <iso>.json, entry in .studio/history

Without the builder:  scripts/build-iso.sh   (no boot test)
```

The record holds the checksum, the nixpkgs revision, the project commit, the full profile and the test result. The build history also keeps `profile.json` and `flake.lock`, so an earlier state can be restored.

## Boot and install chain

The live ISO carries its own source, so the installer builds the installed system from exactly what is on the stick.

```text
LIVE ISO                                                    hosts/iso.nix
firmware
├─ UEFI -> GRUB menu (brand theme)
└─ BIOS -> isolinux menu (brand picture)
     └─ kernel + initrd -> splash with your logo
          └─ systemd (includes nixdaw-dawmode.service)
               └─ Plasma Login Manager signs in user "nixos"
                    └─ Plasma desktop
                         ├─ tray: Latency Checker icon
                         └─ first-start Windows installs, if chosen

INSTALL                                            pkgs/daw-os-install/
sudo daw-os-install
├─ ask: disk, user, host name, password, time zone, keyboard
├─ confirm: type the disk's name (at least 32 GiB, not in use)
├─ 1 partition (GPT): UEFI 1 GiB "BOOT" | BIOS 1 MiB for GRUB; rest Btrfs
├─ 2 copy the flake to /etc/nixos, write profile.json,
│     hosts/hardware-configuration.nix and hosts/local.nix, git commit
├─ 3 copy the nixpkgs source, run nixos-install --flake ...#installed
├─ 4 set the password (yescrypt) in /etc/shadow
└─ 5 check that the boot loader was written

INSTALLED SYSTEM                                      hosts/installed.nix
UEFI: systemd-boot, 10 versions, 3 boot attempts for a new one
└─ start ends in emergency mode -> forced restart after 20 s
     └─ after 3 failures the earlier version starts
BIOS: GRUB, 10 versions, no automatic return
```

The installer needs an internet connection, does not encrypt and uses a whole disk.

## Kernel and low-latency tuning

DAW-OS tunes a stock NixOS kernel at boot and at run time; only the `realtime` choice compiles a kernel.

```text
profile.kernel
├─ default   NixOS kernel (6.18 LTS)
├─ latest    newest NixOS kernel (7.3), ZFS off
└─ realtime  default kernel rebuilt with PREEMPT_RT, ZFS off
out-of-tree: nixdaw.ko -> /proc/nixdaw (example; nix develop .#kernel)
in-tree:     ntsync -> /dev/ntsync (used by Wine 11)
```

| Setting | Applies when |
| --- | --- |
| `threadirqs`, `rcu_nocbs=all` | always |
| `preempt=full` | every kernel except `realtime` |
| `intel_idle.max_cstate=1`, `processor.max_cstate=1` | `tuning.power` = `maximum` (default) |
| `usbcore.autosuspend=-1`, `pcie_aspm.policy=performance` | `maximum` |
| `workqueue.power_efficient=0`, `nmi_watchdog=0`, `skew_tick=1` | `maximum` |
| Sound chip power saving off (modprobe) | `maximum` |
| `performance` CPU governor at boot | `maximum`, or DAW mode switched off |
| power-profiles-daemon disabled | `maximum` |
| `nohz_full=all` | `tuning.tickless` (default off) |
| `idle=poll` | `tuning.idlePolling` (default off) |
| `vm.swappiness=10`, `vm.compaction_proactiveness=0` | always |
| `drm.panic_screen=qr_code`, `panic=30` | always |
| `rtprio` 95, `memlock` unlimited, `nice` -19 | members of group `audio` |

Realtime priorities form a ladder, so that hardware is served before the sound server and the sound server before the program.

```text
FIFO 95  ceiling for group audio; cyclictest measures here
FIFO 90  sound, USB and FireWire interrupt threads (DAW mode)
FIFO 88  PipeWire
FIFO 83  WineASIO audio thread
```

Sources: `modules/kernel.nix`, `modules/performance.nix`, `modules/audio.nix`, `pkgs/nixdaw-tuning/dawmode.py`.

## Audio stack and DAW mode

PipeWire is the default sound server, and a plain JACK2 server can replace it.

```text
PROGRAMS
├─ Linux DAWs      profile.audio.daws (default: Ardour)
├─ Linux plug-ins  default: LSP, Calf, Surge XT, x42, Dragonfly; host: Carla
└─ Windows
     ├─ DAW under Wine  ->  WineASIO  ->  JACK interface
     └─ VST plug-in     ->  yabridge  ->  Linux DAW

SOUND SERVER (profile.audio.server)
├─ pipewire (default)
│    offers JACK, ALSA (64 and 32 bit) and PulseAudio interfaces
│    48000 Hz, 128 frames = 2.7 ms per buffer (allowed: 32 to 2048)
└─ jack2
     jackd -R -P80 -dalsa -dhw:0 -r48000 -p128 -n2
     owns the card; ordinary desktop programs have no sound

KERNEL
└─ ALSA drivers -> PCI, USB, FireWire cards   (FFADO for older FireWire)
```

DAW mode is a small root service that changes power and priority settings and can put them back.

```text
nixdaw-dawmode.service, checks every 2 s
active = mode "on"
         or mode "auto" and (tuning.power = maximum or a DAW is running)
├─ active
│   ├─ all cores: "performance" governor and energy preference
│   ├─ NMI watchdog off
│   ├─ /dev/cpu_dma_latency held at 10 µs (light sleep only)
│   └─ sound, USB, FireWire interrupt threads -> SCHED_FIFO 90
└─ not active: every saved value is restored

DAWs known by program name: REAPER, FL Studio, Ableton Live, Cubase,
Nuendo, Ardour, plus tuning.extraDaws
control: nixdaw-dawmode status | on | off | auto
```

With the default `maximum` power setting, DAW mode is active from start. DAW detection only changes anything when power is set to `automatic`.

Nothing in the code pins audio threads to chosen cores or isolates cores. How a DAW spreads its work across cores is left to the program and the kernel scheduler.

## Latency tools and tray

The checker compares the longest measured delay with the time one audio buffer lasts.

```text
MEASURE                                              pkgs/nixdaw-tuning/
"Latency Checker" menu entry -> nixdaw-latency-report (30 s)
└─ sudo nixdaw-latency-check --json        only this step runs as root
     ├─ /proc/interrupts, /proc/softirqs     rates per second
     ├─ dpc.py: private ftrace instance      irq_handler_*, softirq_*
     │    -> DPCs per thread, cause (driver or thread), longest DPC
     ├─ cyclictest, priority 95, all cores   wake-up times (runs after)
     ├─ pw-metadata, pw-top                  buffer size, rate, dropouts
     └─ /proc/asound hw_params               open sound card streams

JUDGE      worst = longer of wake-up time and DPC time
├─ too slow   any dropout, or worst >= one buffer period
├─ tight      worst >= half a period
└─ fine

REPORT     ~/latency-reports/<date>.json and .html, with advice

TRAY       pkgs/latency-tray (C++, Qt 6), if tray.latencyChecker
├─ softirq and interrupt rates now
├─ last verdict, thread and driver with the most DPCs
└─ Check latency now | Open last report | Quit
```

**“DPC” here means a Linux softirq.** DPC is the Windows word; the tool counts the closest Linux equivalent, so the figures are not comparable with Windows tools.

When PipeWire does not answer, as with `jack2`, the report assumes 128 frames at 48000 Hz and says so.

## Desktop, branding and Windows programs

The Windows 11 feel is a KDE Plasma theme plus Wine; no Windows code is in the system.

```text
DESKTOP                                              modules/desktop.nix
Plasma Login Manager -> KDE Plasma 6 (no Qt 5 integration)
├─ global theme org.nixdaw.win11                     pkgs/win11-look
│    taskbar position, size, floating, centred, pinned apps
│    Start button, tray, clock, show desktop, wallpaper
├─ Task Manager on Ctrl+Shift+Esc
├─ file manager (profile.fileManager)               modules/files.nix, pkgs/rustyfiles
│    rustyfiles: folders, Meta+E, org.freedesktop.FileManager1 | dolphin
└─ Plasma start timeout raised from 40 s to 300 s

LOOK                                                 modules/theme.nix
├─ colours: Breeze, or 16 of your own through nixos-theme-sdk
├─ icons: daw-os-glass (default) | daw-os | fluent | imported zip
└─ fonts (Inter, Cascadia Code by default), cursor, terminal opacity

BRANDING                                             modules/branding.nix
├─ name, version, os-release, About page
└─ boot menu pictures, splash logo, wallpaper
     drawn from your accent colour, or replaced by files in branding/

WINDOWS PROGRAMS (windows.enable)                    modules/windows.nix
├─ Wine 11 with NTSYNC, prefix ~/.wine; .exe files run directly
├─ WineASIO -> JACK interface; Selawik font
├─ yabridge (windows.vstBridge) with its own Wine, prefix ~/.wine-vst
├─ payload/*.exe -> Start menu entries (profile.apps)
└─ plug-in installers                                pkgs/plugin-installer
     nixdaw-plugins list | install | sync | first-start
     recognises MSI, Inno, NSIS, WiX Burn, Advanced, InstallShield
     first sign-in: runs the chosen ones unattended, fetches Windows
     parts (needs internet), logs to ~/.local/share/nixdaw/
```

Plug-in installers stay out of git. The builder adds them to the Nix store by SHA-256.

## ISO builder (DAW-OS Studio)

The builder is a local web app that edits `profile.json` and runs the build; it never edits `.nix` files.

```text
BROWSER   tools/studio/static/index.html (one file, nothing from outside)
Overview, Name and look, Icons and theme, Kernel and power, Audio,
Desktop, Windows programs, Linux programs, Maintain, Export
   │ HTTP on 127.0.0.1:8642, random token, Host and Origin checked
   ▼
SERVER    studio.py (Python standard library only)
├─ Project   profile.json; uploads into payload/ and branding/
│            rules.py repeats the rules of lib/profile.nix
├─ Job       one build or check at a time, progress lines, cancel
└─ API (main routes)
     GET   /api/state  /api/job  /api/packages?q=  /api/settings.zip
     PUT   /api/profile
     POST  /api/payload  /api/plugins  /api/icons  /api/import
     POST  /api/check  /api/preview  /api/export
     POST  /api/update  /api/update/keep|discard  /api/restore  /api/clean
   │ argument lists, never a shell string
   ▼
WORKERS
├─ pipeline.py  check, preview, export, update, keep, discard, clean
├─ packages.py  search in the package list of the pinned release
├─ history.py   earlier builds: profile.json + flake.lock
├─ share.py     settings zip (without plug-in installers)
└─ icons.py     checks and tidies imported icon zips

DELIVERY  scripts/package-builder.sh -> iso-daw-builder-<version>.zip
├─ installer/windows/  uses WSL and Nix, asks before installing them
└─ installer/linux/
```

A package update is tried on a copy first. It is built and tested, and you then keep or discard the new `flake.lock`.

## Tests and verification status

Everything verified so far ran in virtual machines or on GitHub’s machines; nothing has run on a real PC.

```text
TEST LAYERS
├─ unit tests        builder, tuning, installer, plug-in tool, tray
├─ evaluation        scripts/check-systems.sh, 10 configuration variants
├─ boot test         tests/smoke.py in QEMU: full or --quick, UEFI or BIOS
├─ install test      tests/install_test.py, empty virtual disk
├─ first-start test  scripts/test-first-start.sh
└─ release gate      scripts/release.sh: tests, boots, signature, software list
CI  .github/workflows/check.yml
    each push: unit, Windows installer script, evaluation
    weekly and manual: boot test, first-start installs
```

The [README results](https://github.com/SannyGrooves/Nix-DAW-OS/blob/36b99ba/README.md#what-was-tested), dated 23 December 2026, are the project’s own. No test or build was rerun for this document.

| Claim | Result reported |
| --- | --- |
| Full boot test on GitHub | 67 of 67 checks |
| ISO with custom colours, fonts and icons, emulated | 24 of 24 |
| First-start installs with Windows parts | 35 of 35 |
| Export through the builder; BIOS boot (both quick tests) | 23 of 23 each |
| Install to a virtual disk, UEFI and BIOS | passed, copy step run outside the live ISO |
| Failed update returns to the old version (UEFI) | passed after three attempts |
| Plug-in installers (Surge XT, ChowMatrix, two test ones) | installed, not played in a DAW |
| The builder’s Windows installer | script passed with a stand-in for WSL; no complete install |
| Real PCs, audio interfaces, measured round-trip latency | not tested |
| Commercial DAWs, `realtime` kernel | not tested; the kernel was never compiled |

The latest checks on `main` for commit 36b99ba had passed on GitHub when this was written.

## Extension points and research directions

New work has a fixed place in the tree, and the largest open questions need real hardware.

### Where to add things

```text
NEW SETTING
lib/profile.nix (default + rule)
  -> module that honours it
  -> tools/studio/rules.py (same rule)
  -> tools/studio/static/index.html (control)
  -> test -> nixdaw/docs/04-iso-builder.md

OTHER CHANGES
├─ system feature     new file in modules/, listed in modules/default.nix
├─ own program        pkgs/<name>/, called from a module or flake.nix
├─ DAW to detect      tuning.extraDaws, or DAWS in dawmode.py
├─ tray tool          modules/tray.nix, profile.tray, builder tick box
├─ kernel code        pkgs/kmod-nixdaw as example; nix develop .#kernel
└─ boot check         tests/smoke.py
```

The project’s own [development brief](https://github.com/SannyGrooves/Nix-DAW-OS/blob/36b99ba/development-prompt.md) asks for a failing test first and for plain argument lists instead of shell strings.

### Research directions

These are suggestions, drawn from gaps in the code and in the project’s test list.

| Question | Why it is open | First step |
| --- | --- | --- |
| What latency does a real PC reach? | only virtual machines so far | [hardware checklist](https://github.com/SannyGrooves/Nix-DAW-OS/blob/36b99ba/nixdaw/docs/hardware-checklist.md), 64 and 128 frames |
| Does the `realtime` kernel help? | evaluated, never compiled | build it and compare `cyclictest` under load |
| Do core pinning or IRQ affinity help? | neither exists in the code | measure first, then add one change at a time |
| What does `maximum` power mode cost and gain? | settings not measured | compare with `automatic`: latency, heat, power |
| Can the checker read `jack2` buffers? | it assumes 128 at 48000 | read ALSA `hw_params` |
| Which Windows DAWs and plug-ins work? | commercial ones untested; 32-bit plug-ins fail with yabridge | keep a tested list |
| Can the installer do more? | needs internet, no encryption, whole disk only | offline install first |
| BIOS rollback and Secure Boot | neither works today | decide whether both are needed |
| Is the NT layer in `docs/` worth building? | design only; the roadmap rates it at a month or more | name one program that needs it |

### Before others use it

- **The repository has no licence**, so others have no permission to reuse the code. There is also no release yet.
- `todo/` and two guides are partly out of date: `docs/02` still says the builder is not built, and `docs/06` still mentions the NixOS snowflake. Both are in `nixdaw/docs/`.
- The names differ: folder `nixdaw`, system DAW-OS, repository Nix-DAW-OS.
- The repository’s brief notes that NixOS 26.11 support ends on 30 June 2027; the builder warns about it.
