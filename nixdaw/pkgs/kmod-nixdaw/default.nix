{ lib, stdenv, kernel, kernelModuleMakeFlags }:
stdenv.mkDerivation {
  pname = "kmod-nixdaw";
  version = "0.1-${kernel.version}";
  src = ./.;

  nativeBuildInputs = kernel.moduleBuildDependencies;
  hardeningDisable = [ "pic" ];

  makeFlags = kernelModuleMakeFlags ++ [
    "-C"
    "${kernel.dev}/lib/modules/${kernel.modDirVersion}/build"
    "M=$(PWD)"
  ];
  buildFlags = [ "modules" ];
  installFlags = [ "INSTALL_MOD_PATH=${placeholder "out"}" "DEPMOD=true" ];
  installTargets = [ "modules_install" ];

  meta = {
    description = "Nix-DAW example kernel module";
    license = lib.licenses.gpl2Only;
    platforms = lib.platforms.linux;
  };
}
