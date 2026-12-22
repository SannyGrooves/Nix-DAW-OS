# Kernel

DAW-OS uses the long-term Linux kernel of the pinned Nix-DAW tree, version 6.18.68 at the pinned commit. Its options are set in one NixOS module, and the NT layer is a separate loadable module.

## Version

| Choice | Version in Nix-DAW | Use |
| --- | --- | --- |
| `linuxPackages` | 6.18.68 at the pinned commit, 6.18.70 at the newest; long-term | **Default.** Supported upstream until the end of 2028 |
| `linuxPackages_latest` | 7.3.9 at the pinned commit, 7.4 at the newest | Only for hardware that 6.18 does not support |

`impossible.ko` must compile on both, and the first version does (6.18.70 and 7.3.9). Building it against the latest kernel shows interface changes early.

## What 6.18 already provides

These values were read from the configuration NixOS generates for 6.18.70:

| Need | Option | State |
| --- | --- | --- |
| NT synchronisation | `NTSYNC` | module, not loaded automatically |
| Full preemption at boot | `PREEMPT_DYNAMIC` | on; default mode is lazy |
| 1000 Hz timer | `HZ` | 1000 |
| Start `.exe` and EIF files | `BINFMT_MISC` | on |
| Sandboxing | `SECURITY_LANDLOCK`, `BPF_LSM` | on |
| Crash records in UEFI | `EFI_VARS_PSTORE` | on |
| Writable NTFS | `NTFS3_FS` | module |
| Rust modules | `RUST` | on |
| Type information for tracing | `DEBUG_INFO_BTF` | on |

Nothing here needs a custom kernel. That is why the default flavour uses the cached build.

## Three flavours

| Flavour | What changes | Compiles a kernel |
| --- | --- | --- |
| `cached` | Boot parameters `preempt=full threadirqs` | no |
| `realtime` | `PREEMPT_RT` | yes |
| `debug` | Memory, lock and sleep checkers, KUnit | yes |

Start with `cached`. Move to `realtime` only when measurements show missed audio deadlines, because it costs throughput and a kernel compile on every update. Before choosing it, check that your GPU driver supports a `PREEMPT_RT` kernel, NVIDIA's proprietary driver in particular.

```nix
# file: modules/kernel.nix
{ config, lib, pkgs, ... }:
let
  cfg = config.dawos.kernel;
  impossible-kmod =
    config.boot.kernelPackages.callPackage ../pkgs/impossible-kmod { };
in
{
  options.dawos.kernel = {
    flavour = lib.mkOption {
      type = lib.types.enum [ "cached" "realtime" "debug" ];
      default = "cached";
      description = "cached uses the binary-cache kernel; the other two compile one.";
    };
    impossible.enable = lib.mkEnableOption "the impossible.ko NT layer" // {
      default = true;
    };
  };

  config = lib.mkMerge [
    {
      # The LTS kernel of the pinned tree: 6.18 at the time of writing.
      boot.kernelPackages = lib.mkDefault pkgs.linuxPackages;

      # NTSYNC is already built as a module; nothing loads it by itself.
      boot.kernelModules = [ "ntsync" ];
    }

    (lib.mkIf (cfg.flavour == "cached") {
      # PREEMPT_DYNAMIC is on, so full preemption is a boot parameter.
      boot.kernelParams = [ "preempt=full" "threadirqs" ];
    })

    (lib.mkIf (cfg.flavour == "realtime") {
      boot.kernelPatches = [{
        name = "dawos-realtime";
        patch = null;
        structuredExtraConfig = with lib.kernel; {
          PREEMPT_RT = yes;
          PREEMPT = lib.mkForce yes;
          PREEMPT_LAZY = lib.mkForce no;
          # GVT-g cannot be combined with PREEMPT_RT.
          DRM_I915_GVT = lib.mkForce unset;
          DRM_I915_GVT_KVMGT = lib.mkForce unset;
        };
      }];
    })

    (lib.mkIf (cfg.flavour == "debug") {
      boot.kernelPatches = [{
        name = "dawos-debug";
        patch = null;
        structuredExtraConfig = with lib.kernel; {
          KASAN = yes;
          PROVE_LOCKING = yes;
          DEBUG_ATOMIC_SLEEP = yes;
          KUNIT = lib.mkForce yes;
          # KASAN and Rust code exclude each other in this configuration.
          RUST = lib.mkForce unset;
          DRM_NOVA = lib.mkForce unset;
          NOVA_CORE = lib.mkForce unset;
          DRM_PANIC_SCREEN_QR_CODE = lib.mkForce unset;
        };
      }];
    })

    (lib.mkIf cfg.impossible.enable {
      boot.extraModulePackages = [ impossible-kmod ];
      environment.systemPackages = [ impossible-kmod ];  # imp-selftest
      boot.kernelModules = [ "impossible" ];
      users.groups.impossible = { };
      services.udev.extraRules = ''
        KERNEL=="impossible", GROUP="impossible", MODE="0660"
      '';
    })
  ];
}
```

Three details in this file cost time when they are missing:

- `PREEMPT_RT` conflicts with Intel GVT-g, so its two options are unset. Without that, the configuration step stops with `unused option: DRM_I915_GVT`.
- The debug flavour turns Rust off, because enabling KASAN removes the `RUST` option in this configuration.
- `/dev/impossible` belongs to a group. The module must not be open to every user while its interface is young.

## Building the module

The module is an ordinary Nix package. It is rebuilt for whichever kernel the system uses.

```nix
# file: pkgs/impossible-kmod/default.nix
{ lib, stdenv, kernel }:
stdenv.mkDerivation {
  pname = "impossible-kmod";
  version = "0.1.0-${kernel.modDirVersion}";
  src = lib.cleanSource ./.;

  hardeningDisable = [ "pic" "format" ];
  nativeBuildInputs = kernel.moduleBuildDependencies;

  makeFlags = kernel.commonMakeFlags ++ [
    "-C ${kernel.dev}/lib/modules/${kernel.modDirVersion}/build"
    "M=$(PWD)"
  ];
  buildFlags = [ "modules" ];
  installFlags = [ "INSTALL_MOD_PATH=$(out)" ];
  installTargets = [ "modules_install" ];

  # The self-test is an ordinary program and goes beside the module.
  postBuild = "$CC -Wall -Werror -o imp-selftest imp-selftest.c";
  postInstall = "install -Dm755 imp-selftest $out/bin/imp-selftest";

  meta.license = lib.licenses.gpl2Only;
}
```

```make
# file: pkgs/impossible-kmod/Kbuild
obj-m := impossible.o
impossible-y := imp_main.o
```

The C sources are in [the NT layer document](03-nt-layer.md).

```bash
nix build .#impossible-kmod     # the module and its self-test, seconds
nix flake check -L              # boots a virtual machine and runs the self-test
```

The check needs `/dev/kvm`. Without it, build the test driver and let QEMU emulate the processor. This took a little over two minutes:

```bash
nix build .#checks.x86_64-linux.nt-layer.driver -o driver
QEMU_OPTS="-machine accel=tcg" ./driver/bin/nixos-test-driver
```

```nix
# file: tests/nt-layer.nix
{ ... }:
{
  name = "dawos-nt-layer";
  nodes.machine = { ... }: {
    imports = [ ../modules/kernel.nix ];
  };
  testScript = ''
    machine.wait_for_unit("multi-user.target")
    machine.succeed("test -c /dev/ntsync")
    machine.succeed("test $(stat -c %a:%G /dev/impossible) = 660:impossible")
    machine.succeed("imp-selftest")
    machine.fail("dmesg | grep -E 'BUG:|WARNING:|Oops'")
  '';
}
```

## Patching the kernel itself

Use a patch only when a module cannot do the job, such as a new security hook. Each patch has a reason and an owner in its header, and goes in through the same option:

```nix
boot.kernelPatches = [{
  name = "dawos-example";
  patch = ./patches/0001-example.patch;
}];
```

Any patch means compiling the kernel for every update, so the default flavour carries none.

## Rules for kernel code

1. Every pointer from a program goes through `copy_from_user`, `copy_to_user`, `get_user` or `put_user`.
2. Every structure from a program carries its size, and a wrong size is refused.
3. A service number is clamped with `array_index_nospec` before it indexes a table.
4. A failure of the NT call is an `NTSTATUS` in the structure. A failure of the `ioctl` itself is a Linux error code.
5. Handles are numbers in a table, never kernel addresses.
6. No floating point, no file parsing and no user interface in the kernel.
7. Every service has a self-test for success, a bad pointer, a wrong argument count and missing rights.
8. New services run in the `debug` flavour before they are merged, and the `ioctl` interface is fuzzed with syzkaller.

## Secure Boot

| Medium | State |
| --- | --- |
| ISO | The NixOS ISO module has no signing step, so Secure Boot must be off to boot it |
| Installed system | Possible with your own keys, through Limine's `boot.loader.limine.secureBoot` or [lanzaboote](https://github.com/nix-community/lanzaboote) |

With Secure Boot on, a kernel in lockdown mode refuses modules it does not trust. Nix-DAW signs every module with its own certificate at build time, and `impossible.ko` gets one too. That certificate is not in the cached kernel image. nixpkgs has `rebuildImage`, which inserts the certificates of a module tree without a full compile. Connecting it to `impossible.ko` is a task for [milestone 7](07-roadmap.md).

## Updating the tree

Nix-DAW follows nixpkgs `master`, whose newest commits are often not in the binary cache yet. At its newest commit, `6aca0a67`, the ISO would have compiled Firefox from source. The published `nixos-unstable` commit needed no such build. Always pin a published commit:

```bash
# 1. The commit the channel published last
curl -sL https://channels.nixos.org/nixos-unstable/git-revision

# 2. Put it at the end of the nixpkgs address in flake.nix, then
nix flake lock

# 3. Look for large packages under "will be built" before starting
nix build .#iso --dry-run
```

The fork must contain that commit. If it does not, use "Sync fork" on GitHub first.

nixpkgs 27.05 is still in development. For a system that must stay calm, use a commit of the `nixos-26.11` release instead, which is [supported until 30 June 2027](https://discourse.nixos.org/t/nixos-26-11-released/81616). The fork has only a `master` branch today, so that branch must be added to it. Then change `system.stateVersion` to `26.11` before the first installation.
