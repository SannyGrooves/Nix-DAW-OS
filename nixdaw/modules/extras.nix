# More ways to get programs, from the "extras" part of profile.json.
{ lib, pkgs, profile, ... }:
{
  config = lib.mkMerge [
    (lib.mkIf profile.extras.flatpak {
      services.flatpak.enable = true;

      # NixOS starts without any shop. This adds Flathub, and tries again when there is no internet yet.
      systemd.services.daw-os-flathub = {
        description = "Add Flathub, a shop of Linux programs";
        wantedBy = [ "multi-user.target" ];
        wants = [ "network-online.target" ];
        after = [ "network-online.target" ];
        path = [ pkgs.flatpak ];
        unitConfig = {
          ConditionPathExists = "!/var/lib/daw-os/flathub";
          StartLimitIntervalSec = 0;
        };
        serviceConfig = {
          Type = "exec";
          Restart = "on-failure";
          RestartSec = 60;
          StateDirectory = "daw-os";
        };
        script = ''
          flatpak remote-add --system --if-not-exists flathub https://dl.flathub.org/repo/flathub.flatpakrepo
          touch /var/lib/daw-os/flathub
        '';
      };
    })
    (lib.mkIf profile.extras.appimage {
      programs.appimage = {
        enable = true;
        binfmt = true; # a double click starts them
      };
    })
  ];
}
