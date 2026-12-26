# GNOME: profile.json desktop = "gnome". A dock with your pinned programs, window buttons to
# minimise and maximise, and the Windows-style keys. The MacOSStyle theme is in mac-style.nix.
{ config, lib, pkgs, profile, ... }:
let
  t = profile.theme;
  dark = t.mode == "dark";
  mac = t.macStyle != "off";
  custom = t.colors != [ ] && !mac; # a macOS theme has its own colours
  c = config.daw.terminalColors;

  inherit (lib.gvariant)
    mkDouble
    mkInt32
    mkTuple
    mkUint32
    ;

  # GNOME has nine accent colours. This is the one closest to theme.accent.
  accents = {
    blue = "3584e4";
    teal = "2190a4";
    green = "3a944a";
    yellow = "c88800";
    orange = "ed5b00";
    red = "e62d42";
    pink = "d56199";
    purple = "9141ac";
    slate = "6f8396";
  };
  channels = hex: map (at: lib.fromHexString (lib.substring at 2 hex)) [ 0 2 4 ];
  distance =
    a: b: lib.foldl' (sum: d: sum + d * d) 0 (lib.zipListsWith (x: y: x - y) (channels a) (channels b));
  accent = lib.substring 1 6 t.accent;
  nearest = lib.head (
    lib.sort (a: b: distance accent accents.${a} < distance accent accents.${b}) (lib.attrNames accents)
  );

  # Colours of your own for GNOME's programs. adw-gtk3 reads the same names in GTK 3 programs.
  onAccent = if lib.foldl' builtins.add 0 (channels accent) > 450 then "000000" else "ffffff";
  gtkColors = lib.concatStrings (
    lib.mapAttrsToList (name: hex: "@define-color ${name} #${hex};\n") {
      accent_color = accent;
      accent_bg_color = accent;
      accent_fg_color = onAccent;
      destructive_color = c.base08;
      destructive_bg_color = c.base08;
      destructive_fg_color = c.base00;
      success_color = c.base0B;
      success_bg_color = c.base0B;
      success_fg_color = c.base00;
      warning_color = c.base0A;
      warning_bg_color = c.base0A;
      warning_fg_color = c.base00;
      error_color = c.base08;
      error_bg_color = c.base08;
      error_fg_color = c.base00;
      window_bg_color = c.base00;
      window_fg_color = c.base05;
      view_bg_color = c.base00;
      view_fg_color = c.base05;
      headerbar_bg_color = c.base01;
      headerbar_fg_color = c.base05;
      headerbar_backdrop_color = c.base00;
      sidebar_bg_color = c.base01;
      sidebar_fg_color = c.base05;
      sidebar_backdrop_color = c.base00;
      secondary_sidebar_bg_color = c.base01;
      secondary_sidebar_fg_color = c.base05;
      secondary_sidebar_backdrop_color = c.base00;
      card_bg_color = c.base01;
      card_fg_color = c.base05;
      dialog_bg_color = c.base01;
      dialog_fg_color = c.base05;
      popover_bg_color = c.base01;
      popover_fg_color = c.base05;
    }
  );

  # The same sixteen as in theme.nix for Konsole.
  palette = lib.generators.toINI { } {
    Palette = {
      Name = "DAW-OS";
      Background = "#${c.base00}";
      Foreground = "#${c.base05}";
      Cursor = "#${c.base05}";
    }
    // lib.listToAttrs (
      lib.imap0 (n: base: lib.nameValuePair "Color${toString n}" "#${c."base${base}"}") (
        [ "00" "08" "0B" "0A" "0D" "0E" "0C" "05" ] ++ [ "03" "08" "0B" "0A" "0D" "0E" "0C" "07" ]
      )
    );
  };
  terminalProfile = "da3005da3005da3005da3005da3005da"; # any 32 hexadecimal digits

  # GNOME loads extensions while it starts. Dash to Dock can keep the overview closed only when it is
  # there before the start is done, and on a slow or busy computer it is not. Then close it after all.
  dock = pkgs.gnomeExtensions.dash-to-dock.overrideAttrs (old: {
    patches = (old.patches or [ ]) ++ [ ../patches/dash-to-dock-overview.patch ];
  });

  keyboard = config.services.xserver.xkb;
  wallpaper = "file:///run/current-system/sw/share/wallpapers/daw-os.png";
  extension = {
    dock = "dash-to-dock@micxgx.gmail.com";
    tray = "appindicatorsupport@rgcjonas.gmail.com"; # the Latency Checker's icon, and Wine's
  };
in
{
  options.daw.dconf = lib.mkOption {
    type = lib.types.attrsOf (lib.types.attrsOf lib.types.raw);
    default = { };
    description = "GNOME's settings, by dconf folder. One database, so that modules can overrule each other.";
  };
  options.daw.gtkCss = lib.mkOption {
    type = lib.types.nullOr lib.types.lines;
    default = null;
    description = "CSS for GTK 4 programs, which take a theme from no other place.";
  };

  config = lib.mkIf (profile.desktop == "gnome") {
    services.desktopManager.gnome.enable = true;
    services.displayManager.gdm.enable = true;

    # On a slow start, such as from a USB stick, two things make GDM put a sign-in screen in front of
    # the desktop that is loading:
    # 1. It waits only ten seconds for the main graphics card, and signs in twice if that comes later.
    #    So GDM starts when udev is done with that card, or when it is done with all devices.
    # 2. It closes the start-up picture ten seconds after the desktop has begun, and that switches to
    #    the first console. So the picture ends before GDM starts; it stays visible until then.
    systemd.services.display-manager = {
      serviceConfig.TimeoutStartSec = 300;
      preStart = ''
        ${config.systemd.package}/bin/udevadm settle --timeout=240 &
        while kill -0 $! 2>/dev/null; do
          for vga in /sys/class/drm/card*/device/boot_vga; do
            if [ -e "$vga" ] && [ "$(<"$vga")" = 1 ]; then
              number=$(<"''${vga%/device/boot_vga}/dev")
              if [ -e "/run/udev/data/c$number" ]; then break 2; fi
            fi
          done
          ${pkgs.coreutils}/bin/sleep 0.25
        done
        kill $! 2>/dev/null || true
      ''
      + lib.optionalString config.boot.plymouth.enable ''
        if ${config.boot.plymouth.package}/bin/plymouth --ping; then
          ${config.boot.plymouth.package}/bin/plymouth quit --retain-splash || true
          ${pkgs.coreutils}/bin/timeout 10 ${config.boot.plymouth.package}/bin/plymouth --wait || true
        fi
      '';
    };

    # What a studio computer has no use for. The indexer would read the disk while you record.
    services.gnome = {
      gnome-initial-setup.enable = false;
      gnome-browser-connector.enable = false;
      gnome-remote-desktop.enable = false;
      gnome-user-share.enable = false;
      localsearch.enable = false;
      rygel.enable = false;
    };
    services.dleyna.enable = false;
    environment.gnome.excludePackages = [
      pkgs.gnome-tour
      pkgs.gnome-console # Ptyxis can be see-through and have your colours
      pkgs.epiphany # Firefox is there
      pkgs.gnome-connections
      pkgs.gnome-contacts
      pkgs.gnome-maps
      pkgs.gnome-music
      pkgs.gnome-weather
    ];
    environment.systemPackages = [
      pkgs.ptyxis
      dock
      pkgs.gnomeExtensions.appindicator
    ]
    ++ lib.optional (!mac) pkgs.adw-gtk3;

    # For .desktop entries that ask for a terminal, such as the installer.
    xdg.terminal-exec = {
      enable = true;
      settings.default = [ "org.gnome.Ptyxis.desktop" ];
    };

    # From a USB stick or on an old computer the desktop needs longer than the usual 90 seconds.
    systemd.user.services."org.gnome.Shell@" = {
      overrideStrategy = "asDropin";
      enableDefaultPath = false; # else NixOS replaces the PATH of everything the desktop starts
      serviceConfig.TimeoutStartSec = 300;
    };

    # System-wide defaults. A user's own settings still win.
    programs.dconf.profiles.user.databases = [ { settings = config.daw.dconf; } ];
    daw.dconf = {
      "org/gnome/desktop/interface" = {
        color-scheme = if dark then "prefer-dark" else "default";
        accent-color = nearest;
        gtk-theme = lib.mkDefault (if dark then "adw-gtk3-dark" else "adw-gtk3");
        icon-theme = config.daw.iconTheme;
        cursor-theme = config.daw.cursorTheme;
        cursor-size = mkInt32 t.cursorSize;
        font-name = "${t.font} ${toString t.fontSize}";
        document-font-name = "${t.font} ${toString t.fontSize}";
        monospace-font-name = "${t.mono} ${toString t.monoSize}";
      };
      "org/gnome/desktop/wm/preferences" = {
        button-layout = lib.mkDefault ":minimize,maximize,close";
        titlebar-font = "${t.font} Bold ${toString t.fontSize}";
      };
      "org/gnome/desktop/background" = {
        picture-uri = wallpaper;
        picture-uri-dark = wallpaper;
      };
      "org/gnome/desktop/screensaver".picture-uri = wallpaper;
      "org/gnome/desktop/input-sources".sources = [
        (mkTuple [
          "xkb"
          (keyboard.layout + lib.optionalString (keyboard.variant != "") "+${keyboard.variant}")
        ])
      ]
      ++ map (
        language: mkTuple [ "ibus" { chinese = "libpinyin"; japanese = "mozc-on"; korean = "hangul"; }.${language} ]
      ) profile.locale.inputMethod;
      # Never asleep in the middle of a take. On battery it still saves power.
      "org/gnome/settings-daemon/plugins/power".sleep-inactive-ac-type = lib.mkDefault "nothing";

      "org/gnome/shell" = {
        enabled-extensions = lib.attrValues extension ++ config.daw.gnomeExtensions;
        favorite-apps = map (name: "${name}.desktop") config.daw.taskbarPins;
        welcome-dialog-last-shown-version = "999"; # no tour at the first sign-in
      };
      "org/gnome/shell/extensions/dash-to-dock" = {
        dock-position = if t.panelPosition == "top" && !mac then "TOP" else "BOTTOM";
        dock-fixed = true;
        extend-height = !t.panelFloating && !mac;
        always-center-icons = t.panelCentred;
        dash-max-icon-size = mkInt32 { small = 32; normal = 44; large = 60; }.${t.panelSize};
        transparency-mode = { adaptive = "DYNAMIC"; opaque = "FIXED"; translucent = "FIXED"; }.${t.panelOpacity};
        background-opacity = mkDouble (if t.panelOpacity == "opaque" then "1.0" else "0.6");
        show-apps-at-top = !mac;
        show-trash = mac;
        show-mounts = false;
        click-action = "minimize-or-previews";
        running-indicator-style = "DOTS";
        disable-overview-on-startup = true;
        hot-keys = true; # Meta+1 to Meta+9, as in Windows
      };

      # Keys of Windows that GNOME does not have. Meta+L it has.
      "org/gnome/settings-daemon/plugins/media-keys" = {
        home = [ "<Super>e" ]; # the program that opens folders
        control-center = [ "<Super>i" ];
        custom-keybindings = [
          "/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/task-manager/"
        ];
      };
      "org/gnome/desktop/wm/keybindings".show-desktop = [ "<Super>d" ];
      "org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/task-manager" = {
        name = "Task Manager";
        command = "gnome-system-monitor";
        binding = "<Control><Shift>Escape";
      };
      "org/gnome/shell/keybindings".show-screenshot-ui = [
        "Print"
        "<Shift><Super>s"
      ];

      "org/gnome/Ptyxis" = {
        default-profile-uuid = terminalProfile;
        profile-uuids = [ terminalProfile ];
        interface-style = "system";
      };
      "org/gnome/Ptyxis/Profiles/${terminalProfile}" = {
        label = "DAW-OS";
        opacity = mkDouble (toString (t.terminalOpacity / 100.0));
        palette = if custom then "daw-os" else "gnome";
      };
    };

    # GTK 4 and Ptyxis look for these in the home folder only. "L" makes a link where there is no
    # file yet, so a user's own file stays.
    daw.gtkCss = lib.mkIf custom gtkColors;
    environment.etc = {
      "daw-os/gtk-4.0.css" = lib.mkIf (config.daw.gtkCss != null) { text = config.daw.gtkCss; };
      "daw-os/gtk-3.0.css" = lib.mkIf custom { text = gtkColors; };
      "daw-os/terminal.palette" = lib.mkIf custom { text = palette; };
    };
    systemd.user.tmpfiles.rules =
      lib.optional (config.daw.gtkCss != null) "L %h/.config/gtk-4.0/gtk.css - - - - /etc/daw-os/gtk-4.0.css"
      ++ lib.optionals custom [
        "L %h/.config/gtk-3.0/gtk.css - - - - /etc/daw-os/gtk-3.0.css"
        "L %h/.local/share/org.gnome.Ptyxis/palettes/daw-os.palette - - - - /etc/daw-os/terminal.palette"
      ];
  };
}
