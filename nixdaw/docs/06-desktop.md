# Windows 11 look and features

The desktop is KDE Plasma 6 arranged like Windows 11. It is a resemblance, not a copy: no Microsoft artwork, icons, fonts, sounds or logos are used, so you can share the image.

## Look

| Windows 11 | Here | Set in |
|---|---|---|
| Centred taskbar | Bottom panel, Start and pinned apps in the middle | `pkgs/win11-look` (layout script) |
| Start button | Plasma application menu with the NixOS snowflake | same |
| Fluent icons | DAW-OS glass icons; Fluent (open-source) for what they lack | `icons.set`, `pkgs/icons` |
| Segoe UI | Inter for the desktop; Selawik for Windows programs | `modules/desktop.nix`, `modules/windows.nix` |
| Cascadia Code | Cascadia Code | `modules/desktop.nix` |
| Dark / light mode | Breeze Dark / Breeze Light, or your own colours | `theme.mode`, `theme.colors` |
| Accent colour | Same idea | `theme.accent` |
| Wallpaper | A gradient drawn at build time | `pkgs/win11-look` |
| Rounded windows, Mica | Breeze's own corners and blur, or the [glass effect](#icons-and-theme). **No Mica** | – |

Only dark mode was looked at in the emulator. Light mode builds from the same file.

## Icons and theme

The page **Icons and theme** in the builder writes these settings to `profile.json`. The theme goes into `modules/theme.nix`.

| Setting | Default | Values |
|---|---|---|
| `icons.set` | `"daw-os-glass"` | `daw-os-glass`, `daw-os` (dark), `fluent`, `import` (your `.zip`) |
| `theme.colors` | `[]` | empty for KDE's own colours, or the 16 colours of a base16 scheme, such as `"1e1e2e"` |
| `theme.font`, `theme.mono` | `"Inter"`, `"Cascadia Code"` | a name from `lib/looks.json` |
| `theme.fontSize`, `theme.monoSize` | `10` | points |
| `theme.cursor`, `theme.cursorSize` | `"breeze_cursors"`, `24` | a name from `lib/looks.json`, pixels |
| `theme.terminalOpacity` | `100` | percent |
| `theme.panelPosition`, `theme.panelSize` | `"bottom"`, `"normal"` | `bottom` or `top`; `small`, `normal` or `large` |
| `theme.panelFloating`, `theme.panelCentred` | `false`, `true` | `true` or `false` |
| `theme.panelOpacity` | `"adaptive"` | `adaptive`, `opaque`, `translucent` |
| `theme.glassEffect` | `"off"` | `off`, `subtle`, `standard`, `strong` |

Colours of your own go through [nixos-theme-sdk](https://github.com/SannyGrooves/nixos-theme-sdk), a copy of Stylix. It makes a KDE colour scheme called DawOsTheme and colours for the terminal and the text console. Without `theme.colors` the SDK is not used.

**Glass effect.** With `theme.glassEffect` on, the taskbar, the Start menu, menus, notifications and a see-through terminal bend and blur what is behind them, with light along the edge. It is [liquid-glass](https://github.com/SannyGrooves/liquid-glass), a copy of [Liquid Glass for GNOME Shell](https://github.com/ryohsuke1231/liquid-glass) with a version for KWin, KDE's window manager.

- It takes the place of KWin's own blur, so the two do not run together. It is compiled while the ISO is built, against the KWin of that ISO.
- `subtle` covers more and is the easiest to read; `strong` is the clearest.
- `theme.panelOpacity` still applies: an `opaque` taskbar has no glass.
- Without a graphics driver (most virtual machines) or on a very old graphics chip, the effect does not start, and neither does KWin's blur. Panels then look as with `off`; menus stay a little see-through.
- On a running system: System Settings, Window Management, Desktop Effects, **Liquid Glass**, and the Plasma style **Liquid Glass** under Colors & Themes. Turn on **Blur** when you turn the glass off there.

**Importing icons.** The builder checks the `.zip`, keeps only `.svg` and `.png` pictures and `index.theme` files, and saves the result as `payload/icons/icons.zip`. It stays out of git, but goes into the ISO and into a saved settings file, so check its licence before you share those.

- A pack with an `index.theme` in each theme folder keeps its folders. If it has a dark theme and a light one, choose which one to use.
- A `.zip` with only pictures becomes one theme. The file name decides which icon is replaced: `folder.svg`, `user-trash.svg`, `firefox.png`. The names are those of the [freedesktop list](https://specifications.freedesktop.org/icon-naming-spec/latest/).
- Icons that are not in the `.zip` come from the DAW-OS glass set, then from Fluent and Breeze.

Both DAW-OS sets have a theme for light and for dark desktops, and both are always installed. On a running system change them in System Settings, under Colors & Themes, Icons.

## Features and keys

`Meta` is the Windows key.

| Windows 11 | Here | Keys | Checked |
|---|---|---|---|
| Start menu and search | Application menu with search | `Meta` | emulator |
| File Explorer | rustyfiles, or [Dolphin](#file-manager) | `Meta+E` | emulator |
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

## File manager

`fileManager` in `profile.json`, or **Desktop, File manager** in the builder.

- **`rustyfiles`** (default): [rustyfiles](https://github.com/gelenmedya/rustyfiles) 1.3.3, MIT licence. It is on the taskbar and opens folders, `Meta+E`, and **Show in folder** from the browser and other programs. Dolphin stays in the menu, and still opens places that are not on this computer (`trash:/`, `smb://`) when a program asks to show them.
- **`dolphin`**: Plasma as it comes. rustyfiles is not built.

What to know about rustyfiles on DAW-OS:

- Its makers call the Linux version experimental, and it is written for Windows first. Some of its Windows features are missing on Linux.
- **It cannot drag files on Linux.** Its code for that is written for Windows and does nothing here, so you cannot drag a file onto a folder or a sample into a DAW. For that, use Dolphin from the menu, or the DAW's own file browser.
- NixOS has no package of it, so it is **compiled on the computer that builds the ISO** (`pkgs/rustyfiles`). That happens once; later builds reuse it until NixOS or the version changes.
- It does not update itself. A new version comes with a new ISO, after changing `version`, `rev` and the two hashes in `pkgs/rustyfiles/default.nix`.
- Three of its libraries need two features of Rust 1.100. NixOS 26.11 has Rust 1.99, where these are switched off; the package switches them on for those three libraries. This stops by itself once NixOS has 1.100.
- Network shares inside rustyfiles need GVfs, which DAW-OS does not run. Open them with Dolphin.
- It uses no audio library. Sitting idle it took about 0.5% of one processor core and 180 MB of memory, measured on a virtual screen.
- The taskbar pin is set at a user's first sign-in. On a system that is already installed, pin it yourself.
- The Start menu's **Favorites** still lists Dolphin. Right-click rustyfiles under All Applications to add it there.

How far it is tested:

- In an emulator without graphics acceleration only, **not on real hardware**. There a rustyfiles window took 30 to 50 seconds to open, and a Dolphin window 15 to 35.
- The boot test there opens a folder, uses **Show in folder** and presses `Meta+E`. All three opened rustyfiles.
- KWin, the window manager, crashed once in the emulator while rustyfiles opened a folder. It did not happen again in later tries, and the cause is not known.

## Change it

- **Pinned apps, language, keyboard, time zone:** pages in the builder, or `taskbar` and `locale` in `profile.json`.
- **Shortcuts:** Plasma ignores a system-wide shortcut file in `/etc/xdg`. Add keys to the application's `.desktop` entry, as `taskManagerKey` in `modules/desktop.nix` does, or set them per user in System Settings.
- **Wallpaper, logo and Start button:** use the ISO DAW Builder (`scripts/studio.sh`) or put the files in `branding/` ([guide 04](04-iso-builder.md#branding)). Use pictures you have the right to share.

These are system defaults. A user who changes a setting keeps their own choice, and an installed user's existing panel layout does not change when you rebuild. To see a new layout, use a fresh account or reset it with `plasma-apply-lookandfeel -a org.nixdaw.win11 --resetLayout`.
