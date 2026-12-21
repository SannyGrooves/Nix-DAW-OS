# Desktop with Windows 11 features and looks

The specification already exists: `docs/design/shell.md` and `docs/design/tokens.json` in the impossible-os repository describe every surface to the pixel. DAW-OS implements that design. It does not make a second one.

## Two stages

| Stage | What it is | Why |
| --- | --- | --- |
| A | KDE Plasma 6.8 on Wayland, themed from `tokens.json` | A complete, usable desktop early, with GPU drivers, scaling and accessibility |
| B | An own shell drawn with Impossible UI, one surface at a time | The exact design, sharing controls with SDK programs |

In stage B, KWin stays as the compositor. Only the taskbar, Start, flyouts and menus are replaced. If a replacement is not ready, the Plasma part stays.

```nix
# file: modules/desktop.nix
{ config, lib, pkgs, ... }:
let
  cfg = config.dawos.desktop;
in
{
  options.dawos.desktop.enable =
    lib.mkEnableOption "the Windows 11 style Plasma desktop" // { default = true; };

  config = lib.mkIf cfg.enable {
    services.desktopManager.plasma6.enable = true;
    services.displayManager.sddm = {
      enable = true;
      wayland.enable = true;
    };
    fonts.packages = [ pkgs.cascadia-code pkgs.inter ];
    programs.kdeconnect.enable = true;
  };
}
```

This module is stock Plasma. The theme below is not written yet.

## Design values

Read these from `tokens.json` when the theme is generated. Do not type them into theme files by hand.

| Item | Value |
| --- | --- |
| Accent, dark theme | `#60CDFF`, black text on it |
| Window background, dark | `#202020`, inactive `#2B2B2B` |
| Corner radius | 8 for windows, menus and flyouts; 4 for controls |
| Taskbar | 48 high, buttons 40, icons 24, gap 4, centred |
| Running indicator | 3 high; 6 wide when idle, 16 in the accent colour when focused |
| Start menu | 640 x 720, 12 above the taskbar, pinned grid 6 x 3 |
| Quick settings | 360 wide, 3 x 2 toggles |
| Title bar | 32 high, caption buttons 46 wide, close hover `#C42B1C` |
| Text | Selawik: caption 12/16, body 14/20, subtitle 20/28, title 28/36. Cascadia Code for the terminal |
| Motion | 83, 167 and 250 ms; decelerate curve `0, 0, 0, 1` |

**Frosted glass is deliberate.** The design keeps the shapes of Windows 11 but gives shell surfaces and active window frames its own glass. Lists, text and settings stay solid. The strength is a user setting: Light, Balanced or Rich.

| Glass surface, dark | Tint | Opacity | Blur |
| --- | --- | --- | --- |
| Taskbar | `#1C1C1C` | 169/255 | 30 |
| Start | `#202020` | 181/255 | 36 |
| Flyouts | `#2C2C2C` | 189/255 | 36 |
| Menus | `#2C2C2C` | 199/255 | 26 |
| Window frames | `#202020` | 189/255 | 28 |

The blur numbers are the box radius of the Impossible OS renderer. KWin uses another scale, so match it by comparing screenshots.

## Theme generator

One script reads `tokens.json` and writes everything stage A needs:

| Output | Used by |
| --- | --- |
| Two `.colors` files, dark and light | Plasma and Qt programs |
| Plasma style (SVG) | Taskbar, menus and flyouts |
| Window decoration | KWin title bars |
| GTK CSS | GTK programs |
| `.reg` file with theme and accent | Wine programs |
| Layout script | Centred taskbar and its order |

`tokens.json` is GPL-3.0, so the generated theme is too. Selawik is not packaged in Nix-DAW. Package it from the SDK's `fonts/` folder, with its Open Font License file.

## Features

"Plasma" means the function exists and needs configuration or theming. "Build" means new work.

| Windows 11 | DAW-OS | Work |
| --- | --- | --- |
| Centred taskbar, previews, badges | Icons-only task manager | Plasma |
| Start with pinned, recommended and search | Own launcher widget over KRunner | Build |
| Quick settings | Own flyout over the system tray services | Build |
| Notifications, calendar, Do not disturb, Focus | Notification service; combined flyout | Plasma, then build |
| Snap layouts (hover on maximise, Win+Z) | KWin tiling; the six-layout flyout | Build |
| Task view, virtual desktops | KWin Overview | Plasma |
| Alt+Tab | KWin task switcher in the design's look | Plasma |
| File Explorer with tabs | Dolphin | Plasma |
| Settings | System Settings; own front page later | Plasma, then build |
| Terminal with tabs | Konsole | Plasma |
| Clipboard history (Win+V), emoji panel (Win+.) | Klipper and Plasma's emoji selector | Plasma |
| Snipping Tool | Spectacle | Plasma |
| Task Manager | Plasma System Monitor | Plasma |
| Night light, HDR, per-screen scaling | KWin | Plasma |
| Phone Link | KDE Connect | Plasma |
| BitLocker | LUKS2, unlocked by the TPM | Configure |
| Windows Hello | Fingerprint (`fprintd`) and FIDO2 keys | Configure |
| Windows Update, going back | NixOS generations, with a graphical page | Build |
| Windows Sandbox | Disposable NixOS virtual machine | Build |
| Hyper-V | KVM with virt-manager | Configure |
| Microsoft Store | Discover with Flatpak | Configure |

Not planned: Copilot, Widgets with online news, Microsoft account sign-in and OneDrive integration.

## Keyboard

| Keys | Action |
| --- | --- |
| Win | Start |
| Win+A, Win+N | Quick settings, notifications |
| Win+D, Win+E, Win+I | Desktop, files, settings |
| Win+L | Lock |
| Win+V, Win+. | Clipboard history, emoji |
| Win+Z, Win+arrows | Snap layouts, snap |
| Win+Tab, Win+Ctrl+Left/Right | Task view, switch desktop |
| Win+Shift+S | Screenshot |
| Ctrl+Shift+Esc | Task Manager |

## Stage B: Impossible UI on Wayland

Impossible UI is portable C without system calls. It reaches its surroundings through a table of functions in `ui/host.h`. The shell needs a Wayland version of that table:

| Slot | Wayland implementation |
| --- | --- |
| `alloc`, `realloc`, `free`, `now_ms` | libc, `CLOCK_MONOTONIC` |
| `popup_open`, `popup_move`, `popup_close` | `xdg_popup` |
| `set_cursor`, `caret_blink_ms` | cursor-shape protocol, desktop settings |
| `ime_set_rect` | text-input protocol |
| `present_materials`, `transparency_enabled` | KWin's blur protocol, or draw solid |
| `appearance`, `system_palette` | the settings portal and `imp_knf` |
| `open_url`, `file_pick` | desktop portals |
| `play_sound`, `announce` | PipeWire, AT-SPI |

Taskbar and flyouts are placed with the layer-shell protocol. The SDK's own engine, `ui/engine_kit.c`, is used as it is, so no adapter for `abi/engine.json` is needed on Linux.

The SDK has eight controls today: button, toggle, text box, list view, menu, dialog, tooltip and title bar. That is enough for the taskbar, menus and quick settings except the sliders. Start also needs a scrolling grid. Begin with the taskbar.

## Acceptance

- Screenshots at 100%, 150% and 200% scale match the design's mockup in position and size, within one pixel. Glass is compared by eye.
- Every function works by keyboard alone and is named correctly by the Orca screen reader.
- The taskbar can crash and restart without closing a window.
- An open Start menu does not cause an audio dropout at 128 frames.
