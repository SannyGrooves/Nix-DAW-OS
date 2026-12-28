# Reads profile.json, fills in defaults and refuses anything it does not know.
{ lib, file }:
let
  defaults = {
    schema = 1;
    name = "daw-os"; # computer name
    kernel = "default"; # default (6.18 LTS) | latest (7.3) | zen (7.3, for desktop and audio) | realtime (6.18 + PREEMPT_RT)
    boot = {
      timeout = 10; # seconds that the ISO's menu waits
      memtest = true; # a memory test in that menu
      splash = true; # a picture while the computer starts; false: text
      splashTheme = "bgrt"; # bgrt: the logo of the computer or yours | spinner
      messages = false; # everything the kernel says while it starts
      # More entries in the start menu of the ISO: { "name", and one or more of "kernel", "graphics" and "parameters" }.
      entries = [ ];
      textMenu = false; # a start menu without pictures (UEFI)
    };
    # gnome | plasma | xfce. The profile.json that comes with the builder says gnome. One that says nothing
    # is from before there was a choice, and keeps the desktop it had.
    desktop = "plasma";
    theme = {
      macStyle = "off"; # off | whitesur | tahoe: "MacOSStyle theme". Only with desktop = "gnome"
      mode = "dark"; # dark | light
      accent = "#0078D4";
      colors = [ ]; # sixteen colours in base16 order, such as "1e1e2e"; empty for the standard colours of the desktop
      font = "Inter"; # the names in lib/looks.json
      fontSize = 10;
      mono = "Cascadia Code";
      monoSize = 10;
      cursor = "breeze_cursors";
      cursorSize = 24;
      terminalOpacity = 100; # percent
      panelPosition = "bottom"; # bottom | top
      panelSize = "normal"; # small | normal | large
      panelFloating = false;
      panelCentred = true;
      panelOpacity = "adaptive"; # adaptive | opaque | translucent
      glassEffect = "off"; # off | subtle | standard | strong: panels, menus and popups like glass
      glassOptics = null; # 0 to 300 percent: how far the edge bends what is behind it; null: from glassEffect
      glassBlur = null; # 1 to 15; null: from glassEffect
    };
    icons = {
      set = "daw-os-glass"; # daw-os-glass | daw-os (dark) | fluent | import (payload/icons/icons.zip, made by the builder)
      theme = ""; # with import: the folder in the zip
      sha256 = "";
    };
    locale = {
      timeZone = "Europe/Amsterdam";
      language = "en_US"; # en_US, nl_NL, de_DE and so on; always UTF-8
      formats = ""; # dates, paper and money of another country, such as "nl_NL"; empty: as the language
      keyboard = "us"; # an XKB layout, with an optional variant: "us:intl"
      more = [ ]; # more languages to choose on the running system, such as "de_DE"
      keyboardOptions = [ ]; # special keys, such as "caps:escape"
      inputMethod = [ ]; # chinese | japanese | korean: typing with an input method
    };
    # rustyfiles | dolphin | nautilus: what opens folders. nautilus is GNOME's Files; on Plasma it
    # means Dolphin. The desktop's own is always installed too.
    fileManager = "rustyfiles";
    desktopRemove = [ ]; # programs of the desktop to leave out: names from lib/desktop-programs.json
    desktopSettings = {
      nightLight = false; # warmer colours in the evening
      windowButtons = "standard"; # standard | left | close (only that button)
      screenScale = 0; # GNOME and XFCE: 0 (automatic), 100 or 200 percent
    };
    defaultApps = { # what opens a file: names of .desktop files, or "" for the desktop's own choice
      audio = "";
      midi = "";
      video = "";
      web = "";
    };
    fonts.extra = [ ]; # cjk (Chinese, Japanese, Korean) | world (all other scripts)
    browser = {
      homepage = "";
      languages = [ ]; # of Firefox itself, such as "nl"; fetched from Mozilla at the first start
      noTelemetry = false;
    };
    network.openPorts = [ ]; # openings in the firewall: "udp:9000", "tcp:8000-8010"
    twinDesk = false; # share mouse, keyboard, clipboard, files and screens with your other computers and phone
    smooth = false; # a second session on the sign-in screen, with a floating bar
    taskbar.pinned = [ # .desktop names, left to right
      "com.rustyfiles.linux"
      "firefox"
      "org.kde.konsole"
      "systemsettings"
    ];
    audio = {
      server = "pipewire"; # pipewire | jack2 (only JACK programs have sound)
      jackDevice = "hw:0"; # the ALSA device jack2 opens
      rate = 48000;
      quantum = 128;
      minQuantum = 32; # what programs may ask for
      maxQuantum = 2048;
      allowedRates = [ 44100 48000 88200 96000 176400 192000 ]; # rates the card may switch to; others are converted
      resampleQuality = 4; # 0 to 14: cleaner converting for more processor time
      jackByDefault = false; # start the music programs with pw-jack
      # noiseRemoval | virtualCable | equalizer (EasyEffects) | network (sound to and from other computers)
      modules = [ ];
      jackPeriods = 2; # jack2: number of blocks in the buffer
      jackDesktopSound = false; # jack2: programs that use ALSA have sound next to JACK, through a loopback
      systemCheck = false; # rtcqs, and music programs may keep the processor awake
      daws = [ "ardour" ];
      plugins = [
        "lsp-plugins"
        "calf"
        "surge-xt"
        "x42-plugins"
        "dragonfly-reverb"
      ];
    };
    # For one sound card, or for all of them when match is empty. 0 and "" leave it to PipeWire.
    soundCard = {
      match = ""; # part of the name that "wpctl status -n" shows, such as "Focusrite"
      name = ""; # a name you recognise
      headroom = 0; # frames of extra room, against crackles
      periodSize = 0; # frames in a block
      periods = 0; # number of blocks
      neverSleep = false; # no click, and no lost first note
      proAudio = false; # every input and output as it is, without mixing
      irqMode = false; # follow the card's own signal in place of a timer
      disableBatch = false; # treat a USB card like a built-in one
      rate = 0;
      format = "";
      implicitFeedback = false; # for USB cards that drift; for all USB cards at once
    };
    tuning = {
      power = "maximum"; # maximum: full speed, light sleep only, no USB suspend | automatic
      idlePolling = false; # idle=poll: no processor sleep at all. Hot
      dawMode = true; # tune the machine while a music program runs
      tickless = false; # nohz_full=all
      extraDaws = [ ]; # more program names that switch DAW mode on
      smt = true; # false: one thread for each processor core (nosmt)
      laptop = false; # longer battery life while no music program runs. Not with power = "maximum"
      wifiAwake = false; # Wi-Fi without power saving
    };
    hardware = {
      # auto | nvidia (GTX 16, RTX and newer) | nvidia-580 (GTX 750 to GTX 10) | nvidia-470 (GTX 600 and 700):
      # NVIDIA's own driver, which is compiled on the building PC and needs unfree.
      graphics = "auto";
      # Mesa has the graphics drivers for AMD, Intel and NVIDIA, and is always there. Extra parts of it:
      # opencl: programs may calculate on the graphics card | tools: programs that show what the card can do
      mesa = [ ];
      videoAcceleration = false; # the graphics card plays video, not the processor
      bluetooth = true;
      devices = [ ]; # streamdeck | tablet (OpenTabletDriver)
      extraDrivers = [ ]; # drivers outside the Linux kernel: names from lib/drivers.json
    };
    kernelSettings.blockModules = [ ]; # drivers that must not load, such as "nouveau"
    memory.zram = false; # compressed memory on the live system; an installed one always has it
    tray = {
      latencyChecker = true; # the Latency Checker's icon next to the clock
    };
    windows = {
      enable = true;
      vstBridge = true;
      parts = [ ]; # winetricks names, such as "vcrun2022"; fetched from their makers at the first start
      scale = 100; # percent: 100, 125, 150, 175 or 200. Larger Windows programs on a sharp screen
      wine = "stable"; # stable | staging (newer, more fixes, more risk) | ableton | cubase (changed for that program, compiled here)
      asio = true; # an ASIO driver for Windows music programs
      manager = ""; # bottles | lutris | heroic: a separate Wine for each program
      installLive = true; # do the first-start installations on the live system too
    };
    branding = {
      name = "DAW-OS"; # the operating system's name
      version = "1.0";
      volumeId = "DAWOS"; # disc label
      fileName = "daw-os"; # start of the ISO file name
      menuPrefix = ""; # before the name in the boot menu, such as "Start"
      menuLabel = "Live"; # after the name in the boot menu
      edition = ""; # such as "Studio"; in the system information
      website = "https://github.com/SannyGrooves/Nix-DAW-OS";
      logo = ""; # a file in branding/, or "" for the built-in artwork
      wallpaper = "";
      bootImage = "";
    };
    packages = [ ]; # extra nixpkgs attribute names, for example "obs-studio"
    unfree = false;
    apps = [ ]; # { "name": "...", "file": "x.exe" } taken from payload/
    # Installers of Windows plug-ins, run on DAW-OS: { "name", "file", "sha256" }. The files
    # stay in payload/plugins/, out of git; tools/studio/pipeline.py hands them to Nix.
    # Also possible: "firstStart": true (install by itself, without questions), "target":
    # "linux" | "windows" | "both", and "switches": "/S" in place of the usual silent ones.
    plugins = [ ];
    # Folders with plug-ins that need no installer, also in payload/plugins/: { "name", "file" (the
    # folder), "sha256", "linux" and "windows" (how many of each) }. Also possible: "target", for the
    # Windows ones, as above. modules/plugin-folders.nix has the Linux ones.
    pluginFolders = [ ];
    iso = {
      compression = "release"; # release (small, slow) | balanced | fast (bigger, quick) | none (only for tests)
      manuals = true; # the manuals of NixOS and of the programs
      vmTools = true; # parts for virtual machines: VMware, Hyper-V, QEMU
      files = [ ]; # names in payload/files/, for the folder "Files" on the stick, which Windows can read
      rescueTools = true; # GParted, Vim, Nano and graphics tests
    };
    # Disks the live system can work with, next to ext4, Btrfs and FAT, which are always there.
    storage.filesystems = [ "cifs" "f2fs" "ntfs" "xfs" "zfs" ];
    storage.scheduler = "auto"; # bfq: smoother reading from hard disks. SSDs keep their own
    extras = {
      printing = false;
      flatpak = false; # programs from Flathub
      appimage = false; # start AppImage files with a double click
    };
    # Keep the files in /home on the USB stick between starts, after daw-os-keep made room there.
    live.persistence = false;
    # What daw-os-install offers first. The person who installs can change it; the new system keeps the choice.
    install = {
      encrypt = "ask"; # ask | yes | no: a password before the start
      layout = "btrfs"; # btrfs | ext4
      swap = 0; # GiB of extra memory on the disk
      snapshots = false; # earlier versions of the files in /home; needs btrfs
      bootLoader = "auto"; # auto (systemd-boot, or GRUB through BIOS) | limine
      secureBoot = false; # with keys of your own; needs limine
      autoLogin = false; # sign in without a password
      besideWindows = "ask"; # ask | no: offer the free space of a disk, and keep what is on it
      autoUpdate = "off"; # off | weekly: prepare newer packages, used after the next restart
    };
    customModule = ""; # "custom.nix": your own NixOS settings, in payload/custom.nix
  };

  looks = lib.importJSON ./looks.json;
  desktopPrograms = lib.importJSON ./desktop-programs.json;
  drivers = lib.importJSON ./drivers.json;
  graphics = [ "auto" "nvidia" "nvidia-580" "nvidia-470" ];
  each = choices: list: builtins.isList list && lib.allUnique list && lib.all (n: lib.elem n choices) list;
  # "udp:9000" or "udp:9000-9010", from a low to a high port.
  port =
    text:
    let
      found = if builtins.isString text then builtins.match "(tcp|udp):([1-9][0-9]{0,4})(-([1-9][0-9]{0,4}))?" text else null;
      first = lib.toInt (builtins.elemAt found 1);
      last = if builtins.elemAt found 3 == null then first else lib.toInt (builtins.elemAt found 3);
    in
    found != null && first <= last && last <= 65535;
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

  packageName = s: matches "[A-Za-z0-9_][A-Za-z0-9_+.-]{0,79}" s;
  allNames = list: builtins.isList list && lib.all packageName list;
  bool = path: builtins.isBool (lib.attrByPath path null p);
  between = low: high: n: builtins.isInt n && n >= low && n <= high;

  # The same rules as tools/studio/studio.py.
  branding = [
    [ "name" "[A-Za-z0-9][A-Za-z0-9 ._-]{0,31}" ]
    [ "version" "[A-Za-z0-9._-]{1,16}" ]
    [ "volumeId" "[A-Z0-9_-]{1,32}" ]
    [ "fileName" "[A-Za-z0-9][A-Za-z0-9._-]{0,47}" ]
    [ "menuPrefix" "[A-Za-z0-9 ._-]{0,16}" ]
    [ "menuLabel" "[A-Za-z0-9 ._-]{0,32}" ]
    [ "edition" "([A-Za-z0-9][A-Za-z0-9 ._-]{0,31})?" ]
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
assert check (lib.elem p.kernel [ "default" "latest" "zen" "realtime" ]) "kernel must be default, latest, zen or realtime";
assert check (between 1 60 p.boot.timeout) "boot.timeout must be from 1 to 60 seconds";
assert check (bool [ "boot" "textMenu" ]) "boot.textMenu must be true or false";
assert check (builtins.isList p.boot.entries && builtins.length p.boot.entries <= 6 && lib.all (
  e: builtins.isAttrs e && removeAttrs e [ "name" "kernel" "graphics" "parameters" ] == { } && (e ? kernel || e ? graphics || (e.parameters or [ ]) != [ ])
    && matches "[A-Za-z0-9][A-Za-z0-9 ._-]{0,31}" (e.name or "")
    && lib.elem (e.kernel or "default") [ "default" "latest" "zen" "realtime" ]
    && lib.elem (e.graphics or "auto") graphics
    && builtins.isList (e.parameters or [ ]) && builtins.length (e.parameters or [ ]) <= 10
    && lib.all (word: matches "[A-Za-z0-9._,:=-]{1,100}" word) (e.parameters or [ ])
) p.boot.entries) "boot.entries: at most 6, each with a name, and a kernel, graphics or parameters";
assert check (lib.allUnique (map (e: lib.toLower e.name) p.boot.entries)) "two entries of the start menu have the same name";
assert check (bool [ "boot" "memtest" ] && bool [ "boot" "splash" ] && bool [ "boot" "messages" ]) "boot.memtest, boot.splash and boot.messages must be true or false";
assert check (lib.elem p.boot.splashTheme [ "bgrt" "spinner" ]) "boot.splashTheme must be bgrt or spinner";
assert check (lib.elem p.desktop [ "gnome" "plasma" "xfce" ]) "desktop must be gnome, plasma or xfce";
assert check (lib.elem p.theme.macStyle [ "off" "whitesur" "tahoe" ]) "theme.macStyle must be off, whitesur or tahoe";
assert check (p.theme.macStyle == "off" || p.desktop == "gnome") "the MacOSStyle theme is made for GNOME: set desktop to gnome, or theme.macStyle to off";
assert check (lib.elem p.theme.mode [ "dark" "light" ]) "theme.mode must be dark or light";
assert check (builtins.match "#[0-9A-Fa-f]{6}" p.theme.accent != null) "theme.accent must look like #0078D4";
assert check (builtins.isList p.theme.colors && lib.elem (builtins.length p.theme.colors) [ 0 16 ]
  && lib.all (matches "[0-9a-f]{6}") p.theme.colors) "theme.colors must be empty or sixteen colours such as 1e1e2e";
assert check (lib.hasAttr p.theme.font looks.fonts && lib.hasAttr p.theme.mono looks.mono) "theme.font and theme.mono must be names from lib/looks.json";
assert check (lib.hasAttr p.theme.cursor looks.cursors) "theme.cursor must be a name from lib/looks.json";
assert check (between 7 20 p.theme.fontSize && between 7 24 p.theme.monoSize) "theme.fontSize must be from 7 to 20, theme.monoSize from 7 to 24";
assert check (between 16 64 p.theme.cursorSize) "theme.cursorSize must be from 16 to 64";
assert check (between 40 100 p.theme.terminalOpacity) "theme.terminalOpacity must be from 40 to 100";
assert check (lib.elem p.theme.panelPosition [ "bottom" "top" ]) "theme.panelPosition must be bottom or top";
assert check (lib.elem p.theme.panelSize [ "small" "normal" "large" ]) "theme.panelSize must be small, normal or large";
assert check (lib.elem p.theme.panelOpacity [ "adaptive" "opaque" "translucent" ]) "theme.panelOpacity must be adaptive, opaque or translucent";
assert check (lib.elem p.theme.glassEffect [ "off" "subtle" "standard" "strong" ]) "theme.glassEffect must be off, subtle, standard or strong";
assert check (p.theme.glassOptics == null || between 0 300 p.theme.glassOptics) "theme.glassOptics must be from 0 to 300, or null";
assert check (p.theme.glassBlur == null || between 1 15 p.theme.glassBlur) "theme.glassBlur must be from 1 to 15, or null";
assert check (bool [ "theme" "panelFloating" ] && bool [ "theme" "panelCentred" ]) "theme.panelFloating and theme.panelCentred must be true or false";
assert check (lib.elem p.icons.set [ "daw-os" "daw-os-glass" "fluent" "import" ]) "icons.set must be daw-os, daw-os-glass, fluent or import";
assert check (p.icons.set != "import" || matches "[A-Za-z0-9][A-Za-z0-9._-]{0,63}" p.icons.theme && matches "[0-9a-f]{64}" p.icons.sha256)
  "icons: import a zip in the ISO builder first";
assert check (matches "[A-Za-z0-9_+-]+(/[A-Za-z0-9_+-]+){0,2}" p.locale.timeZone) "locale.timeZone must look like Europe/Amsterdam";
assert check (matches "[a-z]{2,3}_[A-Z]{2}" p.locale.language) "locale.language must look like en_US";
assert check (matches "([a-z]{2,3}_[A-Z]{2})?" p.locale.formats) "locale.formats must be empty or look like nl_NL";
assert check (matches "[a-z]{2,8}(:[a-z0-9_-]{1,24})?" p.locale.keyboard) "locale.keyboard must look like us or us:intl";
assert check (builtins.isList p.locale.more && lib.allUnique p.locale.more && builtins.length p.locale.more <= 40 && lib.all (matches "[a-z]{2,3}_[A-Z]{2}") p.locale.more) "locale.more: codes such as de_DE, each once, at most 40";
assert check (each [ "caps:escape" "caps:ctrl_modifier" "caps:none" "ctrl:swapcaps" "compose:ralt" "compose:rctrl" "compose:menu" "lv3:ralt_switch" "altwin:swap_alt_win" "numpad:mac" ] p.locale.keyboardOptions) "locale.keyboardOptions: a name that is not in the list of docs/04-iso-builder.md";
assert check (each [ "chinese" "japanese" "korean" ] p.locale.inputMethod) "locale.inputMethod: chinese, japanese or korean, each once";
assert check (each (lib.concatMap lib.attrNames (lib.attrValues desktopPrograms)) p.desktopRemove) "desktopRemove: only programs from lib/desktop-programs.json, each once";
assert check (bool [ "desktopSettings" "nightLight" ]) "desktopSettings.nightLight must be true or false";
assert check (lib.elem p.desktopSettings.windowButtons [ "standard" "left" "close" ]) "desktopSettings.windowButtons must be standard, left or close";
assert check (lib.elem p.desktopSettings.screenScale [ 0 100 200 ]) "desktopSettings.screenScale must be 0, 100 or 200";
assert check (lib.all (name: name == "" || packageName name) (lib.attrValues p.defaultApps)) "defaultApps: names of .desktop files, without .desktop";
assert check (each [ "cjk" "world" ] p.fonts.extra) "fonts.extra: cjk or world, each once";
assert check (matches "(https?://[A-Za-z0-9._~:/?#&=%+-]{1,200})?" p.browser.homepage) "browser.homepage must be empty or an address that starts with https://";
assert check (each [ "cs" "da" "de" "el" "es-ES" "fi" "fr" "hu" "it" "ja" "ko" "nb-NO" "nl" "pl" "pt-BR" "pt-PT" "ro" "ru" "sv-SE" "tr" "uk" "zh-CN" "zh-TW" ] p.browser.languages) "browser.languages: a language that is not in the list of docs/04-iso-builder.md";
assert check (bool [ "browser" "noTelemetry" ] && bool [ "extras" "printing" ]) "browser.noTelemetry and extras.printing must be true or false";
assert check (builtins.isList p.network.openPorts && lib.allUnique p.network.openPorts && builtins.length p.network.openPorts <= 40 && lib.all port p.network.openPorts) "network.openPorts: such as udp:9000 or tcp:8000-8010, each once, at most 40";
assert check (lib.elem p.windows.scale [ 100 125 150 175 200 ]) "windows.scale must be 100, 125, 150, 175 or 200";
assert check (lib.elem p.windows.wine [ "stable" "staging" "ableton" "cubase" ]) "windows.wine must be stable, staging, ableton or cubase";
assert check (bool [ "windows" "asio" ]) "windows.asio must be true or false";
assert check (lib.elem p.windows.manager [ "" "bottles" "lutris" "heroic" ]) "windows.manager must be empty, bottles, lutris or heroic";
assert check (lib.elem p.fileManager [ "rustyfiles" "dolphin" "nautilus" "thunar" ]) "fileManager must be rustyfiles, dolphin, nautilus or thunar";
assert check (bool [ "live" "persistence" ] && bool [ "iso" "vmTools" ]) "live.persistence and iso.vmTools must be true or false";
assert check (builtins.isList p.iso.files && builtins.length p.iso.files <= 50 && lib.allUnique (map lib.toLower p.iso.files) && lib.all (matches "[A-Za-z0-9][A-Za-z0-9._-]{0,63}") p.iso.files && !lib.elem "autorun.inf" (map lib.toLower p.iso.files)) "iso.files: letters, digits, . _ - only, each once, at most 50";
assert check (lib.all (file: builtins.pathExists (../payload/files + "/${file}")) p.iso.files) "iso.files: a file is missing in payload/files";
assert check (lib.elem p.install.encrypt [ "ask" "yes" "no" ]) "install.encrypt must be ask, yes or no";
assert check (lib.elem p.install.layout [ "btrfs" "ext4" ]) "install.layout must be btrfs or ext4";
assert check (lib.elem p.install.besideWindows [ "ask" "no" ]) "install.besideWindows must be ask or no";
assert check (between 0 64 p.install.swap) "install.swap must be from 0 to 64 GiB";
assert check (bool [ "install" "snapshots" ] && bool [ "install" "secureBoot" ] && bool [ "install" "autoLogin" ]) "install.snapshots, install.secureBoot and install.autoLogin must be true or false";
assert check (!p.install.snapshots || p.install.layout == "btrfs") "install.snapshots needs install.layout btrfs";
assert check (lib.elem p.install.bootLoader [ "auto" "limine" ]) "install.bootLoader must be auto or limine";
assert check (!p.install.secureBoot || p.install.bootLoader == "limine") "install.secureBoot needs install.bootLoader limine";
assert check (lib.elem p.install.autoUpdate [ "off" "weekly" ]) "install.autoUpdate must be off or weekly";
assert check (bool [ "twinDesk" ]) "twinDesk must be true or false";
assert check (bool [ "smooth" ]) "smooth must be true or false";
assert check (allNames p.taskbar.pinned && builtins.length p.taskbar.pinned <= 12) "taskbar.pinned: at most 12 program names, such as firefox";
assert check (lib.elem p.audio.server [ "pipewire" "jack2" ]) "audio.server must be pipewire or jack2";
assert check (matches "hw:[A-Za-z0-9_]{1,32}(,[0-9]{1,2})?" p.audio.jackDevice) "audio.jackDevice must look like hw:0";
assert check (lib.elem p.audio.rate [ 44100 48000 88200 96000 176400 192000 ]) "audio.rate must be 44100, 48000, 88200, 96000, 176400 or 192000";
assert check (between 32 2048 p.audio.quantum) "audio.quantum must be a whole number from 32 to 2048";
assert check (between 16 2048 p.audio.minQuantum && between 32 8192 p.audio.maxQuantum) "audio.minQuantum must be from 16 to 2048, audio.maxQuantum from 32 to 8192";
assert check (p.audio.minQuantum <= p.audio.quantum && p.audio.quantum <= p.audio.maxQuantum) "audio.quantum must lie between audio.minQuantum and audio.maxQuantum";
assert check (builtins.isList p.audio.allowedRates && lib.allUnique p.audio.allowedRates && lib.all (
  n: lib.elem n [ 44100 48000 88200 96000 176400 192000 ]
) p.audio.allowedRates) "audio.allowedRates: 44100, 48000, 88200, 96000, 176400 or 192000, each once";
assert check (lib.elem p.audio.rate p.audio.allowedRates) "audio.rate must be one of audio.allowedRates";
assert check (between 0 14 p.audio.resampleQuality) "audio.resampleQuality must be from 0 to 14";
assert check (bool [ "audio" "jackByDefault" ] && bool [ "audio" "jackDesktopSound" ] && bool [ "audio" "systemCheck" ]) "audio.jackByDefault, audio.jackDesktopSound and audio.systemCheck must be true or false";
assert check (builtins.isList p.audio.modules && lib.allUnique p.audio.modules && lib.all (
  n: lib.elem n [ "noiseRemoval" "virtualCable" "equalizer" "network" ]
) p.audio.modules) "audio.modules: noiseRemoval, virtualCable, equalizer or network, each once";
assert check (between 2 8 p.audio.jackPeriods) "audio.jackPeriods must be from 2 to 8";
assert check (matches "[A-Za-z0-9._-]{0,100}" p.soundCard.match) "soundCard.match: letters, digits . _ - only, at most 100";
assert check (matches "([A-Za-z0-9][A-Za-z0-9 ._+-]{0,39})?" p.soundCard.name) "soundCard.name: letters, digits, space . _ + - only, at most 40";
assert check (p.soundCard.name == "" || p.soundCard.match != "") "soundCard.name needs soundCard.match, or every card gets that name";
assert check (between 0 8192 p.soundCard.headroom) "soundCard.headroom must be from 0 to 8192";
assert check (lib.elem p.soundCard.periodSize [ 0 16 32 64 128 256 512 1024 2048 ]) "soundCard.periodSize must be 0, or 16, 32, 64 and so on to 2048";
assert check (lib.elem p.soundCard.periods [ 0 2 3 4 6 8 16 ]) "soundCard.periods must be 0, 2, 3, 4, 6, 8 or 16";
assert check (lib.elem p.soundCard.rate [ 0 44100 48000 88200 96000 176400 192000 ]) "soundCard.rate must be 0 or a sample rate such as 48000";
assert check (lib.elem p.soundCard.format [ "" "S16LE" "S24LE" "S24_32LE" "S32LE" ]) "soundCard.format must be empty, S16LE, S24LE, S24_32LE or S32LE";
assert check (lib.all (key: bool [ "soundCard" key ]) [ "neverSleep" "proAudio" "irqMode" "disableBatch" "implicitFeedback" ]) "soundCard.neverSleep, proAudio, irqMode, disableBatch and implicitFeedback must be true or false";
assert check (allNames p.audio.daws && allNames p.audio.plugins && allNames p.packages) "audio.daws, audio.plugins and packages are lists of package names";
assert check (lib.elem p.tuning.power [ "maximum" "automatic" ]) "tuning.power must be maximum or automatic";
assert check (bool [ "tuning" "idlePolling" ]) "tuning.idlePolling must be true or false";
assert check (bool [ "tuning" "dawMode" ] && bool [ "tuning" "tickless" ]) "tuning.dawMode and tuning.tickless must be true or false";
assert check (bool [ "tuning" "smt" ] && bool [ "tuning" "laptop" ] && bool [ "tuning" "wifiAwake" ]) "tuning.smt, tuning.laptop and tuning.wifiAwake must be true or false";
assert check (!p.tuning.laptop || p.tuning.power == "automatic") "tuning.laptop saves power and tuning.power = maximum does not: choose one";
assert check (!p.tuning.laptop || !p.tuning.idlePolling) "tuning.laptop saves power and tuning.idlePolling does not: choose one";
assert check (lib.elem p.hardware.graphics graphics) "hardware.graphics must be auto, nvidia, nvidia-580 or nvidia-470";
assert check (p.unfree || lib.all (choice: choice == "auto") ([ p.hardware.graphics ] ++ map (e: e.graphics or "auto") p.boot.entries)) "NVIDIA's driver is proprietary: set unfree to true, or graphics to auto";
assert check (bool [ "hardware" "videoAcceleration" ] && bool [ "hardware" "bluetooth" ]) "hardware.videoAcceleration and hardware.bluetooth must be true or false";
assert check (each [ "opencl" "tools" ] p.hardware.mesa) "hardware.mesa: opencl or tools, each once";
assert check (each [ "streamdeck" "tablet" ] p.hardware.devices) "hardware.devices: streamdeck or tablet, each once";
assert check (each (lib.attrNames drivers) p.hardware.extraDrivers) "hardware.extraDrivers: only names from lib/drivers.json, each once";
assert check (builtins.isList p.kernelSettings.blockModules && lib.allUnique p.kernelSettings.blockModules && builtins.length p.kernelSettings.blockModules <= 40
  && lib.all (matches "[A-Za-z0-9_-]{1,56}") p.kernelSettings.blockModules) "kernelSettings.blockModules: names of drivers, such as nouveau, each once, at most 40";
assert check (bool [ "memory" "zram" ]) "memory.zram must be true or false";
assert check (bool [ "windows" "enable" ] && bool [ "windows" "vstBridge" ]) "windows.enable and windows.vstBridge must be true or false";
assert check (bool [ "windows" "installLive" ]) "windows.installLive must be true or false";
assert check (builtins.isList p.windows.parts && lib.allUnique p.windows.parts && lib.all (
  n: lib.elem n [ "vcrun2022" "vcrun2013" "vcrun2010" "corefonts" "d3dcompiler_47" "dxvk" ]
) p.windows.parts) "windows.parts: vcrun2022, vcrun2013, vcrun2010, corefonts, d3dcompiler_47 or dxvk, each once";
assert check (bool [ "unfree" ]) "unfree must be true or false";
assert check (lib.all (n: builtins.isString n && safe n) p.tuning.extraDaws) "tuning.extraDaws: program names without spaces or folders";
assert check (builtins.isBool p.tray.latencyChecker) "tray.latencyChecker must be true or false";
assert check (badBranding == [ ]) "not allowed: ${toString badBranding} (see tools/studio/studio.py for the rules)";
assert check (lib.elem p.iso.compression [ "release" "balanced" "fast" "none" ]) "iso.compression must be release, balanced, fast or none";
assert check (bool [ "iso" "manuals" ] && bool [ "iso" "rescueTools" ]) "iso.manuals and iso.rescueTools must be true or false";
assert check (builtins.isList p.storage.filesystems && lib.allUnique p.storage.filesystems && lib.all (
  n: lib.elem n [ "cifs" "exfat" "f2fs" "ntfs" "xfs" "zfs" ]
) p.storage.filesystems) "storage.filesystems: cifs, exfat, f2fs, ntfs, xfs or zfs, each once";
assert check (lib.elem p.storage.scheduler [ "auto" "bfq" ]) "storage.scheduler must be auto or bfq";
assert check (bool [ "extras" "flatpak" ] && bool [ "extras" "appimage" ]) "extras.flatpak and extras.appimage must be true or false";
assert check (lib.elem p.customModule [ "" "custom.nix" ]) "customModule must be empty or custom.nix";
assert check (p.customModule == "" || builtins.pathExists ../payload/custom.nix) "your own NixOS settings are on, but payload/custom.nix is missing";
assert check (builtins.isList p.apps && lib.all (
  a: builtins.isAttrs a && lib.attrNames a == [ "file" "name" ]
    && matches "[A-Za-z0-9][A-Za-z0-9 ._+-]{0,47}" a.name
    && matches "[A-Za-z0-9][A-Za-z0-9._-]{0,63}\\.[eE][xX][eE]" a.file
) p.apps) "each app needs a name (letters, digits, space . _ + -) and an .exe file without spaces";
assert check (lib.allUnique (map (a: lib.toLower a.file) p.apps)) "two apps use the same file";
assert check (builtins.isList p.plugins && lib.all (
  a: builtins.isAttrs a && lib.attrNames (removeAttrs a [ "firstStart" "switches" "target" ]) == [ "file" "name" "sha256" ]
    && builtins.isBool (a.firstStart or false)
    && lib.elem (a.target or "linux") [ "linux" "windows" "both" ]
    && matches "[A-Za-z0-9 ._,:;=/+()\\\\\"-]{0,200}" (a.switches or "")
    && matches "[A-Za-z0-9][A-Za-z0-9 ._+()-]{0,79}" a.name
    && matches "[A-Za-z0-9][A-Za-z0-9._-]{0,99}\\.([eE][xX][eE]|[mM][sS][iI])" a.file
    && matches "[0-9a-f]{64}" a.sha256
) p.plugins) "each plug-in installer needs a name, an .exe or .msi file without spaces, and its sha256";
assert check (lib.allUnique (map (a: lib.toLower a.file) p.plugins)) "two plug-in installers use the same file";
assert check (builtins.isList p.pluginFolders && lib.all (
  a: builtins.isAttrs a && lib.attrNames (removeAttrs a [ "target" ]) == [ "file" "linux" "name" "sha256" "windows" ]
    && lib.elem (a.target or "linux") [ "linux" "windows" "both" ]
    && matches "[A-Za-z0-9][A-Za-z0-9 ._+()-]{0,79}" a.name
    && matches "[A-Za-z0-9][A-Za-z0-9._-]{0,79}" a.file
    && !matches ".*\\.([eE][xX][eE]|[mM][sS][iI]|[jJ][sS][oO][nN])" a.file
    && matches "[0-9a-f]{64}" a.sha256
    && builtins.isInt a.linux && builtins.isInt a.windows && a.linux >= 0 && a.windows >= 0 && a.linux + a.windows > 0
) p.pluginFolders) "each VST folder needs a name, a folder without spaces, its sha256 and how many plug-ins it has";
assert check (lib.allUnique (map (a: lib.toLower a.file) p.pluginFolders)) "two VST folders have the same name";
p
