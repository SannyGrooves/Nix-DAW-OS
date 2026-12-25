"""Tests for the branding tool. No Nix, no browser: a temporary project and fake build commands."""
import json
import sys
import tempfile
import threading
import time
import unittest
import unittest.mock
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import builder  # noqa: E402
import studio  # noqa: E402

PNG = b"\x89PNG\r\n\x1a\n" + b"\0" * 24
JPG = b"\xff\xd8\xff\xe0" + b"\0" * 24
SVG = b'<?xml version="1.0"?>\n<svg xmlns="http://www.w3.org/2000/svg" width="8" height="8"/>'

PROFILE = {
    "schema": 1,
    "name": "daw-os",
    "theme": {"mode": "dark", "accent": "#0078D4"},
    "audio": {"quantum": 256},
    "branding": {"name": "DAW-OS", "volumeId": "DAWOS", "fileName": "daw-os"},
}


def brand(**changes):
    return {**studio.DEFAULTS, **changes}


class Validation(unittest.TestCase):
    def test_defaults_are_valid(self):
        self.assertEqual(studio.validate_branding(brand()), {})

    def test_names_that_would_break_a_boot_menu_are_refused(self):
        for name in ["", "x" * 33, "My'OS", 'a"b', "a\nb", "a$b", "a\\b"]:
            self.assertIn("name", studio.validate_branding(brand(name=name)), name)

    def test_volume_label_is_capitals_and_at_most_32(self):
        for label in ["lower", "HAS SPACE", "A" * 33, ""]:
            self.assertIn("volumeId", studio.validate_branding(brand(volumeId=label)), label)

    def test_file_name_cannot_hold_a_path(self):
        for name in ["../x", "a/b", "a b", ""]:
            self.assertIn("fileName", studio.validate_branding(brand(fileName=name)), name)

    def test_website_is_empty_or_https(self):
        self.assertEqual(studio.validate_branding(brand(website="")), {})
        self.assertEqual(studio.validate_branding(brand(website="https://example.org/os")), {})
        for url in ["javascript:alert(1)", "http://x", "https://a b"]:
            self.assertIn("website", studio.validate_branding(brand(website=url)), url)

    def test_unknown_field_is_refused(self):
        self.assertIn("colour", studio.validate_branding(brand(colour="red")))


class Files(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "profile.json").write_text(json.dumps(PROFILE))
        self.project = studio.Project(self.root)

    def tearDown(self):
        self.tmp.cleanup()

    def saved(self):
        return json.loads((self.root / "profile.json").read_text())

    def test_save_keeps_settings_it_does_not_edit(self):
        self.project.save({"branding": brand(name="My Studio")})
        self.assertEqual(self.saved()["audio"], {"quantum": 256})
        self.assertEqual(self.saved()["branding"]["name"], "My Studio")

    def test_save_refuses_other_sections(self):
        with self.assertRaises(studio.Refused):
            self.project.save({"schema": 2})
        with self.assertRaises(studio.Refused):
            self.project.save({"weather": {}})

    def test_bad_value_leaves_the_file_untouched(self):
        before = (self.root / "profile.json").read_text()
        with self.assertRaises(studio.Refused):
            self.project.save({"branding": brand(volumeId="no good")})
        self.assertEqual((self.root / "profile.json").read_text(), before)

    def test_the_tray_tool_can_be_left_out(self):
        self.project.save({"tray": {"latencyChecker": False}})
        self.assertEqual(self.saved()["tray"], {"latencyChecker": False})

    def test_tray_settings_are_checked(self):
        before = (self.root / "profile.json").read_text()
        for wrong in [{"latencyChecker": "no"}, {"latencyChecker": 0}, {"weather": True}, []]:
            with self.assertRaises(studio.Refused, msg=wrong):
                self.project.save({"tray": wrong})
        self.assertEqual((self.root / "profile.json").read_text(), before)

    def test_accent_and_mode_are_checked(self):
        self.project.save({"theme": {"mode": "light", "accent": "#112233"}})
        self.assertEqual(self.saved()["theme"]["mode"], "light")
        with self.assertRaises(studio.Refused):
            self.project.save({"theme": {"accent": "blue"}})

    def test_upload_is_stored_under_a_fixed_name(self):
        self.project.set_asset("logo", PNG)
        self.assertEqual((self.root / "branding/logo.png").read_bytes(), PNG)
        self.assertEqual(self.saved()["branding"]["logo"], "logo.png")

    def test_new_upload_replaces_the_other_format(self):
        self.project.set_asset("logo", PNG)
        self.project.set_asset("logo", SVG)
        self.assertFalse((self.root / "branding/logo.png").exists())
        self.assertEqual(self.saved()["branding"]["logo"], "logo.svg")

    def test_wallpaper_may_be_jpeg_but_not_svg(self):
        self.project.set_asset("wallpaper", JPG)
        self.assertEqual(self.saved()["branding"]["wallpaper"], "wallpaper.jpg")
        with self.assertRaises(studio.Refused):
            self.project.set_asset("wallpaper", SVG)

    def test_upload_of_something_else_is_refused(self):
        for data in [b"MZ\x90\0", b"<html><script>", b""]:
            with self.assertRaises(studio.Refused):
                self.project.set_asset("logo", data)

    def test_unknown_kind_is_refused(self):
        with self.assertRaises(studio.Refused):
            self.project.set_asset("../profile", PNG)

    def test_removing_an_asset_returns_to_the_default(self):
        self.project.set_asset("bootImage", PNG)
        self.project.remove_asset("bootImage")
        self.assertEqual(self.saved()["branding"]["bootImage"], "")
        self.assertIsNone(self.project.asset("bootImage"))


class ExportFolder(unittest.TestCase):
    def test_uses_the_windows_downloads_folder_when_there_is_exactly_one(self):
        with tempfile.TemporaryDirectory() as tmp:
            users = Path(tmp)
            for name in ["sanny", "Public", "Default"]:
                (users / name / "Downloads").mkdir(parents=True)
            self.assertEqual(studio.default_out(Path("/p"), users), str(users / "sanny" / "Downloads"))

    def test_otherwise_uses_dist_in_the_project(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(studio.default_out(Path("/p"), Path(tmp) / "none"), "/p/dist")
            for name in ["a", "b"]:
                (Path(tmp) / name / "Downloads").mkdir(parents=True)
            self.assertEqual(studio.default_out(Path("/p"), Path(tmp)), "/p/dist")


class Server(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "profile.json").write_text(json.dumps(PROFILE))
        say = [sys.executable, "-c", "import sys, time; print('building', sys.argv[1], flush=True); time.sleep(float(sys.argv[2]))"]
        self.server = studio.make_server(
            self.root, token="secret", port=0,
            check_command=say + ["check", "0"],
            export_command=lambda out, *options: say + [out, "30" if out.endswith("slow") else "0"],
        )
        self.port = self.server.server_address[1]
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def tearDown(self):
        self.server.job.cancel()
        self.server.shutdown()
        self.server.server_close()
        self.tmp.cleanup()

    def request(self, method, path, body=None, headers=None, token="secret"):
        headers = dict(headers or {})
        if token:
            headers["X-Studio-Token"] = token
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", data=body, method=method, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=10) as answer:
                return answer.status, answer.read()
        except urllib.error.HTTPError as error:
            return error.code, error.read()

    def wait_for_job(self):
        for _ in range(100):
            state = json.loads(self.request("GET", "/api/job")[1])
            if not state["running"]:
                return state
            time.sleep(0.05)
        self.fail("the job did not end")

    def test_without_the_token_nothing_is_served(self):
        for path in ["/", "/api/state", "/asset/logo"]:
            self.assertEqual(self.request("GET", path, token=None)[0], 403, path)

    def test_another_site_cannot_call_the_tool(self):
        self.assertEqual(self.request("GET", "/api/state", headers={"Origin": "https://evil.example"})[0], 403)
        self.assertEqual(self.request("GET", "/api/state", headers={"Host": "evil.example"})[0], 403)

    def test_state_holds_the_branding_with_defaults_filled_in(self):
        status, body = self.request("GET", "/api/state")
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body)["branding"]["menuLabel"], "Live")

    def test_state_has_the_tray_tool_on_unless_the_profile_says_otherwise(self):
        status, body = self.request("GET", "/api/state")
        self.assertEqual(json.loads(body)["tray"], {"latencyChecker": True})

    def test_the_page_hears_of_a_newer_builder(self):
        (self.root / "VERSION").write_text("1.6.9\n")
        self.assertEqual(json.loads(self.request("GET", "/api/state")[1])["builder"], "1.6.9")
        for there, wanted in (("1.6.10", "1.6.10"), ("1.6.9", None), ("1.5.1", None), ("<b>9.9</b>", None)):
            self.server.newest = builder.Newest(self.root, lambda there=there: there)
            self.assertEqual(json.loads(self.request("GET", "/api/newer")[1]), {"version": wanted}, there)

    def test_without_internet_there_is_no_newer_builder(self):
        (self.root / "VERSION").write_text("1.0.0")
        self.server.newest = builder.Newest(self.root, unittest.mock.Mock(side_effect=[OSError("no internet"), "1.0.1"]))
        self.assertEqual(json.loads(self.request("GET", "/api/newer")[1]), {"version": None})
        self.assertEqual(json.loads(self.request("GET", "/api/newer")[1]), {"version": "1.0.1"})

    def test_saving_keeps_a_copy_outside_the_folder(self):
        home = self.root / "home"
        installed = home / "iso-daw-builder"
        installed.mkdir(parents=True)
        (installed / "profile.json").write_text(json.dumps(PROFILE))
        copies = home / ".local/share/iso-daw-builder/settings"
        with unittest.mock.patch.object(Path, "home", return_value=home):
            studio.Project(self.root).save({"kernel": "latest"})
            self.assertFalse(copies.exists(), "a clone made a copy")
            copies.mkdir(parents=True)
            for day in range(10, 25):
                (copies / f"2020-01-{day}.json").write_text("{}")
            studio.Project(installed).save({"kernel": "latest"})
        kept = sorted(p.name for p in copies.iterdir())
        self.assertEqual(len(kept), 10)
        self.assertEqual(json.loads((copies / kept[-1]).read_text())["kernel"], "latest")

    def test_saving_over_http(self):
        body = json.dumps({"branding": brand(name="Night Shift")}).encode()
        self.assertEqual(self.request("PUT", "/api/profile", body)[0], 200)
        status, body = self.request("PUT", "/api/profile", json.dumps({"branding": brand(name="a$b")}).encode())
        self.assertEqual(status, 400)
        self.assertIn("name", json.loads(body)["errors"])

    def test_upload_and_read_back(self):
        self.assertEqual(self.request("POST", "/api/asset/logo", PNG)[0], 200)
        self.assertEqual(self.request("GET", "/asset/logo?token=secret", token=None)[1], PNG)

    def test_export_passes_the_folder_as_one_argument(self):
        out = str(self.root / "my iso; rm -rf")
        self.assertEqual(self.request("POST", "/api/export", json.dumps({"out": out}).encode())[0], 202)
        state = self.wait_for_job()
        self.assertEqual(state["code"], 0)
        self.assertIn(f"building {out}", state["log"])

    def test_export_asks_before_the_build_when_the_iso_is_there(self):
        old = self.root / "daw-os-1.0-x86_64.iso"
        old.write_bytes(b"old")
        status, body = self.request("POST", "/api/export", json.dumps({"out": str(self.root)}).encode())
        self.assertEqual((status, json.loads(body)["exists"]), (409, str(old)))
        self.assertIn("an earlier one, of", json.loads(body)["errors"]["out"])
        self.assertFalse(json.loads(self.request("GET", "/api/job")[1])["running"])
        self.assertEqual(self.request("POST", "/api/export", json.dumps({"out": str(self.root), "replace": True}).encode())[0], 202)

    def test_export_folder_must_be_absolute(self):
        self.assertEqual(self.request("POST", "/api/export", b'{"out": "relative/dir"}')[0], 400)

    def test_only_one_job_at_a_time_and_it_can_be_cancelled(self):
        slow = json.dumps({"out": str(self.root / "slow")}).encode()
        self.assertEqual(self.request("POST", "/api/export", slow)[0], 202)
        self.assertEqual(self.request("POST", "/api/check", b"")[0], 409)
        self.assertEqual(self.request("POST", "/api/job/cancel", b"")[0], 200)
        state = self.wait_for_job()
        self.assertNotEqual(state["code"], 0)
        self.assertTrue(state["cancelled"])


if __name__ == "__main__":
    unittest.main()
