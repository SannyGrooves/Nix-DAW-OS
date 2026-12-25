# The live ISO.
{ config, lib, pkgs, profile, flakeSelf, modulesPath, ... }:
let
  installer = pkgs.callPackage ../pkgs/daw-os-install { inherit (config.system.build) nixos-install nixos-generate-config; };
  inputs =
    lib.optional (profile.fileManager == "rustyfiles") "rustyfiles"
    ++ lib.optional profile.twinDesk "twindesk"
    ++ lib.optionals (profile.theme.colors != [ ]) [ "theme-sdk" "base16" "from-yaml" ]
    ++ lib.optional (profile.desktop == "plasma" && profile.theme.glassEffect != "off") "liquid-glass";
in
{
  imports = [
    (modulesPath + "/installer/cd-dvd/installation-cd-graphical-base.nix")
    ../modules/iso-progress.nix
  ];

  isoImage.edition = profile.name;
  image.baseName = lib.mkForce "${profile.branding.fileName}-${profile.branding.version}-x86_64";

  # Boot menu text, disc label and boot screens.
  isoImage.volumeID = profile.branding.volumeId;
  isoImage.appendToMenuLabel = lib.optionalString (profile.branding.menuLabel != "") " ${profile.branding.menuLabel}";
  isoImage.grubTheme = "${config.daw.branding.assets}/grub-theme";
  isoImage.efiSplashImage = "${config.daw.branding.assets}/grub-theme/background.png";
  isoImage.splashImage = "${config.daw.branding.assets}/isolinux.png";
  isoImage.syslinuxTheme = ''
    MENU TITLE ${profile.branding.name}
    MENU RESOLUTION 800 600
    MENU CLEAR
    MENU ROWS 6
    MENU VSHIFT 11
    MENU WIDTH 60
    MENU HSHIFT 19
    MENU MARGIN 2
    MENU CMDLINEROW -4
    MENU TIMEOUTROW -3
    MENU TABMSGROW  -2
    MENU HELPMSGROW -1
    MENU HELPMSGENDROW -1

    #                                FG:AARRGGBB  BG:AARRGGBB   shadow
    MENU COLOR BORDER       30;44      #00000000    #00000000   none
    MENU COLOR SCREEN       37;40      #FFC7CFDD    #00000000   none
    MENU COLOR TABMSG       31;40      #80C7CFDD    #00000000   none
    MENU COLOR TIMEOUT      1;37;40    #FFFFFFFF    #00000000   none
    MENU COLOR TIMEOUT_MSG  37;40      #FFC7CFDD    #00000000   none
    MENU COLOR CMDMARK      1;36;40    #FFC7CFDD    #00000000   none
    MENU COLOR CMDLINE      37;40      #FFFFFFFF    #00000000   none
    MENU COLOR TITLE        1;36;44    #FFFFFFFF    #00000000   none
    MENU COLOR UNSEL        37;44      #FFC7CFDD    #00000000   none
    MENU COLOR SEL          7;37;40    #FFFFFFFF    #FF${lib.substring 1 6 profile.theme.accent}   std
  '';
  isoImage.squashfsCompression =
    if profile.iso.compression == "fast" then
      "zstd -Xcompression-level 3"
    else
      "zstd -Xcompression-level 19";

  services.displayManager.autoLogin = {
    enable = true;
    user = "nixos";
  };
  programs.kde-pim.enable = false;

  users.users.nixos.extraGroups = [ "audio" ] ++ lib.optional (profile.audio.server == "jack2") "jackaudio";

  # The base installer image starts an SSH server and opens its port. A studio PC has no
  # use for that, and this image is meant to be given to others.
  services.openssh.enable = lib.mkForce false;

  # A live session must not lock or blank itself: its user has no password, and a
  # screen that turns off in the middle of a take or an install looks like a crash.
  # These two files are Plasma's; GNOME's settings follow below.
  environment.etc."xdg/kscreenlockerrc".text = ''
    [Daemon]
    Autolock=false
    LockOnResume=false
  '';
  environment.etc."xdg/powerdevilrc".text = ''
    [AC][Display]
    DimDisplayWhenIdle=false
    TurnOffDisplayWhenIdle=false

    [AC][SuspendAndShutdown]
    AutoSuspendAction=0
  '';

  daw.dconf = {
    "org/gnome/desktop/screensaver".lock-enabled = false;
    "org/gnome/desktop/lockdown".disable-lock-screen = true;
    "org/gnome/desktop/session".idle-delay = lib.gvariant.mkUint32 0;
    "org/gnome/settings-daemon/plugins/power" = {
      idle-dim = false;
      sleep-inactive-battery-type = "nothing";
    };
  };
  services.displayManager.gdm.autoSuspend = false;

  # The base ISO profile enables guest agents for several hypervisors. The Xen one
  # fails on every other machine and leaves a red "failed unit" behind.
  services.xe-guest-utilities.enable = lib.mkForce false;

  # The ISO carries its own source, so an installed system can start from it.
  environment.etc."nixdaw/flake".source = flakeSelf;
  # The NixOS source it was built from, so that the installer does not download it again.
  environment.etc."nixdaw/nixpkgs".source = flakeSelf.inputs.nixpkgs.outPath;
  # The same for RustyFiles, TwinDesk, the theme SDK and the glass effect, when this system uses them.
  environment.etc."nixdaw/inputs" = lib.mkIf (inputs != [ ]) {
    source = pkgs.linkFarm "nixdaw-inputs" (
      map (name: {
        inherit name;
        path = flakeSelf.inputs.${name}.outPath;
      }) inputs
    );
  };

  environment.systemPackages = [
    installer
    (pkgs.makeDesktopItem {
      name = "daw-os-install";
      desktopName = "Install ${profile.branding.name}";
      comment = "Install this system to a disk";
      exec = "sudo ${installer}/bin/daw-os-install";
      terminal = true;
      icon = "drive-harddisk";
      categories = [ "System" ];
    })
  ];
}
