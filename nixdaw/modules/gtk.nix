# The colours of GTK programs, on the desktops that are made of them: GNOME and XFCE.
{ config, lib, profile, ... }:
let
  t = profile.theme;
  xfce = profile.desktop == "xfce";
  custom = t.colors != [ ] && t.macStyle == "off"; # a macOS theme has its own colours
  c = config.daw.terminalColors;
  accent = lib.substring 1 6 t.accent;
  channels = hex: map (at: lib.fromHexString (lib.substring at 2 hex)) [ 0 2 4 ];

  # Colours of your own for GNOME's programs. adw-gtk3 reads the same names in GTK 3 programs.
  onAccent = if lib.foldl' builtins.add 0 (channels accent) > 450 then "000000" else "ffffff";
  accentColors = {
    accent_color = accent;
    accent_bg_color = accent;
    accent_fg_color = onAccent;
  };
  allColors = accentColors // {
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
  };
  css = colors: lib.concatStrings (lib.mapAttrsToList (name: hex: "@define-color ${name} #${hex};\n") colors);
  # GNOME has a setting for the accent colour. XFCE has not, so there it always comes from here.
  gtkColors = if custom then css allColors else if xfce then css accentColors else null;
in
{
  options.daw.gtkCss = lib.mkOption {
    type = lib.types.nullOr lib.types.lines;
    default = null;
    description = "CSS for GTK 4 programs, which take a theme from no other place.";
  };

  config = lib.mkIf (profile.desktop == "gnome" || xfce) {
    # GTK looks for these in the home folder only. "L" makes a link where there is no file yet, so a
    # user's own file stays.
    daw.gtkCss = lib.mkIf (gtkColors != null) gtkColors;
    environment.etc = {
      "daw-os/gtk-4.0.css" = lib.mkIf (config.daw.gtkCss != null) { text = config.daw.gtkCss; };
      "daw-os/gtk-3.0.css" = lib.mkIf (gtkColors != null) { text = gtkColors; };
    };
    systemd.user.tmpfiles.rules =
      lib.optional (config.daw.gtkCss != null) "L %h/.config/gtk-4.0/gtk.css - - - - /etc/daw-os/gtk-4.0.css"
      ++ lib.optional (gtkColors != null) "L %h/.config/gtk-3.0/gtk.css - - - - /etc/daw-os/gtk-3.0.css";
  };
}
