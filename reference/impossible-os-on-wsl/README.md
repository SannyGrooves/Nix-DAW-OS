# Developing Impossible OS on Windows with WSL (Ubuntu)

These guides take you from a Windows PC to building, running, testing and changing Impossible OS, and building programs with Impossible SDK. All Linux commands run inside Ubuntu on WSL.

## Read in this order

| File | What you get |
| --- | --- |
| [01-wsl-setup.md](01-wsl-setup.md) | Ubuntu on Windows, and the two source folders |
| [02-build-and-run.md](02-build-and-run.md) | Build the OS, boot it, make an ISO, fix common problems |
| [03-test-and-debug.md](03-test-and-debug.md) | Tests, debugger, adding code, checks before a commit |
| [04-os-code-map.md](04-os-code-map.md) | Where each part of the OS lives, and its current limits |
| [05-sdk.md](05-sdk.md) | Build the SDK and write a program with it |
| [06-run-sdk-programs-on-the-os.md](06-run-sdk-programs-on-the-os.md) | The first goal that joins the two projects |

## Quick start

After [01-wsl-setup.md](01-wsl-setup.md):

```bash
cd ~/impossible/impossible-os
bash scripts/setup.sh        # install tools and do a clean build
bash scripts/run-qemu.sh     # boot the OS in a window
```

## Where things stand

| Item | State when checked |
| --- | --- |
| OS builds from a fresh clone | Yes |
| OS boots to the desktop and `C:\>` | Yes |
| Full test run | Passed: 98,129 kernel and 17 user-mode tests |
| SDK builds its samples and a new program | Yes |
| SDK programs run on Impossible OS | **Not yet.** See [06](06-run-sdk-programs-on-the-os.md) |

## How these guides were checked

- **Run for real:** the build, boot, test, debug, ISO and SDK build commands, on Ubuntu 24.04 with QEMU 8.2.2, 2 CPU cores and no KVM. That was a Linux machine, **not WSL**.
- That machine's default Python was 3.13. The OS build and boot and the SDK build were repeated with 3.12.3, the version Ubuntu 24.04 ships. The "add a kernel test" steps were followed and the new test ran.
- **Not run:** anything on the Windows side (WSL install, `.wslconfig`, KVM, the QEMU window on your desktop, running `.exe` files). Those steps come from Microsoft and Ubuntu documentation and the repositories' own notes.
- Times in these guides are from that 2-core machine. Yours will differ.

## Versions

| Source | Commit |
| --- | --- |
| [impossible-os](https://github.com/SannyGrooves/impossible-os), `main` | `a910e4378` |
| impossible-os, `claude/sdk-bridge` | `758c6774e` |
| [ImpossibleSDK](https://github.com/SannyGrooves/ImpossibleSDK), `main` | `3ab4f3cf` |

The architecture descriptions come from the two PDF reports, *Impossible OS System Architecture* and *Impossible SDK System Architecture*, dated 21 December 2026. If the code has moved on, trust the code.
