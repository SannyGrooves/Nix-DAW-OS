# A system installed on disk.
{
  config,
  lib,
  pkgs,
  profile,
  ...
}:
let
  # Runs when a start ends in emergency mode, before (initrd) or after the disk is mounted.
  rebootOnFailure = sleep: systemctl: {
    description = "Restart after a failed start, so that an older version gets its turn";
    wantedBy = [ "emergency.target" ];
    unitConfig = {
      DefaultDependencies = false;
      # systemd-boot sets this only while it still counts the attempts of a new version.
      ConditionPathExists = "/sys/firmware/efi/efivars/LoaderBootCountPath-4a67b082-0a4c-41cf-b6c7-440b29bb8c4f";
    };
    serviceConfig = {
      Type = "oneshot";
      ExecStartPre = "${sleep} 20"; # time to read the message
      ExecStart = "${systemctl} reboot --force";
    };
  };
in
{
  # Put the file made by `nixos-generate-config` next to this one.
  # daw-os-install writes both files.
  imports =
    lib.optional (builtins.pathExists ./hardware-configuration.nix) ./hardware-configuration.nix
    ++ lib.optional (builtins.pathExists ./local.nix) ./local.nix;

  options.daw.user = lib.mkOption {
    type = lib.types.str;
    default = "studio";
    description = "The person who uses this computer.";
  };

  config = {

    nixpkgs.hostPlatform = lib.mkDefault "x86_64-linux";

    boot.loader.systemd-boot = {
      enable = true;
      configurationLimit = 10;
      # Like the A/B slots: an update that fails to boot 3 times is skipped.
      bootCounting.enable = true;
    };
    boot.loader.efi.canTouchEfiVariables = true;
    boot.initrd.systemd.services.reboot-on-failure = rebootOnFailure "/bin/sleep" "/bin/systemctl";
    systemd.services.reboot-on-failure = rebootOnFailure "${pkgs.coreutils}/bin/sleep" "${config.systemd.package}/bin/systemctl";

    # Only until this computer has its own hardware-configuration.nix. A computer that starts
    # through BIOS has no /boot partition, and waiting for one would stop the start.
    fileSystems = lib.mkIf (!builtins.pathExists ./hardware-configuration.nix) {
      "/" = {
        device = "/dev/disk/by-label/nixos";
        fsType = "btrfs";
      };
      "/boot" = {
        device = "/dev/disk/by-label/BOOT";
        fsType = "vfat";
      };
    };

    # Your wallpaper on Plasma's sign-in screen as well. GNOME's has a plain background.
    environment.etc."plasmalogin.conf.d/50-wallpaper.conf" = lib.mkIf (profile.desktop == "plasma") {
      text = ''
        [Greeter]
        WallpaperPluginId=org.kde.image

        [Greeter][Wallpaper][org.kde.image][General]
        Image=file:///run/current-system/sw/share/wallpapers/daw-os.png
      '';
    };

    users.users.${config.daw.user} = {
      isNormalUser = true;
      extraGroups = [
        "wheel"
        "audio"
        "video"
        "networkmanager"
      ]
      ++ lib.optional (profile.audio.server == "jack2") "jackaudio";
    };

    # The start-up screen with your logo, as on the live image.
    boot.plymouth.enable = true;
    boot.kernelParams = lib.optional (!profile.boot.messages) "quiet" ++ lib.optional profile.boot.splash "splash";

    # Upkeep. Everything here runs at low priority and at most once a week.
    nix.gc = {
      automatic = true;
      dates = "weekly";
      options = "--delete-older-than 30d";
    };
    nix.optimise.automatic = true;
    services.btrfs.autoScrub = {
      enable = true;
      interval = "monthly";
      fileSystems = [ "/" ];
    };
    services.smartd = {
      enable = lib.mkDefault true; # warns before a disk fails
      extraOptions = [ "--quit=never" ]; # no error when no disk can be watched, as on some USB drives
    };
    zramSwap.enable = true; # compressed swap in memory

    # A way in when NVIDIA's driver gives no picture, for example with another card in the computer.
    specialisation = lib.mkIf (profile.hardware.graphics != "auto") {
      safe-graphics.configuration = {
        daw.graphics = "auto";
        boot.kernelParams = [ "nomodeset" ];
      };
    };

    system.stateVersion = "26.11";
  };
}
