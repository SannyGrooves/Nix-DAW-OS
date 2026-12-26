Put your Windows programs (.exe) here, list each one under "apps" in ../profile.json,
and run `git add payload` so the build can see them. File names must not contain spaces.

custom.nix holds your own NixOS settings. The builder writes it, on the page Expert.

Installers of plug-ins go in plugins/, which git ignores. Add them with the ISO builder: it also
writes their checksums.
