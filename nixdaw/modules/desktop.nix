# KDE Plasma 6 in the style of Windows 11: profile.json desktop = "plasma". GNOME is in gnome.nix.
{ config, lib, pkgs, profile, ... }:
let
  qtFont = size: "${profile.theme.font},${toString size},-1,5,400,0,0,0,0,0,0,0,0,0,0,1";
  look = pkgs.callPackage ../pkgs/win11-look {
    inherit (config.daw) iconTheme colorScheme plasmaTheme;
    inherit (profile.theme) panelPosition panelSize panelFloating panelCentred panelOpacity;
    pinned = config.daw.taskbarPins;
  };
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
lib.mkIf (profile.desktop == "plasma") {
  services.desktopManager.plasma6 = {
    enable = true;
    enableQt5Integration = false;
  };
  services.displayManager.plasma-login-manager.enable = true;
  environment.plasma6.excludePackages = [ pkgs.kdePackages.plasma-workspace-wallpapers ];

  environment.systemPackages = [
    look
    pkgs.kdePackages.plasma-systemmonitor
    taskManagerKey
  ];
  environment.pathsToLink = [ "/share/wallpapers" ];

  # Plasma gives its desktop and splash screen 40 seconds to start. From a USB stick or on an old
  # computer that is too short: the whole session stops, and the screen stays black.
  systemd.user.services = lib.genAttrs [ "plasma-plasmashell" "plasma-ksplash" ] (_: {
    overrideStrategy = "asDropin";
    enableDefaultPath = false; # else NixOS replaces the PATH, and programs started from the taskbar find nothing
    serviceConfig.TimeoutStartSec = 300;
  });

  # System-wide defaults. A user's own settings still win.
  environment.etc = {
    # Plasma does not read the X11 keyboard setting; it follows this file.
    "xdg/kxkbrc".text = ''
      [Layout]
      Use=true
      LayoutList=${config.services.xserver.xkb.layout}
      VariantList=${config.services.xserver.xkb.variant}
    ''
    + lib.optionalString (profile.locale.keyboardOptions != [ ]) ''
      ResetOldOptions=true
      Options=${config.services.xserver.xkb.options}
    '';
    "xdg/kdeglobals".source =
      pkgs.runCommandLocal "kdeglobals"
        {
          text = ''
            [General]
            AccentColor=${accent}
            ColorScheme=${config.daw.colorScheme}
            font=${qtFont profile.theme.fontSize}
            menuFont=${qtFont profile.theme.fontSize}
            toolBarFont=${qtFont profile.theme.fontSize}
            smallestReadableFont=${qtFont (lib.max 7 (profile.theme.fontSize - 2))}
            fixed=${profile.theme.mono},${toString profile.theme.monoSize},-1,5,400,0,0,0,0,0,0,0,0,0,0,1

            [WM]
            activeFont=${qtFont profile.theme.fontSize}

            [KDE]
            LookAndFeelPackage=org.nixdaw.win11

            [Icons]
            Theme=${config.daw.iconTheme}
          '';
          colors = lib.optionalString (config.daw.colorFile != null) config.daw.colorFile;
        }
        ''
          printf '%s\n' "$text" > $out
          # The colours, without the file's own [General] group: that is above already.
          if [ -n "$colors" ]; then
            awk '/^\[/ { on = $0 != "[General]" } on' "$colors" >> $out
          fi
        '';
  };
}
