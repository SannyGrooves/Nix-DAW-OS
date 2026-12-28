# Changes

## 1.0

Not released yet. The first version that is meant for other people.

### New

- ISO DAW Builder: every setting on a page, package search, your own programs, a preview, an export that starts the finished ISO before you get it, updates you can undo, and a history. It installs on Windows 11 with a double click.
- `daw-os-install` puts the system on a disk. An update that cannot start is replaced by the version before it (UEFI only).
- Maximum performance is on by default: full processor speed, light sleep only, no USB suspend, sound interrupts first.
- A choice between PipeWire and the JACK server `jack2`; more audio tools and plug-ins; FFmpeg with the usual codecs.
- Firmware, processor microcode, Bluetooth, 32-bit graphics, firmware updates and automatic clean-up on an installed system.
- Time zone, language, keyboard and pinned programs are settings.
- `scripts/release.sh` makes a signed release with a list of all software and licences.
- Windows plug-ins in bulk: add many `.exe` and `.msi` installers to the ISO at once, and install them one after another on DAW-OS (builder 1.1.0).
- Icons and theme editor: DAW-OS glass icons (standard) or dark icons, your own icons from a `.zip`, 28 colour schemes, all 16 colours, fonts, mouse pointer, terminal and taskbar, with a preview (builder 1.3.0).
- Glass effect: the taskbar, menus and popups can look like glass, in three strengths, with sliders for optics and blur. Off unless you choose it (builder 1.4.0).
- Folders open in RustyFiles, with the look of Windows Explorer. Choose the desktop's own file manager instead in the builder; it is always installed, so you can also switch later. RustyFiles plays sound and video in its preview, converts sound and video, opens Windows, FTP and SFTP servers, and searches all drives with an index. On KDE Plasma it also wears the colours of your theme.
- The builder has a page "File manager", where you search for the file manager to use: RustyFiles, the standard choice, or Dolphin. Dolphin can now be chosen on GNOME as well (builder 1.6.5).
- GNOME is a second desktop and the standard choice for new ISOs. KDE Plasma stays available. A `profile.json` without the new `desktop` setting keeps Plasma (builder 1.6.0).
- MacOSStyle theme, in two variants: MacOS WhiteSur and MacOS Tahoe. Both have the MacTahoe icons and mouse pointer, a dock and blur. They need GNOME, so choosing one sets the desktop to GNOME (builder 1.6.0). The newest corrections of both themes are in, such as even window shadows in Tahoe (builder 1.6.1).
- GitHub starts GNOME and both macOS variants in a virtual machine every week.
- The builder shows its version, and says at the top of the page when GitHub has a newer one. An older builder makes ISOs without what came later: 1.5.1 has no MacOSStyle theme, for example. The record next to each ISO names the builder that made it (builder 1.6.3).
- Wallpapers, logos and both icon packs are in the repository.
- Windows programs that install by themselves: choose installers in the builder, and DAW-OS runs them without questions at the first sign-in. It recognises six kinds of installer, takes your own switches for others, and can fetch Windows parts such as Visual C++ (builder 1.2.0).
- One command for the builder on Linux and in WSL: `iso-daw-builder --check` says what is wrong with the computer and how to repair it, `--update` gets the newest version from GitHub, `--remove` takes it away. In WSL, `--open` opens your Windows browser (builder 1.5.0).
- One command installs or updates the builder on Linux and in WSL, without a clone: `nixdaw/installer/linux/get.sh` (builder 1.5.1).
- One installation guide for Windows 11, Ubuntu in WSL, and Linux.
- The builder is in the repository as one small zip, ready to install: `iso-daw-builder/iso-daw-builder.zip`.
- A maintenance menu for the builder: install or repair, update from GitHub, and delete temporary files and installers from earlier ISOs that you no longer use. It also works when the builder does not start. On Windows it is in the Start menu and in the download, on Linux it is `iso-daw-builder --menu` (builder 1.6.4).
- TwinDesk can go into the ISO: one mouse and keyboard, clipboard, files and screens for all your computers and your phone. Tick it in the builder, on the page "Desktop". It is off unless you choose it (builder 1.7.0).
- Quick settings (builder 1.8.0): the Zen kernel; how long the start menu waits; a start-up picture or text; a memory test or not; the name of an edition; dates, paper and money of another country; the smallest and largest audio buffer; Flatpak with Flathub, and AppImage files.
- After an export the builder shows what takes the most space on the ISO. You can leave out manuals, repair tools and support for disks you do not use, which saves about 85 MB. A new size, "a little larger, much quicker to build" (builder 1.8.0).
- A field for your own NixOS settings, on the page "Expert": every option of NixOS, on the live and the installed system. The builder shows what NixOS says about a mistake. Settings of someone else stay off until you have read and allowed them (builder 1.9.0).
- More entries in the start menu of the ISO: the same system with another kernel, with safe graphics, or completely in memory. The full start test starts each of them (builder 1.10.0).
- More choices for Windows programs and the desktop (builder 1.12.0): larger Windows programs on sharp screens, a newer Wine, Bottles, Lutris or Heroic; leaving out programs of the desktop, night light, window buttons and screen size; what opens a file; Firefox with your start page and language; printers; openings in the firewall; more languages and fonts, special keys, and typing Chinese, Japanese and Korean.
- XFCE is a third desktop: small and quick, for older computers. It has the same taskbar, Start menu, keys, icons and colours as far as it can, with Thunar as its file manager (builder 1.12.1).
- A licence: GPL 3 or later. The kernel module stays GPL-2.0-only.
- The builder page in Dutch (builder 1.18.0). It follows the language of your browser; the choice is at the top of the page. Logs and the descriptions of packages stay English.
- Wine for Ableton Live 11 and 12, and Wine for Cubase 14 to 16, as choices on the page "Windows programs" (builder 1.18.0). They are compiled during the first build. The music programs themselves were not tried with them.
- A list of what is not possible or not compatible, with what would fix it: `todo/incompatible-need-fix.md`.
- A stick that keeps your files between starts, your own files on the stick, and an ISO without parts for virtual machines (builder 1.17.0).
- DAW-OS without an installation (builder 1.17.0): a ready-made disk for a USB stick or SSD, Hyper-V or VirtualBox. The first start asks for a password. The disk for VirtualBox starts since builder 1.18.1.
- Beside each exported ISO is a list of all software in it, in the standard format CycloneDX (builder 1.17.0).
- Recipes on the page Expert (builder 1.16.0): 35 ready-made pieces for your own NixOS settings, with a search field and what can go wrong with each.
- Installing next to Windows, in the free space of the disk (builder 1.15.0). What was on the disk stays and is compared afterwards, and Windows is in the start menu. Tried in an emulator only.
- More choices for installing (builder 1.14.0), on the page "Installing" and in the installer itself: an encrypted disk, ext4, extra memory on the disk, earlier versions of your files, the start menu Limine with your picture, Secure Boot with keys of its own, signing in without a password, weekly updates that never restart the computer, and answers from a file for several computers.
- Mesa (builder 1.13.0) is named on the page and in the guide: it was always on the ISO, with the drivers for AMD, Intel and NVIDIA. New choices are OpenCL through Mesa and tools for graphics.
- Graphics and devices (builder 1.13.0), on a page of their own: NVIDIA's driver for the whole ISO or for one start entry, always with a way around it; video by the graphics card; Stream Deck and drawing tablets; drivers for some Realtek network cards; drivers that must not load; Bluetooth off. For power: longer battery life on laptops, one thread for each core, Wi-Fi without power saving, compressed memory, smoother hard disks. The page "Maintain" sets how hard this computer may build, and a cache of your own.
- Settings for your own sound card, against crackles, clicks and drifting; six ready-made choices of music software with their size (Recording, Electronic, Guitar, Live coding, DJ, Playing together); a microphone without noise, a virtual cable, an equaliser and sound to other computers; and a system check for sound (builder 1.11.0).
- Reset to default settings and save (builder 1.19.0): one button, under Maintain and under a build that failed. The settings you had go into the history.
- Settings that do not go together (builder 1.20.0): before a build, the builder looks for choices that stop it halfway or do nothing, and asks NixOS about every package you chose. Each one has advice and a button that switches it off, removes it or repairs it. Then you go on with the build. The page Overview shows most of them at once.
- Smooth can go into the ISO (builder 1.21.0): a second desktop to choose on the sign-in screen, with a floating bar, Start and quick settings. Tick it in the builder, on the page "Desktop". It is off unless you choose it.
- An ISO with clashing settings can no longer be made (builder 1.22.0). All 145 settings were compared with each other. When two cannot work together, the builder switches off only the one that cannot work, says why and has an Undo button, or asks what to keep. [The table](nixdaw/docs/incompatability-settings-table.md) has every clash with its evidence. Four combinations that stopped a build or did nothing now work: an empty taskbar on GNOME, Niri next to Plasma, SSH with a key on the ISO, and Windows installers that run by themselves on XFCE.
- Upload VST folder (builder 1.23.0), on the page "Audio": a whole folder of plug-ins that need no installer, with its presets and other files. The builder looks inside each `.vst3`, `.dll`, `.so`, `.clap` and `.lv2` to see what it is for. Linux plug-ins are in the plug-in folders of the system, Windows plug-ins come through yabridge after the first sign-in, and what cannot work (macOS, 32-bit) is left out and named.
- Profiles: save your settings under a name and make several editions side by side (builder 1.9.0).

### Changed

- The live image no longer runs an SSH server.
- Wrong values in `profile.json` are refused before a build.

### Repaired

- `source.tar.gz` in a release was empty. It now holds the source, and `scripts/release.sh` checks that (builder 1.8.0).
- The start test before an export reported a crash with TwinDesk in the ISO, because the test closed TwinDesk the wrong way (builder 1.7.1).
- The builder could not be installed again after an installation that stopped halfway ("exists and is something else"). The installer now gives that folder another name and uses the settings from it, and an update copies everything first, before it touches the old version (builder 1.5.1).
- The Windows installer refused to update the builder when less than 30 GB was free. Only a first installation needs that much (builder 1.5.0).
- The preview of a build said that it compiles the Linux kernel for hours, also when the ready-made kernel is used (builder 1.5.0).
- On a slow computer or emulator the desktop could stay black, because Plasma stopped its taskbar when that took longer than 40 seconds to start. It now gets 5 minutes.
- The terminal in the taskbar had no icon and did not start in builder 1.3.0. Window titles and toolbars now follow the chosen font (builder 1.3.1).
- Programs that install by themselves could stop halfway, because Wine showed a "Successfully registered" box for the ASIO driver and waited for a click. DXVK now always comes in a fixed, checked version (builder 1.3.2).
- An export into a folder that already had an ISO with the same name built everything first, and refused only then. The earlier ISO stayed there and looked like the new one, without the theme you had just chosen. The builder now asks as soon as you press Export (builder 1.6.3).
- An older download of the builder replaced a newer one without a word. The installer now asks first, and with `--yes` it stops unless you add `--older` (builder 1.6.3).
- Updating the builder with many plug-ins stopped with "No space left on device", because it copied them to `/tmp` first. It now moves them within the same disk, and an update that fails puts the old builder back (builder 1.6.3).
- The builder keeps a copy of your settings outside its folder, one for each of the last ten days that you saved. When the folder is emptied, the installer offers the newest copy. The installer and the removal also stop when the builder is running (builder 1.6.6). A removal keeps these copies too, unless you choose to delete your settings (builder 1.6.7).
- Settings survive more: an installation or removal that is cut off loses nothing, a missing settings file comes back from the history, and a new installation offers the settings that an earlier removal kept (builder 1.6.3).
- Building an ISO could stop on a busy computer, because a test of the Latency Checker's icon expected the program to start within 0.4 seconds. It now waits for the program (builder 1.6.1).
- With settings from an older builder, the ISO had RustyFiles but still showed Dolphin or GNOME's Files on the taskbar, so RustyFiles seemed to be missing. RustyFiles now takes that place, in the builder and in the ISO (builder 1.6.2).
- The start test no longer stops the export of an ISO with a MacOSStyle theme: it looked for the files of the theme in the wrong place. It also no longer expects a setting that the realtime kernel does not have (builder 1.13.1).
- Windows music programs can have sound through ASIO with the JACK server `jack2`. Their driver looked for PipeWire, which is off then (builder 1.13.1).
- DAW mode recognises Bitwig Studio, Studio One, Waveform, Renoise, Zrythm, Qtractor and the music programs of the bundles, such as LMMS and Guitarix (builder 1.13.1).
- The Latency Checker suggests a buffer up to the largest one that you chose, instead of always up to 2048 (builder 1.13.1).

### Known limits

- Secure Boot must be off.
- Not tried on a real computer, with an audio interface, or with a commercial DAW. Round-trip latency was not measured.
- On a computer that starts through BIOS, a failed update does not go back by itself; choose the older version in the start menu.
