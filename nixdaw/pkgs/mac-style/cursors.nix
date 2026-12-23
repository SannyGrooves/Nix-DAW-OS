# The MacTahoe mouse pointers, for both variants of the MacOSStyle theme. Not in nixpkgs.
{
  lib,
  stdenvNoCC,
  fetchFromGitHub,
}:
stdenvNoCC.mkDerivation {
  pname = "mactahoe-cursors";
  version = "0-unstable-2026-09-10";

  src = fetchFromGitHub {
    owner = "vinceliuice";
    repo = "MacTahoe-icon-theme";
    rev = "839848b9a8a38a92a6936e30c4abe35cc6f2546d";
    hash = "sha256-NAahlBOYub0QlqkYStamoCbyWh+H5JG/iFm4Ws9EU3A=";
  };

  dontConfigure = true;
  dontBuild = true;

  # Not with cursors/install.sh: it writes to the home folder or /usr and has no option for another place.
  installPhase = ''
    runHook preInstall
    mkdir -p $out/share/icons
    cp -r cursors/dist $out/share/icons/MacTahoe-cursors
    cp -r cursors/dist-dark $out/share/icons/MacTahoe-dark-cursors
    test -e $out/share/icons/MacTahoe-cursors/cursors/default
    test -e $out/share/icons/MacTahoe-dark-cursors/cursors/default
    runHook postInstall
  '';

  meta = {
    description = "Mouse pointers that look like those of macOS Tahoe";
    homepage = "https://github.com/vinceliuice/MacTahoe-icon-theme/tree/main/cursors";
    license = lib.licenses.gpl3Plus;
    platforms = lib.platforms.linux;
  };
}
