# What RustyFiles needs from the system: network shares, and pictures of videos and documents.
# Dolphin brings its own of both, so nothing is added when profile.json chooses it.
{
  lib,
  pkgs,
  profile,
  ...
}:
let
  # $1 size, $2 input, $3 output. pdftoppm adds .png to the name itself.
  pdfThumb = pkgs.writeShellScript "pdf-thumb" ''
    exec ${pkgs.poppler-utils}/bin/pdftoppm -f 1 -singlefile -png -scale-to "$1" "$2" "''${3%.png}"
  '';
  pdfThumbnailer = pkgs.writeTextDir "share/thumbnailers/pdf.thumbnailer" ''
    [Thumbnailer Entry]
    Exec=${pdfThumb} %s %i %o
    MimeType=application/pdf;
  '';
in
{
  config = lib.mkIf (profile.fileManager == "rustyfiles") {
    services.gvfs.enable = true; # Samba, WebDAV, NFS
    environment.systemPackages = [
      pkgs.ffmpegthumbnailer # video
      pkgs.libgsf # office files that carry their own picture
      pdfThumbnailer
    ];
  };
}
