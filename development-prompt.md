# Development prompt: DAW-OS and its ISO builder, up to a production release

You are an AI coding agent working in this repository for the first time. This file tells you what to build, what already exists and how to check your work. Read all of it before you change anything.

## How to start (for the person)

1. Give Claude this repository: Claude Code in a clone of it, or Claude on the web with GitHub connected. Pushing needs write access.
2. Send: **"Read development-prompt.md and do the first milestone that is not done."** The [state of each milestone](#milestones) is in a table.
3. Start a new conversation for each milestone. Everything the agent needs is in the files.

## Your task

Two things, which share one set of files:

1. **The builder.** Turn DAW-OS Studio (`nixdaw/tools/studio/`) into a complete app for editing, building and maintaining the DAW-OS ISO. Its main button is **Export bootable ISO**. It is delivered as **ISO DAW Builder**: source code and a Windows installer in `build/`.
2. **The image.** Close the gaps that keep the exported system from being a production release: safe defaults, hardware support, disk installation, updates and proof on real hardware.

It is for someone on Windows 11 with WSL who does not know Nix. Two things matter most: the file it exports boots, and they can trust what the app tells them about it. A control that changes nothing in the image, or a "tested" label on an untested file, is worse than a missing feature.

The [release requirements](#release-requirements) say what "production ready" means here.

"App" means a local web app: a Python server on the person's computer and a page in their browser. A desktop window around it can come later; ask first.

## What exists already

Extend this. Do not start over.

| Path (under `nixdaw/`) | What it is |
| --- | --- |
| `flake.nix` | outputs `iso`, `iso-test`, `latency-tray`, `kmod-nixdaw`, `kernel-config`, `ovmf`, `qemu` |
| `profile.json` | every setting a person changes |
| `lib/profile.nix` | defaults and rules for `profile.json`; has the final word |
| `modules/`, `hosts/`, `pkgs/` | what the system contains |
| `tools/studio/studio.py` | the server |
| `tools/studio/static/index.html` | the page |
| `tools/studio/tests/test_studio.py` | server tests, with a temporary project and fake build commands |
| `scripts/studio.sh`, `build-iso.sh`, `test-iso.sh` | start the app; build; build and boot test |
| `tests/smoke.py` | boots the test ISO in QEMU, checks it, takes screenshots |
| `docs/01` to `docs/08` | guides; `04-iso-builder.md` has the `profile.json` reference |

**Works in the app today:** system name, version, boot menu word, website, disc label, file name, computer name, accent colour, dark or light, logo, wallpaper, boot picture, a tick box for the Latency Checker tray icon, **Check settings**, **Export bootable ISO** with SHA-256, a live log, a Stop button, one job at a time.

**Server interface today.** Every request needs the token (`X-Studio-Token` header or `?token=`) and a local `Host` and `Origin`.

| Request | Does |
| --- | --- |
| `GET /api/state` | branding, theme, computer name, tray, default export folder, job |
| `PUT /api/profile` | saves; accepts only `name`, `branding`, `theme`, `tray` |
| `POST`, `DELETE /api/asset/<logo, wallpaper, bootImage>` | pictures |
| `POST /api/check` | evaluates the flake without building |
| `POST /api/export` `{"out": "/full/path"}` | runs `scripts/build-iso.sh` |
| `GET /api/job`, `POST /api/job/cancel` | follow or stop the build |

**Last checked, 22 December 2026:** 31 app tests, 49 tuning tests and 5 tray tests passed. The boot test passed 57 of 57 in an emulator. Nothing has run on a real PC.

## Which document wins

1. What the person says.
2. This file.
3. [`nixdaw/features.md`](nixdaw/features.md): screens, export steps, record file, server interface. It matches the code.
4. [`features.md`](features.md): an older, fuller wish list. Use it for ideas and priorities.

`docs/` in the repository root and `development-prompt-daw-os.md` describe a different, larger system. They are not part of this task, with one exception: the audio, performance and hardware requirements in the second file apply, and are listed below as A1 to A9.

Where the two specifications disagree, this is settled:

| Question | Answer |
| --- | --- |
| Where are settings? | One `nixdaw/profile.json` with its current keys. Not `profiles/*.json`, not a `nixos` section |
| Several profiles? | Not in version 1. Ask before adding them |
| Kernel names | `default`, `latest`, `realtime` |
| Boot test | `tests/smoke.py`. There is no `imp-selftest` here |
| Export folder | As now: the Windows Downloads folder when there is one Windows user, else `dist/` |
| Look | Keep the current style. Move to navigation on the left, with the export button always in view |
| Which line continues? | `nixdaw/`. It boots today. Ideas from the design move into it one at a time |
| NT layer in the kernel | Not in version 1. No program has been named that needs it |
| Licence | The repository has none. Do not add one; ask. Do not copy code from ISO Studio in impossible-os, which is GPL-3.0 |

## Rules that do not change

- The server uses the Python 3 standard library only. The page is one static file: no build step, no CDN, no external resources.
- The app writes `profile.json`, `payload/`, `branding/` and its own output (ISOs and records). It never edits a `.nix` file.
- A new setting is finished only when it has all of these: a default and a rule in `lib/profile.nix`; a module that honours it; the same rule in `studio.py`; a control on the page; a test; a line in `docs/04-iso-builder.md`.
- The server listens on `127.0.0.1` only and checks token, `Host` and `Origin`. Programs run with argument lists, never a shell string. Uploaded names with paths or links are refused, size is limited, and an uploaded file is never run on the host.
- Everything on the ISO, and everything in the Nix store, can be read by whoever has it. No passwords or keys in `profile.json` or `payload/`.
- Never show "done" without an exit code, or "tested" without a test run.
- The app never writes to a USB drive or disk, and never pushes or uploads anything.
- `build/` is made by `nixdaw/scripts/package-builder.sh`. Change the source in `nixdaw/`, never the copy.
- Text files keep Linux line endings (`.gitattributes`). A script with Windows line endings does not start in WSL.
- An installer or a disk tool never picks a disk by itself, and asks the person to type the disk's name before it erases anything.

## Set up and run

```bash
git clone https://github.com/SannyGrooves/Nix-DAW-OS
cd Nix-DAW-OS/nixdaw

# Python only
python3 -m unittest discover -s tools/studio/tests
(cd pkgs/nixdaw-tuning && python3 -m unittest discover -s tests)
(cd pkgs/daw-os-install && python3 -m unittest discover -s tests)
python3 -m unittest discover -s tests                      # software list
python3 -m unittest discover -s installer/tests            # Linux installer; installer/windows/tests/run.ps1 on Windows

# Needs Nix with flakes (docs/01-setup-windows11.md)
nix build .#latency-tray                                   # builds and tests the tray icon
nix eval --raw .#packages.x86_64-linux.iso.drvPath         # is profile.json valid?
scripts/studio.sh                                          # the app; open the address it prints
scripts/build-iso.sh                                       # release ISO into ./dist
scripts/test-iso.sh                                        # test ISO, boot it, check it
scripts/check-systems.sh                                   # nine sets of settings evaluate
scripts/package-builder.sh                                 # the builder and its installers, in ../build
```

If Nix says flakes are not enabled, add `--extra-experimental-features "nix-command flakes"`. If you cannot install Nix where you are, the Python tests still run: say what you could not check.

## Things that will trip you up

- A flake inside a git repository sees only files git tracks. `git add` new files before `nix build`.
- **Disk.** An ISO is 4 to 4.5 GiB and every build stays in the Nix store. Check free space first. While developing, set `iso.compression` to `"fast"`; a release build took 28 minutes on 2 cores.
- **Memory.** The boot test needs about 6 GB. On an 8 GB machine run nothing else beside it: one parallel build got the emulator killed.
- **No `/dev/kvm`.** The boot test takes about 40 minutes and the desktop appears late. Run it in the background and wait for it. `smoke.py --keep` leaves the machine running for a look by hand.
- **Package search is expensive.** One `nix search --inputs-from . nixpkgs '^carla$' --json` took 49 s and 4.4 GB of memory. Build an index once for each `flake.lock` revision and search that.
- `tests/smoke.py` follows the profile and takes the release ISO as well. `scripts/test-iso.sh` still boots `iso-test`, which carries extra test programs. Say which one was tested.
- **Every change changes the ISO**, because it carries its own source. Finish editing before a release build.
- An ISO over 4 GiB cannot be a file on FAT32, and GitHub release files must be under 2 GiB.

## Known problems

Fix each one when your milestone touches it, with a test.

The eight problems found on 22 December 2026 are solved: unchecked values, the start-up screen on installed systems, two mistakes in the guides, the SSH server, missing firmware, line endings, and no automatic tests. Open now:

1. The `realtime` kernel was only evaluated, never compiled or started.
2. On a PC with BIOS a failed update does not go back by itself.
3. `daw-os-install` needs an internet connection, does not encrypt, and uses a whole disk.
4. No part has run on a real PC, on Windows 11, with an audio interface or with a commercial DAW.
5. **The desktop can stay black on a very slow computer.** Seen twice in the emulator without KVM on 22 December 2026. In the start-up case the first Plasma session ended 13 seconds after sign-in, the live user was signed in again while `plasma-workspace.target` of the first session was still starting, and the new session got no `WAYLAND_DISPLAY`. Every KDE program then stopped with an error, and the crash reporter (`drkonqi`) kept starting and failing too. In the other case the screen went black during the full test, just before the Win+I check; its cause was not recorded. Not known: why the first session ends. One good run does not rule it out on a real PC. On GitHub's machines, with KVM, the full test on 22 December 2026 kept its desktop from start to end. Start with a journal of the user session, on KVM and on a PC, and stop `drkonqi` from piling up.

## Release requirements

Each line is a gap found on 22 December 2026 by reading the code and evaluating both systems. "State found" is how it was then; the milestone table says how it is now. **Must** blocks a production release.

### Audio, performance and hardware

| # | Requirement | State found | Level | Milestone |
| :-: | --- | --- | :-: | :-: |
| A1 | Low-latency kernel settings | in place, not measured on a PC | Must | 6, 10 |
| A2 | Maximum performance mode | only while a DAW runs; no way to keep it on | Must | 6 |
| A3 | Deep processor sleep off (C-states) | only while a DAW runs | Must | 6 |
| A4 | USB suspend off | missing | Must | 6 |
| A5 | Sound interrupts first (IRQ threads) | only while a DAW runs | Must | 6 |
| A6 | JACK and ALSA | PipeWire's JACK and ALSA; no real `jack2` server, few tools | Must | 6 |
| A7 | FFmpeg codecs | not installed as programs | Must | 6 |
| A8 | Old and new hardware: drivers, firmware, microcode, BIOS start | live image yes; installed system no | Must | 6, 10 |
| A9 | Realtime kernel | never compiled | Should | 9 |

### Safety and trust

| # | Requirement | State found | Level | Milestone |
| :-: | --- | --- | :-: | :-: |
| S1 | No network service on the live image that nobody asked for | SSH is on | Must | 0 |
| S2 | Every setting is checked before a build | audio, Windows and `unfree` are not | Must | 1 |
| S3 | An export is boot tested, and its record says so | missing | Must | 3 |
| S4 | A signature on the ISO, not only a checksum | missing | Must | 9 |
| S5 | A list of everything on the ISO with versions and licences | missing | Must | 9 |
| S6 | Secure Boot | unsigned; must be turned off | Should | 9 |
| S7 | Licence file for the repository | missing; the person decides | Must | 9 |

### Installing, updating and support

| # | Requirement | State found | Level | Milestone |
| :-: | --- | --- | :-: | :-: |
| I1 | The builder installs on Windows without typing commands | manual steps in guide 01 | Must | 7 |
| I2 | DAW-OS installs to a disk, tested in a virtual machine | written steps, never tried | Must | 8 |
| I3 | A failed update returns to the last version that worked | configured, never tried | Must | 8 |
| I4 | Packages can be updated, compared and undone | command line only | Must | 4 |
| I5 | Warning before NixOS 26.11 support ends (30 June 2027) | missing | Should | 4 |
| I6 | Installed system looks after itself: clean-up, disk checks, firmware updates | mostly missing | Must | 6 |

### Quality

| # | Requirement | State found | Level | Milestone |
| :-: | --- | --- | :-: | :-: |
| Q1 | Tests run on every push | missing | Must | 0 |
| Q2 | The release ISO itself boots, through UEFI and BIOS | only the test ISO, UEFI only | Must | 9 |
| Q3 | Real computers, audio interfaces and DAWs | none tried | Must | 10 |
| Q4 | Time zone, language and keyboard settings | fixed to Amsterdam and US | Should | 5 |
| Q5 | Version, change list and known problems with each release | missing | Must | 9 |

## How to work

- Write the failing test first, watch it fail, then write the code.
- After each milestone run all the unit tests and the `nix eval` check. Run the boot test when anything in the image changed. Report exact counts. Never weaken a check to make it pass.
- Look at the page in a browser, 1360 px and 390 px wide, before calling a screen finished.
- Ask only when the answer changes the result and only the person can give it. Otherwise take the safer option, say which, and carry on.
- Commit in small steps. Push only when the person asks.
- End each milestone with: what works and the command that shows it; what does not; what you decided; what the next milestone needs.
- Use plain words with the person.

## Milestones

Do them in order. Each ends when its "done when" has been run and passed. Update this table in the same commit.

| # | Milestone | State |
| :-: | --- | --- |
| 0 | Foundations | done; the automatic tests on GitHub run after the next push |
| 1 | Every setting the image already honours | done |
| 2 | Programs | done |
| 3 | Export that tests itself | done: exported through the builder in an emulator, 23 of 23 start checks passed |
| 4 | Maintain | done; clean-up and updates are tested with stand-ins for Nix, not with a real newer release |
| 5 | New settings | done |
| 6 | Image ready for work | done in an emulator; the settings are not measured on a PC |
| 7 | ISO DAW Builder for Windows | written and tested with a stand-in for WSL; the person still has to run it once on Windows 11 |
| 8 | Install DAW-OS to a disk | done in an emulator: installs, starts through UEFI and BIOS, returns to the old version after three failed starts. The copy step from a running live ISO was too slow to finish there; the same script was run on a virtual disk directly |
| 9 | Release | scripts/release.sh, signature, software list and Secure Boot statement are there; open: the licence (the person chooses), compiling the realtime kernel, a full run of release.sh |
| 10 | Real hardware | open; only the person can do it, with `nixdaw/docs/hardware-checklist.md` |

### 0. Foundations

- `.gitattributes`: Linux line endings for text, pictures and fonts marked binary.
- GitHub Actions: unit tests and evaluation of all three systems on every push. The boot test runs by hand or weekly, with `/dev/kvm`.
- Fix known problems 3 to 5 and 7 to 8.

**Done when:** the workflow file passes a syntax check and each of its commands passes locally, and no TCP port is open in `nix eval --json .#nixosConfigurations.iso.config.networking.firewall.allowedTCPPorts`.

### 1. Every setting the image already honours

- Run the tests first and report the starting counts.
- Navigation on the left: Overview, System, Kernel, Audio, Desktop, Windows, Linux programs, Tools.
- Add controls for: `audio.rate` (44100, 48000, 96000), `audio.quantum` (32 to 2048, with milliseconds shown), `audio.daws`, `audio.plugins`, `tuning.dawMode`, `tuning.tickless`, `tuning.extraDaws`, `windows.enable`, `windows.vstBridge`, `kernel`, `iso.compression`, `packages` (typed names for now), `unfree` (with a licence notice).
- `realtime` asks for confirmation and says why: a long local compile, and no Intel `i915` graphics driver.
- Add the missing rules (known problem 1).
- Overview shows the NixOS package revision and its date, the kernel, and unsaved changes.

**Done when:** every control round-trips through `profile.json`; a wrong value is marked at its field and saves nothing; and a buffer of 256 set on the page appears in
`nix eval --json '.#nixosConfigurations.iso.config.services.pipewire.extraConfig.pipewire."92-nixdaw-latency"'`.

### 2. Programs

- Upload a `.exe` to `payload/`, give it a menu name (`apps` in the profile), show its size and SHA-256, remove it.
- Search Linux packages with description and version, from the cached index.

**Done when:** an uploaded `.exe` is in the Start menu of a booted image (add that check to the boot test), and a search answers in under 0.3 s once the index exists.

### 3. Export that tests itself

Follow section 5 of `nixdaw/features.md`.

- Preflight: Nix, disk space, folder can be written.
- Preview with `nix build --dry-run`: download size and what will be compiled. Warn about a kernel or browser, then ask to confirm.
- Build, then boot test, on by default. First make `smoke.py` follow the profile.
- A failed test blocks the export unless the person overrides it. A skipped or overridden test is written in the record.
- Copy to `.part`, compare, rename. Never overwrite an ISO without asking.
- Write `<iso>.json` beside the ISO (format in `nixdaw/features.md`), then show how to write the USB stick (`docs/01-setup-windows11.md`).
- Closing or reloading the page does not stop the build, and progress shows again.

**Done when:** a deliberately failing check blocks the export; the record's checksum matches the file; Stop leaves no `.part` behind.

### 4. Maintain

- Update packages into a candidate `flake.lock`, show what changed (`nix store diff-closures`), build, test, then keep or discard.
- History of builds; restore an earlier `profile.json` and `flake.lock`.
- Clean up: show the size, ask, keep the newest three ISO files.
- Export and import a profile with its `payload/` as a zip. Refuse paths that leave the project.

**Done when:** an update that is tried and discarded leaves `git status` clean, and a restore brings back both files.

### 5. New settings

Time zone, language, keyboard layout, pinned taskbar apps, and the start-up screen on installed systems (known problem 2). Each needs everything listed under "Rules that do not change".

**Done when:** each one can be seen in a booted system.

### 6. Image ready for work

New keys, each with everything listed under "Rules that do not change":

| Key | Values | Does |
| --- | --- | --- |
| `tuning.power` | `maximum` (default), `automatic` | `maximum` keeps the processor at full speed and in light sleep only (C1), stops USB suspend and PCIe power saving, and turns off sound card power saving. `automatic` leaves all that to DAW mode, for laptops |
| `tuning.idlePolling` | `false` | `idle=poll`: no processor sleep at all. Hot, and can lower turbo speed |
| `audio.server` | `pipewire` (default), `jack2` | who owns the sound card. With `jack2`, ordinary desktop programs have no sound |
| `audio.jackDevice` | `hw:0` | the card for `jack2` |

- Sound interrupt threads get priority from the start with `maximum`, not only while a DAW runs.
- Add `ffmpeg-full`, ALSA and JACK tools, FFADO for older FireWire, and the x42 and Dragonfly Reverb plug-ins.
- Installed system: firmware, Intel and AMD microcode, 32-bit graphics, Bluetooth, `fwupd`, weekly clean-up of old versions, monthly Btrfs check, SMART warnings, compressed swap in memory, start-up screen.

**Done when:** all three systems evaluate with both sound servers and both power modes, and the boot test checks the settings in a running system.

### 7. ISO DAW Builder for Windows

- `nixdaw/scripts/package-builder.sh` makes `build/iso-daw-builder/` and a zip with its SHA-256: the source, a Windows installer, a Linux installer, and a short guide.
- The Windows installer checks Windows, WSL, disk space and memory; explains and asks before it installs WSL or Nix; copies the source into the Linux file system; adds Start menu and desktop shortcuts. Running it again updates the source and keeps `profile.json`, `payload/` and `branding/`.
- The shortcut starts the app and opens the browser. Uninstall removes what the installer added, and asks separately about the person's own files.

**Done when:** the Linux installer passes on a clean folder, twice, and keeps the person's files the second time; the PowerShell scripts parse and their logic passes with a stand-in for `wsl.exe`; and the person has run it once on Windows 11.

### 8. Install DAW-OS to a disk

- `daw-os-install` on the live image, with a menu entry. It lists disks with size and model, never preselects one, refuses the disk it runs from, asks for the disk's name to be typed, and asks for user name, password, computer name, time zone and keyboard.
- It makes a GPT with an EFI partition and Btrfs, copies the project to `/etc/nixos`, and installs without a network where it can.
- An update that fails to boot returns to the previous version.

**Done when:** in a virtual machine an empty disk is installed, boots without the ISO, accepts the chosen password, and a deliberately broken update comes back to the working version by itself.

### 9. Release

- `scripts/release.sh`: refuses uncommitted changes, builds the release ISO, boots that ISO through UEFI and BIOS, writes the package list with licences, the checksum and the change list, and signs them with the person's own key. The key never enters the repository.
- Compile and boot the `realtime` kernel once, and compare it with the standard one.
- Secure Boot for installed systems, or a clear statement that it must be off.
- A `LICENSE` file, once the person has chosen.

**Done when:** a second person can verify the signature with the published public key, and the package list has no entry without a licence.

### 10. Real hardware

Only the person can do this. Give them `docs/hardware-checklist.md` with one line for each check.

- One recent PC and one older than ten years, UEFI and BIOS: graphics, sound, network, Wi-Fi, sleep.
- A USB and a PCI or FireWire audio interface: record and play eight tracks for 30 minutes at 128 frames without a dropout.
- `cyclictest` for 30 minutes under load: under 500 µs worst case on the standard kernel, under 100 µs on `realtime`. These are goals, not results.
- REAPER, and one Windows DAW with one Windows plug-in.

**Done when:** `docs/hardware.md` lists what was tested, with the latency reports beside it.

## Version 1 of the builder is accepted when

On a Windows 11 PC with WSL and Nix:

1. The app opens, and its checks pass or explain themselves.
2. Add a package and choose a buffer of 256 frames.
3. Press **Export bootable ISO** and confirm.
4. Close the page during the build and open it again: progress is still shown.
5. The report shows a passed boot test, and the ISO and its record are in the chosen folder.
6. Write it to a stick and boot a real PC: the package is there and the buffer is 256.

Only the person can do step 6. Ask them to, and do not call version 1 done before they have.

## DAW-OS may be called production ready when

Every **Must** in the release requirements is met and milestones 0 to 10 are done. Until then, the app, the README and the web page say "early project".

## Ask the person early

- Which licence should the repository have?
- Is one profile enough, or are several wanted?
- Is a browser page enough, or should it open in its own window?
- Will other people receive the ISO? That decides how strict signing, licences and the name must be.
- Which PCs and audio interfaces are there to test on?
