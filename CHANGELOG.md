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

### Changed

- The live image no longer runs an SSH server.
- Wrong values in `profile.json` are refused before a build.

### Known limits

- Secure Boot must be off.
- Not tried on a real computer, with an audio interface, or with a commercial DAW. Round-trip latency was not measured.
- On a computer that starts through BIOS, a failed update does not go back by itself; choose the older version in the start menu.
- On a very slow computer or an emulator without KVM the desktop can stay black after signing in. Restart to try again. The cause is not known yet.
