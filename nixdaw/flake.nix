{
  description = "Nix-DAW: a NixOS audio workstation with a Windows 11-style desktop";

  # Stable NixOS 26.11. flake.lock pins the exact release; `nix flake update` moves it.
  inputs.nixpkgs.url = "https://channels.nixos.org/nixos-26.11/nixexprs.tar.xz";

  # The theme editor's SDK and the two small libraries it needs. Fetched only for a theme with
  # colours of its own.
  inputs.theme-sdk = {
    url = "https://github.com/SannyGrooves/nixos-theme-sdk/archive/e58bc9045048a20e8e69198b698924c3eac045e5.tar.gz";
    flake = false;
  };
  # The glass effect. Fetched only when the profile turns it on.
  inputs.liquid-glass = {
    url = "https://github.com/SannyGrooves/liquid-glass/archive/e9e0d92e19f805046a1687bf5e4b7089c8905ef4.tar.gz";
    flake = false;
  };
  inputs.base16 = {
    url = "https://github.com/SenchoPens/base16.nix/archive/75ed5e5e3fce37df22e49125181fa37899c3ccd6.tar.gz";
    flake = false;
  };
  inputs.from-yaml = {
    url = "https://github.com/SenchoPens/fromYaml/archive/106af9e2f715e2d828df706c386a685698f3223b.tar.gz";
    flake = false;
  };

  # The RustyFiles file manager. Fetched only when profile.json chooses it.
  inputs.rustyfiles = {
    url = "https://github.com/SannyGrooves/NixOS-rustyfiles/archive/b5c6b23818f6774c96b1d2c1b1218a1f5007b103.tar.gz";
    flake = false;
  };

  # Wine with changes for Ableton Live, and changes to Wine for Cubase. Fetched only when profile.json chooses them.
  inputs.ableton-linux = {
    url = "https://github.com/shibco/ableton-linux/archive/1b1f596d17bb86675117f2ec315acd21b143e88c.tar.gz";
    flake = false;
  };
  inputs.vstenv = {
    url = "https://github.com/dguedry/vstenv/archive/e1b82d31b1f18caa215cf191c99d28031fa3a17b.tar.gz";
    flake = false;
  };

  # Smooth, a session with a floating bar. Fetched only when profile.json chooses it.
  inputs.smooth = {
    url = "https://github.com/SannyGrooves/smooth-linux-/archive/dccde8f11c74fa1ef1c68de1bd5e15c34ce7f722.tar.gz";
    inputs.nixpkgs.follows = "nixpkgs";
  };

  # TwinDesk. Fetched only when profile.json chooses it.
  inputs.twindesk = {
    url = "https://github.com/SannyGrooves/NixOS-TwinDesk/archive/1de467398501cd4cb78d555647232281733c7720.tar.gz";
    inputs.nixpkgs.follows = "nixpkgs";
  };

  outputs =
    { self, nixpkgs, ... }:
    let
      system = "x86_64-linux";
      lib = nixpkgs.lib;
      pkgs = nixpkgs.legacyPackages.${system};

      # Everything a user (or the ISO builder tool) changes lives in profile.json.
      profile = import ./lib/profile.nix {
        inherit lib;
        file = ./profile.json;
      };

      mkSystem = mkSystemWith profile;
      mkSystemWith =
        profile: modules:
        lib.nixosSystem {
          inherit system;
          specialArgs = {
            inherit profile;
            flakeSelf = self;
          };
          modules = [ ./modules ] ++ modules;
        };

      iso = self.nixosConfigurations.iso.config;
      installed = self.nixosConfigurations.installed.config;
      inherit (self.nixosConfigurations.image.config.system.build) images;
      kernel = installed.boot.kernelPackages.kernel;
    in
    {
      nixosConfigurations = {
        iso = mkSystem [ ./hosts/iso.nix ];
        iso-test = mkSystem [
          ./hosts/iso.nix
          ./hosts/test.nix
        ];
        installed = mkSystem [ ./hosts/installed.nix ];
        # A disk that starts right away. Its builds are the packages image-* below.
        image = mkSystemWith (profile // { install = profile.install // import ./lib/image-install.nix; }) [
          ./hosts/installed.nix
          ./hosts/image.nix
        ];
      };

      packages.${system} = {
        default = self.packages.${system}.iso;
        iso = iso.system.build.isoImageWithProgress;
        iso-test = self.nixosConfigurations.iso-test.config.system.build.isoImageWithProgress;
        image-raw-efi = images.raw-efi;
        image-hyperv = images.hyperv;
        image-virtualbox = images.virtualbox;
        # The finished .config of the selected kernel, without compiling the kernel.
        kernel-config = kernel.configfile;
        kmod-nixdaw = installed.boot.kernelPackages.callPackage ./pkgs/kmod-nixdaw { };
        impossible-vm = pkgs.callPackage ./pkgs/impossible-vm.nix { };
        # What the plug-ins in uploaded VST folders miss. The builder shows it after an export.
        plugin-libraries = iso.daw.pluginLibraries;
        latency-tray = pkgs.callPackage ./pkgs/latency-tray { };
        rustyfiles = pkgs.callPackage "${self.inputs.rustyfiles}/nix/package.nix" { };
        ovmf = pkgs.OVMF.fd;
        ovmf-secure = pkgs.OVMFFull.fd; # with Secure Boot, for tests/install_test.py --kind secure
        qemu = pkgs.qemu_kvm;
      };

      # Which parts of profile.json NixOS cannot make. The builder asks this before a build.
      compatibility = import ./lib/compat.nix { inherit lib nixpkgs system profile; };

      devShells.${system}.kernel = pkgs.mkShell {
        inputsFrom = [ kernel ];
        packages = [
          pkgs.ncurses
          pkgs.pkg-config
        ];
        KDIR = "${kernel.dev}/lib/modules/${kernel.modDirVersion}/build";
      };
    };
}
