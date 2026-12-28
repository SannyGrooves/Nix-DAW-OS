# A file, or a folder with recursive = true, that Nix knows by its checksum only. The builder puts it in the store before a build, so
# it is never in git: these files are large, and most may not be passed on.
{ runCommandLocal, name, sha256, recursive ? false }:
runCommandLocal name
  {
    outputHashMode = if recursive then "recursive" else "flat";
    outputHashAlgo = "sha256";
    outputHash = sha256;
    allowSubstitutes = true; # daw-os-install takes it from the running image
  }
  ''
    echo "${name} is missing: build with the ISO builder or scripts/build-iso.sh"
    exit 1
  ''
