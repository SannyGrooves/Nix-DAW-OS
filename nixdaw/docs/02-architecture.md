# Impossible OS and Impossible SDK on NixOS: what maps to what

Sources for the two designs: *Impossible OS System Architecture* (commit `a910e4378`) and *Impossible SDK System Architecture* (commit `3ab4f3cf`), both dated 21 December 2026.

## What "implement it in the kernel" can and cannot mean

| Fact | Consequence |
|---|---|
| Impossible OS is a separate 64-bit kernel with its own loader, drivers and desktop | It cannot run "on top of" Linux. To run it, use a virtual machine |
| Impossible OS is **GPL-3.0-only**; Linux is **GPL-2.0-only** | Its code cannot be copied into the Linux kernel. Only ideas carry over |
| Most of what it builds into the kernel already exists in Linux or in Linux user space | The work is mostly configuration, not new kernel code |
| Impossible SDK is a user-space library for Windows `.exe` programs (MIT) | It has no kernel part. On NixOS it runs through Wine, which uses the kernel's `ntsync` driver |

So this project implements the two architectures as a NixOS system: kernel settings and one example module, plus user-space parts (Wine, the desktop, the ISO tooling).

## Layer by layer

```
Impossible OS                          This NixOS image
-------------------------------------  --------------------------------------------
Desktop: compositor, taskbar, Start    GNOME 51, KDE Plasma 6 (Wayland) or XFCE (X11), user space
Programs: PE32+ / ELF / EIF loaders    Wine 11 for .exe; native ELF; rest in a VM
Executive: objects, registry, IPC      Linux VFS/fds, cgroups, D-Bus, /etc + Nix
NT system calls (SSDT)                 Linux system calls; Wine's ntdll in user space
Scheduler, memory, drivers, network    The Linux kernel
NT sync objects                        /dev/ntsync
Bootloader with A/B slots              systemd-boot entries with boot counting
UEFI firmware                          UEFI firmware
```

## Impossible OS, section by section

Status words: **Tested** = checked in the emulated boot of the ISO. **Set** = configured here, behaviour not tested. **Built in** = Linux or NixOS already does it. **VM** = only by running Impossible OS itself. **Not done** = needs work.

| Impossible OS (PDF section) | On NixOS | Where in this project | Status |
|---|---|---|---|
| UEFI bootloader, boot menu (3.1) | NixOS ISO loader; systemd-boot when installed | `hosts/installed.nix` | ISO and installed system start through UEFI and BIOS in an emulator |
| A/B slots and rollback (3.1, 8.1) | NixOS generations + systemd-boot boot counting | `hosts/installed.nix` | Tested in an emulator (UEFI) |
| Measured boot, TPM, Secure Boot (10) | Would need signed boot (for example lanzaboote) | – | Not done. The ISO is unsigned |
| Four-phase start-up (3.2) | Linux initcalls, initrd, systemd | – | Built in |
| Memory manager (4) | Linux memory management | – | Built in |
| 40-level scheduler, threads on CPU 0 only (5) | Linux scheduler on every CPU, realtime classes, `preempt=full` | `modules/performance.nix` | Tested (default kernel) |
| Realtime behaviour | Optional `PREEMPT_RT` kernel | `"kernel": "realtime"` | Config generated; kernel **not compiled** |
| DPC, APC, IRQL (5) | Softirqs and threaded interrupts (`threadirqs`), see `08-performance.md` | `modules/performance.nix` | Set |
| Mutex, semaphore, event objects (5, 7) | `ntsync` driver | `modules/kernel.nix` | Tested: Wine holds it open |
| Object Manager, handles (7) | File descriptors, `/proc`, `/sys` | – | Built in |
| Registry (7) | NixOS modules and `/etc`; Wine's registry for Windows programs | `modules/*.nix` | Built in |
| SIDs, ACLs, integrity levels (7) | Users, groups, POSIX ACLs (not the same model) | – | Built in |
| Pipes, shared memory, ALPC (7) | Pipes, shared memory, D-Bus | – | Built in |
| Job objects, quotas (7) | cgroups + `systemd-oomd` | `modules/impossible.nix` | Set |
| `Nt*` system calls (6) | Linux calls; Wine provides the NT calls Windows programs use | `modules/windows.nix` | Tested through Wine |
| `INT 0x80` calls 0–55 (6) | Not compatible with Linux | `pkgs/impossible-vm.nix` | VM |
| PE32+ loader (6) | Wine, registered with `binfmt_misc` | `modules/windows.nix` | Tested |
| IXFS file system (8) | No Linux driver | – | VM |
| FAT32, NTFS (8) | Linux drivers (NTFS can also write) | – | Built in |
| BlackBox partition: logs, crashes (8.1) | Persistent journal and pstore | `modules/impossible.nix` | Set. A live session keeps logs in RAM only |
| Stop screen | DRM panic screen with a QR code | `modules/impossible.nix` | See `03-kernel.md` |
| Watchdog (10) | systemd hardware watchdog | `modules/impossible.nix` | Set |
| Crash reports (7) | `systemd-coredump` | – | Built in |
| Event tracing (7) | tracefs, perf, eBPF | – | Built in |
| Drivers, one network card, no TCP (9) | Linux drivers and full network stack | – | Built in |
| Compositor in ring 0, acrylic, mica (9.3) | KWin in user space, with blur. No Mica | `modules/desktop.nix` | Desktop tested |
| Taskbar and Start (9.3) | Plasma panel | `pkgs/win11-look` | Tested |
| ISO Studio (11) | A builder tool over `profile.json` | [`../features.md`](../features.md) | Not built; specified |

## Impossible SDK, layer by layer

| SDK part | On NixOS | Status |
|---|---|---|
| Your program (`.exe`, no C runtime) | Runs under Wine 11 | Console, C++ and window samples run |
| Impossible UI (portable C, draws its own pixels) | Runs unchanged inside the `.exe` | Button, switch, text box and list draw, after the font change in `05` |
| Windows layer (`src/`) | Wine's `kernel32`, `user32`, `gdi32` and friends | One function missing (below) |
| Boundary file `abi/tiers.json` | Compare it with Wine before adding functions | Checked, see below |
| Toolchain (pinned llvm-mingw) | Build in WSL Ubuntu, then put the `.exe` in `payload/` | Build path tested on Ubuntu |

### The seven tiers against Wine 11.0

Each name in `tiers.json` (imported or looked up at run time) was compared with the export lists in Wine 11.0's source. "Exported" means Wine has the function, not that it behaves exactly like Windows.

| Tier | What it adds | Names | Missing in Wine | SDK code exists |
|---|---|---|---|---|
| 0 | Console, files, memory, threads | 68 | `SystemTimeToTzSpecificLocalTimeEx` | yes |
| 1 | Windows, input, bitmaps | 76 | `UiaDisconnectAllProviders` | yes |
| 2 | Clipboard, documents | 21 | none | clipboard only |
| 3 | Sound | 13 | none | no |
| 4 | Network | 22 | none | no |
| 5 | Other windows, devices | 31 | none | run-time lookups only |
| 6 | Direct3D 11 (plus 57 COM methods, not checked) | 4 | none | yes; not tested here |

What the two gaps do:

- **Local time.** `im_local_time()` makes an SDK program stop with "unimplemented function" on Wine. This was reproduced, and `patches/impossiblesdk-wine.patch` fixes it (tested).
- **Screen readers.** The SDK turns its whole UI Automation bridge off if any of its functions is absent, so on Wine the bridge is inactive.

Tier 5 note: a Windows program under Wine sees other Wine windows, not native Linux windows. Do not expect desktop automation of Linux programs from it.

## Running the real Impossible OS

Build its image in WSL as its own repository describes, then:

```bash
nix run .#impossible-vm -- path/to/impossible-os.iso
```

The VM does not write to the image (`snapshot=on`). This starter was tried with the OS's `system-disk.img`, which booted to its `C:\>` prompt.

## Work that would go further, in order

1. Apply the SDK patch upstream so programs behave on Wine and on Windows alike.
2. Add `SystemTimeToTzSpecificLocalTimeEx` to Wine (or keep the SDK patch).
3. Signed boot and TPM measurement for installed systems.
4. A Linux (FUSE) read-only driver for IXFS, written under a licence compatible with the source you reuse.
5. A Linux host layer for Impossible UI (`ui/host.h`), so it can draw natively without Wine. This is a new SDK back end, not a kernel task.
