# The MacTahoe icons, for both variants of the MacOSStyle theme. Not in nixpkgs.
{
  lib,
  stdenvNoCC,
  fetchFromGitHub,
  gtk3,
  jdupes,
}:
stdenvNoCC.mkDerivation {
  pname = "mactahoe-icon-theme";
  version = "0-unstable-2026-09-10";

  src = fetchFromGitHub {
    owner = "SannyGrooves";
    repo = "NixOS-MacTahoe-icon-theme";
    rev = "839848b9a8a38a92a6936e30c4abe35cc6f2546d";
    hash = "sha256-NAahlBOYub0QlqkYStamoCbyWh+H5JG/iFm4Ws9EU3A=";
  };

  nativeBuildInputs = [
    gtk3
    jdupes
  ];

  postPatch = "patchShebangs install.sh";

  dontConfigure = true;
  dontBuild = true;
  # Slow on this many small files, and there is nothing in them to fix.
  dontPatchELF = true;
  dontPatchShebangs = true;
  dontStrip = true;
  dontRewriteSymlinks = true;
  dontDropIconThemeCache = true;

  installPhase = ''
    runHook preInstall
    export HOME=$TMPDIR
    mkdir -p $out/share/icons
    ./install.sh --dest $out/share/icons --name MacTahoe
    test -e $out/share/icons/MacTahoe-dark/index.theme
    jdupes --quiet --link-soft --recurse $out/share
    runHook postInstall
  '';

  # A few links in the icon set lead nowhere.
  postFixup = "find $out/share/icons -xtype l -delete";

  meta = {
    description = "Icons that look like macOS Tahoe";
    homepage = "https://github.com/SannyGrooves/NixOS-MacTahoe-icon-theme";
    license = lib.licenses.gpl3Plus;
    platforms = lib.platforms.linux;
  };
}
