# Development prompt: DAW-OS Studio, the ISO builder app

You are an AI coding agent working in this repository for the first time. This file tells you what to build, what already exists and how to check your work. Read all of it before you change anything.

## How to start (for the person)

1. Give Claude this repository: Claude Code in a clone of it, or Claude on the web with GitHub connected. Pushing needs write access.
2. Send: **"Read development-prompt.md and do milestone 1."**
3. Start a new conversation for each milestone. Everything the agent needs is in the files.

## Your task

Turn DAW-OS Studio (`nixdaw/tools/studio/`) into a complete app for editing, building and maintaining the DAW-OS ISO. Its main button is **Export bootable ISO**.

It is for someone on Windows 11 with WSL who does not know Nix. Two things matter most: the file it exports boots, and they can trust what the app tells them about it. A control that changes nothing in the image, or a "tested" label on an untested file, is worse than a missing feature.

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

`docs/` in the repository root and `development-prompt-daw-os.md` describe a different, larger system. They are not part of this task.

Where the two specifications disagree, this is settled:

| Question | Answer |
| --- | --- |
| Where are settings? | One `nixdaw/profile.json` with its current keys. Not `profiles/*.json`, not a `nixos` section |
| Several profiles? | Not in version 1. Ask before adding them |
| Kernel names | `default`, `latest`, `realtime` |
| Boot test | `tests/smoke.py`. There is no `imp-selftest` here |
| Export folder | As now: the Windows Downloads folder when there is one Windows user, else `dist/` |
| Look | Keep the current style. Move to navigation on the left, with the export button always in view |
| Licence | The repository has none. Do not add one; ask. Do not copy code from ISO Studio in impossible-os, which is GPL-3.0 |

## Rules that do not change

- The server uses the Python 3 standard library only. The page is one static file: no build step, no CDN, no external resources.
- The app writes `profile.json`, `payload/`, `branding/` and its own output (ISOs and records). It never edits a `.nix` file.
- A new setting is finished only when it has all of these: a default and a rule in `lib/profile.nix`; a module that honours it; the same rule in `studio.py`; a control on the page; a test; a line in `docs/04-iso-builder.md`.
- The server listens on `127.0.0.1` only and checks token, `Host` and `Origin`. Programs run with argument lists, never a shell string. Uploaded names with paths or links are refused, size is limited, and an uploaded file is never run on the host.
- Everything on the ISO, and everything in the Nix store, can be read by whoever has it. No passwords or keys in `profile.json` or `payload/`.
- Never show "done" without an exit code, or "tested" without a test run.
- The app never writes to a USB drive or disk, and never pushes or uploads anything.

## Set up and run

```bash
git clone https://github.com/SannyGrooves/Nix-DAW-OS
cd Nix-DAW-OS/nixdaw

# Python only
python3 -m unittest discover -s tools/studio/tests
(cd pkgs/nixdaw-tuning && python3 -m unittest discover -s tests)

# Needs Nix with flakes (docs/01-setup-windows11.md)
nix build .#latency-tray                                   # builds and tests the tray icon
nix eval --raw .#packages.x86_64-linux.iso.drvPath         # is profile.json valid?
scripts/studio.sh                                          # the app; open the address it prints
scripts/build-iso.sh                                       # release ISO into ./dist
scripts/test-iso.sh                                        # test ISO, boot it, check it
```

If Nix says flakes are not enabled, add `--extra-experimental-features "nix-command flakes"`. If you cannot install Nix where you are, the Python tests still run: say what you could not check.

## Things that will trip you up

- A flake inside a git repository sees only files git tracks. `git add` new files before `nix build`.
- **Disk.** An ISO is 4 to 4.5 GiB and every build stays in the Nix store. Check free space first. While developing, set `iso.compression` to `"fast"`; a release build took 28 minutes on 2 cores.
- **Memory.** The boot test needs about 6 GB. On an 8 GB machine run nothing else beside it: one parallel build got the emulator killed.
- **No `/dev/kvm`.** The boot test takes about 40 minutes and the desktop appears late. Run it in the background and wait for it. `smoke.py --keep` leaves the machine running for a look by hand.
- **Package search is expensive.** One `nix search --inputs-from . nixpkgs '^carla$' --json` took 49 s and 4.4 GB of memory. Build an index once for each `flake.lock` revision and search that.
- **The boot test is not yet profile-aware.** It reads only the branding and tray settings, and expects Wine and DAW mode to be on. With `windows.enable` or `tuning.dawMode` off it fails.
- The boot test boots the `iso-test` image (serial console, fast compression), not the release ISO. Say which one was tested.
- An ISO over 4 GiB cannot be a file on FAT32, and GitHub release files must be under 2 GiB.

## Known problems

Fix each one when your milestone touches it, with a test.

1. `lib/profile.nix` does not check the values of `audio.rate`, `audio.quantum`, `windows.*` or `unfree`: a quantum of `"lots"` is accepted. Unknown package names are already refused, later, by the modules.
2. An installed system has `boot.plymouth.enable` off, so the start-up screen with your logo shows only on the live ISO.
3. `scripts/studio.sh` points to `docs/02-setup.md`, which does not exist. The set-up guide is `docs/01-setup-windows11.md`.
4. `docs/04-iso-builder.md` gives the default of `name` as `"nixdaw"`; it is `"daw-os"`.

## How to work

- Write the failing test first, watch it fail, then write the code.
- After each milestone run all the unit tests and the `nix eval` check. Run the boot test when anything in the image changed. Report exact counts. Never weaken a check to make it pass.
- Look at the page in a browser, 1360 px and 390 px wide, before calling a screen finished.
- Ask only when the answer changes the result and only the person can give it. Otherwise take the safer option, say which, and carry on.
- Commit in small steps. Push only when the person asks.
- End each milestone with: what works and the command that shows it; what does not; what you decided; what the next milestone needs.
- Use plain words with the person.

## Milestones

Do them in order. Each ends when its "done when" has been run and passed.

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

## Version 1 is accepted when

On a Windows 11 PC with WSL and Nix:

1. The app opens, and its checks pass or explain themselves.
2. Add a package and choose a buffer of 256 frames.
3. Press **Export bootable ISO** and confirm.
4. Close the page during the build and open it again: progress is still shown.
5. The report shows a passed boot test, and the ISO and its record are in the chosen folder.
6. Write it to a stick and boot a real PC: the package is there and the buffer is 256.

Only the person can do step 6. Ask them to, and do not call version 1 done before they have.

## Ask the person early

- Which licence should the repository have?
- Is one profile enough, or are several wanted?
- Is a browser page enough, or should it open in its own window?
