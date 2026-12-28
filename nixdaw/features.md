# ISO Studio for Nix-DAW: feature specification

A tool for editing, building and maintaining the Nix-DAW ISO, with an **Export bootable ISO** button.

Status: **built** in `tools/studio/`, under the name **ISO DAW Builder**. All settings, package search, your own programs, preview, export with a start test of the finished ISO, a record of each export, updates you can keep or discard, history, a zip of the project, and clean-up. It installs with `installer/`. Where this file and the tool differ, `docs/04-iso-builder.md` describes the tool. Parts of this specification that were not built: several profiles, and a library of ISOs made elsewhere.

The idea follows the ISO Studio in Impossible OS (a local web page over a `profile.json` and a `payload/` folder). The implementation is new: that one edits an Impossible OS disk image, this one drives Nix.

## 1. Goals

- A person on Windows 11 changes the image and gets a bootable ISO without editing Nix code.
- What the tool shows is exactly what gets built. No hidden settings.
- Every build can be repeated and explained later.

Not goals: a general NixOS configuration editor; writing to USB drives; hosting or uploading ISOs.

## 2. Principles

| Principle | Meaning |
|---|---|
| Files are the truth | The tool reads and writes `profile.json` and `payload/`. The only `.nix` file it writes is the person's own `payload/custom.nix` |
| Works without the tool | Every button has a command-line equivalent, shown on screen |
| Nix validates | The tool may pre-check input, but `lib/profile.nix` has the final word |
| Local only | Listens on `127.0.0.1`; no accounts, no telemetry |
| Honest status | Never shows "done" without an exit code, or "tested" without a test run |

## 3. Architecture

```
Windows browser ── http://localhost:8642 ──> studio.py (inside WSL Ubuntu)
                                               |-- reads/writes profile.json, payload/
                                               |-- git            history and tracking
                                               |-- nix            check, build, update
                                               |-- tests/smoke.py boot test
                                               `-- copies the ISO to a Windows folder
```

- `tools/studio/studio.py`: Python 3 standard library only.
- `tools/studio/static/index.html`: one page, no build step, no external resources.
- Start with `scripts/studio.sh`, which prints the address.

## 4. Screens

Each control maps to one `profile.json` key. **Ready** means the image already honours the key; **New** needs a module and a schema change first.

### 4.1 Overview
- Image name (`name`), current NixOS release and lock date, kernel, last build, last test result.
- Warnings: unsaved changes, files in `payload/` not listed or listed but missing, release near end of support.

### 4.2 Theme
| Control | Key | State |
|---|---|---|
| Dark / light | `theme.mode` | Ready |
| Accent colour picker | `theme.accent` | Ready |
| Glass effect: off, subtle, standard, strong | `theme.glassEffect` | Ready |
| Wallpaper upload with preview | `branding.wallpaper` | Built |
| Pinned taskbar apps (drag to order) | `taskbar.pinned` | New |
| TwinDesk on/off | `twinDesk` | Ready |
| Smooth, a second desktop on the sign-in screen, on/off | `smooth` | Ready |

### 4.3 Audio
| Control | Key | State |
|---|---|---|
| Sample rate (44100, 48000, 96000) | `audio.rate` | Ready |
| Buffer size (32 to 2048), with ms per buffer shown | `audio.quantum` | Ready |
| DAWs: searchable list | `audio.daws` | Ready |
| Plugins: searchable list | `audio.plugins` | Ready |
| DAW mode on/off | `tuning.dawMode` | Ready |
| Stop the timer tick (advanced) | `tuning.tickless` | Ready |
| More programs that switch DAW mode on | `tuning.extraDaws` | Ready |

### 4.4 Windows apps
| Control | Key | State |
|---|---|---|
| Windows support on/off | `windows.enable` | Ready |
| VST bridge on/off | `windows.vstBridge` | Ready |
| Drop a `.exe`, give it a menu name | `apps`, `payload/` | Ready |
| Choose installers that run by themselves at the first start, with their own silent switches | `plugins[].firstStart`, `target`, `switches` | Ready |
| Windows parts (Visual C++, fonts, DXVK) at the first start | `windows.parts` | Ready |
| Add many plug-in installers (`.exe`, `.msi`) at once, select all, remove selected | `plugins`, `payload/plugins/` | Ready |
| Upload a whole VST folder, for Linux and Windows plug-ins without an installer | `pluginFolders`, `payload/plugins/` | Ready |
| Show size and SHA-256 of each file | – | Tool only |
| Check an SDK program's imports against Wine | – | New (tool only) |

The import check compares a program's imports with the functions Wine exports, so a gap such as the missing local-time function is found before boot.

### 4.5 Linux apps
| Control | Key | State |
|---|---|---|
| Package search and add | `packages` | Ready |
| Allow proprietary packages, with a licence notice | `unfree` | Ready |

### 4.6 System and kernel
| Control | Key | State |
|---|---|---|
| Kernel: default / latest / zen / realtime, with the trade-offs written out | `kernel` | Ready |
| Compression: release / fast | `iso.compression` | Ready |
| Time zone, language, keyboard layout | `locale.*` | New |

Choosing `realtime` shows a confirmation: long local compile, no Intel `i915` graphics.

### 4.7 Build and export
See section 5.

### 4.8 Maintain
See section 6.

## 5. Export bootable ISO

One button. The user picks a destination folder (default: the Windows Downloads folder under `/mnt/c/Users/<name>/`) and whether to run the boot test first.

| Step | What happens | Fails when |
|---|---|---|
| 1. Preflight | Nix with flakes present; free disk space; destination writable | a requirement is missing (say which) |
| 2. Save | Write `profile.json` atomically; `git add` it and `payload/` | git error |
| 3. Check | `nix eval .#packages.x86_64-linux.iso.drvPath` | invalid key, unknown package, missing file |
| 4. Build | `nix build .#iso`, live log and current package name | build error (show the last lines and a plain explanation) |
| 5. Test (optional, on by default) | `tests/smoke.py` on the test ISO; show each check and the screenshots | any check fails: export stops unless the user overrides, and the override is recorded |
| 6. Publish | Copy to `<name>.part`, verify SHA-256, rename to `.iso` | disk full, copy mismatch |
| 7. Record | Write `<iso>.sha256` and `<iso>.json` | – |
| 8. Next steps | Show the USB instructions from `docs/01-setup-windows11.md` | – |

Rules:
- Never overwrite an existing ISO without asking.
- Cancel stops the running build and removes the `.part` file.
- Only one build at a time.
- The test ISO (serial console) can never be exported.

The record file:

```json
{
  "iso": "daw-os-1.0-x86_64.iso",
  "sha256": "…",
  "bytes": 0,
  "built": "2026-12-22T02:00:00+01:00",
  "nixpkgsRev": "…",
  "projectCommit": "…",
  "profile": { },
  "test": { "run": true, "passed": 0, "failed": 0, "overridden": false }
}
```

## 6. Maintain

| Feature | Behaviour |
|---|---|
| Update packages | `nix flake update` into a candidate lock; show changed versions with `nix store diff-closures`; build and test; accept or discard |
| History | List of builds and profile commits; restore an earlier profile and `flake.lock` |
| Support dates | Warn 60 days before the NixOS release ends (26.11: 30 June 2027) |
| Clean up | Show store size; run garbage collection after confirming what is kept |
| Share | Export or import a profile (with payload) as a zip |

## 7. HTTP interface

| Method and path | Purpose |
|---|---|
| `GET /api/state` | profile, release, lock date, warnings |
| `PUT /api/profile` | save the profile |
| `POST /api/payload?name=` | upload a program |
| `DELETE /api/payload?name=` | remove it |
| `POST /api/plugins?name=&file=` | upload a plug-in installer |
| `POST /api/plugins/remove` | remove some |
| `POST /api/plugins/change` | set `firstStart`, `target` or `switches` for some |
| `POST /api/folders?name=` | upload a VST folder: a line of JSON with paths and sizes, then the files |
| `POST /api/folders/remove` | remove some |
| `POST /api/folders/change` | set `target` for some |
| `GET /api/packages?q=` | package search |
| `POST /api/check` | evaluate without building |
| `POST /api/export` | start the export |
| `GET /api/job` | step, log tail, result |
| `POST /api/job/cancel` | cancel |
| `POST /api/update` | prepare a candidate lock |
| `GET /api/history` | builds and commits |
| `PUT /api/custom`, `POST /api/custom/allow` | the person's own NixOS settings |
| `POST /api/compat/fix` | repair settings that do not go together: `{"fixes": [{"id", "fix"}]}`, from `compat` in the state or the job |
| `POST /api/compat/look` | what saving these changes would switch off, and what it would ask; writes nothing |
| `POST /api/compat/undo`, `seen` | put back what the builder switched off, or take the message away: `{"id"}`, from `switched` in the state |
| `POST /api/reset` | the default settings; those of now go into the history |
| `POST /api/profiles/save`, `open`, `rename`, `delete` | saved profiles |

## 8. Safety

- Bind to `127.0.0.1`; reject requests whose `Origin` or `Host` is not that address.
- Run programs with argument lists, never a shell string.
- Accept payload names matching `[A-Za-z0-9._-]+` only; reject paths and links.
- Limit upload size; never run an uploaded file on the host.
- Say plainly that **everything in the ISO can be read by whoever has it**: no passwords or keys in `payload/` or the profile.
- Before export, remind the user that proprietary programs and Windows installers usually may not be redistributed.

## 9. Messages for common failures

| Nix says | Tell the user |
|---|---|
| `path … does not exist` for a payload file | The file is not tracked by git or was removed |
| `profile.json: unknown key(s)` | Which key is misspelled |
| `profile.json: no package named X` | Search for the right name |
| `error: unused option` (kernel) | A kernel option cannot be set in this configuration |
| `No space left on device` | How much the store uses; offer clean-up |

## 10. Build order

| Milestone | Contents | Done when |
|---|---|---|
| M1 | Read and save the profile; check; export without test | A changed accent colour appears in an exported ISO |
| M2 | Payload upload, app list, package search | A dropped `.exe` appears in the Start menu |
| M3 | Boot test inside export, screenshots, record file | A deliberately broken profile is blocked with a clear message |
| M4 | Update with diff, history, restore, clean-up | An update can be tried and discarded without trace |
| M5 | New keys: wallpaper, pinned apps, locale | Each has a module, a schema check and a test |

Unit tests use a temporary project folder and a fake `nix` command, so they run in seconds; one end-to-end test per release runs a real export.
