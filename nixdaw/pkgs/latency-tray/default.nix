# The Latency Checker's system tray icon. Its test runs as part of the build.
{
  lib,
  stdenv,
  pkg-config,
  python3,
  qt6,
  # What "Check latency now" runs.
  report ? "nixdaw-latency-report",
  # The terminal it runs in, with what goes before the command.
  terminal ? [ "konsole" "-e" ],
}:
stdenv.mkDerivation {
  pname = "nixdaw-latency-tray";
  version = "1.0";
  src = lib.cleanSourceWith {
    src = ./.;
    filter = path: _: !(lib.hasSuffix "__pycache__" path);
  };
  nativeBuildInputs = [
    pkg-config
    python3
    qt6.wrapQtAppsHook
  ];
  buildInputs = [
    qt6.qtbase
    qt6.qtwayland
  ];
  buildPhase = ''
    runHook preBuild
    $CXX -std=c++17 -O2 -fPIC -DREPORT_COMMAND='"${report}"' \
      -DTERMINAL='${lib.concatMapStringsSep "," (word: ''"${word}"'') terminal}' tray.cpp -o nixdaw-latency-tray \
      $(pkg-config --cflags --libs Qt6Widgets Qt6DBus)
    runHook postBuild
  '';
  doCheck = true;
  checkPhase = ''
    runHook preCheck
    TRAY=$PWD/nixdaw-latency-tray python3 -m unittest test_tray
    runHook postCheck
  '';
  installPhase = ''
    runHook preInstall
    install -Dm755 nixdaw-latency-tray $out/bin/nixdaw-latency-tray
    runHook postInstall
  '';
  meta.mainProgram = "nixdaw-latency-tray";
}
