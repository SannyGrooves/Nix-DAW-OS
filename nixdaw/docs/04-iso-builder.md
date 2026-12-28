# The ISO builder: how the image is made and how to change it

## The pipeline

```
profile.json + payload/            what you change
        |
  lib/profile.nix                  checks it, fills defaults, rejects unknown keys
        |
  modules/*.nix + hosts/iso.nix    the system definition
        |
  nix build .#iso                  downloads from cache.nixos.org, builds the few local packages
        |
  result-iso/iso/daw-os-1.0-x86_64.iso        squashfs of the system + boot loader
```

Nothing is installed into an image by hand, so a rebuild from the same files and the same `flake.lock` uses the same package versions.

## Branding

The ISO DAW Builder (`scripts/studio.sh`) is a local web page for these settings. You can also edit them by hand:

| Key in `branding` | Default | Where it shows |
|---|---|---|
| `name` | `DAW-OS` | boot menu, About page, system files |
| `version` | `1.0` | boot menu, About page, ISO file name |
| `menuLabel` | `Live` | after the version in the boot menu |
| `volumeId` | `DAWOS` | label of the disc or stick |
| `fileName` | `daw-os` | ISO file name: `<fileName>-<version>-x86_64.iso` |
| `website` | the project page | About page |
| `logo` | built-in | `logo.png` or `logo.svg` in `branding/` |
| `wallpaper` | built-in | `wallpaper.png` or `.jpg` in `branding/` |
| `bootImage` | built-in | `bootImage.png` or `.jpg` in `branding/` |

The accent colour and dark or light come from `theme`, the computer name from `name` at the top of the file. `modules/branding.nix` and `pkgs/branding/` turn all this into the boot menus (GRUB for UEFI, isolinux for legacy BIOS), the start-up screen, the wallpaper and the icons.

## Commands

| Command | Result |
|---|---|
| `scripts/studio.sh` | The ISO DAW Builder, with **Export bootable ISO** |
| `python3 tools/studio/pipeline.py preview` | What a build would download and compile |
| `python3 tools/studio/pipeline.py export --out FOLDER --test quick` | The builder's export without the page: build, start the ISO, copy it with a record |
| `python3 tools/studio/pipeline.py image --kind raw-efi --out FOLDER` | A disk that starts [without an installation](#without-an-installation); also `hyperv` and `virtualbox` |
| `python3 tools/studio/pipeline.py update` | Try newer packages; then `keep` or `discard` |
| `scripts/package-builder.sh` | The builder with its Windows and Linux installers, in `../build` |
| `scripts/check-systems.sh` | Evaluate all systems with nine sets of settings |
| `scripts/release.sh KEY` | A signed release; see [Releases](#releases) |
| `scripts/build-iso.sh [folder]` | Release ISO plus `.sha256`, copied to the folder (default `dist/`) |
| `nix build .#iso -o result-iso` | The ISO only |
| `nix build .#iso-test` | Same system with a serial console and fast compression, for tests. **Do not publish it** |
| `scripts/test-iso.sh` | Builds the test ISO, boots it in QEMU and checks it |
| `nix build .#kernel-config` | The selected kernel's `.config`, without compiling the kernel |
| `nix build .#kmod-nixdaw` | The example kernel module |
| `nix run .#impossible-vm -- image` | Boots an Impossible OS image in QEMU |
| `nix flake update` | Moves to the newest NixOS 26.11 packages (rewrites `flake.lock`) |

A flake inside a git repository **only sees files that git tracks**. After adding a file (above all in `payload/`), run `git add` or the build will say the path does not exist. `scripts/build-iso.sh` adds `profile.json` and `payload/` for you.

## profile.json reference

| Key | Default | Values |
|---|---|---|
| `schema` | `1` | must be `1` |
| `name` | `"daw-os"` | up to 16 of `A-Z a-z 0-9 . _ -`; used as host name and ISO name |
| `kernel` | `"default"` | `default` (6.18 LTS), `latest` (7.3), `zen` (7.3, made for desktop and audio, ready built), `realtime` (6.18 + PREEMPT_RT, compiled locally) |
| `boot.timeout` | `10` | seconds that the ISO's start menu waits, 1 to 60 |
| `boot.memtest` | `true` | a memory test in that menu |
| `boot.splash`, `boot.splashTheme` | `true`, `"bgrt"` | a picture while starting: `bgrt` or `spinner`. `false`: text |
| `boot.messages` | `false` | `true` shows everything the kernel says while starting |
| `boot.entries` | `[]` | up to 6 more entries in the start menu of the ISO. [More](#more-entries-in-the-start-menu) |
| `boot.textMenu` | `false` | a start menu without pictures, for computers that show it wrongly. Only for UEFI |
| `branding.menuPrefix`, `branding.edition` | `""` | a word before the name in the start menu; the name of an edition, such as `Studio`, in the system information |
| `desktop` | `"gnome"` | `gnome`, `plasma` or `xfce` (light, for older computers). Without this key: `plasma`, so an older `profile.json` keeps its desktop |
| `theme.macStyle` | `"off"` | the MacOSStyle theme: `off`, `whitesur` or `tahoe`. The last two need `"desktop": "gnome"` ([guide 06](06-desktop.md#macosstyle-theme)) |
| `theme.mode` | `"dark"` | `dark`, `light` |
| `theme.accent` | `"#0078D4"` | `#RRGGBB` |
| `theme.*`, `icons.*` | | colours, fonts, taskbar and icons: [guide 06](06-desktop.md#icons-and-theme) |
| `locale.timeZone` | `"Europe/Amsterdam"` | a name such as `America/New_York` |
| `locale.language` | `"en_US"` | `nl_NL`, `de_DE` and so on; always UTF-8 |
| `locale.formats` | `""` | dates, paper size and money as in another country, such as `nl_NL`. Numbers keep the format of the language, because a decimal comma confuses some music programs |
| `locale.keyboard` | `"us"` | an XKB layout, with an optional variant: `"us:intl"` |
| `locale.more` | `[]` | more languages to choose on the running system, such as `de_DE` |
| `locale.keyboardOptions` | `[]` | special keys: `caps:escape`, `caps:ctrl_modifier`, `caps:none`, `ctrl:swapcaps`, `compose:ralt`, `compose:rctrl`, `compose:menu`, `lv3:ralt_switch`, `altwin:swap_alt_win`, `numpad:mac` |
| `locale.inputMethod` | `[]` | typing `chinese`, `japanese` and `korean`: IBus on GNOME, Fcitx on Plasma and XFCE |
| `desktopRemove` | `[]` | programs of the desktop to leave out: names from `lib/desktop-programs.json`. Those of the other desktop do nothing |
| `desktopSettings.nightLight` | `false` | warmer colours in the evening |
| `desktopSettings.windowButtons` | `"standard"` | `standard`, `left`, or `close`: only that button |
| `desktopSettings.screenScale` | `0` | GNOME and XFCE: 100 or 200 percent; 0 is automatic, which is 100 on XFCE |
| `defaultApps.audio`, `.midi`, `.video`, `.web` | `""` | what opens a file: the name of a `.desktop` file. The build stops when there is none |
| `fonts.extra` | `[]` | `cjk`: Chinese, Japanese and Korean, which GNOME already has. `world`: all other scripts |
| `browser.homepage` | `""` | the start page of Firefox |
| `browser.languages` | `[]` | languages of Firefox, fetched from Mozilla at its first start: `cs`, `da`, `de`, `el`, `es-ES`, `fi`, `fr`, `hu`, `it`, `ja`, `ko`, `nb-NO`, `nl`, `pl`, `pt-BR`, `pt-PT`, `ro`, `ru`, `sv-SE`, `tr`, `uk`, `zh-CN`, `zh-TW`. It shows the first one |
| `browser.noTelemetry` | `false` | no reports to Mozilla, no sponsored tiles and stories |
| `network.openPorts` | `[]` | openings in the firewall, such as `udp:9000` or `tcp:8000-8010`. Everything else stays closed |
| `install.encrypt` | `"ask"` | what the [installer](#installing) offers first: `ask`, `yes` or `no` for an encrypted disk |
| `install.besideWindows` | `"ask"` | offer the free space of a disk; `no`: whole disks only |
| `install.layout`, `install.swap` | `"btrfs"`, `0` | the file system, or `ext4`; and GiB of extra memory on the disk, to 64 |
| `install.snapshots` | `false` | earlier versions of the files in `/home`. Needs `btrfs` |
| `install.bootLoader`, `install.secureBoot` | `"auto"`, `false` | or `limine`, the start menu with your picture, which can do [Secure Boot](#secure-boot) |
| `install.autoLogin` | `false` | sign in without a password on the installed system |
| `install.autoUpdate` | `"off"` | or `weekly`: newer packages are prepared, and used after the next restart |
| `extras.printing` | `false` | printers, over USB and the network |
| `fileManager` | `"rustyfiles"` | what opens folders and `Meta+E`: `rustyfiles`, `dolphin`, or on GNOME `nautilus` (Files) and on XFCE `thunar`. The desktop's own is always installed ([guide 06](06-desktop.md#file-manager)) |
| `twinDesk` | `false` | TwinDesk: one mouse and keyboard, clipboard, files and screens for all your computers and your phone ([guide 06](06-desktop.md#twindesk)); also a tick box in the builder |
| `smooth` | `false` | Smooth: a second desktop on the sign-in screen, with a floating bar, Start and quick settings ([guide 06](06-desktop.md#smooth)); also a tick box in the builder |
| `taskbar.pinned` | file manager, Firefox, terminal, settings | names of `.desktop` files, left to right. The terminal, settings, files and system monitor of the other desktop are replaced by those of this one |
| `audio.server` | `"pipewire"` | `pipewire`, or `jack2`: then only JACK programs have sound ([guide 07](07-audio.md#pipewire-or-jack2)) |
| `audio.jackDevice` | `"hw:0"` | the ALSA device `jack2` opens |
| `audio.rate` | `48000` | 44100, 48000, 88200, 96000, 176400 or 192000 |
| `audio.quantum` | `128` | buffer size, 32 to 2048 frames |
| `audio.minQuantum`, `audio.maxQuantum` | `32`, `2048` | the smallest and largest buffer a program may ask for: 16 to 2048, and 32 to 8192. `audio.quantum` must lie between them |
| `audio.allowedRates` | all six | rates the card may switch to; other sound is converted. `audio.rate` must be one of them |
| `audio.resampleQuality` | `4` | 0 to 14: cleaner converting of sample rates, for more processor time |
| `audio.jackByDefault` | `false` | the menu entries of `audio.daws` start with `pw-jack` |
| `audio.modules` | `[]` | extra parts: `noiseRemoval`, `virtualCable`, `equalizer` (EasyEffects), `network` ([guide 07](07-audio.md#extra-parts-of-the-sound-server)) |
| `audio.jackPeriods`, `audio.jackDesktopSound` | `2`, `false` | for `jack2`: number of buffers, 2 to 8; and sound for programs that use ALSA |
| `audio.systemCheck` | `false` | the command `rtcqs`, and music programs may keep the processor from sleeping deeply |
| `soundCard.*` | nothing set | settings for one sound card ([guide 07](07-audio.md#settings-for-one-sound-card)) |
| `audio.daws` | `["ardour"]` | nixpkgs package names. The page Audio has six ready-made choices, from `lib/bundles.json` |
| `audio.plugins` | `["lsp-plugins","calf","surge-xt","x42-plugins","dragonfly-reverb"]` | nixpkgs package names |
| `tuning.power` | `"maximum"` | `maximum`: always full speed, light sleep only, no USB suspend. `automatic`: only while a DAW runs |
| `tuning.idlePolling` | `false` | no processor sleep at all, not even C1. Hot and loud; try it only when nothing else helps |
| `tuning.dawMode` | `true` | recognise DAWs and tune the machine for them |
| `tuning.tickless` | `false` | boot with `nohz_full=all` |
| `tuning.extraDaws` | `[]` | more program names that switch DAW mode on |
| `tuning.smt` | `true` | `false`: one thread for each processor core (`nosmt`). Steadier timing, less power in total |
| `tuning.laptop` | `false` | TLP saves power while no music program runs. Needs `tuning.power` = `automatic` |
| `tuning.wifiAwake` | `false` | Wi-Fi without power saving |
| `hardware.graphics` | `"auto"` | `nvidia`, `nvidia-580` or `nvidia-470`: [NVIDIA's own driver](#nvidias-own-driver) |
| `hardware.mesa` | `[]` | extra parts of [Mesa](#mesa): `opencl` (programs calculate on the graphics card), `tools` (`glxinfo`, `vulkaninfo`, `nvtop`) |
| `hardware.videoAcceleration` | `false` | the graphics card plays video, not the processor. `vainfo` shows what the card can do |
| `hardware.bluetooth` | `true` | `false` also keeps its drivers from loading |
| `hardware.devices` | `[]` | `streamdeck` (Elgato Stream Deck), `tablet` (OpenTabletDriver, in place of the standard driver for drawing tablets) |
| `hardware.extraDrivers` | `[]` | drivers outside the Linux kernel: `r8125`, `rtl8189es`, `rtl8189fs`, `rtl88x2bu`. The kernel's own driver for the same card then stays out. With `r8125` that is `r8169`, which also drives most other Realtek network cards |
| `kernelSettings.blockModules` | `[]` | drivers that must not load by themselves, such as `"pcspkr"` |
| `memory.zram` | `false` | compressed memory on the live system. An installed system always has it |
| `storage.scheduler` | `"auto"` | `bfq`: smoother reading from hard disks. SSDs keep their own setting |
| `tray.latencyChecker` | `true` | the Latency Checker's icon next to the clock; also a tick box in the builder |
| `windows.enable` | `true` | Wine, `.exe` handling, app launchers |
| `windows.vstBridge` | `true` | yabridge for Windows VST plugins |
| `windows.scale` | `100` | size of Windows programs in percent: 100, 125, 150, 175 or 200. Set once in each Wine folder; to change it on a running system, use `winecfg`, under Graphics. Not for Windows plug-ins in Linux programs |
| `windows.wine` | `"stable"` | `staging` is a newer Wine, with more fixes and more risk. `ableton` and `cubase` are [changed for that program](05-windows-and-sdk.md#wine-for-ableton-live-or-cubase) |
| `windows.asio` | `true` | the ASIO driver for Windows music programs |
| `windows.manager` | `""` | `bottles`, `lutris` or `heroic`: a separate Wine for each program |
| `windows.parts` | `[]` | Windows parts to fetch at the first start: `vcrun2022`, `vcrun2013`, `vcrun2010`, `corefonts`, `d3dcompiler_47`, `dxvk` |
| `windows.installLive` | `true` | do the first-start installations on the live system too, at every start |
| `packages` | `[]` | extra nixpkgs names, for example `"obs-studio"` or `"kdePackages.kdenlive"` |
| `unfree` | `false` | must be `true` for proprietary packages |
| `apps` | `[]` | `{ "name": "...", "file": "x.exe" }`, the file taken from `payload/` |
| `plugins` | `[]` | `{ "name": "...", "file": "x.msi", "sha256": "..." }`, an installer in `payload/plugins/`. Let the builder fill this in. Optional: `"firstStart": true`, `"target"`: `linux`, `windows` or `both`, and `"switches": "/S"` |
| `pluginFolders` | `[]` | `{ "name": "...", "file": "My-VST", "sha256": "...", "linux": 3, "windows": 5 }`, a folder in `payload/plugins/` and how many plug-ins it has for each system. Let the builder fill this in. Optional: `"target"`, for the Windows ones: `linux`, `windows` or `both` |
| `iso.compression` | `"release"` | `release` (smallest, slow to build), `balanced` (a little larger, much quicker), `fast`, `none` (very large, only for tests) |
| `iso.manuals` | `true` | the manuals of NixOS and of the programs |
| `iso.rescueTools` | `true` | GParted, Vim, Nano and graphics tests |
| `iso.vmTools` | `true` | parts for a better picture and mouse in VMware, Hyper-V and QEMU |
| `iso.files` | `[]` | files from `payload/files/`, in the folder `Files` of the stick, which Windows can read |
| `live.persistence` | `false` | "Keep files on this stick" in the Start menu ([more](#a-stick-that-keeps-files)) |
| `storage.filesystems` | `["cifs","f2fs","ntfs","xfs","zfs"]` | disks the live system has tools for, next to ext4, Btrfs and FAT. Also possible: `exfat`. ZFS only works with the `default` kernel |
| `extras.flatpak` | `false` | Flatpak, with Flathub as its shop. DAW-OS adds Flathub at the first start with internet |
| `extras.appimage` | `false` | AppImage files start with a double click |
| `customModule` | `""` | `custom.nix`: also use your own NixOS settings, from `payload/custom.nix`. [More](#your-own-nixos-settings) |

A misspelled key stops the build with a message naming it.

## Common changes

**Add a Windows program.** Copy it to `payload/`, then:

```json
"apps": [ { "name": "My Synth Editor", "file": "editor.exe" } ]
```

It appears in the Start menu and lives in `/etc/nixdaw/apps/` (read-only). The launcher runs `.exe` files. Installers are not run at build time; run them after boot.

**Upload a VST folder.** For plug-ins that work without an installer: in the builder, open **Audio**, then **Upload VST folder**, or drop a folder there. Everything in it goes along. [Where each kind goes](07-audio.md#your-own-vst-folder)

**Add Windows plug-ins in bulk.** In the builder, open **Windows programs** and use **Choose files** (Ctrl+A takes all), **Choose a folder** or drag and drop. Untick what you do not want, then **Add selected**. On DAW-OS, **Install Windows plug-ins** in the Start menu runs the `.exe` and `.msi` installers one after another: [guide 05](05-windows-and-sdk.md#windows-plug-ins-in-bulk).

**Install by itself** makes DAW-OS run an installer without questions at the first sign-in. Tick it for one, or select many and press the button above the list. [How that works](05-windows-and-sdk.md#installing-by-itself-at-the-first-start)

The files are in `payload/plugins/`, which git ignores, so they are never pushed. Nix finds them by checksum; `scripts/build-iso.sh` and `scripts/test-iso.sh` hand them over. If you run `nix build` yourself, run `python3 tools/studio/pipeline.py plugins` first. The ISO grows by about the size of the installers, and they stay in the Nix store until you clean up.

**Add a Linux program.** Add its name to `packages`. Search names at <https://search.nixos.org/packages>.

**Change something the profile cannot.** Write it in your [own NixOS settings](#your-own-nixos-settings). An update of the builder keeps those. To change DAW-OS itself, edit the matching module:

| Module | Owns |
|---|---|
| `modules/base.nix` | network, time zone, base tools |
| `modules/kernel.nix` | kernel choice, config, modules, boot parameters |
| `modules/audio.nix` | PipeWire, realtime limits, DAWs, plugin paths |
| `modules/performance.nix` | low-latency boot and memory settings, DAW mode, latency check |
| `modules/tray.nix` | tools in the system tray |
| `modules/windows.nix` | WineASIO, Wine, fonts for Windows programs, yabridge, `.exe` handling |
| `modules/desktop.nix` | Plasma: accent colour, shortcuts |
| `modules/gnome.nix` | GNOME: dock, extensions, settings, shortcuts |
| `modules/xfce.nix` | XFCE: taskbar, Start menu, settings, shortcuts, login screen |
| `modules/gtk.nix` | Colours of GTK programs on GNOME and XFCE |
| `modules/mac-style.nix`, `pkgs/mac-style/` | the MacOSStyle theme |
| `modules/impossible.nix` | logs, panic screen, watchdog, memory protection |
| `hosts/iso.nix` | things only the live ISO does (auto-login, no screen lock) |
| `modules/devices.nix` | NVIDIA's driver, Stream Deck, tablets, extra and blocked drivers |
| `modules/hardware.nix` | firmware, processor microcode, Bluetooth, 32-bit graphics, firmware updates |
| `hosts/installed.nix` | things only an installed system does (disks, boot loader, user, clean-up) |
| `pkgs/daw-os-install/` | the installer that puts the system on a disk |

`hosts/iso.nix` turns off screen locking and blanking for the live session, because its user has no password. It also turns off the Xen guest agent the base ISO enables, which failed at every boot on other machines.

## More entries in the start menu

One stick can start the same system in several ways:

```json
"boot": {
  "entries": [
    { "name": "Zen kernel", "kernel": "zen" },
    { "name": "Safe graphics", "parameters": ["nomodeset", "vga=792"] }
  ]
}
```

Each entry has a `name`, and one or more of `kernel`, `graphics` and `parameters`. The builder has ready-made ones on the page **Kernel and power**: Zen kernel, newest kernel, safe graphics, everything in memory, and NVIDIA.

- Another kernel makes the ISO about 290 MB larger, measured with Zen next to the standard kernel. Entries with only parameters add almost nothing.
- `nomodeset` starts without the graphics driver, for a screen that stays black. A computer that starts through BIOS then needs `vga=792` as well (1024 by 768), or the desktop does not appear. UEFI ignores it.
- The entries are for the live system. The installer always installs the main settings.
- An entry with the kernel `realtime` compiles that kernel, which takes an hour or more.
- The full start test before an export starts every entry. By hand: `python3 tests/smoke.py ... --quick --entry 1`.

## Mesa

Mesa has the free graphics drivers, and is on every ISO. You do not have to turn it on:

| Card | OpenGL | Vulkan |
|---|---|---|
| AMD | `radeonsi`, and `r600` and `r300` for old cards | `radeon` (RADV) |
| Intel | `iris`, and `crocus` and `i915` for old ones | `intel` (ANV) |
| NVIDIA | `nouveau`, or `zink` on top of Vulkan | `nouveau` (NVK), from about GTX 600 on |
| none, or a virtual machine | `llvmpipe`: the processor draws | `lavapipe` |

Windows programs use the same drivers through Wine, also those of 32 bits. `hardware.mesa` adds what most people do not need:

- `opencl`: OpenCL through Mesa's Rusticl, on by default here for AMD, Intel and NVIDIA. `clinfo -l` lists the cards. The system becomes about 1 GB larger.
- `tools`: which driver is in use (`glxinfo -B`, `vulkaninfo --summary`), and how busy the card is (`nvtop`).

Mesa has the version of the NixOS release; **Update packages** under **Maintain** gets a newer one of that release. For an NVIDIA card that is too slow with Mesa, use NVIDIA's own driver:

## NVIDIA's own driver

`hardware.graphics` sets the driver for the whole ISO, `graphics` in a start entry only for that entry:

```json
"unfree": true,
"boot": { "entries": [ { "name": "NVIDIA", "graphics": "nvidia" } ] }
```

| Value | For | Extra |
|---|---|---|
| `nvidia` | GTX 16, RTX and newer | the open part in the kernel, ready made for the standard, newest and Zen kernels |
| `nvidia-580` | GTX 750, GTX 900 and GTX 10 | compiled on your PC in some minutes. Repairs until August 2028 |
| `nvidia-470` | GTX 600 and GTX 700 | the same. No repairs any more, and no settings window |

- **Start with an entry.** The first entry then works on every computer, and one stick is enough.
- With `hardware.graphics`, the start menu always gets an entry **Safe graphics** without NVIDIA's driver. An installed system gets one too.
- It needs `unfree`. By choosing `nvidia-470` you accept [NVIDIA's licence](https://www.nvidia.com/content/DriverDownloads/licence.php?lang=us) in the settings. Do not give an ISO with one of these drivers to other people without reading it.
- The start test runs in an emulator without such a card. It skips these entries and names them in the record. When the first entry is one of them, it tests **Safe graphics** in its place.
- A laptop with two graphics chips needs numbers of that one laptop. Set `hardware.nvidia.prime` in your [own NixOS settings](#your-own-nixos-settings).
- With the `realtime` kernel nobody here has tried it.

## How this PC builds

**Maintain**, **Building on this computer** in the builder. These are settings of one PC, in `.studio/history/building.json`, and not of the ISO:

- **Parts at the same time** and **Processor cores for each part**: lower them when a build runs out of memory, or when you work on the PC meanwhile.
- **Your own cache**, with its **public key**: what was compiled once, such as the realtime kernel, comes from there on every PC. You need one of your own, for example at [Cachix](https://www.cachix.org). Nix only uses it when you may add one: put `trusted-users = root YOUR-NAME` in `/etc/nix/nix.conf` and start `nix-daemon` again. The log of a preview or export says so when that is missing.
- You fill a cache outside the builder, with `cachix push NAME result-iso` or `nix copy`. Never put the secret key for that in this folder. Do not upload NVIDIA's driver to a cache that others can read.

## Installing

`daw-os-install` erases a whole disk, or uses its free space and keeps the rest ([next to Windows](#next-to-windows)). No disk is chosen for you, a disk in use is refused, and you type its name before anything changes. It offers what `install` in `profile.json` says, and whoever installs can change it. The new system keeps those choices in its own `/etc/nixos/profile.json`.

- **Encryption** is LUKS2 around everything except the kernels. The password is asked at every start, as often as needed. Nobody can recover it. The installer shows how to copy the start of the disk, without which the password opens nothing. When you switch the computer off three times at that question right after an update, the start menu takes the version before it; the next `nixos-rebuild` puts the new one back.
- **Extra memory on the disk** is a file, `/swap/swapfile`, and is encrypted with the disk. It is much slower than memory.
- **Earlier versions of your files** are made every hour by [snapper](http://snapper.io): of 12 hours, 7 days and 4 weeks, in `/home/.snapshots`. `snapper -c home list` shows them. It is not a backup.
- **Limine** shows your picture. It does not count failed starts, so after an update that does not start you choose the older version yourself. The standard start menu goes back by itself. Computers that start through BIOS always get GRUB.
- **Weekly updates** get newer packages of the same NixOS release. Nothing restarts by itself. When the update fails, everything stays as it was; `journalctl -u daw-os-update` says why. A version of this builder with new functions still has to be installed by you.

### Next to Windows

**Only tried in an emulator, not yet on a computer with Windows 11.** Make a backup on another disk first.

1. In Windows, open **Disk Management**, right-click the large partition, choose **Shrink Volume**, and leave at least 32 GiB of new space empty. DAW-OS never makes a partition of Windows smaller.
2. When Windows uses BitLocker, or "device encryption", get the [recovery key](https://aka.ms/myrecoverykey) on paper or on another device. Windows can ask for it after the start menu changes.
3. Turn off fast startup: **Control Panel**, **Power Options**, **Choose what the power buttons do**. Then shut down.
4. Start the stick, install, choose the disk, and answer `free`.

The installer shows which partitions stay before you type the disk's name. It adds a start partition of its own and one for DAW-OS, and writes nothing else. Afterwards it compares the old partitions with how they were; a list of them is in `/etc/nixos/partitions-before.sfdisk`. When it is stopped, it takes its two partitions away again. After a power cut you do that yourself, in Disk Management: they are called `DAW-OS start` and `daw-os`.

It refuses when the computer starts through BIOS, when the disk has an old partition table (MBR), and when Windows is only asleep. Windows is in the start menu of DAW-OS, and in that of the computer.

For several of the same computers, put the answers in a file:

```json
{ "disk": "nvme0n1", "user": "studio", "password": "...", "encrypt": "yes", "encryptPassword": "...", "keyboard": "de" }
```

```bash
chmod 600 answers.json
sudo daw-os-install --answers answers.json
```

`"space": "free"` uses the free space of the disk; add `"bitlockerKey": true` when you have that key. With `disk` in the file it asks only for missing passwords and for the disk's name; `--confirm nvme0n1` answers that too. The other keys are `host`, `timeZone`, `windowsClock` (`true` when Windows is on another disk of the computer) and those of `install`. A file with a password in it is refused when others can read it. Never put it on the ISO.

## A stick that keeps files

A stick with the ISO forgets everything when it stops. With `live.persistence` there is a program **Keep files on this stick** in the Start menu (`sudo daw-os-keep`). It asks for the name of the stick, and makes one partition of the empty room behind the ISO. From the next start on, `/home` is there: your files, the settings of programs, and passwords of websites. Programs you install with Nix, and settings of the system, are not kept.

- The part is **not encrypted**. Who finds the stick can read it.
- Write the ISO byte by byte: balenaEtcher does, and Rufus in its "DD" mode. Ventoy does not work with this.
- Writing a new ISO to the stick erases the files. Copy them first.
- It needs at least 1 GB behind the ISO.

Files you want on the stick from the start, such as a manual, go in **Your own files on the stick** on the page Export.

## Without an installation

The page Export can also make a disk with DAW-OS on it, ready to start (`hosts/image.nix`). It is the installed system, with your settings. The first start asks for a password for the user `studio`, before anyone can sign in; there is no standard password.

| For | File | How |
|---|---|---|
| A USB stick or SSD, 32 GB or more | `.img` | Write it with balenaEtcher or Rufus. It starts on computers with UEFI, with Secure Boot off, and grows to the size of the disk |
| Hyper-V in Windows | `.vhdx` | A machine of generation 2 with this file as its disk. Turn off Secure Boot in its settings |
| VirtualBox | `.ova` | File, Import Appliance |

- NixOS makes it inside a virtual computer, so the builder needs `/dev/kvm`. In Windows 11, WSL has it when virtualization is on in the BIOS.
- It takes 45 GB of free space, and up to 25 GB for the file.
- The disk is ext4, not encrypted, and starts with the standard start menu, whatever you chose under Installing.
- The settings are in `/etc/nixos`, as after an installation, so updates work in the same way.
- A virtual computer is for looking around. Sound has too much delay there to record.

## Your own NixOS settings

The page **Expert** has a field for `payload/custom.nix`. It is an ordinary NixOS module, so every option on <https://search.nixos.org/options> works, on the live system and on the installed one:

```nix
{ pkgs, lib, ... }:
{
  environment.systemPackages = [ pkgs.htop ];
  time.timeZone = lib.mkForce "Europe/Lisbon"; # DAW-OS sets this itself, so it needs mkForce
}
```

**Check settings** asks NixOS whether it accepts them, and shows its answer under the field. When a build fails, turn **Use these settings** off first, to see whether they are the reason.

- Everyone who has the ISO can read this file. Write no passwords or keys in it.
- A settings zip holds the file when it is on. When you load a zip, its `custom.nix` stays off until you have read it and pressed **I have read them: allow them**. Such a file can do anything on DAW-OS.
- The start test compares the ISO with the settings on the pages. If yours change one of those on purpose, such as the time zone above, that check fails and you choose **Export anyway**.
- A line `# check: COMMAND` is a test of your own. The full start test runs that command on the started ISO, and it has to succeed: `# check: command -v htop`.

### Recipes

Under the field on the page **Expert** is a list of tested lines for things that few people need: other kernels, processor and sound card settings, window managers, SSH, virtual machines, unlocking a disk with a key, and more. **Add** puts them in your `custom.nix`, where you can change them. They are in `lib/recipes.json`. `scripts/check-systems.sh recipes` checks that NixOS accepts each one; most were not tried on a real computer. A recipe that needs something of your computer, such as the numbers of two graphics chips, says so.

CachyOS and other kernels from outside NixOS are not in the list: they need a source and a cache of someone else.

## Profiles

On the page **Overview** you save the current settings under a name, and open, rename or delete what you saved. The files are `profiles/NAME.json`.

A profile holds settings only. Pictures, programs, plug-in installers and `custom.nix` are shared by all profiles; whether `custom.nix` is used is a setting, so that can differ. The profiles stay on your computer: they do not go on the ISO, in a settings zip or to GitHub. When you open one, the settings of that moment go into the history under **Maintain**.

## Settings that do not go together

The builder compares all settings each time you change one, when you open a saved profile, and again just before a check, a preview, an export or a disk image. Nothing is ever changed without saying so.

| Kind | What the builder does | Examples |
|---|---|---|
| Stops the build, or does not work | Switches off only the part that cannot work, and leaves the rest on. If it is not clear which one to keep, it asks, and makes nothing until you choose | A driver for Ubuntu; the glass effect on GNOME; parts of PipeWire with `jack2`; a package that is gone, broken or insecure |
| Works with limits | Only gives advice, on the page Overview. An export waits once, until you repair it or choose **Continue anyway** | The realtime kernel or a changed Wine, which are compiled for an hour; NVIDIA's old driver 470, which nobody could try |

- **When you save, this is switched off** shows what will happen, before you save.
- **Switched off for you** says what was switched off and why. **Undo** puts it back. The clash then becomes a question.
- **Choose what to keep** has a button for each way out.

The builder keeps what you chose last, or what fits your hardware. For example, with NVIDIA's driver, Mesa and a `.deb` with an Ubuntu driver, only the `.deb` goes: it is made for another kernel and other folders. The builder never allows proprietary programs by itself. The settings of before a change are in the history.

All settings, the pairs that were compared, and the evidence for each clash are in [the table](incompatability-settings-table.md). Its IDs are those in `compat.py`.

From a terminal, `pipeline.py export` stops with exit code 5 at what stops the build or does not work, and prints the advice. `--ask` waits for advice too. `--anyway` goes on after advice only. `nix eval --json .#compatibility` gives what NixOS says of the packages.

**A new setting** has to be compared with the others: add it and its clashes to the table, and a helper with the same ID to `compat.py`. `tests/test_table.py` fails until both are there.

The rules are in `tools/studio/compat.py`, the questions for NixOS in `lib/compat.nix`, and the languages and keyboards in `lib/regions.json`. The check cannot foresee everything: your own NixOS settings are only searched for a few known lines, and a package can still fail while it is compiled.

## Back to the default settings

When a build fails and you do not know which setting is the reason, press **Reset to default settings and save**. The button is on the page **Maintain**, and under a build or check that failed. All settings become those of a new builder.

Your pictures, programs, plug-in installers, files for the stick, saved profiles and the text of `custom.nix` stay, but `custom.nix` is turned off. An entry whose file is gone is removed. The versions of the packages do not change. The settings of that moment go into the history under **Maintain**, where **Go back to this** brings them back.

## Size and time seen while writing this

Measured with 2 CPU cores and everything from the binary cache:

| What | `"fast"` | `"release"` |
|---|---|---|
| ISO size | 4.5 GiB | 4.0 GiB |
| Time to build the ISO | about 4 minutes the first time (3.5 GiB downloaded, 10.8 GiB unpacked), about 2 minutes after a small change | 28 minutes, with the downloads already done |

Measured on 26 December 2026 with 4 cores, everything downloaded already, GNOME, and Files in place of RustyFiles:

| ISO | Size | Time to build |
|---|---|---|
| `"fast"` | 4.86 GiB | 1.5 minutes, of which packing 23 seconds |
| `"balanced"` | 4.63 GiB | 2 minutes, of which packing 1 minute |
| `"balanced"` without manuals, repair tools, ZFS, XFS, F2FS and SMB tools | 4.55 GiB | 2 minutes |

So leaving those out saves little. The largest parts, unpacked: firmware (839 MiB), Wine (682), the Wine of yabridge (621), Surge XT (609), and LLVM for graphics (550 and 422). The builder lists the 20 largest after every export.

While you are still changing things, set `"compression": "fast"`. A PC with more cores is quicker. The `realtime` kernel adds a full kernel compile.

Both ISOs are over 4 GiB, so neither can be stored as a file on a FAT32 drive. Writing one to a stick with Etcher or Rufus is not affected.

## Testing

`scripts/check-same.sh` says whether today's settings still give the same image as before your change. It builds nothing. `scripts/check-systems.sh` checks many sets of settings, or only the ones you name.

`scripts/test-iso.sh` boots the test ISO with UEFI firmware and checks it over a serial console, then saves screenshots to `test-output/`. Checks: login, kernel release, example module, `/dev/ntsync`, preemption mode, panic screen setting, `.exe` registration, the desktop, the MacOSStyle theme and its extensions, PipeWire and its latency file, plugins, Wine, SDK sample programs (if they are in `payload/`), NTSYNC use, low-latency settings, DAW mode, WineASIO, the Latency Checker and its tray icon, Windows-style shortcuts, and failed services.

DAW mode and the latency check also have unit tests, which run during every build; see [`08-performance.md`](08-performance.md#working-on-it).

Without `/dev/kvm` it emulates the CPU and takes many times longer. Two things differ in any VM and are not faults: PipeWire raises the buffer to at least 1024 frames, and under emulation the Plasma splash screen may exceed its start limit (the test says so and ignores it).

`tests/smoke.py` also takes the release ISO, `--firmware bios`, `--quick` and `--profile`. It checks what that profile asks for.

Every Monday, and when you start the workflow **Check** by hand, GitHub runs this test for GNOME, MacOS WhiteSur (dark) and MacOS Tahoe (light), with KVM. The screenshots are with the run.

`tests/install_test.py ISO --ovmf DIR` installs on a virtual disk, starts from it, installs an update that cannot start, and waits for the old version to come back. `--kind encrypted`, `ext4`, `everything` and `secure` test the other choices of the installer. It downloads packages, and without `/dev/kvm` it takes many hours.

The test expects SDK sample names `hello-console.exe` and `gallery.exe`. Without them those checks are skipped.

## Keeping the image healthy

- Commit `flake.lock`. It is the record of exactly what went into each ISO.
- Run `nix flake update`, then `scripts/test-iso.sh`, before a release.
- NixOS 26.11 is supported until 30 June 2027. Move the input URL to the next release before then.
- Free disk space with `nix-collect-garbage --delete-older-than 30d`.
- GitHub release files must be under 2 GiB, so this ISO cannot be attached to a release as one file. Share the repository and let people build it, or host the file elsewhere with its `.sha256`.

## Releases

`scripts/release.sh KEY` makes one folder with everything a public release needs. `KEY` is your own private SSH key:

```bash
ssh-keygen -t ed25519 -f ~/.ssh/daw-os-release -C "DAW-OS releases"   # once; keep a copy somewhere safe
scripts/release.sh ~/.ssh/daw-os-release
```

It refuses to start when something is not committed, when there is no `LICENSE`, or when `CHANGELOG.md` has no part for this version. Then it builds the release ISO, starts that same file through UEFI and BIOS, installs it on a virtual disk, and writes:

| File | Holds |
|---|---|
| the `.iso` | the image that was tested |
| `software.csv` | every program with version, licence and home page |
| `source.tar.gz` | this project, as built |
| `SHA256SUMS`, `SHA256SUMS.sig`, `allowed_signers` | checksums, your signature, your public key |
| `VERIFY.md`, `CHANGES.md`, `LICENSE`, `tests/` | how to check the download, what is new, the test results |

It uploads nothing. Publish the line in `allowed_signers` on the project's page, away from the download, so that people can compare it.

**Licences.** The image holds GPL programs, so whoever gets the ISO is entitled to their source code. The programs come unchanged from the NixOS release in `flake.lock`; keep that file and `source.tar.gz` available with every ISO. Five firmware packages may be passed on but are not open source (`unfreeRedistributableFirmware` in the list). This is not legal advice.

## Secure Boot

For the ISO, Secure Boot must be off: it is not signed with a key that PCs know, and that needs Microsoft's review.

An installed system can have it, with keys that belong to that one computer (`install.secureBoot`, with `limine`):

1. In the firmware settings, turn Secure Boot off and choose **Setup Mode**, also called **Clear keys** or **Custom**. The computer then accepts new keys once.
2. Start the stick and install, with Limine and Secure Boot.
3. Turn Secure Boot on in the firmware settings, if it is still off.

The installer refuses when the computer is not in Setup Mode. It keeps Microsoft's keys next to yours, because the firmware of many graphics cards needs them. The computer then refuses a start menu that someone changed; the menu checks the kernels. The secret keys are in `/var/lib/sbctl` on the disk, so encrypt the disk as well.
