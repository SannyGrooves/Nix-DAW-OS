{ lib, pkgs, profile, ... }:
let
  lookup =
    name:
    # REAPER is built against JACK2, which cannot reach PipeWire.
    if name == "reaper" then
      pkgs.reaper.override { jackLibrary = pkgs.pipewire.jack; }
    else
      lib.attrByPath (lib.splitString "." name) (throw "profile.json: no package named ${name}") pkgs;
  pluginDirs = dir: "$HOME/.${dir}:/run/current-system/sw/lib/${dir}";
in
{
  security.rtkit.enable = true;
  services.pulseaudio.enable = false;
  services.pipewire = {
    enable = true;
    alsa.enable = true;
    alsa.support32Bit = true;
    pulse.enable = true;
    extraConfig.pipewire."92-nixdaw-latency"."context.properties" = {
      "default.clock.rate" = profile.audio.rate;
      "default.clock.quantum" = profile.audio.quantum;
      "default.clock.min-quantum" = 32;
      "default.clock.max-quantum" = 2048;
    };
  };

  security.pam.loginLimits = [
    { domain = "@audio"; type = "-"; item = "rtprio"; value = "95"; }
    { domain = "@audio"; type = "-"; item = "memlock"; value = "unlimited"; }
    { domain = "@audio"; type = "-"; item = "nice"; value = "-19"; }
  ];

  environment.systemPackages = [
    pkgs.pipewire.jack # the `pw-jack` command: run JACK programs on PipeWire
    pkgs.qpwgraph # patch bay
    pkgs.carla # plugin host
  ]
  ++ map lookup (profile.audio.daws ++ profile.audio.plugins)
  ++ lib.optional (lib.elem "ardour" profile.audio.daws) (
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
