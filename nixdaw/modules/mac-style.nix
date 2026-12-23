# "MacOSStyle theme": MacOS WhiteSur (Big Sur) or MacOS Tahoe. profile.json theme.macStyle.
# It sets the GTK, GNOME Shell, icon and pointer themes and three GNOME extensions: User Themes,
# Dash to Dock (gnome.nix has it on already) and Blur my Shell. No Apple artwork is copied into this
# repository; the themes are vinceliuice's, see pkgs/mac-style.
{ config, lib, pkgs, profile, ... }:
let
  t = profile.theme;
  mode = if t.mode == "dark" then "Dark" else "Light";
  name = if t.macStyle == "tahoe" then "MacTahoe" else "WhiteSur";

  theme = pkgs.callPackage ../pkgs/mac-style {
    variant = t.macStyle;
    shellVersion = lib.versions.major pkgs.gnome-shell.version;
  };
  # Both variants have the icons and pointers of MacTahoe.
  artwork = [
    (pkgs.callPackage ../pkgs/mac-style/icons.nix { })
    (pkgs.callPackage ../pkgs/mac-style/cursors.nix { })
  ];

  extensions = [
    pkgs.gnomeExtensions.user-themes
    pkgs.gnomeExtensions.blur-my-shell
  ];
in
{
  options.daw.gnomeExtensions = lib.mkOption {
    type = lib.types.listOf lib.types.str;
    default = [ ];
    description = "GNOME extensions that are on, besides the ones in gnome.nix.";
  };

  config = lib.mkIf (t.macStyle != "off") {
    # lib/profile.nix refuses this first; here it also holds for a system that turns GNOME off itself.
    assertions = [
      {
        assertion = config.services.desktopManager.gnome.enable && !config.services.desktopManager.plasma6.enable;
        message = "The MacOSStyle theme is made for GNOME and works on no other desktop. Set desktop to gnome, or theme.macStyle to off.";
      }
    ];

    environment.systemPackages = [ theme ] ++ artwork ++ extensions;
    daw.gnomeExtensions = map (e: e.extensionUuid) extensions;
    daw.iconTheme = "MacTahoe-${lib.toLower mode}";
    daw.cursorTheme = "MacTahoe-cursors";

    # GTK 4 programs made with libadwaita ignore gtk-theme. This is the theme's own version for them.
    daw.gtkCss = ''@import url("file://${theme}/share/daw-os/gtk-4.0-${lib.toLower mode}/gtk.css");'';

    daw.dconf = {
      "org/gnome/desktop/interface".gtk-theme = "${name}-${mode}";
      "org/gnome/desktop/wm/preferences".button-layout = "close,minimize,maximize:";
      "org/gnome/shell/extensions/user-theme".name = "${name}-${mode}";
    };
  };
}
