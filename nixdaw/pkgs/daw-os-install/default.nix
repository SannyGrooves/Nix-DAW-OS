# The disk installer on the live image. Its tests run as part of the build.
{ lib, stdenvNoCC, python3, makeWrapper, util-linux, dosfstools, btrfs-progs, e2fsprogs, cryptsetup, ntfs3g, systemd, git, nix, mkpasswd, nixos-install, nixos-generate-config, nixos-enter }:
stdenvNoCC.mkDerivation {
  pname = "daw-os-install";
  version = "1.0";
  src = lib.cleanSourceWith {
    src = ./.;
    filter = path: _: !(lib.hasSuffix "__pycache__" path);
  };
  nativeBuildInputs = [ makeWrapper python3 ];
  nativeCheckInputs = [ util-linux ];
  buildInputs = [ python3 ];
  doCheck = true;
  checkPhase = ''
    runHook preCheck
    python3 -m unittest discover -s tests
    runHook postCheck
  '';
  installPhase = ''
    runHook preInstall
    install -Dm755 install.py $out/bin/daw-os-install
    wrapProgram $out/bin/daw-os-install --prefix PATH : ${
      lib.makeBinPath [ util-linux dosfstools btrfs-progs e2fsprogs cryptsetup ntfs3g systemd git nix mkpasswd nixos-install nixos-generate-config nixos-enter ]
    }
    runHook postInstall
  '';
}
