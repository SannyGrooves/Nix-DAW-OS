# What changed in development-prompt.md

Date: 22 December 2026. Compared with the version in commit `d2c6118`.

## Why

The earlier prompt described the builder app only. It said nothing about what the exported system needs before people can rely on it. I read the code, evaluated the live and installed systems, and ran the unit tests (31 and 49 passed). The gaps are now listed as release requirements with a milestone for each.

## Conclusion of the analysis

DAW-OS is a good working version, but not ready for production. The largest gaps, in order of risk:

1. **Nothing has run on a real PC**, with a real audio interface or a real DAW.
2. **There is no tested way to install it to a disk**, or to come back from a failed update.
3. **An export is not tested.** The app copies the ISO without starting it.
4. **The live image runs an SSH server** with port 22 open.
5. **An installed system lacks firmware and processor microcode**, so some Wi-Fi cards and interfaces would not work.
6. **Your audio list was only partly met:** maximum performance, limited processor sleep and interrupt priorities worked only while a DAW ran; USB suspend, codecs and a real JACK server were missing.
7. **No signature, no licence list, no licence and no automatic tests.**

## Added

| Added | Where |
| --- | --- |
| The image itself is part of the task, not only the app | Your task |
| 27 release requirements, each with the state found and a level | Release requirements |
| Known problems 5 to 8: SSH, missing firmware, line endings, no CI | Known problems |
| Rules for `build/`, line endings and erasing disks | Rules that do not change |
| A table with the state of every milestone | Milestones |
| Milestone 0: foundations | Milestones |
| Milestone 6: power, C-states, USB, JACK, codecs, firmware, upkeep | Milestones |
| Milestone 7: ISO DAW Builder with a Windows installer, in `build/` | Milestones |
| Milestone 8: install to disk, and return after a failed update | Milestones |
| Milestone 9: signed release with a package and licence list | Milestones |
| Milestone 10: real hardware, with measurable goals | Milestones |
| When DAW-OS may be called production ready | End |
| Two questions: who receives the ISO, and what hardware is there | Ask the person early |

## Adjusted

| Before | Now |
| --- | --- |
| `development-prompt-daw-os.md` was not part of the task | Its audio, performance and hardware requirements apply |
| Open whether `nixdaw/` or the older design continues | `nixdaw/` continues; the NT layer is not in version 1 |
| "Do milestone 1" | "Do the first milestone that is not done" |

Milestones 1 to 5 keep their text and numbers.

## Decided by me, easy to change

- `tuning.power` is `maximum` by default, because you asked for maximum performance, no C-states and no USB suspend. It uses more power. `automatic` suits a laptop.
- C-states are limited to C1, not removed. Removing them (`idlePolling`) makes the processor hot and can lower its turbo speed.
- PipeWire stays the default sound server, because with `jack2` ordinary desktop programs have no sound.

## After carrying it out

The prompt was carried out on the same day. The milestone table in `development-prompt.md` has the state. What changed in the plan while working:

| Found while testing | Done |
| --- | --- |
| The build is silent for a long time while it packs the ISO, so it looks stuck | A progress bar with percentage, size and time left, in the builder and in `nix build` |
| The service that saves sound levels failed on sound cards it does not know | Repaired in `modules/audio.nix` |
| The Latency Checker icon stayed away when the desktop started slowly | It now waits for the system tray |
| The boot test called the desktop ready before anything was on the screen | It now looks at the screen itself |
| The disk installer could not find the NixOS source, and could not set the password | Both repaired; the ISO carries the source |
| A failed update did not restart by itself | An emergency stop during a new version's first starts now restarts the PC |

Still open: your choice of licence, one run of the builder on Windows 11, the realtime kernel, and everything in `nixdaw/docs/hardware-checklist.md`.
