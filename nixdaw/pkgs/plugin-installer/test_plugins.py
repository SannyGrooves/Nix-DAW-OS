"""Bulk installing, with a stand-in for Wine that notes how it was called."""
import hashlib
import json
import os
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

import kinds
from test_ready import SO, dll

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
if "wineboot" not in what and "empty" not in what and "winetricks" not in sys.argv[0]:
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
        for name in ("wine-vst", "nixdaw-wine", "nixdaw-winetricks"):
            (bin / name).write_text(WINE.format(python=sys.executable))
        (bin / "yabridgectl").write_text(f"#!/bin/sh\necho yabridgectl \"$@\" >> {self.home}/yabridge\n"
                                         "echo it speaks\nsleep 20 &\n")  # as Wine's server does
        (bin / "notify-send").write_text(f"#!/bin/sh\necho \"$@\" >> {self.home}/notices\necho 7\n")
        for path in bin.iterdir():
            path.chmod(0o755)
        self.image = self.home / "image"
        self.image.mkdir()
        self.environment = {**os.environ, "HOME": str(self.home), "PATH": f"{bin}:{os.environ['PATH']}", "NIXDAW_PLUGINS": str(self.image),
                            "NIXDAW_SETTLE": "0", "NIXDAW_ONLINE": "0", "NIXDAW_ROUTES": str(self.home / "routes")}
        (self.home / "routes").write_text("Iface Destination\neth0 00000000 0202000A\n")
        for name in ("XDG_DATA_HOME", "WINEPREFIX", "NIXDAW_VST_PREFIX"):
            self.environment.pop(name, None)

    def tearDown(self):
        self.folder.cleanup()

    def put(self, **files):
        names = []
        for name, content in files.items():
            file = name.replace("_", ".")
            (self.image / file).write_bytes(content)
            names.append({"name": name.split("_")[0].title(), "file": file, "sha256": hashlib.sha256(content).hexdigest()})
        self.describe(names)
        return names

    def describe(self, installers, parts=()):
        (self.image / "names.json").write_text(json.dumps({"installers": installers, "parts": list(parts)}))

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

    def test_the_first_start_does_what_was_marked_and_does_it_once(self):
        synth, delay, odd, later = self.put(synth_exe=INNO, delay_exe=NSIS, odd_exe=b"MZ" + b"\0" * 100, later_exe=NSIS)
        synth.update(firstStart=True, target="both")
        delay.update(firstStart=True, switches='/S /D=C:\\Delay /v"/a b"', target="windows")
        odd.update(firstStart=True)
        self.describe([synth, delay, odd, later], ["vcrun2022"])
        code, out = self.ask("first-start")
        self.assertEqual(code, 0)
        self.assertEqual([c for c in self.calls() if "wineboot" not in c], [
            ["nixdaw-winetricks", "linux", "vcrun2022"],
            ["nixdaw-winetricks", "windows", "vcrun2022"],
            ["wine-vst", f"{self.image}/synth.exe", "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/SP-"],
            ["nixdaw-wine", f"{self.image}/synth.exe", "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/SP-"],
            ["nixdaw-wine", f"{self.image}/delay.exe", "/S", "/D=C:\\Delay", "/v/a b"],
        ])
        self.assertIn("5 of 6 installed. Not installed: Odd.", out)
        self.assertIn("odd.exe: it has to ask its questions.", out)
        self.assertIn("5 of 6 installed", (self.home / ".local/share/nixdaw/first-start.log").read_text())
        notices = (self.home / "notices").read_text().splitlines()
        self.assertIn("6 of 6: Odd", notices[-2])
        self.assertIn("--replace-id=7", notices[-1])
        self.assertEqual(self.ask("first-start"), (0, ""))
        synth["sha256"] = "0" * 64  # another version under the same name
        self.describe([synth, delay, odd, later], ["vcrun2022"])
        self.assertIn("2 of 2 installed.", self.ask("first-start")[1])

    def folder_on_the_image(self, **more):
        files = {"Maker/Synth.dll": dll("VSTPluginMain"), "Maker/bank.fxb": b"1", "Verb.vst3/Contents/x86_64-win/Verb.vst3": dll("GetPluginFactory"),
                 "Both.vst3/Contents/x86_64-win/Both.vst3": dll("GetPluginFactory"), "Both.vst3/Contents/x86_64-linux/Both.so": SO}
        for name, content in files.items():
            path = self.image / "Mine" / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.unlink(missing_ok=True)
            path.write_bytes(content)
            path.chmod(0o444)  # as in the Nix store
        entry = {"name": "My folder", "file": "Mine", "sha256": "1" * 64, "linux": 1, "windows": 3, **more}
        (self.image / "names.json").write_text(json.dumps({"installers": [], "folders": [entry], "parts": []}))
        return entry

    def copied(self, prefix):
        base = self.home / prefix / "drive_c/Program Files"
        return {p.relative_to(base).as_posix() for p in base.rglob("*") if p.is_file()}

    def test_a_vst_folder_is_copied_once_and_shown_to_linux_programs(self):
        self.folder_on_the_image()
        code, out = self.ask("first-start")
        self.assertEqual(code, 0)
        self.assertIn("My folder: 3 files copied.", out)
        self.assertEqual(self.copied(".wine-vst"), {"VstPlugins/Mine/Maker/Synth.dll", "VstPlugins/Mine/Maker/bank.fxb", "Common Files/VST3/Mine/Verb.vst3/Contents/x86_64-win/Verb.vst3"},
                         "the one with a Linux part is on the system already")
        self.assertTrue(os.access(self.home / ".wine-vst/drive_c/Program Files/VstPlugins/Mine/Maker/bank.fxb", os.W_OK))
        self.assertIn("yabridgectl sync", (self.home / "yabridge").read_text())
        self.assertFalse((self.home / ".wine").exists())
        self.assertEqual(self.ask("first-start"), (0, ""))
        self.folder_on_the_image(sha256="2" * 64)  # another folder under the same name
        self.assertIn("1 of 1 installed.", self.ask("first-start")[1])

    def test_a_vst_folder_for_windows_programs_or_both(self):
        self.folder_on_the_image(target="both")
        self.assertEqual(self.ask("folders")[0], 0)
        self.assertEqual(self.copied(".wine") - self.copied(".wine-vst"), {f"Common Files/VST3/Mine/Both.vst3/Contents/{p}" for p in ("x86_64-win/Both.vst3", "x86_64-linux/Both.so")})

    def test_a_vst_folder_that_is_missing_is_said(self):
        entry = self.folder_on_the_image()
        entry["file"] = "Gone"
        (self.image / "names.json").write_text(json.dumps({"folders": [entry]}))
        self.assertEqual(self.ask("folders")[0], 1)
        self.assertIn("Not installed: My folder.", self.ask("first-start")[1])

    def test_the_first_start_gives_up_after_three_sign_ins(self):
        broken, = self.put(broken_exe=NSIS)
        self.describe([{**broken, "firstStart": True}])
        self.assertEqual(["Not installed: Broken" in self.ask("first-start")[1] for _ in range(4)], [True, True, True, False])
        self.assertEqual(len([c for c in self.calls() if "/S" in c]), 3)

    def test_without_internet_the_parts_wait_and_the_rest_goes_on(self):
        (self.home / "routes").write_text("Iface Destination\n")
        synth, = self.put(synth_exe=INNO)
        self.describe([{**synth, "firstStart": True}], ["corefonts"])
        code, out = self.ask("first-start")
        self.assertEqual(code, 0)
        self.assertIn("The Windows parts come at the next sign-in.", out)
        self.assertIn("1 of 1 installed.", out)
        (self.home / "routes").write_text("Iface Destination\neth0 00000000\n")
        self.assertIn("Microsoft fonts: installed.", self.ask("first-start")[1])

    def test_an_installer_that_never_ends_is_stopped(self):
        slow, synth = self.put(slow_exe=INNO, synth_exe=INNO)
        self.describe([{**slow, "firstStart": True}, {**synth, "firstStart": True}])
        self.environment["NIXDAW_INSTALL_LIMIT"] = "2"
        _, out = self.ask("first-start")
        self.assertIn("slow.exe: stopped", out)
        self.assertIn("1 of 2 installed. Not installed: Slow.", out)

    def test_kinds(self):
        for sort, content in {"nsis": NSIS, "inno": INNO, "msi": MSI, "burn": b"MZ" + b"\0" * 400 + b".wixburn8", "other": b"MZ",
                              "installshield": b"MZ" + "InstallShield".encode("utf-16-le"), "advanced": b"MZ Advanced Installer", None: b"#!"}.items():
            (self.home / "x").write_bytes(content)
            self.assertEqual(kinds.kind(self.home / "x"), sort)
        self.assertEqual(kinds.split('/s  /v"/qn /l \'x\'" ""'), ["/s", "/v/qn /l 'x'", ""])


if __name__ == "__main__":
    unittest.main()
