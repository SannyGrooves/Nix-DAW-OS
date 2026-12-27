# The live ISO.
{ config, lib, pkgs, profile, flakeSelf, modulesPath, ... }:
let
  installer = pkgs.callPackage ../pkgs/daw-os-install { inherit (config.system.build) nixos-install nixos-generate-config; };
  keep = pkgs.callPackage ../pkgs/daw-os-keep { };
  onePart = ''
    SUBSYSTEM=="block", ENV{DEVTYPE}=="disk", KERNEL!="sr*", ENV{ID_FS_TYPE}=="iso9660", ENV{ID_PART_TABLE_TYPE}=="dos", SYMLINK-="disk/by-label/$env{ID_FS_LABEL_ENC}"
  '';
  inputs =
    lib.optional (profile.fileManager == "rustyfiles") "rustyfiles"
    ++ lib.optional profile.twinDesk "twindesk"
    ++ lib.optional profile.smooth "smooth"
    ++ lib.optionals (profile.theme.colors != [ ]) [ "theme-sdk" "base16" "from-yaml" ]
    ++ lib.optional (profile.desktop == "plasma" && profile.theme.glassEffect != "off") "liquid-glass"
    ++ lib.optional (profile.windows.enable && profile.windows.wine == "ableton") "ableton-linux"
    ++ lib.optional (profile.windows.enable && profile.windows.wine == "cubase") "vstenv";
  # NVIDIA's driver gives no picture on a computer with another card, so there is always a way around it.
  # tools/studio/rules.py knows of this entry too: menu().
  basic = entry: lib.elem "nomodeset" (entry.parameters or [ ]);
  entries =
    profile.boot.entries
    ++ lib.optional (profile.hardware.graphics != "auto" && !lib.any basic profile.boot.entries) {
      name = "Safe graphics";
      parameters = [ "nomodeset" "vga=792" ];
    };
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
  isoImage.prependToMenuLabel = lib.optionalString (profile.branding.menuPrefix != "") "${profile.branding.menuPrefix} ";
  isoImage.appendToMenuLabel = lib.optionalString (profile.branding.menuLabel != "") " ${profile.branding.menuLabel}";
  isoImage.grubTheme = "${config.daw.branding.assets}/grub-theme";
  isoImage.efiSplashImage = "${config.daw.branding.assets}/grub-theme/background.png";
  isoImage.splashImage = "${config.daw.branding.assets}/isolinux.png";
  isoImage.forceTextMode = profile.boot.textMenu;

  # More entries in the start menu: this same system with another kernel or other parameters.
  # The number keeps them in the order of the profile, because NixOS sorts them by name.
  specialisation = lib.listToAttrs (
    lib.imap1 (number: entry: {
      name = "entry-${toString number}";
      value.configuration = {
        isoImage.configurationName = entry.name;
        daw.kernel = lib.mkIf (entry ? kernel) entry.kernel;
        daw.graphics = lib.mkIf (entry ? graphics || basic entry) (entry.graphics or "auto");
        boot.kernelParams = entry.parameters or [ ];
      };
    }) entries
  );
  isoImage.syslinuxTheme = ''
    MENU TITLE ${profile.branding.name}
    MENU RESOLUTION 800 600
    MENU CLEAR
    MENU ROWS ${toString (lib.max 6 (4 + builtins.length entries))}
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
    {
      release = "zstd -Xcompression-level 19";
      balanced = "zstd -Xcompression-level 12";
      fast = "zstd -Xcompression-level 3";
      none = null;
    }
    .${profile.iso.compression};

  # NixOS's installer image sets these itself, so changing them needs mkForce.
  boot.loader.timeout = lib.mkIf (profile.boot.timeout != 10) (lib.mkOverride 60 profile.boot.timeout);
  boot.loader.grub.memtest86.enable = lib.mkIf (!profile.boot.memtest) (lib.mkForce false);
  boot.supportedFilesystems = lib.mkMerge [
    (lib.genAttrs (lib.subtractLists profile.storage.filesystems [ "cifs" "f2fs" "ntfs" "xfs" "zfs" ]) (_: lib.mkForce false))
    (lib.mkIf (lib.elem "exfat" profile.storage.filesystems) { exfat = true; })
  ];
  documentation = lib.mkIf (!profile.iso.manuals) {
    enable = lib.mkForce false;
    nixos.enable = lib.mkForce false;
    man.enable = lib.mkForce false; # also leaves out the program that shows them
  };
  # The desktops link everything under share, manuals included.
  environment.extraSetup = lib.mkIf (!profile.iso.manuals) ''
    rm -rf $out/share/man $out/share/info $out/share/doc
  '';
  environment.defaultPackages = lib.mkIf (!profile.iso.rescueTools) (lib.mkForce [ pkgs.rsync ]);

  services.displayManager.autoLogin = {
    enable = true;
    user = "nixos";
  };
  programs.kde-pim.enable = false;

  zramSwap.enable = profile.memory.zram; # compressed swap in memory; an installed system always has it

  users.users.nixos.extraGroups = [ "audio" ] ++ lib.optional (profile.audio.server == "jack2") "jackaudio";

  # The base installer image starts an SSH server and opens its port. A studio PC has no
  # use for that, and this image is meant to be given to others.
  services.openssh.enable = lib.mkForce false;

  # A live session must not lock or blank itself: its user has no password, and a
  # screen that turns off in the middle of a take or an install looks like a crash.
  # These two files are Plasma's; the settings of GNOME and XFCE follow below.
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
  daw.xfconf = {
    xfce4-power-manager.xfce4-power-manager = {
      dpms-enabled = false;
      lock-screen-suspend-hibernate = false; # there is no password to unlock it with
      inactivity-on-battery = {
        _type = "uint";
        _value = 0; # never
      };
    };
  };
  services.xserver.desktopManager.xfce.enableScreensaver = false;
  services.xserver.serverFlagsSection = lib.mkIf (profile.desktop == "xfce") ''
    Option "BlankTime" "0"
    Option "StandbyTime" "0"
    Option "SuspendTime" "0"
    Option "OffTime" "0"
  '';

  # The base ISO profile enables guest agents for several hypervisors. The Xen one
  # fails on every other machine and leaves a red "failed unit" behind.
  services.xe-guest-utilities.enable = lib.mkForce false;
  virtualisation = lib.mkIf (!profile.iso.vmTools) {
    vmware.guest.enable = lib.mkForce false;
    hypervGuest.enable = lib.mkForce false;
  };
  services.qemuGuest.enable = lib.mkIf (!profile.iso.vmTools) (lib.mkForce false);
  services.spice-vdagentd.enable = lib.mkIf (!profile.iso.vmTools) (lib.mkForce false);

  # Files that Windows and macOS see when the stick is in the computer.
  isoImage.contents = map (file: {
    source = ../payload/files + "/${file}";
    target = "/Files/${file}";
  }) profile.iso.files;

  # Linux sees the ISO twice on a stick: as the whole stick, and as its first part. When it uses
  # the whole stick, it refuses the part for your files. So only the first part gets the name.
  services.udev.extraRules = lib.mkIf profile.live.persistence onePart;
  boot.initrd.services.udev.rules = lib.mkIf profile.live.persistence onePart;

  # The part of the stick behind the ISO. Without it, the start goes on after a few seconds.
  # NixOS drops every file system of an ISO that is not set with the same force as its own.
  fileSystems = lib.mkIf profile.live.persistence (lib.mkImageMediaOverride {
    "/home" = {
      device = "/dev/disk/by-label/daw-os-keep";
      fsType = "ext4";
      options = [
        "nofail"
        "noatime"
        "x-systemd.device-timeout=5s"
        "x-systemd.before=systemd-user-sessions.service" # nobody signs in before the files are there
      ];
    };
  });

  # The ISO carries its own source, so an installed system can start from it.
  environment.etc."nixdaw/flake".source = flakeSelf;
  # The NixOS source it was built from, so that the installer does not download it again.
  environment.etc."nixdaw/nixpkgs".source = flakeSelf.inputs.nixpkgs.outPath;
  # The same for RustyFiles, TwinDesk, Smooth, the theme SDK, the glass effect and the changed Wines, when this system uses them.
  environment.etc."nixdaw/inputs" = lib.mkIf (inputs != [ ]) {
    source = pkgs.linkFarm "nixdaw-inputs" (
      map (name: {
        inherit name;
        path = flakeSelf.inputs.${name}.outPath;
      }) inputs
    );
  };

  environment.systemPackages = lib.optionals profile.live.persistence [
    keep
    (pkgs.makeDesktopItem {
      name = "daw-os-keep";
      desktopName = "Keep files on this stick";
      comment = "Make room on the USB stick, so that your files stay between starts";
      exec = "sudo ${keep}/bin/daw-os-keep";
      terminal = true;
      icon = "drive-removable-media-usb";
      categories = [ "System" ];
    })
  ]
  ++ [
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
