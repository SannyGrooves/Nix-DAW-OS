{ lib, profile, ... }:
{
  imports = [
    ./base.nix
    ./branding.nix
    ./kernel.nix
    ./hardware.nix
    ./devices.nix
    ./audio.nix
    ./audio-extras.nix
    ./plugin-folders.nix
    ./performance.nix
    ./tray.nix
    ./windows.nix
    ./desktop.nix
    ./gnome.nix
    ./xfce.nix
    ./gtk.nix
    ./mac-style.nix
    ./file-manager.nix
    ./file-manager-extras.nix
    ./theme.nix
    ./twindesk.nix
    ./smooth.nix
    ./extras.nix
    ./choices.nix
    ./impossible.nix
  ]
  # The person's own NixOS settings, on the ISO and on the installed system.
  ++ lib.optional (profile.customModule != "") (../payload + "/${profile.customModule}");
}
