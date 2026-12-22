# Windows 11 style on KDE Plasma 6.
{ config, lib, pkgs, profile, ... }:
let
  look = pkgs.callPackage ../pkgs/win11-look { inherit (profile.theme) mode; inherit (profile.taskbar) pinned; };
  hex = lib.substring 1 6 profile.theme.accent;
  channel = start: toString (lib.fromHexString (lib.substring start 2 hex));
  accent = "${channel 0},${channel 2},${channel 4}";

  # Plasma already has Meta+E, Meta+I and Meta+Shift+S as Windows does. Task Manager is the
  # exception. Plasma's shortcut service reads only the user's own settings file, not /etc/xdg,
  # so a system-wide default has to come from the application's .desktop entry.
  taskManagerKey = lib.hiPrio (
    pkgs.runCommand "nixdaw-task-manager-key" { } ''
      entry=org.kde.plasma-systemmonitor.desktop
      for dir in applications kglobalaccel; do
        mkdir -p $out/share/$dir
        substitute ${pkgs.kdePackages.plasma-systemmonitor}/share/applications/$entry $out/share/$dir/$entry \
          --replace-fail "X-KDE-Shortcuts=Meta+Esc" "X-KDE-Shortcuts=Ctrl+Shift+Esc,Meta+Esc"
      done
    ''
  );
in
{
  services.desktopManager.plasma6 = {
    enable = true;
    enableQt5Integration = false;
  };
  environment.plasma6.excludePackages = [ pkgs.kdePackages.plasma-workspace-wallpapers ];

  environment.systemPackages = [
    look
    pkgs.fluent-icon-theme
    pkgs.kdePackages.plasma-systemmonitor
    taskManagerKey
  ];
  environment.pathsToLink = [ "/share/wallpapers" ];

  fonts.packages = [
    pkgs.inter
    pkgs.cascadia-code
  ];
  fonts.fontconfig.defaultFonts = {
    sansSerif = [ "Inter" ];
    monospace = [ "Cascadia Code" ];
  };

  # System-wide defaults. A user's own settings still win.
  environment.etc = {
    # Plasma does not read the X11 keyboard setting; it follows this file.
    "xdg/kxkbrc".text = ''
      [Layout]
      Use=true
      LayoutList=${config.services.xserver.xkb.layout}
      VariantList=${config.services.xserver.xkb.variant}
    '';
    "xdg/kdeglobals".text = ''
      [General]
      AccentColor=${accent}
      font=Inter,10,-1,5,400,0,0,0,0,0,0,0,0,0,0,1
      fixed=Cascadia Code,10,-1,5,400,0,0,0,0,0,0,0,0,0,0,1

      [KDE]
      LookAndFeelPackage=org.nixdaw.win11
    '';
  };
}
