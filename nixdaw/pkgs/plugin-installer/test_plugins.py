"""Bulk installing, with a stand-in for Wine that notes how it was called."""
import json
import os
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
MSI = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"\0" * 64
INNO = b"MZ" + b"\0" * 5000 + b"Inno Setup Setup Data (6.2.0)"
NSIS = b"MZ" + b"\0" * 5000 + b"\xef\xbe\xad\xdeNullsoftInst"

WINE = """#!{python}
import json, os, sys, time
from pathlib import Path
home = Path(os.environ["HOME"])
prefix = home / (".wine-vst" if "vst" in sys.argv[0] else ".wine")
(prefix / "drive_c/windows/system32").mkdir(parents=True, exist_ok=True)
with open(home / "calls", "a") as calls:
    calls.write(json.dumps([Path(sys.argv[0]).name, *sys.argv[1:]]) + "\\n")
what = " ".join(sys.argv[1:])
if "slow" in what:
    (home / "started").touch()
    time.sleep(60)
if "wineboot" not in what and "empty" not in what:
    folder = prefix / "drive_c/Program Files/Common Files/VST3"
    folder.mkdir(parents=True, exist_ok=True)
    file = [a for a in sys.argv if a.endswith((".exe", ".msi"))][0]
    (folder / (file.replace("\\\\", "/").split("/")[-1].split(".")[0] + ".vst3")).touch()
sys.exit(67 if "broken" in what else 194 if "restart" in what else 0)
"""


class Plugins(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.home = Path(self.folder.name)
        bin = self.home / "bin"
        bin.mkdir()
        for name in ("wine-vst", "nixdaw-wine"):
            (bin / name).write_text(WINE.format(python=sys.executable))
        (bin / "yabridgectl").write_text(f"#!/bin/sh\necho yabridgectl \"$@\" >> {self.home}/yabridge\n"
                                         "echo it speaks\nsleep 20 &\n")  # as Wine's server does
        for path in bin.iterdir():
            path.chmod(0o755)
        self.image = self.home / "image"
        self.image.mkdir()
        self.environment = {**os.environ, "HOME": str(self.home), "PATH": f"{bin}:{os.environ['PATH']}", "NIXDAW_PLUGINS": str(self.image)}
        for name in ("XDG_DATA_HOME", "WINEPREFIX", "NIXDAW_VST_PREFIX"):
            self.environment.pop(name, None)

    def tearDown(self):
        self.folder.cleanup()

    def put(self, **files):
        names = []
        for name, content in files.items():
            file = name.replace("_", ".")
            (self.image / file).write_bytes(content)
            names.append({"name": name.split("_")[0].title(), "file": file})
        (self.image / "names.json").write_text(json.dumps(names))

    def ask(self, *arguments):
        done = subprocess.run([sys.executable, HERE / "plugins.py", *arguments], env=self.environment, capture_output=True, text=True, timeout=30)
        self.assertEqual(done.stderr, "")
        return done.returncode, done.stdout

    def calls(self):
        return [json.loads(line) for line in (self.home / "calls").read_text().splitlines()]

    def test_everything_on_the_image_runs_without_questions(self):
        self.put(synth_exe=INNO, delay_exe=NSIS, reverb_msi=MSI)
        code, out = self.ask("install", "--all")
        self.assertEqual(code, 0, out)
        self.assertEqual(self.calls(), [
            ["wine-vst", "wineboot", "--init"],
            ["wine-vst", f"{self.image}/synth.exe", "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/SP-"],
            ["wine-vst", f"{self.image}/delay.exe", "/S"],
            ["wine-vst", "msiexec", "/i", "Z:" + f"{self.image}/reverb.msi".replace("/", "\\"), "/qn", "/norestart"],
        ])
        self.assertIn("synth.exe: installed. New: synth.", out)
        self.assertIn("3 of 3 installed.", out)
        self.assertEqual((self.home / "yabridge").read_text().splitlines(),
                         [f"yabridgectl add {self.home}/.wine-vst/drive_c/Program Files/Common Files/VST3", "yabridgectl sync"])

    def test_yabridge_stays_out_of_links_to_the_whole_disk(self):
        self.put(synth_exe=INNO)
        links = self.home / ".wine-vst/drive_c/Program Files/Common Files/VST3/Maker/.REPARSE_POINT"
        links.mkdir(parents=True)
        started = time.time()
        _, out = self.ask("install", "--all")
        self.assertLess(time.time() - started, 15)
        self.assertIn("it speaks", out)
        self.assertEqual((self.home / "yabridge").read_text().splitlines()[1:], [f"yabridgectl blacklist add {links}", "yabridgectl sync"])

    def test_one_that_fails_does_not_stop_the_rest(self):
        self.put(broken_exe=NSIS, synth_exe=INNO, restart_msi=MSI)
        code, out = self.ask("install", "--all")
        self.assertEqual(code, 1)
        self.assertIn("broken.exe: the installer stopped with code 67.", out)
        self.assertIn("2 of 3 installed. Not installed: broken.exe.", out)
        listed = {e["name"]: e["installed"] for e in json.loads(self.ask("list")[1])["installers"]}
        self.assertEqual(listed, {"Broken": [], "Synth": ["linux"], "Restart": ["linux"]})

    def test_windows_programs_have_their_own_place(self):
        self.put(synth_exe=INNO)
        self.ask("install", "--for", "windows", "--ask", str(self.image / "synth.exe"))
        self.assertEqual(self.calls()[1:], [["nixdaw-wine", f"{self.image}/synth.exe"]])
        self.assertFalse((self.home / "yabridge").exists())

    def test_an_unknown_installer_shows_its_window(self):
        self.put(odd_exe=b"MZ" + b"\0" * 100, empty_exe=INNO)
        _, out = self.ask("install", "--all")
        self.assertEqual(self.calls()[1], ["wine-vst", f"{self.image}/odd.exe"])
        self.assertIn("Follow its window", out)
        self.assertIn("empty.exe: the installer finished, but no new 64-bit plug-in was found.", out)

    def test_other_files_are_refused(self):
        self.put(script_exe=b"#!/bin/sh")
        code, out = self.ask("install", "--all", "/nowhere/x.exe")
        self.assertEqual(code, 1)
        self.assertIn("script.exe: this is not a Windows installer.", out)
        self.assertIn("x.exe: the file is not there.", out)
        self.assertFalse((self.home / "calls").exists())

    def test_skip_stops_the_installer_too(self):
        self.put(slow_exe=INNO)
        process = subprocess.Popen([sys.executable, HERE / "plugins.py", "install", "--all"], env=self.environment, stdout=subprocess.DEVNULL)
        end = time.time() + 20
        while not (self.home / "started").exists() and time.time() < end:
            time.sleep(0.05)
        process.send_signal(signal.SIGTERM)
        self.assertEqual(process.wait(10), 143)
        self.assertEqual(subprocess.run(["pgrep", "-f", f"{self.home}/bin/wine-vst"], capture_output=True).stdout, b"")

    def test_an_image_without_installers(self):
        self.assertEqual(json.loads(self.ask("list")[1]), {"yabridge": True, "installers": []})


if __name__ == "__main__":
    unittest.main()
