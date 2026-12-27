#!/usr/bin/env python3
"""Start a disk image of hosts/image.nix, choose a password, and start it again.

    python3 tests/image_test.py NAME.img|NAME.vhdx|NAME.ova --ovmf DIR [--out DIR]

The image itself does not change. Uses the Python standard library and tests/smoke.py.
"""
import argparse
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time

import install_test
from install_test import Machine

FORMATS = {".img": "raw", ".vhdx": "vhdx", ".vmdk": "vmdk"}
FIRST, SECOND = list("geluid"), list("muziek")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("image")
    parser.add_argument("--ovmf", required=True)
    parser.add_argument("--qemu", default="qemu-system-x86_64", help="qemu-img must be next to it")
    parser.add_argument("--memory", default="4096")
    parser.add_argument("--out", default="test-output")
    args = parser.parse_args()
    os.makedirs(args.out, exist_ok=True)
    work = tempfile.mkdtemp(prefix="nixdaw-image-")
    install_test.USER, install_test.PASSWORD = "studio", "".join(SECOND)
    failed, machine = 0, None

    def check(name, ok, detail=""):
        nonlocal failed
        failed += not ok
        print(f"[{'PASS' if ok else 'FAIL'}] {name}" + (f": {detail}" if detail else ""), flush=True)

    try:
        disk = os.path.abspath(args.image)
        args.firmware = "bios" if disk.endswith(".ova") else "uefi"
        if disk.endswith(".ova"):
            with tarfile.open(disk) as file:
                name = next(n for n in file.getnames() if n.endswith(".vmdk"))
                file.extract(name, work, filter="data")
            disk = os.path.join(work, name)
        image_tool = os.path.join(os.path.dirname(args.qemu), "qemu-img") if os.path.dirname(args.qemu) else "qemu-img"
        subprocess.run([image_tool, "create", "-q", "-f", "qcow2", "-F", FORMATS[os.path.splitext(disk)[1]], "-b", disk, f"{work}/disk.qcow2", "80G"], check=True)
        shutil.copy(os.path.join(args.ovmf, "FV/OVMF_VARS.fd"), f"{work}/vars.fd")
        os.chmod(f"{work}/vars.fd", 0o644)

        machine = Machine(args, work, "first", False)
        try:
            machine.serial.read_until(r"login: ", 150 * machine.slow)
            waits = False
        except TimeoutError:
            waits = True
        machine.qmp.screenshot(os.path.join(args.out, "choose-password.png"))
        check("nobody can sign in before there is a password", waits)
        for keys in (FIRST, SECOND, SECOND, SECOND):  # the first time, the two are not the same
            machine.type_secret(keys)
            time.sleep(3 * machine.slow)
        machine.login()
        check("the chosen password works, and not the one that was typed wrong", True)
        _, out = machine.sh("df --output=size -BG / | tail -1; test -d /sys/firmware/efi && echo uefi || echo bios")
        size, firmware = out.split()[-2:]
        check("uses the whole disk", int(size.rstrip("G")) > 70, size)
        check("starts with the firmware it is for", firmware == args.firmware, firmware)

        def sudo(command, timeout=60):
            return machine.sh(f"echo '{install_test.PASSWORD}' | sudo -S -p '' sh -c \"{command}\"", timeout)

        _, out = machine.sh("for i in $(seq 1 60); do systemctl is-active display-manager plasmalogin 2>/dev/null | grep -qx active && break; sleep 3; done; systemctl is-active graphical.target", 300)
        check("reaches the sign-in screen", "active" in out.split(), " ".join(out.split()))
        time.sleep(15 * machine.slow)
        machine.qmp.screenshot(os.path.join(args.out, "sign-in.png"))
        _, out = machine.sh("systemctl --failed --no-legend")
        check("no failed services", not out.strip(), " ".join(out.split()))
        status, out = sudo("git -C /etc/nixos status --short; nix --extra-experimental-features 'nix-command flakes' eval --raw /etc/nixos#nixosConfigurations.installed.config.system.build.toplevel.drvPath", 900)
        check("the settings are in /etc/nixos, and a new version can be made of them", status == 0 and out.strip().endswith(".drv"), " ".join(out.split())[-300:])
        check("shuts down", machine.off())

        machine = Machine(args, work, "second", False)
        machine.login()
        check("the next start does not ask again", True)
        _, out = machine.sh("systemctl --failed --no-legend")
        check("and nothing fails then", not out.strip(), " ".join(out.split()))
        machine.off()
    except (TimeoutError, RuntimeError, OSError, subprocess.CalledProcessError) as problem:
        check("test ran to the end", False, problem)
        try:
            machine.qmp.screenshot(os.path.join(args.out, "failure.png"))
        except (OSError, AttributeError):
            pass
    finally:
        if machine and machine.process.poll() is None:
            machine.kill()
        shutil.rmtree(work, ignore_errors=True)
    print(f"{failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
