# Wine 11.17 staging with the changes of vstenv (https://github.com/dguedry/vstenv): the windows of Cubase 14 and
# newer are drawn through DirectComposition, and their sign-in needs more of the credential store.
{
  fetchFromGitHub,
  wineWow64Packages,
  patchesDir,
}:

let
  version = "11.17"; # the version the changes are made for: do not raise it alone
  staging = fetchFromGitHub {
    owner = "wine-staging";
    repo = "wine-staging";
    rev = "v${version}";
    hash = "sha256-VSYkI9XTU8Lg5UooZBlRXVQ9hVJ+YdoRr5GAc+jBDsI=";
  };
in
wineWow64Packages.staging.overrideAttrs (old: {
  inherit version;
  pname = "wine-cubase";
  src = fetchFromGitHub {
    owner = "wine-mirror";
    repo = "wine";
    rev = "wine-${version}";
    hash = "sha256-PXk0yjmLgLbZ2EGUyFoK67zmqFWL7eVQfbuCyVgyU3w=";
  };
  prePatch = ''
    patchShebangs tools
    cp -r ${staging}/patches ${staging}/staging .
    chmod -R +w patches staging
    patchShebangs ./patches/gitapply.sh
    python3 ./staging/patchinstall.py DESTDIR="$PWD" --all
  '';
  # Without the changes that let a program believe it is not in Wine.
  postPatch = (old.postPatch or "") + ''
    for change in ${patchesDir}/*-${version}.patch; do
      case "$change" in *-hide-*) continue ;; esac
      echo "applying ''${change##*/}"
      patch -p1 --no-backup-if-mismatch <"$change"
    done
  '';
  meta = old.meta // {
    description = "Wine with changes for Cubase";
  };
})
