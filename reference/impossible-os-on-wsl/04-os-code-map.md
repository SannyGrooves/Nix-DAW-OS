# 4. OS code map

Impossible OS is a 64-bit x86 system that boots only through UEFI. The kernel is monolithic: drivers, file systems, network, window manager and desktop all run in kernel mode inside `kernel.exe`.

## "I want to change..."

| Part | Where |
| --- | --- |
| Bootloader, boot menu, A/B slots | `src/boot/uefi/` |
| Start-up order | `src/kernel/main.c`, `src/kernel/main/` |
| Memory | `src/kernel/mm/` |
| Scheduler, threads, locks, system call entry | `src/kernel/sched/` |
| Native `Nt*` system calls | `src/kernel/nt/` |
| Program loading | `src/kernel/exec.c`, `elf*.c`, `pe*.c`, `eif*.c` |
| Object manager | `src/kernel/ob/` |
| Registry | `src/kernel/registry*.c` |
| Security, IPC | `src/kernel/security/`, `src/kernel/ipc/` |
| Drivers | `src/kernel/drivers/` |
| File systems, partitions | `src/kernel/fs/` |
| Network | `src/kernel/net/` |
| 2D graphics | `src/kernel/gfx/` |
| Window manager, desktop, terminal, controls | `src/desktop/` |
| Command shell and other user programs | `user/` |
| Fonts, icons, wallpaper, `boot.conf` | `resources/` |
| Build and test scripts | `scripts/`, `tools/`, `Makefile` |

## Start-up order

| Step | Does | Main file |
| --- | --- | --- |
| Bootloader | Loads the kernel, sets up page tables, jumps to it | `src/boot/uefi/bootx64.c` |
| Phase 0 | Serial, memory managers, CPU protections (interrupts off) | `main/boot_hw.c` |
| Phase 1 | Interrupt tables, APIC, display, timers | `main/boot_interrupts.c` |
| Phase 2 | PCI, other CPUs, disks, VFS, objects, registry | `main/boot_storage.c` |
| Phase 3 | Scheduler, system calls, loaders, desktop, `cmd.exe` | `main/boot_desktop.c` |

The `main/` paths are under `src/kernel/`.

## How programs call the kernel

| Route | Used by |
| --- | --- |
| `INT 0x80`, numbers 0 to 55 | The OS's own C library in `user/lib` |
| `SYSCALL` through a service table | Native `Nt*` calls, partly implemented |
| Windows DLL imports | Names are looked up, but **calls do not work yet** |

The shipped `.exe` programs are ELF files. The loader also reads Windows PE and the project's own EIF format.

## Current limits

Check these before you build on a feature. They come from reading the code, and the project's README claims more in places.

| Area | Limit |
| --- | --- |
| Processors | Other CPUs start, but threads run on CPU 0 only |
| Swap | Code exists; only a test switches it on |
| NTFS | Read-only |
| Network | No TCP, sockets or DNS lookup. One network card driver (RTL8139) |
| System calls | Many numbers return "not implemented"; legacy LPC is all stubs, ALPC is partial |
| Windows programs | No `kernel32` or `ntdll` code for programs to call |
| Kernel page-table isolation | Code present, never enabled |
| Libraries | Mbed TLS and miniz are in the tree but not built in |
| ACPI | The ACPICA interpreter is left out of the default test build |

Next: [05-sdk.md](05-sdk.md)
