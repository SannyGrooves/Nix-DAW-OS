# Only for automated tests: a serial console and a short boot menu. Never publish this ISO.
{ lib, pkgs, ... }:
{
  boot.kernelParams = [
    "console=tty0"
    "console=ttyS0,115200"
  ];
  boot.loader.timeout = lib.mkForce 1;
  # A test image is thrown away, so compress it quickly whatever profile.json says.
  isoImage.squashfsCompression = lib.mkForce "zstd -Xcompression-level 3";
  # Stands in for a Windows DAW: the test runs it under the name FL64.exe.
  environment.etc."nixdaw-test/asio-probe.exe".source =
    "${pkgs.callPackage ../tests/asio-probe { }}/asio-probe.exe";
}
