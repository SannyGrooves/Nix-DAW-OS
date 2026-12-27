import os
import re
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
