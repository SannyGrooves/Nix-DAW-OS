#!/usr/bin/env python3
"""Install the ISO on a virtual disk, start from that disk, break an update, see it fall back.

    python3 tests/install_test.py NAME.iso --ovmf DIR [--kind KIND] [--firmware bios] [--cache URL] [--out DIR]

KIND is plain, encrypted, ext4, beside (in the free space of a disk with partitions like those
of Windows; needs an ISO with ntfs in storage.filesystems), everything (encrypted, with swap, snapshots, signing in by itself,
weekly updates and the clock of Windows) or secure (limine and Secure Boot; needs an OVMF with
Secure Boot, .#ovmf-secure).

The new system downloads what the ISO does not hold, so the virtual computer uses this
computer's internet. With --cache it takes everything from that (unsigned) Nix cache.
Only a UEFI system falls back by itself after a failed update; that part is skipped for bios.
Uses the Python standard library and tests/smoke.py.
"""

import argparse
import base64
import json
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
import time

from smoke import Qmp, Serial

USER, PASSWORD, HOST = "jan", "Klank-en-Beeld 42", "studio-pc"
KINDS = {
    "plain": {},
    "encrypted": {"encrypt": "yes", "keyboard": "fr"},
    "ext4": {"layout": "ext4", "swap": 1},
    "everything": {"encrypt": "yes", "keyboard": "us:intl", "swap": 1, "snapshots": True, "autoLogin": True, "autoUpdate": "weekly", "windowsClock": True},
    "beside": {"space": "free"},
    "secure": {"bootLoader": "limine", "secureBoot": True},
}
# The disk's password, and the keys that type it on each keyboard. Most of them have another place on a French one.
SECRET = "azqwm-42"
KEYS = {
    "us:intl": ["a", "z", "q", "w", "m", "minus", "4", "2"],
    "fr": ["q", "w", "a", "z", "semicolon", "6", "shift+4", "shift+2"],
}


# A disk as Windows leaves it, with 57 GiB free. What stands in for its start program is systemd-boot, told to turn the computer off.
WINDOWS = r"""set -e
printf '%s\n' 'label: gpt' 'size=100MiB, type=uefi, name="EFI system partition"' 'size=16MiB, type=E3C9E316-0B5C-4DB8-817D-F92DF00215AE, name="Microsoft reserved partition"' \
  'size=2GiB, type=EBD0A0A2-B9E5-4433-87C0-68B6B72699C7, name="Basic data partition"' 'start=59GiB, size=500MiB, type=DE94BBA4-06D1-4D40-A16A-BFD50179D6AC, attrs="RequiredPartition GUID:63"' | sfdisk -q /dev/vda
udevadm settle
head -c 16M /dev/urandom > /dev/vda2
mkfs.vfat -F 32 -n SYSTEM /dev/vda1 > /dev/null; mkfs.ntfs -Q -q -L Windows /dev/vda3; mkfs.ntfs -Q -q -L Recovery /dev/vda4
mkdir -p /tmp/esp; mount /dev/vda1 /tmp/esp; mkdir -p /tmp/esp/EFI/Microsoft/Boot /tmp/esp/loader
cp /run/current-system/systemd/lib/systemd/boot/efi/systemd-bootx64.efi /tmp/esp/EFI/Microsoft/Boot/bootmgfw.efi
printf 'default auto-poweroff\ntimeout 2\nauto-poweroff yes\n' > /tmp/esp/loader/loader.conf
umount /tmp/esp
ntfs-3g /dev/vda3 /tmp/esp; mkdir /tmp/esp/Users; head -c 300M /dev/urandom > /tmp/esp/Users/song.wav; umount /tmp/esp; sync
"""
# The partitions as sfdisk sees them, and what is in them
OLD = "sfdisk --dump /dev/vda | grep -E 'vda[1-4] ' | sha256sum; for n in 1 2 3 4; do sha256sum < /dev/vda$n; done"


class Machine:
    def __init__(self, args, work, name, iso):
        self.serial_path, self.qmp_path = os.path.join(work, f"{name}.serial"), os.path.join(work, f"{name}.qmp")
        kvm = os.access("/dev/kvm", os.R_OK | os.W_OK)
        self.slow = 1 if kvm else 6
        command = [
            args.qemu, "-machine", "q35", "-accel", "kvm" if kvm else "tcg,thread=multi,tb-size=512",
            "-cpu", "host" if kvm else "max", "-smp", "4" if kvm else str(min(4, os.cpu_count() or 2)), "-m", args.memory,
            "-smbios", "type=11,value=io.systemd.credential:getty.ttys.serial=ttyS0",
            *(["-device", "qemu-xhci", "-drive", f"if=none,id=stick,format=raw,cache=unsafe,file={args.stick}", "-device", "usb-storage,drive=stick,bootindex=1"]
              if getattr(args, "stick", None) else ["-drive", f"if=virtio,format=qcow2,cache=unsafe,file={work}/disk.qcow2"]),
            "-vga", "none", "-device", "virtio-vga,xres=1280,yres=800",
            "-audiodev", "none,id=snd", "-device", "intel-hda", "-device", "hda-duplex,audiodev=snd",
            "-nic", "user,model=virtio-net-pci", "-display", "none",
            "-serial", f"unix:{self.serial_path},server=on,wait=off", "-qmp", f"unix:{self.qmp_path},server=on,wait=off",
        ]
        if iso:
            command += ["-cdrom", args.iso, "-boot", "d"]
        if args.firmware == "uefi":
            command += ["-drive", f"if=pflash,format=raw,readonly=on,file={args.ovmf}/FV/OVMF_CODE.fd",
                        "-drive", f"if=pflash,format=raw,file={work}/vars.fd"]
        self.process = subprocess.Popen(command)
        for _ in range(100):
            if os.path.exists(self.serial_path) and os.path.exists(self.qmp_path):
                break
            time.sleep(0.2)
        self.serial = Serial(self.serial_path, os.path.join(args.out, f"serial-{name}.log"))
        self.qmp = Qmp(self.qmp_path)

    def sh(self, command, timeout=60):
        return self.serial.run(command, timeout * self.slow)

    def quiet(self):
        self.serial.run("stty -echo cols 200; export PS1= PAGER=cat SYSTEMD_PAGER=cat", 60 * self.slow)

    def type_secret(self, keys):
        for key in [*keys, "ret"]:
            self.qmp.keys(*key.split("+"))
            time.sleep(0.4)

    def login(self, timeout=300, keys=None):
        """Sign in. An encrypted disk asks for its password on the screen, so type that until the system is there."""
        until = time.time() + timeout * self.slow
        while keys:
            try:
                self.serial.read_until(r"login: ", 45)
                break
            except TimeoutError:
                if time.time() > until:
                    raise
                self.type_secret(keys)
        else:
            self.serial.read_until(r"login: ", timeout * self.slow)
        self.serial.send(USER + "\n")
        self.serial.read_until(r"Password: ", 60 * self.slow)
        self.serial.send(PASSWORD + "\n")
        self.serial.read_until(rf"{USER}@[\w-]+:", 120 * self.slow)
        self.quiet()

    def off(self):
        self.serial.send("sudo -n systemctl poweroff || systemctl poweroff\n")
        try:
            self.process.wait(120 * self.slow)
        except subprocess.TimeoutExpired:
            self.kill()
            return False
        return True

    def kill(self):
        self.process.terminate()
        try:
            self.process.wait(20)
        except subprocess.TimeoutExpired:
            self.process.kill()


def install(args, work, check):
    """Start the ISO and let daw-os-install do its work."""
    machine = Machine(args, work, "live", True)
    try:
        sh = machine.sh
        machine.serial.read_until(r"nixos@[\w-]+:", 300 * machine.slow)
        machine.quiet()
        check("the live image starts", True)
        nix = f"--nix-option --option substituters {args.cache} --option require-sigs false" if args.cache else ""
        sh(f"printf '%s\\n' '{PASSWORD}' > /tmp/pw")
        answers = {"disk": "vda", "user": USER, "host": HOST, "password": PASSWORD, **KINDS[args.kind]}
        if answers.get("encrypt") == "yes":
            answers["encryptPassword"] = SECRET
        sh(f"umask 022; printf '%s\\n' '{json.dumps(answers)}' > /tmp/answers.json")
        status, out = sh("sudo daw-os-install --answers /tmp/answers.json --confirm vda")
        check("an answers file that others can read is refused", status == 1 and "chmod 600" in out, " ".join(out.split())[-120:])
        if args.kind == "beside":
            sh(f"echo {base64.b64encode(WINDOWS.encode()).decode()} | base64 -d > /tmp/windows.sh")
            # The file manager opens new partitions by itself, and writes to them. Not here: the checksums have to stay.
            sh("""sudo mkdir -p /run/udev/rules.d; echo 'KERNEL=="vda*", ENV{UDISKS_IGNORE}="1"' | sudo tee /run/udev/rules.d/98-test.rules; sudo udevadm control --reload""")
            status, out = sh("sudo bash /tmp/windows.sh", 300)
            _, before = sh(f"sudo bash -c {shlex.quote(OLD)}", 600)
            args.windows = before.split()
            if not check("a disk as Windows leaves it", status == 0 and len(args.windows) == 10, " ".join(out.split())[-300:]):
                raise RuntimeError("the disk could not be prepared")
            # As when someone looked at the disk in the file manager. The installer closes it.
            sh("sudo mkdir -p /run/media/nixos/Windows; sudo mount -t ntfs3 -o ro /dev/vda3 /run/media/nixos/Windows || sudo ntfs-3g -o ro /dev/vda3 /run/media/nixos/Windows; findmnt /run/media/nixos/Windows")
        sh("chmod 600 /tmp/answers.json")
        _, out = sh("getent passwd | cut -d: -f1 | grep -xE 'gdm|lightdm|sddm|plasmalogin|pipewire|polkituser' | head -1")
        own = out.split()[-1]
        status, out = sh(f"sudo daw-os-install --disk vda --confirm vda --user {own} --host {HOST} --password-file /tmp/pw")
        check("a name the system uses itself is refused", status == 1 and "uses that name" in out, own)
        status, out = sh(f"sudo daw-os-install --answers /tmp/answers.json --confirm vda --nix-option --option substituters http://10.0.2.2:1", 200)
        check("without internet nothing is erased", status == 1 and "no internet" in out, " ".join(out.split())[-160:])
        status, out = sh(f"sudo daw-os-install --disk vda --confirm vdb --user {USER} --host {HOST} --password-file /tmp/pw")
        _, empty = sh("sudo wipefs /dev/vda; lsblk -no NAME /dev/vda | wc -l")
        check("a wrong confirmation changes nothing", status == 1 and "Nothing was changed" in out and empty.split()[-1] == ("5" if args.kind == "beside" else "1"), " ".join(out.split())[-120:])
        status, out = sh(f"sudo daw-os-install --disk sr0 --confirm sr0 --user {USER} --host {HOST} --password-file /tmp/pw")
        check("the disc it runs from is refused", status == 1 and "not a disk that can be used" in out)
        if args.kind == "beside":
            # Stop it as with Ctrl+C, when the new partitions are there.
            sh("(sudo daw-os-install --answers /tmp/answers.json --confirm vda > /tmp/half.log 2>&1 &); for i in $(seq 1 300); do grep -q '3 of 5' /tmp/half.log && break; sleep 1; done; "
               "lsblk -no NAME /dev/vda | wc -l > /tmp/half.count; sudo pkill -INT -f 'daw-os-install.* --answers'; for i in $(seq 1 100); do pgrep -f 'daw-os-install.* --answers' > /dev/null || break; sleep 1; done", 600)
            _, out = sh(f"cat /tmp/half.count; tail -n 3 /tmp/half.log; lsblk -no NAME /dev/vda | wc -l")
            _, after = sh(f"sudo bash -c {shlex.quote(OLD)}", 600)
            check("stopping halfway gives the free space back and changes nothing else", out.split()[0] == "7" and out.split()[-1] == "5" and after.split() == args.windows, " ".join(out.split()))
        began = time.time()
        status, out = sh(f"sudo daw-os-install --answers /tmp/answers.json --confirm vda {nix}", 3600)
        check("no password is shown", PASSWORD not in out and SECRET not in out)
        if not check("installs to the disk", status == 0 and "Done." in out, f"{(time.time() - began) / 60:.0f} min " + " ".join(out.split())[-300:]):
            raise RuntimeError("stopped after a failed installation")
        check("shuts down", machine.off())
    finally:
        if machine.process.poll() is None:
            machine.kill()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("iso", nargs="?")
    parser.add_argument("--ovmf", required=True)
    parser.add_argument("--qemu", default="qemu-system-x86_64", help="qemu-img must be next to it")
    parser.add_argument("--firmware", choices=("uefi", "bios"), default="uefi")
    parser.add_argument("--kind", choices=KINDS, default="plain")
    parser.add_argument("--cache", help="address of a Nix cache, as the virtual computer sees it")
    parser.add_argument("--installed", help="skip the installation: a raw disk image it was done on already (stays unchanged)")
    parser.add_argument("--memory", default="6144")
    parser.add_argument("--out", default="test-output")
    parser.add_argument("--result")
    args = parser.parse_args()
    if bool(args.iso) == bool(args.installed):
        parser.error("give an ISO, or a disk with --installed")
    chosen = KINDS[args.kind]
    keys = KEYS[chosen["keyboard"]] if chosen.get("encrypt") == "yes" else None
    if args.kind == "secure" and args.firmware == "bios":
        parser.error("Secure Boot needs UEFI")
    os.makedirs(args.out, exist_ok=True)
    work = tempfile.mkdtemp(prefix="nixdaw-install-")
    results, machine = [], None

    def check(name, ok, detail=""):
        results.append({"name": name, "ok": bool(ok), "detail": str(detail)[-400:]})
        print(f"[{'PASS' if ok else 'FAIL'}] {name}" + (f": {detail}" if detail else ""), flush=True)
        return ok

    try:
        image_tool = os.path.join(os.path.dirname(args.qemu), "qemu-img") if os.path.dirname(args.qemu) else "qemu-img"
        backing = ["-F", "raw", "-b", os.path.abspath(args.installed)] if args.installed else []
        subprocess.run([image_tool, "create", "-q", "-f", "qcow2", *backing, f"{work}/disk.qcow2", "60G"], check=True)
        shutil.copy(os.path.join(args.ovmf, "FV/OVMF_VARS.fd"), f"{work}/vars.fd")
        os.chmod(f"{work}/vars.fd", 0o644)

        if not args.installed:
            install(args, work, check)
        machine = Machine(args, work, "installed", False)
        sh = machine.sh
        if keys:
            # Someone who makes coffee first: longer than Linux waits for a disk.
            time.sleep(max(200, 120 * machine.slow))
            machine.qmp.screenshot(os.path.join(args.out, "disk-password.png"))
            machine.type_secret(["x"])  # a wrong one
        machine.login(keys=keys)
        check("starts from the disk and accepts the new user and password", True)
        if keys:
            _, out = sh("journalctl --list-boots --no-pager -q | wc -l; lsblk -no TYPE /dev/vda | sort -u")
            check("waiting for the disk's password, and a wrong one, is no failed start", out.split()[0] == "1" and "crypt" in out, " ".join(out.split()))
        _, out = sh("hostname; findmnt -no FSTYPE /; test -d /sys/firmware/efi && echo uefi || echo bios")
        check("name, file system and firmware", out.split()[-3:] == [HOST, chosen.get("layout", "btrfs"), args.firmware], " ".join(out.split()))

        def sudo(command, timeout=60):
            return sh(f"echo '{PASSWORD}' | sudo -S -p '' sh -c {json.dumps(command)}", timeout)

        status, out = sudo("id -u")
        check("the user can administer the computer", out.split()[-1:] == ["0"], out.strip())
        _, out = sh("cat /proc/cmdline")
        check("low-latency boot settings", "threadirqs" in out, out.strip())
        status, out = sh("for i in $(seq 1 60); do systemctl is-active display-manager plasmalogin 2>/dev/null | grep -qx active && break; sleep 3; done; systemctl is-active graphical.target", 300)
        check("reaches the sign-in screen", "active" in out.split(), " ".join(out.split()))
        time.sleep(15 * machine.slow)
        machine.qmp.screenshot(os.path.join(args.out, "sign-in.png"))
        _, out = sh("systemctl --failed --no-legend")
        check("no failed services", not out.strip(), " ".join(out.split()))
        _, out = sudo("git -C /etc/nixos log --oneline; git -C /etc/nixos status --short")
        check("the settings are in /etc/nixos", out.strip().endswith("Installed"), " ".join(out.split()))

        if chosen.get("swap"):
            _, out = sudo("swapon --show=NAME,SIZE --noheadings")
            check("the extra memory on the disk is in use", "/swap/swapfile" in out and " 1024M" in out or "/swap/swapfile 1G" in " ".join(out.split()), " ".join(out.split()))
        if chosen.get("snapshots"):
            _, out = sudo("systemctl start snapper-timeline; snapper -c home list; ls -d /home/.snapshots/*/snapshot/" + USER)
            check("an earlier version of the files is kept", "/snapshot/" + USER in out, " ".join(out.split())[-200:])
        if chosen.get("autoLogin"):
            _, out = sh("for i in $(seq 1 60); do loginctl list-sessions --no-legend | grep seat0; pgrep -u $USER 'xfce4-panel|gnome-shell|plasmashell' > /dev/null && echo desktop && break; sleep 3; done", 300)
            check("signs in by itself", USER in out and "desktop" in out, " ".join(out.split())[-120:])
        if chosen.get("autoUpdate"):
            _, out = sh("systemctl list-timers --no-legend --no-pager daw-os-update.timer")
            check("a weekly update is planned", "daw-os-update" in out, " ".join(out.split()))
        if chosen.get("windowsClock"):
            _, out = sh("timedatectl show -p LocalRTC")
            check("the clock is as Windows expects", "LocalRTC=yes" in out, out.strip())

        if args.kind == "beside":
            # Not through sudo() above: in its double quotes, the first shell would fill in $n.
            _, out = sh(f"echo '{PASSWORD}' | sudo -S -p '' sh -c {shlex.quote(OLD)}", 600)
            check("nothing in the partitions of Windows has changed", out.split() == args.windows)
            _, out = sudo("bootctl list --no-pager; findmnt -no SOURCE /boot; bootctl set-oneshot windows.conf")
            check("Windows is in the start menu, and DAW-OS has its own start partition", "windows.conf" in out and "/dev/vda5" in out, " ".join(out.split())[-300:])
            machine.serial.send(f"echo '{PASSWORD}' | sudo -S systemctl reboot\n")
            seen = ""
            try:  # Keep reading: a computer whose serial line nobody reads can stop there.
                machine.serial.read_until(r"login: ", 200 * machine.slow)
                seen = "DAW-OS started instead"
            except TimeoutError:
                seen = machine.serial.buf[-300:]
            except (RuntimeError, OSError):
                pass  # the computer is off
            try:
                machine.process.wait(20)
                check("the start menu starts Windows", True)
            except subprocess.TimeoutExpired:
                machine.qmp.screenshot(os.path.join(args.out, "windows.png"))
                check("the start menu starts Windows", False, seen)
                machine.kill()
            machine = Machine(args, work, "again", False)
            sh = machine.sh
            machine.login()
            check("and after that, DAW-OS starts again", True)

        if args.kind == "secure":
            _, out = sudo("od -An -tu1 /sys/firmware/efi/efivars/SecureBoot-*; ls /boot/limine; find /boot -iname '*.efi'")
            check("started with Secure Boot and limine", out.split()[4:5] == ["1"] and "limine.conf" in out, " ".join(out.split()))
            _, out = sudo("sed -i 's/loglevel=4/loglevel=7/' /boot/limine/limine.conf; sync; grep -c loglevel=7 /boot/limine/limine.conf")
            check("someone changes the start menu", int(out.split()[-1]) > 0, out.strip())
            machine.serial.send(f"echo '{PASSWORD}' | sudo -S systemctl reboot\n")
            try:
                machine.serial.read_until(r"login: ", 200 * machine.slow)
                started = True
            except TimeoutError:
                started = False
            machine.qmp.screenshot(os.path.join(args.out, "changed-menu.png"))
            check("a changed start menu does not start", not started)
        elif args.firmware == "uefi":
            old = sh("readlink /run/current-system")[1].split()[-1]
            _, entries = sudo("ls /boot/loader/entries")
            check("a good start is marked as good", "+" not in entries, " ".join(entries.split()))
            broken = '{ boot.initrd.availableKernelModules = [ ]; fileSystems."/missing" = { device = "/dev/disk/by-label/does-not-exist"; fsType = "ext4"; options = [ "x-systemd.device-timeout=5s" ]; }; }'
            sudo("printf '%s' '" + broken + "' > /etc/nixos/hosts/broken.nix; sed -i 's|lib.optional (builtins.pathExists ./local.nix) ./local.nix|[ ./local.nix ./broken.nix ]|' /etc/nixos/hosts/installed.nix; git -C /etc/nixos add -A")
            options = f"--option substituters {args.cache} --option require-sigs false" if args.cache else ""
            status, out = sudo(f"nixos-rebuild boot --flake /etc/nixos#installed {options}", 1800)
            _, entries = sudo("ls /boot/loader/entries; readlink -f /nix/var/nix/profiles/system")
            if check("an update that cannot start is installed", status == 0 and "+3" in entries and old not in entries, " ".join(out.split())[-200:]):
                machine.serial.send(f"echo '{PASSWORD}' | sudo -S systemctl reboot\n")
                machine.login(1500, keys)
                _, out = sh("readlink /run/current-system")
                _, entries = sudo("ls /boot/loader/entries")
                check("after three failed starts the old version is back", out.split()[-1] == old, " ".join(entries.split()))
        if args.kind != "secure":
            check("shuts down again", machine.off() or True)
    except (TimeoutError, RuntimeError, OSError, subprocess.CalledProcessError) as problem:
        check("test ran to the end", False, problem)
        try:
            Qmp(machine.qmp_path).screenshot(os.path.join(args.out, "failure.png"))
        except (OSError, AttributeError):
            pass
    finally:
        if machine and machine.process.poll() is None:
            machine.kill()
        shutil.rmtree(work, ignore_errors=True)

    failed = sum(not r["ok"] for r in results)
    if args.result:
        with open(args.result, "w") as file:
            json.dump({"iso": os.path.basename(args.iso or args.installed), "firmware": args.firmware, "kind": args.kind, "passed": len(results) - failed, "failed": failed, "checks": results}, file, indent=2)
    print(f"{len(results) - failed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
