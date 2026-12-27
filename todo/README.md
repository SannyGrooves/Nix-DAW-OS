# DAW-OS: what is done, how it is built, what is left

Each file has three parts: **Done**, **How it is built** and **To do**. Tick a box when the line under "To do" has been checked, not only written. The history is in [report.md](../report.md).

## Status

| Area | State | File |
| --- | --- | --- |
| Build and ISO | works in an emulator | [01](01-build-and-iso.md) |
| Kernel and latency | settings in place, not measured on hardware | [02](02-kernel-and-latency.md) |
| Audio and DAWs | tested with stand-ins only | [03](03-audio-and-daws.md) |
| Windows programs and SDK | basic programs run | [04](04-windows-and-sdk.md) |
| Desktop | Windows 11 layout, basic | [05](05-desktop.md) |
| Branding and export tool | branding works; the tool is a first part | [06](06-branding-and-studio.md) |
| Install, updates, hardware | mostly not done | [07](07-install-and-hardware.md) |
| Windows NT layer | design only | [08](08-nt-layer.md) |
| Testing | automated in an emulator | [09](09-testing.md) |
| Repository and release | published under GPL 3 or later; no releases | [10](10-repository-and-release.md) |
| The design plan, phase by phase | mostly open | [11](11-design-plan.md) |
| Not possible or not compatible | list, with what would fix it | [incompatible-need-fix.md](incompatible-need-fix.md) |

## Test form

Fill in what works and what does not, on [Excel](daw-os-test-form.xlsx) or on [PDF](daw-os-test-form.pdf): 58 tests, of which 24 are marked First. Use one copy for each PC. This repository is public, so send the filled-in form in the project chat and do not commit it here.

## Do these next

This order is a suggestion. Each step tells you something the later ones depend on.

1. [ ] Boot the ISO from a USB stick on a real PC ([07](07-install-and-hardware.md)).
2. [ ] Plug in your audio interface, run REAPER, and measure latency ([02](02-kernel-and-latency.md), [03](03-audio-and-daws.md)).
3. [x] Choose a licence ([10](10-repository-and-release.md)).
4. [ ] Decide which line to continue: `nixdaw/`, or the code in `docs/` ([11](11-design-plan.md)).
5. [ ] Fix the small errors in the guides and `studio.sh` ([10](10-repository-and-release.md)).
6. [ ] Try a disk install in a virtual machine ([07](07-install-and-hardware.md)).

## How the whole thing is built

```
nixdaw/profile.json          what you choose
        |
lib/profile.nix              checks it, fills in defaults
        |
flake.nix  -->  modules/  +  pkgs/          what the system contains
        |
hosts/iso.nix | test.nix | installed.nix    what kind of system
        |
scripts/build-iso.sh  or the export tool    ISO + SHA-256
        |
scripts/test-iso.sh                         boots it in QEMU and checks it
```

Everything runs from `nixdaw/`. You need Nix with flakes, on Linux or in Ubuntu under WSL ([set-up guide](../nixdaw/docs/01-setup-windows11.md)).

```bash
scripts/studio.sh        # brand and export in the browser
scripts/build-iso.sh     # ISO into ./dist
scripts/test-iso.sh      # build the test ISO and boot it
```
