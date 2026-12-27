# Update plan: the new features of the ISO DAW Builder

How the features in [iso-parameters.md](iso-parameters.md) get into the builder: a safety net first (phase 0), then ten phases. Each phase gives a working builder with its own version number, and names what it needs and when it is done.

Written 26 December 2026 for builder 1.7.1. To have an AI agent carry this out, use [development.md](development.md).

## State

Change this table in the same commit as the work.

| Phase | What you get | Builder | Size | Needs phase | State |
|:-:|---|:-:|:-:|:-:|---|
| [0](#phase-0-safety-net) | A safety net: proof that a new setting changes nothing until you use it | – | S | – | **done** |
| [1](#phase-1-quick-settings) | Quick settings: Zen kernel, menu time, smaller image, Flatpak, date formats | 1.8.0 | M | 0 | **done** in an emulator |
| [2](#phase-2-your-own-nixos-settings-and-profiles) | A field for your own NixOS settings, and several profiles | 1.9.0 | M | 0 | **done** in an emulator |
| [3](#phase-3-several-start-entries-on-one-iso) | Several start entries on one ISO | 1.10.0 | M | 1 | **done** in an emulator |
| [4](#phase-4-sound-card-and-music-software) | Settings for your sound card, music software in bundles | 1.11.0 | L | 1 | **done** in an emulator, not yet with a real card |
| [5](#phase-5-windows-programs-and-desktop) | Larger Windows programs, more desktop and language choices | 1.12.0 | L | 1 | **done** in an emulator, XFCE moved to 5b |
| [5b](#phase-5b-xfce) | XFCE, a light desktop for older computers | 1.12.1 | M | 5 | **done** in an emulator |
| [6](#phase-6-graphics-and-devices) | NVIDIA, laptops, extra devices, a cache of your own | 1.13.0 | L | 3 | **built**; only a start on a real NVIDIA card is left |
| [7](#phase-7-installer) | Installer: encryption, swap, snapshots, answers in a file, Secure Boot | 1.14.0 | L | 1 | **done** in an emulator |
| [8](#phase-8-next-to-windows) | Installing next to Windows | 1.15.0 | L | 7 | **done** in an emulator; a try on a PC with real Windows 11 is left |
| [9](#phase-9-other-images-and-trust) | A stick that keeps your work, virtual machines, security report | 1.17.0 | L | 2, 7 | **done** in an emulator, without the parts named there |
| [10](#phase-10-expert-settings) | Expert settings, as ready-made recipes | 1.16.0 | M | 2 | **done**; most recipes were only checked by NixOS |

S, M and L compare the phases with each other; they are not a number of days. Phases 2, 4, 5 and 7 do not depend on each other, so you can change their order. Give the version numbers in the order in which you finish.

**The first real gain is after phase 3.** One ISO then starts on more computers, and experts can set every NixOS option.

## What only you can do

| For phase | What | Why |
|:-:|---|---|
| 3 | Start the ISO from a USB stick on a real PC, once with each entry | Nothing has run on a real PC yet |
| 4 | Test with your own audio interface: buffer sizes, crackles, clicks | A virtual machine has no real sound card |
| 6 | Test on a PC with an NVIDIA card, and choose whether to open an account for a cache | The driver cannot be tried in a virtual machine |
| 7, 8 | Install on a spare disk or PC. Not on the disk with your work | These phases write to disks |
| before sharing an ISO | Choose a licence for the repository | `scripts/release.sh` refuses to run without one |

## Rules for every phase

A setting is finished only when it has all of these:

| # | Part | File, under `nixdaw/` |
|:-:|---|---|
| 1 | A default that keeps today's image, and a check | `lib/profile.nix` |
| 2 | The same default and check | `tools/studio/rules.py` |
| 3 | The NixOS setting itself | `modules/` or `hosts/` |
| 4 | A control on the page, with one line on what it does | `tools/studio/static/index.html` |
| 5 | Tests: a wrong value is refused, the right value reaches the system | `tools/studio/tests/`, `scripts/check-systems.sh` |
| 6 | A check in the start test, when it can be seen in a running system | `tests/smoke.py` |
| 7 | A line in the reference | `docs/04-iso-builder.md` |

And for each phase:

- **An older `profile.json` keeps working**, and gives the same system as before.
- **Warn where it matters**: for long compiling, programs that may not be shared, and settings that belong to one computer.
- **No secrets.** Everyone who has the ISO can read everything on it, and also everything in `profile.json`.
- **Close the phase**: raise `nixdaw/VERSION`, add to `CHANGELOG.md`, run `scripts/package-builder.sh --publish`, and update the table above.

### Names that differ from iso-parameters.md

While working out this plan, some proposed names turned out not to fit the code. The names here count.

| In iso-parameters.md | Here | Reason |
|---|---|---|
| `audio.card.*`, `audio.usb.*` | `soundCard.*` | The page and `rules.py` handle one level of groups, not two |
| `kernel.blockModules` | `kernelSettings.blockModules` | `kernel` is a word already (`"default"`), so it cannot also be a group |
| `installed.autoLogin` | `install.autoLogin` | One group for everything about the installed system |
| Keys of priority 3, such as `tuning.mitigations` and `extras.games` | no key | They become recipes in [phase 10](#phase-10-expert-settings) |

`audio.jackByDefault` has another meaning here than you might expect. NixOS has an option for it, `services.pipewire.jack.enable`, but calls it deprecated because it affects every program. Phase 4 makes menu entries that start with `pw-jack` instead, as Ardour already has.

## Phase 0: safety net

**Goal:** every later phase can prove that it changed nothing by accident.

| Task | Result |
|---|---|
| `scripts/check-same.sh` | Compares the plan of the ISO and of the installed system with those of an earlier commit. The ISO carries its own source, so the script leaves that out |
| Test that defaults match | `lib/profile.nix` and `rules.py` each have a list of defaults. The present test only compares names, not values |
| `tests/smoke.py` takes its defaults from `rules.py` | It has a third list now, which has to be kept up by hand |
| `scripts/check-systems.sh NAME` | Checks one set of settings, not always all of them |

**Requirements:** Nix with flakes. No ISO has to be built.

**Done when:** `check-same.sh` says "same" after adding an unused setting, and "different" after changing a default. All unit tests pass.

The comparison was tried for this plan: an unused setting gave exactly the same plan for both systems, and turning off the manuals gave another.

## Phase 1: quick settings

**Goal:** small settings that need no compiling.

| Key | Values (default first) | What it gives you | NixOS setting |
|---|---|---|---|
| `kernel` | adds `zen` | Kernel for desktop and audio, ready built | `boot.kernelPackages` |
| `boot.timeout` | `10`; 1 to 60 seconds | How long the start menu waits | `boot.loader.timeout` |
| `boot.memtest` | `true` | Memory test in the menu | `boot.loader.grub.memtest86.enable` |
| `boot.splash`, `boot.splashTheme` | `true`; `bgrt`, `spinner` | Start-up picture | `boot.plymouth.*` |
| `boot.messages` | `false` | Shows what happens while starting | `boot.consoleLogLevel`, `quiet` |
| `branding.menuPrefix`, `branding.edition` | empty | Text before the name in the menu; edition name | `isoImage.prependToMenuLabel`, `system.nixos.variantName` |
| `iso.compression` | adds `balanced`, `none` | `balanced`: packs about ten times faster than `release`, and is a little larger | `isoImage.squashfsCompression` |
| `iso.manuals` | `true` | Off: a slightly smaller image | `documentation.enable`, `documentation.nixos.enable` |
| `iso.rescueTools` | `true` | Off: no GParted and other repair tools | `environment.defaultPackages` |
| `storage.filesystems` | today's list | Which disks the live system can read. ZFS needs the standard kernel | `boot.supportedFilesystems` |
| `extras.flatpak`, `extras.appimage` | `false` | Programs from Flathub, and AppImage files that start with a click | `services.flatpak.enable`, `programs.appimage.*` |
| `locale.formats` | empty; such as `nl_NL` | English menus with Dutch dates and paper size | `i18n.extraLocaleSettings` |
| `audio.minQuantum`, `audio.maxQuantum` | `32`, `2048` | Smallest and largest buffer a program may ask for | `default.clock.min-quantum`, `default.clock.max-quantum` |

Also: after each build, the page shows the **20 largest parts** of the image.

**Requirements**

- `zen` needs ZFS off, like `latest`. `modules/kernel.nix` does that for every kernel except `default`.
- `zen` is version 7.3, so the module `nixdaw` has to compile for it.
- `boot.timeout` starts at 1. The BIOS menu reads 0 as "wait for ever".
- The buffer has to lie between the smallest and the largest: `minQuantum` ≤ `quantum` ≤ `maxQuantum`.
- `extras.flatpak` needs an internet connection on DAW-OS to get programs.
- `test_settings.py` uses `none` as an example of a wrong value for `iso.compression`. Choose another example there.

**Found while building it** (26 December 2026)

- Leaving out manuals, repair tools and four file systems saves only about 85 MB: 4.55 against 4.63 GiB. The large parts are firmware, Wine and graphics. A smaller ISO has to come from fewer programs.
- `balanced` gives 4.63 GiB, against 4.86 for `fast`. Packing took 1 minute against 23 seconds, on 4 cores.
- Numbers keep the format of the language with `locale.formats`: a decimal comma confuses some music programs.
- NixOS has Flatpak without a shop, so DAW-OS adds Flathub by itself at the first start with internet.

**Done when:** the test ISO starts with `zen`; an ISO without manuals, ZFS and rescue tools is built and its size is written down; and the size of `balanced` is measured on a real ISO.

**Risk:** low. NixOS accepts these settings together, for the ISO and for the installed system.

## Phase 2: your own NixOS settings, and profiles

**Goal:** experts can use every NixOS option without waiting for a page in the builder.

| Key or file | Values | What it gives you |
|---|---|---|
| `customModule` | empty, or `custom.nix` | Reads `payload/custom.nix` last, for the live system and the installed one |
| `profiles/NAME.json` | your saved settings | Several editions side by side, such as "Studio" and "Laptop" |

**On the page:** a text field with an example, a button **Check settings** that shows the message of NixOS in the field, and a list of profiles with Save as, Open, Rename and Delete.

**Requirements**

- `payload/` is the right folder: the installer, the update and the removal already keep it.
- **A settings zip from someone else can hold a `custom.nix`, and that can do anything on DAW-OS.** On import the builder shows the whole file, leaves it off, and lets you turn it on yourself. `share.py` must also learn the file name.
- `scripts/package-builder.sh` leaves the file and your profiles out of the public zip.
- A profile holds settings only. Pictures and programs are shared by all profiles, and the page says so.
- `profiles/` is a new folder, so these have to learn about it: `installer/linux/install.sh`, `uninstall.sh`, `clean.py`, `pipeline.py` and `builder.py`.
- The builder writes no other `.nix` file.

**Done when:** a program from `custom.nix` is in a started ISO; a typing mistake gives a message with the right name (`flatpack` gives "Did you mean services.flatpak?"); an imported file stays off until you allow it; and an update of the builder keeps your profiles.

**Risk:** medium, because of files from others. A `custom.nix` can break a build, so the page names it as the first thing to turn off.

**Found while building it** (26 December 2026)

- The start test compares the ISO with the pages of the builder. A `custom.nix` that changes one of those settings on purpose makes that check fail. The message says so, and **Export anyway** is there for it.

## Phase 3: several start entries on one ISO

**Goal:** one stick that starts on difficult computers, and lets you compare kernels.

| Key | Values | What it gives you |
|---|---|---|
| `boot.entries` | a list, empty by default, at most 6 | Extra entries in the start menu |
| `boot.textMenu` | `false` | Menu without pictures, for computers with a broken graphic menu |

Each entry has a `name`, and may have a `kernel` and `parameters`:

```json
"boot": {
  "entries": [
    { "name": "Zen kernel", "kernel": "zen" },
    { "name": "Safe graphics", "parameters": ["nomodeset"] }
  ]
}
```

**On the page:** ready-made entries with one click (Zen kernel, newest kernel, safe graphics, everything in memory), and a list to change them.

**Requirements**

- `modules/kernel.nix` works out patches, ZFS and modules from `profile.kernel`. It has to do that for each entry.
- All entries need the same disc label. NixOS stops the build otherwise.
- Every extra kernel adds its own modules to the ISO. Show how much.
- `parameters` accepts letters, digits and `. _ , : = -` only, without spaces.
- `tests/smoke.py --entry NUMBER` chooses an entry with the arrow keys, as `tests/boot-screens.py` does, and checks that the right kernel runs.
- The installer always installs the main settings, not an entry. The page says so.

**Done when:** each entry starts in the emulator, through UEFI and through BIOS; the release test covers them; and the ISO with two entries is measured against the one without.

**Risk:** medium. NixOS accepted a plan with Zen, the newest kernel and safe graphics together. It has not been built.

**Found while building it** (26 December 2026)

- Zen next to the standard kernel makes the ISO 294 MB larger. The safe graphics entry adds almost nothing.
- `nomodeset` alone gives no desktop through BIOS, only text. With `vga=792` it does. UEFI does not need it.
- The BIOS menu also goes to the serial port and stands still when a test connects to that port without reading it. `tests/smoke.py` chooses the entry first and connects after that.

## Phase 4: sound card and music software

**Goal:** fix crackles and clicks for one card, and choose music software by what you make.

| Key | Values (default first) | What it gives you |
|---|---|---|
| `soundCard.match` | empty: all cards | The card these settings are for |
| `soundCard.headroom` | `0`; to 8192 | Extra room when a card crackles |
| `soundCard.periodSize`, `soundCard.periods` | `0`: automatic | Block size and number of blocks |
| `soundCard.neverSleep` | `false` | No click and no lost first note |
| `soundCard.proAudio` | `false` | All inputs and outputs as they are |
| `soundCard.irqMode`, `soundCard.disableBatch` | `false` | Other timing. Can lower the delay of USB cards |
| `soundCard.rate`, `soundCard.format` | automatic | Fix the card to one rate or format |
| `soundCard.name` | empty | A name you recognise |
| `soundCard.implicitFeedback` | `false` | For USB cards that drift |
| `audio.allowedRates` | today's six | Rates without converting |
| `audio.resampleQuality` | `4`; 0 to 14 | Cleaner converting, for more processor time |
| `audio.jackByDefault` | `false` | Menu entries of the chosen music programs start with `pw-jack` |
| `audio.modules` | none; `noiseRemoval`, `virtualCable`, `equalizer`, `network` | Extra parts of PipeWire |
| `audio.jackPeriods`, `audio.jackDesktopSound` | `2`, `false` | For `jack2`: number of blocks, and desktop sound next to JACK |

**Bundles** on the page Audio, with their size: Recording, Electronic, Guitar, Live coding, DJ, Playing together (`sonobus`, `jacktrip`, `jamulus`). A bundle ticks packages in `audio.daws`, `audio.plugins` and `packages`; it is not a setting of its own.

Also: the system check `rtcqs`, and access for the group `audio` to the processor's sleep control.

**Requirements**

- An audio interface, a cable from output to input, and a program such as `jack_iodelay` to measure the real delay.
- On DAW-OS, a way to find the name of the card for `soundCard.match`.
- `soundCard.*` works with PipeWire. With `jack2` the page hides it, apart from `implicitFeedback`.
- Bundles hold only packages that are in the pinned release. A test checks each name.
- REAPER, Bitwig and Renoise need "Allow proprietary programs". The bundle says so.

**Done when:** each value can be read back in a started ISO with `pw-dump`; every bundle evaluates; and [the hardware checklist](nixdaw/docs/hardware-checklist.md), part B, is filled in for one real card.

**Risk:** medium. Without a real card this phase can be written, but not called tested.

**Found while building it** (26 December 2026)

- NixOS's own "sound next to JACK" waits forever, because its service cannot find `alsa_in` and `jack_lsp`. `modules/audio.nix` gives it the path.
- `plugdata` is not in the cache of NixOS and would be compiled, so it is not in the bundle Live coding. `scripts/bundle-sizes.py` refuses such names.
- The equaliser is the program EasyEffects. The one inside PipeWire can only be set by typing numbers in a file.
- `rtcqs` is not in NixOS; it is in `pkgs/rtcqs.nix`. It and the access to the processor's sleep control are one setting, `audio.systemCheck`, because the standard image had to stay the same.
- The bundles hold only free programs. The page says how to add REAPER, Bitwig Studio and Renoise.

**Still open:** part B of the hardware checklist, with a real sound card.

## Phase 5: Windows programs and desktop

| Key | Values (default first) | What it gives you |
|---|---|---|
| `windows.scale` | `100`; 125, 150, 175, 200 percent | Larger Windows programs on sharp screens |
| `windows.wine` | `stable`, `staging` | Newer Wine with more fixes and more risk |
| `windows.asio` | `true` | ASIO driver for Windows music programs |
| `windows.parts` | adds `dotnet48`, `gdiplus` | More Windows parts |
| `windows.manager` | none; `bottles`, `lutris`, `heroic` | A separate Wine for each program |
| `desktop` | adds `xfce` | Light desktop for older computers |
| `desktopRemove` | empty list | Programs of the desktop to leave out |
| `desktopSettings` | night light, window buttons, screen scale | A short list of choices, not every GNOME setting |
| `defaultApps` | per kind: audio, MIDI, video, web | What opens a file |
| `fonts.extra` | none; `cjk` and others | More scripts |
| `browser` | start page, languages, no telemetry | Firefox as you want it |
| `locale.more`, `locale.keyboardOptions`, `locale.inputMethod` | empty | More languages, special keys, typing Chinese, Japanese and Korean |
| `extras.printing` | `false` | Printers |
| `network.openPorts` | empty | Openings for network audio. The firewall stays on |

**Requirements**

- `windows.scale` changes Wine's registry in the user's folder, for new and for existing users.
- `staging` needs a new run of the ASIO test and of `scripts/test-first-start.sh`.
- `dotnet48` takes long to install. The start test needs more time for it.
- `xfce` is the largest part: taskbar, theme, icons, shortcuts, file manager and tray icon all have a GNOME and a Plasma side now. If this phase gets too large, move `xfce` to one of its own.
- `desktopRemove` refuses parts that DAW-OS needs, such as the settings program.

**Done when:** a Windows program is visibly larger at 200 percent (screenshot); the ASIO test passes with both Wine versions; and `xfce` passes the whole start test.

**Risk:** medium; high for `xfce`.

**Found while building it** (26 December 2026)

- `xfce` was moved to a phase of its own, as allowed above: [phase 5b](#phase-5b-xfce).
- Still open: `dotnet48` and `gdiplus` in `windows.parts`. They come from Microsoft's website, which could not be reached where this was built, so they could not be tested. Test them with `PARTS="dotnet48 gdiplus" scripts/test-first-start.sh`. `nixdaw-winetricks` switches off `mscoree`, which `dotnet48` needs.
- After setting the size, Wine has to stop once. What it had already started keeps the old size, so without that the very first Windows program came up small, although the registry said 200 percent. The start test therefore measures the window of the first program in a new Wine folder.
- GNOME takes only whole steps as its standard screen size, so `screenScale` is 100 or 200. KDE Plasma keeps a size for each screen and has no standard, so the setting is for GNOME only.
- GNOME already has the fonts for Chinese, Japanese and Korean.
- A wrong name in `defaultApps` would do nothing without a word. The build now stops and says so.

## Phase 5b: XFCE

`desktop` adds `xfce`: a light desktop for older computers. It needs its own side of the taskbar, theme, icons, shortcuts, file manager and tray icon, next to those of GNOME and Plasma. **Done when** `xfce` passes the whole start test. Needs phase 5.

**Found while building it** (26 December 2026)

- `fileManager` also takes `thunar`, which is the file manager of XFCE.
- XFCE runs on X11, not on Wayland. `modules/xfce.nix` writes its settings to `/etc/xdg`, so your own changes stay on top of them.
- In the power manager of XFCE 4.20, 0 stands for never. Older texts say 14, which is now 14 minutes: the computer wanted to go to sleep in the middle of the test. The start test reads both values.
- XFCE always starts Thunar, and Thunar answers "Show in folder" of all programs. When you choose another file manager, Thunar is built without that name, so that build takes some minutes longer.
- Windows programs, the tray icon, the four Windows shortcuts and see-through windows work as on the other two desktops.

## Phase 6: graphics and devices

| Key | Values (default first) | What it gives you |
|---|---|---|
| `hardware.mesa` | `[]`; `opencl`, `tools` | Mesa is always there; this adds OpenCL and test programs |
| `hardware.graphics` | `auto`, `nvidia`, `nvidia-580`, `nvidia-470` | NVIDIA's own driver. Which one depends on the age of the card |
| `graphics` in an entry of `boot.entries` | `auto`, `nvidia` | One ISO for computers with and without NVIDIA |
| `hardware.videoAcceleration` | `false` | Less processor load for video |
| `hardware.bluetooth` | `true` | Off: one source of delay less |
| `hardware.devices` | none; `streamdeck`, `tablet` | Stream Deck and drawing tablets |
| `hardware.extraDrivers` | none; a fixed list | Drivers outside the kernel, such as some Wi-Fi |
| `kernelSettings.blockModules` | empty | Drivers that must not load |
| `tuning.smt` | `true` | Off: one thread for each core, steadier timing |
| `tuning.laptop` | `false` | Longer battery life when no music program runs |
| `memory.zram` | `false` | Compressed memory for small computers, on the live system |
| `storage.scheduler` | `auto`, `bfq` for hard disks | Smoother streaming of samples from a hard disk |

Also: Wi-Fi without power saving with `tuning.power: maximum`; and the address and public key of a cache of your own, so that a slow compile happens once; and how hard the building PC may work (`max-jobs`, `cores`).

**Requirements**

- `nvidia` needs "Allow proprietary programs", and **compiles on your PC**, because the NixOS cache does not have it. The page asks first and marks the ISO as "may not be shared".
- With `nvidia`, a "Safe graphics" entry is always added.
- `tuning.laptop` cannot go together with `tuning.power: maximum`. At most one power service runs.
- The cache and the building speed are settings of the builder on this PC, not of the ISO: they are kept in `.studio/`. A key for uploading is never kept in the project.
- Laptops with two graphics chips need numbers of that one laptop. Leave that to `custom.nix`.

**Done when:** an ISO with an NVIDIA entry is built, and its normal entry passes the start test; and someone has started the NVIDIA entry on a real card.

**Risk:** high for NVIDIA with the `realtime` kernel. NixOS lets the driver be built for it, but nobody here has tried that.

**Found while building it** (26 December 2026)

- Less compiling than planned: the NixOS cache has the open part of NVIDIA's newest driver for the standard, newest and Zen kernels. Only `nvidia-580` and `nvidia-470` compile a part, in minutes.
- `nvidia` works only from GTX 16 and RTX on. GTX 750 to GTX 10 need `nvidia-580`, GTX 600 and 700 need `nvidia-470`. The last one lost its settings window, because NixOS no longer builds GTK 2.
- `graphics` in an entry takes the same four values, so one stick can hold a driver for each age of card.
- Wi-Fi without power saving is a setting of its own, `tuning.wifiAwake`, and not part of `tuning.power: maximum`: the standard image had to stay the same.
- `hardware.extraDrivers` has four names. Many Realtek drivers in NixOS are marked as broken. `r8168` and `rtl8852bu` compile but have no signature file, and the image then cannot be built. The kernel has its own drivers for both.
- The start test cannot start an entry with NVIDIA's driver. It skips it, names it in the record, and tests **Safe graphics** when the first entry has that driver.

- One ISO with the standard entry and two entries with NVIDIA's driver (`nvidia` and `nvidia-580`) is 6.3 GB; its standard entry passed the start test. With `nvidia` for the whole ISO, the entry **Safe graphics** passed.
- Mesa 26.3.2 was on every ISO already, with the drivers for AMD, Intel and NVIDIA. `hardware.mesa` adds OpenCL and test programs. In the emulator, where the processor draws, OpenGL, Vulkan and OpenCL all answered.

**Still open:** someone has to start an NVIDIA entry on a real card.

## Phase 7: installer

**Goal:** a safer installed system, and more choice. `daw-os-install` still erases a whole disk in this phase.

| Key | Values (default first) | What it gives you |
|---|---|---|
| `install.encrypt` | `ask`, `yes`, `no` | Password before the start. A stolen disk cannot be read |
| `install.layout` | `btrfs`, `ext4` | File system |
| `install.swap` | `0`; to 64 GiB | Room when memory runs out |
| `install.snapshots` | `false` | Earlier versions of your projects. Needs `btrfs` |
| `install.bootLoader` | `auto`, `limine` | Start menu, with your own picture in `limine` |
| `install.secureBoot` | `false` | Secure Boot with your own keys. Needs `limine` |
| `install.autoLogin` | `false` | Sign in without a password |
| `install.autoUpdate` | `off`, `weekly` | Updates at a fixed time, without a restart |
| `install.answers` | on the command line only: `--answers FILE` | For several of the same computers |
| clock in local time | the installer asks | The right time next to Windows |

**Requirements**

- The installer's package needs `cryptsetup`, and `e2fsprogs` for `ext4`.
- Encryption asks for its own password, twice, and says that **nobody can recover it**. The password goes to `cryptsetup` through standard input, never on a command line or in a file on the new disk.
- The keyboard at that question has to be the chosen one. Test with `us:intl` and `fr`.
- **Waiting at the password question must not look like a failed start.** After three failed starts an installed system goes back to its older version.
- One damaged spot at the start of an encrypted disk can make everything on it unreadable. The installer explains how to save a copy of that part (the LUKS header).
- Snapshots need a separate Btrfs part for `/home`. They are not a backup, and the page says so.
- The return to an older version uses a counter of `systemd-boot`. Find out whether `limine` can do the same. If not, the installer says so when someone chooses it.
- An answers file with a password in it is refused, unless only its owner can read it. It never goes on the ISO.
- Settings in `install.*` are read by the installer from the ISO. The person can still change them while installing.

**Done when:** `tests/install_test.py` passes for: normal, encrypted, `ext4`, encrypted with swap and snapshots, and through BIOS. For the encrypted one, the test types the password, and also breaks an update and sees the old version come back. For Secure Boot, OVMF with Secure Boot on starts the system and refuses a changed one.

**Found while building it** (27 December 2026)

- Limine has no counter of failed starts. The installer and the page say so when someone chooses it.
- GRUB cannot open an encrypted disk of the present kind. An encrypted computer that starts through BIOS gets a small partition for the kernels, which is not encrypted.
- A wrong password for the disk may be repeated without end. After three, Linux would otherwise give up, and that would count as a failed start.
- The builder's own source and that of NixOS are on the ISO, but an installation still needs internet.

**Risk:** high, because this erases disks. Every rule of the present installer stays: no disk is chosen for you, a disk in use is refused, and you type its name.

## Phase 8: next to Windows

**Goal:** installing in free space, without touching what is there. This is a phase of its own because a mistake costs someone their files.

**How it works**

1. In Windows, the person makes free space with Windows' own Disk Management. DAW-OS never makes a Windows partition smaller.
2. The installer shows the free spaces of the disk and asks for one, with at least 32 GiB.
3. It adds two partitions there: a start partition of its own, and one for DAW-OS. Windows' start partition is not written to.
4. The person chooses between Windows and DAW-OS in the start menu of the computer, or in that of DAW-OS (`boot.loader.systemd-boot.windows`).

| Key | Values | What it gives you |
|---|---|---|
| `install.besideWindows` | `ask`, `no` | The installer offers free space, next to the whole disk |

**Requirements**

- UEFI and a GPT disk only. Otherwise the installer says why and stops.
- Before writing: save a copy of the partition table, and show the plan with every partition that stays.
- Refuse a disk where Windows is in hibernation or where Fast Startup is on, and say how to turn that off.
- Warn about BitLocker: a changed start order can make Windows ask for its recovery key. The person has to have that key first.
- After writing: compare the old partitions, start and size, with the saved table. A difference is an error.
- A backup is advised in one clear sentence before the question.

**Done when:** in the emulator, a disk with Windows-like partitions and test files is installed next to; every byte of the old partitions is the same afterwards, by checksum; both systems start; stopping halfway leaves the old partitions whole; and it has been done once on a spare PC with real Windows 11.

**Found while building it** (27 December 2026)

- systemd-boot starts only what is on its own partition, and Windows has another one. A small UEFI shell in the start menu looks for Windows and starts it. Limine can do it by itself.
- The file manager of XFCE opens new partitions by itself, also in the middle of an installation. The installer closes what the file manager has open, and keeps it away from the disk until it is done.
- Stopping halfway, or an error, removes the two new partitions again.
- Tried with partitions like those of Windows, not with Windows itself.

**Risk:** the highest of all phases. Do not hand it out before the real PC test.

## Phase 9: other images, and trust

| Key or feature | Values | What it gives you |
|---|---|---|
| `live.persistence` | `false` | A second partition on the stick keeps your files between starts |
| Export as `raw-efi` | choice at Export | A disk image for a stick or SSD that keeps everything |
| Export as `hyperv`, `virtualbox` | choice at Export | DAW-OS in a window on Windows, to look around. Not for recording |
| `iso.files` | list | Files that Windows can read on the stick, such as a manual |
| `iso.offlinePackages` | list | Installing without internet |
| `iso.vmTools` | `true` | Off: no parts for virtual machines |
| List of all software as `CycloneDX` | at Export | A standard list others can read |
| Known security problems | after an update | A report with `vulnix` |
| Largest unwanted parts | builder check | Stops when something unwanted gets into the image |

**Requirements**

- A new `hosts/image.nix`: the images build from a normal system, not from the live one.
- `hosts/installed.nix` gives fixed names for its partitions, which clash with those of the images. With `lib.mkDefault` on those four values and the Btrfs check off in `hosts/image.nix`, NixOS accepts `raw-efi`, `hyperv` and `virtualbox`, and the plan of the installed system stays the same.
- An image has no installer to ask for a password. The first start has to ask for user name and password, before the sign-in screen. **No standard password.**
- `live.persistence` finds its partition by a fixed label. The builder does not write to USB sticks, so a menu entry on DAW-OS makes that partition, with the same questions as the installer.
- What you keep on a stick can be read by who finds it. Offer encryption, or say it clearly.
- The security report names problems, not "safe" or "unsafe": it also lists problems that do not matter here.
- VirtualBox images are large. Check the free space first.

**Found while building it** (27 December 2026)

- Linux sees an ISO on a stick twice: as the whole stick, and as its first part. When it uses the whole stick, it refuses every other part of it. So with `live.persistence` only the first part gets the name that the start looks for.
- NixOS drops the file systems you add to an ISO without a word, unless they are set with `lib.mkImageMediaOverride`.
- The table of an ISO has overlapping partitions, which partition programs want to repair. `daw-os-keep` changes only the 16 empty bytes of the third entry.
- The name of the user in a ready-made disk is fixed, `studio`: another name needs a new build of the system. The first start asks only for a password.
- The builder makes these disks inside a virtual computer (`/dev/kvm`), and does not start them itself. GitHub does, every week.
- Not built: `iso.offlinePackages`, because an installation also builds small parts that are different for every computer, and would need all tools for that on the ISO. The `vulnix` report, because it downloads a very large list and mostly names problems that do not matter here. The check for unwanted parts, because "What takes the most space" after each export shows them already.

**Done when:** a file saved on the stick is there after a restart; the `raw-efi` and `hyperv` images start and ask for a password.

**Risk:** medium.

## Phase 10: expert settings

Most settings of priority 3 are useful to few people. A page full of them makes the builder harder for everyone. So these come as **recipes for `custom.nix`**: a list on the page, where a click puts the tested lines in your own settings field.

| Recipe | Settings |
|---|---|
| Other kernels | `linuxPackages_6_12`, CachyOS (another party's kernel and cache), own build options (`boot.kernelPatches`), `boot.kernel.sysctl` |
| Processor | `irqaffinity`, `mitigations=off` (with a warning), `transparent_hugepage`, `split_lock_detect`, `amd_pstate`, `services.scx-loader`, `services.system76-scheduler` |
| Sound problems | `snd_hda_intel` and `snd_usb_audio` settings, `asound.conf`, buffers of desktop programs, AirPlay |
| Graphics | NVIDIA Prime, older AMD cards, OpenCL |
| Devices | Lights of keyboards, game controllers, all firmware, a hardware report for one PC |
| Games and virtual machines | Steam, GameMode, `virt-manager` |
| Window managers | Hyprland, niri, Sway, labwc |
| Network and access | SSH with keys, proxy, blocking of advertising |
| Security | AppArmor, unlocking with a key or TPM chip |
| Image | No BIOS start, everything offline, text sharpness, small savings, temporary files in memory |
| Installing | Number of older versions in the menu, `repart` |

**Found while building it** (27 December 2026)

- The recipes are in `lib/recipes.json`, 35 of them. The page puts them in a list (`lib.mkMerge`), so that two recipes can use the same option.
- Left out: CachyOS, because it needs a source and a cache of someone else, and `repart`, because the installer does that work.

Not planned, because the gain is small for the work: Calamares, network start, `image.repart`, building on another PC, and comparing two builds byte by byte. They can come back when someone needs them.

**Requirements:** phase 2. Each recipe says what it does, for whom, and what can go wrong.

**Done when:** `scripts/check-systems.sh` evaluates every recipe on its own.

## Before others get an ISO

These are not new features, but they come before a public version, whatever phase you are in. The full list is in [development-prompt.md](development-prompt.md#release-requirements).

- [ ] A start from a USB stick on two real computers
- [ ] Half an hour of recording and playing on a real audio interface
- [ ] An installation on a real disk, an update, and a return to the version before it
- [ ] A licence in the repository
- [ ] `scripts/release.sh` finished without errors

## How this plan was checked

**Tried for this plan**, on the code of builder 1.7.1. NixOS worked out complete plans; nothing was built or started:

- the settings of phase 1, for the ISO and for the installed system;
- `payload/custom.nix`, with a good and a wrong setting;
- entries with Zen, the newest kernel and safe graphics on one ISO;
- settings of phases 5 to 7 on the installed system: printing, tablet, Stream Deck, fonts, keyboard, Btrfs snapshots, swap, encryption, Windows in the start menu;
- the images `raw-efi`, `hyperv` and `virtualbox`;
- one setting from start to finish (`iso.manuals`), which is the example in [development.md](development.md#example-one-setting-from-start-to-finish).

**Earlier, for iso-parameters.md:** NVIDIA, sound card rules, and Limine with Secure Boot and encryption.

**Not tried:** a build, a start, a disk or a sound card with any of it. Requirements about Windows, BitLocker and Limine come from how those work in general, and have to be tested in their phase.
