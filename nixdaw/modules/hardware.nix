# Drivers and firmware for old and new computers. The live image gets most of this from the
# NixOS installer image; an installed system would otherwise have none of it.
{ lib, profile, ... }:
{
  # Wi-Fi, Bluetooth, graphics, sound DSPs and audio interfaces that load their firmware
  # at start. Freely redistributable files only.
  hardware.enableRedistributableFirmware = true;
  hardware.cpu.intel.updateMicrocode = lib.mkDefault true;
  hardware.cpu.amd.updateMicrocode = lib.mkDefault true;

  hardware.graphics = {
    enable = true;
    enable32Bit = true;
  };
  hardware.bluetooth.enable = profile.hardware.bluetooth; # also Bluetooth MIDI

  services.fwupd.enable = true; # firmware updates for the PC and its devices
}
