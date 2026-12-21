# Roadmap

Each milestone ends with a check that a command or a person can repeat. Sizes are rough: S is days, M is weeks, L is a month or more for one developer.

| # | Milestone | Size | Needs |
| :-: | --- | :-: | --- |
| 1 | Repository and small ISO | S | |
| 2 | Desktop ISO on real hardware | S | 1 |
| 3 | SDK programs as a gate | S | 1 |
| 4 | Windows 11 theme on Plasma | M | 2 |
| 5 | Graphical ISO builder | M | 2 |
| 6 | NT layer: objects, security, notifications, EIF | L | 1 |
| 7 | Installer, updates, Secure Boot | M | 2 |
| 8 | ALPC and shared registry | L | 6 |
| 9 | Own shell with Impossible UI | L | 4 |

Milestones 4 to 7 can run side by side.

## 1. Repository and small ISO

Create the files from the documents, with `desktop` set to `false` and `packages` empty. Run the module check on every push.

**Done when** the ISO boots in QEMU and `imp-selftest` prints `ok`.

## 2. Desktop ISO on real hardware

Build the default profile and write it to USB.

**Done when** two different computers reach Plasma with working graphics, sound, network and sleep, and a 128-frame buffer runs for 30 minutes in Ardour without a dropout.

## 3. SDK programs as a gate

Build the [compatibility gate](04-sdk-programs.md#compatibility-gate) and test starting programs through `binfmt_misc`.

**Done when** removing one function from Wine's list makes the check fail, and `hello-console.exe` and `selftest.exe` pass in the virtual machine.

## 4. Windows 11 theme on Plasma

Write the theme generator, then the launcher, quick settings and snap flyout.

**Done when** the taskbar, title bars and menus match the design at three scales, and changing one value in `tokens.json` changes every output.

## 5. Graphical ISO builder

Build version 1 of [features.md](../features.md).

**Done when** someone who has not read these documents makes a bootable ISO with one added package.

## 6. NT layer

Order: `imp_ob` without names, `imp_se` with `SeAccessCheck`, names, `imp_knf`, `eif-run`.

**Done when** an EIF program creates a named event that a second process opens, a low-integrity process is refused, and 24 hours of syzkaller in the `debug` flavour find nothing open.

## 7. Installer, updates, Secure Boot

**Done when** an installed system survives a deliberately broken update by booting the previous generation, and boots with Secure Boot on while loading `impossible.ko`.

## 8. ALPC and shared registry

**Done when** `impd` serves one key to an EIF program, the desktop and a Wine program, and killing it at any moment loses no saved value.

## 9. Own shell

Order: taskbar, quick settings, menus, Start.

**Done when** each surface passes the [acceptance list](05-desktop.md#acceptance). Each surface ships by itself.

## Risks

| Risk | Answer |
| --- | --- |
| The kernel part repeats what Wine does and helps nobody | Milestone 6 must show an EIF or desktop use first. If it cannot, stop at notifications |
| Kernel faults and security holes | Small module, group-only device, debug flavour, fuzzing |
| GPL-3.0 code ends up in the module | Review every module change for its origin; ask rizonesoft for permission early |
| Nix-DAW moves too fast | Pin published commits; use 26.11 for a stable edition |
| Wayland blocks tier 5 functions | List them as gaps. Do not weaken Wayland for them |
| Too much for one person | Milestones 1 to 5 are a useful product without any later one |

## Open questions

1. **Is audio production the purpose of DAW-OS?** These documents assume so from the name. If not, remove `audio.nix`, the real-time flavour and the audio packages.
2. **Stable or newest?** The documents use Nix-DAW as it is, which is the development version 27.05.
3. **Will others receive the ISO?** That decides how strict licences, signing and the name must be.
