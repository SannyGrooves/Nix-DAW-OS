{ lib, pkgs, profile, ... }:
let
  lookup =
    name:
    lib.attrByPath (lib.splitString "." name) (throw "profile.json: no package named ${name}") pkgs;
in
{
  nixpkgs.config.allowUnfree = profile.unfree;

  nix.settings.experimental-features = [
    "nix-command"
    "flakes"
  ];

  networking.hostName = profile.name;
  networking.networkmanager.enable = true;

  time.timeZone = lib.mkDefault "Europe/Amsterdam";
  i18n.defaultLocale = lib.mkDefault "en_US.UTF-8";

  environment.systemPackages = [
    pkgs.git
    pkgs.pciutils
    pkgs.usbutils
    pkgs.firefox
  ]
  ++ map lookup profile.packages;
}
