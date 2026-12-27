# A system installed on disk.
{
  config,
  lib,
  pkgs,
  profile,
  ...
}:
let
  inherit (profile) install;
  limine = install.bootLoader == "limine";
  btrfs = install.layout == "btrfs";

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

  options.daw.windowsStart = lib.mkOption {
    type = lib.types.strMatching "([0-9a-f-]{36})?";
    default = "";
    description = "The identity of the partition Windows starts from, when DAW-OS is next to it on the same disk.";
  };

  config = {

    nixpkgs.hostPlatform = lib.mkDefault "x86_64-linux";

    boot.loader.systemd-boot = {
      enable = !limine;
      configurationLimit = 10;
      # Like the A/B slots: an update that fails to boot 3 times is skipped.
      bootCounting.enable = true;
      # systemd-boot starts only what is on its own partition, and Windows has another one. The small
      # UEFI shell looks for it there: the names of the partitions differ in each computer.
      extraFiles = lib.mkIf (config.daw.windowsStart != "") {
        "efi/daw-os-windows/shell.efi" = "${pkgs.edk2-uefi-shell}/shell.efi";
        "efi/daw-os-windows/startup.nsh" = pkgs.writeText "startup.nsh" ''
          @echo -off
          for %i in 0 1 2 3 4 5 6 7 8 9 a b c d e f
            if exist fs%i:\EFI\Microsoft\Boot\bootmgfw.efi then
              fs%i:\EFI\Microsoft\Boot\bootmgfw.efi
            endif
          endfor
          echo Windows was not found.
        '';
      };
      extraEntries = lib.mkIf (config.daw.windowsStart != "") {
        "windows.conf" = ''
          title Windows
          efi /efi/daw-os-windows/shell.efi
          options -nointerrupt -nomap -noversion -delay 0
          sort-key z_windows
        '';
      };
    };
    boot.loader.efi.canTouchEfiVariables = true;
    # Limine shows your picture and can do Secure Boot. It does not count failed starts.
    boot.loader.limine = lib.mkIf limine {
      enable = true;
      maxGenerations = 10;
      style.wallpapers = [ "${config.daw.branding.assets}/grub-theme/background.png" ];
      style.interface.branding = profile.branding.name;
      extraEntries = lib.mkIf (config.daw.windowsStart != "") ''
        /Windows
          protocol: efi
          path: guid(${config.daw.windowsStart}):/EFI/Microsoft/Boot/bootmgfw.efi
      '';
      secureBoot = lib.mkIf install.secureBoot {
        enable = true;
        # Made and given to the firmware once, by daw-os-install. Microsoft's keys stay, because
        # the firmware of many graphics cards is signed with them.
        autoGenerateKeys = true;
        autoEnrollKeys = {
          enable = true;
          extraArgs = [ "--microsoft" "--firmware-builtin" ];
        };
      };
    };
    boot.initrd.systemd.services.reboot-on-failure = rebootOnFailure "/bin/sleep" "/bin/systemctl";
    systemd.services.reboot-on-failure = rebootOnFailure "${pkgs.coreutils}/bin/sleep" "${config.systemd.package}/bin/systemctl";

    # Only until this computer has its own hardware-configuration.nix. A computer that starts
    # through BIOS has no /boot partition, and waiting for one would stop the start.
    fileSystems = lib.mkIf (!builtins.pathExists ./hardware-configuration.nix) {
      "/" = {
        device = "/dev/disk/by-label/nixos";
        fsType = install.layout;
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
      enable = btrfs;
      interval = "monthly";
      fileSystems = [ "/" ];
    };
    services.smartd = {
      enable = lib.mkDefault true; # warns before a disk fails
      extraOptions = [ "--quit=never" ]; # no error when no disk can be watched, as on some USB drives
    };
    zramSwap.enable = true; # compressed swap in memory

    # Earlier versions of the files in /home, which daw-os-install made a Btrfs part of its own.
    services.snapper.configs = lib.mkIf install.snapshots {
      home = {
        SUBVOLUME = "/home";
        ALLOW_USERS = [ config.daw.user ];
        SYNC_ACL = true;
        TIMELINE_CREATE = true;
        TIMELINE_CLEANUP = true;
        TIMELINE_LIMIT_HOURLY = "12";
        TIMELINE_LIMIT_DAILY = "7";
        TIMELINE_LIMIT_WEEKLY = "4";
        TIMELINE_LIMIT_MONTHLY = "0";
        TIMELINE_LIMIT_YEARLY = "0";
      };
    };
    systemd.services.home-snapshots = lib.mkIf install.snapshots {
      description = "Room for earlier versions of the files in /home";
      wantedBy = [ "multi-user.target" ];
      before = [ "snapper-timeline.service" "snapper-cleanup.service" ];
      unitConfig.ConditionPathExists = "!/home/.snapshots";
      serviceConfig.Type = "oneshot";
      path = [ pkgs.btrfs-progs ];
      script = "btrfs subvolume create /home/.snapshots";
    };

    services.displayManager.autoLogin = lib.mkIf install.autoLogin {
      enable = true;
      user = config.daw.user;
    };

    # Newer packages of the same release. They are used after the next restart, which is up to you.
    systemd.services.daw-os-update = lib.mkIf (install.autoUpdate == "weekly") {
      description = "Prepare an update of the system";
      after = [ "network-online.target" ];
      wants = [ "network-online.target" ];
      restartIfChanged = false;
      unitConfig = {
        ConditionACPower = true;
        X-StopOnRemoval = false;
      };
      serviceConfig = {
        Type = "oneshot";
        Nice = 19;
        CPUSchedulingPolicy = "idle";
        IOSchedulingClass = "idle";
      };
      path = [ config.nix.package config.system.build.nixos-rebuild pkgs.git pkgs.coreutils ];
      script = ''
        cd /etc/nixos
        old=$(mktemp)
        cp flake.lock "$old"
        # The packages only: the other sources belong to this version of the builder.
        if nix --extra-experimental-features "nix-command flakes" flake update nixpkgs && nixos-rebuild boot --flake .#installed; then
          rm "$old"
        else
          echo "The update did not work. Your system stays as it is." >&2
          cp "$old" flake.lock
          rm "$old"
          exit 1
        fi
      '';
    };
    systemd.timers.daw-os-update = lib.mkIf (install.autoUpdate == "weekly") {
      wantedBy = [ "timers.target" ];
      timerConfig = {
        OnCalendar = "weekly";
        Persistent = true; # after the computer was off
        RandomizedDelaySec = "2h";
      };
    };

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
