"""The Linux installer in a temporary home folder, with a stand-in for Nix."""
import json
import os
import pty
import re
import select
import shutil
import signal
import subprocess
import sys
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
        return subprocess.run(["bash", str(script), *options], env=self.env, capture_output=True, text=True,
                              stdin=subprocess.DEVNULL, start_new_session=True)  # without a terminal to ask questions in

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
        (self.target / "payload/custom.nix").write_text("{ mine = 1; }\n")
        (self.target / "profiles").mkdir()
        (self.target / "profiles/Studio 2.json").write_text("{}")
        (self.target / ".studio/history/one").mkdir(parents=True)
        (self.target / "modules/gone.nix").write_text("{ }")
        (self.target / "modules/audio.nix").write_text("edited by hand")
        (self.source / "VERSION").write_text("9.9.9\n")
        self.install()
        self.assertEqual(json.loads((self.target / "profile.json").read_text())["audio"]["quantum"], 512)
        self.assertEqual((self.target / "payload/synth.exe").read_bytes(), b"MZ\r\n")
        self.assertTrue((self.target / "branding/logo.png").exists() and (self.target / ".studio/history/one").exists())
        self.assertEqual((self.target / "payload/custom.nix").read_text(), "{ mine = 1; }\n")
        self.assertEqual([p.name for p in (self.target / "profiles").iterdir()], ["Studio 2.json"])
        # Profiles must not come on the ISO, so git, and with it Nix, must not see them.
        tracked = subprocess.run(["git", "-C", str(self.target), "ls-files"], capture_output=True, text=True).stdout
        self.assertNotIn("Studio 2", tracked)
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

    def test_nothing_is_replaced_or_removed_under_a_running_builder(self):
        self.install()
        job = subprocess.Popen(["bash", str(self.home / ".local/bin/iso-daw-builder")], env=self.env, stdout=subprocess.DEVNULL, start_new_session=True)
        try:
            for _ in range(100):
                if self.run_script(self.target / "installer/linux/start.sh", "--address").returncode == 0:
                    break
                time.sleep(0.1)
            for script in (self.source / "installer/linux/install.sh", self.target / "installer/linux/uninstall.sh"):
                done = self.run_script(script, "--yes")
                self.assertEqual(done.returncode, 1)
                self.assertIn("the builder is running", done.stderr)
        finally:
            os.killpg(job.pid, signal.SIGINT)
            job.wait(10)
        self.assertTrue((self.target / "profile.json").exists())

    def test_settings_survive_an_emptied_folder(self):
        self.install()
        profile = json.loads((self.target / "profile.json").read_text())
        profile["theme"]["macStyle"] = "tahoe"
        (self.target / "profile.json").write_text(json.dumps(profile))
        self.install()  # an update makes a copy; so does every Save in the builder
        copies = self.home / ".local/share/iso-daw-builder/settings"
        (copies / "custom.nix").write_text("{ }")
        (copies / "profiles").mkdir()
        (copies / "profiles/Studio.json").write_text("{}")
        shutil.rmtree(self.target)
        self.target.mkdir()
        (self.target / "result-iso").symlink_to("/nonexistent")
        self.assertIn("copy of your settings is used", self.install())
        self.assertEqual(json.loads((self.target / "profile.json").read_text())["theme"]["macStyle"], "tahoe")
        self.assertTrue((self.target / "payload/custom.nix").exists() and (self.target / "profiles/Studio.json").exists())
        # Nobody to answer the question: the standard settings.
        shutil.rmtree(self.target)
        self.run_script(self.source / "installer/linux/install.sh")
        self.assertNotIn("macStyle", (self.target / "profile.json").read_text())

    def test_a_removal_keeps_the_copies_of_the_settings_unless_asked(self):
        self.install()
        copies = self.home / ".local/share/iso-daw-builder/settings"
        self.install()  # makes a copy
        (self.target / "profile.json").unlink()
        self.assertEqual(self.run_script(self.target / "installer/linux/uninstall.sh", "--yes").returncode, 0)
        self.assertEqual(len(list(copies.glob("*.json"))), 1)
        self.assertEqual([p.name for p in copies.parent.iterdir()], ["settings"])
        self.assertIn("copy of your settings is used", self.install())
        self.run_script(self.target / "installer/linux/uninstall.sh", "--yes", "--everything")
        self.assertFalse(copies.parent.exists())

    def test_uninstall_keeps_the_settings_unless_asked(self):
        self.install()
        (self.target / "profiles").mkdir()
        (self.target / "profiles/Studio.json").write_text("{}")
        done = self.run_script(self.target / "installer/linux/uninstall.sh", "--yes")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertFalse(self.target.exists())
        self.assertTrue((self.home / "iso-daw-builder-settings/profiles/Studio.json").exists())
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


class Cleaner(Installer):
    """clean.py and menu.sh. Only the tests of this class, not those it inherits."""

    def setUp(self):
        super().setUp()
        self.scratch = Path(self.tmp.name) / "tmp"
        self.scratch.mkdir()
        self.env["TMPDIR"] = str(self.scratch)
        self.env["IDB_PROC"] = str(Path(self.tmp.name) / "proc")  # a builder that runs on this computer does not count
        os.mkdir(self.env["IDB_PROC"])
        self.install()
        self.plugins = self.target / "payload/plugins"
        self.plugins.mkdir()
        self.settings(["reverb.exe"])
        (self.plugins / "reverb.exe").write_bytes(b"MZ reverb, in use")

    def settings(self, plugins, **more):
        profile = json.loads((self.target / "profile.json").read_text())
        profile["plugins"] = [{"name": name, "file": name, "sha256": "0" * 64} for name in plugins]
        (self.target / "profile.json").write_text(json.dumps({**profile, **more}))

    def clean(self, *options, answers=None, code=0):
        """With answers it gets a terminal of its own, as a person has."""
        argv = [sys.executable, str(self.source / "installer/linux/clean.py"), "--target", str(self.target), *options]
        if answers is None:
            done = subprocess.run(argv, env=self.env, capture_output=True, text=True, start_new_session=True)
            text, status = done.stdout + done.stderr, done.returncode
        else:
            text, status = self.terminal(argv, answers)
        self.assertEqual(status, code, text)
        return text

    def terminal(self, argv, answers):
        pid, terminal = pty.fork()
        if pid == 0:
            os.execve(shutil.which(argv[0]), argv, self.env)
        text, answers, end = b"", list(answers), time.time() + 60
        while True:
            if not select.select([terminal], [], [], max(0, end - time.time()))[0]:
                os.kill(pid, signal.SIGKILL)
                os.waitpid(pid, 0)
                self.fail("it waits for an answer that the test does not have:\n" + text.decode(errors="replace"))
            try:
                more = os.read(terminal, 4096)
            except OSError:
                break
            if not more:
                break
            text += more
            if text.endswith(b"for a quick boot test? [y/N] "):
                os.write(terminal, b"n\n")  # only asked where /dev/kvm is closed, as on GitHub
            elif answers and re.search(rb"(\[y/N\]|\[type DELETE\]|Your choice:) $", text):
                os.write(terminal, answers.pop(0).encode() + b"\n")
        os.close(terminal)
        self.assertEqual(answers, [], text.decode())
        return text.decode(), os.waitstatus_to_exitcode(os.waitpid(pid, 0)[1])

    def leftover(self, name="tmp.RHdG4BvPq9"):
        """What an update of version 1.6.1 left in /tmp when the disk was full: the last copy is cut off."""
        folder = self.scratch / name
        (folder / "payload/plugins").mkdir(parents=True)
        shutil.copy(self.target / "profile.json", folder)
        (folder / "payload/plugins/reverb.exe").write_bytes(b"MZ rev")
        return folder

    def test_temporary_files_go_and_everything_else_stays(self):
        gone = [self.leftover(), self.scratch / "nixdaw-test-abc", self.home / "iso-daw-builder.new.aB3dE6",
                self.target / ".studio/candidate", self.home / ".cache/iso-daw-builder.aB3dE6"]
        for folder in gone[1:4]:
            folder.mkdir(parents=True)
        (gone[4] / "project/.git").mkdir(parents=True)
        (gone[4] / "project/nixdaw").mkdir()
        (self.target / ".studio/upload-x").write_bytes(b"half")
        downloads = Path(self.tmp.name) / "Downloads"
        history = self.target / ".studio/history/20261224-010101"
        history.mkdir(parents=True)
        (history / "entry.json").write_text(json.dumps({"folder": str(downloads), "details": {"iso": "daw-os-1.1-x86_64.iso"}}))
        downloads.mkdir()
        for name in ("daw-os-1.1-x86_64.iso", "daw-os-1.1-x86_64.iso.part", "ubuntu.iso.part"):
            (downloads / name).write_bytes(b"iso")
        other = self.scratch / "tmp.somebodyel"
        (other / "payload").mkdir(parents=True)
        (other / "work.txt").write_text("not of the builder")
        (self.plugins / "old.exe").write_bytes(b"MZ old")

        listed = self.clean("--list")
        self.assertIn("tmp.RHdG4BvPq9", listed)
        self.assertIn("old.exe", listed)
        self.assertIn("Nothing was deleted", listed)
        self.assertTrue(all(path.exists() for path in gone))
        self.clean(answers=["n", "n", "n"])
        self.assertTrue(all(path.exists() for path in gone))

        self.clean("--yes")
        self.assertEqual([path for path in gone if path.exists()], [])
        self.assertFalse((self.target / ".studio/upload-x").exists())
        self.assertEqual({p.name for p in downloads.iterdir()}, {"daw-os-1.1-x86_64.iso", "ubuntu.iso.part"})
        self.assertTrue((other / "work.txt").exists() and history.exists())
        self.assertEqual({p.name for p in self.plugins.iterdir()}, {"reverb.exe", "old.exe"})

    def test_installers_that_the_settings_do_not_name_go_after_a_question(self):
        (self.plugins / "old.exe").write_bytes(b"MZ old")
        (self.target / "payload/old-program.msi").write_bytes(b"msi")
        text = self.clean(answers=["y", "n"])
        self.assertIn("old-program.msi", text)
        self.assertEqual([p.name for p in self.plugins.iterdir()], ["reverb.exe"])
        self.assertFalse((self.target / "payload/old-program.msi").exists())
        self.assertTrue((self.target / "payload/README.md").exists())

    def test_a_vst_folder_that_is_in_the_settings_stays(self):
        for name in ("Mine", "Old", ".studio-abc"):
            (self.plugins / name / "Maker").mkdir(parents=True)
            (self.plugins / name / "Maker/a.dll").write_bytes(b"MZ")
        self.settings(["reverb.exe"], pluginFolders=[{"name": "Mine", "file": "Mine", "sha256": "0" * 64, "linux": 0, "windows": 1}])
        self.assertIn("folder that was not finished", self.clean("--list"))
        self.clean("--yes", "--unused")
        self.assertEqual({p.name for p in self.plugins.iterdir()}, {"reverb.exe", "Mine"})

    def test_lost_settings_do_not_make_every_plug_in_unused(self):
        self.settings([])
        self.assertIn("settings were lost", self.clean("--yes", "--unused"))
        self.clean(answers=["y", "n"])  # here "y" is not enough
        self.assertTrue((self.plugins / "reverb.exe").exists())
        (self.target / "profile.json").unlink()
        self.assertIn("missing or damaged", self.clean("--yes", "--unused"))
        self.assertTrue((self.plugins / "reverb.exe").exists())
        (self.target / "profile.json").write_text("{")
        self.clean("--yes", "--unused")
        self.assertTrue((self.plugins / "reverb.exe").exists())

    def test_the_only_copy_of_something_is_not_a_temporary_file(self):
        folder = self.leftover()
        (folder / "payload/plugins/lost.exe").write_bytes(b"MZ lost")
        self.assertIn("lost.exe", self.clean("--yes"))
        self.assertTrue(folder.exists())
        self.clean(answers=["y", "n"])
        self.assertTrue(folder.exists())
        self.clean(answers=["DELETE", "n"])
        self.assertFalse(folder.exists())

    def test_folders_that_were_put_aside_need_an_answer_each(self):
        removing, settings = self.home / "iso-daw-builder.removing.aB3dE6", self.home / "iso-daw-builder-settings"
        (removing / ".studio/history/one").mkdir(parents=True)
        (removing / ".studio/history/one/entry.json").write_text("{}")
        settings.mkdir()
        shutil.copy(self.target / "profile.json", settings)
        self.clean("--yes")
        self.assertTrue(removing.exists() and settings.exists())
        self.clean(answers=["y", "y", "n"])  # the first has a history that is nowhere else: "y" is not enough
        self.assertTrue(removing.exists())
        self.assertFalse(settings.exists())

    def test_other_settings_in_a_leftover_are_kept(self):
        folder = self.leftover()
        (folder / "profile.json").write_text('{"mine": true}')
        self.clean("--yes")
        self.assertFalse(folder.exists())
        saved, = (self.target / ".studio").glob("settings-found-*.json")
        self.assertEqual(saved.read_text(), '{"mine": true}')

    def test_a_broken_builder_keeps_what_could_repair_it(self):
        folder = self.leftover()
        shutil.rmtree(self.target)
        self.assertIn("Install or repair first", self.clean("--yes"))
        self.assertTrue(folder.exists())
        kept = self.home / "iso-daw-builder.kept.aB3dE6"
        kept.mkdir()
        (kept / "profile.json").write_text("{}")
        self.assertIn("puts them back", self.clean("--yes", code=1))
        self.assertTrue((kept / "profile.json").exists())

    def test_nothing_goes_while_the_builder_works(self):
        folder = self.leftover()
        del self.env["IDB_PROC"]
        script = Path(self.tmp.name) / "install.sh"
        script.write_text("sleep 30; :\n")
        for argv in (["bash", str(script)], ["bash", str(self.scratch / "x"), "--source", "y"]):
            shutil.copy(script, self.scratch / "x")
            job = subprocess.Popen(argv, start_new_session=True)
            try:
                time.sleep(0.2)
                self.assertIn("is running", self.clean("--yes", code=1))
            finally:
                os.killpg(job.pid, signal.SIGKILL)
                job.wait()
        self.assertTrue(folder.exists())

    def test_old_builds_stay_when_they_can_hold_the_only_copy_of_a_plug_in(self):
        log = Path(self.tmp.name) / "nix-log"
        (Path(self.tmp.name) / "bin/nix").write_text(f"#!/bin/sh\necho \"$@\" >>'{log}'\n")
        self.settings(["reverb.exe", "gone.exe"])
        self.assertIn("only copy", self.clean("--yes", "--nix"))
        self.assertFalse(log.exists())
        self.settings(["reverb.exe"])
        self.clean("--yes", "--nix")
        self.assertIn("store gc", log.read_text())

    def test_the_menu_works_without_a_working_builder(self):
        folder = self.leftover()
        command = str(self.home / ".local/bin/iso-daw-builder")
        text, code = self.terminal([command, "--menu"], ["9", "3", "y", "n", "0"])
        self.assertEqual(code, 0, text)
        self.assertIn(f"version {(PROJECT / 'VERSION').read_text().strip()}", text)
        self.assertFalse(folder.exists())
        # The program is gone, and GitHub has a newer version.
        remote = Path(self.tmp.name) / "remote"
        shutil.copytree(self.source, remote / "nixdaw")
        (remote / "nixdaw/VERSION").write_text("9.9.9\n")
        git = ["git", "-C", str(remote), "-c", "user.name=t", "-c", "user.email=t@localhost"]
        for step in (["init", "-q"], ["config", "uploadpack.allowFilter", "true"], ["add", "-A"], ["commit", "-qm", "new"]):
            subprocess.run([*git, *step], check=True)
        self.env["IDB_REPOSITORY"] = f"file://{remote}"
        shutil.rmtree(self.target / "tools")
        shutil.rmtree(self.target / "installer")
        text, code = self.terminal([command, "--open"], ["1", "0"])
        self.assertEqual(code, 0, text)
        self.assertIn("not complete", text)
        self.assertIn("Installed: version 9.9.9", text)
        self.assertEqual((self.plugins / "reverb.exe").read_bytes(), b"MZ reverb, in use")
        self.assertEqual(self.run_script(command, "--clean", "--list").returncode, 0)

    def test_the_menu_of_a_download_installs_that_version(self):
        (self.source / "VERSION").write_text("9.9.8\n")
        text, _ = self.terminal(["bash", str(self.source / "installer/linux/menu.sh")], ["1", "0"])
        self.assertIn("Installed: version 9.9.8", text)

    def test_removing_the_builder_removes_the_spare_menu(self):
        self.run_script(self.target / "installer/linux/uninstall.sh", "--yes")
        self.assertFalse((self.home / ".local/share/iso-daw-builder").exists())


def load_tests(loader, tests, pattern):
    """Leave out what Cleaner inherits; it ran already."""
    own = [Cleaner(name) for name in vars(Cleaner) if name.startswith("test_")]
    return unittest.TestSuite([loader.loadTestsFromTestCase(Installer), *own])


if __name__ == "__main__":
    unittest.main()
