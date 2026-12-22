{
  description = "Nix-DAW: a NixOS audio workstation with a Windows 11-style desktop";

  # Stable NixOS 26.11. flake.lock pins the exact release; `nix flake update` moves it.
  inputs.nixpkgs.url = "https://channels.nixos.org/nixos-26.11/nixexprs.tar.xz";

  outputs =
    { self, nixpkgs }:
    let
      system = "x86_64-linux";
      lib = nixpkgs.lib;
      pkgs = nixpkgs.legacyPackages.${system};

      # Everything a user (or the ISO builder tool) changes lives in profile.json.
      profile = import ./lib/profile.nix {
        inherit lib;
        file = ./profile.json;
      };

      mkSystem =
        modules:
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
      };

      packages.${system} = {
        default = self.packages.${system}.iso;
        iso = iso.system.build.isoImageWithProgress;
        iso-test = self.nixosConfigurations.iso-test.config.system.build.isoImageWithProgress;
        # The finished .config of the selected kernel, without compiling the kernel.
        kernel-config = kernel.configfile;
        kmod-nixdaw = installed.boot.kernelPackages.callPackage ./pkgs/kmod-nixdaw { };
        impossible-vm = pkgs.callPackage ./pkgs/impossible-vm.nix { };
        latency-tray = pkgs.callPackage ./pkgs/latency-tray { };
        ovmf = pkgs.OVMF.fd;
        qemu = pkgs.qemu_kvm;
      };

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
