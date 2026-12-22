# DAW mode and the latency check. Their tests run as part of the build.
{ lib, stdenvNoCC, python3, makeWrapper, rt-tests, coreutils }:
stdenvNoCC.mkDerivation {
  pname = "nixdaw-tuning";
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
    install -Dm755 dawmode.py $out/bin/nixdaw-dawmode
    install -Dm755 latency_check.py $out/bin/nixdaw-latency-check
    wrapProgram $out/bin/nixdaw-latency-check --prefix PATH : $out/bin:${lib.makeBinPath [ rt-tests coreutils ]}
    runHook postInstall
  '';
}
