# Hardware checklist

Only a real computer can answer these. Copy the table for each computer into `docs/hardware.md`, fill in the last two columns, and save the Latency Checker's report (`~/latency-reports/`) beside it. Test at least one recent PC and one that is more than ten years old.

**Before you start:** save the BitLocker recovery key, turn Secure Boot off, and use a computer whose disk you can lose for part C.

Computer: ______  Processor: ______  Graphics: ______  Starts through: UEFI / BIOS  ISO file and checksum: ______

## A. Starting and devices (live, nothing is installed)

| # | Do this | Good when | Result | Note |
|:-:|---|---|:-:|---|
| A1 | Start from the stick | your logo, then the desktop | | |
| A2 | Look at the screen settings | the screen's own resolution and refresh rate | | |
| A3 | Play a sound on the built-in card | heard on the right output | | |
| A4 | Connect by cable, then by Wi-Fi | a web page opens | | |
| A5 | Pair a Bluetooth device | it connects | | |
| A6 | Try every USB port with a mouse | it works in each | | |
| A7 | `systemctl --failed` | "0 loaded units listed" | | |
| A8 | `sudo dmesg --level=err,warn \| grep -i firmware` | no missing firmware for a device you use | | |

## B. Audio

| # | Do this | Good when | Result | Note |
|:-:|---|---|:-:|---|
| B1 | Plug in the audio interface; `aplay -l` and `arecord -l` | it is in both lists | | |
| B2 | Latency Checker for 60 seconds with your heaviest project playing | "OK" at a 128-frame buffer | | |
| B3 | In Ardour, record and play 8 tracks for 30 minutes at 128 frames, 48 kHz | no dropouts in `pw-top` (ERR) | | |
| B4 | The same at 64 frames | note the number of dropouts | | |
| B5 | A cable from output to input; `jack_iodelay` (through `pw-jack`) | write down the round trip in ms | | |
| B6 | `sudo cyclictest -m -p 90 -i 200 -h 1000 -D 30m -q`, with a project playing | worst under 500 µs (goal) | | |
| B7 | B6 on an ISO with `"kernel": "realtime"` | worst under 100 µs (goal) | | |
| B8 | A PCI or FireWire interface, if you have one: B1 and B3 | as above | | |
| B9 | An ISO with `"server": "jack2"`: B3 | no dropouts | | |
| B10 | Leave it alone for an hour, then play | sound starts at once, without a click | | |
| B11 | Only when B2, B3 or B10 fail: one setting of "My sound card" at a time, then the same test | write down which setting helped | | |
| B12 | With `soundCard.match` set: `wpctl status -n` and `wpctl inspect NUMBER` | the settings are on that card, and not on others | | |
| B13 | Two computers with "Sound to other computers", on a cable | what one plays into that output is heard on the other | | |

## C. Installed on a disk (erases that disk)

| # | Do this | Good when | Result | Note |
|:-:|---|---|:-:|---|
| C1 | **Install DAW-OS** from the menu | restarts from the disk, your password works | | |
| C2 | B2 and B3 again | the same or better | | |
| C3 | Close the lid or choose Sleep, then wake it | screen, sound and network come back | | |
| C4 | Add a package in `/etc/nixos/profile.json` and rebuild | the program is there | | |
| C5 | Restart and choose the older version in the start menu | the program is gone | | |
| C6 | Watch the temperature in a long session (System Monitor) | stays within the processor's limits; the default never lets it sleep deeply | | |

## D. Programs

| # | Do this | Good when | Result | Note |
|:-:|---|---|:-:|---|
| D1 | REAPER for Linux: open a project, record | works, the tray shows DAW mode | | |
| D2 | One Windows DAW you own, with WineASIO at 128 frames | plays for 30 minutes | | |
| D3 | One Windows VST plug-in through yabridge | opens in the DAW and keeps its settings | | |

## E. The builder on Windows 11

| # | Do this | Good when | Result | Note |
|:-:|---|---|:-:|---|
| E1 | Double-click *Install ISO DAW Builder.cmd* | it explains each step and finishes | | |
| E2 | Start it from the Start menu | the page opens | | |
| E3 | Add a package, set the buffer to 256, export with the start test on | the report says passed; ISO and record are in the folder | | |
| E4 | Close the page during the build and open it again | progress is still shown | | |
| E5 | Start a PC from that ISO | the package is there, `pw-metadata -n settings` says 256 | | |
| E6 | Uninstall, and say no to removing your files | the shortcuts are gone, your files are not | | |
