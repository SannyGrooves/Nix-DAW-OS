# Cross-compiles the ASIO test program. Only the test ISO contains it.
{ pkgsCross }:
pkgsCross.mingwW64.stdenv.mkDerivation {
  name = "asio-probe";
  src = ./asio-probe.cpp;
  dontUnpack = true;
  buildPhase = ''
    $CXX -O2 -Wall -fno-exceptions -fno-rtti -nostdlib++ -static -o asio-probe.exe $src -lole32 -ladvapi32 -luuid
  '';
  installPhase = ''
    install -D asio-probe.exe $out/asio-probe.exe
  '';
}
