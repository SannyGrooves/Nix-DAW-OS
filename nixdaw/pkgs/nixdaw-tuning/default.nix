# DAW mode, the latency and DPC checker. Their tests run as part of the build.
{ lib, stdenvNoCC, python3, makeWrapper, rt-tests, coreutils, pipewire }:
stdenvNoCC.mkDerivation {
  pname = "nixdaw-tuning";
  version = "1.1";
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
    # The checker is several modules, so they stay together.
    install -Dm755 -t $out/lib/nixdaw-tuning latency_check.py dpc.py audio_latency.py report_html.py
    makeWrapper $out/lib/nixdaw-tuning/latency_check.py $out/bin/nixdaw-latency-check \
      --prefix PATH : $out/bin:${lib.makeBinPath [ rt-tests coreutils pipewire ]}
    install -Dm755 latency_report.sh $out/bin/nixdaw-latency-report
    substituteInPlace $out/bin/nixdaw-latency-report \
      --replace-fail "@checker@" "$out/bin/nixdaw-latency-check"
    runHook postInstall
  '';
}
