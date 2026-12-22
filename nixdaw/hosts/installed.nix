# A system installed on disk.
{ lib, pkgs, profile, ... }:
{
  # Put the file made by `nixos-generate-config` next to this one.
  imports = lib.optional (builtins.pathExists ./hardware-configuration.nix) ./hardware-configuration.nix;

  nixpkgs.hostPlatform = lib.mkDefault "x86_64-linux";

  boot.loader.systemd-boot = {
    enable = true;
    configurationLimit = 10;
    # Like the A/B slots: an update that fails to boot 3 times is skipped.
    bootCounting.enable = true;
  };
  boot.loader.efi.canTouchEfiVariables = true;

  fileSystems."/" = lib.mkDefault {
    device = "/dev/disk/by-label/nixos";
    fsType = "btrfs";
  };
  fileSystems."/boot" = lib.mkDefault {
    device = "/dev/disk/by-label/BOOT";
    fsType = "vfat";
  };

  services.desktopManager.plasma6.enable = true;
  services.displayManager.plasma-login-manager.enable = true;

  users.users.studio = {
    isNormalUser = true;
    description = "Studio";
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
  boot.kernelParams = [ "quiet" "splash" ];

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
  services.smartd.enable = lib.mkDefault true; # warns before a disk fails
  zramSwap.enable = true; # compressed swap in memory

  system.stateVersion = "26.11";
}
