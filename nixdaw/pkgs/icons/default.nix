# The two DAW-OS icon packs, drawn for DAW-OS by SannyGrooves, and the icons imported in the ISO
# builder. The zips hold icon theme folders;
# tools/studio/icons.py checks and tidies an imported one before it comes here.
{
  lib,
  runCommand,
  gtk3,
  unzip,
  zip ? null,
}:
runCommand "daw-os-icons"
  {
    nativeBuildInputs = [
      gtk3
      unzip
    ];
  }
  ''
    mkdir -p $out/share/icons
    cd $out/share/icons
    unzip -q ${./daw-os.zip}
    unzip -q ${./daw-os-glass.zip}
    ${lib.optionalString (zip != null) "unzip -qo ${zip}"}
    for theme in *; do
      gtk-update-icon-cache --quiet --force "$theme" || true
    done
  ''
