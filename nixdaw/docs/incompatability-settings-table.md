# Settings that do not go together

This is the research behind the builder's check of the settings. The builder uses the same IDs, so a message such as `GPU-04` can be looked up here. How the check works for the person at the screen is in [guide 04](04-iso-builder.md#settings-that-do-not-go-together).

**A combination that is not in the table was checked, and is compatible.** What could not be verified is marked *Not verified*.

- [What was checked](#what-was-checked)
- [The table](#the-table)
- [Checked, and not a clash](#checked-and-not-a-clash)
- [Settings that wait for another setting](#settings-that-wait-for-another-setting)
- [Mistakes that were repaired](#mistakes-that-were-repaired)
- [Not verified](#not-verified)
- [Every setting](#every-setting)

## What was checked

| What | How many |
|---|---|
| Settings in `profile.json` | 146 |
| Ready-made pieces of your own NixOS settings | 35 |
| Choices on the page Build | 4 |
| Separate things to choose, because a list has one switch for each entry | 292 |
| Pairs of those | 42,486 |
| Pairs of values | 232,252 |
| Whole systems evaluated by NixOS to hold every pair of values | 130 |
| Rows in the table | 87: 32 block the build, 20 do not work, 26 work with limits, 9 not verified |

**How the pairs were compared.** One system holds one value of every setting, so it tests 42,486 pairs at the same time. 130 such systems were chosen so that each pair of values is in at least one of them, and NixOS evaluated each one as an ISO, as an installed system or as a disk image. A system that failed gave the clash. 23 pairs of values clash and cannot be in one system; those were evaluated one by one, and are in the table.

**Added later: `pluginFolders`** (the VST folders of builder 1.23.0). The numbers of things, pairs and systems above are from before it. It reaches three places: `environment.systemPackages`, `/etc/nixdaw/plugins` and the first start, which it shares with `plugins`. The settings that touch the same places were compared with it, and 27 systems with Linux plug-ins, Windows plug-ins and both were evaluated: as an ISO, installed and as a disk image, on each desktop, with Windows programs on and off, and with and without the bridge. All of them evaluate. What it adds is in WIN-01, WIN-02 and FIL-03.

**Settings with endless values** have a few values that stand for the rest: the default, the lowest, the highest and a strange one. A text, a colour or a number of pixels is checked by itself in `tools/studio/rules.py`.

**Evaluating shows that NixOS accepts a system, not that it works.** So for each setting its module was read for what it switches off by itself, and the settings of the same part were compared in the sources of the programs. Where evaluating is not enough, the part was built: the drivers with each kernel, and the keyboards.

**Groups of three or more.** The systems above also hold 373,512 of the 415,132 groups of three values within one part (graphics, sound, kernel, desktop, start and disk). The clashes that need three settings are in the table: DSK-09 (desktop, programs, default program), SND-01 (three buffers), GPU-05 (entry, driver, DXVK), ONE-04 (kernel, Wine, memory).

## The table

- **Blocks the build**: NixOS or the build stops. The builder switches one side off, or asks.
- **Doesn't work**: the ISO is made, but this part does nothing or something else than was chosen. The builder switches it off, or asks.
- **Works with limits** and **Not verified**: the builder only gives advice.

"What was chosen last" is the setting that was just changed on the page. When a saved profile is loaded there is no last choice, and then the setting that fits the hardware stays, or the builder asks.

### Graphics

| ID | Settings and values | Result | Why | Keep on, and switch off | Evidence |
|---|---|---|---|---|---|
| GPU-01 | `hardware.graphics` or an entry of `boot.entries` with `nvidia`, `nvidia-580` or `nvidia-470` × `unfree` off | Blocks the build | The driver is proprietary, and NixOS refuses it while such programs are not allowed. | The builder asks: allow proprietary programs, or use the standard driver. Allowing them means accepting a licence, so it never happens by itself. | `lib/profile.nix` refuses it; evaluated: "NVIDIA's driver is proprietary" |
| GPU-02 | `nvidia-470` × `desktop` = gnome or plasma | Not verified | Version 470 has no GBM, and GNOME 51 and Plasma 6.8 draw through GBM only. | Keep the driver, which fits the card. Advice: XFCE, which uses X11, or the standard driver. | nixpkgs `nixos/modules/hardware/video/nvidia.nix` ("GBM support was added in 495"); mutter 51.1 and kwin 6.8.4 have no other backend for a screen. Not tried on such a card |
| GPU-03 | `nvidia-470` × `smooth` on, and the recipes `hyprland`, `niri`, `sway`, `labwc` | Not verified | These need GBM too. | Keep the driver and the usual desktop. Advice: leave Smooth out. | As GPU-02. The recipes are your own text, so only Smooth gives a message |
| GPU-04 | `hardware.graphics` = nvidia-470 × `windows.parts` with dxvk | Doesn't work | DXVK 2.7.1 needs version 575.51.02 or newer. | Keep the driver, which fits the card. Switch off DXVK: Wine's own Direct3D still draws. | <https://dxvk.dev/requirements/>; `modules/windows.nix` installs `dxvk2071` |
| GPU-05 | An entry of `boot.entries` with nvidia-470 × `windows.parts` with dxvk | Works with limits | Only that entry has the old driver; with the others DXVK works. | Keep both. Advice only. | As GPU-04 |
| GPU-06 | NVIDIA's driver × `kernelSettings.blockModules` with nvidia, nvidia_drm, nvidia_modeset | Not verified | A blocked part is not loaded at the start, but the driver can still load it by itself. | Keep the driver. Advice: do not block that part. | systemd `src/shared/module-util.c` skips modules on kmod's list; not tried on a card |
| GPU-07 | NVIDIA's driver × `kernel` = realtime | Works with limits | NVIDIA does not support a realtime kernel. NixOS builds it by switching off NVIDIA's own check. | Keep both. Advice: another kernel, or the standard driver. | nixpkgs `pkgs/os-specific/linux/nvidia-x11/kernel-modules.nix` line 38 (`IGNORE_PREEMPT_RT_PRESENCE=1`) |
| GPU-08 | One entry of `boot.entries` with an NVIDIA driver × `nomodeset` in the same entry | Not verified | `nomodeset` asks for a start without a graphics driver, and the entry asks for one. | Keep the driver. Advice: take `nomodeset` out of that entry. | `hosts/iso.nix` passes both on; not tried on a card |

### Kernel and drivers

| ID | Settings and values | Result | Why | Keep on, and switch off | Evidence |
|---|---|---|---|---|---|
| KRN-01 | `kernel` = latest, zen or realtime × `storage.filesystems` with zfs | Doesn't work | ZFS is made outside the kernel and is often behind, so DAW-OS leaves it out with these kernels. | Keep the kernel. Switch off ZFS. When ZFS was chosen last, the builder asks. | `modules/kernel.nix`: `supportedFilesystems.zfs = mkForce false` |
| KRN-02 | An entry of `boot.entries` with another kernel × `storage.filesystems` with zfs | Works with limits | ZFS disks open with the main kernel, and not with that entry. | Keep both. Advice only. | As KRN-01 |
| KRN-03 | `hardware.extraDrivers` × the same driver in `kernelSettings.blockModules` | Doesn't work | A blocked driver does not start for its device. | Keep the driver, which fits the computer, and stop blocking it. When the block was chosen last, the driver goes off. | `modules/devices.nix`; the names of the modules come from the built packages: r8125, 8189es, 8189fs, 88x2bu |
| KRN-04 | `hardware.bluetooth` on × bluetooth or btusb in `kernelSettings.blockModules` | Doesn't work | Bluetooth cannot reach the hardware without its drivers. | Keep what was chosen last. Without that, the builder asks. | `modules/devices.nix` blocks the same two when Bluetooth is off |
| KRN-05 | `hardware.extraDrivers` × a kernel that NixOS cannot build the driver for | Blocks the build | A driver outside the kernel has to fit each kernel. | The builder asks NixOS for each chosen driver and kernel, and lets the person choose. | `lib/compat.nix`. Today no driver has this: all 4 were built for kernel 6.18, 7.3, Zen and 6.12 |

### Sound

| ID | Settings and values | Result | Why | Keep on, and switch off | Evidence |
|---|---|---|---|---|---|
| SND-01 | `audio.quantum` below `audio.minQuantum` or above `audio.maxQuantum` | Blocks the build | The buffer has to be within its own limits. | Keep what was chosen last: the buffer moves into the limits, or the limits move. | `lib/profile.nix` refuses it |
| SND-02 | `audio.rate` not in `audio.allowedRates` | Blocks the build | The sound server may then not use the chosen rate. | Keep the rate and allow it. When it was just taken from the list, another allowed rate is used. | `lib/profile.nix` refuses it |
| SND-03 | `soundCard.name` filled × `soundCard.match` empty | Blocks the build | Every sound card would get the same name. | The builder asks which card. When the card was just cleared, the name goes too. | `lib/profile.nix` refuses it |
| SND-04 | `audio.server` = jack2 × any of `audio.modules` | Doesn't work | These are parts of PipeWire, which does not run next to jack2. | Keep what was chosen last: jack2 without the parts, or the parts with PipeWire. | `modules/audio-extras.nix`: `has = name: pipewire && …` |
| SND-05 | `audio.server` = jack2 × `audio.jackByDefault` on | Doesn't work | `pw-jack` belongs to PipeWire. With jack2, programs find JACK without it. | Keep what was chosen last. | `modules/audio.nix`: `optional (!jack2 && jackByDefault)` |
| SND-06 | `audio.server` = jack2 × `soundCard.*` other than `implicitFeedback` | Doesn't work | These are rules for PipeWire. jack2 has its own buffer, rate and card. | Keep what was chosen last. | `modules/audio-extras.nix`: `mkIf (pipewire && rules != [ ])` |
| SND-07 | `audio.server` = jack2 × `twinDesk` on | Works with limits | TwinDesk takes the picture of this screen from PipeWire. The mouse, keyboard and clipboard do not need it. | Keep both. Advice: PipeWire. | TwinDesk's README, "GStreamer's PipeWire plugin"; the sharing itself was not tried with jack2 |
| SND-08 | `audio.server` = pipewire × a buffer that is not a power of two | Works with limits | PipeWire rounds it down, so 100 becomes 64. | Keep both. Advice: a power of two. | PipeWire `pipewire.conf(5)`, `clock.power-of-two-quantum = true` |
| SND-09 | `audio.server` = jack2 × a buffer that is not a power of two | Not verified | JACK's own header asks for a power of two, but the check in its ALSA driver is switched off. | Keep both. Advice: a power of two. | jack2 `common/jack/jack.h`, and `linux/alsa/alsa_driver.c` line 585 within `#if 0`; not tried on a card |
| SND-10 | `audio.server` = jack2 × `smooth` on | Works with limits | Smooth's volume, outputs and buffer talk to PipeWire. The rest works. | Keep both. Advice: PipeWire. | Smooth's README |

### Power

| ID | Settings and values | Result | Why | Keep on, and switch off | Evidence |
|---|---|---|---|---|---|
| TUN-01 | `tuning.laptop` on × `tuning.power` = maximum | Blocks the build | One saves power, and the other uses all of it. | Keep what was chosen last. | `lib/profile.nix` refuses it |
| TUN-02 | `tuning.laptop` on × `tuning.idlePolling` on | Blocks the build | One saves power, and the other never lets the processor rest. | Keep what was chosen last. | `lib/profile.nix` refuses it |

### Desktop and look

| ID | Settings and values | Result | Why | Keep on, and switch off | Evidence |
|---|---|---|---|---|---|
| DSK-01 | `theme.macStyle` = whitesur or tahoe × `desktop` = plasma or xfce | Blocks the build | The theme is made of GNOME extensions. | Keep the desktop and switch off the theme. When the theme was chosen last, the builder asks. | `lib/profile.nix` and an assertion in `modules/mac-style.nix` |
| DSK-02 | `theme.macStyle` on × `icons.set` other than daw-os-glass | Doesn't work | The theme brings its own icons, and those win. | Keep the theme. When the icons were chosen last, the builder asks. | `modules/mac-style.nix` sets `daw.iconTheme`; `modules/theme.nix` only has a `mkDefault` |
| DSK-03 | `theme.macStyle` on × `theme.cursor` other than breeze_cursors | Doesn't work | The theme brings its own mouse pointer. | As DSK-02 | `modules/mac-style.nix` sets `daw.cursorTheme` |
| DSK-04 | `theme.macStyle` on × `theme.colors` filled | Doesn't work | The desktop, its windows and the terminal keep the colours of the theme. | As DSK-02 | `modules/gnome.nix`: `custom = t.colors != [ ] && !mac` |
| DSK-05 | `theme.macStyle` on × `theme.panelPosition` = top | Doesn't work | The dock of the theme is at the bottom. | As DSK-02 | `modules/gnome.nix`: `panelPosition == "top" && !mac` |
| DSK-06 | `theme.glassEffect` on × `desktop` = gnome or xfce | Doesn't work | The effect is a part of KWin, the window manager of Plasma. | Keep the desktop. When the effect was chosen last, the builder asks. | `modules/theme.nix`: `glass = plasma && …` |
| DSK-07 | `desktopSettings.screenScale` = 100 or 200 × `desktop` = plasma | Doesn't work | Plasma has no such setting for the whole system: it chooses the size for each screen. | Keep the desktop and set the size to automatic. | `modules/choices.nix` and `modules/xfce.nix` set it for GNOME and XFCE only |
| DSK-08 | `defaultApps.*` × the same program in `desktopRemove` | Blocks the build | The program has to open files, but is left out. | Keep what was chosen last. | `modules/choices.nix`, `environment.extraSetup` ends the build; tried in PR 30 |
| DSK-09 | `defaultApps.*` × `audio.daws`, `audio.plugins`, `packages` and `desktop` without that program | Blocks the build | The program has to open files, but is not on the ISO. | The desktop's own choice comes back. When the program was chosen last, the builder asks whether to add it. | As DSK-08 |
| DSK-10 | `defaultApps.*` with a name the builder does not know | Not verified | The builder cannot know which package brings that name. If none does, the build stops near its end. | Keep it. Advice: the desktop's own choice. | As DSK-08 |
| DSK-11 | `taskbar.pinned` × `audio.daws`, `packages` and `desktop` without that program | Doesn't work | Its place on the taskbar stays empty. | Take it off the taskbar. When it was pinned last, the builder asks whether to add the program. | `modules/file-manager.nix` passes the name on as it is |
| DSK-12 | `fileManager` = nautilus × plasma or xfce, or thunar × gnome or plasma | Doesn't work | That program belongs to another desktop. | Keep the desktop and use its own file manager. | `lib/profile.nix` and `modules/file-manager.nix` replace it. Until now that happened without a word |
| DSK-13 | `locale.inputMethod` × `smooth` on | Not verified | The input methods work on the usual desktop. Smooth's makers did not try them. | Keep both. Advice only. | Smooth's README |

### Keyboard

| ID | Settings and values | Result | Why | Keep on, and switch off | Evidence |
|---|---|---|---|---|---|
| KEY-01 | `locale.keyboard` with a keyboard that does not exist | Blocks the build | NixOS makes the keyboard during the build and stops. | The builder asks, because only the person knows the keyboard. | `lib/regions.json`, from xkeyboard-config 2.49 |
| KEY-02 | `locale.keyboard` × a variant that this keyboard does not have | Blocks the build | As KEY-01. | The builder asks. Its first choice is the keyboard without a variant. | As KEY-01 |
| KEY-03 | Two of caps:escape, caps:ctrl_modifier, caps:none and ctrl:swapcaps in `locale.keyboardOptions` | Doesn't work | A key can have one job, so one of the two does nothing. | Keep what was chosen last. | Each of the 6 pairs made with `xkbcli compile-keymap` in both orders, and compared with one option |
| KEY-04 | compose:ralt × lv3:ralt_switch in `locale.keyboardOptions` | Doesn't work | The right Alt key then types the third character of a key, and Compose is gone. | Keep what was chosen last. | As KEY-03 |
| KEY-05 | altwin:swap_alt_win × compose:ralt or lv3:ralt_switch | Works with limits | Alt and Windows are swapped on the left only, because the right Alt key has another job. | Keep both. Advice only. | As KEY-03 |
| KEY-06 | compose:ralt or altwin:swap_alt_win × a `locale.keyboard` that has AltGr | Works with limits | The right Alt key is AltGr there, so characters such as @ on a German keyboard cannot be typed. | Keep both. Advice: another Compose key. | Every keyboard and variant made with `xkbcli`; the ones with AltGr are in `lib/regions.json` |

### Language

| ID | Settings and values | Result | Why | Keep on, and switch off | Evidence |
|---|---|---|---|---|---|
| LNG-01 | `locale.language` that does not exist | Blocks the build | NixOS stops at a language it does not know. | The builder asks, and proposes the nearest one. | `lib/regions.json`, from glibc 2.44 |
| LNG-02 | `locale.formats` that does not exist | Blocks the build | As LNG-01. | The builder asks. | As LNG-01 |
| LNG-03 | `locale.more` with a language that does not exist | Blocks the build | As LNG-01. | The builder asks. | As LNG-01 |

### Windows programs

| ID | Settings and values | Result | Why | Keep on, and switch off | Evidence |
|---|---|---|---|---|---|
| WIN-01 | `windows.enable` off × `apps`, `plugins`, `windows.parts` or `windows.manager` filled, or Windows plug-ins in `pluginFolders` | Works with limits | The lists stay as they are, but nothing of them is on the ISO. Linux plug-ins in a VST folder are. | Keep both, so that nothing is lost. Advice: turn Windows programs on. | `modules/windows.nix`: `mkIf profile.windows.enable` |
| WIN-02 | `windows.vstBridge` off × `plugins`, or Windows plug-ins in `pluginFolders`, for Linux programs | Works with limits | The plug-ins then go in the folder for Windows programs, where Linux programs do not look. | Keep both. Advice: turn the bridge on. | `pkgs/plugin-installer/plugins.py`: `t if t != "linux" or has_yabridge() else "windows"` |

### Packages

| ID | Settings and values | Result | Why | Keep on, and switch off | Evidence |
|---|---|---|---|---|---|
| PKG-01 | `packages` with a name that starts with linuxPackages or linuxKernel.packages | Doesn't work | It is a driver for the kernel. As a program it is only a file that nobody reads. | Switch it off. Drivers are on the page Graphics and devices. | NixOS reads modules from `boot.extraModulePackages`, not from `environment.systemPackages` |
| PKG-02 | `packages`, `audio.daws`, `audio.plugins`, `windows.manager` with a name NixOS does not know | Blocks the build | There is no such package. | Switch that package off after NixOS said so. | `lib/compat.nix` asks NixOS during each check |
| PKG-03 | The same lists with a package that was renamed or removed | Blocks the build | NixOS stops at the old name. | As PKG-02 | As PKG-02 |
| PKG-04 | The same lists with a group of packages | Blocks the build | A group cannot be installed. | As PKG-02 | As PKG-02 |
| PKG-05 | The same lists with a package that is broken | Blocks the build | NixOS knows that it cannot be built. | As PKG-02 | As PKG-02 |
| PKG-06 | The same lists with a package that has known security problems | Blocks the build | NixOS refuses it. | As PKG-02 | As PKG-02 |
| PKG-07 | The same lists with a package for another kind of computer | Blocks the build | NixOS refuses it. | As PKG-02 | As PKG-02 |
| PKG-08 | The same lists with a proprietary package × `unfree` off | Blocks the build | NixOS refuses it while such programs are not allowed. | The builder asks: remove the package, or allow proprietary programs. | As PKG-02 |

### Files you add

| ID | Settings and values | Result | Why | Keep on, and switch off | Evidence |
|---|---|---|---|---|---|
| FIL-01 | `iso.files` with a driver as `.deb`, `.rpm` or `.run` × every kernel and graphics driver | Doesn't work | It is for another kernel, and for folders that NixOS does not have, such as /usr/lib/x86_64-linux-gnu. | Keep NVIDIA's driver and Mesa on. Switch off the file: it leaves the list and stays on the computer until Undo. | `xserver-xorg-video-nvidia-620_620.73.04-0ubuntu0.24.04.1_amd64.deb` holds `usr/lib/x86_64-linux-gnu/nvidia/xorg/nvidia_drv.so`; Ubuntu's kernel part is named for `7.3.0-28-generic`, DAW-OS has 6.18.70 or 7.3.10 |
| FIL-02 | `iso.files` with another `.deb` or `.rpm` | Works with limits | DAW-OS cannot install it, but the stick can carry it to another computer. | Keep it. Advice: search for the program under Linux programs. | `hosts/iso.nix` only copies the file to the folder Files; no `dpkg` or `rpm` is on the ISO |
| FIL-03 | `apps`, `plugins`, `pluginFolders` or `iso.files` with a file or folder that is missing | Blocks the build | The build looks for the file and stops. | The builder asks, because the file may only have to be added again. | `modules/windows.nix`, `hosts/iso.nix` |
| FIL-04 | `branding.logo`, `.wallpaper` or `.bootImage` with a picture that is missing | Blocks the build | As FIL-03. | The builder asks. | `modules/branding.nix` |
| FIL-05 | `icons.set` = import × no imported icons | Blocks the build | As FIL-03. | The builder asks. | `lib/outside-file.nix` |

### Your own NixOS settings

| ID | Settings and values | Result | Why | Keep on, and switch off | Evidence |
|---|---|---|---|---|---|
| OWN-01 | `customModule` on × no `payload/custom.nix` | Blocks the build | The file is missing. | The builder asks. | `lib/profile.nix` |
| OWN-02 | Recipes `steam`, `controllers`, `all-firmware` (or the same lines) × `unfree` off | Blocks the build | They need proprietary programs. | The builder asks: your own settings off, or proprietary programs allowed. | Evaluated in PR 30 and again here |
| OWN-03 | Recipe `controllers` (`hardware.xpadneo.enable`) × `hardware.bluetooth` off | Blocks the build | xpadneo turns Bluetooth on, and NixOS refuses the same setting on and off. | The builder asks: Bluetooth on, or your own settings off. | Found here: "The option hardware.bluetooth.enable has conflicting definition values" |
| OWN-04 | Lines about `users.users.studio` × the ISO | Blocks the build | That user is on an installed system only, and NixOS refuses a user without a kind. | The builder asks. The recipe `ssh` was like this, and now names the right user on both. | Evaluated: the old recipe stops the ISO, and the new one works on the ISO, installed and as a disk image |
| OWN-05 | Recipe `tpm-fido` (`boot.initrd.luks`) × export as a disk image | Blocks the build | A disk image is never encrypted, and then the lines have no disk. | The builder asks. | Evaluated: "boot.initrd.luks.devices.daw-os.device was accessed but has no value defined" |
| OWN-06 | Recipe `tpm-fido` × `install.encrypt` = no | Doesn't work | The ISO is made, but the system it installs has the same mistake as in OWN-05. | The builder asks: always encrypt, or your own settings off. | Evaluated on an installed system without encryption, as OWN-05 |
| OWN-07 | Recipe `tpm-fido` × `install.encrypt` = ask | Works with limits | It works when encryption is chosen during the installation. | Keep both. Advice: always encrypt. | As OWN-05; `pkgs/daw-os-install/install.py` line 247 writes the disk |
| OWN-08 | Recipe `prime` × no NVIDIA driver | Works with limits | The lines do nothing. The rest works. | Keep both. Advice: choose NVIDIA's driver. | nixpkgs `nvidia.nix`: its whole part depends on the driver |
| OWN-09 | A kernel in your own settings × `kernel` or `boot.entries` with another kernel | Works with limits | Your own line has `mkForce`, so the other choices do nothing. | Keep both. Advice only. | `modules/kernel.nix` |
| OWN-10 | Recipe `kernel-6-12` × `windows.enable` on | Works with limits | That kernel has no NTSYNC. Wine works without it, and uses more processor time. | Keep both. Advice only. | `CONFIG_NTSYNC` is in the built settings of kernel 6.18, 7.3 and Zen, and not in those of 6.12.123 |
| OWN-11 | Recipe `hugepages` × the realtime kernel | Works with limits | That kernel is made without large pages, so the line does nothing. | Keep both. Advice only. | `modules/kernel.nix`: `TRANSPARENT_HUGEPAGE = mkForce (option no)` |
| OWN-12 | Recipes `airplay` and `desktop-buffer` (`services.pipewire`) × `audio.server` = jack2 | Works with limits | PipeWire does not run, so the lines do nothing. | Keep both. Advice: PipeWire. | `modules/audio.nix`: `enable = !jack2` |
| OWN-13 | Recipe `system76` × `tuning.dawMode` on | Not verified | Both change the priority of programs and can undo each other's work. | Keep both. Advice: measure. | `pkgs/nixdaw-tuning` and the system76 scheduler both set nice values; not measured |

### Start, disk and installing

| ID | Settings and values | Result | Why | Keep on, and switch off | Evidence |
|---|---|---|---|---|---|
| INS-01 | `install.snapshots` on × `install.layout` = ext4 | Blocks the build | Only Btrfs can keep earlier versions of files. | Keep what was chosen last. | `lib/profile.nix` refuses it |
| INS-02 | `install.secureBoot` on × `install.bootLoader` = auto | Blocks the build | Only Limine gets keys of its own here. | Keep the start menu. When Secure Boot was chosen last, the builder asks. | `lib/profile.nix` refuses it |
| INS-03 | Export as a disk image × `install.encrypt` = yes, `.swap`, `.snapshots`, `.bootLoader` = limine, `.secureBoot` | Works with limits | A ready-made disk has one fixed layout. The choices stay for an installation from the ISO. | Keep both. Advice only. | `lib/image-install.nix` |
| INS-04 | `live.persistence` on × an entry with copytoram | Works with limits | The system is in memory, but the kept files are still on the stick. | Keep both. Advice: do not take the stick out. | `hosts/iso.nix` mounts `/home` from the stick; not tried on a computer |
| INS-05 | `boot.textMenu` on × `branding.bootImage` | Works with limits | Computers with UEFI get a menu without pictures. BIOS, the sign-in screen and Limine are not changed by it. | Keep both. Advice only. | nixpkgs `iso-image.nix`, `forceTextMode` |
| INS-06 | `install.autoUpdate` = weekly × the realtime kernel or the Wine for Ableton or Cubase | Works with limits | NixOS has no finished version of them, so a computer compiles them again for hours. | Keep both. Advice: update by hand. | `hosts/installed.nix`, `daw-os-update` |

### One choice that needs attention by itself

| ID | Settings and values | Result | Why | Keep on, and switch off | Evidence |
|---|---|---|---|---|---|
| ONE-01 | `kernel` or `boot.entries` with realtime | Works with limits | It is compiled for an hour or more, and has no Intel i915 graphics. | Keep it. Advice: Zen. | `modules/kernel.nix` |
| ONE-02 | `kernelSettings.blockModules` with a driver DAW-OS needs, such as usb_storage or snd | Not verified | Starting from the stick, sound or the keyboard can stop working. That depends on the computer. | Keep it. Advice: do not block it. | The list `NEEDED` in `tools/studio/compat.py` |
| ONE-03 | `windows.wine` = ableton or cubase | Works with limits | It is compiled for an hour or more. It was not tried with the program itself. | Keep it. Advice: the standard Wine. | `modules/windows.nix` |
| ONE-04 | A large compile × less than 8 GiB of memory in this computer | Works with limits | The build can stop without a reason. | Keep it. Advice: fewer processor cores. | `/proc/meminfo` of this computer |
| ONE-05 | `iso.compression` = none | Works with limits | The ISO gets about three times as large. | Keep it. Advice: pack it quickly. | `hosts/iso.nix` |
| ONE-06 | A package that NixOS has no finished version of | Works with limits | It is compiled on this computer, and that can take long or stop. | Keep it. Advice: remove it. | cache.nixos.org is asked during each check |

## Checked, and not a clash

These look suspicious, and go together.

| Settings | Why it works | Evidence |
|---|---|---|
| NVIDIA's driver × Mesa (`hardware.mesa`, and Mesa itself) | Each program is given the driver of its card. Mesa stays for Intel, AMD and the screen of a virtual machine. | Evaluated; `hardware.graphics` always has Mesa |
| NVIDIA's driver × the kernels latest and Zen | The kernel part is built for each kernel. | Built: 620 with the latest kernel; 580 with latest, Zen and 6.12; 470 with 6.18, 7.3, Zen and 6.12 |
| `hardware.extraDrivers` × every kernel | As above. | Built: all 4 with kernel 6.18, 7.3, Zen and 6.12 |
| NVIDIA's driver × the recipe `sway` | Sway gives a warning, and starts. | Its own source; not tried on a card |
| `tuning.tickless` and the recipe `scx` × every kernel | Each kernel has what they need. | `CONFIG_NO_HZ_FULL` and `CONFIG_SCHED_CLASS_EXT` in the built settings |
| `desktop` = xfce × the recipe `niri`, `sway`, `hyprland` | The sign-in screen of XFCE also lists Wayland desktops. | nixpkgs `lightdm.nix`; evaluated |
| `boot.splash` off × `boot.messages` | Both only change what is shown. | Evaluated |
| `locale.inputMethod` × every desktop | Each has its own input method, or gets one. | Evaluated |
| `tuning.power` × `extras`, `twinDesk`, `smooth` | They touch other parts. | Evaluated |

## Settings that wait for another setting

These do nothing until another setting is on. Nothing clashes and nothing is lost, and the page hides or explains them, so there is no message. Tried with 22 systems, with and without these settings: NixOS makes exactly the same system. Only the list of `tuning.extraDaws` is still written, and nothing reads it.

| Setting | Waits for |
|---|---|
| `theme.glassOptics`, `theme.glassBlur` | `theme.glassEffect` |
| `theme.panelCentred` on XFCE | `theme.panelFloating` off; a floating taskbar is only as wide as what is on it |
| `boot.splashTheme` | `boot.splash` |
| `windows.vstBridge`, `.asio`, `.scale`, `.wine`, `.installLive` | `windows.enable` |
| `audio.resampleQuality`, `.minQuantum`, `.maxQuantum`, `.allowedRates` | `audio.server` = pipewire |
| `audio.jackDevice`, `.jackPeriods`, `.jackDesktopSound` | `audio.server` = jack2 |
| `tuning.extraDaws` | `tuning.dawMode` |
| `desktopRemove` with a program of another desktop | that desktop |
| `iso.*`, `live.persistence`, `boot.timeout`, `.memtest`, `.textMenu` | the ISO; an installed system has its own start menu |
| `install.*` | an installation from the ISO |
| `memory.zram` | the ISO; an installed system always has it |

## Mistakes that were repaired

Comparing the settings showed four mistakes in DAW-OS itself. These combinations now work, and `scripts/check-systems.sh` tries them.

- An empty taskbar stopped the build with GNOME.
- The recipe `niri` stopped the build with Plasma, because both chose the first desktop.
- The recipe `ssh` stopped the build of every ISO, because it named a user that only an installed system has.
- Installers that run by themselves at the first start never ran on XFCE.

## Not verified

- **Real graphics cards.** Nothing was tried on an NVIDIA card: version 470 with GNOME, Plasma, Smooth and the small window managers, the realtime kernel, `nomodeset`, and blocked parts of the driver.
- **The realtime kernel** was evaluated, and not compiled for this research.
- **jack2 with a buffer that is not a power of two**, on a real sound card.
- **Input methods in Smooth**.
- **Starting without a driver** that was blocked by hand, on a real computer.
- **Every combination of all settings.** There are too many. Every pair is covered, and the groups of three as far as written above.
- **What people type themselves**: their own NixOS settings beyond the ready-made pieces, and packages from nixpkgs. NixOS checks those for each build.

## Every setting

Default is what a new project starts with. An option in the last column is what the setting changes in NixOS. "A list" has no fixed values.

| Setting | Values | Default | NixOS options |
|---|---|---|---|
| `theme.colors` | a list | empty | `stylix` (the theme SDK), `environment.etc` |
| `theme.font` | Inter, Atkinson Hyperlegible Next, Cantarell, DejaVu Sans, Figtree, Fira Sans, Lato, Noto Sans, Nunito, Open Sans, Roboto, Source Sans 3, Ubuntu Sans | Inter | `fonts.packages`, `fonts.fontconfig.defaultFonts` |
| `theme.fontSize` | 7 to 20 | 10 | `programs.dconf`, `environment.etc` |
| `theme.mono` | Cascadia Code, DejaVu Sans Mono, Fira Code, Hack, JetBrains Mono, Roboto Mono, Source Code Pro, Ubuntu Sans Mono | Cascadia Code | `fonts.packages`, `fonts.fontconfig.defaultFonts` |
| `theme.monoSize` | 7 to 24 | 10 | `programs.dconf`, `environment.etc` |
| `theme.cursor` | breeze_cursors, Breeze_Light, Bibata-Modern-Classic, Bibata-Modern-Ice, capitaine-cursors, capitaine-cursors-white, phinger-cursors-dark, phinger-cursors-light, Adwaita | breeze_cursors | `environment.sessionVariables`, `environment.systemPackages` |
| `theme.cursorSize` | 16 to 64 | 24 | `environment.sessionVariables` |
| `theme.terminalOpacity` | 40 to 100 | 100 | `programs.dconf`, `environment.etc` |
| `theme.panelPosition` | bottom, top | bottom | `programs.dconf`, `environment.etc` |
| `theme.panelSize` | small, normal, large | normal | `programs.dconf`, `environment.etc` |
| `theme.panelFloating` | off, on | off | `programs.dconf`, `environment.etc` |
| `theme.panelCentred` | off, on | on | `programs.dconf`, `environment.etc` |
| `theme.panelOpacity` | adaptive, opaque, translucent | adaptive | `programs.dconf`, `environment.etc` |
| `theme.glassEffect` | off, subtle, standard, strong | off | `programs.liquid-glass` |
| `theme.glassOptics` | 0 to 300 | empty | `programs.liquid-glass.refraction` |
| `theme.glassBlur` | 1 to 15 | empty | `programs.liquid-glass.blur` |
| `icons.set` | daw-os, daw-os-glass, fluent, import | daw-os-glass | `environment.systemPackages`, `daw.iconTheme` |
| `icons.theme` | text | empty | `environment.systemPackages`, `daw.iconTheme` |
| `icons.sha256` | text | empty | `environment.systemPackages`, `daw.iconTheme` |
| `schema` | 1 | 1 | none: the version of the file |
| `name` | text | daw-os | `networking.hostName`, `isoImage.edition` |
| `kernel` | default, latest, zen, realtime | default | `boot.kernelPackages`, `boot.kernelPatches`, `boot.supportedFilesystems.zfs` |
| `boot.timeout` | 1 to 60 | 10 | `boot.loader.timeout` |
| `boot.memtest` | off, on | on | `boot.loader.grub.memtest86.enable` |
| `boot.splash` | off, on | on | `boot.plymouth.enable`, `boot.kernelParams` |
| `boot.splashTheme` | bgrt, spinner | bgrt | `boot.plymouth.theme` |
| `boot.messages` | off, on | off | `boot.consoleLogLevel`, `boot.kernelParams` |
| `boot.entries` | a list | empty | `specialisation` |
| `boot.textMenu` | off, on | off | `isoImage.forceTextMode` |
| `theme.macStyle` | off, whitesur, tahoe | off | `environment.systemPackages`, `programs.dconf` |
| `theme.mode` | dark, light | dark | `programs.dconf`, `environment.etc` |
| `theme.accent` | text | #0078D4 | `programs.dconf`, `environment.etc` |
| `locale.timeZone` | text | Europe/Amsterdam | `time.timeZone` |
| `locale.language` | text | en_US | `i18n.defaultLocale` |
| `locale.formats` | text | empty | `i18n.extraLocaleSettings` |
| `locale.keyboard` | text | us | `services.xserver.xkb.layout`, `.variant`, `console.useXkbConfig` |
| `locale.more` | a list | empty | `i18n.extraLocales` |
| `locale.keyboardOptions` | caps:escape, caps:ctrl_modifier, caps:none, ctrl:swapcaps, compose:ralt, compose:rctrl, compose:menu, lv3:ralt_switch, altwin:swap_alt_win, numpad:mac | empty | `services.xserver.xkb.options` |
| `locale.inputMethod` | chinese, japanese, korean | empty | `i18n.inputMethod` |
| `desktopRemove` | baobab, decibels, gnome-calculator, gnome-calendar, gnome-characters, gnome-clocks, gnome-disk-utility, gnome-font-viewer, gnome-logs, gnome-text-editor, loupe, papers, seahorse, showtime, simple-scan, snapshot, yelp, elisa, gwenview, kate, khelpcenter, krdp, okular, plasma-browser-integration, qrca, mousepad, parole, ristretto | empty | `environment.gnome.excludePackages`, `.plasma6`, `.xfce` |
| `desktopSettings.nightLight` | off, on | off | `programs.dconf`, `environment.etc` (kwinrc), `systemd.user.services` |
| `desktopSettings.windowButtons` | standard, left, close | standard | `programs.dconf`, `environment.etc` (kwinrc, xfwm4) |
| `desktopSettings.screenScale` | 0, 100, 200 | 0 | `programs.dconf`, `environment.etc` (xsettings) |
| `defaultApps.audio` | text | empty | `xdg.mime.defaultApplications`, `environment.extraSetup` |
| `defaultApps.midi` | text | empty | `xdg.mime.defaultApplications`, `environment.extraSetup` |
| `defaultApps.video` | text | empty | `xdg.mime.defaultApplications`, `environment.extraSetup` |
| `defaultApps.web` | text | empty | `xdg.mime.defaultApplications`, `environment.extraSetup` |
| `fonts.extra` | cjk, world | empty | `fonts.packages` |
| `browser.homepage` | text | empty | `programs.firefox.policies` |
| `browser.languages` | cs, da, de, el, es-ES, fi, fr, hu, it, ja, ko, nb-NO, nl, pl, pt-BR, pt-PT, ro, ru, sv-SE, tr, uk, zh-CN, zh-TW | empty | `programs.firefox.languagePacks`, `.policies` |
| `browser.noTelemetry` | off, on | off | `programs.firefox.policies` |
| `network.openPorts` | a list | empty | `networking.firewall.allowedTCPPortRanges`, `allowedUDPPortRanges` |
| `desktop` | gnome, plasma, xfce | gnome | `services.desktopManager.gnome`, `.plasma6`, `services.xserver.desktopManager.xfce`, the sign-in screen of each |
| `fileManager` | rustyfiles, dolphin, nautilus, thunar | rustyfiles | `environment.systemPackages`, `xdg.mime.defaultApplications` |
| `twinDesk` | off, on | off | `programs.twindesk` (its own module) |
| `smooth` | off, on | off | `programs.smooth` (its own module) |
| `taskbar.pinned` | a list | com.rustyfiles.linux, firefox, org.gnome.Ptyxis, org.gnome.Settings | `daw.taskbarPins` |
| `audio.server` | pipewire, jack2 | pipewire | `services.pipewire.enable`, `services.jack.jackd` |
| `audio.jackDevice` | text | hw:0 | `services.jack.jackd.extraOptions` |
| `audio.rate` | 44100, 48000, 88200, 96000, 176400, 192000 | 48000 | `services.pipewire.extraConfig`, `services.jack.jackd.extraOptions` |
| `audio.quantum` | 32 to 2048 | 128 | `services.pipewire.extraConfig`, `services.jack.jackd.extraOptions` |
| `audio.minQuantum` | 16 to 2048 | 32 | `services.pipewire.extraConfig` |
| `audio.maxQuantum` | 32 to 8192 | 2048 | `services.pipewire.extraConfig` |
| `audio.allowedRates` | 44100, 48000, 88200, 96000, 176400, 192000 | 44100, 48000, 88200, 96000, 176400, 192000 | `services.pipewire.extraConfig` |
| `audio.resampleQuality` | 0 to 14 | 4 | `services.pipewire.extraConfig` |
| `audio.jackByDefault` | off, on | off | `environment.systemPackages` |
| `audio.modules` | noiseRemoval, virtualCable, equalizer, network | empty | `services.pipewire.extraConfig`, `networking.firewall`, `environment.systemPackages` |
| `audio.jackPeriods` | 2 to 8 | 2 | `services.jack.jackd.extraOptions` |
| `audio.jackDesktopSound` | off, on | off | `services.jack.alsa`, `services.jack.loopback` |
| `audio.systemCheck` | off, on | off | `services.udev.extraRules`, `environment.systemPackages` |
| `soundCard.match` | text | empty | `services.pipewire.wireplumber.extraConfig` |
| `soundCard.name` | text | empty | `services.pipewire.wireplumber.extraConfig` |
| `soundCard.headroom` | 0 to 8192 | 0 | `services.pipewire.wireplumber.extraConfig` |
| `soundCard.periodSize` | 0, 16, 32, 64, 128, 256, 512, 1024, 2048 | 0 | `services.pipewire.wireplumber.extraConfig` |
| `soundCard.periods` | 0, 2, 3, 4, 6, 8, 16 | 0 | `services.pipewire.wireplumber.extraConfig` |
| `soundCard.neverSleep` | off, on | off | `services.pipewire.wireplumber.extraConfig` |
| `soundCard.proAudio` | off, on | off | `services.pipewire.wireplumber.extraConfig` |
| `soundCard.irqMode` | off, on | off | `services.pipewire.wireplumber.extraConfig` |
| `soundCard.disableBatch` | off, on | off | `services.pipewire.wireplumber.extraConfig` |
| `soundCard.rate` | 0, 44100, 48000, 88200, 96000, 176400, 192000 | 0 | `services.pipewire.wireplumber.extraConfig` |
| `soundCard.format` | empty, S16LE, S24LE, S24_32LE, S32LE | empty | `services.pipewire.wireplumber.extraConfig` |
| `soundCard.implicitFeedback` | off, on | off | `boot.extraModprobeConfig` |
| `audio.daws` | a list | ardour | `environment.systemPackages` |
| `audio.plugins` | a list | lsp-plugins, calf, surge-xt, x42-plugins, dragonfly-reverb | `environment.systemPackages` |
| `tuning.power` | maximum, automatic | maximum | `boot.kernelParams`, `powerManagement.cpuFreqGovernor`, `services.power-profiles-daemon` |
| `tuning.idlePolling` | off, on | off | `boot.kernelParams` |
| `tuning.dawMode` | off, on | on | `systemd.services.nixdaw-dawmode` |
| `tuning.tickless` | off, on | off | `boot.kernelParams` |
| `tuning.extraDaws` | a list | empty | `environment.etc` (dawmode.json) |
| `tuning.smt` | off, on | on | `boot.kernelParams` |
| `live.persistence` | off, on | off | `fileSystems`, `services.udev.extraRules` |
| `iso.vmTools` | off, on | on | `virtualisation.vmware.guest`, `virtualisation.hypervGuest`, `services.qemuGuest`, `services.spice-vdagentd` |
| `iso.files` | a list | empty | `isoImage.contents` |
| `install.encrypt` | ask, yes, no | ask | `boot.initrd.luks.devices`, by the installer |
| `install.layout` | btrfs, ext4 | btrfs | `fileSystems`, `services.btrfs.autoScrub` |
| `install.besideWindows` | ask, no | ask | `daw.windowsStart`, by the installer |
| `install.swap` | 0 to 64 | 0 | `swapDevices`, by the installer |
| `install.snapshots` | off, on | off | `services.snapper.configs` |
| `install.bootLoader` | auto, limine | auto | `boot.loader.systemd-boot`, `boot.loader.limine` |
| `install.secureBoot` | off, on | off | `boot.loader.limine.secureBoot` |
| `install.autoLogin` | off, on | off | `services.displayManager.autoLogin` |
| `install.autoUpdate` | off, weekly | off | `systemd.services.daw-os-update` |
| `tuning.laptop` | off, on | off | `services.tlp`, `services.power-profiles-daemon` |
| `tuning.wifiAwake` | off, on | off | `networking.networkmanager.wifi.powersave`, `services.tlp` |
| `hardware.graphics` | auto, nvidia, nvidia-580, nvidia-470 | auto | `services.xserver.videoDrivers`, `hardware.nvidia`, `specialisation` |
| `hardware.mesa` | opencl, tools | empty | `hardware.graphics.extraPackages`, `environment.systemPackages` |
| `hardware.videoAcceleration` | off, on | off | `hardware.graphics.extraPackages`, `hardware.nvidia.videoAcceleration` |
| `hardware.bluetooth` | off, on | on | `hardware.bluetooth.enable`, `boot.blacklistedKernelModules` |
| `hardware.devices` | streamdeck, tablet | empty | `programs.streamdeck-ui`, `hardware.opentabletdriver` |
| `hardware.extraDrivers` | r8125, rtl8189es, rtl8189fs, rtl88x2bu | empty | `boot.extraModulePackages`, `boot.blacklistedKernelModules` |
| `kernelSettings.blockModules` | a list | empty | `boot.blacklistedKernelModules` |
| `memory.zram` | off, on | off | `zramSwap.enable` |
| `tray.latencyChecker` | off, on | on | `environment.systemPackages`, `environment.etc` (autostart) |
| `windows.enable` | off, on | on | `environment.systemPackages`, `boot.binfmt.registrations`, `programs.nix-ld` |
| `windows.vstBridge` | off, on | on | `environment.systemPackages` |
| `windows.parts` | vcrun2022, vcrun2013, vcrun2010, corefonts, d3dcompiler_47, dxvk | empty | `environment.etc` (first start) |
| `windows.scale` | 100, 125, 150, 175, 200 | 100 | `environment.systemPackages` |
| `windows.wine` | stable, staging, ableton, cubase | stable | `environment.systemPackages` |
| `windows.asio` | off, on | on | `environment.sessionVariables`, `environment.systemPackages` |
| `windows.manager` | empty, bottles, lutris, heroic | empty | `environment.systemPackages` |
| `windows.installLive` | off, on | on | `environment.etc` (autostart) |
| `branding.name` | text | DAW-OS | `system.nixos.distroName`, `system.nixos.extraOSReleaseArgs` |
| `branding.version` | text | 1.0 | `image.baseName`, `system.nixos.label` |
| `branding.volumeId` | text | DAWOS | `isoImage.volumeID` |
| `branding.fileName` | text | daw-os | `image.baseName`, `system.nixos.distroId` |
| `branding.menuPrefix` | text | empty | `isoImage.prependToMenuLabel` |
| `branding.edition` | text | empty | `system.nixos.variantName` |
| `branding.menuLabel` | text | Live | `isoImage.appendToMenuLabel` |
| `branding.website` | text | https://github.com/SannyGrooves/Nix-DAW-OS | `system.nixos.distroName`, `system.nixos.extraOSReleaseArgs` |
| `branding.logo` | text | empty | `boot.plymouth.logo`, `daw.branding.assets` |
| `branding.wallpaper` | text | empty | `daw.branding.assets` |
| `branding.bootImage` | text | empty | `isoImage.grubTheme`, `isoImage.splashImage`, `boot.loader.limine.style` |
| `packages` | a list | empty | `environment.systemPackages` |
| `unfree` | off, on | off | `nixpkgs.config.allowUnfree` |
| `apps` | a list | empty | `environment.etc`, `environment.systemPackages` |
| `plugins` | a list | empty | `environment.etc` |
| `pluginFolders` | a list | empty | `environment.systemPackages`, `environment.etc` |
| `iso.compression` | release, balanced, fast, none | release | `isoImage.squashfsCompression` |
| `iso.manuals` | off, on | on | `documentation` |
| `iso.rescueTools` | off, on | on | `environment.defaultPackages` |
| `storage.filesystems` | cifs, exfat, f2fs, ntfs, xfs, zfs | cifs, f2fs, ntfs, xfs, zfs | `boot.supportedFilesystems` |
| `storage.scheduler` | auto, bfq | auto | `hardware.block.defaultSchedulerRotational` |
| `extras.printing` | off, on | off | `services.printing`, `services.avahi` |
| `extras.flatpak` | off, on | off | `services.flatpak` |
| `extras.appimage` | off, on | off | `programs.appimage` |
| `customModule` | empty, custom.nix | empty | every option |

**Choices on the page Build**, outside the profile. They change how the ISO is made, and not what is in it:

| Setting | Values | Default | NixOS options |
|---|---|---|---|
| `building.cache` | text | empty | arguments of `nix build` |
| `building.key` | text | empty | arguments of `nix build` |
| `building.jobs` | 0 to 64 | 0 | arguments of `nix build` |
| `building.cores` | 0 to 256 | 0 | arguments of `nix build` |

What is made: the ISO, or a disk image for a real computer (`raw-efi`), Hyper-V (`hyperv`) or VirtualBox (`virtualbox`). INS-03 and OWN-05 are about those.

**Ready-made pieces** for `customModule`: `kernel-6-12`, `kernel-option`, `sysctl`, `irqaffinity`, `mitigations`, `hugepages`, `split-lock`, `amd-pstate`, `scx`, `system76`, `hda-model`, `usb-order`, `asound`, `desktop-buffer`, `airplay`, `prime`, `old-amd`, `openrgb`, `controllers`, `all-firmware`, `steam`, `virt-manager`, `hyprland`, `niri`, `sway`, `labwc`, `ssh`, `proxy`, `adblock`, `apparmor`, `tpm-fido`, `tmp`, `text-sharpness`, `smaller`, `versions`.
