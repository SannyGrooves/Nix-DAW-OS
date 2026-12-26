# Low-latency tuning. docs/08-performance.md gives the reason for every setting.
{ config, lib, pkgs, profile, ... }:
let
  tuning = pkgs.callPackage ../pkgs/nixdaw-tuning { };
  inherit (profile.tuning) dawMode tickless extraDaws idlePolling smt laptop wifiAwake;
  maximum = profile.tuning.power == "maximum";
  realtime = config.daw.kernel == "realtime";

  latencyChecker = pkgs.makeDesktopItem {
    name = "nixdaw-latency-checker";
    desktopName = "Latency Checker";
    comment = "Audio latency, DPC counts and the busiest thread";
    exec = "${tuning}/bin/nixdaw-latency-report";
    terminal = true; # sudo and the progress need a window
    icon = "utilities-system-monitor";
    categories = [ "System" "Monitor" ];
  };
in
{
  # The stock kernel already has everything Ubuntu's linux-lowlatency was built for:
  # a 1000 Hz tick, tickless mode, RCU offloading and switchable preemption.
  boot.kernelParams = [
    "threadirqs" # interrupt handlers become threads that can be prioritised
    "rcu_nocbs=all" # run RCU callbacks in threads instead of soft interrupts
  ]
  ++ lib.optional (!realtime) "preempt=full"
  # Stops the timer tick on a core that runs a single task. Off unless asked for.
  ++ lib.optional tickless "nohz_full=all"
  ++ lib.optionals maximum [
    "intel_idle.max_cstate=1" # Intel: light sleep (C1) only
    "processor.max_cstate=1" # AMD and older processors
    "usbcore.autosuspend=-1" # USB devices never sleep
    "pcie_aspm.policy=performance" # no power saving on PCI Express links
    "workqueue.power_efficient=0"
    "nmi_watchdog=0" # one periodic interrupt less
    "skew_tick=1" # cores do not all tick at the same moment
  ]
  ++ lib.optional idlePolling "idle=poll"
  ++ lib.optional (!smt) "nosmt"; # one thread for each core

  # Sound chips that fall asleep between takes click when they wake.
  boot.extraModprobeConfig = lib.mkIf maximum ''
    options snd_hda_intel power_save=0 power_save_controller=N
    options snd_ac97_codec power_save=0
  '';

  boot.kernel.sysctl = {
    "vm.swappiness" = 10; # keep samples and plugins in memory
    "vm.compaction_proactiveness" = 0; # no memory reshuffling in the background
  };

  # On "automatic" with DAW mode, the processor saves power as usual until a music
  # program starts.
  powerManagement.cpuFreqGovernor = lib.mkIf (maximum || (!dawMode && !laptop)) (lib.mkDefault "performance");
  # This service would set the processor back to "balanced".
  services.power-profiles-daemon.enable = lib.mkIf (maximum || laptop) (lib.mkForce false);

  # TLP saves more than the desktop's own service, and takes its place: the power button of the desktop
  # keeps working. DAW mode still sets the processor to full speed while a music program runs.
  services.tlp = lib.mkIf laptop {
    enable = true;
    pd.enable = true;
    settings = {
      # A sound chip that falls asleep clicks when it wakes. TLP leaves USB sound cards awake by itself.
      SOUND_POWER_SAVE_ON_AC = 0;
      SOUND_POWER_SAVE_ON_BAT = 0;
      WIFI_PWR_ON_BAT = if wifiAwake then "off" else "on";
    };
  };
  networking.networkmanager.wifi.powersave = lib.mkIf wifiAwake false;

  environment.etc."nixdaw/dawmode.json".text = builtins.toJSON {
    extra = extraDaws;
    always = maximum; # sound interrupts go first from the start
  };
  environment.systemPackages = [ tuning latencyChecker pkgs.rt-tests ];

  systemd.services.nixdaw-dawmode = lib.mkIf (dawMode || maximum) {
    description = "Tune the machine while a music program runs";
    wantedBy = [ "multi-user.target" ];
    serviceConfig = {
      ExecStart = "${tuning}/bin/nixdaw-dawmode daemon";
      Restart = "on-failure";
      # Members of the audio group may switch DAW mode by hand.
      Group = "audio";
      RuntimeDirectory = "nixdaw-dawmode";
      RuntimeDirectoryMode = "0775";
      # It runs as root for the processor and interrupt settings. Take away the rest.
      CapabilityBoundingSet = [ "CAP_SYS_NICE" ];
      NoNewPrivileges = true;
      ProtectSystem = "strict";
      ProtectHome = true;
      PrivateNetwork = true;
      RestrictAddressFamilies = [ "AF_UNIX" ];
    };
  };
}
