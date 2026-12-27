# The program that opens folders: RustyFiles, Dolphin, or the desktop's own. That one (Dolphin on
# Plasma, Files on GNOME, Thunar on XFCE) is always installed, so the choice can also be changed later
# on a running system (docs/06-desktop.md).
{ lib, pkgs, profile, flakeSelf, ... }:
let
  useRustyfiles = profile.fileManager == "rustyfiles";
  plasma = profile.desktop == "plasma";
  # GNOME and XFCE do not come with Dolphin.
  addDolphin = profile.fileManager == "dolphin" && !plasma;
  names = [ "com.rustyfiles.linux" "org.kde.dolphin" "org.gnome.Nautilus" "thunar" ];
  chosen =
    if useRustyfiles then
      "com.rustyfiles.linux"
    else if plasma || addDolphin then
      "org.kde.dolphin"
    else if profile.desktop == "xfce" then
      "thunar"
    else
      "org.gnome.Nautilus";
  # Who else offers "Show in folder": the name of the file in share/dbus-1/services.
  showService = { plasma = "org.kde.dolphin"; gnome = "org.freedesktop"; xfce = "org.xfce.Thunar"; }.${profile.desktop};
  rustyfiles = pkgs.callPackage "${flakeSelf.inputs.rustyfiles}/nix/package.nix" {
    ffmpeg-headless = pkgs.ffmpeg-full; # the one that audio.nix installs, not a second one
  };

  # A pin of another desktop's terminal, settings and so on becomes the one of this desktop.
  place = { plasma = 0; gnome = 1; xfce = 2; }.${profile.desktop};
  twins = lib.listToAttrs (
    lib.concatMap (
      same: map (other: lib.nameValuePair other (lib.elemAt same place)) (lib.remove (lib.elemAt same place) same)
    ) (lib.importJSON ../lib/looks.json).twins
  );

  # "Show in folder" of other programs goes to RustyFiles' service, which opens the file manager
  # that is chosen at that moment. The file has the name of the one it takes the place of.
  showInFolder = ''
    mkdir -p $out/share/dbus-1/services
    cp ${rustyfiles}/share/dbus-1/services/*.service \
      $out/share/dbus-1/services/${showService}.FileManager1.service
  '';
  # Meta+E for RustyFiles, and not for Dolphin as well. In Plasma the shortcut has to come from the
  # .desktop entry, as in desktop.nix. On the other two, Meta+E opens whatever opens folders.
  keys = lib.hiPrio (
    pkgs.runCommand "nixdaw-file-manager-keys" { } (
      lib.optionalString plasma ''
        ours=com.rustyfiles.linux.desktop
        dolphin=org.kde.dolphin.desktop
        for dir in applications kglobalaccel; do
          mkdir -p $out/share/$dir
          substitute ${rustyfiles}/share/applications/$ours $out/share/$dir/$ours \
            --replace-fail "[Desktop Entry]" "[Desktop Entry]
        X-KDE-Shortcuts=Meta+E"
          substitute ${pkgs.kdePackages.dolphin}/share/applications/$dolphin $out/share/$dir/$dolphin \
            --replace-fail "X-KDE-Shortcuts=Meta+E" ""
        done
      ''
      + showInFolder
    )
  );
  # On GNOME and XFCE, "Show in folder" goes to Dolphin too. Both programs offer the same service,
  # so both files have to say the same. Dolphin's own file names a unit that only Plasma starts.
  dolphinService = lib.hiPrio (
    pkgs.runCommand "nixdaw-dolphin-service" { } ''
      for name in ${showService} org.kde.dolphin; do
        install -D -m 444 ${pkgs.writeText "FileManager1.service" ''
          [D-BUS Service]
          Name=org.freedesktop.FileManager1
          Exec=${pkgs.kdePackages.dolphin}/bin/dolphin --daemon
        ''} $out/share/dbus-1/services/$name.FileManager1.service
      done
    ''
  );
in
{
  options.daw.taskbarPins = lib.mkOption {
    type = lib.types.listOf lib.types.str;
    readOnly = true;
    description = "profile.json taskbar.pinned, with the names that these programs have on this desktop.";
  };

  config = {
    # The pinned file manager is the chosen one. Settings from before RustyFiles still pin Dolphin.
    # Whoever pins the chosen one and another keeps both. tools/studio/rules.py does the same.
    daw.taskbarPins =
      let
        pins = profile.taskbar.pinned;
        missing = !(lib.elem chosen pins);
      in
      lib.unique (
        map (
          pin:
          if pin == chosen || pin == "com.rustyfiles.linux" || (missing && lib.elem pin names) then
            chosen
          else
            twins.${pin} or pin
        ) pins
      );

    environment.systemPackages = lib.optionals useRustyfiles [
      rustyfiles
      keys
      # RustyFiles asks for a file or folder with it
      (if plasma then pkgs.kdePackages.kdialog else pkgs.zenity)
    ]
    ++ lib.optionals addDolphin [
      pkgs.kdePackages.dolphin
      dolphinService
      # what Plasma adds to it: network folders, and pictures of videos and PDF files
      pkgs.kdePackages.kio-extras
      pkgs.kdePackages.ffmpegthumbs
      pkgs.kdePackages.kdegraphics-thumbnailers
    ];
    qt.enable = lib.mkIf addDolphin true; # Dolphin finds those parts through QT_PLUGIN_PATH

    # System-wide defaults. A user's own choice still wins.
    xdg.mime.defaultApplications."inode/directory" = "${chosen}.desktop";

    environment.etc."xdg/rustyfiles/settings.toml" = lib.mkIf useRustyfiles {
      text = ''
        # DAW-OS defaults. Your own choices are kept in ~/.config/rustyfiles/settings.toml.
        windows_file_explorer_theme = true
        icon_theme = "freedesktop"
        icon_theme_pack = "desktop"
        # All colours of the theme editor, not only its accent colour.
        desktop_colors = true
        # Nothing keeps running after the last window closes: no processor time next to your music.
        run_in_background = false
      '';
    };
  };
}
