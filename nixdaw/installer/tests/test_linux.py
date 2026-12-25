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
        other = self.home / "other"
        shutil.copytree(self.target, other)
        done = self.run_script(self.source / "installer/linux/install.sh", "--yes", "--target", str(other))
        self.assertNotEqual(done.returncode, 0)
        self.assertEqual([p.name for p in other.iterdir()], ["thesis.txt"])
        self.assertEqual({p.name for p in self.home.iterdir()}, {"iso-daw-builder", "other"})
        self.install()  # the usual folder: what was there gets another name
        old, = self.home.glob("iso-daw-builder-old-*")
        self.assertEqual((old / "thesis.txt").read_text(), "years of work")
        self.assertFalse((self.target / "thesis.txt").exists())
        self.assertNotEqual(self.run_script(self.source / "installer/linux/install.sh", "--yes", "--target", "/mnt/c/x").returncode, 0)

    def break_it(self):
        """As after an update that stopped between removing the old files and copying the new ones."""
        self.install()
        profile = json.loads((self.target / "profile.json").read_text())
        profile["audio"]["quantum"] = 512
        (self.target / "profile.json").write_text(json.dumps(profile))
        (self.target / "payload/synth.exe").write_bytes(b"MZ")
        (self.target / "payload/plugins").mkdir()
        (self.target / "payload/plugins/reverb.exe").write_bytes(b"MZ, not in git")
        (self.target / ".studio/history/one").mkdir(parents=True)
        git = ["git", "-C", str(self.target), "-c", "user.name=t", "-c", "user.email=t@localhost"]
        subprocess.run([*git, "add", "-A"], check=True)
        subprocess.run([*git, "commit", "-qm", "Before the update of 2026-12-23"], check=True)
        for file in subprocess.run([*git, "ls-files"], capture_output=True, text=True, check=True).stdout.splitlines():
            (self.target / file).unlink()

    def test_a_half_finished_installation_is_recovered_with_its_settings(self):
        self.break_it()
        broken = self.run_script(self.home / ".local/bin/iso-daw-builder")
        self.assertEqual(broken.returncode, 1)
        self.assertIn("Run the installer again", broken.stderr)
        self.assertIn("settings were found", self.install())
        self.assertEqual(json.loads((self.target / "profile.json").read_text())["audio"]["quantum"], 512)
        self.assertEqual((self.target / "payload/synth.exe").read_bytes(), b"MZ")
        self.assertEqual((self.target / "payload/plugins/reverb.exe").read_bytes(), b"MZ, not in git")
        self.assertTrue((self.target / ".studio/history/one").is_dir())
        self.assertEqual(len(list(self.home.glob("iso-daw-builder-old-*"))), 1)
        self.assertEqual(list(self.home.glob("*.new.*")), [])
        self.assertEqual(self.run_script(self.home / ".local/bin/iso-daw-builder", "--help").returncode, 0)

    def test_a_copy_that_fails_leaves_the_old_builder_whole(self):
        self.install()
        tar = Path(self.tmp.name) / "bin/tar"
        tar.write_text("#!/bin/sh\nexit 1\n")
        tar.chmod(0o755)
        self.assertNotEqual(self.run_script(self.source / "installer/linux/install.sh", "--yes").returncode, 0)
        self.assertEqual(self.run_script(self.home / ".local/bin/iso-daw-builder", "--help").returncode, 0)
        self.assertEqual(list(self.home.glob("*.new.*")), [])

    def test_get_works_from_a_pipe_and_leaves_an_existing_clone_alone(self):
        remote = Path(self.tmp.name) / "remote"
        shutil.copytree(self.source, remote / "nixdaw")
        git = ["git", "-C", str(remote), "-c", "user.name=t", "-c", "user.email=t@localhost"]
        for step in (["init", "-q"], ["config", "uploadpack.allowFilter", "true"], ["add", "-A"], ["commit", "-qm", "new"]):
            subprocess.run([*git, *step], check=True)
        (self.home / "Nix-DAW-OS").mkdir()
        (self.home / "Nix-DAW-OS/mine.txt").write_text("mine")
        with open(self.source / "installer/linux/get.sh") as script:
            done = subprocess.run(["bash", "-s", "--", "--yes"], stdin=script, cwd=self.home, capture_output=True, text=True,
                                  env={**self.env, "IDB_REPOSITORY": f"file://{remote}"})
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertTrue((self.target / "VERSION").exists())
        self.assertEqual([p.name for p in (self.home / "Nix-DAW-OS").iterdir()], ["mine.txt"])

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

    def test_an_older_version_does_not_replace_a_newer_one_by_itself(self):
        self.install()
        (self.target / "VERSION").write_text("1.10.0\n")
        (self.source / "VERSION").write_text("1.9.1\n")
        script = self.source / "installer/linux/install.sh"
        for options in (["--yes"], []):  # without --yes there is nobody here to answer
            done = self.run_script(script, *options)
            self.assertEqual(done.returncode, 1, done.stdout)
            self.assertIn("Version 1.10.0 is installed", done.stdout)
            self.assertEqual((self.target / "VERSION").read_text(), "1.10.0\n")
        self.install("--older")
        self.assertEqual((self.target / "VERSION").read_text(), "1.9.1\n")

    def test_missing_settings_come_back_from_the_history(self):
        self.install()
        profile = json.loads((self.target / "profile.json").read_text())
        profile["theme"]["macStyle"] = "tahoe"
        (self.target / "profile.json").write_text(json.dumps(profile))
        self.install()
        (self.target / "profile.json").unlink()
        self.assertIn("found in the history", self.install())
        self.assertEqual(json.loads((self.target / "profile.json").read_text())["theme"]["macStyle"], "tahoe")
        # An export adds the settings to git without a commit. That is newer than the last commit.
        profile["theme"]["macStyle"] = "whitesur"
        (self.target / "profile.json").write_text(json.dumps(profile))
        subprocess.run(["git", "-C", str(self.target), "add", "profile.json"], check=True)
        (self.target / "profile.json").unlink()
        self.install()
        self.assertEqual(json.loads((self.target / "profile.json").read_text())["theme"]["macStyle"], "whitesur")

    def test_an_installation_that_is_cut_off_loses_nothing(self):
        self.install()
        profile = json.loads((self.target / "profile.json").read_text())
        profile["theme"]["macStyle"] = "tahoe"
        plugin = self.target / "payload/plugins/reverb.exe"
        plugin.parent.mkdir()
        plugin.write_bytes(b"MZ, not in git")
        xargs = Path(self.tmp.name) / "bin/xargs"  # runs when your files are out of the way
        for stop in ("exit 1", f"pkill -9 -f '{self.source}/installer/linux/install.sh'"):
            (self.target / "profile.json").write_text(json.dumps(profile))
            xargs.write_text(f"#!/bin/sh\n{stop}\n")
            xargs.chmod(0o755)
            self.assertNotEqual(self.run_script(self.source / "installer/linux/install.sh", "--yes").returncode, 0)
            xargs.unlink()
            self.install()
            self.assertEqual(json.loads((self.target / "profile.json").read_text())["theme"]["macStyle"], "tahoe", stop)
            self.assertEqual(plugin.read_bytes(), b"MZ, not in git", stop)
            self.assertEqual([p.name for p in self.home.glob("iso-daw-builder.*.*") if "kept" in p.name], [])

    def test_an_update_needs_no_room_for_a_second_copy_of_the_plug_ins(self):
        self.install()
        plugin = self.target / "payload/plugins/reverb.exe"
        plugin.parent.mkdir()
        plugin.write_bytes(b"MZ")
        before = plugin.stat().st_ino
        self.env["TMPDIR"] = "/nonexistent"  # nothing may go there
        self.install()
        self.assertEqual(plugin.stat().st_ino, before, "it was copied, not moved")

    def test_a_failed_update_leaves_the_old_builder_and_its_files(self):
        self.install()
        (self.source / "VERSION").write_text("9.9.9\n")
        (self.source / "modules/new.nix").write_text("{ }")
        was = (self.target / "VERSION").read_text()
        plugin = self.target / "payload/plugins/reverb.exe"
        plugin.parent.mkdir()
        plugin.write_bytes(b"MZ, not in git")
        (self.target / "profile.json").write_text((self.target / "profile.json").read_text().replace('"dark"', '"light"'))
        real = shutil.which("cp")
        cp = Path(self.tmp.name) / "bin/cp"  # the disk is full halfway through the new files
        cp.write_text(f'#!/bin/sh\n{real} "$@"\ncase "$2" in *.new.*/.) echo "cp: No space left on device" >&2; exit 1 ;; esac\n')
        cp.chmod(0o755)
        done = self.run_script(self.source / "installer/linux/install.sh", "--yes")
        cp.unlink()
        self.assertNotEqual(done.returncode, 0)
        self.assertIn("as they were before it", done.stderr)
        self.assertEqual((self.target / "VERSION").read_text(), was)
        self.assertFalse((self.target / "modules/new.nix").exists())
        self.assertIn('"light"', (self.target / "profile.json").read_text())
        self.assertEqual(plugin.read_bytes(), b"MZ, not in git")
        self.assertEqual([p.name for p in self.home.iterdir() if p.name.startswith("iso-daw-builder")], ["iso-daw-builder"])
        self.assertEqual(self.run_script(self.home / ".local/bin/iso-daw-builder", "--help").returncode, 0)

    def test_settings_kept_by_a_removal_are_used_by_the_next_installation(self):
        self.install()
        profile = json.loads((self.target / "profile.json").read_text())
        profile["theme"]["macStyle"] = "whitesur"
        (self.target / "profile.json").write_text(json.dumps(profile))
        (self.target / ".studio/history/one").mkdir(parents=True)
        self.run_script(self.target / "installer/linux/uninstall.sh", "--yes")
        self.assertIn("are used again", self.install())
        self.assertEqual(json.loads((self.target / "profile.json").read_text())["theme"]["macStyle"], "whitesur")
        self.assertTrue((self.target / ".studio/history/one").is_dir())
        self.assertTrue((self.home / "iso-daw-builder-settings/profile.json").exists())

    def test_a_removal_that_stops_halfway_leaves_no_builder_without_settings(self):
        self.install()
        rm = Path(self.tmp.name) / "bin/rm"
        rm.write_text("#!/bin/sh\nexit 1\n")
        rm.chmod(0o755)
        self.run_script(self.target / "installer/linux/uninstall.sh", "--yes")
        rm.unlink()
        self.assertFalse(self.target.exists())
        self.assertTrue((self.home / "iso-daw-builder-settings/profile.json").exists())

    def check(self, *options, **files):
        env = {**self.env, **files}
        return subprocess.run(["bash", str(self.source / "installer/linux/check.sh"), *options], env=env, capture_output=True, text=True)

    def test_check_says_what_is_wrong(self):
        base = Path(self.tmp.name)
        small, large = base / "small", base / "large"
        small.write_text("MemTotal:        4000000 kB\n")
        large.write_text("MemTotal:        8000000 kB\n")
        kvm = str(small)
        good = self.check("--problems", IDB_MEMINFO=str(large), IDB_KVM=kvm, IDB_KERNEL="6.8.0-generic").stdout
        self.assertNotIn("memory", good)
        self.assertNotIn("virtualisation", good)
        self.assertIn("4 GiB of memory", self.check("--problems", IDB_MEMINFO=str(small), IDB_KVM=kvm).stdout)
        self.assertIn("No hardware virtualisation", self.check("--problems", IDB_KVM="/nonexistent").stdout)
        old = self.check("--problems", IDB_KERNEL="4.4.0-19041-Microsoft", IDB_KVM=kvm)
        self.assertEqual(old.returncode, 1)
        self.assertIn("--set-version", old.stdout)
        new = self.check("--problems", IDB_KERNEL="6.6.87.2-microsoft-standard-WSL2", IDB_KVM=kvm)
        self.assertNotIn("--set-version", new.stdout)

    def test_check_looks_at_the_windows_disk_in_wsl(self):
        df = Path(self.tmp.name) / "bin/df"
        df.write_text("#!/bin/sh\nfree=900000000; [ \"$2\" != /mnt/c ] || free=5000000\n"
                      "printf 'Filesystem 1024-blocks Used Available Capacity Mounted\\nx 1 1 %s 1%% /\\n' $free\n")
        df.chmod(0o755)
        self.assertNotIn("free", self.check("--problems", IDB_KERNEL="6.8.0-generic").stdout)
        full = self.check("--problems", IDB_KERNEL="6.6.87.2-microsoft-standard-WSL2")
        self.assertEqual(full.returncode, 1)
        self.assertIn("4 GiB free on the Windows disk", full.stdout)

    def test_update_gets_the_newest_version_and_keeps_the_settings(self):
        self.install()
        command = self.home / ".local/bin/iso-daw-builder"
        remote = Path(self.tmp.name) / "remote"
        shutil.copytree(self.source, remote / "nixdaw")
        (remote / "nixdaw/VERSION").write_text("9.9.9\n")
        (remote / "pictures").mkdir()
        (remote / "pictures/large.png").write_bytes(b"png")
        git = ["git", "-C", str(remote), "-c", "user.name=t", "-c", "user.email=t@localhost"]
        for step in (["init", "-q"], ["config", "uploadpack.allowFilter", "true"], ["add", "-A"], ["commit", "-qm", "new"]):
            subprocess.run([*git, *step], check=True)
        (self.target / "branding/logo.png").write_bytes(b"mine")
        self.env["IDB_REPOSITORY"] = f"file://{remote}"
        done = self.run_script(command, "--update", "--yes")
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertEqual((self.target / "VERSION").read_text(), "9.9.9\n")
        self.assertEqual((self.target / "branding/logo.png").read_bytes(), b"mine")
        self.assertFalse((self.target / "pictures").exists())

        self.env["IDB_REPOSITORY"] = "file:///nonexistent"
        self.assertNotEqual(self.run_script(command, "--update", "--yes").returncode, 0)
        self.assertEqual((self.target / "VERSION").read_text(), "9.9.9\n")

    def test_update_refuses_a_clone_of_the_whole_repository(self):
        subprocess.run(["git", "init", "-q", str(self.source.parent)], check=True)
        done = self.run_script(self.source / "installer/linux/start.sh", "--update", "--yes")
        self.assertNotEqual(done.returncode, 0)
        self.assertIn("git pull", done.stderr)
        self.assertFalse((self.source / ".git").exists())

    def test_the_command_refuses_unknown_options_and_can_remove(self):
        self.install()
        command = self.home / ".local/bin/iso-daw-builder"
        self.assertEqual(self.run_script(command, "--opne").returncode, 2)
        self.assertIn("--update", self.run_script(command, "--help").stdout)
        self.assertEqual(self.run_script(command, "--remove", "--yes").returncode, 0)
        self.assertFalse(self.target.exists() or command.exists())

    def test_open_uses_the_browser_of_windows_in_wsl(self):
        self.install()
        opened = Path(self.tmp.name) / "opened"
        browser = Path(self.tmp.name) / "bin/powershell.exe"
        browser.write_text(f"#!/bin/sh\necho \"$3\" >>'{opened}'\n")
        browser.chmod(0o755)
        self.env["WSL_DISTRO_NAME"] = "Ubuntu"
        job = subprocess.Popen(["bash", str(self.home / ".local/bin/iso-daw-builder"), "--open"], env=self.env,
                               stdout=subprocess.DEVNULL, start_new_session=True)
        try:
            for _ in range(100):
                if opened.exists() and opened.read_text():
                    break
                time.sleep(0.1)
            self.assertRegex(opened.read_text(), r"^Start-Process 'http://127\.0\.0\.1:\d+/\?token=[\w-]+'\n$")
        finally:
            os.killpg(job.pid, signal.SIGINT)
            job.wait(10)

    def test_uninstall_refuses_a_checkout_of_the_whole_repository(self):
        subprocess.run(["git", "init", "-q", str(self.source.parent)], check=True)
        done = self.run_script(self.source / "installer/linux/uninstall.sh", "--yes", "--everything")
        self.assertNotEqual(done.returncode, 0)
        self.assertTrue(self.source.exists())


if __name__ == "__main__":
    unittest.main()
