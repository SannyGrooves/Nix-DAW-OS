# DAW-OS: the working version

A NixOS 26.11 audio workstation with a Windows 11-style desktop, Wine for Windows and Impossible SDK programs, and a bootable ISO built from one settings file. The wider design is in the [repository root](../README.md).

## Two things to know first

1. **Your `Nix-DAW` repository is a copy of `nixpkgs` with no changes of its own.** This project is separate and uses the released NixOS 26.11 packages.
2. **The two Impossible architectures cannot go into the Linux kernel as code.** Impossible OS is its own kernel under GPL-3.0-only, and Linux is GPL-2.0-only. The Impossible SDK is a library for Windows programs, outside any kernel. Here they become kernel settings and one example module, plus Wine, the desktop and build tools. The real Impossible OS runs in a virtual machine. [`docs/02-architecture.md`](docs/02-architecture.md) goes through them part by part, including what is missing.

## Quick start (Windows 11)

**Without typing commands:** open `build/iso-daw-builder` (made by `scripts/package-builder.sh`) and double-click *Install ISO DAW Builder.cmd*. It sets up WSL and Nix, and asks before each step.

**By hand:** set up WSL Ubuntu and Nix first ([guide 01](docs/01-setup-windows11.md)). Then, in Ubuntu:

```bash
cd ~ && git clone https://github.com/SannyGrooves/Nix-DAW-OS && cd Nix-DAW-OS/nixdaw
scripts/studio.sh                                  # the builder in your browser: change, test, export
scripts/build-iso.sh /mnt/c/Users/<you>/Downloads  # or build without the tool
```

Write the `.iso` to a USB stick with balenaEtcher or Rufus (*DD Image* mode), turn Secure Boot off, and boot from it. Guide 01 has the precautions, above all for BitLocker.

To change the image, edit `profile.json` (and put `.exe` files in `payload/`), then build again. The builder edits everything for you; [guide 04](docs/04-iso-builder.md#profilejson-reference) lists every setting.

## Guides

| File | Contents |
|---|---|
| [01-setup-windows11](docs/01-setup-windows11.md) | WSL, Nix, building, USB stick, installing |
| [02-architecture](docs/02-architecture.md) | Impossible OS and SDK mapped onto NixOS |
| [03-kernel](docs/03-kernel.md) | Custom kernel development: config, modules, patches, debugging |
| [04-iso-builder](docs/04-iso-builder.md) | How the ISO is made, `profile.json`, changing and testing it |
| [05-windows-and-sdk](docs/05-windows-and-sdk.md) | Wine, SDK programs, two needed SDK fixes |
| [06-desktop](docs/06-desktop.md) | Windows 11 look, features and keys |
| [07-audio](docs/07-audio.md) | Latency, Ardour, plugins, Windows VSTs |
| [08-performance](docs/08-performance.md) | Low-latency settings, DAW mode, WineASIO, the Latency Checker and DPC counts |
| [hardware-checklist](docs/hardware-checklist.md) | What only a real computer can show, as a list to fill in |
| [installer/](installer/README.md) | Installing, updating and removing the builder on Windows and Linux |
| [features.md](features.md) | Specification of the ISO builder tool |

## What was checked

The test ISO was built on Linux and booted in an emulator with UEFI firmware, and `tests/smoke.py` passed 57 of 57 checks: boot, kernel 6.18.70 and the example module, `ntsync`, panic setting, `.exe` handling, the Plasma desktop, PipeWire and its settings, plugins, Wine 11, the low-latency settings, DAW mode, the ASIO driver, the latency check, the Latency Checker and its tray icon, the branding, four Windows keyboard shortcuts, and no failed services (one splash-screen timeout caused by slow emulation is ignored). [Guide 08](docs/08-performance.md#what-was-checked-and-what-was-not) has the detail on the audio tuning.

An ISO with a second brand was exported from the branding tool's page; its checksum matched and it booted with the new boot menu and start-up screen.

The SDK samples were checked on an earlier build with them in `payload/`, not on this one.

**Not checked:** a real PC, Windows 11 or WSL, installing to disk, audio latency and hardware, the commercial DAWs and REAPER, Windows VST plugins, graphics cards and Direct3D, and compiling the realtime kernel.

## Layout

```
flake.nix  flake.lock   what gets built, from which package versions
profile.json            your settings
payload/                Windows programs to put in the image
branding/               your logo and pictures
tools/studio/           the ISO DAW Builder: page, server, export
installer/              Windows and Linux installers for the builder
lib/profile.nix         checks profile.json
modules/                kernel, audio, low-latency tuning, Windows support, desktop
hosts/                  live ISO, test ISO, installed system
pkgs/                   kernel module, Windows 11 look, font, Impossible OS runner, DAW mode, Latency Checker,
                        daw-os-install
patches/                the Impossible SDK fix for Wine (apply it in the SDK's repository)
scripts/  tests/        build the ISO, boot it, install it, release it
```
