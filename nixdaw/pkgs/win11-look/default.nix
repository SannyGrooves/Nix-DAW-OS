# A Plasma "global theme": centred taskbar and Start button. Pictures come from pkgs/branding.
# It uses no Microsoft artwork, fonts or logos.
{
  lib,
  runCommand,
  writeText,
  iconTheme,
  colorScheme,
  plasmaTheme,
  panelPosition,
  panelSize,
  panelFloating,
  panelCentred,
  panelOpacity,
  pinned ? [ ],
}:
let
  height =
    {
      small = "2.1";
      normal = "2.6";
      large = "3.3";
    }
    .${panelSize};
  spacer = lib.optionalString panelCentred ''panel.addWidget("org.kde.plasma.panelspacer");'';
  id = "org.nixdaw.win11";

  metadata = writeText "metadata.json" (
    builtins.toJSON {
      KPackageStructure = "Plasma/LookAndFeel";
      KPlugin = {
        Id = id;
        Name = "Centred desktop";
        Description = "Centred taskbar layout";
        Version = "0.1";
        License = "MIT";
      };
    }
  );

  defaults = writeText "defaults" ''
    [kdeglobals][General]
    ColorScheme=${colorScheme}

    [kdeglobals][Icons]
    Theme=${iconTheme}

    [kdeglobals][KDE]
    widgetStyle=Breeze

    [plasmarc][Theme]
    name=${plasmaTheme}
  '';

  layout = writeText "layout.js" ''
    var panel = new Panel;
    panel.location = "${panelPosition}";
    panel.height = Math.round(gridUnit * ${height});
    panel.floating = ${lib.boolToString panelFloating};
    panel.opacity = "${panelOpacity}";

    ${spacer}

    var start = panel.addWidget("org.kde.plasma.kickoff");
    start.currentConfigGroup = ["General"];
    start.writeConfig("icon", "daw-os-logo");

    var tasks = panel.addWidget("org.kde.plasma.icontasks");
    tasks.currentConfigGroup = ["General"];
    tasks.writeConfig("launchers", ${builtins.toJSON (map (name: "applications:${name}.desktop") pinned)});

    panel.addWidget("org.kde.plasma.panelspacer");
    panel.addWidget("org.kde.plasma.systemtray");
    panel.addWidget("org.kde.plasma.digitalclock");
    panel.addWidget("org.kde.plasma.showdesktop");

    var all = desktops();
    for (var i = 0; i < all.length; i++) {
      all[i].wallpaperPlugin = "org.kde.image";
      all[i].currentConfigGroup = ["Wallpaper", "org.kde.image", "General"];
      all[i].writeConfig("Image", "file:///run/current-system/sw/share/wallpapers/daw-os.png");
    }
  '';
in
runCommand "nixdaw-win11-look" { } ''
  theme=$out/share/plasma/look-and-feel/${id}
  mkdir -p $theme/contents/layouts
  cp ${metadata} $theme/metadata.json
  cp ${defaults} $theme/contents/defaults
  cp ${layout} $theme/contents/layouts/org.kde.plasma.desktop-layout.js
''
