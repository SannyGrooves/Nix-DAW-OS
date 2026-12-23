# The file manager. profile.json "fileManager": rustyfiles (the default, built from source; see
# pkgs/rustyfiles) or Dolphin, which comes with Plasma. Dolphin is installed either way.
{ lib, pkgs, profile, ... }:
let
  rusty = profile.fileManager == "rustyfiles";
  rustyfiles = pkgs.callPackage ../pkgs/rustyfiles { };
  entry = "com.rustyfiles.linux.desktop";

  # "Show in folder". rustyfiles does not answer it, and Dolphin would: this takes its place.
  bridge = pkgs.callPackage ../pkgs/rustyfiles/bridge.nix {
    inherit rustyfiles;
    inherit (pkgs.kdePackages) dolphin;
  };

  # Win+E is Dolphin's in Plasma. It goes to rustyfiles, the same way as Task Manager's key in
  # desktop.nix: Plasma's shortcut service reads the .desktop entries, not /etc/xdg.
  keys = lib.hiPrio (
    pkgs.runCommand "nixdaw-file-manager-key" { } ''
      for dir in applications kglobalaccel; do
        mkdir -p $out/share/$dir
        substitute ${pkgs.kdePackages.dolphin}/share/applications/org.kde.dolphin.desktop \
          $out/share/$dir/org.kde.dolphin.desktop --replace-fail "X-KDE-Shortcuts=Meta+E" ""
        sed 's/^Exec=rustyfiles %F$/&\nX-KDE-Shortcuts=Meta+E/' \
          ${rustyfiles}/share/applications/${entry} > $out/share/$dir/${entry}
        grep -qx 'X-KDE-Shortcuts=Meta+E' $out/share/$dir/${entry}
      done
    ''
  );
in
{
  options.daw.taskbarPins = lib.mkOption {
    type = lib.types.listOf lib.types.str;
    readOnly = true;
    description = "profile.json taskbar.pinned, without a file manager that is not installed.";
  };

  config = lib.mkMerge [
    {
      daw.taskbarPins =
        if rusty then
          profile.taskbar.pinned
        else
          lib.unique (
            map (pin: if pin + ".desktop" == entry then "org.kde.dolphin" else pin) profile.taskbar.pinned
          );
    }
    (lib.mkIf rusty {
      environment.systemPackages = [
        rustyfiles
        (lib.hiPrio bridge)
        keys
      ];

      # What opens a folder: from the desktop, the browser's downloads, other programs.
      xdg.mime.defaultApplications."inode/directory" = entry;

      systemd.user.services.nixdaw-filemanager1 = {
        description = "Show in folder, answered by rustyfiles";
        partOf = [ "graphical-session.target" ];
        # The session's own PATH, so that rustyfiles can start other programs.
        enableDefaultPath = false;
        serviceConfig = {
          Type = "dbus";
          BusName = "org.freedesktop.FileManager1";
          ExecStart = lib.getExe bridge;
          # Stopping this must not close the windows it opened.
          KillMode = "process";
        };
      };
    })
  ];
}
