# DAW-OS as a disk that starts right away, without an installation: for a USB stick or SSD
# (raw-efi), Hyper-V or VirtualBox. It is the system of hosts/installed.nix on an ext4 disk,
# and the first start asks for a password.
#
# The first start also puts the settings in /etc/nixos, where this file takes the place of the
# hosts/hardware-configuration.nix of an ordinary installation.
{ config, lib, pkgs, profile, flakeSelf, ... }:
let
  inherit (config.daw) user;
  inherit (config.daw.image) kind;
  virtualbox = kind == "virtualbox";
  larger = image: lib.overrideDerivation image (old: { postVM = "truncate -s 64G $diskImage\n" + old.postVM; });
  done = "/var/lib/daw-os/first-start-done";

  # The same settings, with what this kind of disk needs. ../flake.nix makes `profile` in the same way.
  settings = pkgs.writeText "profile.json" (
    builtins.toJSON (
      let
        own = lib.importJSON ../profile.json;
      in
      own // { install = (own.install or { }) // import ../lib/image-install.nix; }
    )
  );
  hardware = pkgs.writeText "hardware-configuration.nix" ''
    # This computer started from a ready-made disk image.
    {
      imports = [ ./image.nix ];
      daw.image.kind = "${kind}";
    }
  '';
in
{
  options.daw.image.kind = lib.mkOption {
    type = lib.types.enum [ "raw-efi" "hyperv" "virtualbox" ];
    default = "raw-efi";
    description = "What the disk image is for.";
  };

  config = {
    # NixOS needs hours to fill a large disk, so the disk is made small and gets its size at the end.
    # The first start uses all of it, and the file grows only with what is in it.
    image.modules = lib.mapAttrs (name: more: {
      imports = [ more ];
      daw.image.kind = name;
      image.baseName = lib.mkForce "${profile.branding.fileName}-${profile.branding.version}-${name}";
    }) {
      raw-efi = { };
      hyperv = { config, ... }: {
        virtualisation.diskSize = "auto";
        system.build.image = lib.mkForce (larger config.system.build.hypervImage);
      };
      virtualbox = { config, ... }: {
        virtualisation.diskSize = "auto";
        system.build.image = larger config.system.build.virtualBoxOVA;
        virtualbox = {
          baseImageFreeSpace = 2048;
          vmName = profile.branding.name;
          memorySize = 4096;
          params = {
            cpus = 2;
            vram = 128;
            audiocontroller = "hda";
          };
        };
      };
    };

    # Instead of those of ./installed.nix: with BIOS there is no /boot, and waiting for one stops the start.
    fileSystems = lib.mkForce ({
      "/" = {
        device = "/dev/disk/by-label/nixos";
        fsType = "ext4";
        autoResize = true;
      };
    }
    // lib.optionalAttrs (!virtualbox) {
      "/boot" = {
        device = "/dev/disk/by-label/ESP";
        fsType = "vfat";
      };
    });
    boot.growPartition = true; # to the size of the stick or disk

    # A stick goes from one computer to the next: it starts on all of them, and leaves no entry behind.
    hardware.enableAllHardware = true;
    boot.loader.efi.canTouchEfiVariables = lib.mkForce false;
    boot.loader.systemd-boot.enable = lib.mkForce (!virtualbox);
    boot.loader.grub = {
      enable = lib.mkForce virtualbox;
      device = if virtualbox then "/dev/sda" else "nodev";
    };
    virtualisation.hypervGuest.enable = kind == "hyperv";
    virtualisation.virtualbox.guest.enable = virtualbox;

    systemd.services.daw-os-first-start = {
      description = "Choose a password";
      wantedBy = [ "multi-user.target" ];
      # Nobody signs in before there is a password.
      before = [ "systemd-user-sessions.service" "display-manager.service" ];
      requiredBy = [ "systemd-user-sessions.service" ];
      unitConfig.ConditionPathExists = "!${done}";
      serviceConfig = {
        Type = "oneshot";
        RemainAfterExit = true;
        TimeoutStartSec = "infinity";
      };
      path = [ config.systemd.package pkgs.shadow pkgs.git ];
      script = ''
        if [ ! -e /etc/nixos/flake.nix ]; then
          mkdir -p /etc/nixos
          cp -r --no-preserve=mode,ownership ${flakeSelf}/. /etc/nixos
          cp --no-preserve=mode ${settings} /etc/nixos/profile.json
          cp --no-preserve=mode ${hardware} /etc/nixos/hosts/hardware-configuration.nix
          git -C /etc/nixos init -q
          git -C /etc/nixos add -A
          git -C /etc/nixos -c user.name=root -c user.email=root@localhost commit -q -m "First start"
        fi

        # The same question as for the password of an encrypted disk, on the start-up picture or as text.
        ask() { systemd-ask-password --timeout=0 "$1"; }
        text="Welcome. Choose a password for ${user}:"
        while true; do
          first=$(ask "$text")
          if [ -z "$first" ]; then
            text="It cannot be empty. Choose a password for ${user}:"
          elif [ "$first" != "$(ask "The same password again:")" ]; then
            text="Those were not the same. Choose a password for ${user}:"
          elif printf '%s:%s\n' ${user} "$first" | chpasswd; then
            break
          fi
        done
        mkdir -p ${dirOf done}
        touch ${done}
      '';
    };
  };
}
