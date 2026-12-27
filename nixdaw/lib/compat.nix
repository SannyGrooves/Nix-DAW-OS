# Whether NixOS can make each part that profile.json chooses, without building anything:
#   nix eval --json .#compatibility
# tools/studio/compat.py turns the answers into advice, before a build of an hour stops at one of them.
{ lib, nixpkgs, system, profile }:
let
  # `strict` is what the ISO gets. `open` also takes proprietary programs, to tell those from broken ones.
  open = import nixpkgs { inherit system; config = { allowUnfree = true; nvidia.acceptLicense = true; }; };
  strict = if profile.unfree then open else nixpkgs.legacyPackages.${system};

  try = value: builtins.tryEval value;
  builds = package: (try (builtins.seq package.drvPath true)).success;
  is = package: name: let found = try (package.meta.${name} or false); in found.success && found.value == true;
  why =
    package:
    if is package "broken" then
      "broken"
    else if is package "insecure" then
      "insecure"
    else if is package "unsupported" then
      "unsupported"
    else
      "broken";

  state =
    name:
    let
      path = lib.splitString "." name;
      # A renamed or removed package is still there, as an error.
      there = try (lib.hasAttrByPath path open);
      found = try (lib.getAttrFromPath path open);
    in
    if !(there.success && there.value) then
      { state = "missing"; }
    else if !found.success then
      { state = "removed"; }
    else if !lib.isDerivation found.value then
      { state = "notPackage"; }
    else if !builds found.value then
      { state = why found.value; }
    else if !builds (lib.getAttrFromPath path strict) then
      { state = "unfree"; }
    else
      {
        state = "ok";
        # Where cache.nixos.org has it, when NixOS made it. Some small parts are always made here.
        path = if is found.value "unfree" || !(found.value.allowSubstitutes or true) then null else builtins.unsafeDiscardStringContext found.value.outPath;
      };

  kernels = lib.unique ([ profile.kernel ] ++ map (entry: entry.kernel or profile.kernel) profile.boot.entries);
  packagesFor = {
    default = open.linuxPackages;
    latest = open.linuxPackages_latest;
    zen = open.linuxPackages_zen;
    realtime = open.linuxPackages; # the same version, with another setting
  };
  good = package: if is package "broken" || !builds package then "broken" else "ok";
in
{
  packages = lib.genAttrs (lib.unique (
    profile.audio.daws
    ++ profile.audio.plugins
    ++ profile.packages
    ++ lib.optional (profile.windows.enable && profile.windows.manager != "") profile.windows.manager
  )) state;
  drivers = lib.genAttrs kernels (kernel: lib.genAttrs profile.hardware.extraDrivers (name: good packagesFor.${kernel}.${name}));
}
