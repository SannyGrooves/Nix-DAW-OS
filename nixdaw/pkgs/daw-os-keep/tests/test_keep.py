import struct
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import keep  # noqa: E402

GIB = 1024 ** 3 // 512


def sector(*partitions):
    table = b"".join(b"\x80\0\0\0" + bytes([kind]) + b"\0\0\0" + struct.pack("<II", start, size) for kind, start, size in partitions)
    return b"boot code".ljust(keep.TABLE, b"\x90") + table.ljust(64, b"\0") + b"\x55\xaa"


ISO = sector((0, 0, 8568000), (0xEF, 252, 6144))  # as in a real one


class Room(unittest.TestCase):
    def test_only_the_third_entry_changes(self):
        after, first, size = keep.with_room(ISO, 32 * GIB)
        self.assertEqual(len(after), 512)
        self.assertEqual([at for at in range(512) if after[at] != ISO[at] and not 478 <= at < 494], [])
        self.assertEqual(keep.entries(after)[:2], keep.entries(ISO)[:2])
        self.assertEqual(keep.entries(after)[2], (0x83, first, size))
        self.assertGreaterEqual(first, 8568000)
        self.assertEqual((first % 2048, size % 2048), (0, 0))
        self.assertLessEqual(first + size, 32 * GIB)

    def test_a_very_large_disk(self):
        _, first, size = keep.with_room(ISO, 5000 * GIB)
        self.assertLess(size, 2 ** 32)

    def test_when_it_is_refused(self):
        full, _, _ = keep.with_room(ISO, 32 * GIB)
        for bad, sectors in ((ISO, 5 * GIB - GIB // 2), (full, 32 * GIB), (bytes(512), 32 * GIB), (sector((0xEE, 1, 100)), 32 * GIB),
                             (sector((7, 2048, 100000)), 32 * GIB), (sector((0, 0, 100), (0xEF, 2, 3), (0, 0, 0), (7, 5, 5)), 32 * GIB)):
            with self.assertRaises(keep.Stop):
                keep.with_room(bad, sectors)


if __name__ == "__main__":
    unittest.main()
