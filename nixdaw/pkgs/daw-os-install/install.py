#!/usr/bin/env python3
"""Install the system on this image to a disk. Everything on that disk is erased.

It asks for everything. For several of the same computers, or a test in a virtual machine:
    daw-os-install --disk vda --confirm vda --user studio --password-file FILE
    daw-os-install --answers FILE
The file is JSON, with any of these keys. The installer asks for the rest. With "disk" in it, it asks
only for the passwords, and the rest gets what this ISO has as standard:
    disk, user, host, password, timeZone, keyboard, windowsClock, encrypt, encryptPassword,
    layout, swap, snapshots, bootLoader, secureBoot, autoLogin, autoUpdate,
    space ("disk", or "free" to keep what is on the disk), bitlockerKey (true: you have it)
Typing the disk's name to erase it is always asked, unless --confirm gives it.
"""
import argparse
import contextlib
import getpass
import glob
import json
import os
import pwd
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

SOURCE = Path("/etc/nixdaw/flake")
NIXPKGS = Path("/etc/nixdaw/nixpkgs")  # the exact source flake.lock names, carried by the image
INPUTS = Path("/etc/nixdaw/inputs")  # the other sources, when this system needs them
MOUNT = Path("/mnt/daw-os")
MAPPED = "daw-os"  # the name of the opened encrypted part
GIB = 1024 ** 3
SMALLEST = 32 * GIB
NAMES = {
    "user": (r"[a-z][a-z0-9_-]{0,30}", "small letters, digits, _ and - only, starting with a letter"),
    "host": (r"[A-Za-z0-9]([A-Za-z0-9-]{0,14}[A-Za-z0-9])?", "letters, digits and - only, at most 16"),
}
# The choices of profile.json, "install". They are kept in the profile of the new system.
CHOICES = {"encrypt": "ask", "layout": "btrfs", "swap": 0, "snapshots": False, "bootLoader": "auto", "secureBoot": False, "autoLogin": False, "autoUpdate": "off", "besideWindows": "ask"}
ANSWERS = {"disk", "user", "host", "password", "timeZone", "keyboard", "windowsClock", "encryptPassword", "space", "bitlockerKey", *CHOICES}
SETUP_MODE = Path("/sys/firmware/efi/efivars/SetupMode-8be4df61-93ca-11d2-aa0d-00e098032b8c")
HANDS_OFF = Path("/run/udev/rules.d/99-daw-os-install.rules")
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


OPENED = "/run/media/"  # where the file manager opens disks, often without being asked


def usable_disks(devices):
    """Whole disks that can be written and are not in use, such as the one this image runs from."""
    found = []
    for device in devices:
        name = device["name"]
        if device["type"] != "disk" or device.get("ro") or re.match(r"(zram|loop|sr|fd|ram)", name):
            continue
        everything = [device, *children(device)]
        mounted = [point for part in everything for point in (part.get("mountpoints") or []) if point and not point.startswith(OPENED)]
        live = any((part.get("fstype") == "iso9660") for part in everything)
        if live or mounted:
            continue
        found.append(device)
    return found


def close_opened(name):
    """Close what the file manager has open on this disk. A program that uses a file there prevents it."""
    device = json.loads(read(["lsblk", "--json", "--output", "NAME,MOUNTPOINTS", f"/dev/{name}"]))["blockdevices"][0]
    for part in [device, *children(device)]:
        for point in part.get("mountpoints") or []:
            if point and point.startswith(OPENED) and subprocess.run(["umount", point]).returncode != 0:
                raise Stop(f"{part['name']} is open in another program ({point}). Close that program and start again. Nothing was changed.")


def in_use(devices):
    """What keeps the other disks from being offered, for a person who misses one."""
    found = []
    for device in devices:
        points = [point for part in [device, *children(device)] for point in (part.get("mountpoints") or []) if point and not point.startswith(OPENED)]
        if device["type"] == "disk" and points and not re.match(r"(zram|loop|sr|fd|ram)", device["name"]):
            found.append(f"{device['name']} is in use ({', '.join(points)})")
    return "; ".join(found)


def describe(device):
    parts = [f"{p.get('fstype') or 'unknown'}{' “' + p['label'] + '”' if p.get('label') else ''}, {p['size'] / GIB:.0f} GiB" for p in children(device)]
    holds = "; ".join(parts[:6]) if parts else "empty" if not device.get("fstype") else device["fstype"]
    model = " ".join((device.get("model") or "unknown model").split())
    return f"{device['name']:10} {device['size'] / GIB:7.0f} GiB  {model} ({device.get('tran') or 'internal'})\n             holds: {holds}"


def partition(disk, number):
    """nvme0n1 -> nvme0n1p2, sda -> sda2"""
    return f"/dev/{disk}{'p' if disk[-1].isdigit() else ''}{number}"


def free_spaces(table):
    """The empty parts of a disk, largest first: (first sector, number of sectors), on whole MiB."""
    sector = table.get("sectorsize", 512)
    step, found, at = 1024 ** 2 // sector, [], table["firstlba"]
    for start, size in sorted([(p["start"], p["size"]) for p in table.get("partitions", [])]) + [(table["lastlba"] + 1, 0)]:
        first, last = -(-at // step) * step, start // step * step
        if last > first:
            found.append((first, last - first))
        at = max(at, start + size)
    return sorted(found, key=lambda space: -space[1])


def beside(table, space):
    """Input for sfdisk --append: a start partition of our own, and the rest for the system."""
    first, size = space
    boot = GIB // table.get("sectorsize", 512)
    return (f'start={first}, size={boot}, type=uefi, name="DAW-OS start"\n'
            f'start={first + boot}, size={size - boot}, type=linux, name="daw-os"\n')


def keeps(before, after):
    """Are all partitions that were there still the same, in place, size, kind and name?"""
    now = {p["node"]: p for p in after.get("partitions", [])}
    return before["id"] == after["id"] and all(now.get(p["node"]) == p for p in before.get("partitions", []))


def why_not_beside(disk, table, uefi):
    """Why the free space of this disk cannot be used, or nothing."""
    if not uefi:
        return "this computer started through BIOS, and that works only with UEFI"
    if not table or table.get("label") != "gpt":
        return "the disk has an old kind of partition table (MBR)"
    if disk["size"] and (not free_spaces(table) or free_spaces(table)[0][1] * table.get("sectorsize", 512) < SMALLEST):
        return (f"there is no free space of {SMALLEST // GIB} GiB in one piece. In Windows, open Disk Management, right-click the "
                "large partition and choose Shrink Volume. Leave the new space empty")
    return None


def read_table(device):
    done = subprocess.run(["sfdisk", "--json", device], capture_output=True, text=True)
    return json.loads(done.stdout)["partitiontable"] if done.returncode == 0 else None


def check_windows(disk):
    """Stop when Windows is only asleep: it would lose files when it wakes up. Says whether BitLocker is used."""
    locked = False
    for part in children(disk):
        kind = (part.get("fstype") or "").lower()
        locked = locked or kind == "bitlocker"
        if kind == "ntfs" and subprocess.run(["ntfs-3g.probe", "--readwrite", f"/dev/{part['name']}"], capture_output=True).returncode != 0:
            raise Stop(f"Windows on {part['name']} is asleep or was not shut down well. Start Windows, open Control Panel, Power Options, "
                       "\"Choose what the power buttons do\", and turn off \"Turn on fast startup\". Then shut down, and start this stick again.")
    return locked


def layout(uefi, encrypt=False):
    """Input for sfdisk. Old computers start from a small partition for GRUB instead of UEFI's.
    GRUB cannot read an encrypted disk of today, so then the kernels get a partition of their own."""
    boot = ('size=1GiB, type=uefi, name="BOOT"' if uefi else
            'size=1MiB, type=21686148-6449-6E6F-744E-656564454649, name="grub"')
    if encrypt and not uefi:
        boot += '\nsize=1GiB, type=linux, name="boot"'
    return f'label: gpt\n{boot}\ntype=linux, name="daw-os"\n'


def problem_with(choices, uefi, setup_mode, size):
    """Why these choices do not go together, or nothing."""
    for key, allowed in {"encrypt": ("ask", "yes", "no"), "layout": ("btrfs", "ext4"), "bootLoader": ("auto", "limine"), "autoUpdate": ("off", "weekly"),
                         "besideWindows": ("ask", "no"), "snapshots": (True, False), "secureBoot": (True, False), "autoLogin": (True, False)}.items():
        if not any(choices[key] is value or choices[key] == value and isinstance(value, str) for value in allowed):
            return f"{key} must be one of: {', '.join(map(str, allowed))}"
    if type(choices["swap"]) is not int or not 0 <= choices["swap"] <= 64:
        return "swap must be a whole number from 0 to 64 (GiB)"
    if choices["swap"] * GIB > size / 4:
        return f"swap is larger than a quarter of the disk; at most {int(size / 4 // GIB)} here"
    if choices["snapshots"] and choices["layout"] != "btrfs":
        return "snapshots need the file system btrfs"
    if choices["secureBoot"] and choices["bootLoader"] != "limine":
        return "secureBoot needs the start menu limine"
    if choices["bootLoader"] == "limine" and not uefi:
        return "limine is only for computers that start through UEFI, and this one started through BIOS"
    if choices["secureBoot"] and not setup_mode:
        return ("secureBoot: this computer does not accept new keys. In its firmware settings, choose \"Setup Mode\", "
                "\"Clear keys\" or \"Custom\" under Secure Boot, and start the stick again")
    return None


def in_setup_mode():
    try:
        return SETUP_MODE.read_bytes()[-1:] == b"\x01"
    except OSError:
        return False


def read_answers(path, owners):
    """The answers file. With a password in it, nobody but its owner may be able to read it."""
    try:
        with open(path, encoding="utf-8") as file:
            about, answers = os.fstat(file.fileno()), json.load(file)
    except (OSError, ValueError) as reason:
        raise Stop(f"The answers file cannot be read: {reason}")
    if not isinstance(answers, dict):
        raise Stop('The answers file must look like {"user": "studio"}.')
    if unknown := sorted(set(answers) - ANSWERS):
        raise Stop(f"Unknown in the answers file: {', '.join(unknown)}.")
    if {"password", "encryptPassword"} & set(answers) and (about.st_mode & 0o077 or about.st_uid not in owners):
        raise Stop(f"The answers file has a password in it, and others can read it. Run: chmod 600 {path}")
    return answers


def nix_string(value):
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"').replace("${", "\\${") + '"'


def local_module(user, uefi, disk_id, swap=0, windows_clock=False, encrypted=False, windows=""):
    """hosts/local.nix: what belongs to this one computer."""
    lines = ["# Written by daw-os-install: what belongs to this one computer.", "{ lib, ... }:", "{",
             f"  daw.user = {nix_string(user)};"]
    if not uefi:
        lines += ["  # This computer starts through BIOS, so GRUB takes the place of systemd-boot.",
                  "  boot.loader.systemd-boot.enable = lib.mkForce false;",
                  "  boot.loader.efi.canTouchEfiVariables = lib.mkForce false;",
                  f"  boot.loader.grub = {{ enable = true; device = {nix_string(disk_id)}; configurationLimit = 10; }};"]
    if encrypted:
        lines += ["  # Ask again after a wrong password, as often as needed.",
                  "  # Let an SSD know what is free, and do not send every read through another thread.",
                  f"  boot.initrd.luks.devices.{MAPPED} = {{ allowDiscards = true; bypassWorkqueues = true; crypttabExtraOpts = [ \"tries=0\" ]; }};"]
    if swap:
        lines += ['  swapDevices = [ { device = "/swap/swapfile"; } ];']
    if windows:
        lines += [f"  daw.windowsStart = {nix_string(windows)}; # the partition Windows starts from"]
    if windows_clock:
        lines += ["  time.hardwareClockInLocalTime = true; # as Windows on this computer expects"]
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


def windows_start(plan):
    """The identity of the partition Windows starts from, for the start menu."""
    if plan["space"] and plan["windows"]:
        for part in plan["table"]["partitions"]:
            if part["type"].upper() == "C12A7328-F81F-11D2-BA4B-00A0C93EC93B" and re.fullmatch(r"[0-9A-Fa-f-]{36}", part.get("uuid", "")):
                return part["uuid"].lower()
    return ""


def stable_name(disk):
    for path in sorted(glob.glob("/dev/disk/by-id/*")):
        if os.path.realpath(path) == f"/dev/{disk}" and not os.path.basename(path).startswith(("wwn-", "nvme-eui.")):
            return path
    return f"/dev/{disk}"


def valid(kind, value):
    pattern, message = NAMES[kind]
    if not re.fullmatch(pattern, value):
        return message
    if kind == "user" and (value in RESERVED or value in taken()):
        return "the system uses that name itself; choose another"
    return None


def taken():
    """Names of the system's own accounts, such as gdm. The new system has the same ones as this image."""
    return {account.pw_name for account in pwd.getpwall() if not 1000 <= account.pw_uid < 30000}


def check_internet(nix_options):
    """Before anything is erased: without packages the installation stops halfway."""
    places = [value for name, value in zip(nix_options, nix_options[1:]) if name == "substituters"]
    address = (places[-1].split() if places else ["https://cache.nixos.org"])[0].rstrip("/") + "/nix-cache-info"
    for wait in (0, 3, 6):
        time.sleep(wait)
        try:
            with urllib.request.urlopen(address, timeout=15):
                return
        except (OSError, ValueError) as reason:
            problem = reason
    raise Stop(f"There is no internet, and the installation needs it ({problem}). Connect a cable or Wi-Fi and start again. Nothing was changed.")


def question(text, default=None, check=None):
    while True:
        answer = input(f"{text}{f' [{default}]' if default else ''}: ").strip() or (default or "")
        problem = check(answer) if check else None
        if not problem:
            return answer
        print(f"  {problem}")


def yes_or_no(text, default=False):
    answer = question(f"{text} (yes or no)", "yes" if default else "no", lambda v: None if v.lower() in ("yes", "y", "no", "n") else "type yes or no")
    return answer.lower().startswith("y")


def new_password(name="Password", shortest=6):
    while True:
        first = getpass.getpass(f"{name}: ")
        if len(first) < shortest:
            print(f"  use at least {shortest} characters")
        elif first != getpass.getpass("The same password again: "):
            print("  they are not the same")
        else:
            return first


def choose_space(args, disk, setting, uefi):
    """The free space to use, or nothing for the whole disk."""
    device, wanted = f"/dev/{disk['name']}", args.answers.get("space")
    if wanted not in (None, "disk", "free"):
        raise Stop('space must be "disk" or "free".')
    table = read_table(device)
    if wanted != "free" and (args.quiet or wanted == "disk" or setting == "no" or not table or not table.get("partitions")):
        return None, table
    problem = why_not_beside(disk, table, uefi)
    if problem:
        if wanted == "free":
            raise Stop(f"The free space of {disk['name']} cannot be used: {problem}.")
        print(f"\n  Installing next to what is on this disk is not possible: {problem}.")
        return None, table
    space = free_spaces(table)[0]
    size = space[1] * table.get("sectorsize", 512) / GIB
    if wanted is None:
        print(f"\nThis disk has {size:.0f} GiB of free space.\n  free  use only that, and keep what is on the disk, such as Windows\n  disk  erase the whole disk")
        if question("Use which", "free", lambda v: None if v in ("free", "disk") else "type free or disk") == "disk":
            return None, table
    if check_windows(disk):
        print("\nWindows on this disk is locked with BitLocker. After this, it can ask for its recovery key at the next start."
              "\nYou find that key at https://aka.ms/myrecoverykey. Without it, you lose your files in Windows.")
        if "bitlockerKey" not in args.answers and args.quiet:
            raise Stop('Say in the answers file that you have the key: "bitlockerKey": true.')
        if not (args.answers["bitlockerKey"] is True if "bitlockerKey" in args.answers else yes_or_no("Do you have that key, on paper or on another device")):
            raise Stop("Get the recovery key first. Nothing was changed.")
    return space, table


def ask_choices(choices, uefi):
    """The choices of this ISO, to keep or to change."""
    if choices["encrypt"] == "ask":
        print("\nEncrypting the disk keeps your work safe when the computer is stolen. You type a password at every start.")
        choices["encrypt"] = "yes" if yes_or_no("Encrypt the disk") else "no"
    print(f"\nFile system {choices['layout']}, extra memory on the disk {choices['swap']} GiB, "
          f"earlier versions of your files {'on' if choices['snapshots'] else 'off'}, start menu {'limine' if choices['bootLoader'] == 'limine' else 'standard'}, "
          f"sign in {'by itself' if choices['autoLogin'] else 'with your password'}, updates {'every week' if choices['autoUpdate'] == 'weekly' else 'when you want'}.")
    if not yes_or_no("Change any of these"):
        return
    one_of = lambda *names: lambda v: None if v in names else "type one of: " + ", ".join(names)
    choices["layout"] = question("File system (btrfs, ext4)", choices["layout"], one_of("btrfs", "ext4"))
    choices["swap"] = int(question("Extra memory on the disk, in GiB (0 to 64)", str(choices["swap"]), lambda v: None if re.fullmatch(r"\d{1,2}", v) and int(v) <= 64 else "a number from 0 to 64"))
    choices["snapshots"] = choices["layout"] == "btrfs" and yes_or_no("Keep earlier versions of your files. This is not a backup", choices["snapshots"])
    if uefi:
        print("  limine shows your picture. But it does not go back by itself to the older version after an update that cannot start.")
        choices["bootLoader"] = question("Start menu (auto, limine)", choices["bootLoader"], one_of("auto", "limine"))
        choices["secureBoot"] = choices["bootLoader"] == "limine" and yes_or_no("Secure Boot with keys of your own", choices["secureBoot"])
    choices["autoLogin"] = yes_or_no("Sign in without a password", choices["autoLogin"])
    choices["autoUpdate"] = "weekly" if yes_or_no("Prepare updates every week", choices["autoUpdate"] == "weekly") else "off"


def choose(args, profile, uefi):
    answers = args.answers
    devices = json.loads(read(["lsblk", "--json", "--bytes", "--output", "NAME,SIZE,MODEL,TYPE,TRAN,RO,FSTYPE,LABEL,MOUNTPOINTS"]))["blockdevices"]
    disks, busy = usable_disks(devices), in_use(devices)
    names = {d["name"]: d for d in disks}
    if not disks:
        raise Stop("There is no disk to install on." + (f" {busy}." if busy else ""))
    if args.disk is None:
        print("\nDisks in this computer:\n")
        for disk in disks:
            print("  " + describe(disk) + "\n")
        if busy:
            print(f"Not shown: {busy}.\n")
        print("Everything on the disk you choose is erased, also other systems such as Windows,\nunless the disk has free space and you choose that in the next question.")
        args.disk = question("Install on which disk? Type its name", check=lambda n: None if n in names else "type one of: " + ", ".join(names))
    if args.disk not in names:
        raise Stop(f"{args.disk} is not a disk that can be used. Choose from: {', '.join(names)}.")
    disk = names[args.disk]
    if disk["size"] < SMALLEST:
        raise Stop(f"{args.disk} is too small: at least {SMALLEST // GIB} GiB is needed.")
    close_opened(disk["name"])

    setting = {**CHOICES, **profile.get("install", {})}["besideWindows"]
    space, table = choose_space(args, disk, setting, uefi)

    user = args.user or answers.get("user") or question("Your user name", "studio", lambda v: valid("user", v))
    host = args.host or answers.get("host") or question("Name for this computer", profile["name"], lambda v: valid("host", v))
    for kind, value in (("user", user), ("host", host)):
        if not isinstance(value, str) or valid(kind, value):
            raise Stop(f"{kind}: {valid(kind, value)}")
    if args.password_file:
        password = Path(args.password_file).read_text().rstrip("\n")
    else:
        password = answers.get("password") or new_password()
    if not isinstance(password, str) or "\n" in password or not password:
        raise Stop("The password cannot be empty.")
    locale = {**profile["locale"]}
    zones = Path("/etc/zoneinfo")
    stick = locale["keyboard"]
    for key, text, check in (
            ("timeZone", "Time zone", lambda v: None if isinstance(v, str) and re.fullmatch(r"[A-Za-z0-9_+/-]+", v) and (zones / v).is_file() else "no such time zone; for example Europe/Amsterdam"),
            ("keyboard", "Keyboard (us, us:intl, de, fr, be, gb ...)", lambda v: None if isinstance(v, str) and re.fullmatch(r"[a-z]{2,8}(:[a-z0-9_-]{1,24})?", v) else "for example us or us:intl")):
        if key in answers:
            if check(answers[key]):
                raise Stop(f"{key}: {check(answers[key])}")
            locale[key] = answers[key]
        elif not args.quiet:
            locale[key] = question(text, locale[key], check)

    windows = space is not None and any((part.get("fstype") or "").lower() in ("ntfs", "bitlocker") for part in children(disk))
    clock = answers.get("windowsClock", windows)
    if clock not in (True, False):
        raise Stop("windowsClock must be true or false.")
    if not args.quiet and not windows:
        clock = yes_or_no("Does this computer also run Windows, from another disk? Then the clock stays right in both")

    choices = {**CHOICES, **profile.get("install", {}), **{key: value for key, value in answers.items() if key in CHOICES}}
    if not uefi and choices["bootLoader"] == "limine" and "bootLoader" not in answers:
        print("\nThis computer started through BIOS. It gets GRUB as its start menu, without limine and Secure Boot.")
        choices.update(bootLoader="auto", secureBoot=False)
    if choices["encrypt"] == "ask" and args.quiet:
        choices["encrypt"] = "no"
    while True:
        if not args.quiet:
            ask_choices(choices, uefi)
        problem = problem_with(choices, uefi, in_setup_mode(), disk["size"] if space is None else space[1] * table.get("sectorsize", 512))
        if not problem:
            break
        if args.quiet:
            raise Stop(problem + ".")
        print(f"\n  This does not go together. {problem}.")
    secret = None
    if choices["encrypt"] == "yes":
        secret = answers.get("encryptPassword")
        if secret is None:
            print("\nThe password for the disk. NOBODY CAN RECOVER IT: without it, everything on the disk is lost.")
            if locale["keyboard"] != stick:
                print(f"You will type it on the keyboard {locale['keyboard']}, but this stick has {stick}. Use only signs that are in the same place on both.")
            secret = new_password("Password for the disk", 8)
        if not isinstance(secret, str) or len(secret) < 8 or not secret.isprintable():
            raise Stop("The password for the disk needs at least 8 characters.")

    if space is None:
        print(f"\nThis ERASES the disk:\n\n  {describe(disk)}\n")
        doing = "erase it and install"
    else:
        print(f"\nThe disk {args.disk}:\n")
        for part in table["partitions"]:
            print(f"  stays  {part['node']}  {part['size'] * table.get('sectorsize', 512) / GIB:6.1f} GiB  {part.get('name', '')}")
        print(f"  NEW    in the free space  {space[1] * table.get('sectorsize', 512) / GIB:6.1f} GiB  DAW-OS\n")
        print("Make a backup of your files on another disk first. A power cut or a mistake can cost you everything on this one.")
        doing = "install in the free space"
    typed = args.confirm if args.confirm is not None else input(f"Type {args.disk} to {doing}, or press Enter to stop: ").strip()
    if typed != args.disk:
        raise Stop("Nothing was changed.")
    return {"disk": disk, "user": user, "host": host, "password": password, "locale": locale, "choices": choices, "secret": secret, "clock": clock, "space": space, "table": table, "windows": windows}


def use_free_space(device, table, space):
    """Add our two partitions. Returns their names. Every other partition must be the same afterwards."""
    if read_table(device) != table:
        raise Stop("The disk has changed in the meantime. Nothing was changed; start again.")
    saved = Path("/var/lib/daw-os-install") / f"{os.path.basename(device)}.sfdisk"
    saved.parent.mkdir(parents=True, exist_ok=True)
    saved.write_text(read(["sfdisk", "--dump", device]))
    print(f"  The partitions as they were: {saved}")
    run(["sfdisk", "--quiet", "--append", "--wipe", "never", "--wipe-partitions", "always", device], input=beside(table, space), text=True)
    run(["udevadm", "settle"])
    after = read_table(device)
    old = {part["node"] for part in table["partitions"]}
    new = [part["node"] for part in sorted((after or {}).get("partitions", []), key=lambda part: part["start"]) if part["node"] not in old]
    if not after or not keeps(table, after) or len(new) != 2:
        raise Stop(f"The other partitions of {device} are not as they were. Do not restart. Put them back with:\n  sudo sfdisk {device} < {saved}")
    return new[0], new[1], saved


def remove_added(device, table, nodes):
    """After a failed installation: give the free space back, so that it can be tried again."""
    numbers = [re.search(r"\d+$", node).group() for node in nodes]
    subprocess.run(["sfdisk", "--quiet", "--delete", device, *numbers])
    subprocess.run(["udevadm", "settle"])
    after = read_table(device)
    if after and keeps(table, after) and len(after["partitions"]) == len(table["partitions"]):
        print("The free space is free again. Everything else on the disk is as it was.")


def format_root(root, choices, secret):
    """The file system of the new system, inside an encrypted part when that is chosen."""
    if secret is not None:
        run(["cryptsetup", "luksFormat", "--batch-mode", "--type", "luks2", "--key-file", "-", root], input=secret, text=True)
        run(["cryptsetup", "open", "--key-file", "-", root, MAPPED], input=secret, text=True)
        root = f"/dev/mapper/{MAPPED}"
    if choices["layout"] == "ext4":
        run(["mkfs.ext4", "-q", "-F", "-L", "nixos", root])
    else:
        run(["mkfs.btrfs", "--quiet", "--force", "--label", "nixos", root])
    return root


def room_and_swap(choices):
    """A part of its own for /home, so that earlier versions hold your files only, and the swap file."""
    btrfs = choices["layout"] == "btrfs"
    if btrfs:
        run(["btrfs", "--quiet", "subvolume", "create", MOUNT / "home"])
    if not choices["swap"]:
        return
    size, file = f"{choices['swap']}G", MOUNT / "swap/swapfile"
    if btrfs:
        run(["btrfs", "--quiet", "subvolume", "create", MOUNT / "swap"])
        run(["btrfs", "--quiet", "filesystem", "mkswapfile", "--size", size, file])
    else:
        file.parent.mkdir()
        run(["fallocate", "--length", size, file])
        file.chmod(0o600)
        run(["mkswap", "--quiet", file])
    file.parent.chmod(0o700)


@contextlib.contextmanager
def hands_off(disk):
    """Keep the file manager from opening the partitions while this program changes them."""
    HANDS_OFF.parent.mkdir(parents=True, exist_ok=True)
    HANDS_OFF.write_text(f'SUBSYSTEM=="block", KERNEL=="{disk}*", ENV{{UDISKS_IGNORE}}="1"\n')
    subprocess.run(["udevadm", "control", "--reload"])
    try:
        yield
    finally:
        subprocess.run(["udevadm", "settle"])
        HANDS_OFF.unlink(missing_ok=True)
        subprocess.run(["udevadm", "control", "--reload"])


def install(args):
    source = Path(args.source)
    profile = json.loads((source / "profile.json").read_text())
    profile.setdefault("name", "daw-os")
    profile["locale"] = {"timeZone": "Europe/Amsterdam", "language": "en_US", "keyboard": "us", **profile.get("locale", {})}
    uefi = Path("/sys/firmware/efi").is_dir()
    plan = choose(args, profile, uefi)
    check_internet(args.nix_option)
    with hands_off(plan["disk"]["name"]):
        close_opened(plan["disk"]["name"])
        carry_out(args, source, profile, uefi, plan)


def carry_out(args, source, profile, uefi, plan):
    disk, user, choices, secret = plan["disk"], plan["user"], plan["choices"], plan["secret"]
    extra = secret is not None and not uefi  # a partition for the kernels
    device, boot, root = f"/dev/{disk['name']}", partition(disk["name"], 2 if extra else 1), partition(disk["name"], 3 if extra else 2)

    print("\n1 of 5  Prepare the disk")
    saved, done = None, False
    if plan["space"]:
        boot, root, saved = use_free_space(device, plan["table"], plan["space"])
    else:
        for part in children(disk):
            run(["wipefs", "--all", "--quiet", f"/dev/{part['name']}"])
        run(["wipefs", "--all", "--quiet", device])
        run(["sfdisk", "--quiet", "--wipe", "always", device], input=layout(uefi, secret is not None), text=True)
        run(["udevadm", "settle"])
    for _ in range(50):
        if os.path.exists(root):
            break
        time.sleep(0.2)
    if uefi:
        run(["mkfs.vfat", "-F", "32", "-n", "BOOT", boot])
    elif extra:
        run(["mkfs.ext4", "-q", "-F", "-L", "boot", boot])
    MOUNT.mkdir(parents=True, exist_ok=True)
    try:
        mapped = format_root(root, choices, secret)
        run(["udevadm", "settle"])
        run(["mount", "-o", "compress=zstd,noatime" if choices["layout"] == "btrfs" else "noatime", mapped, MOUNT])
        if uefi or extra:
            (MOUNT / "boot").mkdir()
            run(["mount", *(["-o", "umask=0077"] if uefi else []), boot, MOUNT / "boot"])
        room_and_swap(choices)

        print("\n2 of 5  Write the settings")
        project = MOUNT / "etc/nixos"
        project.parent.mkdir(parents=True)
        shutil.copytree(source, project, symlinks=True)
        for path in [project, *project.rglob("*")]:
            if not path.is_symlink():
                path.chmod(path.stat().st_mode | 0o200)
        profile["name"], profile["locale"], profile["install"] = plan["host"], plan["locale"], choices
        (project / "profile.json").write_text(json.dumps(profile, indent=2) + "\n")
        hardware = read(["nixos-generate-config", "--root", str(MOUNT), "--show-hardware-config"])
        (project / "hosts/hardware-configuration.nix").write_text(hardware)
        (project / "hosts/local.nix").write_text(local_module(user, uefi, stable_name(disk["name"]), choices["swap"], plan["clock"], secret is not None, windows_start(plan)))
        # Nix sees only what git tracks, and git remembers every later change.
        git = ["git", "-C", project, "-c", "user.name=DAW-OS", "-c", "user.email=root@localhost"]
        run(["git", "-C", project, "init", "--quiet"])
        if saved:
            shutil.copy(saved, project / "partitions-before.sfdisk")
        run([*git, "add", "--all"])
        run([*git, "commit", "--quiet", "--message", "Installed"])

        print("\n3 of 5  Copy the system. This takes a while.")
        if NIXPKGS.exists():
            run(["nix", "--extra-experimental-features", "nix-command", "copy", "--no-check-sigs", "--to", MOUNT, NIXPKGS.resolve(),
                 *(path.resolve() for path in sorted(INPUTS.glob("*")))])
        run(["nixos-install", "--root", MOUNT, "--flake", f"{project}#installed", "--no-root-passwd", "--no-channel-copy",
             *args.nix_option])

        if choices["secureBoot"]:
            # Microsoft's keys stay, because the firmware of many graphics cards is signed with them,
            # and those of the maker of the computer, when it has a list of them.
            own = ["--firmware-builtin"] if list(SETUP_MODE.parent.glob("dbDefault-*")) else []
            run(["nixos-enter", "--root", MOUNT, "--", "sbctl", "enroll-keys", "--microsoft", *own])

        print("\n4 of 5  Set your password")
        hashed = subprocess.run(["mkpasswd", "--method=yescrypt", "--stdin"], input=plan["password"], capture_output=True, text=True)
        shadow = MOUNT / "etc/shadow"
        if hashed.returncode != 0:
            raise Stop("The password could not be prepared: " + hashed.stderr.strip())
        shadow.write_text(with_password(shadow.read_text(), user, hashed.stdout.strip()))

        print("\n5 of 5  Check")
        menu = "grub/grub.cfg" if not uefi else "limine/limine.conf" if choices["bootLoader"] == "limine" else "loader/entries/*.conf"
        if not list((MOUNT / "boot").glob(menu)):
            raise Stop("The boot loader was not written, so this disk will not start.")
        if choices["secureBoot"] and in_setup_mode():
            raise Stop("This computer did not take the keys for Secure Boot. Install again without it.")
        run(["sync"])
        done = True
    finally:
        if os.path.ismount(MOUNT):
            subprocess.run(["umount", "--recursive", str(MOUNT)])
        if secret is not None and os.path.exists(f"/dev/mapper/{MAPPED}"):
            subprocess.run(["cryptsetup", "close", MAPPED])
        if saved and not done:
            remove_added(device, plan["table"], [boot, root])
    print(f"\nDone. Take out the USB stick, restart, and sign in as {user}.")
    print("Your settings are in /etc/nixos on the new system.")
    if secret is not None:
        print("\nThe start of the disk holds what the password opens. One damaged spot there, and everything is lost."
              f"\nSo keep a copy of that part on a USB stick, not on this computer:"
              f"\n  sudo cryptsetup luksHeaderBackup {root} --header-backup-file daw-os-disk.img"
              "\nThat copy, together with the password, opens the disk. Store it as safely as a key.")
    if choices["secureBoot"]:
        print("\nTurn Secure Boot on in the firmware settings, if it is still off.")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--disk", help="name of the disk, such as sda")
    parser.add_argument("--confirm", help="the same name again: erase it without asking")
    parser.add_argument("--user")
    parser.add_argument("--host")
    parser.add_argument("--password-file")
    parser.add_argument("--answers", metavar="FILE", help="a JSON file with answers; see the guide")
    parser.add_argument("--source", default=SOURCE, help=argparse.SUPPRESS)
    parser.add_argument("--nix-option", nargs=argparse.REMAINDER, default=[], help="everything after this goes to nixos-install")
    args = parser.parse_args()
    if os.geteuid() != 0:
        print("This needs administrator rights: sudo daw-os-install", file=sys.stderr)
        return 1
    try:
        args.answers = read_answers(args.answers, {0, int(os.environ.get("SUDO_UID", 0))}) if args.answers else {}
        args.disk = args.disk or args.answers.get("disk")
        args.quiet = args.disk is not None  # the rest has defaults then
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
