# Smooth: a session of its own on the sign-in screen, with a floating bar, Start and quick settings.
# Its repository brings the package and the NixOS module; this file only fills in what DAW-OS knows.
# Nothing here is on a system that does not choose it in profile.json.
{ config, lib, profile, flakeSelf, ... }:
{
  imports = lib.optional profile.smooth flakeSelf.inputs.smooth.nixosModules.default;

  config = lib.optionalAttrs profile.smooth {
    programs.smooth = {
      enable = true;
      iconTheme = config.daw.iconTheme;
      settings = {
        bar.pins = config.daw.taskbarPins;
        look = {
          theme = profile.theme.mode;
          accent = profile.theme.accent;
        };
      };
      session.wallpaper = "/run/current-system/sw/share/wallpapers/daw-os.png";
    };
  };
}
