# Desktop

## Done

- KDE Plasma 6 with a centred Start button and taskbar, your logo on the Start button, and your wallpaper.
- Dark or light mode and an accent colour.
- Fluent icons, Inter and Cascadia Code fonts.
- `Meta+E`, `Meta+I`, `Meta+Shift+S` and `Ctrl+Shift+Esc` open the Windows 11 equivalents (checked in the emulator).
- RustyFiles or Dolphin opens folders, chosen in the builder. Dolphin is always installed.
- No Microsoft artwork, icons, logos or fonts.

## How it is built

| Part | File |
| --- | --- |
| Plasma, fonts, colours, shortcuts | `nixdaw/modules/desktop.nix` |
| File manager, its key and its defaults | `nixdaw/modules/file-manager.nix` |
| Panel layout and global theme | `nixdaw/pkgs/win11-look/default.nix` |
| Wallpaper and logo | `nixdaw/pkgs/branding/default.nix` |

These are system defaults, so a user's own settings win. Details and the key table: [guide 06](../nixdaw/docs/06-desktop.md).

## To do

- [ ] Try rustyfiles on a real PC. So far it has only run in an emulator.
- [ ] Dragging files does not work in rustyfiles on Linux. It is left as upstream ships it.
- [ ] Network shares inside rustyfiles need GVfs, which DAW-OS does not run.
- [ ] Some emulator boots gave a black screen, or a desktop where KDE programs kept crashing. The cause is not found, and it is not known whether the file manager change plays a part.
- [ ] KWin, the window manager, crashed once while rustyfiles opened a folder. It did not happen again in later tries.
- [ ] Look at light mode. Only dark mode was seen.
- [ ] Try the keys that are Plasma defaults: lock, show desktop, clipboard history, snapping, task view.
- [ ] Check the layout at 100%, 150% and 200% scale and with two screens.
- [ ] From the [design](../docs/05-desktop.md): theme generator, launcher, quick settings and snap flyout.
- [ ] Glass effects like Mica: not included.
- [ ] Check that opening the Start menu causes no dropout at 128 frames.
- [ ] Later stage in the design: an own shell with Impossible UI.
