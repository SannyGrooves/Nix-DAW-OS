# Architecture

This document places every part of the two PDFs in the new system. "Placed" means one of five things:

| Placement | Meaning |
| --- | --- |
| **Linux** | Linux already does this. Use it as it is. |
| **Configure** | Linux or NixOS can do it once a setting is changed. |
| **Module** | New kernel code in `impossible.ko`. |
| **User space** | A program or service outside the kernel. |
| **Drop** | It has no purpose on Linux. |

## The layers

```
 Programs      Windows and SDK .exe      EIF programs       Linux programs
                      |                       |                   |
 User space    Wine (ntdll, kernel32,     eif-run            libc, Qt, ...
               user32, gdi32, ...)            |                   |
                      |      \                |                   |
               desktop shell, impd (registry files, first boot), PipeWire
 ------------------------------------------------------------------------- ring 3
 Kernel        /dev/ntsync        /dev/impossible          system calls
               waits, mutexes,    objects, names, ALPC,    everything else
               events (Linux)     notifications, tokens
                                  (impossible.ko)
                         Linux 6.18: scheduler, memory, drivers, network
 -------------------------------------------------------------------------
 Boot          UEFI -> GRUB on the ISO, systemd-boot when installed
```

The largest change from Impossible OS is the desktop. There it is part of the kernel. Here it is an ordinary process, so a fault in the taskbar cannot stop the machine.

## Impossible OS, part by part

### Boot and platform (PDF sections 3 and 10)

| Impossible OS | Placement | On DAW-OS |
| --- | --- | --- |
| `BOOTX64.EFI`, boot menu | Linux | GRUB on the ISO, systemd-boot on an installed system |
| A/B slots, boot attempts, rollback | Configure | NixOS generations with `boot.loader.systemd-boot.bootCounting.enable`. A generation that fails to boot three times is skipped in favour of an older one |
| `boot_info`, four boot phases, AP start-up | Drop | Linux and systemd do this |
| BlackBox partition (`X:`) | Configure | `efi_pstore` keeps the crash record, and a FAT32 partition labelled `BLACKBOX` is mounted at `/blackbox` |
| ACPI, SMBIOS, UEFI variables, timers | Linux | |
| TPM measured boot, sealed secrets | Configure | systemd's TPM tools; disk unlock with `systemd-cryptenroll` |
| Secure Boot | Configure | On installed systems only at first. See [the kernel document](02-kernel.md#secure-boot) |
| Code integrity (`ci/`) | Configure | Module signatures, then IPE or IMA policies |
| SMEP, SMAP, UMIP, page-table isolation | Linux | Page-table isolation, inactive in Impossible OS, is available in the Linux build |

### Memory, processors and scheduling (sections 4 and 5)

| Impossible OS | Placement | On DAW-OS |
| --- | --- | --- |
| Physical, virtual and heap memory, TLB shootdown | Linux | |
| Swap (inactive there) | Linux | Swap file, or `zramSwap.enable` |
| `KUSER_SHARED_DATA` at `0x7FFE0000` | User space | Wine maps it |
| 40 priority levels, threads on CPU 0 only | Linux | Threads run on all processors. Mapping below |
| DPC, APC, IRQL | Drop | Kernel code uses Linux softirqs, work queues and `task_work`. Wine implements user APCs |
| Mutex, semaphore, event for programs | Linux | `ntsync` |

Windows priorities map to Linux as follows. Only audio threads get a real-time class, because one busy real-time thread can lock out everything else.

| Windows priority | Linux |
| --- | --- |
| 1 to 6 (idle, below normal) | nice 19 to 5 |
| 7 to 9 (normal) | nice 0 |
| 10 to 15 (above normal, high) | nice -5 to -15 |
| 16 to 31 (real-time), audio threads | `SCHED_FIFO` 10 to 80, through rtkit or the `audio` group |

### System calls and programs (section 6)

| Impossible OS | Placement | On DAW-OS |
| --- | --- | --- |
| `SYSCALL` with NT service numbers | Module | The numbers collide with Linux system calls, so they travel through one `ioctl` on `/dev/impossible`. The numbering is kept |
| `INT 0x80` with `SYS_` numbers 0 to 55 | Drop | On Linux this instruction means the 32-bit Linux interface |
| PE32+ loader | User space | Wine, started by `binfmt_misc` on the bytes `MZ` |
| EIF loader | User space | `eif-run`, started by `binfmt_misc` on the bytes `EIF!` |
| ELF programs of Impossible OS (`cmd.exe`, `setup.exe`) | User space | Must be recompiled. They look like Linux ELF files but expect other system calls |
| `pledge` and `unveil` | User space | A library over seccomp and Landlock |
| Per-process system call filter | Linux | seccomp |

### Executive services (section 7)

| Impossible OS | Placement | On DAW-OS |
| --- | --- | --- |
| Object Manager: types, handles, names | Module | `imp_ob` |
| ALPC ports | Module | `imp_alpc` |
| Notification facility (KNF) | Module | `imp_knf` |
| Tokens, SIDs, ACLs, integrity levels | Module | `imp_se`, applied to NT objects only. Linux files keep Linux permissions |
| Registry | User space first | Wine's registry, later `impd`. Parsing hive files inside the kernel would let a damaged file attack it |
| Job objects, quotas | Linux | cgroups, managed by systemd |
| Pipes, shared memory, signals | Linux | Named pipes: Wine first |
| Event tracing (ETW) | Linux | Tracepoints in `impossible.ko`, read with `perf` or `trace-cmd` |
| Structured exceptions, crash reports | User space | Wine and `systemd-coredump` |
| Lists, hash tables, AVL trees, work items | Drop | Linux has its own |

### Storage (section 8)

| Impossible OS | Placement | On DAW-OS |
| --- | --- | --- |
| VFS, GPT/MBR, FAT32 | Linux | |
| NTFS, read-only there | Linux | The `ntfs3` driver reads and writes |
| IXFS | User space | Mounted with FUSE, using the repository's own `tools/ixfs-mount`. It is for reading Impossible OS disks, not for the root file system: the Nix store needs symbolic links and Unix permissions |
| Snapshots, copy-on-write, checksums | Configure | btrfs root |
| Drive letters | User space | Wine's `dosdevices`: `C:` is the Wine prefix, `Z:` is `/`, `X:` is `/blackbox` |
| ATA, AHCI, NVMe, VirtIO, USB storage | Linux | |

### Network, graphics and desktop (section 9)

| Impossible OS | Placement | On DAW-OS |
| --- | --- | --- |
| RTL8139, Ethernet to DHCP; no TCP | Linux | Full network stack, NetworkManager |
| Framebuffer, no GPU driver | Linux | DRM drivers, Mesa, Vulkan |
| Compositor, acrylic, mica, shadows | User space | KWin and its blur effect |
| Window manager, taskbar, Start, terminal | User space | Plasma first, own shell later. See [the desktop document](05-desktop.md) |
| Accessibility tree | User space | AT-SPI |
| PS/2, USB HID, VirtIO input | Linux | |

## Impossible SDK, part by part

| SDK part | Placement | On DAW-OS |
| --- | --- | --- |
| The boundary, `abi/tiers.json` | User space | The acceptance list for Windows support. Every name must resolve and behave |
| Tiers 0 to 5 | User space | Wine's DLLs |
| Tier 6, Direct3D 11 | User space | DXVK over Vulkan |
| Tier 3, sound | User space | Wine's `winmm` over PipeWire |
| `src/`, the Windows layer | unchanged | Runs as it is under Wine |
| `ui/`, Impossible UI | User space | Also compiled as a Linux library for the desktop shell |
| `parts/` | User space | Compiled with the shell |
| Gates and toolchain | Build time | Used unchanged |

## Licences

Impossible OS is GPL-3.0-only. The Linux kernel is [GPL-2.0-only](https://docs.kernel.org/process/license-rules.html). The two cannot be combined in one work that is distributed, and a kernel module that uses kernel internals is normally treated as part of the kernel.

| Code | Can go into `impossible.ko` | Can go into user space |
| --- | --- | --- |
| Impossible OS kernel source, headers, `tokens.json` | **No**, unless every copyright holder agrees to GPL-2.0 | Yes, the result is GPL-3.0 |
| Impossible SDK (MIT) | Yes, with its notice | Yes |
| New code written for DAW-OS | Yes, as GPL-2.0-only | Yes |

`impossible.ko` is therefore written new from documented behaviour. The upstream author, rizonesoft, can grant permission for specific files, and that is worth asking about before a large module is started. This is a technical reading of the licences, not legal advice.

Microsoft's name, logos, Segoe fonts, icons and wallpapers are not used. The desktop uses Selawik, Cascadia Code and the repositories' own icons and wallpapers.

## Where the PDFs are already out of date

- The SDK repository has moved past the PDF's commit. `abi/engine.json` now lists 26 functions; the PDF counts 20.
- The PDF says nothing of the SDK compiles in the OS build. The fork's notes now report that all 11 portable parts compile with the OS flags, on the branch `claude/sdk-bridge`.
