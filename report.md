# DAW-OS: work report

Date: 22 December 2026. What is still open is listed in [todo/](todo/README.md).

## Summary

- **There is a working first version** in [`nixdaw/`](nixdaw/): a NixOS 26.11 live ISO with a low-latency setup, a KDE desktop laid out like Windows 11, Wine for Windows programs, your own branding, and a local tool that exports a bootable ISO.
- **It builds and boots in an emulator.** The last full boot test, on 24 December, gave 80 passed, 0 failed with RustyFiles. With Dolphin it was 79 passed, 0 failed on 23 December, before the last updates of RustyFiles and the glass effect.
- **It has not run on a real PC.** No real audio hardware, commercial DAW, disk install or USB stick has been tried.
- **The larger design is mostly not built.** The documents in [`docs/`](docs/) describe a Windows NT layer in the kernel and more. The working version does not include it.

## What was done, in order

### 1. Architecture report: Impossible OS

A 12-page PDF, *Impossible OS System Architecture*, with a layered view, a schematic tree and the boot chain. It was written from the source at commit `a910e4378` of [impossible-os](https://github.com/SannyGrooves/impossible-os).

### 2. Architecture report: Impossible SDK

A 14-page PDF, *Impossible SDK System Architecture*, written from commit `3ab4f3cf` of [ImpossibleSDK](https://github.com/SannyGrooves/ImpossibleSDK).

### 3. Development guides for Windows with WSL (Ubuntu)

Seven Markdown files: set-up, build and run, test and debug, a code map, the SDK, and how to run SDK programs on the OS.

| Found while writing them (Ubuntu 24.04, not WSL) | Result |
| --- | --- |
| Impossible OS builds from a fresh clone and boots to the desktop | yes |
| Its own test run | 98,129 kernel and 17 user-mode tests passed |
| The SDK builds its samples and a new program | yes |
| SDK programs run on Impossible OS | **not yet**: the loader does not provide the `kernel32` functions |

The two PDFs and these guides were delivered in the chat. They are not in this repository.

### 4. NixOS custom development

A starter NixOS project, guides for the ISO builder and the custom kernel, and a feature specification for the builder tool. The starter is what grew into [`nixdaw/`](nixdaw/). Where Impossible OS features have a Linux or NixOS equivalent, that was used; [the mapping](nixdaw/docs/02-architecture.md) lists each one.

The SDK needed two small changes to work under Wine: a missing time function, and a font that Wine does not have. Both are in [`patches/impossiblesdk-wine.patch`](nixdaw/patches/impossiblesdk-wine.patch). The patch is **not** applied to the SDK repository.

### 5. Low latency and DAW mode

- Boot settings `preempt=full`, `threadirqs`, `rcu_nocbs=all`, and two memory settings.
- A service that notices REAPER, FL Studio, Ableton Live, Cubase, Nuendo or Ardour, tunes the machine while it runs, and puts everything back afterwards.
- WineASIO, so Windows DAWs have an ASIO driver.
- A latency check, `nixdaw-latency-check` (extended later, see section 7).
- The [tuning guide](nixdaw/docs/08-performance.md), which gives the reason for each setting and what was left out.

In a comparison in the emulator, `rcu_nocbs=all` cut soft interrupts to about a third. These were single 30-second runs; a real PC will give other figures.

### 6. Branding, export tool, web page and publication

- A `branding` section in `profile.json`: name, version, menu word, logo, wallpaper, boot picture, disc label and file name, with original default artwork.
- The tool in [`tools/studio/`](nixdaw/tools/studio/): edit the brand, check it, export a bootable ISO with its SHA-256.
- A marketing page with screenshots ([`site/index.html`](site/index.html)).
- [ARCHITECTURE.md](ARCHITECTURE.md) with diagrams, and a new top part of [README.md](README.md). The earlier README text is kept below it.
- Pushed to `main` as commit `41837f9`.

The design documents (`docs/`, the root `features.md` and the whole-system prompt, now `development-prompt-daw-os.md`) were in the repository before the code was added. [`development-prompt.md`](development-prompt.md) is now the prompt for building the ISO builder app.

### 7. Latency Checker, DPC counts and a tray icon

Added after the first push, and pushed in a later commit.

- `nixdaw-latency-check` now counts DPCs (Linux softirqs) for each process and thread, names the thread with the most, and shows which drivers, timers or threads queued them.
- It also reads the audio buffer length, dropouts and open sound card streams, and suggests what to try.
- A report page draws the path: hardware interrupt, ISR, DPC, then program and audio buffer. **Latency Checker** in the menu makes one.
- A system tray icon shows the current interrupt rates and the last result, and starts a new check.
- The builder has a tick box for the icon, on by default (`tray.latencyChecker` in `profile.json`).

Fixed during testing: the tray and the report page could call an ordinary kernel thread a "driver", and with a large buffer the advice suggested a smaller one. The second fix was made after the last boot test; unit tests cover it.

### 8. rustyfiles as the file manager

Added on 23 December.

- [RustyFiles for NixOS](https://github.com/SannyGrooves/NixOS-rustyfiles), a fork of [gelenmedya/rustyfiles](https://github.com/gelenmedya/rustyfiles) with the look of Windows Explorer, is built from source and is the default file manager: taskbar, folders, `Meta+E` and **Show in folder**.
- The builder has a choice between it and Dolphin (`fileManager` in `profile.json`).
- **Show in folder** follows the file manager that is chosen, also when that is changed later.
- It can drag, copy and paste files to and from Dolphin, plays sound and video in its preview, and opens network shares. Dragging into a DAW was not tried.

What to know before relying on it is in [guide 06](nixdaw/docs/06-desktop.md#file-manager).

## What is in the repository

| Path | Holds |
| --- | --- |
| `nixdaw/flake.nix`, `flake.lock` | Entry point, with the pinned NixOS release |
| `nixdaw/profile.json`, `lib/profile.nix` | The settings, and the rules that check them |
| `nixdaw/modules/` | Kernel, audio, performance, Windows, desktop, branding, tray tools |
| `nixdaw/hosts/` | Live ISO, test ISO, installed system |
| `nixdaw/pkgs/` | DAW mode, Latency Checker and its tray icon, branding pictures, desktop layout, font, example kernel module |
| `nixdaw/tools/studio/` | The export tool |
| `nixdaw/scripts/`, `nixdaw/tests/` | Build, start and test |
| `nixdaw/docs/` | Eight guides for the working version |
| `site/`, `ARCHITECTURE.md`, `README.md` | Web page, diagrams, front page |
| `docs/`, `features.md`, `development-prompt-daw-os.md` | The design of the larger system |
| `development-prompt.md` | Prompt for an AI agent to build the ISO builder app |

`nixdaw/` holds about 5,300 lines of Nix, Python, shell, C, C++ and HTML.

## What was checked

| Check | Result | When |
| --- | --- | --- |
| Unit tests for the tool and the build script | 31 passed | 22 December |
| Unit tests for DAW mode and the Latency Checker | 49 passed | 22 December |
| Tray icon tests | 5 passed | 22 December |
| Live, test and installed system configurations evaluate | all three | again for this report |
| Own JPG wallpaper, PNG boot picture and SVG logo, light mode: pictures build | yes (built, not booted) | again for this report |
| Boot test of the branded test ISO, with the Latency Checker and tray icon | 57 passed, 0 failed | 22 December |
| UEFI boot menu, default and a second brand | seen | 22 December |
| BIOS boot menu | seen; not booted to the desktop | 22 December |
| Export through the tool's page, then booting that ISO | worked | 22 December |
| Fresh clone, then `scripts/build-iso.sh` (fast compression) | ISO and checksum made | 22 December |
| SDK console and window samples on an earlier image | passed | 22 December |
| Unit tests, all seven suites, with rustyfiles added | 185 run, 0 failed, 1 skipped here | 23 December |
| Boot test of the test ISO with rustyfiles | 76 passed, 1 failed (KDE's crash pickup service, probably stopped by its 30-minute limit) | 23 December |
| Boot test of the test ISO with the NixOS version of RustyFiles | 79 passed, 0 failed | 23 December |
| Boot test after the update of RustyFiles, with the glass effect option in the image | 80 passed, 0 failed | 23 December |
| Boot test after the second update of RustyFiles (video, FTP, index, tray icon) | 80 passed, 0 failed | 24 December |
| Boot test of the test ISO with GNOME and RustyFiles | 79 passed, 0 failed | 24 December |
| Boot test of the test ISO with Dolphin | 79 passed, 0 failed | 23 December |
| Installed to a virtual disk: starts, and `Meta+E` and `xdg-open` open RustyFiles | worked | 23 December |

The boot test covers: the kernel and its boot settings, DAW mode on and off, WineASIO with a small stand-in program (4,212 audio buffers of about 4,219 expected), branding, the Latency Checker and its tray icon, four Windows-style shortcuts, and no failed services.

## Not tested

- A real PC, or a Windows 11 and WSL build machine.
- Real audio hardware and real latency. The emulator's figures say nothing about a PC.
- REAPER, FL Studio, Ableton Live, Cubase or Windows VST plug-ins.
- Installing to disk, Secure Boot, writing a USB stick.
- The `realtime` kernel (never compiled) and the `latest` kernel (never booted).
- A release-compression ISO since branding was added. An earlier one was 4.0 GiB and took 28 minutes on 2 cores.
- Graphics cards and Direct3D.

## Problems found and fixed

| Problem | Fix |
| --- | --- |
| A stopped build could leave a half-written ISO under its final name | Copy to `.part`, compare, then rename; a test covers it |
| BIOS boot menu was off-centre | Menu position set in `hosts/iso.nix` |
| A virtual-machine guest agent failed at every boot | Turned off |
| Task Manager shortcut did not apply system-wide | Set through the program's `.desktop` entry |
| REAPER's package could not reach PipeWire | Set to use PipeWire's JACK (checked to evaluate, not built) |
| SDK programs stopped or showed no text on Wine | The patch above |

## Open problems found while writing this report

These are not fixed. They are in the todo files.

1. The start-up screen is off on an installed system (`boot.plymouth.enable` is false there), so your logo shows only on the live ISO.
2. `scripts/studio.sh` tells you to read `docs/02-setup.md`, which does not exist.
3. Some lines in `nixdaw/docs/` are out of date ([list](todo/10-repository-and-release.md#guide-lines-that-are-out-of-date)).
4. There are two different specifications for the builder tool: `features.md` and `nixdaw/features.md`.
5. The repository is public and has no licence file.
6. Some emulator boots gave a black screen, or a desktop where KDE programs kept crashing. The cause is not found, and it is not known whether the file manager change plays a part.
7. KWin crashed once in the emulator while rustyfiles opened a folder. It did not happen again.
