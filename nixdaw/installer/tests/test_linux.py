"""The Linux installer in a temporary home folder, with a stand-in for Nix."""
import json
import os
import shutil
import signal
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[2]


class Installer(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        self.home, self.source = base / "home dir", base / "source"
        self.home.mkdir()
        shutil.copytree(PROJECT, self.source, ignore=shutil.ignore_patterns(".studio", "result*", "dist", "test-output", "__pycache__"))
        (base / "bin").mkdir()
        nix = base / "bin/nix"
        nix.write_text("#!/bin/sh\necho nix\n")
        nix.chmod(0o755)
        self.env = {**os.environ, "HOME": str(self.home), "PATH": f"{base}/bin:{os.environ['PATH']}", "IDB_ALLOW_ROOT": "1",
                    "XDG_RUNTIME_DIR": str(self.home / "run")}
        self.target = self.home / "iso-daw-builder"

    def tearDown(self):
        self.tmp.cleanup()

    def run_script(self, script, *options):
        return subprocess.run(["bash", str(script), *options], env=self.env, capture_output=True, text=True, stdin=subprocess.DEVNULL)

    def install(self, *options):
        done = self.run_script(self.source / "installer/linux/install.sh", "--yes", *options)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        return done.stdout

    def test_installs_a_project_that_git_tracks(self):
        self.install()
        status = subprocess.run(["git", "-C", str(self.target), "status", "--porcelain"], capture_output=True, text=True)
        self.assertEqual((status.returncode, status.stdout), (0, ""))
        tracked = subprocess.run(["git", "-C", str(self.target), "ls-files"], capture_output=True, text=True).stdout.split("\n")
        for file in ("flake.nix", "profile.json", "tools/studio/studio.py", "payload/README.md"):
            self.assertIn(file, tracked)
        self.assertTrue(os.access(self.target / "scripts/build-iso.sh", os.X_OK))

    def test_an_update_keeps_what_is_yours_and_removes_old_files(self):
        self.install()
        profile = json.loads((self.target / "profile.json").read_text())
        profile["audio"]["quantum"] = 512
        (self.target / "profile.json").write_text(json.dumps(profile))
        (self.target / "payload/synth.exe").write_bytes(b"MZ\r\n")
        (self.target / "branding/logo.png").write_bytes(b"png")
        (self.target / ".studio/history/one").mkdir(parents=True)
        (self.target / "modules/gone.nix").write_text("{ }")
        (self.target / "modules/audio.nix").write_text("edited by hand")
        (self.source / "VERSION").write_text("9.9.9\n")
        self.install()
        self.assertEqual(json.loads((self.target / "profile.json").read_text())["audio"]["quantum"], 512)
        self.assertEqual((self.target / "payload/synth.exe").read_bytes(), b"MZ\r\n")
        self.assertTrue((self.target / "branding/logo.png").exists() and (self.target / ".studio/history/one").exists())
        self.assertFalse((self.target / "modules/gone.nix").exists())
        self.assertEqual((self.target / "VERSION").read_text(), "9.9.9\n")
        old = subprocess.run(["git", "-C", str(self.target), "show", "HEAD~1:modules/audio.nix"], capture_output=True, text=True).stdout
        self.assertEqual(old, "edited by hand")

    def test_the_lock_with_the_newest_packages_wins(self):
        self.install()
        def lock(folder, date=None):
            data = json.loads((folder / "flake.lock").read_text())
            if date:
                data["nodes"]["nixpkgs"]["locked"]["lastModified"] = date
                (folder / "flake.lock").write_text(json.dumps(data))
            return data["nodes"]["nixpkgs"]["locked"]["lastModified"]
        lock(self.target, 3000000000)
        self.install()
        self.assertEqual(lock(self.target), 3000000000)
        lock(self.source, 3100000000)
        self.install()
        self.assertEqual(lock(self.target), 3100000000)

    def test_windows_line_endings_and_rights_are_repaired(self):
        for name in ("scripts/build-iso.sh", "tools/studio/studio.py", "flake.nix"):
            path = self.source / name
            path.write_bytes(path.read_bytes().replace(b"\n", b"\r\n"))
            path.chmod(0o777)
        self.install()
        self.assertNotIn(b"\r", (self.target / "scripts/build-iso.sh").read_bytes())
        self.assertNotIn(b"\r", (self.target / "flake.nix").read_bytes())
        self.assertEqual((self.target / "flake.nix").stat().st_mode & 0o777, 0o644)

    def test_a_folder_with_something_else_is_left_alone(self):
        self.target.mkdir()
        (self.target / "thesis.txt").write_text("years of work")
        done = self.run_script(self.source / "installer/linux/install.sh", "--yes")
        self.assertNotEqual(done.returncode, 0)
        self.assertEqual([p.name for p in self.target.iterdir()], ["thesis.txt"])
        self.assertNotEqual(self.run_script(self.source / "installer/linux/install.sh", "--yes", "--target", "/mnt/c/x").returncode, 0)

    def test_start_gives_an_address_and_stops_cleanly(self):
        self.install()
        start = self.target / "installer/linux/start.sh"
        self.assertNotEqual(self.run_script(start, "--address").returncode, 0)
        job = subprocess.Popen(["bash", str(self.home / ".local/bin/iso-daw-builder")], env=self.env, stdout=subprocess.DEVNULL, start_new_session=True)
        try:
            for _ in range(100):
                found = self.run_script(start, "--address")
                if found.returncode == 0:
                    break
                time.sleep(0.1)
            self.assertRegex(found.stdout, r"^http://127\.0\.0\.1:\d+/\?token=\S+$")
            self.assertEqual((self.home / "run/iso-daw-builder/address").stat().st_mode & 0o777, 0o600)
            self.assertIn("running already", self.run_script(start).stdout)
        finally:
            os.killpg(job.pid, signal.SIGINT)
            job.wait(10)
        self.assertFalse((self.home / "run/iso-daw-builder/address").exists())

    def test_uninstall_keeps_the_settings_unless_asked(self):
        self.install()
        done = self.run_script(self.target / "installer/linux/uninstall.sh", "--yes")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertFalse(self.target.exists())
        self.assertTrue((self.home / "iso-daw-builder-settings/profile.json").exists())
        self.install()
        self.run_script(self.target / "installer/linux/uninstall.sh", "--yes", "--everything")
        self.assertFalse(self.target.exists())

    def test_uninstall_refuses_a_checkout_of_the_whole_repository(self):
        subprocess.run(["git", "init", "-q", str(self.source.parent)], check=True)
        done = self.run_script(self.source / "installer/linux/uninstall.sh", "--yes", "--everything")
        self.assertNotEqual(done.returncode, 0)
        self.assertTrue(self.source.exists())


if __name__ == "__main__":
    unittest.main()
