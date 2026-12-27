# XFCE in the style of Windows 11: profile.json desktop = "xfce". A light desktop for older computers.
# Plasma is in desktop.nix, GNOME in gnome.nix.
{ config, lib, pkgs, profile, ... }:
let
  t = profile.theme;
  s = profile.desktopSettings;
  dark = t.mode == "dark";
  c = config.daw.terminalColors;
  gtkTheme = if dark then "adw-gtk3-dark" else "adw-gtk3";
  wallpaper = "/run/current-system/sw/share/wallpapers/daw-os.png";
  twice = s.screenScale == 200;

  # XFCE's settings, as the files that its settings service reads. `value` gives a setting that has
  # settings of its own below it, and `uint` one that must be a number without a sign.
  uint = n: {
    _type = "uint";
    _value = n;
  };
  value = v: below: below // { _value = v; };
  xfconf =
    channel: settings:
    let
      esc = lib.escapeXML;
      kind =
        v:
        if builtins.isBool v then
          "bool"
        else if builtins.isInt v then
          "int"
        else if builtins.isFloat v then
          "double"
        else
          "string";
      text = v: if builtins.isBool v then lib.boolToString v else toString v;
      one =
        name: v:
        let
          group = builtins.isAttrs v;
          own = if group then v._value or null else v;
          below = lib.optionalString group (
            lib.concatStrings (lib.mapAttrsToList one (removeAttrs v [ "_value" "_type" ]))
          );
        in
        if builtins.isList own then
          ''<property name="${esc name}" type="array">${
            lib.concatMapStrings (x: ''<value type="${kind x}" value="${esc (text x)}"/>'') own
          }${below}</property>''
        else if own == null then
          ''<property name="${esc name}" type="empty">${below}</property>''
        else
          ''<property name="${esc name}" type="${v._type or (kind own)}" value="${esc (text own)}">${below}</property>'';
    in
    ''
      <?xml version="1.0" encoding="UTF-8"?>
      <channel name="${channel}" version="1.0">${lib.concatStrings (lib.mapAttrsToList one settings)}</channel>
    '';

  # XFCE keeps the wallpaper for each screen by the name of its connector, which nobody knows
  # beforehand. So yours takes the place of the picture that a new screen starts with.
  xfdesktop = pkgs.xfdesktop.overrideAttrs (old: {
    configureFlags = old.configureFlags ++ [ "--with-default-backdrop-filename=${wallpaper}" ];
  });

  # Windows' keys, on top of XFCE's own. This list has to be complete, so it starts from theirs.
  shortcuts =
    pkgs.runCommandLocal "daw-os-xfce-shortcuts" { nativeBuildInputs = [ pkgs.python3Minimal ]; }
      ''
        python3 - ${pkgs.libxfce4ui}/etc/xdg/xfce4/xfconf/xfce-perchannel-xml/xfce4-keyboard-shortcuts.xml $out <<'EOF'
        import sys
        from xml.sax.saxutils import quoteattr
        text = open(sys.argv[1]).read()
        ours = {
            "commands": {
                "Super_L": "xfce4-popup-whiskermenu",
                "<Super>e": "sh -c 'exec xdg-open \"$HOME\"'",
                "<Super>i": "xfce4-settings-manager",
                "<Super>l": "xflock4",
                "<Shift><Super>s": "xfce4-screenshooter -r",
            },
            "xfwm4": {"<Super>d": "show_desktop_key", "<Super>Left": "tile_left_key", "<Super>Right": "tile_right_key",
                      "<Super>Up": "maximize_window_key", "<Super>Down": "hide_window_key"},
        }
        lines, group, done = [], None, []
        for line in text.splitlines():
            for name in ours:
                if f'<property name="{name}" type="empty">' in line:
                    group = name
            if group and any(f"name={quoteattr(key)}" in line for key in ours[group]):
                if not line.rstrip().endswith("/>"):
                    sys.exit(f"XFCE changed this shortcut: {line}")
                continue  # ours takes its place
            lines.append(line)
            if group and '<property name="default" type="empty">' in line:
                lines += [f"      <property name={quoteattr(key)} type=\"string\" value={quoteattr(value)}/>" for key, value in ours[group].items()]
                done.append(group)
        if done != list(ours):
            sys.exit("XFCE's list of shortcuts looks different now")
        open(sys.argv[2], "w").write("\n".join(lines) + "\n")
        EOF
      '';

  icon = { small = 22; normal = 28; large = 38; }.${t.panelSize};
  opacity = { adaptive = 0.85; opaque = 1.0; translucent = 0.6; }.${t.panelOpacity};
  channel = hex: at: lib.fromHexString (lib.substring at 2 hex) / 255.0;
  panelColor =
    if t.colors != [ ] then
      c.base01
    else if dark then
      "242428"
    else
      "f3f3f3";

  gap = {
    _value = "separator";
    expand = true;
    style = uint 0;
  };
  plugins = [
    (value "whiskermenu" {
      button-icon = "daw-os-logo";
      default-category = 2; # everything, not the favourites
      menu-width = 520;
      menu-height = 560;
    })
  ]
  # Your programs in the middle, between two gaps that grow. They push the Start button along.
  ++ [ "docklike" gap ]
  ++ [ (value "systray" { square-icons = true; }) ]
  ++ lib.optional (profile.audio.server == "pipewire") (value "pulseaudio" { enable-keyboard-shortcuts = true; })
  ++ [
    "power-manager-plugin"
    (value "clock" {
      mode = uint 2;
      digital-layout = uint 1; # the time above the date
      digital-time-format = "%R";
      digital-date-format = "%x";
      digital-time-font = "${t.font} ${toString (lib.max 7 (t.fontSize - 1))}";
      digital-date-font = "${t.font} ${toString (lib.max 7 (t.fontSize - 2))}";
    })
    "showdesktop"
  ];
  allPlugins = lib.optional (t.panelCentred && !t.panelFloating) gap ++ plugins;

  palette = map (n: "#${c."base${n}"}") (
    [ "00" "08" "0B" "0A" "0D" "0E" "0C" "05" ] ++ [ "03" "08" "0B" "0A" "0D" "0E" "0C" "07" ]
  );
in
{
  options.daw.xfconf = lib.mkOption {
    type = lib.types.attrsOf (lib.types.attrsOf lib.types.anything);
    default = { };
    description = "XFCE's settings, by channel. One place, so that modules can add to each other's.";
  };

  config = lib.mkIf (profile.desktop == "xfce") {
    services.xserver = {
      enable = true;
      excludePackages = [ pkgs.xterm ];
      desktopManager.xfce.enable = true;
      displayManager.lightdm = {
        enable = true;
        background = wallpaper;
        greeters.gtk = {
          enable = true;
          theme = {
            package = pkgs.adw-gtk3;
            name = gtkTheme;
          };
          extraConfig = "font-name = ${t.font} ${toString t.fontSize}";
        };
      };
    };
    services.displayManager.defaultSession = "xfce";
    services.blueman.enable = config.hardware.bluetooth.enable; # XFCE has nothing of its own for it

    environment.pathsToLink = [ "/share/wallpapers" ];
    environment.systemPackages = [
      pkgs.adw-gtk3
      pkgs.xfce4-docklike-plugin
      pkgs.xfce4-whiskermenu-plugin
      (lib.hiPrio xfdesktop)
      pkgs.xarchiver # zip files, also for Thunar's archive plug-in
    ];
    programs.thunar = {
      plugins = [ pkgs.thunar-volman pkgs.thunar-archive-plugin ];
      # The desktop always starts Thunar, which then answers "Show in folder" of other programs. When
      # you chose another file manager, that name has to stay free for it.
      package = lib.mkIf (profile.fileManager == "rustyfiles" || profile.fileManager == "dolphin") (
        pkgs.thunar.override {
          thunar-unwrapped = pkgs.thunar-unwrapped.overrideAttrs (old: {
            postPatch = (old.postPatch or "") + ''
              substituteInPlace thunar/thunar-application.c \
                --replace-fail '"org.freedesktop.FileManager1"' '"org.xfce.Thunar.FileManager1"'
            '';
          });
        }
      );
    };

    # For .desktop entries that ask for a terminal, such as the installer.
    xdg.terminal-exec = {
      enable = true;
      settings.default = [ "xfce4-terminal.desktop" ];
    };

    # GNOME's newer programs and Firefox ask here whether the desktop is dark.
    programs.dconf.profiles.user.databases = [
      {
        settings."org/gnome/desktop/interface" = {
          color-scheme = if dark then "prefer-dark" else "default";
          gtk-theme = gtkTheme;
          icon-theme = config.daw.iconTheme;
          cursor-theme = config.daw.cursorTheme;
          cursor-size = lib.gvariant.mkInt32 t.cursorSize;
          font-name = "${t.font} ${toString t.fontSize}";
          monospace-font-name = "${t.mono} ${toString t.monoSize}";
        };
      }
    ];

    # System-wide defaults. A user's own settings still win.
    daw.xfconf = {
      xsettings = {
        Net = {
          ThemeName = gtkTheme;
          IconThemeName = config.daw.iconTheme;
        };
        Gtk = {
          FontName = "${t.font} ${toString t.fontSize}";
          MonospaceFontName = "${t.mono} ${toString t.monoSize}";
          CursorThemeName = config.daw.cursorTheme;
          CursorThemeSize = t.cursorSize;
        };
        Xft = {
          Antialias = 1;
          Hinting = 1;
          HintStyle = "hintslight";
        };
        Gdk.WindowScalingFactor = if twice then 2 else 1;
      };
      xfwm4.general = {
        theme = if twice then "Default-xhdpi" else "Default";
        title_font = "${t.font} Bold ${toString t.fontSize}";
        button_layout = { standard = "|HMC"; left = "CHM|"; close = "|C"; }.${s.windowButtons};
        workspace_count = 1; # nothing on the taskbar shows the others
      };
      xfce4-panel = {
        configver = 2;
        panels = value [ 1 ] {
          dark-mode = dark;
          panel-1 = {
            position = if t.panelPosition == "top" then "p=9;x=0;y=0" else "p=10;x=0;y=0"; # in the middle of that edge
            position-locked = true;
            # Floating: only as wide as what is on it.
            length = uint (if t.panelFloating then 1 else 100);
            length-adjust = true;
            size = uint { small = 36; normal = 46; large = 60; }.${t.panelSize};
            icon-size = uint icon;
            background-style = uint 1;
            background-rgba = map (channel panelColor) [ 0 2 4 ] ++ [ opacity ];
            plugin-ids = lib.imap1 (n: _: n) allPlugins;
          };
        };
        plugins = lib.listToAttrs (lib.imap1 (n: p: lib.nameValuePair "plugin-${toString n}" p) allPlugins);
      };
      xfce4-terminal = {
        font-use-system = false;
        font-name = "${t.mono} ${toString t.monoSize}";
        color-background = "#${c.base00}";
        color-foreground = "#${c.base05}";
        color-palette = lib.concatStringsSep ";" palette;
        misc-menubar-default = false;
      }
      // lib.optionalAttrs (t.terminalOpacity < 100) {
        background-mode = "TERMINAL_BACKGROUND_TRANSPARENT";
        background-darkness = t.terminalOpacity / 100.0;
      };
      # A clean desktop at each start, as the other two have.
      xfce4-session.general.SaveOnExit = false;
      # A USB stick is ready at once, with an icon on the desktop.
      thunar-volman = {
        automount-drives.enabled = true;
        automount-media.enabled = true;
      };
      # Never asleep in the middle of a take: 0 stands for never. On battery it still saves power.
      xfce4-power-manager.xfce4-power-manager = {
        inactivity-on-ac = uint 0;
        inactivity-on-battery = lib.mkDefault (uint 15); # minutes
      };
    };
    environment.etc =
      lib.mapAttrs' (
        channel: settings:
        lib.nameValuePair "xdg/xfce4/xfconf/xfce-perchannel-xml/${channel}.xml" { text = xfconf channel settings; }
      ) config.daw.xfconf
      // {
        "xdg/xfce4/xfconf/xfce-perchannel-xml/xfce4-keyboard-shortcuts.xml".source = shortcuts;
        # The programs on the taskbar. A program that runs gets a line below its icon.
        "xdg/xfce4/panel/docklike.rc".text = lib.generators.toINI { } {
          user = {
            pinned = lib.concatMapStrings (name: "${name};") config.daw.taskbarPins;
            forceIconSize = true;
            iconSize = icon;
            showPreviews = true;
            keyComboActive = true; # Meta+1 to Meta+9, as in Windows
            indicatorColorFromTheme = false;
            indicatorColor = t.accent;
            inactiveColor = t.accent;
          };
        };
      };

    # X11 has no night light of its own. By the clock, so that it needs no place on the map.
    systemd.user.services.daw-os-night-light = lib.mkIf s.nightLight {
      description = "Night light";
      wantedBy = [ "graphical-session.target" ];
      partOf = [ "graphical-session.target" ];
      after = [ "graphical-session.target" ];
      serviceConfig = {
        ExecStart = "${pkgs.redshift}/bin/redshift -c ${pkgs.writeText "redshift.conf" ''
          [redshift]
          temp-day=6500
          temp-night=4000
          dawn-time=06:00-07:30
          dusk-time=19:30-21:00
          adjustment-method=randr
        ''}";
        Restart = "on-failure";
        RestartSec = 10;
      };
    };
  };
}
