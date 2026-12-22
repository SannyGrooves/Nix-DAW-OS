# Selawik: Microsoft's open (SIL OFL 1.1) stand-in for Segoe UI. The Impossible SDK pins the same release.
{ lib, stdenvNoCC, fetchzip }:
stdenvNoCC.mkDerivation {
  pname = "selawik";
  version = "1.01";
  src = fetchzip {
    url = "https://github.com/microsoft/Selawik/releases/download/1.01/Selawik_Release.zip";
    hash = "sha256-BbjXJ8HFXrRklMOnGXyZIZeQ5Oksda4AqQXHmNqN6AQ=";
    stripRoot = false;
  };
  dontBuild = true;
  installPhase = ''
    runHook preInstall
    install -Dm444 -t $out/share/fonts/truetype *.ttf
    runHook postInstall
  '';
  meta.license = lib.licenses.ofl;
}
