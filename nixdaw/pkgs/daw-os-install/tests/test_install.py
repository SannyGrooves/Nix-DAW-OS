import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import install  # noqa: E402

GIB = install.GIB


def disk(name, size=500, **more):
    return {"name": name, "size": size * GIB, "type": "disk", "ro": False, "model": "Test", "tran": "sata", "fstype": None, "label": None, "mountpoints": [None], **more}


class Disks(unittest.TestCase):
    def names(self, *devices):
        return [d["name"] for d in install.usable_disks(devices)]

    def test_the_stick_the_image_runs_from_is_never_offered(self):
        stick = disk("sdb", 32, tran="usb", fstype="iso9660", children=[disk("sdb1", 5, type="part", fstype="iso9660", mountpoints=["/iso"])])
        unmounted = disk("sdc", 32, tran="usb", children=[disk("sdc1", 5, type="part", fstype="iso9660")])
        self.assertEqual(self.names(disk("sda"), stick, unmounted), ["sda"])

    def test_disks_in_use_and_things_that_are_no_disk_are_left_out(self):
        used = disk("sdd", children=[disk("sdd2", type="part", children=[disk("dm-0", type="crypt", mountpoints=["/data"])])])
        swap = disk("sde", children=[disk("sde1", type="part", mountpoints=["[SWAP]"])])
        self.assertEqual(self.names(used, swap, disk("zram0"), disk("loop0", type="loop"), disk("sr0", type="rom"), disk("sdf", ro=True), disk("nvme0n1")), ["nvme0n1"])

    def test_a_missing_disk_is_explained(self):
        opened = disk("sda", children=[disk("sda3", type="part", mountpoints=["/run/media/nixos/Windows"])])
        mine = disk("sdc", children=[disk("sdc1", type="part", mountpoints=["/mnt/songs"])])
        disks = [opened, disk("sdb"), disk("zram0", mountpoints=["[SWAP]"]), mine]
        self.assertEqual(install.in_use(disks), "sdc is in use (/mnt/songs)")
        self.assertEqual([d["name"] for d in install.usable_disks(disks)], ["sda", "sdb"])

    def test_the_description_shows_what_would_be_lost(self):
        text = install.describe(disk("sda", children=[disk("sda1", 499, type="part", fstype="ntfs", label="Windows")]))
        self.assertIn("ntfs “Windows”, 499 GiB", text)

    def test_partition_names(self):
        self.assertEqual([install.partition(d, 2) for d in ("sda", "nvme0n1", "mmcblk0", "vda")], ["/dev/sda2", "/dev/nvme0n1p2", "/dev/mmcblk0p2", "/dev/vda2"])


class Files(unittest.TestCase):
    def test_names(self):
        for good in ("studio", "jan_2", "a"):
            self.assertIsNone(install.valid("user", good))
        for bad in ("root", "Jan", "a b", "-x", "", "a;b", "é"):
            self.assertIsNotNone(install.valid("user", bad), bad)

    def test_names_of_the_system_are_refused(self):
        accounts = [mock.Mock(pw_name="gdm", pw_uid=132), mock.Mock(pw_name="nixbld1", pw_uid=30001), mock.Mock(pw_name="jan", pw_uid=1000)]
        with mock.patch.object(install.pwd, "getpwall", return_value=accounts):
            self.assertIn("system", install.valid("user", "gdm"))
            self.assertIn("system", install.valid("user", "nixbld1"))
            self.assertIsNone(install.valid("user", "jan"))

    def test_without_internet_nothing_is_erased(self):
        asked = []
        def fails(address, timeout):
            asked.append(address)
            raise OSError("no route")
        with mock.patch.object(install.time, "sleep"), mock.patch.object(install.urllib.request, "urlopen", fails):
            for options in ([], ["--option", "substituters", "http://10.0.2.2:8088"]):
                with self.assertRaisesRegex(install.Stop, "Nothing was changed"):
                    install.check_internet(options)
        self.assertEqual(asked, ["https://cache.nixos.org/nix-cache-info"] * 3 + ["http://10.0.2.2:8088/nix-cache-info"] * 3)

    def test_text_cannot_leave_a_nix_string(self):
        self.assertEqual(install.nix_string('a"${b}\\'), '"a\\"\\${b}\\\\"')

    def test_password_goes_to_the_right_user(self):
        shadow = "root:!:1::::::\njan:!:20444:0:99999:7:::\njanny:!:1::::::\n"
        self.assertEqual(install.with_password(shadow, "jan", "$y$x"), shadow.replace("jan:!", "jan:$y$x"))
        with self.assertRaises(install.Stop):
            install.with_password(shadow, "piet", "$y$x")

    def test_only_old_computers_get_grub(self):
        self.assertNotIn("grub", install.local_module("jan", True, "/dev/x"))
        old = install.local_module("jan", False, "/dev/disk/by-id/ata-x")
        self.assertRegex(old, r'grub = \{ enable = true; device = "/dev/disk/by-id/ata-x"')
        self.assertIsNone(re.search(r"type=uefi", install.layout(False)))


class Choices(unittest.TestCase):
    def wrong(self, uefi=True, setup=True, size=500, **changes):
        return install.problem_with({**install.CHOICES, **changes}, uefi, setup, size * GIB)

    def test_what_goes_together(self):
        for good in ({}, {"encrypt": "yes", "swap": 64, "snapshots": True}, {"layout": "ext4"}, {"bootLoader": "limine", "secureBoot": True}):
            self.assertIsNone(self.wrong(**good), good)
        for bad in ({"layout": "ext4", "snapshots": True}, {"secureBoot": True}, {"swap": 65}, {"swap": True}, {"swap": -1}, {"swap": 60, "size": 100},
                    {"encrypt": True}, {"encrypt": "maybe"}, {"autoLogin": 1}, {"layout": ["btrfs"]}, {"bootLoader": "limine", "uefi": False},
                    {"bootLoader": "limine", "secureBoot": True, "setup": False}):
            self.assertIsNotNone(self.wrong(**bad), bad)

    def test_an_encrypted_disk_through_bios_has_a_place_for_the_kernels(self):
        self.assertEqual([install.layout(uefi, encrypt).count("type=") for uefi in (True, False) for encrypt in (True, False)], [2, 2, 3, 2])

    def test_what_belongs_to_this_computer(self):
        text = install.local_module("jan", True, "/dev/x", 8, True, True)
        for part in ('device = "/swap/swapfile"', "hardwareClockInLocalTime = true", 'crypttabExtraOpts = [ "tries=0" ]'):
            self.assertIn(part, text)
        self.assertNotIn("luks", install.local_module("jan", True, "/dev/x"))


class FreeSpace(unittest.TestCase):
    MIB = 2048  # sectors

    def table(self, *partitions, size=500):
        return {"label": "gpt", "id": "X", "firstlba": 34, "lastlba": size * 1024 * self.MIB - 34, "sectorsize": 512,
                "partitions": [{"node": f"/dev/sda{n}", "start": start * self.MIB, "size": length * self.MIB, "type": kind, "uuid": f"{n}" * 36, "name": name}
                               for n, start, length, kind, name in partitions]}

    def windows(self):
        esp = "C12A7328-F81F-11D2-BA4B-00A0C93EC93B"
        return self.table((1, 1, 100, esp, "EFI"), (2, 101, 16, "MSR", ""), (3, 117, 200 * 1024, "NTFS", "Basic data"), (4, 499 * 1024, 800, "WinRE", ""))

    def test_the_empty_parts(self):
        spaces = install.free_spaces(self.windows())
        self.assertEqual(spaces[0], ((117 + 200 * 1024) * self.MIB, (499 * 1024 - 117 - 200 * 1024) * self.MIB))
        for start, size in spaces:
            self.assertEqual((start % self.MIB, size % self.MIB), (0, 0))
            for part in self.windows()["partitions"]:
                self.assertTrue(start + size <= part["start"] or start >= part["start"] + part["size"])

    def test_when_it_is_refused(self):
        disk = {"size": 500 * GIB}
        self.assertIsNone(install.why_not_beside(disk, self.windows(), True))
        self.assertIn("BIOS", install.why_not_beside(disk, self.windows(), False))
        self.assertIn("MBR", install.why_not_beside(disk, {**self.windows(), "label": "dos"}, True))
        self.assertIn("Shrink", install.why_not_beside(disk, self.table((1, 1, 499 * 1024, "NTFS", "")), True))

    def test_a_change_of_another_partition_is_seen(self):
        before = self.windows()
        more = {"node": "/dev/sda5", "start": 1, "size": 1}
        self.assertTrue(install.keeps(before, {**before, "partitions": [*before["partitions"], more]}))
        for key, value in (("start", 5), ("size", 5), ("type", "x"), ("name", "x"), ("uuid", "x")):
            changed = [dict(part) for part in before["partitions"]]
            changed[2][key] = value
            self.assertFalse(install.keeps(before, {**before, "partitions": changed}), key)
        self.assertFalse(install.keeps(before, {**before, "partitions": before["partitions"][:3]}))

    def test_a_sleeping_windows_is_refused(self):
        windows = disk("sda", children=[disk("sda3", type="part", fstype="ntfs")])
        for code in (14, 15, 13):
            with mock.patch.object(install.subprocess, "run", return_value=mock.Mock(returncode=code)), self.assertRaises(install.Stop):
                install.check_windows(windows)
        with mock.patch.object(install.subprocess, "run", return_value=mock.Mock(returncode=0)):
            self.assertFalse(install.check_windows(windows))
        self.assertTrue(install.check_windows(disk("sda", children=[disk("sda3", type="part", fstype="BitLocker")])))

    @unittest.skipUnless(shutil.which("sfdisk"), "needs sfdisk")
    def test_with_a_real_partition_table(self):
        with tempfile.TemporaryDirectory() as folder:
            image = f"{folder}/disk"
            with open(image, "wb") as file:
                file.truncate(100 * GIB)
            old = 'label: gpt\nsize=100MiB, type=uefi, name="EFI"\nsize=16MiB, type=E3C9E316-0B5C-4DB8-817D-F92DF00215AE\nsize=40GiB, type=EBD0A0A2-B9E5-4433-87C0-68B6B72699C7, name="Basic data"\nstart=99GiB, size=800MiB, type=DE94BBA4-06D1-4D40-A16A-BFD50179D6AC, attrs="RequiredPartition GUID:63"\n'
            subprocess.run(["sfdisk", "--quiet", image], input=old, text=True, check=True)
            table = install.read_table(image)
            space = install.free_spaces(table)[0]
            with mock.patch.object(install.Path, "mkdir"), mock.patch.object(install.Path, "write_text"), mock.patch.object(install, "run", self.without_udev):
                boot, root, _ = install.use_free_space(image, table, space)
            after = {p["node"]: p for p in install.read_table(image)["partitions"]}
            self.assertEqual(len(after), 6)
            self.assertEqual((after[boot]["size"] * 512, after[boot]["type"]), (GIB, table["partitions"][0]["type"]))
            self.assertEqual(after[boot]["start"] + after[boot]["size"], after[root]["start"])
            self.assertEqual(after[root]["start"] + after[root]["size"], sum(space))
            real = subprocess.run
            with mock.patch.object(install.subprocess, "run", lambda argv, **options: argv[0] == "udevadm" or real(argv, **options)):
                install.remove_added(image, table, [boot, root])
            self.assertEqual(install.read_table(image), table)

    @staticmethod
    def without_udev(argv, **options):
        if argv[0] != "udevadm":
            subprocess.run([str(a) for a in argv], check=True, **options)


class Answers(unittest.TestCase):
    def read(self, text, mode=0o600, owners=None):
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder) / "answers.json"
            file.write_text(text)
            file.chmod(mode)
            return install.read_answers(file, {os.getuid()} if owners is None else owners)

    def test_a_password_must_be_private(self):
        secret = '{"user": "jan", "password": "x"}'
        self.assertEqual(self.read(secret)["password"], "x")
        self.assertEqual(self.read('{"user": "jan"}', 0o644), {"user": "jan"})
        for mode in (0o640, 0o604, 0o620):
            with self.assertRaises(install.Stop):
                self.read(secret, mode)
        with self.assertRaises(install.Stop):
            self.read(secret, owners={os.getuid() + 1})

    def test_mistakes_are_named(self):
        for text in ("[]", "{", '{"pasword": "x"}'):
            with self.assertRaises(install.Stop):
                self.read(text)


class Encryption(unittest.TestCase):
    def test_the_password_is_never_on_a_command_line(self):
        ran = []
        with mock.patch.object(install, "run", lambda argv, **options: ran.append((argv, options))):
            root = install.format_root("/dev/sda2", {**install.CHOICES}, "geheim-42")
        self.assertEqual(root, "/dev/mapper/daw-os")
        self.assertNotIn("geheim-42", str([argv for argv, _ in ran]))
        self.assertEqual([options.get("input") for _, options in ran], ["geheim-42", "geheim-42", None])


if __name__ == "__main__":
    unittest.main()
