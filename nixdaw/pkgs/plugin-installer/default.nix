# "Install Windows plug-ins": runs the .exe and .msi installers on the image, or your own, in bulk.
{
  lib,
  stdenv,
  libnotify,
  pkg-config,
  procps,
  python3,
  qt6,
}:
stdenv.mkDerivation {
  pname = "nixdaw-plugin-installer";
  version = "1.1";
  src = lib.cleanSourceWith {
    src = ./.;
    filter = path: _: !(lib.hasSuffix "__pycache__" path);
  };
  nativeBuildInputs = [
    pkg-config
    procps
    python3
    qt6.wrapQtAppsHook
  ];
  buildInputs = [
    python3
    qt6.qtbase
    qt6.qtwayland
  ];
  buildPhase = ''
    runHook preBuild
    $CXX -std=c++17 -O2 -fPIC -DPLUGINS_COMMAND="\"$out/bin/nixdaw-plugins\"" window.cpp -o nixdaw-plugin-installer \
      $(pkg-config --cflags --libs Qt6Widgets)
    runHook postBuild
  '';
  doCheck = true;
  checkPhase = ''
    runHook preCheck
    python3 -m unittest test_plugins test_ready
    runHook postCheck
  '';
  installPhase = ''
    runHook preInstall
    install -Dm755 nixdaw-plugin-installer -t $out/bin
    install -Dm755 plugins.py $out/libexec/nixdaw/plugins.py
    install -Dm644 kinds.py ready.py -t $out/libexec/nixdaw
    substituteInPlace $out/libexec/nixdaw/plugins.py --replace-fail '"notify-send"' '"${libnotify}/bin/notify-send"'
    ln -s ../libexec/nixdaw/plugins.py $out/bin/nixdaw-plugins
    runHook postInstall
  '';
}
