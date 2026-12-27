# Does NixOS accept each recipe of lib/recipes.json on its own? Used by scripts/check-systems.sh.
# "from" and "to" take a part of the list, because each one needs memory until the end.
{
  dir,
  from,
  to,
}:
let
  flake = builtins.getFlake "path:${dir}";
  lib = flake.inputs.nixpkgs.lib;
  try =
    recipe:
    let
      # The same text as the page makes.
      file = builtins.toFile "custom.nix" ''
        { config, pkgs, lib, ... }:
        lib.mkMerge [
          {
        ${lib.concatStringsSep "\n" recipe.lines}
          }
        ]
      '';
      # This one adds to the encrypted disk that daw-os-install writes down.
      disk = lib.optional (recipe.id == "tpm-fido") { boot.initrd.luks.devices.daw-os.device = "/dev/x"; };
      system = flake.nixosConfigurations.installed.extendModules { modules = [ file ] ++ disk; };
    in
    (builtins.tryEval system.config.system.build.toplevel.drvPath).success;
in
map (recipe: recipe.id) (
  lib.filter (recipe: !try recipe) (lib.sublist from (to - from) (lib.importJSON "${dir}/lib/recipes.json"))
)
