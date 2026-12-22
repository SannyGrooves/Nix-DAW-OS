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

`scripts/studio.sh` starts a local web page for these settings. You can also edit them by hand:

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
| `scripts/studio.sh` | The branding tool, with **Export bootable ISO** |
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
| `name` | `"nixdaw"` | up to 16 of `A-Z a-z 0-9 . _ -`; used as host name and ISO name |
| `kernel` | `"default"` | `default` (6.18 LTS), `latest` (7.3), `realtime` (6.18 + PREEMPT_RT, compiled locally) |
| `theme.mode` | `"dark"` | `dark`, `light` |
| `theme.accent` | `"#0078D4"` | `#RRGGBB` |
| `audio.rate` | `48000` | sample rate in Hz |
| `audio.quantum` | `128` | buffer size in frames |
| `audio.daws` | `["ardour"]` | nixpkgs package names |
| `audio.plugins` | `["lsp-plugins","calf","surge-xt"]` | nixpkgs package names |
| `tuning.dawMode` | `true` | tune the machine only while a DAW runs |
| `tuning.tickless` | `false` | boot with `nohz_full=all` |
| `tuning.extraDaws` | `[]` | more program names that switch DAW mode on |
| `tray.latencyChecker` | `true` | the Latency Checker's icon next to the clock; also a tick box in the builder |
| `windows.enable` | `true` | Wine, `.exe` handling, app launchers |
| `windows.vstBridge` | `true` | yabridge for Windows VST plugins |
| `packages` | `[]` | extra nixpkgs names, for example `"obs-studio"` or `"kdePackages.kdenlive"` |
| `unfree` | `false` | must be `true` for proprietary packages |
| `apps` | `[]` | `{ "name": "...", "file": "x.exe" }`, the file taken from `payload/` |
| `iso.compression` | `"release"` | `release` (smaller, slower to build), `fast` |

A misspelled key stops the build with a message naming it.

## Common changes

**Add a Windows program.** Copy it to `payload/`, then:

```json
"apps": [ { "name": "My Synth Editor", "file": "editor.exe" } ]
```

It appears in the Start menu and lives in `/etc/nixdaw/apps/` (read-only). The launcher runs `.exe` files. Installers are not run at build time; run them after boot.

**Add a Linux program.** Add its name to `packages`. Search names at <https://search.nixos.org/packages>.

**Change something the profile cannot.** Edit the matching module:

| Module | Owns |
|---|---|
| `modules/base.nix` | network, time zone, base tools |
| `modules/kernel.nix` | kernel choice, config, modules, boot parameters |
| `modules/audio.nix` | PipeWire, realtime limits, DAWs, plugin paths |
| `modules/performance.nix` | low-latency boot and memory settings, DAW mode, latency check |
| `modules/tray.nix` | tools in the system tray |
| `modules/windows.nix` | WineASIO, Wine, fonts for Windows programs, yabridge, `.exe` handling |
| `modules/desktop.nix` | Plasma, fonts, accent colour, shortcuts |
| `modules/impossible.nix` | logs, panic screen, watchdog, memory protection |
| `hosts/iso.nix` | things only the live ISO does (auto-login, no screen lock) |
| `hosts/installed.nix` | things only an installed system does (disks, boot loader, user) |

`hosts/iso.nix` turns off screen locking and blanking for the live session, because its user has no password. It also turns off the Xen guest agent the base ISO enables, which failed at every boot on other machines.

## Size and time seen while writing this

Measured with 2 CPU cores and everything from the binary cache:

| What | `"fast"` | `"release"` |
|---|---|---|
| ISO size | 4.5 GiB | 4.0 GiB |
| Time to build the ISO | about 4 minutes the first time (3.5 GiB downloaded, 10.8 GiB unpacked), about 2 minutes after a small change | 28 minutes, with the downloads already done |

While you are still changing things, set `"compression": "fast"`. A PC with more cores is quicker. The `realtime` kernel adds a full kernel compile.

Both ISOs are over 4 GiB, so neither can be stored as a file on a FAT32 drive. Writing one to a stick with Etcher or Rufus is not affected.

## Testing

`scripts/test-iso.sh` boots the test ISO with UEFI firmware and checks it over a serial console, then saves screenshots to `test-output/`. Checks: login, kernel release, example module, `/dev/ntsync`, preemption mode, panic screen setting, `.exe` registration, Plasma, PipeWire and its latency file, plugins, Wine, SDK sample programs (if they are in `payload/`), NTSYNC use, low-latency settings, DAW mode, WineASIO, the Latency Checker and its tray icon, Windows-style shortcuts, and failed services.

DAW mode and the latency check also have unit tests, which run during every build; see [`08-performance.md`](08-performance.md#working-on-it).

Without `/dev/kvm` it emulates the CPU and takes many times longer. Two things differ in any VM and are not faults: PipeWire raises the buffer to at least 1024 frames, and under emulation the Plasma splash screen may exceed its start limit (the test says so and ignores it).

The test expects SDK sample names `hello-console.exe` and `gallery.exe`. Without them those checks are skipped.

## Keeping the image healthy

- Commit `flake.lock`. It is the record of exactly what went into each ISO.
- Run `nix flake update`, then `scripts/test-iso.sh`, before a release.
- NixOS 26.11 is supported until 30 June 2027. Move the input URL to the next release before then.
- Free disk space with `nix-collect-garbage --delete-older-than 30d`.
- GitHub release files must be under 2 GiB, so this ISO cannot be attached to a release as one file. Share the repository and let people build it, or host the file elsewhere with its `.sha256`.
