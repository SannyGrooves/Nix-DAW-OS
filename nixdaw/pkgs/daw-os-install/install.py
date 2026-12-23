#!/usr/bin/env python3
"""Install the system on this image to a disk. Everything on that disk is erased.

It asks for everything. For a test in a virtual machine the answers can be options:
    daw-os-install --disk vda --confirm vda --user studio --password-file FILE
"""
import argparse
import getpass
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

SOURCE = Path("/etc/nixdaw/flake")
NIXPKGS = Path("/etc/nixdaw/nixpkgs")  # the exact source flake.lock names, carried by the image
INPUTS = Path("/etc/nixdaw/inputs")  # the other sources, when this system needs them
MOUNT = Path("/mnt/daw-os")
GIB = 1024 ** 3
SMALLEST = 32 * GIB
NAMES = {
    "user": (r"[a-z][a-z0-9_-]{0,30}", "small letters, digits, _ and - only, starting with a letter"),
    "host": (r"[A-Za-z0-9]([A-Za-z0-9-]{0,14}[A-Za-z0-9])?", "letters, digits and - only, at most 16"),
}
RESERVED = {"root", "nixos", "daemon", "nobody", "messagebus", "polkituser"}


class Stop(Exception):
    pass


def run(argv, **options):
    print("  " + " ".join(map(str, argv)), flush=True)
    done = subprocess.run([str(a) for a in argv], **options)
    if done.returncode != 0:
        raise Stop(f"{argv[0]} failed (exit code {done.returncode}). The lines above say why.")
    return done


def read(argv):
    return subprocess.run(argv, capture_output=True, text=True, check=True).stdout


def children(device):
    for child in device.get("children", []):
        yield child
        yield from children(child)


def usable_disks(devices):
    """Whole disks that can be written and are not in use, such as the one this image runs from."""
    found = []
    for device in devices:
        name = device["name"]
        if device["type"] != "disk" or device.get("ro") or re.match(r"(zram|loop|sr|fd|ram)", name):
            continue
        everything = [device, *children(device)]
        mounted = [point for part in everything for point in (part.get("mountpoints") or []) if point]
        live = any((part.get("fstype") == "iso9660") for part in everything)
        if live or mounted:
            continue
        found.append(device)
    return found


def describe(device):
    parts = [f"{p.get('fstype') or 'unknown'}{' “' + p['label'] + '”' if p.get('label') else ''}, {p['size'] / GIB:.0f} GiB" for p in children(device)]
    holds = "; ".join(parts[:6]) if parts else "empty" if not device.get("fstype") else device["fstype"]
    model = " ".join((device.get("model") or "unknown model").split())
    return f"{device['name']:10} {device['size'] / GIB:7.0f} GiB  {model} ({device.get('tran') or 'internal'})\n             holds: {holds}"


def partition(disk, number):
    """nvme0n1 -> nvme0n1p2, sda -> sda2"""
    return f"/dev/{disk}{'p' if disk[-1].isdigit() else ''}{number}"


def layout(uefi):
    """Input for sfdisk. Old computers start from a small partition for GRUB instead of UEFI's."""
    boot = ('size=1GiB, type=uefi, name="BOOT"' if uefi else
            'size=1MiB, type=21686148-6449-6E6F-744E-656564454649, name="grub"')
    return f'label: gpt\n{boot}\ntype=linux, name="daw-os"\n'


def nix_string(value):
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"').replace("${", "\\${") + '"'


def local_module(user, uefi, disk_id):
    """hosts/local.nix: what belongs to this one computer."""
    lines = ["# Written by daw-os-install: what belongs to this one computer.", "{ lib, ... }:", "{",
             f"  daw.user = {nix_string(user)};"]
    if not uefi:
        lines += ["  # This computer starts through BIOS, so GRUB takes the place of systemd-boot.",
                  "  boot.loader.systemd-boot.enable = lib.mkForce false;",
                  "  boot.loader.efi.canTouchEfiVariables = lib.mkForce false;",
                  f"  boot.loader.grub = {{ enable = true; device = {nix_string(disk_id)}; configurationLimit = 10; }};"]
    return "\n".join(lines + ["}", ""])


def with_password(shadow, user, hashed):
    """The text of /etc/shadow with the password of one user set."""
    lines = shadow.splitlines()
    for number, line in enumerate(lines):
        fields = line.split(":")
        if fields[0] == user:
            fields[1] = hashed
            lines[number] = ":".join(fields)
            return "\n".join(lines) + "\n"
    raise Stop(f"The new system has no user called {user}.")


def stable_name(disk):
    for path in sorted(glob.glob("/dev/disk/by-id/*")):
        if os.path.realpath(path) == f"/dev/{disk}" and not os.path.basename(path).startswith(("wwn-", "nvme-eui.")):
            return path
    return f"/dev/{disk}"


def valid(kind, value):
    pattern, message = NAMES[kind]
    if not re.fullmatch(pattern, value) or (kind == "user" and value in RESERVED):
        return message
    return None


def question(text, default=None, check=None):
    while True:
        answer = input(f"{text}{f' [{default}]' if default else ''}: ").strip() or (default or "")
        problem = check(answer) if check else None
        if not problem:
            return answer
        print(f"  {problem}")


def new_password():
    while True:
        first = getpass.getpass("Password: ")
        if len(first) < 6:
            print("  use at least 6 characters")
        elif first != getpass.getpass("The same password again: "):
            print("  they are not the same")
        else:
            return first


def choose(args, profile):
    disks = usable_disks(json.loads(read(["lsblk", "--json", "--bytes", "--output", "NAME,SIZE,MODEL,TYPE,TRAN,RO,FSTYPE,LABEL,MOUNTPOINTS"]))["blockdevices"])
    names = {d["name"]: d for d in disks}
    if not disks:
        raise Stop("There is no disk to install on. A disk that is in use is not shown.")
    if args.disk is None:
        print("\nDisks in this computer:\n")
        for disk in disks:
            print("  " + describe(disk) + "\n")
        print("Everything on the disk you choose is erased, also other systems such as Windows.")
        args.disk = question("Install on which disk? Type its name", check=lambda n: None if n in names else "type one of: " + ", ".join(names))
    if args.disk not in names:
        raise Stop(f"{args.disk} is not a disk that can be used. Choose from: {', '.join(names)}.")
    disk = names[args.disk]
    if disk["size"] < SMALLEST:
        raise Stop(f"{args.disk} is too small: at least {SMALLEST // GIB} GiB is needed.")

    user = args.user or question("Your user name", "studio", lambda v: valid("user", v))
    host = args.host or question("Name for this computer", profile["name"], lambda v: valid("host", v))
    for kind, value in (("user", user), ("host", host)):
        if valid(kind, value):
            raise Stop(f"{kind}: {valid(kind, value)}")
    if args.password_file:
        password = Path(args.password_file).read_text().rstrip("\n")
    else:
        password = new_password()
    if not password or "\n" in password:
        raise Stop("The password cannot be empty.")
    locale = {**profile["locale"]}
    if not args.disk_given:
        zones = Path("/etc/zoneinfo")
        locale["timeZone"] = question("Time zone", locale["timeZone"], lambda v: None if re.fullmatch(r"[A-Za-z0-9_+/-]+", v) and (zones / v).is_file() else "no such time zone; for example Europe/Amsterdam")
        locale["keyboard"] = question("Keyboard (us, us:intl, de, fr, be, gb ...)", locale["keyboard"], lambda v: None if re.fullmatch(r"[a-z]{2,8}(:[a-z0-9_-]{1,24})?", v) else "for example us or us:intl")

    print(f"\nThis ERASES the disk:\n\n  {describe(disk)}\n")
    typed = args.confirm if args.confirm is not None else input(f"Type {args.disk} to erase it and install, or press Enter to stop: ").strip()
    if typed != args.disk:
        raise Stop("Nothing was changed.")
    return disk, user, host, password, locale


def install(args):
    source = Path(args.source)
    profile = json.loads((source / "profile.json").read_text())
    profile.setdefault("name", "daw-os")
    profile["locale"] = {"timeZone": "Europe/Amsterdam", "language": "en_US", "keyboard": "us", **profile.get("locale", {})}
    disk, user, host, password, locale = choose(args, profile)
    uefi = Path("/sys/firmware/efi").is_dir()
    device, boot, root = f"/dev/{disk['name']}", partition(disk["name"], 1), partition(disk["name"], 2)

    print("\n1 of 5  Prepare the disk")
    for part in children(disk):
        run(["wipefs", "--all", "--quiet", f"/dev/{part['name']}"])
    run(["wipefs", "--all", "--quiet", device])
    run(["sfdisk", "--quiet", "--wipe", "always", device], input=layout(uefi), text=True)
    run(["udevadm", "settle"])
    for _ in range(50):
        if os.path.exists(root):
            break
        time.sleep(0.2)
    if uefi:
        run(["mkfs.vfat", "-F", "32", "-n", "BOOT", boot])
    run(["mkfs.btrfs", "--quiet", "--force", "--label", "nixos", root])
    run(["udevadm", "settle"])

    MOUNT.mkdir(parents=True, exist_ok=True)
    run(["mount", "-o", "compress=zstd,noatime", root, MOUNT])
    try:
        if uefi:
            (MOUNT / "boot").mkdir()
            run(["mount", "-o", "umask=0077", boot, MOUNT / "boot"])

        print("\n2 of 5  Write the settings")
        project = MOUNT / "etc/nixos"
        project.parent.mkdir(parents=True)
        shutil.copytree(source, project, symlinks=True)
        for path in [project, *project.rglob("*")]:
            if not path.is_symlink():
                path.chmod(path.stat().st_mode | 0o200)
        profile["name"], profile["locale"] = host, locale
        (project / "profile.json").write_text(json.dumps(profile, indent=2) + "\n")
        hardware = read(["nixos-generate-config", "--root", str(MOUNT), "--show-hardware-config"])
        (project / "hosts/hardware-configuration.nix").write_text(hardware)
        (project / "hosts/local.nix").write_text(local_module(user, uefi, stable_name(disk["name"])))
        # Nix sees only what git tracks, and git remembers every later change.
        git = ["git", "-C", project, "-c", "user.name=DAW-OS", "-c", "user.email=root@localhost"]
        run(["git", "-C", project, "init", "--quiet"])
        run([*git, "add", "--all"])
        run([*git, "commit", "--quiet", "--message", "Installed"])

        print("\n3 of 5  Copy the system. This takes a while.")
        if NIXPKGS.exists():
            run(["nix", "--extra-experimental-features", "nix-command", "copy", "--no-check-sigs", "--to", MOUNT, NIXPKGS.resolve(),
                 *(path.resolve() for path in sorted(INPUTS.glob("*")))])
        run(["nixos-install", "--root", MOUNT, "--flake", f"{project}#installed", "--no-root-passwd", "--no-channel-copy",
             *args.nix_option])

        print("\n4 of 5  Set your password")
        done = subprocess.run(["mkpasswd", "--method=yescrypt", "--stdin"], input=password, capture_output=True, text=True)
        shadow = MOUNT / "etc/shadow"
        if done.returncode != 0:
            raise Stop("The password could not be prepared: " + done.stderr.strip())
        shadow.write_text(with_password(shadow.read_text(), user, done.stdout.strip()))

        print("\n5 of 5  Check")
        if not list((MOUNT / "boot").glob("loader/entries/*.conf" if uefi else "grub/grub.cfg")):
            raise Stop("The boot loader was not written, so this disk will not start.")
        run(["sync"])
    finally:
        subprocess.run(["umount", "--recursive", str(MOUNT)])
    print(f"\nDone. Take out the USB stick, restart, and sign in as {user}.")
    print("Your settings are in /etc/nixos on the new system.")


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--disk", help="name of the disk, such as sda")
    parser.add_argument("--confirm", help="the same name again: erase it without asking")
    parser.add_argument("--user")
    parser.add_argument("--host")
    parser.add_argument("--password-file")
    parser.add_argument("--source", default=SOURCE, help=argparse.SUPPRESS)
    parser.add_argument("--nix-option", nargs=argparse.REMAINDER, default=[], help="everything after this goes to nixos-install")
    args = parser.parse_args()
    args.disk_given = args.disk is not None
    if os.geteuid() != 0:
        print("This needs administrator rights: sudo daw-os-install", file=sys.stderr)
        return 1
    try:
        install(args)
    except Stop as reason:
        print(f"\nStopped. {reason}", file=sys.stderr)
        return 1
    except (KeyboardInterrupt, EOFError):
        print("\nStopped.", file=sys.stderr)
        return 130
    return 0


if __name__ == "__main__":
    sys.exit(main())
