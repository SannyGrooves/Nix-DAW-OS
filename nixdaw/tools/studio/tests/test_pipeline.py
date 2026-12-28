"""The builder's long jobs, with a fake nix and a fake boot test: seconds instead of hours."""
import contextlib
import hashlib
import io
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest
import unittest.mock
from pathlib import Path

STUDIO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(STUDIO))
import building  # noqa: E402
import history  # noqa: E402
import pipeline  # noqa: E402

LOCK = {"root": "root", "nodes": {"root": {"inputs": {"nixpkgs": "nixpkgs"}}, "nixpkgs": {"locked": {
    "lastModified": 1, "url": "https://releases.nixos.org/nixos/26.11/nixos-26.11.1.aaaa/nixexprs.tar.xz"}}}}

NIX = r"""#!/usr/bin/env bash
echo "nix $*" >> "$FAKE/calls"
case "$*" in
  *--version*) echo "nix (Nix) 2.34" ;;
  *"flake update"*) [ -e "$FAKE/no-news" ] || sed -i 's/26.11.1.aaaa/26.11.2.bbbb/' "${!##path:}/flake.lock" ;;
  *path-info*cache.nixos.org*) echo '{"/nix/store/ready": {}, "/nix/store/slow": null}' ;;
  *path-info*) [ -e "$FAKE/no-sizes" ] && exit 1
     for i in $(seq 1 25); do echo "/nix/store/$(printf '%032d' "$i")-part-$i   $((i * 1000))"; done ;;
  *diff-closures*) echo "firefox: 1 -> 2" ;;
  *#compatibility*) [ ! -e "$FAKE/bad-profile" ] || { echo "error: profile.json: no package named nope" >&2; exit 1; }
     if [ -e "$FAKE/answers" ]; then cat "$FAKE/answers"; else echo '{"packages": {}, "drivers": {}}'; fi ;;
  *" eval "*) [ ! -e "$FAKE/bad-profile" ] || { echo "error: profile.json: no package named nope" >&2; exit 1; }; echo /nix/store/x.drv ;;
  *--dry-run*) cat "$FAKE/dry-run" >&2 ;;
  *#ovmf*|*#qemu*|*toplevel*) echo "$FAKE" ;;
  *"store gc"*) ;;
  *#plugin-libraries*) echo "$FAKE/libraries" ;;
  *#image-*) echo building; mkdir -p result-image && printf 'a disk' > result-image/demo-1.0-raw-efi.img ;;
  *" build "*) [ ! -e "$FAKE/slow" ] || { touch "$FAKE/started"; sleep 30; }
     mkdir -p result-iso/iso && printf 'an image' > result-iso/iso/demo-1.0-x86_64.iso ;;
esac
"""
NIX_STORE = r"""#!/usr/bin/env bash
echo "nix-store $*" >> "$FAKE/calls"
[ ! -e "$FAKE/same" ] || { echo "$FAKE/libraries"; exit 0; }
if [ "$2" = --recursive ]; then echo "$1"; exit 0; fi
case "$1" in
  --print-fixed-path) echo "$FAKE/store-$3-$4" ;;
  --check-validity) [ -e "$2" ] ;;
  --add-fixed) sum=$(sha256sum "$3"); to="$FAKE/store-${sum%% *}-$(basename "$3")"; cp "$3" "$to"; echo "$to" ;;
esac
"""
SMOKE = r"""
import json, os, sys
fake = os.environ["FAKE"]
open(fake + "/tested", "a").write("x")
open(fake + "/entries", "a").write((sys.argv[sys.argv.index("--entry") + 1] if "--entry" in sys.argv else "0") + " ")
bad = os.path.exists(fake + "/broken")
checks = [{"name": "boots", "ok": True, "detail": ""}, {"name": "sound", "ok": not bad, "detail": ""}]
json.dump({"iso": "demo", "firmware": "uefi", "quick": "--quick" in sys.argv, "kvm": True, "passed": 2 - bad, "failed": int(bad),
           "checks": checks}, open(sys.argv[sys.argv.index("--result") + 1], "w"))
"""


class Pipeline(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        self.root, self.fake, self.out = base / "project", base / "fake", base / "out"
        for folder in (self.root / "tests", self.fake / "bin"):
            folder.mkdir(parents=True)
        (self.root / "profile.json").write_text(json.dumps({"schema": 1, "name": "demo", "branding": {"fileName": "demo"}}))
        (self.root / "flake.lock").write_text(json.dumps(LOCK))
        (self.root / "VERSION").write_text("1.2.3\n")
        (self.root / "tests/smoke.py").write_text(SMOKE)
        nix = self.fake / "bin/nix"
        nix.write_text(NIX)
        nix.chmod(0o755)
        store = self.fake / "bin/nix-store"
        store.write_text(NIX_STORE)
        store.chmod(0o755)
        self.env = {**os.environ, "PATH": f"{self.fake}/bin:{os.environ['PATH']}", "FAKE": str(self.fake),
                    "GIT_CEILING_DIRECTORIES": str(base)}

    def tearDown(self):
        self.tmp.cleanup()

    def argv(self, *arguments):
        return [sys.executable, str(STUDIO / "pipeline.py"), "--project", str(self.root), *arguments]

    def run_job(self, *arguments):
        done = subprocess.run(self.argv(*arguments), env=self.env, capture_output=True, text=True, timeout=60)
        self.messages = [json.loads(line[2:]) for line in done.stdout.splitlines() if line.startswith("::")]
        self.text = done.stdout + done.stderr
        return done.returncode

    def export(self, *more):
        return self.run_job("export", "--out", str(self.out), *more)

    def exported(self):
        return sorted(p.name for p in self.out.iterdir()) if self.out.is_dir() else []

    def test_export_leaves_image_checksum_and_record(self):
        self.assertEqual(self.export(), 0, getattr(self, "text", ""))
        self.assertEqual(self.exported(), ["demo-1.0-x86_64.iso", "demo-1.0-x86_64.iso.json", "demo-1.0-x86_64.iso.sha256"])
        record = json.loads((self.out / "demo-1.0-x86_64.iso.json").read_text())
        self.assertEqual(record["sha256"], hashlib.sha256(b"an image").hexdigest())
        self.assertEqual(record["bytes"], 8)
        self.assertEqual(record["builder"], "1.2.3")
        self.assertEqual(record["nixpkgs"], "nixos-26.11.1.aaaa")
        self.assertEqual((record["test"]["kind"], record["test"]["passed"], record["test"]["overridden"]), ("full", 2, False))
        self.assertEqual(subprocess.run(["sha256sum", "-c", "demo-1.0-x86_64.iso.sha256"], cwd=self.out, capture_output=True).returncode, 0)

    def installers(self, *names):
        folder = self.root / "payload/plugins"
        folder.mkdir(parents=True, exist_ok=True)
        for name in names:
            (folder / name).write_text(name)
        (self.root / "profile.json").write_text(json.dumps({"schema": 1, "branding": {"fileName": "demo"}, "plugins": [
            {"name": n, "file": n, "sha256": hashlib.sha256(n.encode()).hexdigest()} for n in names]}))
        return folder

    def test_plug_in_installers_reach_nix_once(self):
        self.installers("a.exe", "b.msi")
        self.assertEqual(self.run_job("plugins"), 0, self.text)
        self.assertEqual(self.run_job("export", "--out", str(self.out)), 0, self.text)
        self.assertEqual((self.fake / "calls").read_text().count("--add-fixed"), 2)

    def test_a_vst_folder_reaches_nix_as_a_folder(self):
        entry = {"name": "Mine", "file": "Mine", "sha256": "0" * 64, "linux": 0, "windows": 1}
        (self.root / "payload/plugins/Mine").mkdir(parents=True)
        (self.root / "payload/plugins/Mine/a.dll").write_bytes(b"MZ")
        for windows, calls in ((False, 0), (True, 1)):
            (self.root / "profile.json").write_text(json.dumps({"schema": 1, "branding": {"fileName": "demo"}, "windows": {"enable": windows}, "pluginFolders": [entry]}))
            self.run_job("plugins")
            self.assertEqual((self.fake / "calls").read_text().count("--print-fixed-path --recursive sha256 " + "0" * 64) if calls else 0, calls)
        self.assertIn("The folder Mine changed after you added it", self.text)

    def test_the_export_names_libraries_that_plug_ins_miss(self):
        (self.root / "payload/plugins/Mine").mkdir(parents=True)
        (self.fake / "libraries").write_text('{"Synth.so": ["libold.so.1"]}')
        (self.fake / "same").touch()
        (self.root / "profile.json").write_text(json.dumps({"schema": 1, "branding": {"fileName": "demo"}, "pluginFolders": [
            {"name": "Mine", "file": "Mine", "sha256": "0" * 64, "linux": 1, "windows": 0}]}))
        self.assertEqual(self.export(), 0, getattr(self, "text", ""))
        self.assertIn("Synth.so may not load: DAW-OS does not have libold.so.1.", self.text)
        self.assertEqual(next(m["result"] for m in self.messages if "result" in m)["libraries"], {"Synth.so": ["libold.so.1"]})

    def test_a_missing_or_changed_installer_stops_before_the_build(self):
        folder = self.installers("a.exe")
        (folder / "a.exe").write_text("other")
        self.assertEqual(self.run_job("export", "--out", str(self.out)), 1)
        self.assertIn("a.exe changed after you added it", self.text)
        (folder / "a.exe").unlink()
        self.assertEqual(self.run_job("export", "--out", str(self.out)), pipeline.CONFLICT)
        self.assertIn("The file a.exe is missing", self.text)
        self.assertNotIn(" build ", (self.fake / "calls").read_text())

    def started(self, **settings):
        """The numbers of the start entries that the full test starts, and what the record says of the others."""
        (self.root / "profile.json").write_text(json.dumps({"schema": 1, "branding": {"fileName": "demo"}, "unfree": True, **settings}))
        self.assertEqual(self.export("--replace"), 0, getattr(self, "text", ""))
        record = json.loads(next(self.out.glob("*.iso.json")).read_text())
        return (self.fake / "entries").read_text().split(), record["test"]["notStarted"]

    def test_an_entry_with_nvidias_driver_is_not_started_and_named(self):
        entries = [{"name": "Zen", "kernel": "zen"}, {"name": "NVIDIA", "graphics": "nvidia"}, {"name": "Newest", "kernel": "latest"}]
        self.assertEqual(self.started(boot={"entries": entries}), (["0", "1", "3"], ["NVIDIA"]))

    def test_with_nvidias_driver_in_the_first_entry_safe_graphics_is_tested(self):
        self.assertEqual(self.started(hardware={"graphics": "nvidia"}, boot={"entries": [{"name": "Standard", "graphics": "auto"}]}),
                         (["2", "1"], ["the first entry"]))

    def test_how_this_computer_builds(self):
        self.assertEqual(building.options(self.root), [])
        key = "mine-1:" + "A" * 43 + "="
        for wrong in ({"cache": "http://a.b", "key": key}, {"cache": "https://a.b"}, {"key": key}, {"jobs": 65}, {"cores": True}, {"secret": "x"}, []):
            with self.assertRaises(building.rules.Refused, msg=str(wrong)):
                building.write(self.root, wrong)
        building.write(self.root, {"cache": "https://mine.example.org", "key": key, "jobs": 2, "cores": 3})
        self.assertEqual(self.export(), 0, getattr(self, "text", ""))
        built = next(line for line in (self.fake / "calls").read_text().splitlines() if "-o result-iso" in line)
        self.assertIn(f"--option extra-substituters https://mine.example.org --option extra-trusted-public-keys {key} --max-jobs 2 --cores 3", built)
        self.assertNotIn("mine.example.org", (self.out / "demo-1.0-x86_64.iso.json").read_text())

    def test_the_record_names_the_largest_parts(self):
        self.assertEqual(self.export(), 0, getattr(self, "text", ""))
        record = json.loads(next(self.out.glob("*.iso.json")).read_text())
        self.assertEqual((len(record["largest"]), record["largest"][0]), (20, ["part-25", 25000]))

    def test_the_list_of_all_software_is_beside_the_iso(self):
        (self.root / "scripts").mkdir()
        (self.root / "scripts/software_list.py").write_text("print('{}')")
        self.assertEqual(self.export(), 0, getattr(self, "text", ""))
        self.assertIn("demo-1.0-x86_64.iso.cdx.json", self.exported())

    def image(self, replace=False, kvm=True, free=100):
        with unittest.mock.patch.dict(os.environ, self.env), unittest.mock.patch.object(pipeline.os, "access", return_value=kvm), \
                unittest.mock.patch.object(pipeline, "free", return_value=free * pipeline.GIB), contextlib.redirect_stdout(io.StringIO()) as said:
            pipeline.disk_image(self.root, "raw-efi", self.out, replace)
        return said.getvalue()

    def test_a_disk_image_with_its_checksum(self):
        self.assertIn('"kind": "raw-efi"', self.image())
        self.assertEqual(self.exported(), ["demo-1.0-raw-efi.img", "demo-1.0-raw-efi.img.sha256"])
        self.assertIn(hashlib.sha256(b"a disk").hexdigest(), (self.out / "demo-1.0-raw-efi.img.sha256").read_text())
        with self.assertRaises(pipeline.Failed) as problem:
            self.image()
        self.assertEqual(problem.exception.code, pipeline.EXISTS)
        self.image(replace=True)

    def test_a_disk_image_needs_a_virtual_computer_and_much_room(self):
        for wrong, words in (({"kvm": False}, "/dev/kvm"), ({"free": 30}, "GiB free")):
            with self.assertRaisesRegex(pipeline.Failed, words):
                self.image(**wrong)
        self.assertEqual(self.exported(), [])

    def test_an_export_does_not_fail_when_the_sizes_are_unknown(self):
        (self.fake / "no-sizes").touch()
        self.assertEqual(self.export(), 0, getattr(self, "text", ""))
        self.assertEqual(json.loads(next(self.out.glob("*.iso.json")).read_text())["largest"], [])

    def test_a_failed_boot_test_blocks_the_export(self):
        (self.fake / "broken").touch()
        self.assertEqual(self.export(), pipeline.BLOCKED)
        self.assertEqual(self.exported(), [])
        self.assertIn({"blocked": ["sound"], "screenshots": unittest.mock.ANY}, self.messages)

    def test_the_override_is_written_in_the_record(self):
        (self.fake / "broken").touch()
        self.export()
        self.assertEqual(self.export("--override"), 0, self.text)
        test = json.loads((self.out / "demo-1.0-x86_64.iso.json").read_text())["test"]
        self.assertEqual((test["overridden"], test["failedChecks"]), (True, ["sound"]))
        self.assertEqual((self.fake / "tested").read_text(), "x", "the failed test was run a second time")

    def test_a_skipped_test_is_never_called_tested(self):
        self.assertEqual(self.export("--test", "none"), 0)
        self.assertFalse((self.fake / "tested").exists())
        self.assertFalse(json.loads((self.out / "demo-1.0-x86_64.iso.json").read_text())["test"]["run"])

    def test_a_quick_result_does_not_count_as_a_full_one(self):
        self.export("--test", "quick")
        self.export("--test", "full", "--replace")
        self.assertEqual((self.fake / "tested").read_text(), "xx")
        self.export("--test", "full", "--replace")
        self.assertEqual((self.fake / "tested").read_text(), "xx", "a passed image was tested again")

    def test_an_iso_is_not_overwritten_without_asking(self):
        self.export()
        (self.out / "demo-1.0-x86_64.iso").write_bytes(b"precious")
        self.assertEqual(self.export(), 4)
        self.assertEqual((self.out / "demo-1.0-x86_64.iso").read_bytes(), b"precious")
        self.assertEqual((self.fake / "calls").read_text().count(" build .#iso "), 1, "it built first and refused then")
        (self.fake / "broken").touch()
        shutil.rmtree(self.root / ".studio")
        self.assertEqual(self.export("--replace"), pipeline.BLOCKED)
        self.assertIn("demo-1.0-x86_64.iso is in that folder already. It is an earlier one", self.text)
        (self.fake / "broken").unlink()
        self.assertEqual(self.export("--replace"), 0)
        self.assertEqual((self.out / "demo-1.0-x86_64.iso").read_bytes(), b"an image")

    def test_the_full_start_test_starts_every_entry_of_the_menu(self):
        profile = json.loads((self.root / "profile.json").read_text())
        profile["boot"] = {"entries": [{"name": "Zen", "kernel": "zen"}, {"name": "Safe", "parameters": ["nomodeset"]}]}
        (self.root / "profile.json").write_text(json.dumps(profile))
        self.assertEqual(self.export(), 0, self.text)
        self.assertEqual((self.fake / "tested").read_text(), "xxx")
        self.assertIn('"passed": 6', self.text)
        # The same image again: the result of all of them is known.
        self.assertEqual(self.export("--replace"), 0, self.text)
        self.assertEqual((self.fake / "tested").read_text(), "xxx")

    def test_settings_that_do_not_go_together_stop_the_export_before_the_build(self):
        (self.fake / "answers").write_text(json.dumps({"drivers": {"zen": {"r8125": "broken"}}, "packages": {
            "nope": {"state": "missing"}, "slow": {"state": "ok", "path": "/nix/store/slow"}, "ready": {"state": "ok", "path": "/nix/store/ready"}}}))
        (self.root / "profile.json").write_text(json.dumps({"schema": 1, "branding": {"fileName": "demo"}, "packages": ["nope", "slow", "ready"]}))
        self.assertEqual(self.export(), pipeline.CONFLICT)
        found = next(m["compat"] for m in self.messages if "compat" in m)
        self.assertEqual([(one["id"], one["level"]) for one in found], [("package-nope", "stop"), ("driver-r8125", "stop"), ("package-slow", "advice")])
        self.assertIn("Stops the build (PKG-02): There is no package named nope", self.text)
        self.assertNotIn(" build ", (self.fake / "calls").read_text())
        self.assertEqual(self.run_job("check"), pipeline.CONFLICT)
        self.assertEqual(self.export("--anyway"), pipeline.CONFLICT, "no option builds an image with settings that cannot work")
        self.assertNotIn(" build ", (self.fake / "calls").read_text())

    def test_what_builds_but_does_not_work_stops_the_export_too(self):
        (self.root / "profile.json").write_text(json.dumps({"schema": 1, "desktop": "xfce", "theme": {"glassEffect": "strong"}, "branding": {"fileName": "demo"}}))
        self.assertEqual(self.export("--anyway"), pipeline.CONFLICT)
        self.assertIn("Does not work (DSK-06): The glass effect works on KDE Plasma only", self.text)
        self.assertNotIn(" build ", (self.fake / "calls").read_text())

    def test_advice_is_asked_once_and_comes_back_with_the_setting(self):
        def use(wine):
            (self.root / "profile.json").write_text(json.dumps({"schema": 1, "branding": {"fileName": "demo"}, "windows": {"wine": wine}}))
        use("cubase")
        self.assertEqual(self.export("--ask"), pipeline.CONFLICT)
        self.assertNotIn(" build ", (self.fake / "calls").read_text())
        self.assertEqual(self.run_job("check"), 0, "advice alone does not make a check fail")
        self.assertEqual(self.export("--ask", "--anyway"), 0, self.text)
        self.assertEqual(self.export("--ask", "--replace"), 0, "the same advice was asked again")
        use("stable")
        self.assertEqual(self.export("--ask", "--replace"), 0, self.text)
        use("cubase")
        self.assertEqual(self.export("--ask", "--replace"), pipeline.CONFLICT)
        self.assertEqual(self.export("--replace"), 0, "without --ask, as from a terminal, advice is only printed")

    def test_a_wrong_setting_is_explained(self):
        (self.fake / "bad-profile").touch()
        self.assertEqual(self.export(), 1)
        self.assertIn("There is no package named nope", self.text)
        self.assertEqual(self.exported(), [])

    def test_a_mistake_in_your_own_settings_is_said_without_the_long_paths(self):
        # What Nix 2.31 and NixOS 26.11 print, shortened.
        file = "/nix/store/" + "d" * 32 + "-source/payload/custom.nix"
        start = "error:\n       … while calling the 'seq' builtin\n\n       (stack trace truncated)\n\n       error: "
        for said, wanted in (
            (f"The option `services.flatpack' does not exist. Definition values:\n       - In `{file}':\n           {{\n             enable = true;\n           }}\n\n       Did you mean `services.flatpak'?",
             "The option `services.flatpack' does not exist.\nDid you mean `services.flatpak'?"),
            (f"A definition for option `services.flatpak.enable' is not of type `boolean'. Definition values:\n       - In `{file}': \"yes\"",
             "A definition for option `services.flatpak.enable' is not of type `boolean'. Definition values:\n- In custom.nix: \"yes\""),
            (f"syntax error, unexpected '}}', expecting ';'\n       at {file}:3:34:\n            3| {{ a = true }}\n             |      ^\n",
             "Line 3: syntax error, unexpected '}', expecting ';'."),
            (f"attribute 'helo' missing\n       at {file}:1:49:\n            1| pkgs.helo\n             | ^\n            2|\n       Did you mean one of halo or hello?",
             "Line 1: attribute 'helo' missing. Did you mean one of halo or hello?"),
        ):
            self.assertEqual(pipeline.in_custom(start + said), wanted)
            self.assertEqual(pipeline.failed(start + said).field, "customModule")
        # It is named in the trace, but the mistake is somewhere else.
        self.assertIsNone(pipeline.in_custom(f"error:\n   … while evaluating definitions from `{file}'\n\n   error: something else"))
        self.assertIsNone(pipeline.in_custom(None))
        self.assertEqual(pipeline.explain("error:\n       Failed assertions:\n       - Choose one\n         of two."),
                         "NixOS does not accept this combination: - Choose one of two.")

    def test_a_copy_that_fails_leaves_nothing(self):
        with self.assertRaises(pipeline.Failed):
            pipeline.copy_checked(self.root, self.root / "x.iso")
        self.assertEqual(list(self.root.glob("*.part")), [])

    def test_stop_ends_the_build_and_leaves_no_part_file(self):
        (self.fake / "slow").touch()
        job = subprocess.Popen(self.argv("export", "--out", str(self.out)), env=self.env, stdout=subprocess.DEVNULL,
                               stderr=subprocess.DEVNULL, start_new_session=True)
        for _ in range(100):
            if (self.fake / "started").exists():
                break
            time.sleep(0.1)
        os.killpg(job.pid, signal.SIGTERM)
        self.assertNotEqual(job.wait(10), 0)
        self.assertEqual(self.exported(), [])

    def test_preview_names_what_takes_hours(self):
        (self.fake / "dry-run").write_text(
            "these 3 derivations will be built:\n  /nix/store/a-linux-6.18.70.drv\n  /nix/store/b-linux-6.18.70-modules.drv\n"
            "  /nix/store/c-x.drv\nthese 90 paths will be fetched (3.5 GiB download, 10.8 GiB unpacked):\n  /nix/store/d-firefox-unwrapped-1\n")
        self.assertEqual(self.run_job("preview"), 0, self.text)
        result = self.messages[-1]["result"]
        self.assertEqual((result["build"], result["download"], result["heavy"]), (3, "3.5 GiB", ["the Linux kernel"]))
        # Every image makes its own start files; that is not compiling a kernel.
        small = pipeline.read_dry_run("this derivation will be built:\n  /nix/store/a-initrd-linux-6.18.70.drv\n")
        self.assertEqual(small["heavy"], [])

    def test_an_update_changes_nothing_until_it_is_kept(self):
        before = (self.root / "flake.lock").read_text()
        self.assertEqual(self.run_job("update"), 0, self.text)
        self.assertEqual((self.root / "flake.lock").read_text(), before)
        self.assertEqual(self.messages[-1]["result"]["changes"], ["firefox: 1 -> 2"])
        self.assertEqual(self.run_job("discard"), 0)
        self.assertEqual((self.root / "flake.lock").read_text(), before)
        self.assertFalse((self.root / ".studio/candidate").exists())
        self.run_job("update")
        self.assertEqual(self.run_job("keep"), 0)
        self.assertIn("26.11.2.bbbb", (self.root / "flake.lock").read_text())
        old = history.entries(self.root)[0]
        history.restore(self.root, old["id"])
        self.assertEqual((self.root / "flake.lock").read_text(), before)

    def test_no_newer_packages(self):
        (self.fake / "no-news").touch()
        self.assertEqual(self.run_job("update"), 0)
        self.assertEqual(self.messages[-1], {"result": {"newer": False}})

    def test_clean_up_keeps_the_newest_and_files_it_does_not_know(self):
        for version in ("1", "2", "3"):
            self.export("--test", "none", "--replace")
            entry = next(e for e in (self.root / ".studio/history").iterdir() if not e.name.startswith("202601"))
            shutil.copy(self.out / "demo-1.0-x86_64.iso", self.out / f"v{version}.iso")
            data = json.loads((entry / "entry.json").read_text())
            data["details"]["iso"] = f"v{version}.iso"
            target = self.root / ".studio/history" / f"2026010{version}-000000"
            shutil.move(entry, target)
            (target / "entry.json").write_text(json.dumps(data))
        (self.out / "mine.iso").write_bytes(b"not from this tool")
        self.assertEqual(self.run_job("clean", "--keep", "2"), 0)
        self.assertTrue((self.out / "v1.iso").exists(), "removed without --yes")
        self.assertEqual(self.run_job("clean", "--keep", "2", "--yes"), 0, self.text)
        self.assertEqual([(self.out / f).exists() for f in ("v1.iso", "v2.iso", "v3.iso", "mine.iso")], [False, True, True, True])


if __name__ == "__main__":
    unittest.main()
