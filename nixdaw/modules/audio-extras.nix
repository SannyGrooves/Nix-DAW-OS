# Settings for one sound card, and extra parts for the sound server. Nothing here is on by default.
{ lib, pkgs, profile, ... }:
let
  inherit (profile) audio;
  card = profile.soundCard;
  pipewire = audio.server == "pipewire";
  has = name: pipewire && lib.elem name audio.modules;

  # The same part of the name is in the card ("alsa_card.usb-Maker_Model-00") and in its inputs and
  # outputs ("alsa_output.usb-Maker_Model-00.analog-stereo").
  part = lib.escapeRegex (lib.removePrefix "alsa_card." card.match);
  given = lib.filterAttrs (_: value: value != null);
  unless = off: value: if value == off then null else value;

  cardProps = given {
    "device.profile" = if card.proAudio then "pro-audio" else null;
    "device.description" = unless "" card.name;
  };
  nodeProps = given {
    "api.alsa.headroom" = unless 0 card.headroom;
    "api.alsa.period-size" = unless 0 card.periodSize;
    "api.alsa.period-num" = unless 0 card.periods;
    "api.alsa.disable-tsched" = unless false card.irqMode;
    "api.alsa.disable-batch" = unless false card.disableBatch;
    "session.suspend-timeout-seconds" = if card.neverSleep then 0 else null;
    "audio.rate" = unless 0 card.rate;
    "audio.format" = unless "" card.format;
  };
  rule = matches: props: lib.optional (props != { }) { inherit matches; actions.update-props = props; };
  rules =
    rule [ { "device.name" = "~^alsa_card[.].*${part}"; } ] cardProps
    ++ rule [ { "node.name" = "~^alsa_(input|output)[.].*${part}"; } ] nodeProps;

  # "nofail": without it, a part that cannot start would leave the computer without any sound.
  load = name: args: { inherit name args; flags = [ "ifexists" "nofail" ]; };
  stereo = [ "FL" "FR" ];
in
{
  boot.extraModprobeConfig = lib.mkIf card.implicitFeedback ''
    options snd_usb_audio implicit_fb=1,1,1,1,1,1,1,1
  '';

  services.pipewire = {
    wireplumber.extraConfig = lib.mkIf (pipewire && rules != [ ]) {
      "51-daw-os-sound-card"."monitor.alsa.rules" = rules;
    };

    extraConfig = lib.mkMerge [
      (lib.mkIf (pipewire && audio.resampleQuality != 4) {
        client."92-daw-os-resample"."stream.properties"."resample.quality" = audio.resampleQuality;
        pipewire-pulse."92-daw-os-resample"."stream.properties"."resample.quality" = audio.resampleQuality;
      })
      (lib.mkIf (has "noiseRemoval") {
        pipewire."93-daw-os-noise-removal"."context.modules" = [
          (load "libpipewire-module-filter-chain" {
            "node.description" = "Microphone without noise";
            "media.name" = "Microphone without noise";
            "filter.graph".nodes = [
              {
                type = "ladspa";
                name = "rnnoise";
                plugin = "${pkgs.rnnoise-plugin}/lib/ladspa/librnnoise_ladspa.so";
                label = "noise_suppressor_mono";
                control."VAD Threshold (%)" = 50.0;
              }
            ];
            "audio.rate" = 48000; # the only rate this filter knows
            "audio.position" = [ "MONO" ];
            "capture.props" = {
              "node.name" = "daw_os_noise_removal_input";
              "node.passive" = true;
            };
            "playback.props" = {
              "node.name" = "daw_os_noise_removal";
              "media.class" = "Audio/Source";
            };
          })
        ];
      })
      (lib.mkIf (has "virtualCable") {
        pipewire."93-daw-os-virtual-cable"."context.modules" = [
          (load "libpipewire-module-loopback" {
            "node.description" = "Virtual cable";
            "audio.position" = stereo;
            "capture.props" = {
              "node.name" = "daw_os_cable_input";
              "media.class" = "Audio/Sink";
            };
            "playback.props" = {
              "node.name" = "daw_os_cable_output";
              "media.class" = "Audio/Source";
            };
          })
        ];
      })
      (lib.mkIf (has "network") {
        pipewire."93-daw-os-network"."context.modules" = [
          # Announces the output below, and plays what other computers announce.
          (load "libpipewire-module-rtp-sap" { })
          (load "libpipewire-module-rtp-sink" {
            "sess.name" = "Sound of ${profile.name}";
            "audio.position" = stereo;
            "stream.props" = {
              "node.name" = "daw_os_network";
              "node.description" = "Other computers on the network";
              "media.class" = "Audio/Sink";
              "sess.sap.announce" = true;
            };
          })
        ];
      })
    ];
  };

  # The announcements, and the ports PipeWire picks from for the sound itself.
  networking.firewall = lib.mkIf (has "network") {
    allowedUDPPorts = [ 9875 ];
    allowedUDPPortRanges = [ { from = 46000; to = 47024; } ];
  };

  programs.dconf.enable = lib.mkIf (has "equalizer") true; # EasyEffects keeps its settings there

  # Music programs may ask the processor not to sleep deeply.
  services.udev.extraRules = lib.mkIf audio.systemCheck ''
    KERNEL=="cpu_dma_latency", GROUP="audio", MODE="0660"
  '';

  environment.systemPackages =
    lib.optional (has "equalizer") pkgs.easyeffects
    ++ lib.optional audio.systemCheck (pkgs.callPackage ../pkgs/rtcqs.nix { });
}
