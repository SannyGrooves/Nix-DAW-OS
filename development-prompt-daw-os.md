# DAW-OS development prompt: the whole design

> This is the plan for the larger system in `docs/`, including the Windows NT layer. To build the ISO builder app for the working version in `nixdaw/`, use [development-prompt.md](development-prompt.md) instead.

This file instructs an AI coding agent, such as Cline or Claude Code, to build DAW-OS in phases.

**How to use it:** open the DAW-OS folder in the agent and send: *"Read development-prompt-daw-os.md and do phase 1."* When its checks pass, ask for the next phase. Start a new conversation for each phase, because everything the agent needs is in the files.

---

## Instructions for the agent

You are building **DAW-OS**, a NixOS system for music production with a Windows 11 style desktop and a Windows NT layer. Work on one phase at a time, in order, and stop at the end of each phase.

### Read first

| File | For |
| --- | --- |
| `README.md` | Design decisions and what was tested |
| `docs/01-architecture.md` to `docs/07-roadmap.md` | Design and code of each part |
| `features.md` | Specification of the ISO builder tool |
| This file | Order of work, and the audio, performance and hardware requirements |

Where this file and a document differ, this file wins. It replaces `modules/audio.nix`, `modules/default.nix` and the `checks` part of `flake.nix` in the documents.

### Rules

1. **Source of packages.** `NixOS-repo-copy/Nix-DAW-master` is a local copy of nixpkgs. Read it there instead of downloading from GitHub. `NixOS-repo-copy/nixos-hardware-master` has settings for specific computers. Never change either copy, and never commit `NixOS-repo-copy/`.
2. **Build in WSL**, in `~/daw-os`, not under `/mnt/c`. Copy finished files back to the Windows folder.
3. **Never guess a NixOS option.** Search for it in `NixOS-repo-copy/Nix-DAW-master/nixos/modules` first.
4. **Look before building.** Run `nix build ... --dry-run`. If a kernel or browser would be compiled unexpectedly, stop and say so.
5. **Prove it.** A task is done when its check has run and passed. Report what failed or was skipped. Never weaken a check to make it pass.
6. **Licences.** Do not copy Impossible OS source (GPL-3.0) into `impossible.ko` (GPL-2.0). Do not use Microsoft fonts, icons, logos or wallpapers.
7. **Ask before** erasing a disk, writing to USB, deleting files you did not make, or publishing anything other than commits to Nix-DAW-OS.
8. **Commit** after each finished task with a message that says what changed. Push at the end of a phase.
9. Keep `docs/` correct. When the code differs from a document, change the document in the same commit.

### Report at the end of each phase

What works, with the command that proves it; what does not work; what you decided yourself; and what the next phase needs.

---

## Requirements for music production

| # | Requirement | How it is met | Phase |
| :-: | --- | --- | :-: |
| 1 | Low-latency audio kernel | Full preemption on the cached kernel, and a `PREEMPT_RT` kernel as second choice | 2, 3 |
| 2 | Low DPC latency | Linux has no DPCs. The equivalent is interrupt and scheduling delay, measured with `cyclictest` and `timerlat` | 2, 3 |
| 3 | IRQ thread optimisation | `threadirqs`, with sound at priority 90 and USB and FireWire at 89 | 2 |
| 4 | Maximum performance mode | `performance` governor, no PCIe power saving, no watchdog interrupt | 2 |
| 5 | Disable C-states | Limit to C1 by default. Full removal with `idle=poll` is a separate switch | 2 |
| 6 | Disable USB suspend | `usbcore.autosuspend=-1` | 2 |
| 7 | JACK audio | PipeWire's JACK by default, or a real `jack2` server | 2 |
| 8 | ALSA support | ALSA drivers, tools and 32-bit support | 2 |
| 9 | FFmpeg codecs | `ffmpeg-full` and the GStreamer plug-ins | 2 |
| 10 | Wide and legacy hardware support | All drivers and firmware, BIOS start, legacy GPU options | 4 |

**Why C1 and not zero.** With `idle=poll` every core runs at full load all the time. It gets hot, which can lower the turbo speed that audio plug-ins need. The kernel's [real-time guide](https://docs.kernel.org/core-api/real-time/kernel-configuration.html) also advises limiting idle states instead of removing them. Use `idlePolling` only when a measurement shows that it helps.

**Not enabled on purpose:** `nohz_full`, which the same guide reserves for computing on isolated cores, and `mitigations=off`, which removes protection against CPU attacks. The second is available as a switch.

### Latency targets

| Measurement | Cached kernel | Real-time kernel |
| --- | --- | --- |
| `cyclictest` worst case, 30 minutes under load | under 500 µs | under 100 µs |
| Buffer without dropouts for 30 minutes | 128 frames at 48 kHz | 64 frames at 48 kHz |

These are goals for ordinary desktop hardware, not measured results. Some computers miss them because of their firmware, which no kernel setting can fix.

---

## Phase 1: Repository

**Goal:** the tested code from the documents exists as real files and builds.

1. Prepare WSL as described in `docs/06-iso-builder.md`. Copy the package source out of the Windows drive once:

   ```bash
   rsync -a /mnt/c/Users/LLM/Documents/Cline/Projects/linux/DAW-OS/NixOS-repo-copy/Nix-DAW-master/ ~/nix-daw-src/
   ```

2. Clone Nix-DAW-OS to `~/daw-os`. Add `NixOS-repo-copy/`, `result*`, `driver`, `vars.fd` and `out/` to `.gitignore`.
3. Create every file whose code is in `docs/`. The first line of each block names its path.
4. Choose the package source:

   | Source | Command option | Use |
   | --- | --- | --- |
   | Pinned commit | none | Default. One download from GitHub, then stored. Ready-made packages |
   | Local copy | `--override-input nixpkgs path:$HOME/nix-daw-src` | No GitHub download, but this newer copy had to compile Firefox |

   Ready-made packages come from `cache.nixos.org`, not GitHub, so they do not count toward GitHub's limits.

5. Build with `desktop` set to `false` and `packages` empty, then boot the ISO in QEMU.
6. Add a GitHub Actions workflow that evaluates the flake and builds `impossible-kmod` on each push.

**Done when:** the ISO boots, `imp-selftest` prints `ok`, the `nt-layer` check passes, and `git status` does not list `NixOS-repo-copy`.

## Phase 2: Audio and performance

**Goal:** requirements 1 to 9 work on the cached kernel.

1. Replace `modules/audio.nix` and add `modules/performance.nix` and `tests/low-latency.nix` from the [appendix](#appendix-code).
2. Import the new module in `modules/default.nix`, and add `low-latency` to `checks` in `flake.nix`.
3. In `modules/iso.nix`, add the live user to the groups `pipewire` and `jackaudio`.
4. Add to `modules/profile.nix`: `nixos.rate`, `nixos.audio_server` (`pipewire` or `jack2`) and `nixos.performance` (`balanced` or `maximum`).
5. Run the check, and correct the thread names in `dawos-irq-priorities` if the test's process list shows different ones.
6. Test each path: a native ALSA program, a JACK program through `pw-jack`, a PulseAudio program, a Windows program with `wineasio`, and a Windows plug-in with `yabridge`.
7. Write `scripts/latency-report.sh`. It records the kernel, boot parameters, governor, C-states, interrupt priorities, `cyclictest` under load with `stress-ng`, and PipeWire errors.

**Done when:** the `low-latency` check passes, all five programs play sound, and the report runs on a real computer.

## Phase 3: Real-time kernel

**Goal:** a `PREEMPT_RT` kernel that can be chosen at boot and is proven better before it becomes the default.

1. Add these to the `realtime` flavour in `modules/kernel.nix`:

   ```nix
   OSNOISE_TRACER = yes;
   TIMERLAT_TRACER = yes;
   HWLAT_TRACER = yes;
   ```

2. Offer both kernels in the boot menu, with a NixOS `specialisation` named `realtime`.
3. Build it once. It takes an hour or more on a small machine. Store the result in a binary cache, so that other machines do not compile it.
4. Check that `impossible.ko` and `ntsync` load, with no warnings in `dmesg`.
5. Test Intel and AMD graphics. Check NVIDIA's own driver separately, because it may refuse this kernel.
6. Run `latency-report.sh` on both kernels, on the same computer with the same load.

**Done when:** both kernels boot from one ISO and the two reports are in `docs/latency/`. Make `realtime` the default only if its worst case is clearly better and nothing else broke.

## Phase 4: Hardware support

**Goal:** the ISO starts on old and new computers.

1. Add `modules/hardware.nix` from the appendix. It makes the ISO start through BIOS as well as UEFI.
2. Limits to state in the documentation: a 64-bit processor is required, and 4 GB of memory is the practical minimum for the desktop.
3. Offer the legacy NVIDIA drivers as a profile choice: 580, 535, 470, 390 and 340 exist in the package source. They are unfree and may not compile on every kernel. `nouveau` stays the default.
4. Import settings for known computers from `nixos-hardware`, chosen in the profile.
5. Test old sound hardware by driver, using the table below.
6. Add a "Safe graphics" boot entry with `nomodeset`.

| Sound hardware | State in the 6.18 configuration |
| --- | --- |
| Intel HDA, AC'97, USB audio | built |
| Sound Blaster Live, Audigy, X-Fi; ESS, C-Media, Trident, Yamaha PCI | built |
| RME Hammerfall and HDSP, M-Audio (ICE1712, ICE1724), Echo, Digigram, AudioScience | built |
| FireWire: BeBoB, DICE, Fireworks, OXFW, MOTU, RME Fireface, Tascam, Digi 00x | built. FFADO is included for others |
| ISA cards | not built. Not planned |

FireWire support in Linux has an [announced end in 2029](https://www.tomshardware.com/news/linux-to-support-firewire-until-2029), so do not base new work on it.

**Done when:** the ISO boots in QEMU with both BIOS and UEFI, and on at least one computer older than ten years and one recent one. Keep a list of tested hardware in `docs/hardware.md`.

## Phase 5: Desktop ISO

**Goal:** a complete ISO to make music with.

1. Build the default profile with Plasma.
2. Include Ardour, Carla, qpwgraph, `yabridge` and a set of free plug-ins: Surge XT, LSP, x42, Calf and Dragonfly Reverb.
3. Leave REAPER and Bitwig out of a shared ISO. Offer them as a choice after installation.
4. Make the audio settings reachable from the desktop: buffer, sample rate, audio server and performance mode.

**Done when:** a real computer records and plays eight tracks for 30 minutes at 128 frames without a dropout, and sleep, network and graphics work.

## Phase 6: Windows 11 look

Follow `docs/05-desktop.md`, stage A: the theme generator, launcher, quick settings and snap flyout.

**Done when:** the taskbar, title bars and menus match the design at 100%, 150% and 200%, and opening Start causes no dropout at 128 frames.

## Phase 7: ISO builder tool

Build version 1 of `features.md`, starting from ISO Studio. Add an **Audio and performance** page with the settings of phases 2 to 4. Each setting states its cost, for example "uses more power" or "compiles a kernel".

**Done when:** the acceptance test in `features.md` passes.

## Phase 8: Installer and updates

Follow milestone 7 in `docs/07-roadmap.md`: disk installer, return to the previous version after a failed update, and Secure Boot. Never preselect a disk. Test only on virtual disks until the user names a real one.

**Done when:** an installed system keeps its audio settings, survives a deliberately broken update, and starts with Secure Boot on.

## Phase 9: NT layer

Follow `docs/03-nt-layer.md` in this order: objects, security, names, notifications, EIF programs, then ALPC. Run each part in the `debug` flavour first.

**Done when:** milestone 6 in `docs/07-roadmap.md` is met, and `latency-report.sh` shows no worse result with the module loaded.

## Phase 10: Release

1. Run every check and both latency reports again on the final commit.
2. Write the release notes with tested hardware and known problems.
3. Check the licence of everything on the ISO, and include the source offer.
4. Export the ISO with its SHA-256 checksum. Publish only after the user agrees.

---

## Appendix: code

State of this code: the ISO configuration evaluates with these modules, with PipeWire and with `jack2`, and the real-time kernel's configuration generates with the three extra tracers. **It has not been run yet.** The first run of `low-latency` in phase 2 is its first real test.

```nix
# file: modules/audio.nix
{ config, lib, pkgs, ... }:
let
  cfg = config.dawos.audio;
in
{
  options.dawos.audio = {
    server = lib.mkOption {
      type = lib.types.enum [ "pipewire" "jack2" ];
      default = "pipewire";
      description = "Who owns the sound card. JACK programs work with both.";
    };
    jackDevice = lib.mkOption {
      type = lib.types.str;
      default = "hw:0";
      description = "ALSA device for the jack2 server.";
    };
    quantum = lib.mkOption {
      type = lib.types.ints.between 16 8192;
      default = 128;
      description = "Buffer size in frames.";
    };
    rate = lib.mkOption {
      type = lib.types.ints.positive;
      default = 48000;
      description = "Sample rate in hertz.";
    };
  };

  config = lib.mkMerge [
    {
      security.rtkit.enable = true;
      hardware.alsa.enablePersistence = true;     # keep mixer levels
      environment.systemPackages = with pkgs; [
        alsa-utils alsa-tools                     # ALSA
        qpwgraph jack-example-tools a2jmidid      # JACK
        ffado                                     # older FireWire interfaces
        ffmpeg-full                               # codecs
        gst_all_1.gst-plugins-good gst_all_1.gst-plugins-bad
        gst_all_1.gst-plugins-ugly gst_all_1.gst-libav
      ];
      security.pam.loginLimits = [
        { domain = "@audio"; type = "-"; item = "rtprio"; value = "95"; }
        { domain = "@audio"; type = "-"; item = "memlock"; value = "unlimited"; }
        { domain = "@audio"; type = "-"; item = "nice"; value = "-19"; }
      ];
    }

    (lib.mkIf (cfg.server == "pipewire") {
      services.pipewire = {
        enable = true;
        alsa.enable = true;
        alsa.support32Bit = true;
        pulse.enable = true;
        extraConfig.pipewire."92-dawos"."context.properties" = {
          "default.clock.rate" = cfg.rate;
          "default.clock.allowed-rates" = [ 44100 48000 88200 96000 176400 192000 ];
          "default.clock.quantum" = cfg.quantum;
          "default.clock.min-quantum" = 16;
          "default.clock.max-quantum" = 2048;
        };
      };
      # JACK programs start with: pw-jack <program>
      environment.systemPackages = [ pkgs.pipewire.jack ];
    })

    (lib.mkIf (cfg.server == "jack2") {
      services.pipewire.enable = false;
      services.pulseaudio.enable = false;
      services.jack.jackd = {
        enable = true;
        extraOptions = [
          "-R" "-P80" "-dalsa" "-d${cfg.jackDevice}"
          "-r${toString cfg.rate}" "-p${toString cfg.quantum}" "-n2"
        ];
      };
    })
  ];
}
```

```nix
# file: modules/performance.nix
{ config, lib, pkgs, ... }:
let
  cfg = config.dawos.performance;
  maximum = cfg.mode == "maximum";

  # Sound card interrupts first, then the buses audio interfaces sit on.
  # PipeWire's own real-time thread uses 88, so both must be above it.
  irqPriorities = pkgs.writeShellApplication {
    name = "dawos-irq-priorities";
    runtimeInputs = [ pkgs.util-linux pkgs.procps ];
    text = ''
      ps -eo pid=,comm= | while read -r pid name; do
        case "$name" in
          irq/*-snd*)                            prio=90 ;;
          irq/*-xhci*|irq/*-ehci*|irq/*-ohci*)   prio=89 ;;
          irq/*-uhci*|irq/*-firewire*)           prio=89 ;;
          *) continue ;;
        esac
        # The thread may have ended since ps listed it.
        chrt --fifo --pid "$prio" "$pid" || true
      done
    '';
  };
in
{
  options.dawos.performance = {
    mode = lib.mkOption {
      type = lib.types.enum [ "balanced" "maximum" ];
      default = "maximum";
      description = "maximum trades power and heat for steady latency.";
    };
    idlePolling = lib.mkEnableOption ''
      idle=poll: no C-state at all, not even C1. Every core runs hot all the
      time, which can lower turbo speed. Never use it on a laptop'';
    disableMitigations = lib.mkEnableOption ''
      mitigations=off: removes protection against CPU attacks such as
      Spectre. Only for a machine that never goes online'';
  };

  config = lib.mkMerge [
    {
      systemd.services.dawos-irq-priorities = {
        description = "Real-time priorities for audio interrupt threads";
        wantedBy = [ "multi-user.target" ];
        after = [ "systemd-udev-settle.service" "sound.target" ];
        serviceConfig = {
          Type = "oneshot";
          ExecStart = lib.getExe irqPriorities;
        };
      };
      # Run again when a sound card is plugged in.
      services.udev.extraRules = ''
        ACTION=="add", SUBSYSTEM=="sound", KERNEL=="card*", TAG+="systemd", ENV{SYSTEMD_WANTS}+="dawos-irq-priorities.service"
      '';
      boot.kernel.sysctl."vm.swappiness" = 10;
      environment.systemPackages = [ pkgs.rt-tests ];  # cyclictest
    }

    (lib.mkIf maximum {
      powerManagement.cpuFreqGovernor = "performance";
      boot.kernelParams = [
        "intel_idle.max_cstate=1"           # Intel: no idle state below C1
        "processor.max_cstate=1"            # AMD and older machines
        "usbcore.autosuspend=-1"            # USB devices never sleep
        "pcie_aspm.policy=performance"      # no PCIe link power saving
        "workqueue.power_efficient=0"
        "nmi_watchdog=0"                    # no periodic watchdog interrupt
        "skew_tick=1"                       # cores do not tick together
      ];
      boot.extraModprobeConfig = ''
        options snd_hda_intel power_save=0 power_save_controller=N
        options snd_ac97_codec power_save=0
      '';
    })

    (lib.mkIf cfg.idlePolling { boot.kernelParams = [ "idle=poll" ]; })
    (lib.mkIf cfg.disableMitigations { boot.kernelParams = [ "mitigations=off" ]; })
  ];
}
```

```nix
# file: modules/hardware.nix
{ lib, ... }:
{
  # Storage, USB and network drivers for old and new machines in the initrd.
  hardware.enableAllHardware = true;
  hardware.enableRedistributableFirmware = true;
  hardware.cpu.intel.updateMicrocode = lib.mkDefault true;
  hardware.cpu.amd.updateMicrocode = lib.mkDefault true;
  hardware.graphics = {
    enable = true;
    enable32Bit = true;
  };
  services.fwupd.enable = lib.mkDefault true;

  # Older PCs have no UEFI, so the ISO starts through BIOS as well.
  image.modules.iso.isoImage.makeBiosBootable = lib.mkForce true;
}
```

```nix
# file: tests/low-latency.nix
{ ... }:
{
  name = "dawos-low-latency";
  nodes.machine = { ... }: {
    imports = [ ../modules/kernel.nix ../modules/audio.nix ../modules/performance.nix ];
    virtualisation.qemu.options = [ "-device intel-hda" "-device hda-duplex" "-device qemu-xhci" ];
    boot.kernelModules = [ "snd_hda_intel" "xhci_pci" ];
  };
  testScript = ''
    machine.wait_for_unit("multi-user.target")
    for word in ["preempt=full", "threadirqs", "intel_idle.max_cstate=1", "usbcore.autosuspend=-1"]:
        machine.succeed(f"grep -wF -- '{word}' /proc/cmdline")
    machine.succeed("test $(cat /sys/module/usbcore/parameters/autosuspend) = -1")
    machine.succeed("test $(cat /sys/module/snd_hda_intel/parameters/power_save) = 0")
    machine.wait_until_succeeds("grep -q . /proc/asound/cards && aplay -l | grep -q card")
    machine.succeed("systemctl restart dawos-irq-priorities")
    print(machine.succeed("ps -eo cls,rtprio,comm | grep irq/"))
    machine.succeed("ps -eo cls,rtprio,comm | grep -E 'FF +90 irq/.*snd'")
    machine.succeed("ps -eo cls,rtprio,comm | grep -E 'FF +89 irq/.*xhci'")
    machine.succeed("ffmpeg -hide_banner -encoders | grep -q libmp3lame")
    print(machine.succeed("cyclictest --mlockall --priority=80 --interval=1000 --loops=2000 --quiet"))
  '';
}
```

Imports in `modules/default.nix`:

```nix
imports = [
  ./branding.nix
  ./profile.nix
  ./kernel.nix
  ./nt.nix
  ./audio.nix
  ./performance.nix
  ./hardware.nix
  ./desktop.nix
  ./blackbox.nix
  ./iso.nix
];
```

Checks in `flake.nix`:

```nix
checks.${system} = {
  nt-layer = pkgs.testers.runNixOSTest ./tests/nt-layer.nix;
  low-latency = pkgs.testers.runNixOSTest ./tests/low-latency.nix;
};
```
