"""Settings, programs, package search, history and sharing. No Nix and no network."""
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import unittest.mock
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

import test_studio  # noqa: F401  (puts the tool on the path)
import compat
import custom
import folders
import history
import packages
import pipeline
import rules
import share
import studio

from test_ready import MAC, SO, dll  # in pkgs/plugin-installer

REPO = Path(__file__).resolve().parents[3]
EXE = b"MZ" + b"\0" * 40


class Rules(unittest.TestCase):
    def test_the_defaults_and_the_project_profile_are_valid(self):
        self.assertEqual(rules.validate(rules.DEFAULTS), {})
        self.assertEqual(rules.validate(json.loads((REPO / "profile.json").read_text())), {})

    def test_every_setting_has_a_rule_and_is_known_to_nix(self):
        paths = {path for path, _ in rules.flatten(rules.DEFAULTS)}
        self.assertEqual(paths, set(rules.RULES))
        nix = (REPO / "lib/profile.nix").read_text()
        for path in paths:
            self.assertRegex(nix, rf"\b{re.escape(path.rsplit('.', 1)[-1])}\b", path)

    def test_rustyfiles_is_the_file_manager_and_is_on_the_taskbar(self):
        for profile in (rules.DEFAULTS, rules.complete(json.loads((REPO / "profile.json").read_text()))):
            self.assertEqual(profile["fileManager"], "rustyfiles")
            self.assertEqual(profile["taskbar"]["pinned"][0], "com.rustyfiles.linux")

    def test_the_page_offers_the_file_managers_and_says_what_a_first_build_costs(self):
        page = (REPO / "tools/studio/static/index.html").read_text()
        choice = re.search(r'<select data-key="fileManager"[^>]*>(.*?)</select>', page, re.S)[1]
        self.assertEqual(re.findall(r'value="([a-z]+)"', choice), list(rules.FOLDERS))
        self.assertEqual(re.findall(r'\{ value: "([a-z]+)", name:', page), list(rules.FOLDERS))
        self.assertRegex(page, r'data-when="fileManager=rustyfiles">[^<]*compil')
        self.assertIn("Search file manager to use", page)
        source = re.search(r'from: "(github\.com/[^"]+)"', page)[1]
        self.assertIn(f'url = "https://{source}/archive/', (REPO / "flake.nix").read_text())

    def test_twindesk_is_a_choice_on_the_page_and_off_in_older_settings(self):
        page = (REPO / "tools/studio/static/index.html").read_text()
        self.assertIn('type="checkbox" data-key="twinDesk"', page)
        self.assertIs(rules.complete({"desktop": "gnome"})["twinDesk"], False)
        source = re.search(r'href="https://(github\.com/[^"]*TwinDesk)"', page)[1]
        self.assertIn(f'url = "https://{source}/archive/', (REPO / "flake.nix").read_text())

    def test_smooth_is_a_choice_on_the_page_and_off_in_older_settings(self):
        page = (REPO / "tools/studio/static/index.html").read_text()
        self.assertIn('type="checkbox" data-key="smooth"', page)
        self.assertIs(rules.complete({"desktop": "gnome"})["smooth"], False)
        source = re.search(r'href="https://(github\.com/[^"]*smooth-linux-)"', page)[1]
        self.assertIn(f'url = "https://{source}/archive/', (REPO / "flake.nix").read_text())

    def test_wrong_values_are_named_by_their_path(self):
        for path, wrong in [
            ("audio.quantum", "lots"), ("audio.quantum", 16), ("audio.quantum", True), ("audio.quantum", 128.0), ("audio.rate", 22050),
            ("audio.server", "oss"), ("audio.jackDevice", "hw:0; reboot"), ("audio.daws", "ardour"), ("audio.plugins", ["a b"]),
            ("tuning.power", "turbo"), ("tuning.dawMode", 1), ("tuning.extraDaws", ["a/b"]), ("kernel", "hardened"), ("windows.enable", "yes"),
            ("packages", ["x", "x"]), ("unfree", None), ("iso.compression", "xz"), ("locale.language", "Dutch"),
            ("locale.keyboard", "us'"), ("locale.timeZone", "../etc/passwd"), ("taskbar.pinned", ["a"] * 13), ("fileManager", "nemo"),
            ("desktop", "mate"), ("twinDesk", "yes"), ("theme.macStyle", "sonoma"),
            ("boot.textMenu", "no"), ("boot.entries", {}), ("boot.entries", [{"name": "x"}]), ("boot.entries", [{"kernel": "zen"}]),
            ("boot.entries", [{"name": "x", "kernel": "hardened"}]), ("boot.entries", [{"name": "x", "parameters": ["a b"]}]),
            ("boot.entries", [{"name": "x'", "kernel": "zen"}]), ("boot.entries", [{"name": "x", "kernel": "zen", "init": "y"}]),
            ("boot.entries", [{"name": "x", "kernel": "zen"}, {"name": "X", "kernel": "latest"}]),
            ("boot.entries", [{"name": f"x{n}", "kernel": "zen"} for n in range(7)]), ("boot.entries", [{"name": "x", "parameters": "quiet"}]),
            ("boot.timeout", 0), ("boot.splashTheme", "../x"), ("boot.memtest", "on"), ("branding.menuPrefix", "a\nb"), ("branding.edition", "'x"),
            ("iso.manuals", 1), ("iso.rescueTools", None), ("storage.filesystems", ["btrfs"]), ("storage.filesystems", ["zfs", "zfs"]),
            ("extras.flatpak", "yes"), ("extras.appimage", 0), ("locale.formats", "nl"), ("audio.minQuantum", 8), ("audio.maxQuantum", 9000),
            ("audio.allowedRates", [22050]), ("audio.allowedRates", [44100]), ("audio.allowedRates", ["48000"]), ("audio.allowedRates", 48000),
            ("audio.resampleQuality", 15), ("audio.jackByDefault", "yes"), ("audio.modules", ["reverb"]), ("audio.modules", [True]), ("audio.modules", ["network", "network"]),
            ("audio.jackPeriods", 1), ("audio.jackDesktopSound", 1), ("audio.systemCheck", None),
            ("soundCard.match", "a b"), ("soundCard.match", "x\"; y"), ("soundCard.name", "'x"), ("soundCard.headroom", -1), ("soundCard.headroom", True),
            ("soundCard.periodSize", 100), ("soundCard.periods", 1), ("soundCard.neverSleep", 0), ("soundCard.proAudio", "on"), ("soundCard.irqMode", 1),
            ("soundCard.disableBatch", None), ("soundCard.rate", 22050), ("soundCard.format", "MP3"), ("soundCard.implicitFeedback", "1"), ("soundCard.volume", 1),
            ("locale.more", ["Dutch"]), ("locale.more", ["nl_NL", "nl_NL"]), ("locale.keyboardOptions", ["caps:x"]), ("locale.inputMethod", ["thai"]),
            ("desktopRemove", ["gnome-shell"]), ("desktopRemove", ["ptyxis"]), ("desktopSettings.nightLight", 1), ("desktopSettings.windowButtons", "top"), ("desktopSettings.screenScale", 150),
            ("defaultApps.audio", "a b"), ("defaultApps.web", "../x"), ("defaultApps.midi", None), ("fonts.extra", ["comic"]),
            ("browser.homepage", "javascript:x"), ("browser.homepage", "https://a.b/'"), ("browser.languages", ["xx"]), ("browser.noTelemetry", "yes"),
            ("network.openPorts", ["9000"]), ("network.openPorts", ["udp:0"]), ("network.openPorts", ["udp:70000"]), ("network.openPorts", ["tcp:20-10"]),
            ("network.openPorts", ["tcp:1; reboot"]), ("network.openPorts", ["udp:1", "udp:1"]), ("network.openPorts", [9000]), ("extras.printing", None),
            ("windows.scale", 110), ("windows.scale", "200"), ("windows.wine", "devel"), ("windows.asio", 1), ("windows.manager", "steam"),
            ("customModule", "../x.nix"), ("customModule", True),
            ("hardware.graphics", "amd"), ("hardware.videoAcceleration", 1), ("hardware.mesa", ["zink"]), ("hardware.bluetooth", "off"), ("hardware.devices", ["webcam"]), ("hardware.devices", ["tablet", "tablet"]),
            ("hardware.extraDrivers", ["broadcom_sta"]), ("hardware.cooling", True), ("kernelSettings.blockModules", ["a b"]), ("kernelSettings.blockModules", "pcspkr"), ("memory.zram", 1),
            ("install.encrypt", True), ("install.layout", "zfs"), ("install.besideWindows", "yes"), ("live.persistence", 1), ("iso.vmTools", "no"), ("iso.files", ["a b.pdf"]), ("iso.files", ["a.pdf", "A.pdf"]), ("iso.files", ["AutoRun.inf"]), ("iso.files", ["../x"]), ("install.swap", 65), ("install.swap", True), ("install.bootLoader", "grub"), ("install.autoLogin", 1), ("install.autoUpdate", "daily"),
            ("tuning.smt", 0), ("tuning.laptop", "yes"), ("tuning.wifiAwake", None), ("storage.scheduler", "none"),
            ("boot.entries", [{"name": "x", "graphics": "amd"}]),
        ]:
            section, _, key = path.partition(".")
            profile = rules.merge(rules.DEFAULTS, {section: {key: wrong}} if key else {section: wrong})
            self.assertEqual(list(rules.validate(profile)), [path], f"{path} = {wrong!r}")

    def test_the_buffer_lies_between_the_smallest_and_the_largest(self):
        for quantum, low, high, good in ((128, 128, 128, True), (128, 256, 2048, False), (512, 32, 256, False)):
            errors = rules.validate(rules.merge(rules.DEFAULTS, {"audio": {"quantum": quantum, "minQuantum": low, "maxQuantum": high}}))
            self.assertEqual(list(errors), [] if good else ["audio.quantum"])
        # Settings from before there was a choice, with a buffer only.
        self.assertEqual(rules.validate({"audio": {"quantum": 64}}), {})

    def test_nvidias_driver_needs_proprietary_programs(self):
        entry = {"boot": {"entries": [{"name": "NVIDIA", "graphics": "nvidia"}]}}
        for wanted in ({"hardware": {"graphics": "nvidia-580"}}, entry):
            self.assertEqual(list(rules.validate(rules.merge(rules.DEFAULTS, wanted))), ["unfree"])
            self.assertEqual(rules.validate(rules.merge(rules.DEFAULTS, {**wanted, "unfree": True})), {})
        self.assertEqual(rules.validate({"hardware": {}, "boot": {"entries": [{"name": "Plain", "graphics": "auto"}]}}), {})

    def test_there_is_always_a_way_around_nvidias_driver(self):
        plain, main = rules.complete({}), rules.complete({"hardware": {"graphics": "nvidia"}, "boot": {"entries": [{"name": "Zen", "kernel": "zen"}]}})
        self.assertEqual(rules.menu(plain), [])
        self.assertEqual([entry["name"] for entry in rules.menu(main)], ["Zen", "Safe graphics"])
        self.assertEqual([rules.nvidia(main), *(rules.nvidia(main, entry) for entry in rules.menu(main))], [True, True, False])
        own = rules.complete({"hardware": {"graphics": "nvidia"}, "boot": {"entries": [{"name": "Basic", "parameters": ["nomodeset"]}]}})
        self.assertEqual([entry["name"] for entry in rules.menu(own)], ["Basic"])
        self.assertIn('name = "Safe graphics";\n      parameters = [ "nomodeset" "vga=792" ];', (REPO / "hosts/iso.nix").read_text())

    def test_saving_power_and_full_speed_do_not_go_together(self):
        for install, wrong in (({"snapshots": True}, []), ({"snapshots": True, "layout": "ext4"}, ["install.snapshots"]), ({"secureBoot": True}, ["install.secureBoot"]), ({"secureBoot": True, "bootLoader": "limine"}, [])):
            self.assertEqual(list(rules.validate(rules.merge(rules.DEFAULTS, {"install": install}))), wrong)
        for tuning, good in (({"laptop": True}, False), ({"laptop": True, "power": "automatic"}, True), ({"laptop": True, "power": "automatic", "idlePolling": True}, False)):
            self.assertEqual(list(rules.validate(rules.merge(rules.DEFAULTS, {"tuning": tuning}))), [] if good else ["tuning.laptop"])

    def test_a_name_for_the_sound_card_needs_to_know_which_card(self):
        for card, wrong in (({"name": "Studio"}, ["soundCard.match"]), ({"name": "Studio", "match": "Focusrite"}, []), ({"match": "usb-"}, [])):
            self.assertEqual(list(rules.validate(rules.merge(rules.DEFAULTS, {"soundCard": card}))), wrong)

    def test_the_page_offers_what_the_settings_accept(self):
        page = (REPO / "tools/studio/static/index.html").read_text()
        for path, all_of_them in (("locale.keyboardOptions", rules.KEYS), ("browser.languages", rules.FIREFOX), ("locale.inputMethod", None), ("fonts.extra", None), ("audio.modules", None)):
            box = re.search(rf'data-set="{re.escape(path)}".*?</div>', page, re.S)[0]
            offered = re.findall(r'type="checkbox" value="([^"]+)"', box)
            self.assertIsNone(rules.RULES[path](offered), path)
            if all_of_them:
                self.assertEqual(sorted(offered), sorted(all_of_them))
        nix = (REPO / "lib/profile.nix").read_text()
        for name in (*rules.KEYS, *rules.FIREFOX):
            self.assertIn(f'"{name}"', nix)

    def test_openings_in_the_firewall(self):
        self.assertIsNone(rules.RULES["network.openPorts"](["udp:9000", "tcp:8000-8010", "udp:65535"]))

    def test_the_recipes_are_complete(self):
        self.assertEqual(len({r["id"] for r in rules.RECIPES}), len(rules.RECIPES))
        self.assertEqual(len({r["title"] for r in rules.RECIPES}), len(rules.RECIPES))
        for recipe in rules.RECIPES:
            self.assertEqual(set(recipe), {"group", "id", "title", "text", "care", "lines"})
            text = "\n".join(recipe["lines"])
            self.assertTrue(recipe["title"] and recipe["text"] and text)
            for pair in ("{}", "[]", "()"):
                self.assertEqual(text.count(pair[0]), text.count(pair[1]), recipe["id"])

    def test_the_bundles_name_free_packages_that_the_settings_accept(self):
        for bundle in rules.BUNDLES.values():
            changes = {"audio": {"daws": bundle["daws"], "plugins": bundle["plugins"]}, "packages": bundle["packages"]}
            self.assertEqual(rules.validate(rules.merge(rules.DEFAULTS, changes)), {}, bundle["title"])
            self.assertGreater(bundle["megabytes"], 0)
            self.assertFalse({"reaper", "bitwig-studio", "renoise"} & {*bundle["daws"], *bundle["plugins"], *bundle["packages"]})

    def test_every_new_setting_has_a_control_on_the_page(self):
        page = (REPO / "tools/studio/static/index.html").read_text()
        for path, _ in rules.flatten(rules.DEFAULTS):
            if path in ("schema", "apps", "plugins", "pluginFolders", "icons.sha256", "branding.logo", "branding.wallpaper", "branding.bootImage", "theme.colors", "boot.entries", "iso.files"):
                continue  # these have a part of the page of their own
            self.assertRegex(page, rf'data-(key|list|set)="{re.escape(path)}"', path)
        for path in ("kernel", "iso.compression", "boot.splashTheme"):
            offered = re.findall(r'value="([a-z]+)"', re.search(rf'<select data-key="{path}"[^>]*>(.*?)</select>', page, re.S)[1])
            self.assertEqual([v for v in offered if rules.RULES[path](v)], [], path)
        offered = re.findall(r'value="([a-z0-9]+)"', re.search(r'data-set="storage.filesystems">(.*?)</div>', page, re.S)[1])
        self.assertIsNone(rules.RULES["storage.filesystems"](offered))

    def test_the_file_manager_is_the_same_everywhere(self):
        smoke = (REPO / "tests/smoke.py").read_text()
        page = (REPO / "tools/studio/static/index.html").read_text()
        for choice, entry in rules.FOLDERS.items():
            self.assertIsNone(rules.RULES["fileManager"](choice))
            self.assertIn(f'{choice}: "{entry}"', page)
        self.assertEqual(rules.DEFAULTS["taskbar"]["pinned"][0], "com.rustyfiles.linux")
        pinned = json.dumps(rules.DEFAULTS["taskbar"]["pinned"])
        self.assertIn("rules.merge(rules.DEFAULTS, given)", smoke)
        self.assertIn("FOLDERS = rules.FOLDERS", smoke)
        nix = " ".join((REPO / "lib/profile.nix").read_text().split())
        self.assertIn(" ".join(f'"{name}"' for name in rules.DEFAULTS["taskbar"]["pinned"]), nix)

    def test_a_profile_from_before_the_file_manager_setting(self):
        old = {k: v for k, v in rules.DEFAULTS.items() if k != "fileManager"}
        old["taskbar"] = {"pinned": ["org.kde.dolphin", "firefox"]}
        self.assertEqual(rules.validate(old), {})
        whole = rules.complete(old)
        # RustyFiles takes the place of the pinned Dolphin, otherwise it looks as if it is not there
        self.assertEqual((whole["fileManager"], whole["taskbar"]["pinned"]), ("rustyfiles", ["com.rustyfiles.linux", "firefox"]))
        self.assertEqual(old["taskbar"]["pinned"][0], "org.kde.dolphin")
        for chosen, pins in (("rustyfiles", ["org.kde.dolphin", "com.rustyfiles.linux"]), ("rustyfiles", ["firefox"]), ("dolphin", ["org.kde.dolphin"])):
            asked = rules.merge(old, {"fileManager": chosen, "taskbar": {"pinned": pins}})
            self.assertEqual(rules.complete(asked)["taskbar"]["pinned"], pins)

    def test_the_pinned_file_manager_is_the_chosen_one(self):
        ours, dolphin, files = "com.rustyfiles.linux", "org.kde.dolphin", "org.gnome.Nautilus"
        for desktop, chosen, pins, manager, wanted in (
            ("gnome", "dolphin", [ours, "firefox"], "dolphin", [dolphin, "firefox"]),
            ("gnome", "dolphin", [files, "firefox"], "dolphin", [dolphin, "firefox"]),
            ("gnome", "nautilus", [dolphin], "nautilus", [files]),
            ("gnome", "rustyfiles", [files], "rustyfiles", [ours]),
            ("gnome", "dolphin", [files, dolphin], "dolphin", [files, dolphin]),
            ("plasma", "nautilus", [files], "dolphin", [dolphin]),
            ("plasma", "thunar", ["thunar"], "dolphin", [dolphin]),
            ("gnome", "thunar", ["thunar"], "nautilus", [files]),
            ("xfce", "nautilus", [files], "thunar", ["thunar"]),
            ("xfce", "dolphin", ["thunar"], "dolphin", [dolphin]),
            ("xfce", "rustyfiles", ["thunar"], "rustyfiles", [ours]),
        ):
            done = rules.complete({"desktop": desktop, "fileManager": chosen, "taskbar": {"pinned": pins}})
            self.assertEqual((done["fileManager"], done["taskbar"]["pinned"]), (manager, wanted), (desktop, chosen, pins))

    def test_gnome_is_the_default_and_an_older_profile_stays_on_plasma(self):
        shipped = json.loads((REPO / "profile.json").read_text())
        self.assertEqual((shipped["desktop"], rules.complete(shipped)["theme"]["macStyle"]), ("gnome", "off"))
        self.assertEqual(rules.complete({"schema": 1})["desktop"], "plasma")
        self.assertIn('desktop = "plasma";', (REPO / "lib/profile.nix").read_text())

    def test_the_macos_style_theme_needs_gnome(self):
        for style in ("whitesur", "tahoe"):
            theme = {"theme": {"macStyle": style}}
            self.assertEqual(rules.validate(rules.merge(rules.DEFAULTS, {"desktop": "gnome", **theme})), {})
            for other in ({"desktop": "plasma"}, {"desktop": "xfce"}, {}):
                errors = rules.validate(rules.merge(rules.DEFAULTS, {**other, **theme}))
                self.assertEqual(list(errors), ["desktop"])
                self.assertIn("GNOME", errors["desktop"])
        self.assertEqual(rules.validate(rules.merge(rules.DEFAULTS, {"desktop": "plasma", "theme": {"macStyle": "off"}})), {})

    def test_the_page_offers_the_desktops_and_the_macos_style_theme(self):
        page = (REPO / "tools/studio/static/index.html").read_text()
        desktops = re.search(r'<select data-key="desktop"[^>]*>(.*?)</select>', page, re.S)[1]
        self.assertEqual(re.findall(r'value="([a-z]+)"', desktops), ["gnome", "plasma", "xfce"])
        styles = re.search(r'<label>MacOSStyle theme<select data-key="theme.macStyle"[^>]*>(.*?)</select>', page, re.S)[1]
        self.assertEqual(re.findall(r'value="([a-z]+)">([^<]+)<', styles), [("off", "Off"), ("whitesur", "MacOS WhiteSur"), ("tahoe", "MacOS Tahoe")])

    def test_plug_in_installers_need_a_safe_name_file_and_checksum(self):
        good = {"name": "Surge XT (64)", "file": "surge.exe", "sha256": "0a" * 32}
        self.assertIsNone(rules.plugins([good, {**good, "file": "verb.MSI"}]))
        for bad in [{"file": "../x.exe"}, {"file": "x.zip"}, {"file": "a b.exe"}, {"name": "a\"b"}, {"name": ""}, {"sha256": "x"}, {"sha256": None}, {"size": 1}]:
            self.assertIsNotNone(rules.plugins([{**good, **bad}]), bad)
        self.assertIsNotNone(rules.plugins([good, {**good, "file": "SURGE.exe"}]))
        self.assertIsNone(rules.plugins([{**good, "firstStart": True, "target": "both", "switches": '/s /v"/qn /norestart" /D=C:\\Synth'}]))
        for bad in ({"firstStart": 1}, {"target": "mac"}, {"switches": "/S; $(reboot)"}, {"switches": '/v"/qn'}, {"switches": "/S\n"}):
            self.assertIsNotNone(rules.plugins([{**good, **bad}]), bad)

    def test_a_section_that_is_no_section(self):
        self.assertIn("audio", rules.validate({"audio": 5}))
        self.assertIn("profile", rules.validate([]))

    def test_programs_need_a_safe_name_and_file(self):
        good = {"name": "My Synth", "file": "synth.exe"}
        self.assertIsNone(rules.apps([good]))
        for bad in [{"name": "x"}, {**good, "file": "../x.exe"}, {**good, "file": "x.sh"}, {**good, "name": "a\nExec=b"}, {**good, "icon": "x"}]:
            self.assertIsNotNone(rules.apps([bad]), bad)
        self.assertIsNotNone(rules.apps([good, {**good, "file": "SYNTH.exe"}]))


class Tool(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "profile.json").write_text(json.dumps(test_studio.PROFILE))
        self.server = studio.make_server(self.root, token="secret", port=0,
                                         check_command=["true"], export_command=lambda out, *o: ["echo", *o],
                                         job_commands=lambda *a: ["echo", *a])
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.tmp.cleanup()

    def ask(self, method, path, body=None, **query):
        if query:
            path += "?" + urllib.parse.urlencode(query)
        body = json.dumps(body).encode() if isinstance(body, (dict, list)) else body
        request = urllib.request.Request(f"http://127.0.0.1:{self.server.server_address[1]}{path}", data=body, method=method,
                                         headers={"X-Studio-Token": "secret"})
        try:
            with urllib.request.urlopen(request, timeout=10) as answer:
                data = answer.read()
                return answer.status, json.loads(data) if answer.headers["Content-Type"] == "application/json" else data
        except urllib.error.HTTPError as error:
            return error.code, json.loads(error.read())

    def saved(self):
        return json.loads((self.root / "profile.json").read_text())

    def test_every_setting_makes_the_round_trip(self):
        changes = {"kernel": "latest", "fileManager": "dolphin", "twinDesk": True, "smooth": True, "audio": {"rate": 96000, "quantum": 256, "server": "jack2", "jackDevice": "hw:PCH", "daws": ["reaper"], "plugins": []},
                   "tuning": {"power": "automatic", "idlePolling": True, "dawMode": False, "tickless": True, "extraDaws": ["bitwig-studio"]},
                   "boot": {"timeout": 5, "memtest": False, "splashTheme": "spinner"}, "storage": {"filesystems": ["ntfs"]}, "extras": {"flatpak": True},
                   "windows": {"enable": False, "vstBridge": False}, "iso": {"compression": "balanced", "manuals": False}, "packages": ["obs-studio"], "unfree": True,
                   "locale": {"timeZone": "Europe/Brussels", "language": "nl_NL", "keyboard": "us:intl"}, "taskbar": {"pinned": ["firefox"]}}
        self.assertEqual(self.ask("PUT", "/api/profile", changes), (200, {}))
        profile = self.ask("GET", "/api/state")[1]["profile"]
        for section, value in changes.items():
            self.assertEqual({**profile[section], **value} if isinstance(value, dict) else value, profile[section], section)

    def test_one_wrong_value_saves_nothing(self):
        before = self.saved()
        status, answer = self.ask("PUT", "/api/profile", {"audio": {"rate": 96000, "quantum": "lots"}})
        self.assertEqual((status, list(answer["errors"])), (400, ["audio.quantum"]))
        self.assertEqual(self.saved(), before)

    def test_a_time_zone_that_does_not_exist(self):
        if studio.ZONES:
            self.assertEqual(self.ask("PUT", "/api/profile", {"locale": {"timeZone": "Europe/Atlantis"}})[0], 400)

    def test_a_program_is_added_shown_and_removed(self):
        self.assertEqual(self.ask("POST", "/api/payload", EXE, name="My Synth", file="synth.exe")[0], 200)
        app = self.ask("GET", "/api/state")[1]["apps"][0]
        self.assertEqual((app["name"], app["bytes"], len(app["sha256"])), ("My Synth", len(EXE), 64))
        self.assertEqual(self.saved()["apps"], [{"name": "My Synth", "file": "synth.exe"}])
        self.assertEqual(self.ask("DELETE", "/api/payload", file="synth.exe")[0], 200)
        self.assertEqual((self.saved()["apps"], (self.root / "payload/synth.exe").exists()), ([], False))

    def test_a_refused_program_leaves_nothing_behind(self):
        for body, name, file in [(b"#!/bin/sh", "x", "x.exe"), (EXE, "x", "../x.exe"), (EXE, "x\ny", "x.exe"), (EXE, "x", "x.sh")]:
            self.assertEqual(self.ask("POST", "/api/payload", body, name=name, file=file)[0], 400)
        self.assertNotIn("apps", self.saved())
        self.assertEqual([p.name for p in (self.root / ".studio").iterdir()], [])
        self.assertFalse((self.root.parent / "x.exe").exists())

    def test_removing_a_file_outside_the_list_is_refused(self):
        self.assertEqual(self.ask("DELETE", "/api/payload", file="../profile.json")[0], 400)
        self.assertTrue((self.root / "profile.json").exists())

    def conflicts(self):
        return [one["title"] for one in self.ask("GET", "/api/state")[1]["compat"]]

    def test_a_repair_uses_the_builders_own_changes_and_can_be_undone(self):
        self.ask("PUT", "/api/profile", {"windows": {"wine": "cubase"}, "defaultApps": {"audio": "org.audacityteam.Audacity"}})
        found = self.ask("GET", "/api/state")[1]["compat"]
        self.assertEqual([(one["id"], one["level"]) for one in found][:2], [("opens-audio", "stop"), ("wine", "advice")])
        for wrong in (None, [], [{"id": "opens-audio"}], [{"id": "opens-audio", "fix": 2}], [{"id": "opens-audio", "fix": -1}], [{"id": "opens-audio", "fix": True}],
                      [{"id": "no such", "fix": 0}], ["x"]):
            self.assertEqual(self.ask("POST", "/api/compat/fix", {"fixes": wrong})[0], 400, wrong)
        self.assertEqual(self.ask("POST", "/api/compat/fix", {"fixes": [{"id": "opens-audio", "fix": 1}, {"id": "wine", "fix": 0}]}), (200, {}))
        self.assertEqual((self.saved()["packages"], self.saved()["windows"]["wine"]), (["audacity"], "stable"))
        self.assertNotIn("opens-audio", [one["id"] for one in self.ask("GET", "/api/state")[1]["compat"]])
        before = history.entries(self.root)[0]
        self.assertEqual(before["kind"], "before repair")
        self.ask("POST", "/api/restore", {"id": before["id"]})
        self.assertEqual(self.saved()["windows"]["wine"], "cubase")

    def test_what_cannot_work_is_switched_off_with_a_reason_and_undo(self):
        self.ask("PUT", "/api/profile", {"desktop": "plasma", "theme": {"glassEffect": "strong"}})
        self.assertEqual(self.ask("GET", "/api/state")[1]["switched"], [])
        change = {"desktop": "gnome", "packages": ["htop"]}
        soon = self.ask("POST", "/api/compat/look", change)[1]
        self.assertEqual([one["code"] for one in soon["switched"]], ["DSK-06"])
        self.assertEqual((self.saved()["desktop"], soon["found"]), ("plasma", []), "looking ahead writes nothing")
        self.ask("PUT", "/api/profile", change)
        state = self.ask("GET", "/api/state")[1]
        self.assertEqual([(one["code"], one["done"]) for one in state["switched"]], [("DSK-06", "Turn the glass effect off")])
        self.assertTrue(state["switched"][0]["text"])
        self.assertEqual((self.saved()["desktop"], self.saved()["theme"]["glassEffect"], self.saved()["packages"]), ("gnome", "off", ["htop"]))
        self.assertEqual(self.ask("POST", "/api/compat/undo", {"id": "glass"}), (200, {}))
        state = self.ask("GET", "/api/state")[1]
        self.assertEqual((self.saved()["theme"]["glassEffect"], state["switched"], [one["code"] for one in state["compat"]]), ("strong", [], ["DSK-06"]))
        self.assertEqual(self.ask("POST", "/api/compat/undo", {"id": "glass"})[0], 400)
        self.ask("PUT", "/api/profile", {"tray": {"latencyChecker": False}})
        self.assertEqual(self.saved()["theme"]["glassEffect"], "strong", "what was put back stays")
        self.ask("POST", "/api/compat/fix", {"fixes": [{"id": "glass", "fix": 1}]})
        self.assertEqual((self.saved()["desktop"], self.saved()["theme"]["glassEffect"]), ("plasma", "strong"))
        self.ask("PUT", "/api/profile", {"desktop": "gnome"})
        self.assertEqual(self.saved()["theme"]["glassEffect"], "off", "a clash that was solved gets the help again when it comes back")
        self.assertEqual(self.ask("POST", "/api/compat/seen", {"id": "glass"}), (200, {}))
        self.assertEqual(self.ask("GET", "/api/state")[1]["switched"], [])

    def test_undo_does_not_take_back_what_was_changed_since(self):
        self.ask("PUT", "/api/profile", {"desktop": "plasma", "theme": {"glassEffect": "strong"}})
        self.ask("PUT", "/api/profile", {"desktop": "gnome"})
        self.ask("PUT", "/api/profile", {"desktop": "plasma", "theme": {"glassEffect": "subtle"}})
        self.ask("POST", "/api/compat/undo", {"id": "glass"})
        self.assertEqual(self.saved()["theme"]["glassEffect"], "subtle")

    def test_a_driver_for_ubuntu_is_left_out_and_nvidia_and_mesa_stay_on(self):
        self.ask("PUT", "/api/profile", {"unfree": True, "hardware": {"graphics": "nvidia", "mesa": ["opencl"]}})
        self.assertEqual(self.ask("POST", "/api/files", b"!<arch>", file="nvidia-driver-620_amd64.deb")[0], 200)
        self.assertEqual((self.saved()["hardware"]["graphics"], self.saved()["hardware"]["mesa"], self.saved()["iso"]["files"]), ("nvidia", ["opencl"], []))
        self.assertEqual([one["code"] for one in self.ask("GET", "/api/state")[1]["switched"]], ["FIL-01"])
        self.ask("POST", "/api/compat/undo", {"id": "other-linux-nvidia-driver-620_amd64.deb"})
        self.assertEqual(self.saved()["iso"]["files"], ["nvidia-driver-620_amd64.deb"])
        self.assertTrue(self.ask("GET", "/api/state")[1]["files"][0]["bytes"], "the file itself was not deleted")

    def test_a_saved_profile_and_a_restore_get_the_same_check(self):
        (self.root / "profiles").mkdir(exist_ok=True)
        (self.root / "profiles/Old.json").write_text(json.dumps(rules.merge(rules.START, {"desktop": "xfce", "theme": {"macStyle": "tahoe"}})))
        self.assertEqual(self.ask("POST", "/api/profiles/open", {"name": "Old"})[0], 200)
        self.assertEqual((self.saved()["desktop"], self.saved()["theme"]["macStyle"]), ("xfce", "off"))
        self.assertEqual([one["code"] for one in self.ask("GET", "/api/state")[1]["switched"]], ["DSK-01"])
        entry = history.add(self.root, "export", {})
        (self.root / ".studio/history" / entry / "profile.json").write_text(json.dumps(rules.merge(rules.START, {"install": {"secureBoot": True}})))
        self.assertEqual(self.ask("POST", "/api/restore", {"id": entry})[0], 200)
        self.assertIs(self.saved()["install"]["secureBoot"], False)

    def test_the_same_check_runs_just_before_a_build(self):
        # As when someone changes the file by hand.
        (self.root / "profile.json").write_text(json.dumps(rules.merge(rules.START, {"theme": {"glassEffect": "strong"}})))
        with unittest.mock.patch.object(self.server.job, "start", return_value=True) as start:
            status, answer = self.ask("POST", "/api/check", {})
            self.assertEqual((status, answer["switched"], start.called), (409, True, False), "the person sees it first")
            self.assertEqual(self.saved()["theme"]["glassEffect"], "off")
            self.assertEqual((self.ask("POST", "/api/check", {})[0], start.called), (202, True))

    def test_a_question_stays_one_until_it_is_answered(self):
        self.ask("PUT", "/api/profile", {"desktop": "xfce"})
        self.ask("PUT", "/api/profile", {"theme": {"macStyle": "tahoe"}})
        self.ask("PUT", "/api/profile", {"tuning": {"smt": False}})
        self.assertEqual((self.saved()["theme"]["macStyle"], self.saved()["desktop"]), ("tahoe", "xfce"), "another setting does not answer it")
        with unittest.mock.patch.object(self.server.job, "start", return_value=True) as start:
            self.assertEqual((self.ask("POST", "/api/check", {})[0], start.called), (409, False))
            self.ask("PUT", "/api/profile", {"desktop": "gnome"})
            self.assertEqual((self.ask("POST", "/api/check", {})[0], start.called), (202, True))

    def test_a_package_that_nixos_cannot_make_goes_out_after_the_check(self):
        self.ask("PUT", "/api/profile", {"packages": ["nope", "htop"]})
        job = self.server.job
        found = list(compat.from_answers(rules.complete(self.saved()), {"packages": {"nope": {"state": "missing"}, "htop": {"state": "unfree"}}, "drivers": {}}, {}))
        job.start("check", [sys.executable, "-c", f"import sys; print('::' + {json.dumps(json.dumps({'compat': found}))}); sys.exit({pipeline.CONFLICT})"])
        for _ in range(100):
            if not job.running():
                break
            time.sleep(0.05)
        self.assertEqual(self.saved()["packages"], ["htop"])
        self.assertEqual([one["id"] for one in job.outcome["compat"]], ["package-htop"], "allowing proprietary programs is for the person to decide")
        self.assertEqual([one["code"] for one in self.ask("GET", "/api/state")[1]["switched"]], ["PKG-02"])
        self.ask("POST", "/api/compat/undo", {"id": "package-nope"})
        self.assertEqual(self.saved()["packages"], ["nope", "htop"])

    def test_a_repair_of_what_a_check_found(self):
        job = self.server.job
        self.ask("PUT", "/api/profile", {"packages": ["nope", "htop"]})
        fix = {"label": "Remove nope", "changes": [["remove", "packages", "nope"]]}
        job._progress(json.dumps({"compat": [{"id": "package-nope", "level": "stop", "fixes": [fix]}, {"id": "other", "level": "advice", "fixes": []}]}))
        self.assertEqual(self.ask("POST", "/api/compat/fix", {"fixes": [{"id": "package-nope", "fix": 0}]})[0], 200)
        self.assertEqual(self.saved()["packages"], ["htop"])
        self.assertEqual([one["id"] for one in job.outcome["compat"]], ["other"])

    def plugin(self, body, name="Synth", file="setup.exe"):
        return self.ask("POST", "/api/plugins", body, name=name, file=file)

    def test_many_installers_with_the_same_name(self):
        self.assertEqual(self.plugin(EXE + b"1"), (200, {"file": "setup.exe", "already": False}))
        self.assertEqual(self.plugin(EXE + b"2")[1]["file"], "setup-2.exe")
        self.assertEqual(self.plugin(EXE + b"1", "Again", "other.exe"), (200, {"file": None, "already": True}))
        self.assertEqual(self.plugin(studio.MSI + b"x", "Verb", "verb.msi")[0], 200)
        shown = self.ask("GET", "/api/state")[1]["plugins"]
        self.assertEqual([(p["file"], p["present"]) for p in shown], [("setup.exe", True), ("setup-2.exe", True), ("verb.msi", True)])
        self.assertEqual(self.saved()["plugins"][0], {"name": "Synth", "file": "setup.exe", "sha256": hashlib.sha256(EXE + b"1").hexdigest()})
        self.assertEqual(self.ask("POST", "/api/plugins/remove", {"files": ["setup.exe", "verb.msi"]})[0], 200)
        self.assertEqual([p.name for p in (self.root / "payload/plugins").iterdir()], ["setup-2.exe"])
        self.assertEqual([p["file"] for p in self.saved()["plugins"]], ["setup-2.exe"])

    def test_installing_by_itself_is_set_for_many_at_once(self):
        self.plugin(EXE + b"Nullsoft")
        self.plugin(EXE + b"Inno Setup Setup Data", "Pad", "pad.exe")
        change = lambda files, **values: self.ask("POST", "/api/plugins/change", {"files": files, "set": values})
        self.assertEqual(change(["setup.exe", "pad.exe"], firstStart=True)[0], 200)
        state = self.ask("GET", "/api/state")[1]
        self.assertEqual([(p["kind"], p["firstStart"], bool(p["silent"])) for p in state["plugins"]], [("unknown kind", True, False), ("Inno Setup", True, True)])
        self.assertIn("Synth cannot install by itself", " ".join(state["warnings"]))
        self.assertEqual(change(["setup.exe"], switches="/S", target="windows")[0], 200)
        self.assertEqual(self.ask("GET", "/api/state")[1]["warnings"], [])
        self.assertEqual({k: v for k, v in self.saved()["plugins"][0].items() if k != "sha256"},
                         {"name": "Synth", "file": "setup.exe", "firstStart": True, "switches": "/S", "target": "windows"})
        before = self.saved()
        for files, values in [(["pad.exe"], {"switches": "$(x)"}), (["pad.exe"], {"file": "x.exe"}), (["pad.exe"], {}), (["no.exe"], {"firstStart": True}), ([], {"firstStart": True})]:
            self.assertEqual(change(files, **values)[0], 400, values)
        self.assertEqual(self.saved(), before)
        change(["setup.exe", "pad.exe"], firstStart=False, switches="", target="linux")
        self.assertEqual(set(self.saved()["plugins"][0]), {"name", "file", "sha256"})

    def folder(self, files, name="My VST"):
        body = json.dumps([[path, len(content)] for path, content in files.items()]).encode() + b"\n" + b"".join(files.values())
        return self.ask("POST", "/api/folders", body, name=name)

    FILES = {"Maker/Synth.dll": dll("VSTPluginMain"), "Maker/bänk 1.fxb": b"bank", "Eq.vst3/Contents/x86_64-linux/Eq.so": SO, "Old.vst": MAC, "setup.exe": EXE + b"Inno Setup Setup Data"}

    def test_a_vst_folder_goes_in_as_a_whole(self):
        code, told = self.folder(self.FILES)
        self.assertEqual((code, told["folder"], told["plugins"], told["skippedCount"], told["installers"]), (200, "My-VST", 2, 1, ["setup.exe"]))
        self.assertEqual([(s["path"], s["why"]) for s in told["skipped"]], [("Old.vst", "mac")])
        place = self.root / "payload/plugins/My-VST"
        self.assertEqual({p.relative_to(place).as_posix() for p in place.rglob("*") if p.is_file()}, {"Maker/Synth.dll", "Maker/bänk 1.fxb", "Eq.vst3/Contents/x86_64-linux/Eq.so"})
        entry = self.saved()["pluginFolders"][0]
        self.assertEqual({k: v for k, v in entry.items() if k != "sha256"}, {"name": "My VST", "file": "My-VST", "linux": 1, "windows": 1})
        shown = self.ask("GET", "/api/state")[1]["pluginFolders"][0]
        self.assertEqual((shown["present"], shown["target"], [p["name"] for p in shown["plugins"]]), (True, "linux", ["Eq", "Synth"]))
        self.assertTrue(self.folder(self.FILES, "Other")[1]["already"])
        self.assertEqual(self.folder({"a.clap": SO})[1]["folder"], "My-VST-2")
        self.assertEqual(self.ask("POST", "/api/folders/change", {"files": ["My-VST"], "target": "both"})[0], 200)
        self.assertEqual(self.saved()["pluginFolders"][0]["target"], "both")
        for path, asked in (("change", {"files": ["My-VST"], "target": "mac"}), ("change", {"files": ["../.."], "target": "both"}), ("remove", {"files": ["../.."]}), ("remove", {})):
            self.assertEqual(self.ask("POST", f"/api/folders/{path}", asked)[0], 400, asked)
        self.assertEqual(self.ask("POST", "/api/folders/remove", {"files": ["My-VST"]})[0], 200)
        self.assertEqual([p.name for p in (self.root / "payload/plugins").iterdir()], ["My-VST-2"])

    def test_a_vst_folder_that_is_refused_leaves_nothing_behind(self):
        before = self.saved()
        for path in ("../x.clap", "/x.clap", "a//x.clap", "a/../../x.clap", "a\\x.clap", "x\n.clap", ""):
            self.assertEqual(self.folder({path: SO})[0], 400, path)
        self.assertEqual(self.folder({"a": SO, "a/x.clap": SO})[0], 400)
        for body in (b"", b"{}\n", b"[]\n", b"[[1, 2]]\n", b'[["x.clap", 900]]\n' + SO, b'[["x.clap", -1]]\n', b'[["x.clap", 0], ["x.clap", 0]]\n', b'[["\\ud800.clap", 0]]\n'):
            self.assertEqual(self.ask("POST", "/api/folders", body, name="x")[0], 400, body[:40])
        code, told = self.folder({"a.vst": MAC, "read me.txt": b""})
        self.assertEqual((code, told["folder"], told["skipped"][0]["why"]), (200, None, "mac"))
        self.assertEqual(self.ask("PUT", "/api/profile", {"pluginFolders": []})[0], 400)
        self.assertEqual(self.saved(), before)
        self.assertEqual(list((self.root / "payload/plugins").glob("*")), [])

    def test_the_names_of_vst_folders(self):
        for name, file in (("Ünïcode & more!", "n-code-more"), ("...", "Plug-ins"), ("x.exe", "x"), ("A" * 200, "A" * 70)):
            self.assertEqual(self.folder({"a.clap": SO + name.encode()}, name)[1]["folder"], file)

    def test_rules_for_vst_folders(self):
        good = {"name": "Mine", "file": "Mine", "sha256": "0" * 64, "linux": 1, "windows": 0}
        self.assertIsNone(rules.plugin_folders([good, {**good, "file": "other", "target": "both"}]))
        for bad in ({"file": "../x"}, {"file": "x.exe"}, {"file": ".x"}, {"sha256": "x"}, {"linux": 0}, {"linux": True}, {"windows": -1}, {"target": "mac"}, {"name": ""}, {"more": 1}):
            self.assertIsNotNone(rules.plugin_folders([{**good, **bad}]), bad)
        self.assertIsNotNone(rules.plugin_folders([good, {**good, "file": "MINE"}]))

    @unittest.skipUnless(shutil.which("nix"), "Nix is not here")
    def test_the_checksum_of_a_folder_is_the_one_of_nix(self):
        self.folder(self.FILES)
        folder = self.root / "payload/plugins/My-VST"
        os.symlink("Maker", folder / "link")
        (folder / "Maker/Synth.dll").chmod(0o755)
        said = subprocess.run(["nix", "--extra-experimental-features", "nix-command", "hash", "path", "--type", "sha256", "--base16", str(folder)], capture_output=True, text=True)
        self.assertEqual(folders.sha256(folder), said.stdout.strip(), said.stderr)

    def test_windows_parts(self):
        self.assertEqual(self.ask("PUT", "/api/profile", {"windows": {"parts": ["vcrun2022", "dxvk"]}})[0], 200)
        for bad in (["steam"], ["dxvk", "dxvk"], "dxvk"):
            self.assertEqual(self.ask("PUT", "/api/profile", {"windows": {"parts": bad}})[0], 400)
        self.assertEqual(self.saved()["windows"]["parts"], ["vcrun2022", "dxvk"])

    def test_refused_installers_leave_nothing_behind(self):
        before = self.saved()
        for body, file in [(b"#!/bin/sh", "x.exe"), (EXE, "x.msi"), (studio.MSI, "x.exe"), (EXE, "../x.exe"), (EXE, "x.zip")]:
            self.assertEqual(self.plugin(body, file=file)[0], 400, file)
        for files in [["../../profile.json"], [], "x", None]:
            self.assertEqual(self.ask("POST", "/api/plugins/remove", {"files": files})[0], 400)
        self.assertEqual(self.ask("PUT", "/api/profile", {"plugins": []})[0], 400)
        self.assertEqual(self.saved(), before)
        self.assertFalse((self.root / "payload/plugins").exists())
        self.assertEqual(list((self.root / ".studio").iterdir()), [])

    def test_files_for_the_stick(self):
        self.assertEqual(self.ask("POST", "/api/files", b"%PDF-1.7", file="manual.pdf")[0], 200)
        self.assertEqual(self.ask("POST", "/api/files", b"%PDF-1.7 new", file="manual.pdf")[0], 200)
        self.assertEqual(self.ask("GET", "/api/state")[1]["files"], [{"file": "manual.pdf", "bytes": 12}])
        for bad in ("../profile.json", "a b.txt", "autorun.inf", "", ".hidden"):
            self.assertEqual(self.ask("POST", "/api/files", b"x", file=bad)[0], 400, bad)
        self.assertEqual(self.ask("DELETE", "/api/files", file="../../profile.json")[0], 400)
        self.assertEqual(self.ask("DELETE", "/api/files", file="manual.pdf")[0], 200)
        self.assertEqual(self.ask("GET", "/api/state")[1]["files"], [])

    def test_an_upload_that_does_not_fit_on_the_disk(self):
        with unittest.mock.patch.object(studio.pipeline, "free", return_value=1000):
            status, answer = self.plugin(EXE)
        self.assertEqual((status, list(answer["errors"])), (400, ["file"]))

    def test_installers_stay_out_of_git_and_of_the_settings_zip(self):
        self.plugin(EXE)
        subprocess.run(["git", "init", "-q", self.root], check=True)
        (self.root / ".gitignore").write_text((REPO / ".gitignore").read_text())
        self.server.project.track()
        listed = subprocess.run(["git", "-C", self.root, "ls-files"], capture_output=True, text=True).stdout
        self.assertIn("profile.json", listed)
        self.assertNotIn("setup.exe", listed)
        packed = self.ask("GET", "/api/settings.zip")[1]
        with zipfile.ZipFile(io.BytesIO(packed)) as archive:
            self.assertEqual((archive.namelist(), "plugins" in json.loads(archive.read("profile.json"))), (["profile.json"], False))
        self.assertEqual(self.ask("POST", "/api/import", packed)[0], 200)
        self.assertEqual(self.saved()["plugins"][0]["file"], "setup.exe")
        (self.root / "payload/plugins/setup.exe").unlink()
        self.assertIn("The file setup.exe is missing", self.conflicts())

    def test_imported_icons_go_into_the_settings_zip(self):
        packed = io.BytesIO()
        with zipfile.ZipFile(packed, "w") as archive:
            archive.writestr("folder.svg", '<svg xmlns="http://www.w3.org/2000/svg"/>')
        self.assertEqual(self.ask("POST", "/api/icons", packed.getvalue(), name="Neon")[1], {"pictures": 1, "skipped": 0, "themes": ["Neon"], "theme": "Neon"})
        file = self.root / "payload/icons/icons.zip"
        self.assertEqual(self.saved()["icons"], {"set": "import", "theme": "Neon", "sha256": hashlib.sha256(file.read_bytes()).hexdigest()})
        self.assertEqual(self.ask("GET", "/api/state")[1]["icons"], {"imported": ["Neon"]})
        self.assertIn("folder", self.ask("GET", "/api/icons/samples", set="import", theme="Neon")[1])
        self.assertEqual(self.ask("GET", "/api/icons/samples", set="../../x", theme="Neon")[1], {})
        self.assertEqual(self.ask("POST", "/api/icons", b"x", name="Neon")[0], 400)
        settings, icons_now = self.ask("GET", "/api/settings.zip")[1], self.saved()["icons"]
        file.unlink()
        self.assertIn("The imported icons are missing", self.conflicts())
        self.assertEqual(self.ask("POST", "/api/import", settings)[0], 200)
        self.assertEqual((self.saved()["icons"], file.is_file()), (icons_now, True))

    def test_settings_zip_round_trip(self):
        self.ask("POST", "/api/payload", EXE, name="My Synth", file="synth.exe")
        self.ask("POST", "/api/asset/logo", test_studio.PNG)
        packed = self.ask("GET", "/api/settings.zip")[1]
        self.ask("DELETE", "/api/payload", file="synth.exe")
        self.ask("PUT", "/api/profile", {"audio": {"quantum": 1024}})
        self.assertEqual(self.ask("POST", "/api/import", packed), (200, {}))
        self.assertEqual((self.saved()["audio"]["quantum"], self.saved()["apps"][0]["file"]), (256, "synth.exe"))
        self.assertEqual((self.root / "payload/synth.exe").read_bytes(), EXE)
        self.assertEqual(history.entries(self.root)[0]["kind"], "before import")

    def test_own_nixos_settings_are_saved_and_need_a_text_before_they_are_on(self):
        on = {"customModule": "custom.nix"}
        self.assertIn("customModule", self.ask("PUT", "/api/profile", on)[1]["errors"])
        self.assertEqual(self.ask("PUT", "/api/custom", b"{ }\r\n")[0], 200)
        self.assertEqual((self.root / "payload/custom.nix").read_bytes(), b"{ }\n")
        self.assertEqual(self.ask("PUT", "/api/profile", on)[0], 200)
        self.assertEqual(self.ask("GET", "/api/state")[1]["custom"]["text"], "{ }\n")
        for wrong in (b"\0", b"\xff\xfe", b"#" * 200_001):
            self.assertEqual(self.ask("PUT", "/api/custom", wrong)[0], 400)
        (self.root / "payload/custom.nix").unlink()
        self.assertIn("Your own NixOS settings are on, but there are none", self.conflicts())
        self.ask("PUT", "/api/custom", b"{ }")
        self.assertEqual(self.ask("PUT", "/api/custom", b" \n")[0], 200)
        self.assertEqual((self.saved()["customModule"], (self.root / "payload/custom.nix").exists()), ("", False))

    def test_own_nixos_settings_of_someone_else_stay_off_until_they_are_allowed(self):
        on = {"customModule": "custom.nix"}
        self.ask("PUT", "/api/custom", b"{ theirs = 1; }")
        self.ask("PUT", "/api/profile", on)
        self.ask("POST", "/api/profiles/save", {"name": "With"})
        packed = self.ask("GET", "/api/settings.zip")[1]
        self.ask("PUT", "/api/custom", b"{ mine = 1; }")
        self.assertEqual(self.ask("POST", "/api/import", packed)[0], 200)

        def shown():
            return self.ask("GET", "/api/state")[1]["custom"]
        self.assertEqual((self.saved()["customModule"], shown()["text"], shown()["fromOthers"]), ("", "{ theirs = 1; }\n", True))
        # Not by turning it on, not by opening a profile that had it on, and not by a small change.
        self.assertIn("someone else", self.ask("PUT", "/api/profile", on)[1]["errors"]["customModule"])
        self.assertEqual(self.ask("POST", "/api/profiles/open", {"name": "With"})[0], 200)
        self.assertEqual(self.saved()["customModule"], "")
        read = shown()["sha256"]
        self.ask("PUT", "/api/custom", b"{ theirs = 2; }")
        self.assertTrue(shown()["fromOthers"])
        # Only the text that was on the page can be allowed.
        self.assertEqual(self.ask("POST", "/api/custom/allow", {"sha256": read})[0], 400)
        self.assertEqual(self.ask("POST", "/api/custom/allow", {"sha256": shown()["sha256"]})[0], 200)
        self.assertEqual(self.ask("PUT", "/api/profile", on)[0], 200)
        # What was replaced is in the history, with its text.
        before = next(e for e in history.entries(self.root) if e["kind"] == "before import")
        self.assertEqual(self.ask("POST", "/api/restore", {"id": before["id"]})[0], 200)
        self.assertEqual((shown()["text"], self.saved()["customModule"], shown()["fromOthers"]), ("{ mine = 1; }\n", "custom.nix", False))

    def test_a_zip_that_wants_own_settings_must_hold_them(self):
        self.ask("PUT", "/api/custom", b"{ }")
        for files in ({}, {"payload/custom.nix": b"\0"}, {"payload/custom.nix": b"#" * 200_001}, {"payload/other.nix": b"{ }"}):
            data = io.BytesIO()
            with zipfile.ZipFile(data, "w") as archive:
                archive.writestr("profile.json", json.dumps({**test_studio.PROFILE, "customModule": "custom.nix"}))
                for name, content in files.items():
                    archive.writestr(name, content)
            self.assertEqual(self.ask("POST", "/api/import", data.getvalue())[0], 400)
        self.assertEqual(custom.state(self.root)["text"], "{ }\n")
        self.assertFalse(custom.from_others(self.root))

    def test_profiles_are_saved_opened_renamed_and_deleted(self):
        def do(what, code=200, **body):
            answer = self.ask("POST", f"/api/profiles/{what}", body)
            self.assertEqual(answer[0], code, answer)
        do("save", name="Studio")
        self.ask("PUT", "/api/profile", {"kernel": "zen", "audio": {"quantum": 512}})
        do("save", name="Laptop 2")
        found = {p["name"]: p["same"] for p in self.ask("GET", "/api/state")[1]["profiles"]}
        self.assertEqual(found, {"Laptop 2": True, "Studio": False})
        # Programs and pictures belong to all profiles.
        self.ask("POST", "/api/payload", EXE, name="My Synth", file="synth.exe")
        self.ask("POST", "/api/asset/logo", test_studio.PNG)
        do("open", name="Studio")
        now = self.saved()
        self.assertEqual((now["kernel"], now["audio"]["quantum"], now["apps"][0]["file"], now["branding"]["logo"]), ("default", 256, "synth.exe", "logo.png"))
        self.assertEqual(history.entries(self.root)[0]["kind"], "before profile")
        self.assertNotIn("apps", json.loads((self.root / "profiles/Studio.json").read_text()))
        do("save", 400, name="studio")
        do("save", name="Studio", replace=True)
        do("rename", 400, name="Studio", to="laptop 2")
        do("rename", name="Studio", to="studio")
        do("delete", name="Laptop 2")
        self.assertEqual([p.name for p in (self.root / "profiles").iterdir()], ["studio.json"])
        for name in ("../profile", "a/b", "", ".x", "x.", "x" * 49, None, 3, "gone"):
            do("open", 400, name=name)
            do("delete", 400, name=name)
            do("rename", 400, name="studio", to=name) if name != "gone" else None
            do("save", 400, name=name) if name != "gone" else None
        (self.root / "profiles/studio.json").write_text('{"audio": {"quantum": 1}}')
        before = self.saved()
        do("open", 400, name="studio")
        self.assertEqual(self.saved(), before)
        self.assertFalse(self.ask("GET", "/api/state")[1]["profiles"][0]["good"])

    def test_reset_to_the_default_settings(self):
        self.ask("POST", "/api/payload", EXE, name="My Synth", file="synth.exe")
        self.ask("POST", "/api/files", b"songs", file="list.txt")
        self.ask("POST", "/api/files", b"gone", file="gone.txt")
        (self.root / "payload/files/gone.txt").unlink()
        self.ask("POST", "/api/asset/logo", test_studio.PNG)
        self.ask("PUT", "/api/custom", b"{ }")
        self.assertEqual(self.ask("PUT", "/api/profile", {"kernel": "zen", "packages": ["htop"], "customModule": "custom.nix"})[0], 200)
        before = self.saved()
        self.assertEqual(self.ask("POST", "/api/reset", b""), (200, {}))
        now = self.saved()
        self.assertEqual((now["kernel"], now["packages"], now["customModule"], now["desktop"]), ("default", [], "", "gnome"))
        self.assertEqual((now["apps"][0]["file"], now["iso"]["files"], now["branding"]["logo"]), ("synth.exe", ["list.txt"], "logo.png"))
        self.assertEqual((self.root / "payload/custom.nix").read_text(), "{ }\n")
        self.assertEqual(rules.validate(now), {})
        entry = history.entries(self.root)[0]
        self.assertEqual(entry["kind"], "before reset")
        self.assertEqual(self.ask("POST", "/api/restore", {"id": entry["id"]})[0], 200)
        self.assertEqual(self.saved(), before)

    def test_reset_waits_for_a_running_job(self):
        before = self.saved()
        with unittest.mock.patch.object(self.server.job, "running", return_value=True):
            self.assertEqual(self.ask("POST", "/api/reset", b"")[0], 409)
        self.assertEqual(self.saved(), before)

    def test_harmful_or_broken_zips_change_nothing(self):
        def packed(**files):
            data = io.BytesIO()
            with zipfile.ZipFile(data, "w") as archive:
                for name, content in files.items():
                    archive.writestr(name.replace("__", "/").replace("_dot_", "."), content)
            return data.getvalue()
        good = json.dumps(test_studio.PROFILE)
        before = self.saved()
        link = io.BytesIO()
        with zipfile.ZipFile(link, "w") as archive:
            archive.writestr("profile.json", good)
            info = zipfile.ZipInfo("payload/a.exe")
            info.external_attr = 0o120777 << 16
            archive.writestr(info, "/etc/passwd")
        for data in [b"not a zip", packed(profile_dot_json="{"), packed(profile_dot_json=good, **{"../evil.exe": EXE}),
                     packed(profile_dot_json=good, **{"modules/x.nix": "x"}), packed(**{"payload/a.exe": EXE}), link.getvalue(),
                     packed(profile_dot_json=json.dumps({**test_studio.PROFILE, "apps": [{"name": "a", "file": "a.exe"}]})),
                     packed(profile_dot_json=json.dumps({"audio": {"quantum": 1}}))]:
            self.assertEqual(self.ask("POST", "/api/import", data)[0], 400)
        self.assertEqual(self.saved(), before)
        self.assertFalse((self.root / "payload").exists())

    def test_options_of_the_jobs_are_checked(self):
        for path, body in [("/api/export", {"out": "/x", "test": "maybe"}), ("/api/update", {"test": 1}), ("/api/clean", {"keep": -1}), ("/api/clean", {"keep": "3; x"})]:
            self.assertEqual(self.ask("POST", path, body)[0], 400, path)
        for wrong in ({"out": "/x", "kind": "vmware"}, {"out": "x", "kind": "hyperv"}, {"out": "/x"}):
            self.assertEqual(self.ask("POST", "/api/image", wrong)[0], 400)
        self.assertEqual(self.ask("POST", "/api/export", {"out": "/x", "test": "quick", "override": True, "replace": "yes"})[0], 202)
        time.sleep(0.3)
        self.assertEqual(self.ask("GET", "/api/job")[1]["log"], "--test quick --override")

    def test_screenshots_stay_inside_their_folder(self):
        for name in ["../../profile.json", "a/../../x.png", "a/b.json"]:
            self.assertEqual(self.ask("GET", "/api/shots/" + name)[0], 404)

    def test_warnings_name_missing_and_unused_programs(self):
        self.ask("POST", "/api/payload", EXE, name="A", file="a.exe")
        (self.root / "payload/a.exe").unlink()
        (self.root / "payload/b.exe").write_bytes(EXE)
        text = " ".join(self.ask("GET", "/api/state")[1]["warnings"])
        self.assertIn("The file a.exe is missing", self.conflicts())
        self.assertIn("b.exe is in payload/ but not in the list", text)

    def test_progress_lines_become_steps(self):
        job = self.server.job
        for line in ['{"step": "build", "state": "running"}', '{"step": "build", "state": "done"}', '{"result": {"x": 1}}', "broken"]:
            job._progress(line)
        self.assertEqual((job.steps, job.outcome), ([{"step": "build", "state": "done"}], {"result": {"x": 1}}))


class Restore(unittest.TestCase):
    def test_brings_back_both_files_and_keeps_what_was_there(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "profile.json").write_text('{"schema": 1, "name": "one"}')
            (root / "flake.lock").write_text("lock one")
            first = history.add(root, "export", {})
            (root / "profile.json").write_text('{"schema": 1, "name": "two"}')
            (root / "flake.lock").write_text("lock two")
            history.restore(root, first)
            self.assertEqual((json.loads((root / "profile.json").read_text())["name"], (root / "flake.lock").read_text()), ("one", "lock one"))
            saved = [e for e in history.entries(root) if e["kind"] == "before restore"][0]
            self.assertEqual((root / ".studio/history" / saved["id"] / "flake.lock").read_text(), "lock two")
            for wrong in ["..", "../..", "", "20260101-000000"]:
                with self.assertRaises(rules.Refused):
                    history.restore(root, wrong)


class Search(unittest.TestCase):
    LIST = {"packages": {
        "ardour": {"version": "9.10", "meta": {"description": "Multi-track recorder"}},
        "ardour_8": {"version": "8", "meta": {"description": "Multi-track recorder"}},
        "reaper": {"version": "7", "meta": {"description": "Workstation", "unfree": True, "available": False}},
        "rPackages.reapeR": {"version": "1", "meta": {}},
        "gone": {"version": "1", "meta": {"broken": True}},
    }}

    def index(self, root, fetch=None):
        lock = {"root": "r", "nodes": {"r": {"inputs": {"nixpkgs": "n"}}, "n": {"locked": {
            "url": "https://releases.nixos.org/nixos/26.11/nixos-26.11.1.aaaa/nixexprs.tar.xz"}}}}
        (Path(root) / "flake.lock").write_text(json.dumps(lock))
        self.fetched = []
        index = packages.Index(root, fetch or (lambda url: self.fetched.append(url) or json.dumps(self.LIST).encode()), lambda data: data)
        index.prepare()
        for _ in range(100):
            if not index.busy:
                break
            time.sleep(0.02)
        return index

    def test_finds_by_name_first_and_marks_proprietary_packages(self):
        with tempfile.TemporaryDirectory() as tmp:
            index = self.index(tmp)
            self.assertEqual([p["name"] for p in index.search("ardour")], ["ardour", "ardour_8"])
            self.assertEqual([p["name"] for p in index.search("recorder multi")], ["ardour", "ardour_8"])
            self.assertTrue(index.search("reaper")[0]["unfree"])
            self.assertEqual((index.search("gone"), index.search(" ")), ([], []))
            self.assertEqual(index.unknown(["ardour", "nope"]), ["nope"])

    def test_the_list_is_downloaded_once_for_each_release(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.index(tmp)
            self.assertEqual(self.fetched, ["https://releases.nixos.org/nixos/26.11/nixos-26.11.1.aaaa/packages.json.br"])
            self.assertEqual(self.index(tmp).state(), "ready")
            self.assertEqual(self.fetched, [])

    def test_a_failed_download_is_reported(self):
        def fail(url):
            raise OSError("no network")
        with tempfile.TemporaryDirectory() as tmp:
            index = self.index(tmp, fail)
            self.assertEqual(index.state(), "missing")
            self.assertIn("no network", index.error)


if __name__ == "__main__":
    unittest.main()
