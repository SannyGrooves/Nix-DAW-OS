#!/usr/bin/env python3
"""Start the ISO from a virtual USB stick, make it keep files, and see them after a restart.

    python3 tests/keep_test.py NAME.iso --ovmf DIR [--firmware bios] [--out DIR]

The ISO needs "live": {"persistence": true}. Uses the Python standard library and tests/smoke.py.
"""
import argparse
import os
import shutil
import sys
import tempfile
import time

from install_test import Machine


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("iso")
    parser.add_argument("--ovmf", required=True)
    parser.add_argument("--qemu", default="qemu-system-x86_64")
    parser.add_argument("--firmware", choices=("uefi", "bios"), default="uefi")
    parser.add_argument("--memory", default="4096")
    parser.add_argument("--out", default="test-output")
    args = parser.parse_args()
    os.makedirs(args.out, exist_ok=True)
    work = tempfile.mkdtemp(prefix="nixdaw-keep-")
    args.stick, failed, machine = os.path.join(work, "stick.raw"), 0, None

    def check(name, ok, detail=""):
        nonlocal failed
        failed += not ok
        print(f"[{'PASS' if ok else 'FAIL'}] {name}" + (f": {detail}" if detail else ""), flush=True)

    def start(name):
        started = Machine(args, work, name, False)
        started.serial.read_until(r"nixos@[\w-]+:", 300 * started.slow)
        started.quiet()
        return started

    try:
        shutil.copyfile(args.iso, args.stick)
        os.chmod(args.stick, 0o644)
        with open(args.stick, "rb+") as file:
            iso = os.path.getsize(args.iso)
            file.truncate(iso + 6 * 1024 ** 3)
        shutil.copy(os.path.join(args.ovmf, "FV/OVMF_VARS.fd"), f"{work}/vars.fd")
        os.chmod(f"{work}/vars.fd", 0o644)

        machine = start("first")
        _, out = machine.sh("findmnt -no SOURCE /iso; findmnt -no SOURCE /home || echo none; systemctl --failed --no-legend")
        check("starts from a stick, and without the extra part nothing fails", out.split()[-1:] == ["none"], " ".join(out.split()))
        machine.sh("mkdir -p ~/Music; echo song > ~/Music/first.txt")
        status, out = machine.sh("echo wrong | sudo daw-os-keep")
        check("another name than that of the stick changes nothing", status == 1 and "Nothing was changed" in out, " ".join(out.split())[-150:])
        status, out = machine.sh("echo sda | sudo daw-os-keep", 300)
        check("makes room on the stick", status == 0 and "Done." in out, " ".join(out.split())[-300:])
        status, out = machine.sh("echo sda | sudo daw-os-keep")
        check("a second time is refused", status == 1 and "already" in out, " ".join(out.split())[-100:])
        machine.off()

        machine = start("second")
        _, out = machine.sh("findmnt -no SOURCE,FSTYPE /home; cat ~/Music/first.txt; stat -c %U ~")
        check("the files are there after a restart", out.split() == ["/dev/sda3", "ext4", "song", "nixos"], " ".join(out.split()))
        _, out = machine.sh("for i in $(seq 1 60); do pgrep -u nixos 'xfce4-panel|gnome-shell|plasmashell' > /dev/null && echo desktop && break; sleep 3; done; systemctl --failed --no-legend", 300)
        check("the desktop starts with them, and nothing fails", out.split() == ["desktop"], " ".join(out.split()))
        machine.sh("echo second > ~/Music/second.txt; sync")
        time.sleep(2)
        machine.kill()  # as when someone pulls the plug

        machine = start("third")
        _, out = machine.sh("cat ~/Music/second.txt")
        check("also after the plug was pulled", out.split() == ["second"], out.strip())
        machine.off()
        with open(args.iso, "rb") as one, open(args.stick, "rb") as two:
            first, now = one.read(512), two.read(512)
            same = first[:478] + first[494:] == now[:478] + now[494:]
            while same and (chunk := one.read(1 << 20)):
                same = chunk == two.read(len(chunk))
        check("the ISO on the stick is the same, but for one line of its table", same)
    except (TimeoutError, RuntimeError, OSError) as problem:
        check("test ran to the end", False, problem)
    finally:
        if machine and machine.process.poll() is None:
            machine.kill()
        shutil.rmtree(work, ignore_errors=True)
    print(f"{failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
