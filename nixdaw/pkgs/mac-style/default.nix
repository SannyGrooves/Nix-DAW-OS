# The two themes of "MacOSStyle theme", by vinceliuice: WhiteSur (macOS Big Sur) and MacTahoe
# (macOS Tahoe). Each package holds the GTK 3, GTK 4 and GNOME Shell theme, light and dark.
#
# Upstream's install.sh runs inside the build only, with a home folder that is thrown away. Its
# "--libadwaita" part would write to ~/.config/gtk-4.0; that goes to share/daw-os/gtk-4.0-light
# and -dark instead, and modules/mac-style.nix gives it to new accounts.
{
  lib,
  stdenvNoCC,
  fetchFromGitHub,
  dialog,
  glib,
  getent,
  jdupes,
  libxml2,
  sassc,
  util-linux,
  variant, # whitesur | tahoe
  shellVersion, # the GNOME Shell this is for, such as "51"
}:
let
  source =
    {
      whitesur = {
        name = "WhiteSur";
        license = "WhiteSur-gtk-theme";
        version = "2026-09-10-unstable-2026-09-11";
        rev = "d5782652d412137e26fb8ff55b55a5572e4c6995";
        hash = "sha256-EXbM+Ke3GIlQ3YhxlyJiQqK0KrXPjwQOQXIgDz5r6QQ=";
      };
      tahoe = {
        name = "MacTahoe";
        license = "MacTahoe-gtk-theme";
        version = "2026-09-10-unstable-2026-09-28";
        rev = "1e45e19f510edb8cde18fa84d6cd5319f60b086b";
        hash = "sha256-6a42HU49N4ChSm4AyW7i6FYAIENZzDogpZzM51muCbg=";
      };
    }
    .${variant};
in
stdenvNoCC.mkDerivation {
  pname = "${lib.toLower source.name}-gtk-theme";
  inherit (source) version;

  src = fetchFromGitHub {
    owner = "vinceliuice";
    repo = "${source.name}-gtk-theme";
    inherit (source) rev hash;
  };

  nativeBuildInputs = [
    dialog
    getent
    glib
    jdupes
    libxml2
    sassc
    util-linux
  ];

  # Without gnome-shell to ask, the script assumes version 48.
  postPatch = ''
    patchShebangs .
    sed -i 's/^SUDO_BIN=.*/SUDO_BIN=false/' libs/lib-core.sh
    substituteInPlace libs/lib-core.sh \
      --replace-fail 'SHELL_VERSION="48"' 'SHELL_VERSION="${shellVersion}"' \
      --replace-fail 'MY_HOME=$(getent passwd "''${MY_USERNAME}" | cut -d: -f6)' 'MY_HOME=$HOME'
  '';

  dontConfigure = true;
  dontBuild = true;

  installPhase = ''
    runHook preInstall
    export HOME=$TMPDIR/home
    mkdir -p $HOME $out/share/themes $out/share/daw-os

    # "simple": the round mark in the top bar is not Apple's logo.
    ./install.sh --dest $out/share/themes --opacity normal --libadwaita \
      ${lib.optionalString (variant == "tahoe") "--blur"} --gnome-shell -i simple

    for mode in Light Dark; do
      to=$out/share/daw-os/gtk-4.0-''${mode,,}
      mkdir $to
      cp $HOME/.config/gtk-4.0/gtk-$mode.css $to/gtk.css
      cp -r $HOME/.config/gtk-4.0/{assets,windows-assets} $to/
    done

    # Parts for desktops that DAW-OS does not have.
    rm -rf $out/share/themes/*/{cinnamon,gtk-2.0,labwc,metacity-1,plank,unity,xfwm4} $out/share/themes/*-*hdpi
    jdupes --quiet --link-soft --recurse $out/share

    # A half-made theme would show up as a broken desktop, so stop here instead.
    for mode in Light Dark; do
      for part in gnome-shell/gnome-shell.css gtk-3.0/gtk.css gtk-4.0/gtk.css; do
        test -s $out/share/themes/${source.name}-$mode/$part
      done
      test -s $out/share/daw-os/gtk-4.0-''${mode,,}/gtk.css
    done
    install -Dm644 COPYING $out/share/licenses/${source.license}/COPYING
    runHook postInstall
  '';

  passthru.themeName = source.name;

  meta = {
    description = "GTK and GNOME Shell theme that looks like macOS";
    homepage = "https://github.com/vinceliuice/${source.name}-gtk-theme";
    license = lib.licenses.mit;
    platforms = lib.platforms.linux;
  };
}
