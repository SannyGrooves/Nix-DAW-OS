# Custom kernel development

The image uses the ordinary NixOS kernel plus configuration and one small module. Start there; rebuild the whole kernel only when a change needs it.

| Change | What gets compiled | Cost |
|---|---|---|
| Boot parameter, module to load | nothing | seconds |
| Out-of-tree module (`pkgs/kmod-nixdaw`) | your module | seconds to minutes |
| Config option or patch | the whole kernel and its modules | long |

## The four kernels

Set `kernel` in `profile.json`.

| Value | Kernel | Notes |
|---|---|---|
| `default` | 6.18 LTS (6.18.70 at the time of writing) | Downloaded ready-built. This is the tested one |
| `latest` | 7.3 | Downloaded ready-built. System definition checked, not booted |
| `zen` | 7.3, with the changes of the Zen project | Downloaded ready-built. No ZFS |
| `realtime` | 6.18 + `PREEMPT_RT` | Compiled on your machine. Config generated, **not compiled or booted** |

NixOS 26.11 no longer ships ready-made realtime kernels, so `realtime` builds one. Two limits found while preparing it:

- **No Intel `i915` graphics driver.** Linux cannot build `i915` with `PREEMPT_RT`. AMD (`amdgpu`) and the newer Intel `xe` driver stay. Check your graphics hardware before choosing it.
- Transparent huge pages and realtime group scheduling are switched off, because a realtime kernel does not allow them.

## Kernel settings already made

In `modules/kernel.nix`, `modules/impossible.nix` and `modules/performance.nix`:

| Setting | Why |
|---|---|
| `preempt=full` | Lets urgent work interrupt the kernel sooner (not needed with `realtime`) |
| `threadirqs` | Interrupt handlers run as threads that can be given priorities |
| `rcu_nocbs=all` | Deferred kernel clean-up runs in threads, not in soft interrupts |
| `ntsync` module | Windows-style synchronisation for Wine |
| `drm.panic_screen=qr_code` | A readable stop screen with a QR code, on display drivers that support it |
| `panic=30` | Reboot 30 seconds after a panic |

The low-latency settings and their reasons are in [`08-performance.md`](08-performance.md).

## Look at the configuration without building

```bash
nix build .#kernel-config -o kconfig
grep -E 'PREEMPT|NTSYNC|CONFIG_HZ=|DRM_PANIC' kconfig
```

## Work on the example module

```bash
nix develop .#kernel                 # compiler plus KDIR for the selected kernel
cd pkgs/kmod-nixdaw
make -C "$KDIR" M="$PWD" modules     # produces nixdaw.ko
make -C "$KDIR" M="$PWD" clean
```

The module adds `/proc/nixdaw`, which prints the kernel release, CPU count and whether the kernel is realtime. On a running image built from the same kernel:

```bash
sudo rmmod nixdaw && sudo insmod ./nixdaw.ko && cat /proc/nixdaw
```

A module only loads into the exact kernel it was built for. To add a second module, copy the folder, rename the source and `obj-m` line, and add it to `boot.extraModulePackages` and `boot.kernelModules`.

## Change the kernel's configuration

```nix
boot.kernelPatches = [ {
  name = "my-options";
  patch = null;
  structuredExtraConfig = with lib.kernel; {
    HZ_1000 = yes;
    SOME_DRIVER = module;
  };
} ];
```

Use `lib.mkForce` when NixOS already sets the option differently. The build stops with `error: unused option` when an option cannot apply (a dependency is missing). `option no` means "turn off if it exists".

## Patch the kernel source

```bash
src=$(nix build --no-link --print-out-paths \
      .#nixosConfigurations.installed.config.boot.kernelPackages.kernel.src)
mkdir -p ~/ksrc && tar -xf "$src" -C ~/ksrc && cd ~/ksrc/linux-*
git init -q && git add -A && git commit -qm base
# edit, then:
git diff > ~/Nix-DAW-OS/nixdaw/patches/kernel-my-change.patch
```

```nix
boot.kernelPatches = [ { name = "my-change"; patch = ../patches/kernel-my-change.patch; } ];
```

Then `git add patches` and rebuild. Kernel code and patches are **GPL-2.0**. Do not paste code from Impossible OS (GPL-3.0-only) into them.

## Boot, watch, break

`nix build .#iso-test` gives an ISO that prints the boot log to a serial port. `scripts/test-iso.sh --keep` boots it, runs the checks and leaves the VM running.

To see the stop screen, **in a throw-away VM only** (unsaved work is lost):

```bash
echo 1 | sudo tee /proc/sys/kernel/sysrq
echo c | sudo tee /proc/sysrq-trigger
```

The QR code holds the kernel log, and the machine reboots by itself 30 seconds later. After the reboot, the crash records kept by the firmware (pstore) are in `/var/lib/systemd/pstore/`. On the live stick that folder lives in memory, so copy what you need before you power off. All of this was tried in the emulator; real firmware may keep less.

## What belongs where

| Wanted | Right place |
|---|---|
| A driver for your audio or control hardware | Kernel module (or a USB program in user space) |
| Lower latency | Boot and runtime settings (`08-performance.md`), then PipeWire settings (`07-audio.md`) |
| Windows programs | Wine, not the kernel |
| Desktop look, taskbar, stop dialogs | Plasma, not the kernel |
| Impossible OS system calls | Run Impossible OS in a VM |
