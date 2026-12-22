# DAW-OS

A NixOS system for music production that you build yourself: low-latency audio, a desktop with a centred taskbar, Wine for Windows programs, a tool that changes it and exports a bootable ISO, and an installer that puts it on a disk.

![The DAW-OS desktop with its Start menu open](site/img/desktop.jpg)

> **Early project.** The image builds and boots in an emulator. It has not been tried on a real PC, with real audio hardware or with a commercial DAW.

This repository holds two things:

| Folder | What it is |
| --- | --- |
| [`nixdaw/`](nixdaw/) | **A working first version.** Source code you can build into an ISO today |
| [`docs/`](docs/), [`features.md`](features.md) | **The design** of the larger system, including a Windows NT layer in the kernel that the working version does not have |

## Quick start

You need Nix with flakes, on Linux or in Ubuntu on Windows 11 through WSL ([setup guide](nixdaw/docs/01-setup-windows11.md)). The first build downloads several gigabytes.

```bash
git clone https://github.com/SannyGrooves/Nix-DAW-OS
cd Nix-DAW-OS/nixdaw
scripts/studio.sh        # open the address it prints, change the system, export
scripts/build-iso.sh     # or build straight away into ./dist
```

Write the ISO to a USB stick with Rufus (*DD Image* mode) or balenaEtcher, turn Secure Boot off and boot from it. Read the setup guide first if the PC uses BitLocker.

## Latency Checker

**Latency Checker** in the menu measures for about a minute and opens a report: how long the audio buffer is, dropouts, DPC counts (Linux softirqs) for each process and thread, the thread with the most, and what queued them. An icon in the system tray shows the current rates and starts a new check. [Guide 08](nixdaw/docs/08-performance.md#measure-your-own-computer) explains each figure.

![A Latency Checker report: the path from hardware interrupt to audio buffer, and the thread with the most DPCs](site/img/latency-report.jpg)

![The Latency Checker's menu in the system tray](site/img/tray-menu.jpg)

Both pictures come from the image running in an emulator, so the times and dropouts in them say nothing about a real PC.

## ISO DAW Builder

![The ISO DAW Builder](site/img/studio.jpg)

A local web page that edits everything in `profile.json`: name and pictures, kernel and power, sound server and buffer, desktop, language, Windows programs and any of about 137,000 Linux packages. It installs on Windows 11 with a double click ([how](nixdaw/installer/README.md)).

**Export bootable ISO** builds the image with a progress bar, starts the finished file in an emulator, copies it to your folder, and writes a checksum and a record beside it. An image that fails its test is not exported unless you say so. Under **Maintain** you can try newer packages, keep or discard them, and go back to earlier settings. The tool listens on `127.0.0.1` only, needs the token in the address it prints, and publishes nothing.

| Default brand | The same project exported as "Night Shift" |
| --- | --- |
| ![DAW-OS boot menu](site/img/boot-menu.jpg) | ![Night Shift boot menu](site/img/custom-boot.jpg) |

## Architecture

```mermaid
flowchart TB
  programs["<b>Programs</b><br/>Ardour, Carla, qpwgraph, LSP, Calf, Surge XT<br/>Windows programs you add"]
  windows["<b>Windows support</b><br/>Wine 11, WineASIO, yabridge<br/>.exe files start through binfmt_misc"]
  desktop["<b>Desktop</b><br/>KDE Plasma 6, centred taskbar, your branding"]
  services["<b>System services</b><br/>PipeWire for ALSA, PulseAudio and JACK<br/>DAW mode, which tunes the machine while a DAW runs"]
  kernel["<b>Linux 6.18, the stock NixOS build</b><br/>preempt=full, threadirqs, rcu_nocbs=all<br/>ntsync and a small example module"]
  hardware["<b>PC and audio interface</b>"]

  programs -- "Windows programs" --> windows
  programs -- "Linux programs" --> services
  windows --> services
  desktop --> services
  services --> kernel
  kernel --> hardware
```

More diagrams (build pipeline, boot, audio path, folder layout) are in [ARCHITECTURE.md](ARCHITECTURE.md).

## What was checked in the working version

Built and run on Linux, in an emulator without hardware virtualisation.

| Check | Result |
| --- | --- |
| Full start test of the image: desktop, sound, Wine, low-latency settings, DAW mode, ASIO test program, shortcuts, Latency Checker, services | On GitHub's machines (KVM), 22 December 2026: 64 passed, 1 failed because the test looked too early; the test is repaired. In a slow emulator the desktop went black twice: see known problem 5 in [development-prompt.md](development-prompt.md) |
| Export through the ISO DAW Builder, with its quick start test | 23 of 23 passed, checksum matched |
| The ISO on a computer that starts through BIOS | 23 of 23 passed |
| `daw-os-install`: refuses a wrong answer and the disc it runs from; installs; the disk starts through UEFI and BIOS; the new user signs in | passed. The copying itself was run on a virtual disk outside the live ISO, because the emulator was too slow |
| An update that cannot start | the PC restarted by itself and was back on the old version after three attempts (UEFI) |
| Plug-in installers in bulk: Surge XT, ChowMatrix and two small test installers, with the same Wine and yabridge as on the image | all four installed without questions; yabridge set up Surge XT and ChowMatrix. Not played in a music program |
| Windows installer | its logic passed in PowerShell 7 with a stand-in for WSL; **not run on Windows** |
| Unit tests: builder, both installers, DAW mode, Latency Checker, software list | pass |
| A real PC, audio hardware and latency, commercial DAWs, Windows 11 or WSL, the realtime kernel | **not tested** |

A marketing page is in [`site/`](site/index.html). Open `site/index.html` in a browser.

## Design documents

DAW-OS is a NixOS system with three additions: a Windows NT layer beside the Linux kernel, the ability to run Impossible SDK (Windows x64) programs, and a desktop that looks and behaves like Windows 11. It is made for music production, so low-latency audio is part of the base system.

These documents describe how to build it. They were written on 22 December 2026 from the sources listed below.

### Read in this order

| Document | What it answers |
| --- | --- |
| [docs/01-architecture.md](docs/01-architecture.md) | Where does each part of Impossible OS and Impossible SDK go on Linux? |
| [docs/02-kernel.md](docs/02-kernel.md) | How is the kernel configured, extended, built and updated? |
| [docs/03-nt-layer.md](docs/03-nt-layer.md) | What does `impossible.ko` contain, and what is its interface? |
| [docs/04-sdk-programs.md](docs/04-sdk-programs.md) | How do SDK and Windows programs run? |
| [docs/05-desktop.md](docs/05-desktop.md) | How does the desktop get Windows 11 features and looks? |
| [docs/06-iso-builder.md](docs/06-iso-builder.md) | How is the bootable ISO built, tested and written to USB? |
| [docs/07-roadmap.md](docs/07-roadmap.md) | In what order is it built, and when is a step done? |
| [features.md](features.md) | What must the graphical ISO builder tool do? |
| [development-prompt.md](development-prompt.md) | How does an AI coding agent build the ISO builder app from the working version? |
| [development-prompt-daw-os.md](development-prompt-daw-os.md) | What does an AI coding agent build for the whole design, phase by phase? Includes the audio, performance and legacy hardware requirements |
| [reference/](reference/README.md) | How are Impossible OS and its SDK built, and how is the OS built on Windows with WSL? |

### The four decisions behind the design

1. **Linux stays the kernel. Impossible OS is added to it, not ported over it.** Linux already has a multi-core scheduler, TCP, USB, GPU drivers and writable NTFS, which Impossible OS lacks or has in part. Only what Linux has no equivalent for becomes new code.
2. **New kernel code is one loadable module, `impossible.ko`.** The kernel itself stays the cached NixOS build, so a change to the NT layer compiles in seconds instead of an hour.
3. **Windows programs run through Wine first.** Wine already exports the functions the SDK asks for, and Linux already has Wine's kernel part (`ntsync`). `impossible.ko` takes over a service only when it does something Wine cannot.
4. **No code is copied from the Impossible OS kernel into the Linux kernel.** Impossible OS is GPL-3.0-only and Linux is GPL-2.0-only. See [licences](docs/01-architecture.md#licences).

### What was tested for these documents

The code in the documents is complete, and each block starts with the path of the file it belongs to. It was run on a Linux machine without hardware virtualisation:

| Check | Result |
| --- | --- |
| `impossible.ko` compiles against Linux 6.18.70 and 7.3.9 | passed |
| A virtual machine loads `ntsync` and `impossible`, and the self-test passes | passed |
| A small ISO (no desktop, no extra packages) builds and boots through UEFI to a shell | passed, 1.13 GB |
| The full ISO with the Plasma desktop | evaluates; not built or booted |
| Kernel configurations `realtime` and `debug` | configuration generates; kernels not compiled |
| SDK samples built with the SDK's toolchain, run with Wine 11.0 | `hello-console` and `selftest` pass; `hello-window` opens and paints |
| Starting an `.exe` by name through `binfmt_misc` | evaluates; not run |
| Writing to USB, Secure Boot, and any real hardware | not tested |

### Sources

| Source | Version read |
| --- | --- |
| Impossible OS System Architecture.pdf | commit `a910e4378` of impossible-os |
| Impossible SDK System Architecture.pdf | commit `3ab4f3cf` of ImpossibleSDK |
| [SannyGrooves/impossible-os](https://github.com/SannyGrooves/impossible-os) | `a910e4378`, the PDF's commit |
| [SannyGrooves/ImpossibleSDK](https://github.com/SannyGrooves/ImpossibleSDK) | `f1ee894a`, newer than the PDF |
| [SannyGrooves/Nix-DAW](https://github.com/SannyGrooves/Nix-DAW) | `6aca0a67`; a copy of nixpkgs 27.05 (in development). No DAW-OS changes were found in it. The documents pin the older commit `23bf3288`, for [this reason](docs/02-kernel.md#updating-the-tree) |

## Trademarks

DAW-OS is not affiliated with or endorsed by Microsoft, Image-Line, Ableton, Steinberg, Cockos or the NixOS Foundation. Product names belong to their owners. No commercial DAW and no Microsoft artwork or fonts are included.
