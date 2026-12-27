# NVIDIA's own driver, devices and drivers for some computers, from "hardware", "kernelSettings" and
# "storage" in profile.json. What every computer gets is in hardware.nix.
{ config, lib, pkgs, profile, ... }:
let
  nvidia = config.daw.graphics != "auto";
  drivers = lib.importJSON ../lib/drivers.json;
  inherit (profile.hardware) mesa devices extraDrivers videoAcceleration bluetooth;
in
{
  # An entry of the ISO's start menu can have other graphics than the profile: hosts/iso.nix.
  options.daw.graphics = lib.mkOption {
    type = lib.types.enum [ "auto" "nvidia" "nvidia-580" "nvidia-470" ];
    default = profile.hardware.graphics;
    description = "Which graphics driver this system starts with.";
  };

  config = lib.mkMerge [
    (lib.mkIf nvidia {
      services.xserver.videoDrivers = [ "nvidia" ];
      hardware.nvidia = {
        branch =
          {
            nvidia = "stable";
            nvidia-580 = "legacy_580";
            nvidia-470 = "legacy_470";
          }
          .${config.daw.graphics};
        # The newest driver works only with the open part in the kernel, the two older ones only without it.
        open = config.daw.graphics == "nvidia";
        inherit videoAcceleration;
        # The oldest one's settings window needs GTK 2, which NixOS no longer builds.
        nvidiaSettings = config.daw.graphics != "nvidia-470";
      };
    })
    # Mesa itself, with its drivers for OpenGL and Vulkan, comes with hardware.graphics.enable.
    (lib.mkIf (lib.elem "opencl" mesa) {
      hardware.graphics.extraPackages = [ pkgs.mesa.opencl ];
      # Mesa turns OpenCL on for some cards only. llvmpipe is the processor, for computers without such a card.
      environment.sessionVariables.RUSTICL_ENABLE = "radeonsi,iris,nouveau,llvmpipe";
      environment.systemPackages = [ pkgs.clinfo ];
    })
    (lib.mkIf (lib.elem "tools" mesa) {
      environment.systemPackages = [
        pkgs.mesa-demos # glxinfo, eglinfo
        pkgs.vulkan-tools # vulkaninfo, vkcube
        pkgs.nvtopPackages.full # how busy the card is
      ];
    })
    (lib.mkIf videoAcceleration {
      # AMD's part is always there. Intel has two: for computers from about 2015, and for older ones.
      hardware.graphics.extraPackages = [
        pkgs.intel-media-driver
        pkgs.intel-vaapi-driver
      ];
      environment.systemPackages = [ pkgs.libva-utils ]; # vainfo says what the card can do
    })
    # Without the service its drivers would still load.
    (lib.mkIf (!bluetooth) { boot.blacklistedKernelModules = [ "bluetooth" "btusb" ]; })
    (lib.mkIf (lib.elem "streamdeck" devices) { programs.streamdeck-ui.enable = true; })
    (lib.mkIf (lib.elem "tablet" devices) { hardware.opentabletdriver.enable = true; })
    (lib.mkIf (extraDrivers != [ ]) {
      boot.extraModulePackages = map (name: config.boot.kernelPackages.${name}) extraDrivers;
      # The kernel's own driver for the same card would be there first.
      boot.blacklistedKernelModules = lib.unique (lib.concatMap (name: drivers.${name}.replaces) extraDrivers);
    })
    (lib.mkIf (profile.kernelSettings.blockModules != [ ]) {
      boot.blacklistedKernelModules = profile.kernelSettings.blockModules;
    })
    (lib.mkIf (profile.storage.scheduler == "bfq") { hardware.block.defaultSchedulerRotational = "bfq"; })
  ];
}
