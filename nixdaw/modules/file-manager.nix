# The program that opens folders: RustyFiles, or the desktop's own: Dolphin on Plasma, Files
# (Nautilus) on GNOME. The desktop's own is always installed, so the choice can also be changed
# later on a running system (docs/06-desktop.md).
{ lib, pkgs, profile, flakeSelf, ... }:
let
  useRustyfiles = profile.fileManager == "rustyfiles";
  plasma = profile.desktop == "plasma";
  own = if plasma then "org.kde.dolphin" else "org.gnome.Nautilus";
  rustyfiles = pkgs.callPackage "${flakeSelf.inputs.rustyfiles}/nix/package.nix" {
    ffmpeg-headless = pkgs.ffmpeg-full; # the one that audio.nix installs, not a second one
  };

  # A pin of the other desktop's terminal, settings and so on becomes the one of this desktop.
  twins = lib.listToAttrs (
    map (
      pair: if plasma then lib.nameValuePair (lib.last pair) (lib.head pair) else lib.nameValuePair (lib.head pair) (lib.last pair)
    ) (lib.importJSON ../lib/looks.json).twins
  );

  # "Show in folder" of other programs goes to RustyFiles' service, which opens the file manager
  # that is chosen at that moment. The file has the name of the one it takes the place of.
  showInFolder = ''
    mkdir -p $out/share/dbus-1/services
    cp ${rustyfiles}/share/dbus-1/services/*.service \
      $out/share/dbus-1/services/${if plasma then "org.kde.dolphin" else "org.freedesktop"}.FileManager1.service
  '';
  # Meta+E for RustyFiles, and not for Dolphin as well. In Plasma the shortcut has to come from the
  # .desktop entry, as in desktop.nix. GNOME's Meta+E opens whatever opens folders.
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
in
{
  options.daw.taskbarPins = lib.mkOption {
    type = lib.types.listOf lib.types.str;
    readOnly = true;
    description = "profile.json taskbar.pinned, with the names that these programs have on this desktop.";
  };

  config = {
    # The pinned file manager is the chosen one. Settings from before RustyFiles still pin Dolphin.
    # Whoever pins RustyFiles as well as the desktop's own keeps both. tools/studio/rules.py does the same.
    daw.taskbarPins =
      let
        ours = "com.rustyfiles.linux";
        pins = profile.taskbar.pinned;
        only = useRustyfiles && !(lib.elem ours pins);
      in
      lib.unique (
        map (
          pin:
          if pin == ours && !useRustyfiles then
            own
          else if only && lib.elem pin [ "org.kde.dolphin" "org.gnome.Nautilus" ] then
            ours
          else
            twins.${pin} or pin
        ) pins
      );

    environment.systemPackages = lib.optionals useRustyfiles [
      rustyfiles
      keys
      # RustyFiles asks for a file or folder with it
      (if plasma then pkgs.kdePackages.kdialog else pkgs.zenity)
    ];

    # System-wide defaults. A user's own choice still wins.
    xdg.mime.defaultApplications."inode/directory" =
      if useRustyfiles then "com.rustyfiles.linux.desktop" else "${own}.desktop";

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
