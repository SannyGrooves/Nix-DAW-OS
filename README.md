# DAW-OS

**A Linux system for music production that you put together yourself.** Choose your settings, plug-ins and look on a web page, and get a bootable ISO made to match.

[![Check](https://github.com/SannyGrooves/Nix-DAW-OS/actions/workflows/check.yml/badge.svg)](https://github.com/SannyGrooves/Nix-DAW-OS/actions/workflows/check.yml)

![The DAW-OS desktop with the glass icons and the synthesizer Surge XT](site/img/desktop.jpg)

*The wallpaper and logo in this picture were added in the builder. Both are in this repository.*

| MacOS WhiteSur | MacOS Tahoe |
| --- | --- |
| [![MacOS WhiteSur in light mode, with a file window and the dock](site/img/macos-whitesur.jpg)](#icons-and-theme) | [![MacOS Tahoe in dark mode, with a file window and the dock](site/img/macos-tahoe.jpg)](#icons-and-theme) |
| **Smooth, a second desktop** | **RustyFiles, the file manager** |
| [![Smooth on DAW-OS, with Start open above its floating bar](site/img/smooth.jpg)](#smooth-a-second-desktop) | [![RustyFiles in the colours of MacOS WhiteSur](site/img/rustyfiles-whitesur.jpg)](#file-manager) |

DAW-OS is built on NixOS 26.11. The audio settings are tuned for low latency from the first start, Windows programs run through Wine, and you choose the desktop: GNOME, if you like with a macOS look, KDE Plasma with a Windows 11 look, or XFCE for older computers. [Smooth](#smooth-a-second-desktop) can be added as a second desktop.

> [!IMPORTANT]
> **DAW-OS is an early version.** It is tested in virtual machines only, so not yet on a real PC, with an audio interface or with a commercial DAW. Do not put it on a computer you depend on. [What was tested](#what-was-tested)

**Contents:** [What you get](#what-you-get) · [Installation guide](#installation-guide) · [Make and start your ISO](#make-and-start-your-iso) · [Icons and theme](#icons-and-theme) · [Smooth](#smooth-a-second-desktop) · [File manager](#file-manager) · [Windows plug-ins](#windows-plug-ins-many-at-once) · [Latency Checker](#latency-checker) · [Install on a disk](#install-on-a-disk) · [How it fits together](#how-it-fits-together) · [What was tested](#what-was-tested) · [Guides](#guides)

## What you get

| | |
| --- | --- |
| **Low-latency audio** | PipeWire for ALSA, PulseAudio and JACK programs, or the JACK 2 server. The standard buffer is 128 frames at 48 kHz |
| **Full speed by default** | Processor at full speed, light sleep only (C1), no USB suspend, sound interrupts first. An automatic mode saves power on laptops |
| **DAW mode** | Notices when REAPER, FL Studio, Ableton Live, Cubase, Nuendo or Ardour starts, and tunes the computer for it |
| **Music software** | Ardour, Surge XT, LSP, Calf, x42 and Dragonfly Reverb, FFmpeg with the usual codecs, and any other package from NixOS |
| **Windows programs** | Wine 11 with an ASIO driver, and yabridge for Windows VST2, VST3 and CLAP plug-ins in Linux programs |
| **Your own look** | A theme editor with 28 colour schemes, the DAW-OS glass and dark icons, or your own icons from a .zip. The taskbar and menus can look like glass |
| **A second desktop** | [Smooth](https://github.com/SannyGrooves/smooth-linux-), if you tick it in the builder: a floating bar, Start and quick settings, to choose on the sign-in screen |
| **File manager** | RustyFiles, with the look of Windows Explorer, or KDE's Dolphin. It plays sound and video in its preview, and opens network shares |
| **Your other devices** | [TwinDesk](https://github.com/SannyGrooves/NixOS-TwinDesk), if you tick it in the builder: one mouse and keyboard, clipboard and files for your computers and your phone |
| **Older hardware** | Extra firmware, processor updates, and a start through UEFI or the older BIOS |
| **Safe updates** | On an installed UEFI computer, a new version that fails to start three times is replaced by the one before it |

Commercial DAWs are not included. You install your own copy, with your own licence.

## Installation guide

This installs the ISO DAW Builder, the program that makes your ISO.

| You have | Use | Where you work |
| --- | --- | --- |
| Windows 11 | [A. Windows installer](#a-windows-installer) | Your Windows browser, started from the Start menu |
| Windows 11 with Ubuntu in WSL | [B. Ubuntu terminal](#b-ubuntu-terminal-in-wsl) | Your Windows browser, started from Ubuntu |
| Linux on the machine itself | [C. Linux](#c-linux) | Your Linux browser |

**For every option:** a 64-bit Intel or AMD PC, 8 GB of memory (16 GB is better on Windows) and 30 GB of free disk space (60 GB is better). The first build downloads about 5 GB.

### A. Windows installer

1. **[Download iso-daw-builder.zip](https://github.com/SannyGrooves/Nix-DAW-OS/raw/main/iso-daw-builder/iso-daw-builder.zip)** (3 MB) and extract all of it.
2. Double-click **Install ISO DAW Builder.cmd** and choose **1**. It sets up Linux inside Windows (WSL) and Nix, and asks before each step. Windows may warn about an unknown publisher, because the installer is not signed.
3. Only if WSL was new: restart the PC, open **Ubuntu** once to choose a user name and password, and double-click the installer again.
4. Start **ISO DAW Builder** from the Start menu.

### B. Ubuntu terminal in WSL

No Ubuntu yet? Run `wsl --install -d Ubuntu` in PowerShell as administrator, and restart if asked. Then, in Ubuntu:

```bash
sudo apt update && sudo apt install -y curl git
curl -fsSL https://raw.githubusercontent.com/SannyGrooves/Nix-DAW-OS/main/nixdaw/installer/linux/get.sh | bash
~/.local/bin/iso-daw-builder --open
```

The second line downloads the newest builder and installs it in `~/iso-daw-builder`. It leaves a clone that you already have alone. You can also [read the script](nixdaw/installer/linux/get.sh) first.

### C. Linux

The same three commands as in B, on Ubuntu 22.04 or newer or Debian 12 or newer. On another distribution, install Git, Python 3.10 or newer, curl and xz first and skip the `apt` line. Run them as your own user, not with `sudo`.

### Keep Windows quick (A and B)

WSL may take half of the PC's memory during a build. To limit it, put this in `%UserProfile%\.wslconfig` and run `wsl --shutdown` once in PowerShell. That also stops a running build.

```ini
[wsl2]
memory=8GB
processors=4
```

### Check, update or remove

| | Windows installer (A) | Ubuntu or Linux (B and C) |
| --- | --- | --- |
| **Check the computer** | In Ubuntu, the command on the right | `~/.local/bin/iso-daw-builder --check` |
| **Update** | **ISO DAW Builder Maintenance** in the Start menu, choose **2** | `~/.local/bin/iso-daw-builder --update` |
| **Repair, or delete temporary files** | The same menu, choose **1** or **3** | `~/.local/bin/iso-daw-builder --menu` |
| **Remove** | **Settings > Apps > ISO DAW Builder** | `~/.local/bin/iso-daw-builder --remove` |

An update keeps your settings, pictures, added programs and history. Something does not work? [Problems and solutions](nixdaw/docs/01-setup-windows11.md#problems)

## Make and start your ISO

### 1. Make your ISO

![The ISO DAW Builder in the browser](site/img/studio.jpg)

Go through the pages on the left, then choose **Export bootable ISO**. The builder shows its progress, starts the finished image once in a virtual machine, and copies it to your folder with a checksum. An image that fails the test is not exported unless you say so.

Under **Maintain** you can try newer packages before you keep them, and go back to earlier settings. The builder runs on your own computer and publishes nothing.

You can also give the system your own name, logo and pictures:

| Standard | The same project as "Night Shift" |
| --- | --- |
| ![The DAW-OS boot menu](site/img/boot-menu.jpg) | ![The Night Shift boot menu](site/img/custom-boot.jpg) |

### 2. Start it from a USB stick

1. If the PC uses BitLocker, save its recovery key first.
2. Write the ISO with balenaEtcher, or with Rufus in *DD Image* mode. **This erases the stick.**
3. Turn Secure Boot off in the PC's firmware settings, then start from the stick.

DAW-OS now runs from the stick and leaves your disks alone. What you change is gone after a restart, until you [install it](#install-on-a-disk).

## Icons and theme

**Choose the desktop first:** GNOME (standard), KDE Plasma, or XFCE, which is the lightest. For a macOS look, set **MacOSStyle theme** to one of its two variants:

| MacOSStyle theme | Windows and top bar | Icons and mouse pointer |
| --- | --- | --- |
| **MacOS WhiteSur** | [WhiteSur](https://github.com/vinceliuice/WhiteSur-gtk-theme), like macOS Big Sur | [MacTahoe](https://github.com/SannyGrooves/NixOS-MacTahoe-icon-theme) |
| **MacOS Tahoe** | [MacTahoe](https://github.com/vinceliuice/MacTahoe-gtk-theme), like macOS Tahoe | [MacTahoe](https://github.com/SannyGrooves/NixOS-MacTahoe-icon-theme) |

![MacOS Tahoe in dark mode: a file window with round buttons on the left, blue folders and a floating dock](site/img/macos-tahoe.jpg)

*MacOS Tahoe, dark*

![MacOS WhiteSur in light mode, with the same icons and dock](site/img/macos-whitesur.jpg)

*MacOS WhiteSur, light*

| | MacOS WhiteSur, light | MacOS Tahoe, dark |
| --- | --- | --- |
| **All programs** | ![All programs in WhiteSur, on a blurred background](site/img/macos-whitesur-programs.jpg) | ![All programs in Tahoe, on a blurred background](site/img/macos-tahoe-programs.jpg) |
| **Quick settings** | ![The quick settings menu in WhiteSur](site/img/macos-whitesur-menu.jpg) | ![The quick settings menu in Tahoe](site/img/macos-tahoe-menu.jpg) |

Both variants can be light or dark. You choose that in the builder.

![The builder with MacOS Tahoe chosen: the desktop is set to GNOME, and a note says why](site/img/builder-macos.jpg)

*Choosing it in the builder*

Both need GNOME, because their dock and blur are GNOME extensions. The builder sets GNOME for you and does not let you combine them with another desktop. [Details and limits](nixdaw/docs/06-desktop.md#macosstyle-theme)

Open **Icons and theme** in the builder to change how the desktop looks. The preview follows every change.

![The page Icons and theme, with the glass icons](site/img/builder-theme.jpg)

- **Icons:** choose the DAW-OS glass icons (standard) or the dark ones. Both are always on the system, so you can switch later in System Settings.
- **Your own icons:** import a `.zip`. A complete icon pack for Linux works, and so do loose `.svg` and `.png` pictures: `folder.svg` replaces the folder icon, and the rest stays DAW-OS.
- **Colours:** pick one of 28 schemes, set all 16 colours yourself, take them from a picture, or open a base16 file. The page warns when text is hard to read.
- **The rest:** fonts, mouse pointer, terminal, and the place, height and transparency of the taskbar.
- **Glass effect** (KDE Plasma only): the taskbar, Start menu, menus and notifications bend and blur what is behind them. Off, subtle, standard or strong, with sliders for optics and blur; it needs a graphics driver.

![The glass icons on the left and the dark icons on the right](site/img/icons.jpg)

![DAW-OS with the scheme Catppuccin Mocha and a floating taskbar](site/img/theme.jpg)

Your colours are put into the desktop with [nixos-theme-sdk](https://github.com/SannyGrooves/nixos-theme-sdk). [Every setting is in guide 06](nixdaw/docs/06-desktop.md#icons-and-theme).

## Smooth, a second desktop

[Smooth](https://github.com/SannyGrooves/smooth-linux-) comes next to GNOME, KDE Plasma or XFCE and does not replace it. Tick **Smooth** in the builder, on the page **Desktop**. Then choose it on the sign-in screen; on GNOME it is behind the cogwheel. The live system signs in by itself, so sign out there first.

![Smooth on DAW-OS: Start with pinned programs and all programs, above the floating bar](site/img/smooth.jpg)

- **Floating bar:** free disk space, memory, processor, network, sound, clock and your pinned programs.
- **Start:** search, pinned programs and all programs.
- **Quick settings** include the audio buffer of PipeWire. With the JACK server `jack2`, the buffer and volume there do nothing.
- **Your look:** it uses the icons, wallpaper, colours and pinned programs from the builder. The macOS themes and their dock stay on GNOME.

![A Windows program's window on Smooth: Wine preparing itself at its first start](site/img/smooth-wine.jpg)

*Wine at its first start, on Smooth*

Smooth is off unless you choose it. It was tried in an emulator only, not with a sound card or a DAW. [Details and limits](nixdaw/docs/06-desktop.md#smooth)

## File manager

Folders open in [RustyFiles](https://github.com/SannyGrooves/NixOS-rustyfiles), set to look like Windows Explorer. `Meta+E` starts it, and it is on the taskbar.

![RustyFiles on DAW-OS, with a project folder and the preview pane](site/img/rustyfiles.jpg)

- **Listen before you open:** the preview pane (`Alt+P`) plays sound and video. `Space` shows a whole picture, a PDF, text or the contents of an archive.
- **Pictures of your files:** videos and PDF files show what is in them.
- **Copy, paste and drag** files between RustyFiles and other programs, such as Dolphin, on KDE Plasma. On GNOME, copied files can only be pasted inside RustyFiles.
- **Network shares:** type `smb://server/share` in the address bar. It asks for the password when there is one.
- **FTP and SFTP servers** open the same way, with `ftp://` or `sftp://`.
- **Convert** sound to MP3, FLAC, WAV or M4A, video to MP4, GIF or only its sound, and pictures, documents, tables and archives, from the right-click menu.
- **Find a file at once:** an index knows the names on all your drives. On KDE Plasma, `Meta+Space` opens quick search from any program while a RustyFiles window is open.
- **Your colours:** on KDE Plasma it takes all colours of the theme that you chose in the builder.
- **Tabs, two panes,** and columns for the artist, album or size of a picture. [Everything it can do](https://github.com/SannyGrooves/NixOS-rustyfiles#readme)

With a macOS look, RustyFiles follows light or dark and shows the same icons as the rest of the desktop. Its window buttons move to the left but keep the shape of Windows.

| On MacOS WhiteSur, light | On MacOS Tahoe, dark |
| --- | --- |
| ![RustyFiles on MacOS WhiteSur in light mode, above the dock](site/img/rustyfiles-whitesur.jpg) | ![RustyFiles on MacOS Tahoe in dark mode, above the dock](site/img/rustyfiles-tahoe.jpg) |

![A sound file playing in the preview pane, next to pictures of a video and a PDF file](site/img/rustyfiles-preview.jpg)

![The right-click menu of a video, with nine formats under Convert](site/img/rustyfiles-convert.jpg)

**Prefer Dolphin?** Choose it in the builder on the page **File manager**, under "Search file manager to use". It works on every desktop. The desktop's own file manager is always installed, so you can also [switch later on a running system](nixdaw/docs/06-desktop.md#file-manager).

The makers of RustyFiles call its Linux version experimental. Dragging a sample into a DAW was not tried yet. Building an ISO with it compiles it on your computer the first time, which took about 15 minutes on four processor cores.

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

Choose **Install DAW-OS** in the Start menu, or run `sudo daw-os-install`. It needs an internet connection and **erases the whole disk you choose**, unless that disk has free space and you choose to use only that. No disk is chosen for you, and you have to type the name of the disk before anything changes.

It can encrypt the disk; then you type a password at every start. Installing next to Windows was tried in an emulator only, so [read this first](nixdaw/docs/04-iso-builder.md#next-to-windows). The page **Installing** of the builder sets what it offers first.

## How it fits together

```mermaid
flowchart TB
  programs["<b>Programs</b><br/>Ardour, Surge XT, LSP, Calf<br/>Windows programs you add"]
  windows["<b>Windows support</b><br/>Wine 11, WineASIO, yabridge"]
  desktop["<b>Desktop</b><br/>GNOME 51, KDE Plasma 6 or XFCE,<br/>Smooth if you add it,<br/>RustyFiles, your branding"]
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
| [`iso-daw-builder/`](iso-daw-builder/) | The builder as a zip, ready to install |
| [`nixdaw/docs/`](nixdaw/docs/) | The guides below |
| [`docs/`](docs/README.md) | The design of a larger system with a Windows NT layer in the kernel. **That part is not built** |
| [`reference/`](reference/) | How Impossible OS and its SDK are built, with their architecture as PDF |
| [`site/`](site/) | The web page about DAW-OS. `daw-os-marketing.html` is the same page in one file |
| [`DAW OS icons/`](DAW%20OS%20icons/) | The two icon packs as `.zip`, for other Linux systems too |
| [`backgrounds/`](backgrounds/), [`logo/`](logo/) | Wallpapers and logos to use in the builder, under **Name and look** |

To build without the web page, with Nix installed:

```bash
cd Nix-DAW-OS/nixdaw
scripts/build-iso.sh        # the ISO and its checksum go to ./dist
```

### Full architecture

The builder turns your settings into an ISO. That ISO runs from a stick, and can install itself to a disk.

**Click a block to open its source.** The controls on the diagram zoom and move it. The sections under it open for more detail.

```mermaid
flowchart TB
  subgraph build["1 · Build, on your own PC"]
    direction LR
    studio["<b>ISO DAW Builder</b><br/>web page on 127.0.0.1"]
    settings["<b>Your settings</b><br/>profile.json, branding/, payload/"]
    flake["<b>Flake</b><br/>NixOS 26.11, modules and hosts"]
    export["<b>Export</b><br/>check, build, boot test, verify"]
    studio --> settings --> flake --> export
  end

  iso[["<b>Bootable ISO</b><br/>with checksum and record"]]

  subgraph run["2 · The running system"]
    direction TB
    linux["<b>Linux programs</b><br/>Ardour, LSP, Calf, Surge XT"]
    windows["<b>Windows programs</b><br/>DAWs and plug-ins you add"]
    desktop["<b>Desktop</b><br/>GNOME 51, KDE Plasma 6 or XFCE,<br/>Smooth if you add it, RustyFiles"]
    wine["<b>Windows support</b><br/>Wine 11, WineASIO, yabridge"]
    sound["<b>Sound server</b><br/>PipeWire or JACK 2"]
    tools["<b>DAW-OS tools</b><br/>DAW mode, Latency Checker"]
    kernel["<b>Linux kernel</b><br/>low-latency settings, ALSA"]
    hardware(["<b>PC and audio interface</b>"])

    windows --> wine --> sound
    linux --> sound
    sound --> kernel
    desktop --> kernel
    tools -. "tune and measure" .-> kernel
    kernel --> hardware
  end

  installed["<b>Installed on a disk</b><br/>daw-os-install, rollback on UEFI"]

  build --> iso --> run
  run -- "if you choose" --> installed

  classDef yours fill:#fef3c7,stroke:#b45309,color:#1f2937
  classDef system fill:#dbeafe,stroke:#1d4ed8,color:#1f2937
  classDef svc fill:#ccfbf1,stroke:#0f766e,color:#1f2937
  classDef own fill:#ede9fe,stroke:#6d28d9,color:#1f2937
  classDef hard fill:#e5e7eb,stroke:#4b5563,color:#1f2937
  class settings,linux,windows yours
  class flake,desktop,kernel system
  class wine,sound svc
  class studio,export,tools,iso,installed own
  class hardware hard

  click studio href "https://github.com/SannyGrooves/Nix-DAW-OS/tree/main/nixdaw/tools/studio" _blank
  click settings href "https://github.com/SannyGrooves/Nix-DAW-OS/blob/main/nixdaw/profile.json" _blank
  click flake href "https://github.com/SannyGrooves/Nix-DAW-OS/blob/main/nixdaw/flake.nix" _blank
  click export href "https://github.com/SannyGrooves/Nix-DAW-OS/blob/main/nixdaw/tools/studio/pipeline.py" _blank
  click iso href "https://github.com/SannyGrooves/Nix-DAW-OS/blob/main/nixdaw/hosts/iso.nix" _blank
  click linux href "https://github.com/SannyGrooves/Nix-DAW-OS/blob/main/nixdaw/lib/profile.nix" _blank
  click windows href "https://github.com/SannyGrooves/Nix-DAW-OS/tree/main/nixdaw/pkgs/plugin-installer" _blank
  click desktop href "https://github.com/SannyGrooves/Nix-DAW-OS/blob/main/nixdaw/modules/desktop.nix" _blank
  click wine href "https://github.com/SannyGrooves/Nix-DAW-OS/blob/main/nixdaw/modules/windows.nix" _blank
  click sound href "https://github.com/SannyGrooves/Nix-DAW-OS/blob/main/nixdaw/modules/audio.nix" _blank
  click tools href "https://github.com/SannyGrooves/Nix-DAW-OS/tree/main/nixdaw/pkgs/nixdaw-tuning" _blank
  click kernel href "https://github.com/SannyGrooves/Nix-DAW-OS/blob/main/nixdaw/modules/kernel.nix" _blank
  click hardware href "https://github.com/SannyGrooves/Nix-DAW-OS/blob/main/nixdaw/modules/hardware.nix" _blank
  click installed href "https://github.com/SannyGrooves/Nix-DAW-OS/tree/main/nixdaw/pkgs/daw-os-install" _blank
```

<details>
<summary><b>Audio path and DAW mode</b></summary>

```mermaid
flowchart LR
  ld["Linux DAW"] --> server["PipeWire or JACK 2<br/>48 kHz, 128 frames"]
  wd["Windows DAW"] --> asio["WineASIO"] --> server
  vst["Windows VST plug-in"] --> bridge["yabridge"] --> ld
  server --> alsa["ALSA driver"] --> card(["Sound card"])
  mode["DAW mode"] -. "full speed, light sleep only,<br/>sound interrupts first" .-> alsa
```

- With the standard power setting, `maximum`, DAW mode is always on. With `automatic` it starts when a DAW does.
- No audio thread is pinned to a processor core.

Source: [`audio.nix`](nixdaw/modules/audio.nix), [`windows.nix`](nixdaw/modules/windows.nix), [`dawmode.py`](nixdaw/pkgs/nixdaw-tuning/dawmode.py)

</details>

<details>
<summary><b>Export, step by step</b></summary>

```mermaid
flowchart TB
  a["1 preflight: Nix, disk space"] --> b["2 save: git add"] --> c["3 check the configuration"]
  c --> d["4 add plug-in installers<br/>to the Nix store"] --> e["5 build the ISO"] --> f{"6 boot test<br/>in QEMU"}
  f -- "passed or skipped" --> g["7 copy and verify SHA-256"] --> h["8 write checksum and record"]
  f -- "failed" --> x["Export stops,<br/>unless you override"]
```

Source: [`pipeline.py`](nixdaw/tools/studio/pipeline.py), [`smoke.py`](nixdaw/tests/smoke.py)

</details>

<details>
<summary><b>Start, install and rollback</b></summary>

```mermaid
flowchart TB
  stick["ISO on a stick<br/>or in a virtual machine"] --> menu["UEFI: GRUB menu<br/>BIOS: isolinux menu"]
  menu --> live["Live desktop"] --> inst["daw-os-install<br/>erases the disk you choose"]
  inst -- "UEFI" --> sd["systemd-boot<br/>keeps 10 versions"]
  inst -- "BIOS" --> gr["GRUB, keeps 10 versions<br/>no automatic return"]
  sd --> q{"New version<br/>starts?"}
  q -- "yes" --> keep["It is kept"]
  q -- "fails 3 times" --> back["The version before starts"]
```

Source: [`iso.nix`](nixdaw/hosts/iso.nix), [`installed.nix`](nixdaw/hosts/installed.nix), [`install.py`](nixdaw/pkgs/daw-os-install/install.py)

</details>

<details>
<summary><b>Kernel and low-latency settings</b></summary>

| Setting | When |
| --- | --- |
| `threadirqs`, `rcu_nocbs=all` | Always |
| `preempt=full` | Every kernel except realtime |
| Light processor sleep only, no USB or PCIe power saving | `tuning.power` is `maximum` (standard) |
| `nohz_full=all` | `tuning.tickless` (off) |
| `idle=poll` | `tuning.idlePolling` (off) |

Priorities, highest first: ceiling for the `audio` group (95), sound interrupts (90), PipeWire (88), WineASIO (83).

Source: [`kernel.nix`](nixdaw/modules/kernel.nix), [`performance.nix`](nixdaw/modules/performance.nix)

</details>

<details>
<summary><b>Inside the builder</b></summary>

```mermaid
flowchart TB
  page["Page in your browser"] -- "127.0.0.1:8642 with a token" --> server["studio.py"]
  server --> files[("profile.json<br/>payload/, branding/")]
  server --> job["pipeline.py<br/>one job at a time"]
  server --> helpers["packages, history,<br/>share, icons"]
  job --> nix["Nix and QEMU"] --> out[["ISO, checksum, record"]]
```

Source: [`tools/studio/`](nixdaw/tools/studio/)

</details>

The [architecture folder](architecture/) has the full schematic trees and a PDF.

## What was tested

Last updated on 28 December 2026.

| Test | Result |
| --- | --- |
| Full start test in a virtual machine [on GitHub](https://github.com/SannyGrooves/Nix-DAW-OS/actions/runs/51218413583): desktop, sound, Wine, ASIO, DAW mode, Latency Checker, shortcuts | 67 of 67 checks passed |
| An ISO with its own colours, font, taskbar and glass icons, in an emulator | 24 of 24 passed |
| The same start test with RustyFiles (update of 24 December) and the glass effect option (off) in the image, on KDE Plasma in an emulator | 80 of 80 checks passed |
| RustyFiles by hand in an emulator: sound, video, large photos and PDF, dragging, copy and paste with Dolphin, converting WAV to MP3, a network share with and without a password | All worked. WebDAV, NFS and pictures of office files were not tried |
| The same for the update of 24 December, on KDE Plasma: converting video and sound to M4A, rotating, columns, FTP in both directions, quick search with `Meta+Space`, progress on the taskbar, commands of KDE programs, the colours of the desktop, a terminal as administrator | All worked, after repairs. SFTP was not tried with a server |
| The start test with GNOME and RustyFiles, in an emulator | 79 of 79 checks passed |
| RustyFiles by hand on GNOME in an emulator: preview, menus, copy, trash, opening files, terminal, WAV to M4A, following light, dark and accent colour | All worked, after two repairs |
| Programs that install by themselves at the first sign-in, in a virtual machine [on GitHub](https://github.com/SannyGrooves/Nix-DAW-OS/actions/runs/51218413583): two test installers, Visual C++ 2010, 2013 and 2015-2022, Microsoft fonts, the Direct3D compiler and DXVK | 35 of 35 passed, and nothing was installed twice |
| Export through the builder, with its quick start test | 23 of 23 passed |
| The ISO on a BIOS computer (emulated), quick test | 23 of 23 passed |
| Installed on a virtual disk, UEFI and BIOS: starts, signs in | Passed. The installer's copying step was run outside the live ISO |
| An update that cannot start (UEFI) | The old version was back after three attempts |
| Plug-in installers: Surge XT, ChowMatrix and two test installers | All installed. Not played in a music program |
| The builder on Linux, in clean containers without systemd. Ubuntu 24.04 (1.5.0): install, `--check`, start, `--update`, `--remove`. Ubuntu 26.04 (1.5.1): recovering a half-finished installation, `--check`, start | All worked. No ISO was built in that test |
| The builder's Windows installer | Its script passed on a Windows machine at GitHub, with a stand-in for WSL. A complete installation, and opening the Windows browser from Ubuntu, were not tried |
| The full start test on GNOME, in virtual machines [on GitHub](https://github.com/SannyGrooves/Nix-DAW-OS/actions/runs/51485095470): plain GNOME, MacOS WhiteSur (dark) and MacOS Tahoe (light), with RustyFiles and Wine. Theme, icons, mouse pointer, dock and blur are active at the first sign-in | GNOME 79 of 79, WhiteSur 82 of 82, Tahoe 82 of 82 |
| Programs that install by themselves, on GNOME, four runs on GitHub | Everything installed each time (40 of 41 checks, once 41 of 41). In three runs a part of Wine crashed in the background |
| RustyFiles with MacOS WhiteSur (light) and MacOS Tahoe (dark), looked at in an emulator | Right colours and icons, with the window buttons on the left. The buttons keep the shape of Windows |
| Smooth, in a virtual machine: signing in, bar, Start, quick settings, tray and a first Wine window | All worked, with an earlier form of the same settings. A complete ISO with Smooth was not tried |
| Real PCs, audio interfaces, measured round-trip latency, commercial DAWs, the realtime kernel | **Not tested** |

### Known problems

The whole list, with what would fix each: [not possible or not compatible](todo/incompatible-need-fix.md).

- On BIOS computers a failed update does not go back by itself. Choose the older version in the start menu.
- Secure Boot has to be off.
- While Windows programs install by themselves, a part of Wine (`winedevice.exe` or `services.exe`) can crash. In the tests everything was installed all the same.

**Can you test on a real PC?** The [hardware checklist](nixdaw/docs/hardware-checklist.md) says what to look at. Please [open an issue](https://github.com/SannyGrooves/Nix-DAW-OS/issues) with what you find.

## Guides

| Guide | What it is about |
| --- | --- |
| [01 Installation guide](nixdaw/docs/01-setup-windows11.md) | The builder on Windows 11 and Linux, WSL and its memory use, USB stick, installing on a disk |
| [02 Architecture](nixdaw/docs/02-architecture.md) | How Impossible OS and its SDK map onto NixOS |
| [03 Kernel](nixdaw/docs/03-kernel.md) | Kernel settings, modules, patches, debugging |
| [04 ISO builder](nixdaw/docs/04-iso-builder.md) | How the ISO is made, and every setting in `profile.json` |
| [05 Windows programs](nixdaw/docs/05-windows-and-sdk.md) | Wine, plug-ins in bulk, Impossible SDK programs |
| [06 Desktop](nixdaw/docs/06-desktop.md) | Look, file manager, features and keys |
| [07 Audio](nixdaw/docs/07-audio.md) | Buffer sizes, Ardour, plug-ins, JACK |
| [08 Performance](nixdaw/docs/08-performance.md) | Low-latency settings, DAW mode, ASIO, the Latency Checker |
| [ISO parameters](iso-parameters.md) | Everything a NixOS image lets you change, what the builder has now, and what to add next |
| [Update plan](update.md) | The phases in which the new features get into the builder, and what each one needs |
| [Development guide for AI agents](development.md) | How an AI coding agent carries out the update plan |

What changed is in the [change list](CHANGELOG.md), and what comes next is in the [update plan](update.md). The earlier milestones are in [development-prompt.md](development-prompt.md).

## Licence and trademarks

DAW-OS is free software: you may use, change and share it under the [GNU General Public License](LICENSE), version 3 or any later version. It comes without any warranty. Exceptions:

- The kernel module in `nixdaw/pkgs/kmod-nixdaw/` is GPL-2.0-only, like Linux.
- A change to somebody else's program, such as those in `nixdaw/patches/`, has the licence of that program.
- Fonts, icons, themes and programs of others, in this repository and inside an ISO, keep their own licences.

DAW-OS is not affiliated with or endorsed by Microsoft, Apple, Image-Line, Ableton, Steinberg, Cockos or the NixOS Foundation. Product names belong to their owners. The theme SDK is a copy of [Stylix](https://github.com/nix-community/stylix), and most colour schemes come from [tinted-theming](https://github.com/tinted-theming/schemes). Both have the MIT licence. The Wines for Ableton Live and Cubase come from [ableton-linux](https://github.com/shibco/ableton-linux) (LGPL-2.1) and the Wine changes of [vstenv](https://github.com/dguedry/vstenv/tree/main/patches/wine) (LGPL-2.1-or-later). RustyFiles is a changed copy of [gelenmedya/rustyfiles](https://github.com/gelenmedya/rustyfiles) by Özer Güzel (MIT). The glass effect comes from [Liquid Glass](https://github.com/ryohsuke1231/liquid-glass) by Ryosuke Watanabe (MIT) and KWin's blur effect (GPL-2.0-or-later). No commercial DAW and no Microsoft artwork or fonts are included.
