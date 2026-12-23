# The program that opens folders: RustyFiles, or KDE's Dolphin. Dolphin is always installed, so the
# choice can also be changed later on a running system (docs/06-desktop.md).
{ lib, pkgs, profile, flakeSelf, ... }:
let
  useRustyfiles = profile.fileManager == "rustyfiles";
  rustyfiles = pkgs.callPackage "${flakeSelf.inputs.rustyfiles}/nix/package.nix" {
    ffmpeg-headless = pkgs.ffmpeg-full; # the one that audio.nix installs, not a second one
  };

  # Meta+E for RustyFiles, and not for Dolphin as well. The shortcut has to come from the .desktop
  # entry, as in desktop.nix. "Show in folder" of other programs goes to RustyFiles' service, which
  # opens the file manager that is chosen at that moment.
  keys = lib.hiPrio (
    pkgs.runCommand "nixdaw-file-manager-keys" { } ''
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
      mkdir -p $out/share/dbus-1/services
      cp ${rustyfiles}/share/dbus-1/services/*.service $out/share/dbus-1/services/org.kde.dolphin.FileManager1.service
    ''
  );
in
{
  options.daw.taskbarPins = lib.mkOption {
    type = lib.types.listOf lib.types.str;
    readOnly = true;
    description = "profile.json taskbar.pinned, without a file manager that is not installed.";
  };

  config = {
    daw.taskbarPins =
      if useRustyfiles then
        profile.taskbar.pinned
      else
        lib.unique (
          map (pin: if pin == "com.rustyfiles.linux" then "org.kde.dolphin" else pin) profile.taskbar.pinned
        );

    environment.systemPackages = lib.optionals useRustyfiles [
      rustyfiles
      keys
      pkgs.kdePackages.kdialog # RustyFiles asks for a file or folder with it
    ];

    # System-wide defaults. A user's own choice still wins.
    xdg.mime.defaultApplications."inode/directory" =
      if useRustyfiles then "com.rustyfiles.linux.desktop" else "org.kde.dolphin.desktop";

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
