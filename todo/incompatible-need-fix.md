# Not possible or not compatible, and what would fix it

What DAW-OS cannot do, as of 27 December 2026 (builder 1.17). Three groups: what nobody can fix here, what can be fixed with work, and what only a real PC or a licence can show. Tick a box when it has been tried and works.

## Not possible here

Something outside this project stops these.

| What | Why | What would be needed |
| --- | --- | --- |
| Support from Ableton, Steinberg or Image-Line | They do not support their programs in Wine | A Linux version by the maker. REAPER, Bitwig Studio and Renoise have one |
| The ISO with Secure Boot on | It is not signed with a key that PCs know | A review by Microsoft of the start program (shim), and a signing key with its costs. An installed system can already have Secure Boot, with its own keys |
| Realtime kernel with Intel `i915` graphics | Linux cannot build that driver for a realtime kernel | A change in Linux itself. Until then: newer Intel chips (`xe`), AMD, or the standard kernel |
| Impossible OS code inside the Linux kernel | GPL-3.0-only (Impossible OS) and GPL-2.0-only (Linux) do not go together | A second licence from the owners of that code. DAW-OS itself is GPL 3 or later, so outside the kernel it can use that code |
| Trying NVIDIA's own driver in the start test | An emulator has no such card | A start on a PC with the card |
| The ISO as one file in a GitHub release | GitHub takes files up to 2 GiB; the ISO has about 4 | Another host, or parts that people put together |
| macOS plug-ins (`.component`, macOS VST) | Nothing runs them on Linux | The Windows or Linux version of the plug-in |

## Not compatible now

These do not go together, and the builder refuses or warns about some of them.

| What | What happens | What would fix it |
| --- | --- | --- |
| 32-bit Windows plug-ins in Linux programs | yabridge on DAW-OS has no 32-bit part | A 32-bit yabridge, built and tested. Until then: the 64-bit version of the plug-in |
| Linux plug-ins from a VST folder that look in `/usr/share` or write next to themselves | NixOS has no such folder, and the system is read-only | A package for that plug-in. Until then: copy it to `~/.vst3` or `~/.vst` by hand |
| Plug-in installers with files next to them (`setup-1.bin`, `.cab`) | The builder takes single `.exe` and `.msi` files | Taking a whole folder or `.zip` as one installer |
| Some copy protection: iLok drivers, USB-eLicenser | Needs a Windows driver, or closes itself in Wine | The maker's online licence instead of the USB key |
| Sign-in windows made with WebView2 | Can stay empty in the standard Wine | Try the Wine for Cubase or for Ableton Live first |
| `jack2` as sound server | The browser and the system sounds are silent. Windows programs still have sound through WineASIO | `audio.jackDesktopSound`, or PipeWire, which does both |
| ZFS with the Zen or newest kernel | ZFS follows new kernels later, so DAW-OS leaves it out | The standard kernel |
| Glass effect on GNOME and XFCE | It is a part of KDE's window manager | Another effect for each desktop. GNOME has blur in the MacOSStyle theme |
| MacOSStyle theme on KDE Plasma and XFCE | Its dock and blur are GNOME extensions | A Plasma version of the theme |
| Screen size of 125 or 150 percent on XFCE | XFCE runs on X11, which has whole steps only | Wayland in XFCE, or GNOME or KDE Plasma |
| A broken update on a BIOS computer, or with Limine | It does not go back by itself; choose the older version in the start menu | Counting failed starts in GRUB and Limine |
| DAW-OS next to Windows on a BIOS computer or an old partition table (MBR) | The installer refuses | Changing the disk to GPT and starting through UEFI |
| Rufus in ISO mode, and Ventoy, for a stick that keeps files | The stick has another layout then | balenaEtcher, or Rufus in *DD Image* mode |
| Dragging a sample from RustyFiles into a DAW | Not supported on Linux by its makers | A change in RustyFiles, or Dolphin or Files |

### Ableton Live and Cubase

The builder has a changed Wine for each, under **Windows programs → Wine**. Known limits of those two:

- [ ] One ISO has one of them. A Wine for each program, side by side, needs a second launcher and a second Wine folder.
- [ ] DAW-OS takes the changed Wine only, not the launcher of [ableton-linux](https://github.com/shibco/ableton-linux) that also prepares the Wine folder for Live. If Live does not start, that is the first thing to add.
- [ ] Push 2 and 3: DAW-OS gives Live access to them, but nobody tried it on DAW-OS. [Their guide](https://github.com/shibco/ableton-linux#ableton-push-1-and-2-setup) has the settings in Live.
- [ ] Ableton Link needs a port open in the firewall: add `udp:20808` under **Desktop → Printers and network**.
- [ ] Live 11 can crash on media files, says that project.
- [ ] Cubase 13 and older with an eLicenser key does not work.
- [ ] Nuendo and Dorico use the same parts as Cubase, and nobody here tried them.
- [ ] The first build compiles Wine for an hour or more. A shared cache with the finished Wine would remove that wait.

## Cannot be checked without a real PC or a licence

An emulator says nothing about these. The [hardware checklist](../nixdaw/docs/hardware-checklist.md) and the [test form](daw-os-test-form.xlsx) tell how to try them.

- [ ] Ableton Live, Cubase, FL Studio and REAPER themselves. Stand-ins were used: a small ASIO program and names of programs.
- [ ] A real audio interface, and the real delay.
- [ ] The realtime kernel. It has never been compiled here.
- [ ] NVIDIA's driver, Wi-Fi, Bluetooth, sleep, and laptops on battery.
- [ ] TwinDesk with a second computer or a phone.

## Waits for a decision

- [ ] A release. It needs your own signing key and a host for the ISO.
