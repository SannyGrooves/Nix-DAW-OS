# rtcqs: checks whether a computer is set up well for sound. Its text version needs only Python.
{ lib, stdenvNoCC, fetchurl, python3 }:
stdenvNoCC.mkDerivation rec {
  pname = "rtcqs";
  version = "0.6.7";
  src = fetchurl {
    url = "https://files.pythonhosted.org/packages/77/c9/9708271169d5b5a4f7ae1c8ed5ec37247208837df2873d17845c35588aba/rtcqs-${version}.tar.gz";
    hash = "sha256-hWGyekVJFWP7R+D80m+7oqXTJB/eElJpICytTJpoC84=";
  };
  buildInputs = [ python3 ]; # for the first line of the script
  dontBuild = true;
  installPhase = ''
    runHook preInstall
    install -Dm555 src/rtcqs/rtcqs.py $out/bin/rtcqs
    runHook postInstall
  '';
  meta = {
    description = "Checks whether a computer is set up well for sound";
    homepage = "https://codeberg.org/rtcqs/rtcqs";
    license = lib.licenses.mit;
    mainProgram = "rtcqs";
  };
}
