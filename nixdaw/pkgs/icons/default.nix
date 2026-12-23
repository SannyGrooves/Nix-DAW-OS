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
    # GNOME's programs ask for an icon under their own name. The packs have the general ones.
    for apps in */scalable/apps; do
      while read -r general program; do
        if [ -e "$apps/$general.svg" ] && [ ! -e "$apps/$program.svg" ]; then
          ln -s "$general.svg" "$apps/$program.svg"
        fi
      done <<'LIST'
    system-file-manager org.gnome.Nautilus
    utilities-terminal org.gnome.Ptyxis
    preferences-system org.gnome.Settings
    utilities-system-monitor org.gnome.SystemMonitor
    accessories-calculator org.gnome.Calculator
    accessories-text-editor org.gnome.TextEditor
    accessories-character-map org.gnome.Characters
    LIST
    done
    for theme in *; do
      gtk-update-icon-cache --quiet --force "$theme" || true
    done
  ''
