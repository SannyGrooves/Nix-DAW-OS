# Tools that sit in the system tray, next to the clock. profile.json "tray" says which,
# and the ISO builder has a tick box for each.
{ lib, pkgs, profile, ... }:
let
  tuning = pkgs.callPackage ../pkgs/nixdaw-tuning { };
  latencyTray = pkgs.callPackage ../pkgs/latency-tray {
    report = "${tuning}/bin/nixdaw-latency-report";
    terminal =
      {
        gnome = [ "ptyxis" "--new-window" "--" ];
        plasma = [ "konsole" "-e" ];
        xfce = [ "xfce4-terminal" "-x" ];
      }
      .${profile.desktop};
  };
in
{
  config = lib.mkIf profile.tray.latencyChecker {
    environment.systemPackages = [ latencyTray ];

    environment.etc."xdg/autostart/nixdaw-latency-tray.desktop".text = ''
      [Desktop Entry]
      Type=Application
      Name=Latency Checker (system tray)
      Exec=${latencyTray}/bin/nixdaw-latency-tray
      Icon=utilities-system-monitor
      NoDisplay=true
      X-KDE-autostart-phase=2
    '';
  };
}
