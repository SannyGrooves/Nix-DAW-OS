# The operating system's name and pictures, from the "branding" part of profile.json.
{ config, lib, pkgs, profile, ... }:
let
  b = profile.branding;

  file =
    name:
    let
      path = ../branding + "/${name}";
    in
    if name == "" then
      null
    else
      assert lib.assertMsg (builtins.pathExists path)
        "profile.json: branding/${name} does not exist (upload it in the tool, and `git add` it)";
      path;

  art = pkgs.callPackage ../pkgs/branding {
    inherit (b) name;
    inherit (profile.theme) accent mode;
    logo = file b.logo;
    wallpaper = file b.wallpaper;
    bootImage = file b.bootImage;
  };
in
{
  options.daw.branding.assets = lib.mkOption {
    type = lib.types.package;
    readOnly = true;
    description = "Boot and desktop pictures made from profile.json.";
  };

  config = {
    daw.branding.assets = art;

    system.nixos = {
      distroName = b.name;
      distroId = lib.toLower b.fileName;
      label = b.version;
      variantName = lib.mkIf (b.edition != "") b.edition;
      variant_id = lib.mkIf (b.edition != "") (lib.toLower (lib.replaceStrings [ " " ] [ "-" ] b.edition));
      extraOSReleaseArgs = {
        LOGO = "daw-os-logo";
        PRETTY_NAME = "${b.name} ${b.version}";
      }
      // lib.optionalAttrs (b.website != "") { HOME_URL = b.website; };
    };

    environment.systemPackages = [ art ];

    # What the screen shows while the computer starts.
    boot.plymouth = {
      logo = "${art}/plymouth.png";
      enable = lib.mkIf (!profile.boot.splash) (lib.mkForce false);
      theme = lib.mkIf (profile.boot.splashTheme != "bgrt") profile.boot.splashTheme;
    };
    boot.consoleLogLevel = lib.mkIf profile.boot.messages (lib.mkForce 7);

    # The "About this System" page.
    environment.etc."xdg/kcm-about-distrorc".text = ''
      [General]
      Name=${b.name}
      Version=${b.version}
      Variant=Built on NixOS ${config.system.nixos.release}
      LogoPath=${art}/share/daw-os/logo.png
      Website=${b.website}
    '';
  };
}
