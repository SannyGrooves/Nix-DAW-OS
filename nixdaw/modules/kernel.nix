{ lib, pkgs, config, profile, ... }:
let
  realtime = config.daw.kernel == "realtime";
in
{
  # An entry of the ISO's start menu can have another kernel than the profile: hosts/iso.nix.
  options.daw.kernel = lib.mkOption {
    type = lib.types.enum [ "default" "latest" "zen" "realtime" ];
    default = profile.kernel;
    description = "Which kernel this system starts with.";
  };

  config.boot.kernelPackages =
    {
      default = pkgs.linuxPackages;
      latest = pkgs.linuxPackages_latest;
      zen = pkgs.linuxPackages_zen;
      realtime = pkgs.linuxPackages; # with the change below
    }
    .${config.daw.kernel};

  # NixOS ships no ready-made realtime kernel any more, so "realtime" compiles one.
  config.boot.kernelPatches = lib.optional realtime {
    name = "nixdaw-preempt-rt";
    patch = null; # PREEMPT_RT is part of mainline Linux; only the config changes.
    structuredExtraConfig = with lib.kernel; {
      EXPERT = yes;
      PREEMPT_RT = yes;
      # These cannot be set on a realtime kernel.
      TRANSPARENT_HUGEPAGE = lib.mkForce (option no);
      TRANSPARENT_HUGEPAGE_ALWAYS = lib.mkForce (option no);
      TRANSPARENT_HUGEPAGE_MADVISE = lib.mkForce (option no);
      RT_GROUP_SCHED = lib.mkForce (option no);
      # The Intel i915 driver cannot be built with PREEMPT_RT, so neither can its virtual GPU.
      DRM_I915_GVT = lib.mkForce (option no);
      DRM_I915_GVT_KVMGT = lib.mkForce (option no);
    };
  };

  # NT-style synchronisation objects in the kernel; Wine 11 uses them through /dev/ntsync.
  config.boot.kernelModules = [ "ntsync" ] ++ [ "nixdaw" ];
  config.boot.extraModulePackages = [ (config.boot.kernelPackages.callPackage ../pkgs/kmod-nixdaw { }) ];

  # ZFS is an out-of-tree module and often lags behind new or custom kernels.
  config.boot.supportedFilesystems.zfs = lib.mkIf (config.daw.kernel != "default") (lib.mkForce false);
}
