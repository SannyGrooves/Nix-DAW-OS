# The desktop

Choose it in the builder under **Icons and theme**, or with `desktop` in `profile.json`:

| `desktop` | What you get |
|---|---|
| `"gnome"` (new ISOs) | GNOME 51 with a dock, minimise and maximise buttons and tray icons. With or without the [MacOSStyle theme](#macosstyle-theme) |
| `"plasma"` | KDE Plasma 6, arranged [like Windows 11](#look) |
| `"xfce"` | XFCE 4.20: small and quick, [for older computers](#xfce) |

A `profile.json` without `desktop` gets Plasma, so an older project or an installed system does not change its desktop with an update.

## MacOSStyle theme

`theme.macStyle` in `profile.json`, or **MacOSStyle theme** in the builder. Both variants follow `theme.mode`, dark or light.

| | MacOS WhiteSur (`"whitesur"`) | MacOS Tahoe (`"tahoe"`) |
|---|---|---|
| Windows, top bar, menus | [WhiteSur](https://github.com/vinceliuice/WhiteSur-gtk-theme) of 11 September 2026 | [MacTahoe](https://github.com/vinceliuice/MacTahoe-gtk-theme) of 28 September 2026 |
| Icons | [NixOS-MacTahoe-icon-theme](https://github.com/SannyGrooves/NixOS-MacTahoe-icon-theme) | the same |
| Mouse pointer | [MacTahoe cursors](https://github.com/vinceliuice/MacTahoe-icon-theme/tree/main/cursors) | the same |
| GNOME extensions | User Themes, Dash to Dock, Blur my Shell | the same |

**It needs GNOME.** The dock, the blur and the theme of the top bar are GNOME extensions. The builder sets the desktop to GNOME when you choose a variant and keeps the other desktops out of reach until you set the theme to Off. A `profile.json` that combines them by hand is refused, by the builder and by Nix.

The theme decides the icons, mouse pointer, colours, and the place of the dock. `icons.set`, `theme.colors`, `theme.cursor`, `theme.panelPosition`, `theme.panelFloating` and `theme.panelCentred` are kept but not used. `theme.accent` still colours the boot screens, and fonts, dock size and terminal opacity work as usual.

The packages are in `pkgs/mac-style/`, with fixed revisions. The makers' `install.sh` runs only inside the Nix build, never on your computer.

Limits:

- **GNOME 51:** the newest style sheets in both themes are for GNOME 48 and later. They work on 51, but a part that GNOME changed since can look slightly different.
- **GTK 4 programs** (Files, Settings, the terminal) ignore the normal theme setting. They get the theme through `~/.config/gtk-4.0/gtk.css`, a link that is made at sign-in when there is no such file yet. It follows the mode chosen in the builder, not the Dark Style switch in the top bar.
- **Flatpaks, Firefox, Qt and Windows programs, and most DAWs** draw their own windows and do not follow the theme.
- **RustyFiles** follows light, dark, the accent colour, the icons and the side of the window buttons. The buttons keep the shape of Windows. For round ones, choose Files under **Folders open in**.
- **Blur** needs a graphics driver to be quick. Turn it off in the program Extensions if a slow computer lags.
- The themes' wallpapers and Apple's logo are not included. The wallpaper stays the one from the builder.

## XFCE

The lightest of the three. In the emulator, the started desktop used about 780 MB of memory.

- **Taskbar:** the Start button opens a menu with search. Next to it are your pinned programs; one that runs gets a line below its icon ([docklike](https://docs.xfce.org/panel-plugins/xfce4-docklike-plugin/start)). Height, place, middle or left, and transparency work as on the other two. "Floating" makes it as wide as what is on it, without a gap.
- **Keys:** `Meta` opens the Start menu. `Meta+E`, `Ctrl+Shift+Esc`, `Meta+I`, `Meta+Shift+S`, `Meta+L`, `Meta+D`, `Meta+arrows` and `Meta+1` to `Meta+9` do what they do in Windows.
- **Your own colours** reach programs made with GTK, the terminal and the taskbar.
- **Night light** goes by the clock: warmer from 19:30, normal again at 7:30. XFCE has no setting for it. To turn it off: `systemctl --user mask --now daw-os-night-light`.
- **USB sticks** are ready to use as soon as you plug them in, with an icon on the desktop.

Limits: XFCE still runs on X11. It has no glass effect and no MacOSStyle theme, and the size of the screen is 100 or 200 percent. Defaults are in `modules/xfce.nix`, under `daw.xfconf`; what you change yourself is kept in `~/.config/xfce4`.

## GNOME and Plasma

- On GNOME the taskbar is [Dash to Dock](https://micheleg.github.io/dash-to-dock/): height, place, transparency, middle or left, and floating work as on Plasma.
- The glass effect and the Fluent look of Plasma are for Plasma only.
- Your own colours reach GNOME programs through GTK's colour names, and the accent becomes the nearest of GNOME's nine accents.
- These programs change places: Konsole and Ptyxis (terminal), System Settings and Settings, Dolphin and Files, System Monitor of each.
- The live system does not lock itself. An installed system does not go to sleep on mains power.

## Windows 11 look and features

This part is about KDE Plasma. It is arranged like Windows 11. It is a resemblance, not a copy: no Microsoft artwork, icons, fonts, sounds or logos are used, so you can share the image.

### Look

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

Only dark mode was looked at on Plasma in the emulator. Light mode builds from the same file.

## Icons and theme

The page **Icons and theme** in the builder writes these settings to `profile.json`. The theme goes into `modules/theme.nix` and, on GNOME, `modules/gnome.nix`.

| Setting | Default | Values |
|---|---|---|
| `icons.set` | `"daw-os-glass"` | `daw-os-glass`, `daw-os` (dark), `fluent`, `import` (your `.zip`) |
| `theme.colors` | `[]` | empty for the desktop's own colours, or the 16 colours of a base16 scheme, such as `"1e1e2e"` |
| `theme.font`, `theme.mono` | `"Inter"`, `"Cascadia Code"` | a name from `lib/looks.json` |
| `theme.fontSize`, `theme.monoSize` | `10` | points |
| `theme.cursor`, `theme.cursorSize` | `"breeze_cursors"`, `24` | a name from `lib/looks.json`, pixels |
| `theme.terminalOpacity` | `100` | percent |
| `theme.panelPosition`, `theme.panelSize` | `"bottom"`, `"normal"` | `bottom` or `top`; `small`, `normal` or `large` |
| `theme.panelFloating`, `theme.panelCentred` | `false`, `true` | `true` or `false` |
| `theme.panelOpacity` | `"adaptive"` | `adaptive`, `opaque`, `translucent` |
| `theme.glassEffect` | `"off"` | `off`, `subtle`, `standard`, `strong` |
| `theme.glassOptics` | `null` | `0` to `300`; `null` takes it from `glassEffect` (100, 160 or 240) |
| `theme.glassBlur` | `null` | `1` to `15`; `null` takes it from `glassEffect` (4, 3 or 2) |

Colours of your own go through [nixos-theme-sdk](https://github.com/SannyGrooves/nixos-theme-sdk), a copy of Stylix. It makes a KDE colour scheme called DawOsTheme and colours for the terminal and the text console. Without `theme.colors` the SDK is not used.

**Glass effect.** With `theme.glassEffect` on, the taskbar, the Start menu, menus, notifications and a see-through terminal bend and blur what is behind them, with light along the edge. It is [liquid-glass](https://github.com/SannyGrooves/liquid-glass), a copy of [Liquid Glass for GNOME Shell](https://github.com/ryohsuke1231/liquid-glass) with a version for KWin, KDE's window manager.

- It takes the place of KWin's own blur, so the two do not run together. It is compiled while the ISO is built, against the KWin of that ISO.
- `subtle` covers more and is the easiest to read; `strong` is the clearest.
- `theme.glassOptics` is how far the edge bends what is behind it, and `theme.glassBlur` how much it is blurred. The ISO gets both as `Refraction` and `BlurStrength` in `/etc/xdg/kwinrc`.
- `theme.panelOpacity` still applies: an `opaque` taskbar has no glass.
- Without a graphics driver (most virtual machines) or on a very old graphics chip, the effect does not start, and neither does KWin's blur. Panels then look as with `off`; menus stay a little see-through.
- On a running system: System Settings, Window Management, Desktop Effects, **Liquid Glass**, and the Plasma style **Liquid Glass** under Colors & Themes. Turn on **Blur** when you turn the glass off there.

**Importing icons.** The builder checks the `.zip`, keeps only `.svg` and `.png` pictures and `index.theme` files, and saves the result as `payload/icons/icons.zip`. It stays out of git, but goes into the ISO and into a saved settings file, so check its licence before you share those.

- A pack with an `index.theme` in each theme folder keeps its folders. If it has a dark theme and a light one, choose which one to use.
- A `.zip` with only pictures becomes one theme. The file name decides which icon is replaced: `folder.svg`, `user-trash.svg`, `firefox.png`. The names are those of the [freedesktop list](https://specifications.freedesktop.org/icon-naming-spec/latest/).
- Icons that are not in the `.zip` come from the DAW-OS glass set, then from Fluent and Breeze.

Both DAW-OS sets have a theme for light and for dark desktops, and both are always installed. On a running system change them in System Settings, under Colors & Themes, Icons.

## Features and keys

`Meta` is the Windows key. The table is for Plasma. On GNOME, `Meta` opens the overview with search, and `Meta+E`, `Ctrl+Shift+Esc`, `Meta+I`, `Meta+Shift+S`, `Meta+L`, `Meta+D` and `Meta+arrows` do the same as here.

| Windows 11 | Here | Keys | Checked |
|---|---|---|---|
| Start menu and search | Application menu with search | `Meta` | emulator |
| File Explorer | RustyFiles, or Dolphin: [your choice](#file-manager) | `Meta+E` | emulator |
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

Folders open in [RustyFiles](https://github.com/SannyGrooves/NixOS-rustyfiles), set to look like Windows Explorer. The desktop's own file manager is always installed as well: Files (Nautilus) on GNOME, Dolphin on Plasma, Thunar on XFCE. Choose another one in the builder, on the page "File manager", or with `"fileManager": "rustyfiles"`, `"dolphin"` or `"nautilus"` in `profile.json`. You can choose Dolphin on GNOME too: it is then added to the image. Files is for GNOME only. Without `"rustyfiles"`, RustyFiles is not on the image.

The choice decides what `xdg-open` and other programs open folders with, what `Meta+E` starts, and which one is on the taskbar. If you took the file manager off the taskbar in the builder, it stays off. A `profile.json` from before this setting gets RustyFiles, on the taskbar in the place of Dolphin or Files. To have two file managers there, pin RustyFiles and the other one.

**Switch on a running system**, for your own account only. These steps are for Plasma; on GNOME and XFCE step 1 is enough, with `org.gnome.Nautilus.desktop` or `thunar.desktop`, and `Meta+E` follows it:

1. Folders: run `xdg-mime default org.kde.dolphin.desktop inode/directory`, or choose Dolphin in System Settings, Default Applications, File manager. For RustyFiles the name is `com.rustyfiles.linux.desktop`. "Show in folder" in other programs follows this choice.
2. `Meta+E`: in System Settings, Keyboard, Shortcuts, remove it from one program and give it to the other.
3. Taskbar: right-click the icon to unpin it, then pin the other one from the application menu.

To go back to what the system came with, remove the `inode/directory` lines from `~/.config/mimeapps.list`.

DAW-OS sets the Explorer look, the desktop's own icons, all colours of your [theme](#icons-and-theme) (on Plasma), and that nothing keeps running after the last window closes, in `/etc/xdg/rustyfiles/settings.toml`. RustyFiles only reads that file. What you change yourself is kept in `~/.config/rustyfiles/settings.toml` and wins.

What to know about RustyFiles:

- Its makers call the Linux version experimental, and it is written for Windows first.
- You can drag, copy and paste files between it and Dolphin (tried on Plasma). **Dragging a sample into a DAW was not tried.**
- NixOS has no package of it, so it is **compiled on the computer that builds the ISO**. That took 16 minutes on four processor cores with 8 GB of memory. Later builds reuse it until NixOS or RustyFiles changes.
- A new version comes with a new ISO, after changing the address of `rustyfiles` in `nixdaw/flake.nix` and running `nix flake update rustyfiles`.
- On Plasma, `Meta+Space` opens its quick search from any program, **while a RustyFiles window is open**. To have it always, turn on "Keep running in the background when the window is closed" in its settings, under Advanced; a tray icon then shows that it runs.
- On GNOME, copied files can only be pasted inside RustyFiles. It follows light, dark, the accent colour and the icons there, not all colours of the theme. `Meta+Space` does not open quick search on GNOME. The tray icon and progress on the dock were not tried there.
- Converting video and M4A uses the FFmpeg that DAW-OS already has.
- FTP has no encryption: files and passwords can be read by others in the network. Use `sftp://` where you can.
- Type `smb://server/share` in the address bar to open a network share. DAW-OS runs GVfs for this, and has the programs that make pictures of videos, PDF and office files (`modules/file-manager-extras.nix`).
- The taskbar pin is set at a user's first sign-in. On a system that is already installed, pin it yourself.
- The Start menu's **Favorites** still lists Dolphin. Right-click RustyFiles under All Applications to add it there.
- It was tested in an emulator, **not on real hardware**.

## TwinDesk

[TwinDesk](https://github.com/SannyGrooves/NixOS-TwinDesk) makes one desk of your computers and your phone: one mouse and keyboard, and a shared clipboard, files and screens. It is not on the image unless you choose it: tick **TwinDesk** in the builder, on the page **Desktop**, or set `"twinDesk": true` in `profile.json`.

- It is in the menu and does nothing until you open it. To start it when you sign in, turn that on in TwinDesk itself.
- Your other devices need TwinDesk too. They find each other on the same network.
- It opens the ports 47800 and 47802 (TCP), and 47801 and 5353 (UDP), on every network this computer is on.
- It reads your mouse and keyboard to take them to the other computer. Only its own helper program can do that, and only you can run that helper: `nixos` on the live image, and the user you chose on an installed system.
- The module for the "TwinDesk Camera" is loaded at every start, also when TwinDesk is closed.
- Folder sharing through Samba and TwinDesk's terminal need services that DAW-OS does not start.
- What it does to audio latency was not measured. Close it while you record if you hear dropouts.
- A new version comes with a new ISO, after changing the address of `twindesk` in `nixdaw/flake.nix` and running `nix flake update twindesk`.

## Smooth

[Smooth](https://github.com/SannyGrooves/smooth-linux-) is a second desktop next to your usual one: a floating bar, a pill for music, timers and notifications, Start, and quick settings with the audio buffer of PipeWire. It is not on the image unless you choose it: tick **Smooth** in the builder, on the page **Desktop**, or set `"smooth": true` in `profile.json`.

- Choose **Smooth** on the sign-in screen (on GNOME behind the cogwheel). GNOME, KDE Plasma or XFCE stays the first choice. The live image signs in by itself, so sign out there first.
- It has its own window manager, labwc, because the bar cannot appear inside GNOME. Your icons, wallpaper, colours and pinned programs are used there too. The theme, dock and shortcuts of your usual desktop are not.
- It has no settings window yet. Its settings are in `~/.config/smooth/config.toml`.
- With `jack2` its volume and audio buffer do nothing. With NVIDIA's oldest driver (470) it probably does not start. The builder warns about both.
- The first build compiles it, which takes a few minutes. It adds about 16 MB.
- It was tried in an emulator with GNOME as the usual desktop, **not on real hardware**, not with a sound card, and not with a DAW.
- A new version comes with a new ISO, after changing the address of `smooth` in `nixdaw/flake.nix` and running `nix flake update smooth`.

## Change it

- **File manager, pinned apps, language, keyboard, time zone:** pages in the builder, or `fileManager`, `taskbar` and `locale` in `profile.json`.
- **Shortcuts:** on GNOME they are in `daw.dconf` in `modules/gnome.nix`, on XFCE in `shortcuts` in `modules/xfce.nix`. Plasma ignores a system-wide shortcut file in `/etc/xdg`. Add keys to the application's `.desktop` entry, as `taskManagerKey` in `modules/desktop.nix` does, or set them per user in System Settings.
- **Wallpaper, logo and Start button:** use the ISO DAW Builder (`scripts/studio.sh`) or put the files in `branding/` ([guide 04](04-iso-builder.md#branding)). Use pictures you have the right to share.

These are system defaults. A user who changes a setting keeps their own choice, and an installed user's existing panel layout does not change when you rebuild. To see a new layout, use a fresh account or reset it with `plasma-apply-lookandfeel -a org.nixdaw.win11 --resetLayout`.
