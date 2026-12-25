# TwinDesk: one mouse and keyboard, clipboard, files and screens for this computer, your other
# computers and your phone. Its repository brings the package and the NixOS module; this file only
# fills in what DAW-OS knows. Nothing here is on a system that does not choose it in profile.json.
{ config, lib, pkgs, options, profile, flakeSelf, ... }:
let
  twindesk = flakeSelf.inputs.twindesk;
in
{
  imports = lib.optional profile.twinDesk twindesk.nixosModules.default;

  config = lib.optionalAttrs profile.twinDesk {
    programs.twindesk = {
      enable = true;
      # Only this person can run the helper that reads the mouse and keyboard.
      user = if options ? daw.user then config.daw.user else "nixos"; # the live image has no daw.user
      # "Open at login" remembers this path. The one in the store would keep starting the old
      # version after an update.
      package = twindesk.packages.${pkgs.stdenv.hostPlatform.system}.twindesk.overrideAttrs {
        postInstall = ''
          substituteInPlace $out/bin/twindesk \
            --replace-fail "TWINDESK_BIN='$out/bin/twindesk'" "TWINDESK_BIN='/run/current-system/sw/bin/twindesk'"
        '';
      };
    };
  };
}
