#!/usr/bin/env python3
"""Make room on the USB stick this system runs from, so that your files stay between starts.

The ISO takes only the first part of a stick. This adds one partition behind it, for /home.
"""
import os
import re
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

LABEL = "daw-os-keep"
SECTOR = 512
MIB = 1024 ** 2 // SECTOR
SMALLEST = 1024 * MIB  # 1 GiB
TABLE, ENTRY = 446, 16  # where the four partitions are in the first sector of a disk, and their length


class Stop(Exception):
    pass


def run(argv):
    print("  " + " ".join(map(str, argv)), flush=True)
    if subprocess.run([str(a) for a in argv]).returncode != 0:
        raise Stop(f"{argv[0]} failed. The lines above say why.")


def read(argv):
    return subprocess.run(argv, capture_output=True, text=True).stdout.strip()


def entries(sector):
    """The four partitions in the first sector: (kind, first sector, number of sectors)."""
    if len(sector) != SECTOR or sector[510:] != b"\x55\xaa":
        raise Stop("This stick has no partition table that DAW-OS knows. Write the ISO to it again.")
    found = []
    for number in range(4):
        entry = sector[TABLE + number * ENTRY:][:ENTRY]
        found.append((entry[4], *struct.unpack("<II", entry[8:])))
    return found


def with_room(sector, sectors):
    """The first sector with a third partition behind the ISO, and where that is.

    Written by hand: the table of an ISO has overlapping partitions, which partition programs
    want to repair. Only the 16 empty bytes of the third entry change."""
    table = entries(sector)
    if any(table[2]) or any(table[3]):
        raise Stop("There is something behind the ISO on this stick already.")
    if table[0][1] != 0 or table[0][2] == 0 or 0xEE in (kind for kind, _, _ in table):
        raise Stop("This is not a stick with a DAW-OS ISO on it, written byte by byte.")
    end = max(start + size for _, start, size in table)
    first = -(-end // MIB) * MIB
    size = min((sectors - first) // MIB * MIB, 2 ** 32 - MIB)
    if size < SMALLEST:
        raise Stop("There is no room behind the ISO: at least 1 GB is needed. Use a larger stick.")
    # The two old addresses in "cylinders" say: too large for this, use the numbers behind them.
    entry = b"\x00\xfe\xff\xff\x83\xfe\xff\xff" + struct.pack("<II", first, size)
    at = TABLE + 2 * ENTRY
    return sector[:at] + entry + sector[at + ENTRY:], first, size


def stick():
    source = read(["findmnt", "--noheadings", "--output", "SOURCE", "/iso"])
    if not source.startswith("/dev/"):
        raise Stop("The ISO is not on a stick: it was copied to memory. Start again with the normal entry of the start menu.")
    disk = read(["lsblk", "--noheadings", "--output", "PKNAME", source]).split("\n")[0].strip() or os.path.basename(source)
    if not re.fullmatch(r"[a-z0-9]+", disk) or re.match(r"(sr|loop|ram|zram|dm)", disk):
        raise Stop("This system runs from a disc or a virtual one, not from a USB stick.")
    if Path(f"/sys/block/{disk}/ro").read_text().strip() != "0":
        raise Stop("The stick cannot be written. Some have a small switch for that.")
    return disk


def make():
    if os.path.exists(f"/dev/disk/by-label/{LABEL}"):
        raise Stop("This stick keeps your files already.")
    disk = stick()
    device = f"/dev/{disk}"
    sectors = int(Path(f"/sys/block/{disk}/size").read_text())
    with open(device, "rb") as file:
        before = file.read(SECTOR)
    after, first, size = with_room(before, sectors)
    model = " ".join(read(["lsblk", "--noheadings", "--nodeps", "--output", "MODEL", device]).split()) or "unknown model"
    print(f"\nThe stick {disk}, {model}, has {size * SECTOR / 1024 ** 3:.0f} GiB behind the ISO.")
    print("Your files, settings and passwords of websites will be kept there from the next start on.")
    print("They are NOT encrypted: who finds the stick can read them. Anything that was in that part of the stick is lost.")
    if input(f"Type {disk} to go on, or press Enter to stop: ").strip() != disk:
        raise Stop("Nothing was changed.")
    with open(device, "r+b") as file:
        if file.read(SECTOR) != before:
            raise Stop("The stick has changed in the meantime. Nothing was changed.")
        file.seek(0)
        file.write(after)
        file.flush()
        os.fsync(file.fileno())
    run(["addpart", device, 3, first, size])
    run(["udevadm", "settle"])
    part = f"{device}{'p' if disk[-1].isdigit() else ''}3"
    run(["wipefs", "--all", "--quiet", part])
    run(["mkfs.ext4", "-q", "-L", LABEL, part])
    run(["udevadm", "settle"])
    with tempfile.TemporaryDirectory() as folder, tempfile.TemporaryDirectory() as home:
        run(["mount", "-t", "ext4", part, folder])
        try:
            # Without what is mounted inside it: the file manager has a folder there that even root cannot read.
            run(["mount", "--bind", "/home", home])
            run(["cp", "--archive", f"{home}/.", folder])
            run(["sync"])
        finally:
            subprocess.run(["umount", "--quiet", home])
            subprocess.run(["umount", folder])
    print("\nDone. Restart now: what you save after this, and before the restart, is not kept.")


def main():
    if os.geteuid() != 0:
        print("This needs administrator rights: sudo daw-os-keep", file=sys.stderr)
        return 1
    try:
        make()
    except Stop as reason:
        print(f"\nStopped. {reason}", file=sys.stderr)
        return 1
    except (KeyboardInterrupt, EOFError):
        print("\nStopped.", file=sys.stderr)
        return 130
    return 0


if __name__ == "__main__":
    sys.exit(main())
