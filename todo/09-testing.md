# Testing

## Done

| Test | Latest result |
| --- | --- |
| Tool and build script unit tests | 31 passed |
| DAW mode and Latency Checker unit tests | 49 passed |
| Tray icon tests | 5 passed |
| Boot test of the branded test ISO | 57 passed, 0 failed |

## How it is built

| Test | File | What it does |
| --- | --- | --- |
| Boot test | `nixdaw/tests/smoke.py` | boots the test ISO in QEMU, runs checks over the serial console, takes screenshots |
| Boot screens | `nixdaw/tests/boot-screens.py` | screenshots of the boot menu and start-up screen |
| Stand-in DAW | `nixdaw/tests/asio-probe/` | a small Windows ASIO program that counts audio buffers |
| DAW mode | `nixdaw/pkgs/nixdaw-tuning/tests/` | runs against a fake file tree; also runs during every build |
| Tool | `nixdaw/tools/studio/tests/` | temporary project folder and a fake `nix` |
| Tray icon | `nixdaw/pkgs/latency-tray/test_tray.py` | runs the built program against made-up counters and reports; runs during every build |

Run from `nixdaw/`:

```bash
python3 -m unittest discover -s tools/studio/tests
(cd pkgs/nixdaw-tuning && python3 -m unittest discover -s tests)
scripts/test-iso.sh
```

The boot test needs about 6 GB of free memory. Do not build anything else beside it on a machine with 8 GB or less: in one run the system killed the emulator for lack of memory. `tests/smoke.py --keep` leaves the machine running and prints its control socket, for looking at it by hand. Without `/dev/kvm` it is slow: the desktop can take 5 to 12 minutes to appear. One start-up timeout caused by that slowness is ignored.

## To do

- [ ] Run these on every push with GitHub Actions. There is no automation now.
- [ ] Boot the BIOS path to the desktop.
- [ ] Put the SDK samples back into the boot test. The last run did not include them.
- [ ] Test with 1, 2 and 4 processors, and 4 and 8 GB of memory.
- [ ] A hardware checklist for what no emulator can show: sound, latency, graphics, sleep, USB.
- [ ] Test installing and updating (see [07](07-install-and-hardware.md)).
