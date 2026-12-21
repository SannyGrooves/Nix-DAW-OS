# ISO builder

The ISO is built by Nix from the files in this repository. This document covers the build from the command line. The graphical tool in [features.md](../features.md) runs the same commands.

## How it fits together

```
profiles/<name>/profile.json     what this ISO contains
profiles/<name>/payload/         wallpapers, installers, icons
        |
modules/profile.nix              turns the profile into NixOS settings
        |
modules/*.nix                    kernel, NT layer, audio, desktop
        |
nix build .#iso                  nixpkgs' own ISO builder
        |
daw-os-27.05-x86_64.iso          boots from DVD and from USB, UEFI only
```

Impossible OS already has a tool like this, ISO Studio. DAW-OS keeps its file format, `profile.json` with schema 1, and adds one section named `nixos`. The profile below was accepted by ISO Studio's own compiler. The disk image underneath is different: ISO Studio fills IXFS slots, and DAW-OS builds a NixOS image.

## Set up the build machine

The project folder is on Windows, and Nix needs Linux. Use WSL 2 with an existing Ubuntu, or [NixOS-WSL](https://github.com/nix-community/NixOS-WSL).

1. In Ubuntu, install Nix with the installer from [nixos.org/download](https://nixos.org/download/), choosing the multi-user installation.
2. Turn on the two features used here, then restart the service:

   ```bash
   echo 'experimental-features = nix-command flakes' | sudo tee -a /etc/nix/nix.conf
   sudo systemctl restart nix-daemon
   ```

3. Clone into the Linux file system. Building from `/mnt/c` is slow and loses file permissions:

   ```bash
   git clone https://github.com/SannyGrooves/Nix-DAW-OS ~/daw-os
   ```

4. Leave room. The desktop ISO unpacks 8.8 GB into the Nix store, and the ISO comes on top. Plan 40 GB free, and 100 GB when you compile kernels.

| Location | Holds |
| --- | --- |
| `~/daw-os` in WSL | Working copy, builds |
| `C:\Users\LLM\Documents\Cline\Projects\linux\DAW-OS` | Documents and finished ISO files, in `out\` |

## The files

Create these files at the paths in their first line. The kernel, module, audio, NT and desktop files are in the other documents.

```nix
# file: flake.nix
{
  description = "DAW-OS: NixOS with the Impossible OS NT layer and a Windows 11 style desktop";

  # A commit the nixos-unstable channel has published, so the binary cache has
  # its packages. Move it with the steps in docs/02-kernel.md.
  inputs.nixpkgs.url =
    "github:SannyGrooves/Nix-DAW/23bf3288d87fd6d46b0f2ef6e7050b770839f5d6";

  outputs = { self, nixpkgs }:
    let
      system = "x86_64-linux";
      pkgs = nixpkgs.legacyPackages.${system};
      lib = nixpkgs.lib;
      mkSystem = profileDir: extra: lib.nixosSystem {
        inherit system;
        specialArgs = { inherit profileDir; };
        modules = [ ./modules ] ++ extra;
      };
      default = mkSystem ./profiles/default [ ];
    in {
      nixosModules.default = ./modules;
      nixosConfigurations.daw-os = default;

      packages.${system} = {
        iso = default.config.system.build.images.iso;
        impossible-kmod =
          pkgs.linuxPackages.callPackage ./pkgs/impossible-kmod { };
      };

      checks.${system}.nt-layer =
        pkgs.testers.runNixOSTest ./tests/nt-layer.nix;
    };
}
```

```nix
# file: modules/default.nix
{ ... }:
{
  imports = [
    ./branding.nix
    ./profile.nix
    ./kernel.nix
    ./nt.nix
    ./audio.nix
    ./desktop.nix
    ./blackbox.nix
    ./iso.nix
  ];
  system.stateVersion = "27.05";
}
```

```nix
# file: modules/branding.nix
{ ... }:
{
  system.nixos.distroId = "daw-os";
  system.nixos.distroName = "DAW-OS";
  networking.hostName = "daw-os";
}
```

```nix
# file: modules/profile.nix
{ lib, pkgs, profileDir, ... }:
let
  # Same file, same schema as Impossible OS ISO Studio (tools/iso-studio).
  profile = lib.importJSON (profileDir + "/profile.json");
  nixos = profile.nixos or { };

  # "a.b.c" to the package; an unknown name stops the build and is named.
  package = name:
    lib.attrByPath (lib.splitString "." name)
      (throw "profile.json: no package named ${name}") pkgs;

  action = {
    nothing = "ignore";
    sleep = "suspend";
    hibernate = "hibernate";
    shutdown = "poweroff";
  };
in
{
  assertions = [{
    assertion = profile.schema == 1;
    message = "profile.json: schema ${toString profile.schema} is not supported";
  }];

  environment.systemPackages = map package (nixos.packages or [ ]);

  environment.variables = lib.listToAttrs (map (v: lib.nameValuePair v.name v.value)
    (lib.filter (v: (v.scope or "system") == "system") (profile.environment or [ ])));

  services.logind.settings.Login = {
    HandlePowerKey = action.${profile.power.power_button};
    HandleSuspendKey = action.${profile.power.sleep_button};
  };

  dawos.kernel.flavour = nixos.kernel or "cached";
  dawos.audio.quantum = nixos.quantum or 128;
  dawos.desktop.enable = nixos.desktop or true;

  time.timeZone = lib.mkDefault (nixos.timezone or "UTC");
  i18n.defaultLocale = lib.mkDefault (nixos.locale or "en_US.UTF-8");

  # First-boot tools read the profile here.
  environment.etc."dawos/profile.json".source = profileDir + "/profile.json";
}
```

```nix
# file: modules/blackbox.nix
{ lib, ... }:
{
  # Stop-screen records: the kernel writes them to UEFI variables and
  # systemd-pstore moves them to /var/lib/systemd/pstore on the next boot.
  boot.kernelParams = [ "panic=10" "efi_pstore.pstore_disable=0" ];

  # X: is the FAT32 partition labelled BLACKBOX, when the disk has one.
  fileSystems."/blackbox" = {
    device = "/dev/disk/by-label/BLACKBOX";
    fsType = "vfat";
    options = [ "nofail" "noauto" "x-systemd.automount" "umask=0077" ];
  };
  services.journald.settings.Journal.SystemMaxUse = lib.mkDefault "512M";
}
```

```nix
# file: modules/iso.nix
{ config, lib, ... }:
{
  # Applied only to `system.build.images.iso`, never to an installed system.
  image.modules.iso = {
    image.baseName = lib.mkForce "daw-os-${config.system.nixos.release}-x86_64";
    isoImage = {
      volumeID = "DAWOS";              # stage 1 finds the medium by this label
      makeEfiBootable = true;          # UEFI
      makeUsbBootable = true;          # hybrid: also valid when written to USB
      makeBiosBootable = false;        # UEFI only, as Impossible OS
      squashfsCompression = lib.mkDefault "zstd -Xcompression-level 6";
      appendToMenuLabel = " Live";
    };
    # The live session. The password is empty on purpose, on the ISO only.
    users.users.daw = {
      isNormalUser = true;
      initialHashedPassword = "";
      extraGroups = [ "wheel" "audio" "video" "networkmanager" "impossible" ];
    };
    security.sudo.wheelNeedsPassword = false;
    services.displayManager.autoLogin = lib.mkIf config.dawos.desktop.enable {
      enable = true;
      user = "daw";
    };
    services.getty.autologinUser = "daw";
  };

  # `nix build .#iso` never uses these two. They let the same configuration
  # evaluate as an installed system; the installer writes the real ones.
  fileSystems."/" = lib.mkDefault { device = "/dev/disk/by-label/DAWOS-ROOT"; fsType = "btrfs"; };
  boot.loader.systemd-boot.enable = lib.mkDefault true;
  networking.networkmanager.enable = true;
}
```

File `profiles/default/profile.json` (JSON allows no comment line, so the path is given here):

```json
{
  "schema": 1,
  "name": "DAW-OS",
  "apps": [],
  "theme": { "mode": "dark", "accent": "", "transparency": true,
             "wallpaper": "", "wallpaper_mode": "fill" },
  "icons": [],
  "defaults": { "browser": { "name": "", "command": "" }, "file_types": [] },
  "power": { "power_button": "shutdown", "sleep_button": "sleep",
             "plan": "balanced", "display_off_minutes": 10, "sleep_minutes": 30 },
  "audio": { "volume": 70, "muted": false, "default_output": "", "driver": "auto" },
  "package_manager": { "default": "none", "sources": [] },
  "registry": [],
  "environment": [ { "scope": "system", "name": "DAWOS", "value": "1" } ],
  "first_boot": { "reboot": true },
  "nixos": {
    "kernel": "cached",
    "desktop": true,
    "quantum": 128,
    "timezone": "Europe/Amsterdam",
    "locale": "en_US.UTF-8",
    "packages": [ "firefox", "ardour", "yabridge", "yabridgectl" ]
  }
}
```

## What the profile controls today

| Section | State in `modules/profile.nix` |
| --- | --- |
| `nixos.kernel`, `nixos.desktop`, `nixos.quantum`, `nixos.packages`, `nixos.timezone`, `nixos.locale` | works |
| `environment`, system scope | works |
| `power.power_button`, `power.sleep_button` | works |
| `power.plan` and timeouts, `theme`, `icons`, `defaults`, `audio` | not read yet |
| `registry`, user `environment`, `apps` | not read yet; needs a first-boot service that uses Wine |
| `package_manager`, `first_boot` | no meaning on NixOS; kept so that ISO Studio can open the file |

The tool must show this state beside each setting, as ISO Studio does. A setting that is saved but has no effect must say so.

## Build

Flakes only see files that git knows, so add new files first. Put `result*`, `driver`, `vars.fd` and `out/` in `.gitignore`. Commit `flake.lock` too: it makes the build repeatable.

```bash
cd ~/daw-os
git add -A
nix flake lock
nix build .#iso --dry-run        # what will be downloaded and compiled
nix build .#iso -L -o result-iso
ls -lh result-iso/iso/
```

With the pinned commit, the default profile downloads 2.7 GB the first time. A small ISO without desktop or extra packages took one minute to assemble on four cores after its downloads, and is 1.13 GB.

Copy the result to the Windows folder with a checksum:

```bash
out=/mnt/c/Users/LLM/Documents/Cline/Projects/linux/DAW-OS/out
mkdir -p "$out"
cp result-iso/iso/*.iso "$out/"
(cd "$out" && sha256sum *.iso > SHA256SUMS)
```

## Test before writing to USB

Boot it the way a UEFI computer does:

```bash
ovmf=$(nix build --no-link --print-out-paths --inputs-from . nixpkgs#OVMF.fd)
cp "$ovmf/FV/OVMF_VARS.fd" vars.fd && chmod +w vars.fd

nix shell --inputs-from . nixpkgs#qemu -c qemu-system-x86_64 \
  -machine q35,accel=kvm:tcg -cpu max -smp 4 -m 4096 \
  -drive if=pflash,format=raw,readonly=on,file="$ovmf/FV/OVMF_CODE.fd" \
  -drive if=pflash,format=raw,file=vars.fd \
  -cdrom result-iso/iso/*.iso
```

To test it as a USB stick, replace the last line with `-drive format=raw,readonly=on,file=<the .iso>`.

| Check | Expected |
| --- | --- |
| Boot menu | An entry for DAW-OS |
| Console | `Welcome to DAW-OS`, signed in as `daw` |
| `ls -l /dev/ntsync /dev/impossible` | Both exist |
| `imp-selftest` | `imp-selftest: ok` |
| `./hello-console.exe` | The greeting |
| Desktop profile | Plasma starts without a password |

## Write to USB

On Windows, use Rufus and choose **DD image** mode when it asks. On Linux:

```bash
lsblk -o NAME,SIZE,MODEL,TRAN          # find the stick; check the size twice
sudo dd if=daw-os.iso of=/dev/sdX bs=4M conv=fsync status=progress
```

This erases the stick. Turn Secure Boot off in the firmware before booting it, because the ISO is not signed.

## Installing to a disk

The ISO is a live system. It does not install yet. The planned installer:

1. Shows every disk by model and size, and never preselects one.
2. Creates an EFI partition (1 GB), a FAT32 partition labelled `BLACKBOX` (512 MB) and a btrfs root labelled `DAWOS-ROOT`, with LUKS2 encryption offered.
3. Writes a small configuration that imports `nixosModules.default` and the profile, and holds the user, the time zone and the generated hardware settings.
4. Runs `nixos-install`, sets a real password and turns off automatic sign-in.
5. Enables boot counting, so a broken update falls back by itself.

`disko` 1.13 in Nix-DAW can do step 2 from a declaration. nixpkgs also has Calamares, a graphical installer that can be adapted.

## Maintaining an ISO

| Task | Command |
| --- | --- |
| Newer packages | Follow [Updating the tree](02-kernel.md#updating-the-tree) |
| See what changed between two ISOs | `nix store diff-closures <old system> <new system>` |
| Go back | `git checkout <commit> -- flake.lock profiles modules`, then build |
| Free disk space | `nix-collect-garbage --delete-older-than 14d` |
| Second edition | Copy `profiles/default`, and add a second `mkSystem` line in `flake.nix` |

## Common problems

| Message or symptom | Cause |
| --- | --- |
| `path '...' does not exist` for a file you see | It is not added to git |
| `profile.json: no package named ...` | Wrong package name in `nixos.packages` |
| The dry run lists Firefox or a kernel under "will be built" | The pinned commit is not in the binary cache, or the flavour is not `cached` |
| `Required features: {kvm, ...}` | No `/dev/kvm`. Use the test driver as shown in [the kernel document](02-kernel.md#building-the-module) |
| The ISO stops while looking for its root | The volume label was changed when it was written. Use DD mode |
| Unfree package refused | REAPER and Bitwig are unfree. Allow them by name with `nixpkgs.config.allowUnfreePredicate`, and check their licences before sharing the ISO |

## Sharing an ISO

An ISO you give to others contains GPL software, so offer the matching sources. The repository and its `flake.lock` identify them. Do not share an ISO whose payload contains Windows installers, plug-ins or fonts that you may not redistribute.
