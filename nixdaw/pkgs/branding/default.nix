# Turns the branding settings into the pictures the system needs: boot menus, boot splash,
# wallpaper and logo. The default artwork is drawn here; a file in branding/ replaces it.
{
  lib,
  runCommand,
  writeText,
  librsvg,
  imagemagick,
  grub2,
  dejavu_fonts,
  name,
  accent,
  mode ? "dark",
  logo ? null,
  wallpaper ? null,
  bootImage ? null,
}:
let
  dark = mode == "dark";

  # The mark: a waveform in a rounded square.
  logoSvg = writeText "logo.svg" ''
    <svg xmlns="http://www.w3.org/2000/svg" width="256" height="256" viewBox="0 0 256 256">
      <rect x="8" y="8" width="240" height="240" rx="56" fill="${accent}"/>
      <rect x="8" y="8" width="240" height="240" rx="56" fill="url(#shade)"/>
      <defs>
        <linearGradient id="shade" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stop-color="#ffffff" stop-opacity="0.18"/>
          <stop offset="1" stop-color="#000000" stop-opacity="0.35"/>
        </linearGradient>
      </defs>
      <g stroke="#ffffff" stroke-width="18" stroke-linecap="round">
        <path d="M52 112v32"/><path d="M90 84v88"/><path d="M128 52v152"/>
        <path d="M166 96v64"/><path d="M204 116v24"/>
      </g>
    </svg>
  '';

  # Layered sine curves. `bars` draws them as the lines of a signal, low on the screen.
  waves =
    { top, bottom, line, width, height }:
    let
      row = y: opacity: shift: ''
        <path fill="none" stroke="${line}" stroke-opacity="${opacity}" stroke-width="3"
          d="M ${toString (0 - shift)} ${toString y} q 320 -170 640 0 t 640 0 t 640 0 t 640 0 t 640 0"/>
      '';
    in
    writeText "background.svg" ''
      <svg xmlns="http://www.w3.org/2000/svg" width="${toString width}" height="${toString height}" viewBox="0 0 2560 1440" preserveAspectRatio="xMidYMid slice">
        <defs>
          <linearGradient id="sky" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0" stop-color="${top}"/><stop offset="1" stop-color="${bottom}"/>
          </linearGradient>
          <radialGradient id="glow" cx="0.5" cy="0.5" r="0.5">
            <stop offset="0" stop-color="${accent}" stop-opacity="0.45"/>
            <stop offset="1" stop-color="${accent}" stop-opacity="0"/>
          </radialGradient>
        </defs>
        <rect width="2560" height="1440" fill="url(#sky)"/>
        <ellipse cx="1750" cy="1180" rx="1100" ry="620" fill="url(#glow)"/>
        ${row 1080 "0.55" 0}
        ${row 1120 "0.38" 180}
        ${row 1165 "0.26" 340}
        ${row 1215 "0.16" 90}
        ${row 1270 "0.10" 260}
      </svg>
    '';

  deskTop = if dark then "#080d1a" else "#eaf2fd";
  deskBottom = if dark then "#122347" else "#a9c9f2";

  wallpaperSvg = waves {
    top = deskTop;
    bottom = deskBottom;
    line = if dark then "#ffffff" else accent;
    width = 2560;
    height = 1440;
  };
  # Boot screens are always dark: the menu text is light.
  bootSvg = waves {
    top = "#05070d";
    bottom = "#0d1730";
    line = "#ffffff";
    width = 1920;
    height = 1080;
  };

  theme = writeText "theme.txt" ''
    title-text: ""
    desktop-image: "background.png"
    desktop-color: "#070b14"
    message-font: "Brand Regular 18"
    message-color: "#ffffff"
    terminal-font: "Unifont Regular"

    + image {
      left = 50%-52
      top = 9%
      width = 104
      height = 104
      file = "logo.png"
    }
    + label {
      left = 0
      top = 9%+120
      width = 100%
      height = 40
      align = "center"
      font = "Brand Regular 30"
      color = "#ffffff"
      text = "${name}"
    }
    + boot_menu {
      left = 50%-310
      width = 620
      top = 9%+190
      height = 100%-9%-190-12%
      item_font = "Brand Regular 18"
      item_color = "#b9c3d6"
      selected_item_color = "#ffffff"
      selected_item_pixmap_style = "select_*.png"
      item_height = 36
      item_padding = 12
      item_spacing = 4
      scrollbar = false
    }
    + progress_bar {
      id = "__timeout__"
      left = 50%-200
      top = 92%
      width = 400
      height = 6
      show_text = false
      fg_color = "${accent}"
      bg_color = "#1c2740"
      border_color = "#1c2740"
    }
  '';
in
runCommand "branding"
  {
    nativeBuildInputs = [
      librsvg
      imagemagick
      grub2
    ];
  }
  ''
    export HOME=$TMPDIR
    share=$out/share
    icons=$share/icons/hicolor
    mkdir -p $out/grub-theme $share/wallpapers $share/daw-os $icons/256x256/apps

    # Any picture, any size: fill the frame and crop what sticks out.
    cover() { # input width height output
      magick "$1" -auto-orient -resize "$2x$3^" -gravity center -extent "$2x$3" -depth 8 "PNG24:$4"
    }
    square() { # input size output
      magick -background none "$1" -auto-orient -resize "$2x$2" -gravity center -extent "$2x$2" -depth 8 "PNG32:$3"
    }

    ${
      if logo != null && lib.hasSuffix ".png" (toString logo) then
        "cp ${logo} source.png"
      else
        "rsvg-convert --width 512 --height 512 --keep-aspect-ratio ${if logo != null then "${logo}" else "${logoSvg}"} -o source.png"
    }
    square source.png 256 $share/daw-os/logo.png
    cp $share/daw-os/logo.png $icons/256x256/apps/daw-os-logo.png
    square source.png 128 $out/plymouth.png
    square source.png 104 $out/grub-theme/logo.png

    ${
      if wallpaper != null then
        "cover ${wallpaper} 2560 1440 $share/wallpapers/daw-os.png"
      else
        "rsvg-convert ${wallpaperSvg} -o raw.png && cover raw.png 2560 1440 $share/wallpapers/daw-os.png"
    }

    ${
      if bootImage != null then
        "cp ${bootImage} boot-source"
      else
        "rsvg-convert ${bootSvg} -o boot-source"
    }
    cover boot-source 1920 1080 $out/grub-theme/background.png
    # The BIOS menu has no theme engine, so the mark is part of its picture.
    cover boot-source 800 600 bios.png
    square source.png 96 bios-logo.png
    magick bios.png bios-logo.png -gravity north -geometry +0+40 -composite -depth 8 PNG24:$out/isolinux.png

    cp ${theme} $out/grub-theme/theme.txt
    magick -size 8x8 xc:'${accent}' -depth 8 PNG32:$out/grub-theme/select_c.png

    font=${dejavu_fonts}/share/fonts/truetype/DejaVuSans.ttf
    grub-mkfont -n Brand -s 18 -o $out/grub-theme/brand-18.pf2 $font
    grub-mkfont -n Brand -s 30 -o $out/grub-theme/brand-30.pf2 $font
  ''
