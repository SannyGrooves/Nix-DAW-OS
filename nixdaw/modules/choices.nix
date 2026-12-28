# Choices about the desktop, language, browser and network that the desktops share.
# Nothing here is on by default. What only one desktop knows is under its own heading.
{ config, lib, pkgs, profile, ... }:
let
  inherit (profile) desktopSettings browser;
  gnome = profile.desktop == "gnome";
  plasma = profile.desktop == "plasma";
  xfce = profile.desktop == "xfce";
  removable = lib.attrNames (lib.importJSON ../lib/desktop-programs.json).${profile.desktop};
  remove = lib.intersectLists removable profile.desktopRemove;

  kinds = {
    audio = [ "audio/wav" "audio/x-wav" "audio/vnd.wave" "audio/flac" "audio/x-flac" "audio/mpeg" "audio/mp4" "audio/aac" "audio/ogg" "audio/x-vorbis+ogg" "audio/x-opus+ogg" "audio/aiff" "audio/x-aiff" ];
    midi = [ "audio/midi" "audio/x-midi" ];
    video = [ "video/mp4" "video/x-matroska" "video/webm" "video/quicktime" "video/x-msvideo" "video/mpeg" ];
    web = [ "text/html" "application/xhtml+xml" "x-scheme-handler/http" "x-scheme-handler/https" ];
  };
  chosenApps = lib.filterAttrs (_: name: name != "") profile.defaultApps;

  typing = profile.locale.inputMethod;
  pick = table: map (language: table.${language}) typing;
  layout = lib.replaceStrings [ ":" ] [ "-" ] profile.locale.keyboard;

  ports =
    kind:
    lib.concatMap (
      line:
      let
        found = builtins.match "${kind}:([0-9]+)(-([0-9]+))?" line;
        first = lib.toInt (lib.head found);
        last = lib.last found;
      in
      lib.optional (found != null) {
        from = first;
        to = if last == null then first else lib.toInt last;
      }
    ) profile.network.openPorts;

  kwin = lib.optionalAttrs desktopSettings.nightLight { NightColor.Active = true; }
  // lib.optionalAttrs (desktopSettings.windowButtons != "standard") {
    "org.kde.kdecoration2" =
      if desktopSettings.windowButtons == "left" then
        { ButtonsOnLeft = "XIA"; ButtonsOnRight = ""; }
      else
        { ButtonsOnLeft = ""; ButtonsOnRight = "X"; };
  }
  // lib.optionalAttrs (typing != [ ]) {
    Wayland.InputMethod = "/run/current-system/sw/share/applications/org.fcitx.Fcitx5.desktop";
  };
in
{
  environment.gnome.excludePackages = lib.mkIf gnome (map (name: pkgs.${name}) remove);
  environment.plasma6.excludePackages = lib.mkIf plasma (map (name: pkgs.kdePackages.${name}) remove);
  environment.xfce.excludePackages = lib.mkIf xfce (map (name: pkgs.${name}) remove);

  xdg.mime.defaultApplications = lib.concatMapAttrs (
    kind: name: lib.genAttrs kinds.${kind} (_: "${name}.desktop")
  ) chosenApps;
  # A name without a program would do nothing, and nobody would know why.
  environment.extraSetup = lib.mkIf (chosenApps != { }) (
    lib.concatStrings (
      lib.mapAttrsToList (kind: name: ''
        if [ ! -e $out/share/applications/${name}.desktop ]; then
          echo "profile.json: defaultApps.${kind}: there is no program ${name}.desktop on this system" >&2
          exit 1
        fi
      '') chosenApps
    )
  );

  fonts.packages =
    lib.optionals (lib.elem "cjk" profile.fonts.extra) [ pkgs.noto-fonts-cjk-sans pkgs.noto-fonts-cjk-serif ]
    ++ lib.optional (lib.elem "world" profile.fonts.extra) pkgs.noto-fonts;

  # base.nix leaves out the plain Firefox when one of these is set.
  programs.firefox = lib.mkIf (browser != { homepage = ""; languages = [ ]; noTelemetry = false; }) {
    enable = true;
    languagePacks = browser.languages;
    policies =
      lib.optionalAttrs (browser.homepage != "") {
        Homepage = {
          URL = browser.homepage;
          StartPage = "homepage";
        };
      }
      // lib.optionalAttrs (browser.languages != [ ]) { RequestedLocales = browser.languages ++ [ "en-US" ]; }
      // lib.optionalAttrs browser.noTelemetry {
        DisableTelemetry = true;
        DisableFirefoxStudies = true;
        FirefoxHome = {
          SponsoredTopSites = false;
          SponsoredStories = false;
        };
      };
  };

  i18n.extraLocales = map (language: "${language}.UTF-8/UTF-8") profile.locale.more;
  services.xserver.xkb.options = lib.mkIf (profile.locale.keyboardOptions != [ ]) (
    lib.concatStringsSep "," profile.locale.keyboardOptions
  );

  # GNOME always has IBus; gnome.nix adds these to its list of keyboards. Plasma and XFCE work with Fcitx.
  i18n.inputMethod = lib.mkIf (typing != [ ]) (
    if gnome then
      {
        enable = true;
        type = "ibus";
        ibus.engines = pick {
          chinese = pkgs.ibus-engines.libpinyin;
          japanese = pkgs.ibus-engines.mozc;
          korean = pkgs.ibus-engines.hangul;
        };
      }
    else
      {
        enable = true;
        type = "fcitx5";
        fcitx5 = {
          waylandFrontend = plasma; # XFCE is still on X11
          addons = pick {
            chinese = pkgs.kdePackages.fcitx5-chinese-addons;
            japanese = pkgs.fcitx5-mozc;
            korean = pkgs.fcitx5-hangul;
          };
          settings.inputMethod = {
            GroupOrder."0" = "Default";
            "Groups/0" = {
              Name = "Default";
              "Default Layout" = layout;
              DefaultIM = "keyboard-${layout}";
            };
          }
          // lib.listToAttrs (
            lib.imap0 (n: name: lib.nameValuePair "Groups/0/Items/${toString n}" { Name = name; }) (
              [ "keyboard-${layout}" ] ++ pick { chinese = "pinyin"; japanese = "mozc"; korean = "hangul"; }
            )
          );
        };
      }
  );

  services.printing = lib.mkIf profile.extras.printing {
    enable = true;
    drivers = [ pkgs.gutenprint pkgs.brlaser pkgs.epson-escpr2 ]; # next to driverless printing, which most printers know
  };
  services.avahi = lib.mkIf profile.extras.printing {
    enable = true;
    nssmdns4 = true; # finds network printers by name
  };

  networking.firewall = lib.mkIf (profile.network.openPorts != [ ]) {
    allowedTCPPortRanges = ports "tcp";
    allowedUDPPortRanges = ports "udp";
  };

  # niri, from your own NixOS settings, makes itself the first session. It stops the build next to Plasma,
  # and takes the place of GNOME. The desktop of this profile stays the first one.
  services.displayManager.defaultSession = lib.mkIf (config.programs.niri.enable && !xfce) (lib.mkOverride 900 profile.desktop);

  daw.dconf = lib.mkIf gnome {
    "org/gnome/settings-daemon/plugins/color" = lib.mkIf desktopSettings.nightLight { night-light-enabled = true; };
    "org/gnome/desktop/wm/preferences" = lib.mkIf (desktopSettings.windowButtons != "standard") {
      button-layout = lib.mkForce (if desktopSettings.windowButtons == "left" then "close,minimize,maximize:" else ":close");
    };
    "org/gnome/desktop/interface" = lib.mkIf (desktopSettings.screenScale != 0) {
      scaling-factor = lib.gvariant.mkUint32 (desktopSettings.screenScale / 100);
    };
    "org/gnome/desktop/input-sources" = lib.mkIf (profile.locale.keyboardOptions != [ ]) {
      xkb-options = profile.locale.keyboardOptions;
    };
  };

  environment.etc."xdg/kwinrc" = lib.mkIf (plasma && kwin != { }) { text = lib.generators.toINI { } kwin; };
}
