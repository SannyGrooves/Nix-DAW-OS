import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools/studio"))
import progress  # noqa: E402

MIB = progress.MIB


def event(action, number, **more):
    return "@nix " + json.dumps({"action": action, "id": number, **more}) + "\n"


class BuildProgress(unittest.TestCase):
    def setUp(self):
        self.build = progress.Build()

    def feed(self, *lines):
        return [text for line in lines for text in self.build.read(line)]

    def test_downloads_count_packages_and_bytes(self):
        self.feed(event("start", 1, type=103), event("result", 1, type=105, fields=[1, 4, 1, 0]), event("start", 9, type=0),
                  event("result", 9, type=106, fields=[101, 400 * MIB]),
                  event("start", 2, type=101), event("result", 2, type=105, fields=[100 * MIB, 100 * MIB, 0, 0]), event("stop", 2),
                  event("start", 3, type=101), event("result", 3, type=105, fields=[100 * MIB, 200 * MIB, 0, 0]))
        self.assertEqual(self.build.state(), {"percent": 50, "text": "Downloading: 1 of 4 packages, 200 MiB of 400 MiB"})

    def test_parts_and_their_log(self):
        name = "/nix/store/" + "a" * 32 + "-etc.drv"
        shown = self.feed(event("start", 1, type=104), event("result", 1, type=105, fields=[3, 12, 1, 0]),
                          event("start", 2, type=105, fields=[name, "", 1, 1]), event("result", 2, type=101, fields=["hello"]))
        self.assertEqual(shown, ["building etc", "etc> hello"])
        self.assertEqual(self.build.state(), {"percent": 25, "text": "Building: 3 of 12 parts. Now: etc"})

    def test_the_iso_itself(self):
        start = event("start", 2, type=105, fields=["/nix/store/" + "a" * 32 + "-x.iso.drv"])
        self.feed(start, event("result", 2, type=101, fields=["Packing [##------------------] 12%  1.6 of 13.4 GiB, 3 min gone, about 22 min left"]))
        self.assertEqual(self.build.state(), {"percent": 12, "text": "Packing the system: 1.6 of 13.4 GiB, 3 min gone, about 22 min left"})
        self.feed(event("result", 2, type=101, fields=["xorriso : UPDATE :  61.34% done, estimate finish Tue Dec 22 19:00:00 2026"]))
        self.assertEqual(self.build.state(), {"percent": 61, "text": "Writing the ISO file"})
        self.feed(event("stop", 2))
        self.assertIsNone(self.build.state())

    def test_messages_and_odd_lines(self):
        self.assertEqual(self.feed(event("msg", 0, level=0, msg="\x1b[31;1merror:\x1b[0m no\nmore"), event("msg", 0, level=5, msg="noise"), "plain\n", "@nix {broken\n"),
                         ["error: no", "more", "plain"])

    def test_it_does_not_repeat_itself(self):
        now = [0.0]
        self.build.clock = lambda: now[0]
        self.feed(event("start", 1, type=104), event("result", 1, type=105, fields=[1, 2, 0, 0]))
        self.assertIsNotNone(self.build.changed())
        now[0] = 1
        self.assertIsNone(self.build.changed())
        self.feed(event("result", 1, type=105, fields=[2, 3, 0, 0]))
        self.assertEqual(self.build.changed()["percent"], 66)


class PackingLines(unittest.TestCase):
    def test_script_and_page_agree(self):
        done = subprocess.run(["bash", str(ROOT / "modules/iso-progress.sh"), "13722"], input="0\n0\n43\nHello\n100\n", capture_output=True, text=True, check=True)
        lines = done.stdout.splitlines()
        self.assertEqual(lines[0], "Packing the system into the ISO: 13.4 GiB. This is the longest step.")
        self.assertEqual(len(lines), 5)  # the second 0 is left out
        self.assertEqual(lines[3], "Hello")
        found = progress.PACKING.fullmatch(lines[2])
        self.assertEqual(found[1], "43")
        # A slow computer may need a second more: then the numbers are not 0.
        self.assertRegex(found[2], r"^5\.7 of 13\.4 GiB, [0-3] s gone, about [0-5] s left")

    def test_a_long_percent_still_shows_life(self):
        script = f"(echo 7; sleep 2.5; echo 8) | HEARTBEAT=1 bash {ROOT}/modules/iso-progress.sh 1024"
        done = subprocess.run(["bash", "-c", script], capture_output=True, text=True, check=True)
        self.assertEqual([progress.PACKING.fullmatch(line)[1] for line in done.stdout.splitlines()[1:]], ["7", "7", "7", "8"])


if __name__ == "__main__":
    unittest.main()
