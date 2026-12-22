#!/usr/bin/env python3
"""Screenshots of the boot menus and boot splash, for documentation and to check the branding.

    python3 tests/boot-screens.py NAME.iso --out DIR [--ovmf DIR] [--qemu PATH] [--splash]

With --ovmf the machine boots by UEFI (GRUB), without it by BIOS (isolinux). A key press stops
the menu's countdown. With --splash it then boots on and takes a picture every few seconds.
"""
import argparse
import os
import shutil
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from smoke import Qmp  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("iso")
    ap.add_argument("--out", default="test-output")
    ap.add_argument("--ovmf")
    ap.add_argument("--qemu", default="qemu-system-x86_64")
    ap.add_argument("--splash", action="store_true")
    ap.add_argument("--memory", default="4608")
    ap.add_argument("--seconds", type=int, default=300, help="how long --splash keeps taking pictures")
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)

    tmp = tempfile.mkdtemp(prefix="daw-screens-")
    qmp_path = os.path.join(tmp, "qmp")
    kvm = os.access("/dev/kvm", os.R_OK | os.W_OK)
    name = "uefi" if args.ovmf else "bios"
    qemu = [args.qemu, "-accel", "kvm" if kvm else "tcg,thread=multi", "-cpu", "max", "-smp", "2", "-m", args.memory,
            "-cdrom", args.iso, "-display", "none", "-qmp", f"unix:{qmp_path},server=on,wait=off",
            "-nic", "none", "-serial", "null"]
    if args.ovmf:
        nvram = os.path.join(tmp, "vars.fd")
        shutil.copy(os.path.join(args.ovmf, "FV/OVMF_VARS.fd"), nvram)
        os.chmod(nvram, 0o644)
        qemu += ["-machine", "q35",
                 "-drive", f"if=pflash,format=raw,readonly=on,file={args.ovmf}/FV/OVMF_CODE.fd",
                 "-drive", f"if=pflash,format=raw,file={nvram}",
                 "-vga", "none", "-device", "virtio-vga,xres=1280,yres=800"]
    proc = subprocess.Popen(qemu)
    try:
        while not os.path.exists(qmp_path):
            time.sleep(0.2)
        qmp = Qmp(qmp_path)
        # Press "up" until well after the menu has appeared: any key stops the countdown,
        # and "up" on the first entry changes nothing.
        for _ in range(100 if args.ovmf else 40):
            qmp.keys("up")
            time.sleep(0.5)
        time.sleep(8)
        menu = os.path.join(args.out, f"boot-menu-{name}.png")
        qmp.screenshot(menu)
        print(menu)
        if args.splash:
            qmp.keys("ret")
            for i in range(1, args.seconds // 4 + 1):
                time.sleep(4)
                qmp.screenshot(os.path.join(args.out, f"boot-{name}-{i:02d}.png"))
    finally:
        proc.kill()
        proc.wait()
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
