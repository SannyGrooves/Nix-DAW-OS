# For a live system that keeps files on its own USB stick. Its tests run as part of the build.
{ lib, stdenvNoCC, python3, makeWrapper, util-linux, e2fsprogs, coreutils, systemd }:
stdenvNoCC.mkDerivation {
  pname = "daw-os-keep";
  version = "1.0";
  src = lib.cleanSourceWith {
    src = ./.;
    filter = path: _: !(lib.hasSuffix "__pycache__" path);
  };
  nativeBuildInputs = [ makeWrapper python3 ];
  buildInputs = [ python3 ];
  doCheck = true;
  checkPhase = ''
    runHook preCheck
    python3 -m unittest discover -s tests
    runHook postCheck
  '';
  installPhase = ''
    runHook preInstall
    install -Dm755 keep.py $out/bin/daw-os-keep
    wrapProgram $out/bin/daw-os-keep --prefix PATH : ${lib.makeBinPath [ util-linux e2fsprogs coreutils systemd ]}
    runHook postInstall
  '';
}
