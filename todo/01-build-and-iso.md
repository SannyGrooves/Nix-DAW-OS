# Build and ISO

## Done

- A flake with NixOS 26.11, pinned in `flake.lock`.
- One settings file, `profile.json`. A misspelled key or a wrong value stops the build with a message.
- Three systems: `iso` (live), `iso-test` (serial console, for tests) and `installed`.
- A build script that writes the ISO and its SHA-256, and never leaves a half-written file under the final name.
- A live ISO that boots through UEFI in the emulator. Its BIOS boot menu was seen.

## How it is built

| Part | File |
| --- | --- |
| Outputs and pinned release | `nixdaw/flake.nix` |
| Settings and their rules | `nixdaw/lib/profile.nix` |
| Common modules | `nixdaw/modules/default.nix` |
| Live ISO | `nixdaw/hosts/iso.nix` |
| Release build | `nixdaw/scripts/build-iso.sh` |

- The ISO starts from the NixOS graphical installer image, which brings the boot loaders, drivers and firmware.
- The system is packed with zstd level 19 (`"compression": "release"`) or level 3 (`"fast"`).
- The live user is `nixos`, logs in without a password, and the screen does not lock.
- The ISO carries its own source in `/etc/nixdaw/flake`.
- Nix only sees files that git tracks. `build-iso.sh` adds `profile.json`, `payload/` and `branding/` for you.

| Command (in `nixdaw/`) | Result |
| --- | --- |
| `nix build .#iso -o result-iso` | the ISO only |
| `scripts/build-iso.sh [folder]` | ISO and checksum, in `dist/` or your folder |
| `nix flake update` | newer packages within 26.11 |

## To do

- [ ] Build the release ISO of the current code and boot it. It was not rebuilt since branding was added.
- [ ] Build on Windows 11 with WSL, following [guide 01](../nixdaw/docs/01-setup-windows11.md).
- [ ] Build the same commit on a second machine and compare the package versions.
- [ ] Make the ISO smaller. The last release build was 4.0 GiB, too large for a FAT32 drive or a GitHub release file.
- [ ] Make time zone, language and keyboard layout settings in `profile.json`. Now: `Europe/Amsterdam` and `us`.
