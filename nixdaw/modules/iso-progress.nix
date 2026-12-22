# Say how far the ISO is while it is written.
# Packing the system is one step of 5 to 40 minutes. mksquashfs prints nothing during it
# unless a person watches, so the build looks as if it hangs. `nix build` shows the last
# line on its status line, `nix build -L` and the builder show all of them.
{ config, lib, pkgs, ... }:
{
  # Read by the build of the ISO, which stops when the text it looks for has changed.
  system.build.isoImageWithProgress = config.system.build.isoImage.overrideAttrs (old: {
    squashfsCommand =
      assert lib.assertMsg (lib.hasInfix "-processors $NIX_BUILD_CORES" old.squashfsCommand)
        "modules/iso-progress.nix: NixOS now packs the ISO in another way";
      "set -o pipefail\n"
      # At most 2 GiB for its own cache; the default is a quarter of the memory.
      + lib.replaceStrings
        [ "-processors $NIX_BUILD_CORES" ]
        [ "-processors $NIX_BUILD_CORES -mem 2G -percentage" ]
        (lib.removeSuffix "\n" old.squashfsCommand)
      + " | ${pkgs.runtimeShell} ${./iso-progress.sh} $(($(cat $closureInfo/total-nar-size) >> 20))\n";
  });
}
