# 5. Impossible SDK

The SDK is a kit for writing programs for Impossible OS. What it produces today is an ordinary 64-bit **Windows** `.exe` with no C runtime, so you develop and check programs on Windows while the OS catches up.

## Set up and build

```bash
cd ~/impossible/ImpossibleSDK
python3 --version                  # needs 3.12 or newer; Ubuntu 24.04 has 3.12
python3 tools/bootstrap.py         # downloads the pinned compiler, CMake, Ninja
python3 tools/build.py --no-test   # builds the libraries and samples
```

The downloaded tools go to `~/.cache/impossible-sdk`. The build took under 4 minutes on 2 cores. The programs are in `build/linux/`. The folder name means "built on Linux"; they are still Windows programs.

## Run a program

From WSL, Windows can start them directly:

```bash
./build/linux/hello-console.exe
```

This was not tried for these guides. If WSL reports `UtilAcceptVsock ... accept4 failed`, the SDK's install guide (`docs/guide/install.md`) gives the fix.

## Tests

| Command | Use |
| --- | --- |
| `python3 tools/build.py` | Build and test. Tests that start programs are skipped on plain Linux |
| `python3 tools/build.py --tests test_studio` | Only the named test modules |
| `python3 tools/prove.py .` | From WSL, run the tests with Windows' own Python |

The full suite is long: the fork's notes record 112 minutes on a Windows desktop. `prove.py` needs Python 3.12 or newer installed on Windows and reachable as `python.exe`, and a clean (committed) tree. The SDK tests were not run for these guides.

## Write your own program

```bash
cd ~/impossible/ImpossibleSDK
python3 tools/new_app.py ../Hello --label "Hello" --tier 0 \
        --license ../impossible-os/LICENSE
python3 tools/app_build.py ../Hello
```

- The folder name must be letters and digits, starting with a capital.
- `--license` needs a copy of the GPL-3.0 license; the OS repository has one.
- The new program is its own Git repository. `sdk.json` records which SDK commit it uses, and `app.json` records its tier.
- The result is `../Hello/build/linux/Hello.exe`.
- For a window program, add `--window` and use tier 1 or higher (not tried here).

## The rules a program must follow

A program declares a **tier**. It may use only the Windows functions listed for that tier and below, in `abi/tiers.json`. The build checks this and fails otherwise.

| Tier | Adds | SDK code exists |
| --- | --- | --- |
| 0 | Console, files, memory, threads | Yes |
| 1 | Windows, input, drawing to screen | Yes |
| 2 | Clipboard, drag and drop, starting programs | Clipboard only |
| 3 | Sound | No |
| 4 | Network | No |
| 5 | Other windows, devices | A few run-time lookups |
| 6 | GPU (Direct3D 11) | Yes |

- Use the SDK's headers in `include/impossible/`. A direct Windows call fails to link with `undefined symbol`.
- The language is freestanding C23, with optional C++23.
- The interface library (`ui/`) and shared parts (`parts/`) are compiled with floating point switched off.

## Repository map

| Folder | Holds |
| --- | --- |
| `include/impossible/` | Public headers |
| `src/` | The only layer that calls Windows |
| `ui/` | Impossible UI: controls, layout, text, drawing |
| `parts/` | Images, compression, Unicode, C++ runtime |
| `samples/` | Console, window, gallery and C++ examples |
| `abi/`, `cmake/`, `tools/` | The rules, build logic and tooling |

Next: [06-run-sdk-programs-on-the-os.md](06-run-sdk-programs-on-the-os.md)
