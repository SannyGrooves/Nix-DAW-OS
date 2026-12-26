{ lib, pkgs, profile, ... }:
let
  lookup =
    name:
    # REAPER is built against JACK2, which cannot reach PipeWire.
    if name == "reaper" && !jack2 then
      pkgs.reaper.override { jackLibrary = pkgs.pipewire.jack; }
    else
      lib.attrByPath (lib.splitString "." name) (throw "profile.json: no package named ${name}") pkgs;
  jack2 = profile.audio.server == "jack2";
  daws = map lookup profile.audio.daws;
  pwJack = lib.getExe' pkgs.pipewire.jack "pw-jack";
  # The same menu entries, started with pw-jack. Before the originals in the menu, by hiPrio.
  jackEntries = lib.hiPrio (
    pkgs.runCommandLocal "daw-os-jack-entries" { inherit daws; } ''
      mkdir -p $out/share/applications
      for daw in $daws; do
        for entry in $daw/share/applications/*.desktop; do
          [ -e "$entry" ] || continue
          sed -e 's|^Exec=|&${pwJack} |' -e 's|^DBusActivatable=.*|DBusActivatable=false|' "$entry" > "$out/share/applications/''${entry##*/}"
        done
      done
    ''
  );
  pluginDirs = dir: "$HOME/.${dir}:/run/current-system/sw/lib/${dir}";
in
{
  security.rtkit.enable = true;
  services.pulseaudio.enable = false;
  hardware.alsa.enablePersistence = true; # keep mixer levels after a restart
  # For a card it does not know, restoring gives an error after setting usable levels.
  # Without the "-" the service then counts as failed and never saves the levels.
  systemd.services.alsa-store.serviceConfig.ExecStart = lib.mkForce "-${lib.getExe' pkgs.alsa-utils "alsactl"} restore -gU";

  services.pipewire = {
    enable = !jack2;
    alsa.enable = true;
    alsa.support32Bit = true;
    pulse.enable = true;
    extraConfig.pipewire."92-nixdaw-latency"."context.properties" = {
      "default.clock.rate" = profile.audio.rate;
      "default.clock.allowed-rates" = profile.audio.allowedRates;
      "default.clock.quantum" = profile.audio.quantum;
      "default.clock.min-quantum" = profile.audio.minQuantum;
      "default.clock.max-quantum" = profile.audio.maxQuantum;
    };
  };

  # A plain JACK server that owns one sound card. Desktop programs have no sound with it.
  services.jack.jackd = lib.mkIf jack2 {
    enable = true;
    extraOptions = [
      "-R"
      "-P80"
      "-dalsa"
      "-d${profile.audio.jackDevice}"
      "-r${toString profile.audio.rate}"
      "-p${toString profile.audio.quantum}"
      "-n${toString profile.audio.jackPeriods}"
    ];
  };
  services.jack.alsa.enable = lib.mkIf (jack2 && profile.audio.jackDesktopSound) false;
  services.jack.loopback.enable = lib.mkIf (jack2 && profile.audio.jackDesktopSound) true;
  # NixOS starts the loopback with alsa_in and jack_lsp, but does not tell the service where they are.
  systemd.services.jack-session = lib.mkIf (jack2 && profile.audio.jackDesktopSound) { path = [ pkgs.jack-example-tools ]; };

  security.pam.loginLimits = [
    { domain = "@audio"; type = "-"; item = "rtprio"; value = "95"; }
    { domain = "@audio"; type = "-"; item = "memlock"; value = "unlimited"; }
    { domain = "@audio"; type = "-"; item = "nice"; value = "-19"; }
  ];

  environment.systemPackages = [
    pkgs.carla # plugin host
    pkgs.alsa-utils
    pkgs.alsa-tools # settings for older cards, such as RME Hammerfall and Envy24
    pkgs.jack-example-tools
    pkgs.a2jmidid # ALSA MIDI ports as JACK ports
    pkgs.ffado # FireWire interfaces the kernel has no driver for
    pkgs.ffmpeg-full
  ]
  ++ (
    if jack2 then
      [ pkgs.qjackctl ]
    else
      [
        pkgs.pipewire.jack # the `pw-jack` command: run JACK programs on PipeWire
        pkgs.qpwgraph # patch bay
      ]
  )
  ++ daws
  ++ map lookup profile.audio.plugins
  ++ lib.optional (!jack2 && profile.audio.jackByDefault) jackEntries
  ++ lib.optional (!jack2 && !profile.audio.jackByDefault && lib.elem "ardour" profile.audio.daws) (
    pkgs.makeDesktopItem {
      name = "nixdaw-ardour-pipewire";
      desktopName = "Ardour (PipeWire JACK)";
      exec = "${pkgs.pipewire.jack}/bin/pw-jack ardour9";
      icon = "ardour9";
      categories = [ "AudioVideo" "Audio" ];
    }
  );

  # Make plugins installed by Nix visible to DAWs.
  environment.pathsToLink = [
    "/lib/clap"
    "/lib/ladspa"
    "/lib/lv2"
    "/lib/vst"
    "/lib/vst3"
  ];
  environment.sessionVariables = {
    CLAP_PATH = pluginDirs "clap";
    LADSPA_PATH = pluginDirs "ladspa";
    LV2_PATH = pluginDirs "lv2";
    VST_PATH = pluginDirs "vst";
    VST3_PATH = pluginDirs "vst3";
  };
}
