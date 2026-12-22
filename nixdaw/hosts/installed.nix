# A system installed on disk.
{ lib, pkgs, ... }:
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
    ];
  };

  system.stateVersion = "26.11";
}
