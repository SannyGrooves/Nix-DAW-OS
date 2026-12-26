# The theme editor's settings: colours, fonts, cursor, terminal and icons.
# Colours of your own go through the theme SDK (github.com/SannyGrooves/nixos-theme-sdk, a copy of
# Stylix). Without them the desktop has KDE's own Breeze colours and the SDK is not used at all.
{ config, lib, pkgs, profile, flakeSelf, ... }:
let
  t = profile.theme;
  looks = lib.importJSON ../lib/looks.json;
  custom = t.colors != [ ];
  plasma = profile.desktop == "plasma";
  mac = t.macStyle != "off"; # brings its own icons and pointer: mac-style.nix
  glass = plasma && t.glassEffect != "off"; # the effect is a part of KDE's window manager
  dark = t.mode == "dark";

  names = map (n: "base0${lib.toHexString n}") (lib.range 0 15);
  breeze = {
    scheme = "Breeze";
    author = "KDE";
  }
  // lib.listToAttrs (
    lib.zipListsWith lib.nameValuePair names (
      if dark then
        [ "232627" "31363b" "3f4449" "7f8c8d" "a1a9b1" "fcfcfc" "fcfcfc" "ffffff" "ed1515" "f67400" "fdbc4b" "11d116" "1abc9c" "1d99f3" "9b59b6" "c0392b" ]
      else
        [ "ffffff" "eff0f1" "d5d8db" "7f8c8d" "4d5459" "232627" "232627" "000000" "bf0303" "b35400" "8a6400" "0e7a34" "0f7d6a" "0f6cb6" "7d3c98" "8e2b20" ]
    )
  );
  scheme = {
    scheme = "DawOsTheme"; # letters only: the SDK makes a file name of it
    author = "DAW-OS theme editor";
  }
  // lib.listToAttrs (lib.zipListsWith lib.nameValuePair names t.colors);
  terminal = if custom then scheme else breeze;

  font = name: list: {
    inherit name;
    package = pkgs.${list.${name}};
  };
  # One cursor from a package that has twelve of them.
  cursorPackage =
    let
      from = looks.cursors.${t.cursor}.package;
    in
    if mac || (from == "" && plasma) then
      null
    else
      pkgs.runCommandLocal "daw-os-cursor" { } ''
        mkdir -p $out/share/icons
        cp -r ${if from == "" then pkgs.kdePackages.breeze else pkgs.${from}}/share/icons/${t.cursor} $out/share/icons/
      '';

  sdk = flakeSelf.inputs.theme-sdk;
  options = {
    enable = true;
    autoEnable = false; # only what is named below
    polarity = t.mode;
    base16Scheme = scheme;
    fonts = {
      sansSerif = font t.font looks.fonts;
      monospace = font t.mono looks.mono;
      sizes = {
        applications = t.fontSize;
        desktop = t.fontSize;
        terminal = t.monoSize;
      };
    };
    opacity.terminal = t.terminalOpacity / 100.0;
  };
  internal = {
    inputs = { };
    paletteGenerator = pkgs.emptyDirectory; # the builder makes palettes itself
    base16 = import "${flakeSelf.inputs.base16}/lib" flakeSelf.inputs.from-yaml {
      inherit config lib pkgs;
    };
  };

  # The SDK has its KDE part for Home Manager only. This runs that part by itself, and takes the
  # package that it would have put in a home folder.
  kde = lib.evalModules {
    specialArgs = {
      inherit pkgs;
      lib = lib.extend (_: _: { hm.dag.entryAfter = _: value: value; });
    };
    modules =
      map (file: "${sdk}/stylix/${file}.nix") [ "colors" "cursor" "fonts" "opacity" "palette" "target" ]
      ++ [
        "${sdk}/modules/kde/hm.nix"
        {
          options = lib.genAttrs [ "assertions" "warnings" "lib" "xdg" "home" ] (
            _:
            lib.mkOption {
              type = lib.types.anything;
              default = { };
            }
          );
          config.home.username = "nobody";
        }
        {
          stylix = lib.mkMerge [
            options
            internal
            { targets.kde.enable = true; }
          ];
        }
      ];
  };
  kdePackage = lib.head kde.config.home.packages;
  colorFile = "${kdePackage}/share/color-schemes/DawOsTheme.colors";

  rgb = name: lib.concatStringsSep "," (map (at: toString (lib.fromHexString (lib.substring at 2 terminal.${name}))) [ 0 2 4 ]);
  # Konsole is not in the SDK. Its sixteen colours in the usual base16 order.
  konsole =
    let
      order = [ "00" "08" "0B" "0A" "0D" "0E" "0C" "05" ];
      bright = [ "03" "08" "0B" "0A" "0D" "0E" "0C" "07" ];
      section = name: base: "[${name}]\nColor=${rgb base}\n";
    in
    pkgs.runCommandLocal "daw-os-konsole"
      {
        colors = lib.concatStrings (
          [
            (section "Background" "base00")
            (section "BackgroundIntense" "base01")
            (section "BackgroundFaint" "base00")
            (section "Foreground" "base05")
            (section "ForegroundIntense" "base07")
            (section "ForegroundFaint" "base04")
          ]
          ++ lib.imap0 (n: c: section "Color${toString n}" "base${c}") order
          ++ lib.imap0 (n: c: section "Color${toString n}Intense" "base${c}") bright
          ++ lib.imap0 (n: c: section "Color${toString n}Faint" "base${c}") order
          ++ [ "[General]\nDescription=DAW-OS\nBlur=true\nOpacity=${toString (t.terminalOpacity / 100.0)}\n" ]
        );
        profile = ''
          [Appearance]
          ColorScheme=DawOs
          Font=${t.mono},${toString t.monoSize},-1,5,400,0,0,0,0,0,0,0,0,0,0,1

          [General]
          Name=DAW-OS
          Parent=FALLBACK/
        '';
      }
      ''
        mkdir -p $out/share/konsole
        printf '%s' "$colors" > $out/share/konsole/DawOs.colorscheme
        printf '%s' "$profile" > $out/share/konsole/DAW-OS.profile
      '';
  ownTerminal = custom || t.terminalOpacity < 100;

  icons = pkgs.callPackage ../pkgs/icons {
    xfce = profile.desktop == "xfce";
    zip =
      if profile.icons.set == "import" then
        pkgs.callPackage ../lib/outside-file.nix {
          name = "icons.zip";
          inherit (profile.icons) sha256;
        }
      else
        null;
  };
in
{
  imports = lib.optionals custom [
    "${sdk}/stylix/nixos"
    {
      stylix = lib.mkMerge [
        options
        internal
        {
          homeManagerIntegration.module = { };
          overlays.enable = false;
          enableReleaseChecks = false;
          targets.console.enable = true;
          targets.font-packages.enable = true;
          targets.fontconfig.enable = false; # the lines below, with or without the SDK
        }
      ];
    }
  ]
  # The glass effect: github.com/SannyGrooves/liquid-glass, the version for KDE Plasma.
  ++ lib.optionals glass [
    "${flakeSelf.inputs.liquid-glass}/nix/module.nix"
    {
      programs.liquid-glass = {
        enable = true;
        strength = t.glassEffect;
      }
      // lib.optionalAttrs (t.glassOptics != null) { refraction = t.glassOptics; }
      // lib.optionalAttrs (t.glassBlur != null) { blur = t.glassBlur; };
    }
  ];

  options.daw.iconTheme = lib.mkOption {
    type = lib.types.str;
    description = "Name of the icon theme that the desktop starts with.";
  };
  options.daw.cursorTheme = lib.mkOption {
    type = lib.types.str;
    description = "Name of the mouse pointers that the desktop starts with.";
  };
  options.daw.terminalColors = lib.mkOption {
    type = lib.types.attrsOf lib.types.str;
    readOnly = true;
    description = "base00 to base0F, for the terminal and for programs with colours of their own.";
  };
  options.daw.plasmaTheme = lib.mkOption {
    type = lib.types.str;
    readOnly = true;
    description = "Name of the Plasma style that the desktop starts with.";
  };
  options.daw.colorFile = lib.mkOption {
    type = lib.types.nullOr lib.types.str;
    readOnly = true;
    description = "The colours themselves, when they are not one of KDE's own schemes.";
  };
  options.daw.colorScheme = lib.mkOption {
    type = lib.types.str;
    readOnly = true;
    description = "Name of the KDE colour scheme that the desktop starts with.";
  };

  config = {
    daw.terminalColors = terminal;
    daw.cursorTheme = lib.mkDefault t.cursor;
    daw.iconTheme = lib.mkDefault {
      daw-os = if dark then "daw-os-dark" else "daw-os";
      daw-os-glass = if dark then "daw-os-glass-dark" else "daw-os-glass";
      fluent = if dark then "Fluent-dark" else "Fluent";
      import = profile.icons.theme;
    }.${profile.icons.set};
    daw.plasmaTheme = if glass then "liquid-glass" else "default";
    daw.colorScheme =
      if custom then
        "DawOsTheme"
      else if dark then
        "BreezeDark"
      else
        "BreezeLight";

    environment.systemPackages = [
      icons
      pkgs.fluent-icon-theme # also what the DAW-OS icons fall back to
    ]
    ++ lib.optional (plasma && custom) kdePackage
    ++ lib.optional (plasma && ownTerminal) konsole
    ++ lib.optional (cursorPackage != null) cursorPackage;

    fonts.packages = [
      (font t.font looks.fonts).package
      (font t.mono looks.mono).package
    ];
    fonts.fontconfig.defaultFonts = {
      sansSerif = [ t.font ];
      monospace = [ t.mono ];
    };

    environment.sessionVariables = {
      XCURSOR_THEME = config.daw.cursorTheme;
      XCURSOR_SIZE = toString t.cursorSize;
    };

    # System-wide defaults. A user's own settings still win.
    environment.etc = lib.optionalAttrs plasma {
      "xdg/kcminputrc".text = ''
        [Mouse]
        cursorTheme=${t.cursor}
        cursorSize=${toString t.cursorSize}
      '';
    }
    // lib.optionalAttrs (plasma && ownTerminal) {
      "xdg/konsolerc".text = ''
        [Desktop Entry]
        DefaultProfile=DAW-OS.profile
      '';
    };
    daw.colorFile = if plasma && custom then colorFile else null;
  };

}
