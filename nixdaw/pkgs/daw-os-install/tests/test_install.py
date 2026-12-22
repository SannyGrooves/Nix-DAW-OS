import re
import sys
import unittest
from pathlib import Path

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


if __name__ == "__main__":
    unittest.main()
