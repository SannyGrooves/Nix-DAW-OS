# Windows 11 look and features

The desktop is KDE Plasma 6 arranged like Windows 11. It is a resemblance, not a copy: no Microsoft artwork, icons, fonts, sounds or logos are used, so you can share the image.

## Look

| Windows 11 | Here | Set in |
|---|---|---|
| Centred taskbar | Bottom panel, Start and pinned apps in the middle | `pkgs/win11-look` (layout script) |
| Start button | Plasma application menu with the NixOS snowflake | same |
| Fluent icons | Fluent icon theme (open-source) | same |
| Segoe UI | Inter for the desktop; Selawik for Windows programs | `modules/desktop.nix`, `modules/windows.nix` |
| Cascadia Code | Cascadia Code | `modules/desktop.nix` |
| Dark / light mode | Breeze Dark / Breeze Light | `theme.mode` |
| Accent colour | Same idea | `theme.accent` |
| Wallpaper | A gradient drawn at build time | `pkgs/win11-look` |
| Rounded windows, Mica | Breeze's own corners and blur. **No Mica** | – |

Only dark mode was looked at in the emulator. Light mode builds from the same file.

## Features and keys

`Meta` is the Windows key.

| Windows 11 | Here | Keys | Checked |
|---|---|---|---|
| Start menu and search | Application menu with search | `Meta` | emulator |
| File Explorer | Dolphin | `Meta+E` | emulator |
| Task Manager | System Monitor | `Ctrl+Shift+Esc` | emulator |
| Settings | System Settings | `Meta+I` | emulator |
| Snipping Tool | Spectacle | `Meta+Shift+S` | emulator |
| Lock | Screen locker | `Meta+L` | Plasma default, not tried |
| Show desktop | Show desktop | `Meta+D` | Plasma default, not tried |
| Clipboard history | Klipper | `Meta+V` | Plasma default, not tried |
| Snap windows | Quick tiling | `Meta+arrows` | Plasma default, not tried |
| Snap layouts | Tiling editor | `Meta+T` | Plasma default, not tried |
| Task view, virtual desktops | Overview | `Meta+W` | Plasma default, not tried |
| Notifications, quick settings | System tray | – | tray visible |
| Widgets | Plasma widgets | – | not tried |
| Run `.exe` by double-click | Wine | – | command line tested; double-click not tried |
| Windows Hello, OneDrive, Microsoft Store, Copilot | none | – | not included |

The menu also lists **Discover**, KDE's software store. It does not install Nix packages; add those to `profile.json` instead.

## Change it

- **Pinned apps, language, keyboard, time zone:** pages in the builder, or `taskbar` and `locale` in `profile.json`.
- **Shortcuts:** Plasma ignores a system-wide shortcut file in `/etc/xdg`. Add keys to the application's `.desktop` entry, as `taskManagerKey` in `modules/desktop.nix` does, or set them per user in System Settings.
- **Wallpaper, logo and Start button:** use the ISO DAW Builder (`scripts/studio.sh`) or put the files in `branding/` ([guide 04](04-iso-builder.md#branding)). Use pictures you have the right to share.

These are system defaults. A user who changes a setting keeps their own choice, and an installed user's existing panel layout does not change when you rebuild. To see a new layout, use a fresh account or reset it with `plasma-apply-lookandfeel -a org.nixdaw.win11 --resetLayout`.
