{ config, lib, pkgs, profile, ... }:
let
  lookup =
    name:
    lib.attrByPath (lib.splitString "." name) (throw "profile.json: no package named ${name}") pkgs;
  keyboard = lib.splitString ":" profile.locale.keyboard;
in
{
  nixpkgs.config = {
    allowUnfree = profile.unfree;
  }
  # NVIDIA asks you to accept its licence for the oldest driver. The page shows it before you can choose one.
  // lib.optionalAttrs (lib.elem "nvidia-470" ([ profile.hardware.graphics ] ++ map (e: e.graphics or "auto") profile.boot.entries)) {
    nvidia.acceptLicense = true;
  };

  nix.settings.experimental-features = [
    "nix-command"
    "flakes"
  ];

  networking.hostName = profile.name;
  networking.networkmanager.enable = true;

  time.timeZone = profile.locale.timeZone;
  i18n.defaultLocale = "${profile.locale.language}.UTF-8";
  # Not LC_NUMERIC: with a decimal comma, some music programs and plug-ins read their settings wrongly.
  i18n.extraLocaleSettings = lib.mkIf (profile.locale.formats != "") (
    lib.genAttrs [ "LC_TIME" "LC_PAPER" "LC_MEASUREMENT" "LC_MONETARY" "LC_ADDRESS" "LC_TELEPHONE" "LC_NAME" ] (
      _: "${profile.locale.formats}.UTF-8"
    )
  );
  services.xserver.xkb = {
    layout = lib.head keyboard;
    variant = lib.optionalString (lib.length keyboard > 1) (lib.last keyboard);
  };
  console.useXkbConfig = true;

  environment.systemPackages = [
    pkgs.git
    pkgs.pciutils
    pkgs.usbutils
  ]
  ++ lib.optional (!config.programs.firefox.enable) pkgs.firefox # else with the choices of choices.nix
  ++ map lookup profile.packages;
}
