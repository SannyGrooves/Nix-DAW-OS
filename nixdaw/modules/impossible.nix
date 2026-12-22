# Ideas taken from Impossible OS, expressed with what Linux and NixOS already provide.
{ lib, ... }:
{
  # "BlackBox": keep logs across reboots. Crash records reach the journal through pstore.
  services.journald.settings.Journal.Storage = "persistent";

  # Stop screen: a full-screen panic message with a QR code instead of a frozen picture.
  boot.kernelParams = [
    "drm.panic_screen=qr_code"
    "panic=30"
  ];

  # Watchdog: reboot a hung machine that has a hardware watchdog.
  systemd.settings.Manager.RuntimeWatchdogSec = lib.mkDefault "60s";

  # NT "job objects" map to cgroups; keep one runaway program from freezing the desktop.
  systemd.oomd.enable = true;
}
