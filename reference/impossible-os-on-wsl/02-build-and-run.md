# 2. Build and run the OS

## First build

```bash
cd ~/impossible/impossible-os
bash scripts/setup.sh
```

The script installs the packages (it asks for your password), checks tool versions and does a clean build. It took about 7 minutes on 2 cores. It should end with `Setup complete! Build verified.`

The build uses clang-19, ld.lld-19 and NASM. You do not need to build a cross-compiler.

## Everyday commands

| Command | What it does |
| --- | --- |
| `bash scripts/build.sh` | Rebuild only what changed |
| `bash scripts/build.sh clean` | Delete `build/` and rebuild everything (about 6 minutes on 2 cores) |
| `bash scripts/build.sh iso` | Build, then make a bootable ISO |
| `bash scripts/setup.sh --verify` | Check the tools without installing anything |
| `tail -1 build/build.log` | Shows `=== BUILD OK ===` or `=== BUILD FAILED ===` |

## What the build produces

| File | What it is |
| --- | --- |
| `build/system-disk.img` | The bootable disk, 768 MiB (EFI, log partition, two system slots, recovery) |
| `build/kernel.exe` | The kernel with debug symbols (an ELF file, despite the name) |
| `build/kernel.map` | Symbol addresses |
| `build/impossible-os.iso` | Only after `build.sh iso` |

## Boot it

```bash
bash scripts/run-qemu.sh
```

On Windows 11 the QEMU window appears on your desktop. The boot log prints in the terminal. `Ctrl+C` there stops the machine.

| Option | Effect |
| --- | --- |
| `--headless` | No window, log only |
| `--single-cpu` | One CPU, useful when hunting multi-CPU bugs |
| `--debug` | Pause at start and wait for the debugger |

The script uses KVM when it can and says which it chose. `bash scripts/build.sh run` also builds and boots, but its Makefile target does **not** turn KVM on, so prefer `run-qemu.sh`. (The project's machine guide says otherwise.)

> **Stuck at "Start PXE over IPv4"?** After running `scripts/test.sh`, the saved firmware settings make the next boot try the network first. Fix:
> ```bash
> rm -f build/OVMF_VARS_4M.fd
> ```

## ISO

```bash
bash scripts/build.sh iso
bash scripts/make-iso.sh --no-build --boot-test    # optional: boots it as CD and as disk
cp build/impossible-os.iso /mnt/c/Users/<your Windows name>/Downloads/
```

Both boot tests passed. A virtual machine on Windows must use **UEFI/EFI** firmware; there is no legacy BIOS boot. Booting the ISO in a Windows virtual machine was not tried; see `docs/getting-started/virtualbox.md` in the repository.

## Problems

| What you see | What to do |
| --- | --- |
| `another run is using ... system-disk.img (.boot-conf.lock)` | A QEMU is still running. Close it, then try again |
| Network boot (PXE) instead of the OS | `rm -f build/OVMF_VARS_4M.fd` |
| Firmware file not found | Use the repository's scripts. Older guides point to `OVMF_CODE.fd`, which current Ubuntu does not ship |
| Odd build errors after switching branches | `BUILD_NO_CCACHE=1 bash scripts/build.sh clean` |
| `git status` shows `docs/test-coverage/` changed | The build rewrites those files. See [03](03-test-and-debug.md#before-you-commit) |

Next: [03-test-and-debug.md](03-test-and-debug.md)
