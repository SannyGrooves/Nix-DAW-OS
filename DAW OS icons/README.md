# DAW OS icons

Two icon themes in the style of the DAW OS playhead logo, for KDE Plasma 6 and other freedesktop desktops.

| Folder | Use it on |
| --- | --- |
| `daw-os-dark` | dark desktops (the DAW OS default) |
| `daw-os` | light desktops |

## Install for one user

    mkdir -p ~/.local/share/icons
    cp -r daw-os daw-os-dark ~/.local/share/icons/
    /run/current-system/sw/libexec/plasma-changeicons daw-os-dark

The last line is for DAW OS. On other systems, or to do it by clicking, open
**System Settings > Colors & Themes > Icons** and pick **DAW OS Dark**.

## Install for every user

Copy both folders to `/usr/share/icons/`. On NixOS, put them under `share/icons/` of a package in
`environment.systemPackages`.

## What is covered

All standard freedesktop icon names, plus the common KDE toolbar, tray, folder, file type, device,
System Settings and app names. Anything else comes from Fluent or Breeze, when installed.
Programs with their own brand (Firefox, Ardour, Carla, qpwgraph, Wine) keep their own icons.

The set does not replace `daw-os-logo`, so a logo added with the DAW OS ISO builder stays in place.

## Licence

The drawings were made for DAW OS. The file names follow the freedesktop and KDE conventions.
