# DAW-OS

DAW-OS is a NixOS system with three additions: a Windows NT layer beside the Linux kernel, the ability to run Impossible SDK (Windows x64) programs, and a desktop that looks and behaves like Windows 11. It is made for music production, so low-latency audio is part of the base system.

These documents describe how to build it. They were written on 22 December 2026 from the sources listed below.

## Read in this order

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
| [development-prompt.md](development-prompt.md) | What does an AI coding agent build, phase by phase? Includes the audio, performance and legacy hardware requirements |

## The four decisions behind the design

1. **Linux stays the kernel. Impossible OS is added to it, not ported over it.** Linux already has a multi-core scheduler, TCP, USB, GPU drivers and writable NTFS, which Impossible OS lacks or has in part. Only what Linux has no equivalent for becomes new code.
2. **New kernel code is one loadable module, `impossible.ko`.** The kernel itself stays the cached NixOS build, so a change to the NT layer compiles in seconds instead of an hour.
3. **Windows programs run through Wine first.** Wine already exports the functions the SDK asks for, and Linux already has Wine's kernel part (`ntsync`). `impossible.ko` takes over a service only when it does something Wine cannot.
4. **No code is copied from the Impossible OS kernel into the Linux kernel.** Impossible OS is GPL-3.0-only and Linux is GPL-2.0-only. See [licences](docs/01-architecture.md#licences).

## What was tested for these documents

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

## Sources

| Source | Version read |
| --- | --- |
| Impossible OS System Architecture.pdf | commit `a910e4378` of impossible-os |
| Impossible SDK System Architecture.pdf | commit `3ab4f3cf` of ImpossibleSDK |
| [SannyGrooves/impossible-os](https://github.com/SannyGrooves/impossible-os) | `a910e4378`, the PDF's commit |
| [SannyGrooves/ImpossibleSDK](https://github.com/SannyGrooves/ImpossibleSDK) | `f1ee894a`, newer than the PDF |
| [SannyGrooves/Nix-DAW](https://github.com/SannyGrooves/Nix-DAW) | `6aca0a67`; a copy of nixpkgs 27.05 (in development). No DAW-OS changes were found in it. The documents pin the older commit `23bf3288`, for [this reason](docs/02-kernel.md#updating-the-tree) |
