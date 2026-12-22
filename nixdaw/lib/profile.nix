# Reads profile.json, fills in defaults and refuses anything it does not know.
{ lib, file }:
let
  defaults = {
    schema = 1;
    name = "daw-os"; # computer name
    kernel = "default"; # default (6.18 LTS) | latest (7.3) | realtime (6.18 + PREEMPT_RT)
    theme = {
      mode = "dark"; # dark | light
      accent = "#0078D4";
    };
    audio = {
      rate = 48000;
      quantum = 128;
      daws = [ "ardour" ];
      plugins = [
        "lsp-plugins"
        "calf"
        "surge-xt"
      ];
    };
    tuning = {
      dawMode = true; # tune the machine while a music program runs
      tickless = false; # nohz_full=all
      extraDaws = [ ]; # more program names that switch DAW mode on
    };
    tray = {
      latencyChecker = true; # the Latency Checker's icon next to the clock
    };
    windows = {
      enable = true;
      vstBridge = true;
    };
    branding = {
      name = "DAW-OS"; # the operating system's name
      version = "1.0";
      volumeId = "DAWOS"; # disc label
      fileName = "daw-os"; # start of the ISO file name
      menuLabel = "Live"; # after the name in the boot menu
      website = "https://github.com/SannyGrooves/Nix-DAW-OS";
      logo = ""; # a file in branding/, or "" for the built-in artwork
      wallpaper = "";
      bootImage = "";
    };
    packages = [ ]; # extra nixpkgs attribute names, for example "obs-studio"
    unfree = false;
    apps = [ ]; # { "name": "...", "file": "x.exe" } taken from payload/
    iso.compression = "release"; # release (small, slow) | fast (bigger, quick)
  };

  user = builtins.fromJSON (builtins.readFile file);

  # Fail on a misspelled key instead of silently ignoring it.
  unknown =
    prefix: ref: given:
    lib.concatLists (
      lib.mapAttrsToList (
        key: value:
        if !(ref ? ${key}) then
          [ "${prefix}${key}" ]
        else if builtins.isAttrs value && builtins.isAttrs ref.${key} then
          unknown "${prefix}${key}." ref.${key} value
        else
          [ ]
      ) given
    );

  p = lib.recursiveUpdate defaults user;

  check = ok: message: lib.assertMsg ok "profile.json: ${message}";
  safe = s: builtins.match "[A-Za-z0-9._-]+" s != null;
  matches = pattern: s: builtins.isString s && builtins.match pattern s != null;

  # The same rules as tools/studio/studio.py.
  branding = [
    [ "name" "[A-Za-z0-9][A-Za-z0-9 ._-]{0,31}" ]
    [ "version" "[A-Za-z0-9._-]{1,16}" ]
    [ "volumeId" "[A-Z0-9_-]{1,32}" ]
    [ "fileName" "[A-Za-z0-9][A-Za-z0-9._-]{0,47}" ]
    [ "menuLabel" "[A-Za-z0-9 ._-]{0,32}" ]
    [ "website" "(https://[A-Za-z0-9._~/-]{1,200})?" ]
    [ "logo" "(logo\\.(png|svg))?" ]
    [ "wallpaper" "(wallpaper\\.(png|jpg))?" ]
    [ "bootImage" "(bootImage\\.(png|jpg))?" ]
  ];
  badBranding = lib.concatMap (
    rule:
    let
      key = builtins.elemAt rule 0;
    in
    lib.optional (!matches (builtins.elemAt rule 1) p.branding.${key}) "branding.${key}"
  ) branding;
in
assert check (unknown "" defaults user == [ ]) "unknown key(s): ${toString (unknown "" defaults user)}";
assert check (p.schema == 1) "schema must be 1";
assert check (safe p.name && builtins.stringLength p.name <= 16) "name: letters, digits, . _ - only, at most 16";
assert check (lib.elem p.kernel [ "default" "latest" "realtime" ]) "kernel must be default, latest or realtime";
assert check (lib.elem p.theme.mode [ "dark" "light" ]) "theme.mode must be dark or light";
assert check (builtins.match "#[0-9A-Fa-f]{6}" p.theme.accent != null) "theme.accent must look like #0078D4";
assert check (builtins.isBool p.tuning.dawMode && builtins.isBool p.tuning.tickless) "tuning.dawMode and tuning.tickless must be true or false";
assert check (lib.all (n: builtins.isString n && safe n) p.tuning.extraDaws) "tuning.extraDaws: program names without spaces or folders";
assert check (builtins.isBool p.tray.latencyChecker) "tray.latencyChecker must be true or false";
assert check (badBranding == [ ]) "not allowed: ${toString badBranding} (see tools/studio/studio.py for the rules)";
assert check (lib.elem p.iso.compression [ "release" "fast" ]) "iso.compression must be release or fast";
assert check (lib.all (a: a ? name && a ? file && safe a.file) p.apps) "each app needs a name and a file without spaces";
p
