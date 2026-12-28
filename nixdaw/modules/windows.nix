# Windows programs through Wine. Impossible SDK programs are ordinary Windows .exe files.
{ flakeSelf, lib, options, pkgs, profile, ... }:
let
  # Wine 11, uses NTSYNC. "staging" is newer, with more fixes and more risk. "ableton" and "cubase"
  # have the changes other people made for those programs, and are compiled during the build.
  wine =
    {
      ableton = pkgs.callPackage "${flakeSelf.inputs.ableton-linux}/nix/wine.nix" {
        wineSrc = "${flakeSelf.inputs.ableton-linux}/vendor/wine-base-5c23dd1c.tar.zst";
        patchesDir = "${flakeSelf.inputs.ableton-linux}/patches";
        ntsyncUapi = "${flakeSelf.inputs.ableton-linux}/vendor/ntsync-uapi";
      };
      cubase = pkgs.callPackage ../pkgs/wine-cubase { patchesDir = "${flakeSelf.inputs.vstenv}/patches/wine"; };
    }
    .${profile.windows.wine} or pkgs.wineWow64Packages.${profile.windows.wine};
  inherit (profile.windows) asio;
  dpi = toString (96 * profile.windows.scale / 100);
  # yabridge is tied to its own older Wine. Keep its plugins in a separate prefix.
  wineVst = pkgs.writeShellScriptBin "wine-vst" ''
    export WINEPREFIX="''${WINEPREFIX:-$HOME/.wine-vst}"
    exec ${pkgs.wineWow64Packages.yabridge}/bin/wine "$@"
  '';
  # Windows parts for one of the two folders. winetricks has to use the Wine of that folder.
  parts = pkgs.writeShellScriptBin "nixdaw-winetricks" ''
    case "$1" in
      linux) wine=${pkgs.wineWow64Packages.yabridge} WINEPREFIX="''${NIXDAW_VST_PREFIX:-$HOME/.wine-vst}" ;;
      windows) wine=${wine} WINEPREFIX="''${WINEPREFIX:-$HOME/.wine}" ;;
      *) echo "usage: nixdaw-winetricks linux|windows PART..." >&2; exit 2 ;;
    esac
    shift
    export WINEPREFIX WINE="$wine/bin/wine" WINESERVER="$wine/bin/wineserver" WINEDEBUG=-all
    export WINEDLLOVERRIDES="mscoree,mshtml="
    # A fixed DXVK with a known checksum. "dxvk" asks GitHub for the newest one and sometimes gets a very old one.
    if [ "$1" = dxvk ]; then set -- dxvk2071; fi
    # Let the Wine of the part before finish, or this one can start in the middle of its shutdown.
    ${pkgs.coreutils}/bin/timeout 60 "$WINESERVER" -w || true
    # A country, or it asks a website where this computer is.
    exec ${pkgs.winetricks}/bin/winetricks --unattended --country=unknown "$@"
  '';
  selawik = pkgs.callPackage ../pkgs/selawik.nix { };

  # WineASIO gives Windows DAWs an ASIO driver that plays through JACK: PipeWire's, or the real server.
  jack = if profile.audio.server == "jack2" then pkgs.libjack2 else pkgs.pipewire.jack;
  wineasio = pkgs.runCommand "nixdaw-wineasio" { nativeBuildInputs = [ pkgs.patchelf ]; } ''
    mkdir -p $out/lib/wine/x86_64-windows $out/lib/wine/x86_64-unix
    ln -s ${pkgs.wineasio}/lib/wine/x86_64-windows/wineasio64.dll $out/lib/wine/x86_64-windows/
    cd $out/lib/wine/x86_64-unix
    install -m755 ${pkgs.wineasio}/lib/wine/x86_64-unix/wineasio64.dll.so .
    # Use the JACK library of the chosen sound server however the program was started.
    patchelf --add-rpath ${jack}/lib wineasio64.dll.so
    # Wine looks the driver up by the name built into it, which has no "64".
    ln -s wineasio64.dll.so wineasio.dll.so
  '';

  # Wine ships neither Segoe UI nor Consolas, and leaves the prefix's font folder empty.
  # Programs that read font files themselves (the Impossible SDK does) need one there.
  # Two spaces before each line: the part of a script that is inside an "if".
  inside = text: lib.concatMapStrings (line: "  ${line}\n") (lib.splitString "\n" (lib.removeSuffix "\n" text));
  nixdawWine = pkgs.writeShellApplication {
    name = "nixdaw-wine";
    text = lib.optionalString asio ''
      export WINEDLLPATH="${wineasio}/lib/wine''${WINEDLLPATH:+:$WINEDLLPATH}"
    ''
    + ''
      prefix="''${WINEPREFIX:-$HOME/.wine}"
      fonts="$prefix/drive_c/users/''${USER:-$(id -un)}/AppData/Local/Microsoft/Windows/Fonts"
    ''
    + (if asio then ''
      system32="$prefix/drive_c/windows/system32"
      asio="$prefix/.nixdaw-wineasio"
      if [ ! -e "$fonts/selawk.ttf" ] || [ ! -e "$asio" ]; then
    '' else ''
      if [ ! -e "$fonts/selawk.ttf" ]; then
    '')
    + inside ''
      ${wine}/bin/wineboot --init || true
      if [ -d "$prefix/drive_c/users" ]; then
        mkdir -p "$fonts"
        install -m644 ${selawik}/share/fonts/truetype/*.ttf "$fonts/"
      fi
    ''
    + lib.optionalString asio (inside ''
      if [ -d "$system32" ]; then
        install -m644 ${wineasio}/lib/wine/x86_64-windows/wineasio64.dll "$system32/"
        # /s, or it shows a box and waits until someone clicks OK.
        if ${wine}/bin/wine regsvr32 /s wineasio64.dll; then
          touch "$asio"
        fi
      fi
    '')
    + ''
      fi
    ''
    # The size of Windows programs. Once for each Wine folder, so a later choice in winecfg stays.
    + lib.optionalString (profile.windows.scale != 100) ''
      scale="$prefix/.nixdaw-scale"
      if [ -d "$prefix/drive_c" ] && [ "$(cat "$scale" 2>/dev/null)" != ${dpi} ]; then
        if ${wine}/bin/wine reg add 'HKCU\Control Panel\Desktop' /v LogPixels /t REG_DWORD /d ${dpi} /f >/dev/null; then
          echo ${dpi} > "$scale"
          # What Wine started for that still draws at the old size, so let it stop first. A program that
          # was already open keeps it running: then the new size comes at the next start.
          timeout 60 ${wine}/bin/wineserver -w || true
        fi
      fi
    ''
    + ''
      exec ${wine}/bin/wine "$@"
    '';
  };

  # Same file name as Wine's own entry, so double-clicking an .exe goes through nixdaw-wine.
  wineOpen = lib.hiPrio (
    pkgs.makeDesktopItem {
      name = "wine";
      desktopName = "Wine Windows Program Loader";
      exec = "${nixdawWine}/bin/nixdaw-wine start /unix %f";
      icon = "wine";
      noDisplay = true;
      mimeTypes = [
        "application/x-ms-dos-executable"
        "application/x-msdownload"
        "application/vnd.microsoft.portable-executable"
        "application/x-msi"
        "application/x-ms-shortcut"
        "application/x-bat"
        "application/x-mswinurl"
      ];
    }
  );

  appId = file: "nixdaw-" + lib.replaceStrings [ "." ] [ "-" ] file;
  launchers = map (
    app:
    pkgs.makeDesktopItem {
      name = appId app.file;
      desktopName = app.name;
      exec = "${nixdawWine}/bin/nixdaw-wine /etc/nixdaw/apps/${app.file}";
      icon = "application-x-ms-dos-executable";
      categories = [ "Utility" ];
    }
  ) profile.apps;

  pluginInstaller = pkgs.callPackage ../pkgs/plugin-installer { };
  pluginFile =
    item:
    pkgs.callPackage ../lib/outside-file.nix {
      name = item.file;
      inherit (item) sha256;
    };
  # VST folders with plug-ins for Windows. nixdaw-plugins copies them at the first start.
  folders = lib.filter (item: item.windows > 0) profile.pluginFolders;
  pluginFiles = pkgs.linkFarm "nixdaw-plugins" (
    map (item: {
      name = item.file;
      path = pluginFile item;
    }) profile.plugins
    ++ map (item: {
      name = item.file;
      path = pkgs.callPackage ../lib/outside-file.nix {
        name = item.file;
        inherit (item) sha256;
        recursive = true;
      };
    }) folders
    ++ [
      {
        name = "names.json";
        path = pkgs.writeText "names.json" (
          builtins.toJSON {
            installers = profile.plugins;
            inherit folders;
            inherit (profile.windows) parts;
          }
        );
      }
    ]
  );
  # The live system starts from nothing every time, so there it runs at every start.
  live = options ? isoImage;
  firstStart =
    (profile.windows.parts != [ ] || folders != [ ] || lib.any (item: item.firstStart or false) profile.plugins)
    && (!live || profile.windows.installLive);
in
lib.mkIf profile.windows.enable {
  fonts.packages = [ selawik ];
  # Live talks to Push 2 (its screen) and Push 3 over USB by itself. The number before "uaccess" has to be below 73.
  services.udev.packages = lib.optional (profile.windows.wine == "ableton") (
    pkgs.writeTextDir "lib/udev/rules.d/60-ableton-push.rules" ''
      SUBSYSTEM=="usb", ATTR{idVendor}=="2982", ATTR{idProduct}=="1967", MODE="0660", TAG+="uaccess"
      SUBSYSTEM=="usb", ATTR{idVendor}=="2982", ATTR{idProduct}=="1969", MODE="0660", TAG+="uaccess"
    ''
  );

  # Programs started from Wine's own menu entries need to find the ASIO driver too.
  environment.sessionVariables.WINEDLLPATH = lib.mkIf asio "${wineasio}/lib/wine";

  environment.systemPackages = [
    wine
    nixdawWine
    wineOpen
    pkgs.winetricks
    parts
    pluginInstaller
    (pkgs.makeDesktopItem {
      name = "nixdaw-plugin-installer";
      desktopName = "Install Windows plug-ins";
      comment = "Run many .exe and .msi plug-in installers, one after another";
      exec = "${pluginInstaller}/bin/nixdaw-plugin-installer";
      icon = "system-software-install";
      categories = [ "AudioVideo" "Audio" ];
    })
  ]
  ++ lib.optional asio pkgs.wineasio # for wineasio-settings, the driver's settings window
  ++ launchers
  ++ lib.optionals profile.windows.vstBridge [
    pkgs.yabridge
    pkgs.yabridgectl
    wineVst
  ]
  ++ lib.optional (profile.windows.manager != "") pkgs.${profile.windows.manager};

  environment.etc = lib.listToAttrs (
    map (app: {
      name = "nixdaw/apps/${app.file}";
      value.source = ../payload + "/${app.file}";
    }) profile.apps
  )
  // lib.optionalAttrs (profile.plugins != [ ] || folders != [ ] || profile.windows.parts != [ ]) {
    "nixdaw/plugins".source = pluginFiles;
  }
  // lib.optionalAttrs firstStart {
    "xdg/autostart/nixdaw-first-start.desktop".text = ''
      [Desktop Entry]
      Type=Application
      Name=Install the chosen Windows programs
      Exec=${pluginInstaller}/bin/nixdaw-plugins first-start
      Icon=system-software-install
      NoDisplay=true
      OnlyShowIn=KDE;GNOME;XFCE;
      X-KDE-autostart-phase=2
    '';
  };

  # Let "./program.exe" start in Wine.
  boot.binfmt.registrations.windows-exe = {
    recognitionType = "magic";
    magicOrExtension = "MZ";
    interpreter = "${nixdawWine}/bin/nixdaw-wine";
  };

  # Generic Linux binaries (for example the SDK's pinned llvm-mingw) expect a normal loader.
  programs.nix-ld.enable = true;
}
