# VST folders: plug-ins without an installer, uploaded in the ISO builder. The Linux ones are in
# /run/current-system/sw/lib/{vst3,vst,clap,lv2,ladspa}, where audio.nix lets programs look. The
# Windows ones are in windows.nix.
{ config, lib, pkgs, profile, ... }:
let
  # What plug-ins made for other Linux systems expect to find in /usr/lib.
  libraries = with pkgs; [
    stdenv.cc.cc.lib
    alsa-lib
    atk
    bzip2
    cairo
    curl
    dbus
    expat
    fontconfig
    freetype
    fribidi
    gdk-pixbuf
    glib
    gtk3
    harfbuzz
    libGL
    libice
    libjack2
    libpng
    libsm
    libuuid
    libx11
    libxcb
    libxcb-cursor
    libxcb-image
    libxcb-keysyms
    libxcb-render-util
    libxcb-util
    libxcomposite
    libxcursor
    libxdamage
    libxext
    libxfixes
    libxi
    libxinerama
    libxkbcommon
    libxrandr
    libxrender
    libxtst
    openssl
    pango
    zlib
  ];
  # Libraries that plug-ins open while they run, without naming them in the file. JUCE does this.
  opened = with pkgs; [
    alsa-lib
    curl
    fontconfig
    freetype
    libGL
    libx11
    libxcursor
    libxext
    libxi
    libxinerama
    libxkbcommon
    libxrandr
    libxrender
  ];
  made =
    item:
    pkgs.stdenv.mkDerivation {
      name = "daw-os-vst-${item.file}";
      folder = pkgs.callPackage ../lib/outside-file.nix {
        name = item.file;
        inherit (item) sha256;
        recursive = true;
      };
      nativeBuildInputs = [
        pkgs.autoPatchelfHook
        pkgs.python3
      ];
      buildInputs = libraries;
      dontUnpack = true;
      # The program files stay as their makers made them, but for the place of the libraries.
      dontStrip = true;
      dontPatchELF = true;
      dontPatchShebangs = true;
      dontWrapGApps = true;
      autoPatchelfIgnoreMissingDeps = [ "*" ];
      appendRunpaths = map (library: "${lib.getLib library}/lib") opened;
      installPhase = ''
        runHook preInstall
        mkdir -p $out/share/daw-os
        python3 ${../pkgs/plugin-installer}/ready.py linux "$folder" $out ${item.file}
        # So that the folder stays on the system, for an update that makes this again.
        echo "$folder" > $out/share/daw-os/vst-folder-${item.file}
        runHook postInstall
      '';
      doInstallCheck = true;
      installCheckPhase = ''
        python3 ${../pkgs/plugin-installer}/ready.py libraries $out > $out/share/daw-os/vst-libraries-${item.file}.json
        cat $out/share/daw-os/vst-libraries-${item.file}.json
      '';
    };
  folders = map made (lib.filter (item: item.linux > 0) profile.pluginFolders);
in
{
  options.daw.pluginLibraries = lib.mkOption {
    type = lib.types.package;
    internal = true;
    description = "The libraries that uploaded plug-ins ask for and DAW-OS does not have, as JSON.";
  };
  config = {
    environment.systemPackages = folders;
    daw.pluginLibraries = pkgs.runCommandLocal "vst-libraries.json" { nativeBuildInputs = [ pkgs.jq ]; } ''
      cat /dev/null ${lib.concatMapStringsSep " " (folder: "${folder}/share/daw-os/vst-libraries-*.json") folders} | jq -s 'add // {}' > $out
    '';
  };
}
