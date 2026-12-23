# Features of the DAW-OS ISO builder tool

This is the specification for a graphical tool that edits, builds and maintains the DAW-OS ISO. Its main button is **Export bootable ISO**. The working name is DAW-OS Studio.

Nothing here is built yet. The commands the tool will run are described in [docs/06-iso-builder.md](docs/06-iso-builder.md).

## Purpose

Someone who does not know Nix can choose what an ISO contains, press one button, and get a file that boots. Someone who does know Nix can open the same project in an editor, and neither breaks the other's work.

## Starting point

ISO Studio in the impossible-os repository (`tools/iso-studio/`) already does part of this: a local web page written in Python, with a profile editor, GitHub release search and a build tab. Extend it.

| From ISO Studio | Action |
| --- | --- |
| `profile.json` schema 1 and the `payload/` folder | Keep, with the added `nixos` section |
| Local server bound to `127.0.0.1`, same-origin check | Keep, and add a session token |
| Tabs for apps, GitHub apps, theme, icons, default apps, power, registry | Keep |
| The "takes effect" or "stored" mark beside each setting | Keep; it prevents false promises |
| Building IXFS slots with `make-iso.sh` | Replace with `nix build` |

ISO Studio is GPL-3.0-only, so the tool is too.

## Shape

```
Windows: browser or small app window
             |  http://127.0.0.1:8642
WSL or Linux: studio server (Python)
             |-- profiles/*.json, payload/        read and written
             |-- nix build, nix flake lock        run as separate processes
             |-- git                              one commit per saved change
             '-- QEMU                             test boot
```

| Decision | Choice | Reason |
| --- | --- | --- |
| Interface | Local web page first | Works from Windows with the build in WSL. Can be wrapped as an app later |
| What it edits | `profile.json` and `payload/` only | Hand-written Nix files are never changed by the tool |
| Source of truth | The files in the repository | Closing the tool loses nothing |
| Build engine | The documented commands | An ISO from the tool and one from the command line are identical |

## Priorities

- **Must**: version 1 is not useful without it.
- **Should**: version 1.1.
- **Later**: worth keeping in the design, not started.

## 1. Projects and profiles

| ID | Feature | Priority |
| --- | --- | --- |
| P1 | Create, copy, rename and delete a profile. Deleting asks first and stays recoverable through git | Must |
| P2 | Open a schema 1 profile from ISO Studio | Must |
| P3 | Check every field while typing, and show the error beside the field | Must |
| P4 | Save as a git commit with a readable message | Must |
| P5 | History: see, compare and restore earlier versions | Should |
| P6 | Compare two profiles side by side | Should |
| P7 | Export and import a profile with its payload as one file | Should |
| P8 | Ready-made profiles: Studio (audio), Desktop, Minimal, Rescue | Should |

## 2. Editing the ISO

| ID | Feature | Priority |
| --- | --- | --- |
| E1 | **Packages:** search the pinned Nix-DAW packages, with description, version, licence and download size. Add and remove | Must |
| E2 | **System:** name, language, keyboard, time zone, live user | Must |
| E3 | **Kernel:** choose `cached`, `realtime` or `debug`. State that the last two compile a kernel | Must |
| E4 | **Audio:** sample rate and buffer, with the delay shown in milliseconds | Must |
| E5 | **Desktop:** on or off, dark or light, accent, transparency, glass strength, wallpaper, with a preview | Should |
| E6 | **Windows programs:** add an installer. Detect its type and suggest its silent switches, as ISO Studio does | Should |
| E7 | **GitHub apps:** find a release, choose a file, download it and record its SHA-256 | Should |
| E8 | **Default apps, power, environment variables** | Should |
| E9 | **Registry:** import a `.reg` file or add values by hand | Should |
| E10 | **Drivers and firmware:** Wi-Fi, NVIDIA, audio interfaces | Should |
| E11 | **Branding:** boot menu text, boot image, volume label, file name | Should |
| E12 | **Icons and theme:** glass or dark icons, own icons from a `.zip`, colour schemes, fonts, taskbar | Built |
| E13 | **Own Nix file:** include one extra module per profile, edited as text and checked before saving | Later |
| E14 | **Kernel options and patches** in a guarded expert page | Later |

## 3. Export bootable ISO

The button is visible on every page. Pressing it does the following:

1. **Check.** The profile is valid, enough disk space is free, Nix answers, and the files are saved.
2. **Preview.** Show the download size, what must be compiled, and the expected free space. Warn when a kernel or browser is about to be compiled. The user confirms.
3. **Build.** Show the current step, elapsed time and a readable log. The build continues when the page is closed.
4. **Test.** Boot the ISO in QEMU, wait for the sign-in message and run `imp-selftest`. On by default, can be skipped.
5. **Export.** Copy to the chosen folder, by default `DAW-OS\out`. Write under a temporary name, compare the checksum, then rename.
6. **Report.** Show the file, size, SHA-256, test result, and buttons for "Open folder" and "Write to USB".

| ID | Requirement | Priority |
| --- | --- | --- |
| X1 | The six steps above behind one button | Must |
| X2 | Cancel at any time. No partial ISO is left in the export folder | Must |
| X3 | A failed build shows the failing part and the last useful lines first, with the full log one click away | Must |
| X4 | A file beside the ISO records the profile, the `flake.lock` commit, tool version, date and checksum | Must |
| X5 | An ISO whose boot test failed or was skipped is marked as such in the report and the record | Must |
| X6 | One build at a time. A second request waits in a visible queue | Must |
| X7 | "Rebuild this ISO" from an old record | Should |
| X8 | Other outputs: virtual machine disk, Hyper-V image, raw disk image | Later |

**Definition of a good export:** the file boots through UEFI from both a DVD and a USB stick, and its checksum matches the record.

## 4. Write to USB

| ID | Feature | Priority |
| --- | --- | --- |
| U1 | "Open in Rufus" with instructions to choose DD image mode, on Windows | Must |
| U2 | Own writer that lists removable disks only, with name, size and letter | Later |
| U3 | The own writer never preselects a disk, asks for the disk's name to be typed, and reads the data back afterwards | Later |

Version 1 has no own writer on purpose. Writing to the wrong disk destroys data, and WSL cannot normally reach USB disks.

## 5. Maintaining

| ID | Feature | Priority |
| --- | --- | --- |
| M1 | Show the pinned Nix-DAW commit, its date and whether a newer published one exists | Must |
| M2 | "Update" moves to the newest published commit, never the newest unpublished one, and lists the version changes | Must |
| M3 | Undo an update with one click | Must |
| M4 | Test an update by building and booting before it becomes the default | Should |
| M5 | Library of built ISO files with record, test result and size | Should |
| M6 | Clean up: show what is reclaimable, keep the newest three ISO files, ask before deleting | Should |
| M7 | Known security problems in the included packages | Should |
| M8 | Compare two ISO files: packages added, removed and changed | Should |
| M9 | Build and boot test on a schedule or in GitHub Actions | Later |
| M10 | Sync the Nix-DAW fork with its upstream | Later |

## 6. Testing

| ID | Feature | Priority |
| --- | --- | --- |
| T1 | "Try it": open the last ISO in a QEMU window | Must |
| T2 | Automatic boot test with screenshots kept beside the record | Must |
| T3 | Module self-test and the SDK's `hello-console.exe` and `selftest.exe` inside the ISO | Should |
| T4 | Comparison of the desktop with a reference screenshot | Later |
| T5 | Test on 1, 2 and 4 processors, and with 2, 4 and 8 GB of memory | Later |

The tool says when `/dev/kvm` is missing, because a test then takes minutes instead of seconds.

## 7. First start

| ID | Feature | Priority |
| --- | --- | --- |
| S1 | Check for WSL or Linux, Nix, flakes, disk space, `/dev/kvm` and git. Each failure has a fix in one sentence | Must |
| S2 | Offer to run a fix. Show the exact command first | Should |
| S3 | A sample profile that builds without changes | Must |

## 8. Safety

| ID | Rule | Priority |
| --- | --- | --- |
| R1 | The server listens on `127.0.0.1` only, and every request needs the token from the address the tool opened | Must |
| R2 | Text from a profile never becomes part of a shell command or of Nix code. It is passed as data in `profile.json` | Must |
| R3 | A payload path must stay inside `payload/` | Must |
| R4 | Downloads need HTTPS and a recorded SHA-256. A changed file stops the build | Must |
| R5 | No passwords or keys in a profile. The Nix store is readable by every user of the machine, and everything on the ISO is readable by whoever holds it | Must |
| R6 | A password for an installed system is set during installation, not in the ISO | Must |
| R7 | Show the licence of each package. Warn before exporting an ISO with parts that may not be redistributed | Should |
| R8 | The tool never publishes or pushes anything unless asked | Must |

## 9. Look and use

- Uses the design in [docs/05-desktop.md](docs/05-desktop.md): the same colours, corner radii, type and dark and light themes.
- Navigation on the left: Overview, Packages, System, Kernel, Audio, Desktop, Windows programs, Updates, Library, Settings. The export button stays at the top right.
- Works by keyboard and with a screen reader. Status is never shown by colour alone.
- Every error says what happened and what to do next.
- English first. All text in one file, so that Dutch can follow.

## 10. Profile additions

The `nixos` section holds what ISO Studio does not know. The first six keys work today in `modules/profile.nix`:

| Key | Type | Default |
| --- | --- | --- |
| `kernel` | `cached`, `realtime`, `debug` | `cached` |
| `desktop` | true or false | `true` |
| `quantum` | frames, 16 to 8192 | `128` |
| `packages` | list of package names | empty |
| `timezone` | such as `Europe/Amsterdam` | `UTC` |
| `locale` | such as `nl_NL.UTF-8` | `en_US.UTF-8` |
| `rate` | hertz | to be added, `48000` |
| `keyboard` | layout name | to be added |
| `glass` | `light`, `balanced`, `rich` | to be added, `balanced` |
| `volume_label`, `file_name` | text | to be added |

Unknown keys are kept when the tool saves a file, so an older tool does not destroy a newer profile.

## 11. Server interface

| Request | Purpose |
| --- | --- |
| `GET /api/health` | Results of the first-start checks |
| `GET`, `PUT /api/profiles/<name>` | Read and save. Saving a file that changed meanwhile is refused |
| `POST /api/profiles/<name>/check` | Errors and warnings with their field |
| `POST /api/profiles/<name>/payload` | Upload a file |
| `GET /api/packages?q=` | Search the pinned package set |
| `POST /api/exports` | Start an export and return its number |
| `GET /api/exports/<n>/events` | Progress and log as a stream |
| `DELETE /api/exports/<n>` | Cancel |
| `GET /api/library` | Built ISO files and their records |
| `GET`, `POST /api/updates` | Compare with, or move to, the newest published commit |

## 12. Speed

| Action | Target |
| --- | --- |
| Tool opens | 2 seconds |
| Package search answers | under 0.3 seconds, from an index made once per pinned commit |
| Check of a profile | under 10 seconds |
| Export after a small change, everything cached | under 5 minutes for the desktop ISO |

These are goals. Only the small ISO has been timed: one minute on four cores.

## 13. Not in the tool

- Changing the ISO on a running system. That is a job for the settings of DAW-OS.
- Installing to a disk. The ISO's own installer does that.
- Unpacking an existing ISO and editing its files. The tool always builds from the profile, which is what makes the result repeatable.
- Windows ISO files.

## 14. Build order

| Step | Contains | Done when |
| :-: | --- | --- |
| 1 | S1, P1 to P4, E1 to E4 | A profile made in the tool builds from the command line |
| 2 | X1 to X6, T1, T2 | The button gives an ISO that passed its boot test |
| 3 | M1 to M3, U1, S3 | An update can be made and undone |
| 4 | Everything marked Should | Version 1.1 |

## 15. Acceptance test for version 1

On a Windows 11 computer with WSL and Nix installed:

1. Open the tool. All checks pass or explain themselves.
2. Copy the sample profile, add one package, and choose a buffer of 256 frames.
3. Press **Export bootable ISO** and confirm.
4. Close and reopen the page during the build. Progress is still shown.
5. The report shows a passed boot test, and the ISO is in `DAW-OS\out` with its record.
6. Write it with Rufus and boot a real computer. The package is there and the buffer is 256.
7. Build the same commit on a second machine. The package versions are the same.
