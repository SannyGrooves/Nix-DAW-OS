# DAW-OS

**A Linux system for music production that you put together yourself.** Choose your settings, plug-ins and look on a web page, and get a bootable ISO made to match.

[![Check](https://github.com/SannyGrooves/Nix-DAW-OS/actions/workflows/check.yml/badge.svg)](https://github.com/SannyGrooves/Nix-DAW-OS/actions/workflows/check.yml)

![The DAW-OS desktop with the glass icons and the synthesizer Surge XT](site/img/desktop.jpg)

*The wallpaper and logo in this picture were added in the builder. Both are in this repository.*

DAW-OS is built on NixOS 26.11. The audio settings are tuned for low latency from the first start, Windows programs run through Wine, and the desktop will feel familiar if you come from Windows 11.

> [!IMPORTANT]
> **DAW-OS is an early version.** It is tested in virtual machines only, so not yet on a real PC, with an audio interface or with a commercial DAW. Do not put it on a computer you depend on. [What was tested](#what-was-tested)

**Contents:** [What you get](#what-you-get) · [Get started](#get-started) · [Icons and theme](#icons-and-theme) · [Windows plug-ins](#windows-plug-ins-many-at-once) · [Latency Checker](#latency-checker) · [Install on a disk](#install-on-a-disk) · [How it fits together](#how-it-fits-together) · [What was tested](#what-was-tested) · [Guides](#guides)

## What you get

| | |
| --- | --- |
| **Low-latency audio** | PipeWire for ALSA, PulseAudio and JACK programs, or the JACK 2 server. The standard buffer is 128 frames at 48 kHz |
| **Full speed by default** | Processor at full speed, light sleep only (C1), no USB suspend, sound interrupts first. An automatic mode saves power on laptops |
| **DAW mode** | Notices when REAPER, FL Studio, Ableton Live, Cubase, Nuendo or Ardour starts, and tunes the computer for it |
| **Music software** | Ardour, Surge XT, LSP, Calf, x42 and Dragonfly Reverb, FFmpeg with the usual codecs, and any other package from NixOS |
| **Windows programs** | Wine 11 with an ASIO driver, and yabridge for Windows VST2, VST3 and CLAP plug-ins in Linux programs |
| **Your own look** | A theme editor with 28 colour schemes, the DAW-OS glass and dark icons, or your own icons from a .zip |
| **Older hardware** | Extra firmware, processor updates, and a start through UEFI or the older BIOS |
| **Safe updates** | On an installed UEFI computer, a new version that fails to start three times is replaced by the one before it |

Commercial DAWs are not included. You install your own copy, with your own licence.

## Get started

You need a 64-bit Intel or AMD PC, at least 30 GB of free disk space and 8 GB of memory. The first build downloads about 4 GB.

### 1. Install the ISO DAW Builder

**Windows 11**

1. [Download this repository as a zip](https://github.com/SannyGrooves/Nix-DAW-OS/archive/refs/heads/main.zip) and extract all of it.
2. Open `nixdaw\installer\windows` and double-click **Install.cmd**. It sets up Linux inside Windows (WSL) and Nix, and asks before each step.
3. Start **ISO DAW Builder** from the Start menu.

Windows may warn about an unknown publisher, because the installer is not signed. [More about installing, updating and removing](nixdaw/installer/README.md)

**Linux**

```bash
git clone https://github.com/SannyGrooves/Nix-DAW-OS
Nix-DAW-OS/nixdaw/installer/linux/install.sh
~/.local/bin/iso-daw-builder --open
```

### 2. Make your ISO

![The ISO DAW Builder in the browser](site/img/studio.jpg)

Go through the pages on the left, then choose **Export bootable ISO**. The builder shows its progress, starts the finished image once in a virtual machine, and copies it to your folder with a checksum. An image that fails the test is not exported unless you say so.

Under **Maintain** you can try newer packages before you keep them, and go back to earlier settings. The builder runs on your own computer and publishes nothing.

You can also give the system your own name, logo and pictures:

| Standard | The same project as "Night Shift" |
| --- | --- |
| ![The DAW-OS boot menu](site/img/boot-menu.jpg) | ![The Night Shift boot menu](site/img/custom-boot.jpg) |

### 3. Start it from a USB stick

1. If the PC uses BitLocker, save its recovery key first.
2. Write the ISO with balenaEtcher, or with Rufus in *DD Image* mode. **This erases the stick.**
3. Turn Secure Boot off in the PC's firmware settings, then start from the stick.

DAW-OS now runs from the stick and leaves your disks alone. What you change is gone after a restart, until you [install it](#install-on-a-disk).

## Icons and theme

Open **Icons and theme** in the builder to change how the desktop looks. The preview follows every change.

![The page Icons and theme, with the glass icons](site/img/builder-theme.jpg)

- **Icons:** choose the DAW-OS glass icons (standard) or the dark ones. Both are always on the system, so you can switch later in System Settings.
- **Your own icons:** import a `.zip`. A complete icon pack for Linux works, and so do loose `.svg` and `.png` pictures: `folder.svg` replaces the folder icon, and the rest stays DAW-OS.
- **Colours:** pick one of 28 schemes, set all 16 colours yourself, take them from a picture, or open a base16 file. The page warns when text is hard to read.
- **The rest:** fonts, mouse pointer, terminal, and the place, height and transparency of the taskbar.

![The glass icons on the left and the dark icons on the right](site/img/icons.jpg)

![DAW-OS with the scheme Catppuccin Mocha and a floating taskbar](site/img/theme.jpg)

Your colours are put into the desktop with [nixos-theme-sdk](https://github.com/SannyGrooves/nixos-theme-sdk). [Every setting is in guide 06](nixdaw/docs/06-desktop.md#icons-and-theme).

## Windows plug-ins, many at once

In the builder, open **Windows programs** and add the installers of your plug-ins and music programs: choose many `.exe` and `.msi` files, choose a folder, or drag them in.

![Choosing plug-in installers in the builder](site/img/builder-plugins.jpg)

**Installed by themselves:** tick **Install by itself**, for one or for all, and DAW-OS runs those installers without questions the first time you sign in. The builder recognises the usual kinds of installer, and you can type the silent switches for others. It can also add Windows parts that some programs need, such as Visual C++. [How it works](nixdaw/docs/05-windows-and-sdk.md#installing-by-itself-at-the-first-start)

**Or start them yourself:** open **Install Windows plug-ins** from the Start menu. Tick the ones you want, or all of them, and they install one after another. You can add files from a USB stick here too.

![Install Windows plug-ins on DAW-OS](site/img/install-plugins.jpg)

- Installing without questions accepts each installer's licence terms for you.
- Installers stay on your computer and out of git. They are in the ISO, so check their licences before you share it.
- 32-bit plug-ins, installers that need other files next to them, and some copy protection do not work. [More in guide 05](nixdaw/docs/05-windows-and-sdk.md#windows-plug-ins-in-bulk)

## Latency Checker

Measures for about a minute and shows how long your audio buffer is, whether sound dropped out, and which driver or program held it up. It counts DPCs (called softirqs on Linux) for each process and thread. An icon next to the clock shows the current rates. [Guide 08](nixdaw/docs/08-performance.md#measure-your-own-computer) explains each figure.

![A Latency Checker report](site/img/latency-report.jpg)

This report comes from an emulator, so its times say nothing about a real PC.

## Install on a disk

Choose **Install DAW-OS** in the Start menu, or run `sudo daw-os-install`. It needs an internet connection and **erases the whole disk you choose**. No disk is chosen for you, and you have to type the name of the disk before anything changes.

It does not encrypt the disk and cannot install beside Windows on the same disk.

## How it fits together

```mermaid
flowchart TB
  programs["<b>Programs</b><br/>Ardour, Surge XT, LSP, Calf<br/>Windows programs you add"]
  windows["<b>Windows support</b><br/>Wine 11, WineASIO, yabridge"]
  desktop["<b>Desktop</b><br/>KDE Plasma 6, centred taskbar, your branding"]
  services["<b>System services</b><br/>PipeWire for ALSA, PulseAudio and JACK<br/>DAW mode"]
  kernel["<b>Linux 6.18, the standard NixOS build</b><br/>preempt=full, threadirqs, rcu_nocbs=all<br/>ntsync and a small example module"]
  hardware["<b>PC and audio interface</b>"]

  programs -- "Windows programs" --> windows
  programs -- "Linux programs" --> services
  windows --> services
  desktop --> services
  services --> kernel
  kernel --> hardware
```

The kernel is the ready-made one from NixOS, with low-latency settings at start-up. A realtime kernel can be chosen in the builder and is then compiled on your computer. [ARCHITECTURE.md](ARCHITECTURE.md) has more diagrams.

| Folder | What is in it |
| --- | --- |
| [`nixdaw/`](nixdaw/) | The system, the builder and the installers. Start here to change the code |
| [`nixdaw/docs/`](nixdaw/docs/) | The guides below |
| [`docs/`](docs/README.md) | The design of a larger system with a Windows NT layer in the kernel. **That part is not built** |
| [`site/`](site/) | The web page about DAW-OS. `daw-os-marketing.html` is the same page in one file |
| [`DAW OS icons/`](DAW%20OS%20icons/) | The two icon packs as `.zip`, for other Linux systems too |
| [`backgrounds/`](backgrounds/), [`logo/`](logo/) | Wallpapers and logos to use in the builder, under **Name and look** |

To build without the web page, with Nix installed:

```bash
cd Nix-DAW-OS/nixdaw
scripts/build-iso.sh        # the ISO and its checksum go to ./dist
```

## What was tested

Last updated on 23 December 2026.

| Test | Result |
| --- | --- |
| Full start test in a virtual machine [on GitHub](https://github.com/SannyGrooves/Nix-DAW-OS/actions/runs/51218413583): desktop, sound, Wine, ASIO, DAW mode, Latency Checker, shortcuts | 67 of 67 checks passed |
| An ISO with its own colours, font, taskbar and glass icons, in an emulator | 24 of 24 passed |
| Programs that install by themselves at the first sign-in, in a virtual machine [on GitHub](https://github.com/SannyGrooves/Nix-DAW-OS/actions/runs/51218413583): two test installers, Visual C++ 2010, 2013 and 2015-2022, Microsoft fonts, the Direct3D compiler and DXVK | 35 of 35 passed, and nothing was installed twice |
| Export through the builder, with its quick start test | 23 of 23 passed |
| The ISO on a BIOS computer (emulated), quick test | 23 of 23 passed |
| Installed on a virtual disk, UEFI and BIOS: starts, signs in | Passed. The installer's copying step was run outside the live ISO |
| An update that cannot start (UEFI) | The old version was back after three attempts |
| Plug-in installers: Surge XT, ChowMatrix and two test installers | All installed. Not played in a music program |
| The builder's Windows installer | Its script passed on a Windows machine at GitHub, with a stand-in for WSL. A complete installation was not tried |
| Real PCs, audio interfaces, measured round-trip latency, commercial DAWs, the realtime kernel | **Not tested** |

### Known problems

- On BIOS computers a failed update does not go back by itself. Choose the older version in the start menu.
- Secure Boot has to be off.

**Can you test on a real PC?** The [hardware checklist](nixdaw/docs/hardware-checklist.md) says what to look at. Please [open an issue](https://github.com/SannyGrooves/Nix-DAW-OS/issues) with what you find.

## Guides

| Guide | What it is about |
| --- | --- |
| [01 Setup on Windows 11](nixdaw/docs/01-setup-windows11.md) | WSL and its memory use, Nix, USB stick, installing |
| [02 Architecture](nixdaw/docs/02-architecture.md) | How Impossible OS and its SDK map onto NixOS |
| [03 Kernel](nixdaw/docs/03-kernel.md) | Kernel settings, modules, patches, debugging |
| [04 ISO builder](nixdaw/docs/04-iso-builder.md) | How the ISO is made, and every setting in `profile.json` |
| [05 Windows programs](nixdaw/docs/05-windows-and-sdk.md) | Wine, plug-ins in bulk, Impossible SDK programs |
| [06 Desktop](nixdaw/docs/06-desktop.md) | Look, features and keys |
| [07 Audio](nixdaw/docs/07-audio.md) | Buffer sizes, Ardour, plug-ins, JACK |
| [08 Performance](nixdaw/docs/08-performance.md) | Low-latency settings, DAW mode, ASIO, the Latency Checker |

What changed is in the [change list](CHANGELOG.md), and what comes next is in [development-prompt.md](development-prompt.md).

## Licence and trademarks

This repository has no licence yet, so no permission to reuse the code has been given. The software inside an ISO keeps its own licences.

DAW-OS is not affiliated with or endorsed by Microsoft, Image-Line, Ableton, Steinberg, Cockos or the NixOS Foundation. Product names belong to their owners. The theme SDK is a copy of [Stylix](https://github.com/nix-community/stylix), and most colour schemes come from [tinted-theming](https://github.com/tinted-theming/schemes). Both have the MIT licence. No commercial DAW and no Microsoft artwork or fonts are included.
