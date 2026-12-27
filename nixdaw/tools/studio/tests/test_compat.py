"""Settings that do not go together, and their repairs. No Nix and no network."""
import json
import re
import tempfile
import unittest
import unittest.mock
from pathlib import Path

import test_studio  # noqa: F401  (puts the tool on the path)
import compat
import rules

HERE = Path(__file__).resolve().parents[1]
WORDS = json.loads((HERE / "static" / "nl.json").read_text(encoding="utf-8"))
STEAM = "{ ... }: { programs.steam.enable = true; }"
PRIME = "{ ... }: { hardware.nvidia.prime.offload.enable = true; }"
KERNEL = "{ lib, pkgs, ... }: { boot.kernelPackages = lib.mkForce pkgs.linuxPackages_6_12; }"
FILE = {"name": "A", "file": "a.exe"}
NVIDIA = {"unfree": True, "hardware": {"graphics": "nvidia"}}

# id of the finding: (level, settings, text of custom.nix)
CASES = {
    "language": ("stop", {"locale": {"language": "nl_XX"}}),
    "formats": ("stop", {"locale": {"formats": "xx_XX"}}),
    "more-xx_XX": ("stop", {"locale": {"more": ["de_DE", "xx_XX"]}}),
    "keyboard": ("stop", {"locale": {"keyboard": "us:nope"}}),
    "opens-audio": ("stop", {"defaultApps": {"audio": "org.audacityteam.Audacity"}}),
    "opens-video": ("stop", {"defaultApps": {"video": "org.gnome.Showtime"}, "desktopRemove": ["showtime"]}),
    "opens-midi": ("advice", {"defaultApps": {"midi": "something"}}),
    "pin-mpv": ("advice", {"taskbar": {"pinned": ["com.rustyfiles.linux", "mpv"]}}),
    "file-apps-a.exe": ("stop", {"apps": [FILE]}),
    "file-plugins-a.exe": ("stop", {"plugins": [{**FILE, "sha256": "0" * 64}]}),
    "file-iso.files-a.pdf": ("stop", {"iso": {"files": ["a.pdf"]}}),
    "picture-logo": ("stop", {"branding": {"logo": "logo.png"}}),
    "icons": ("stop", {"icons": {"set": "import", "theme": "x", "sha256": "0" * 64}}),
    "own-missing": ("stop", {"customModule": "custom.nix"}),
    "own-unfree": ("stop", {"customModule": "custom.nix"}, STEAM),
    "own-prime": ("advice", {"customModule": "custom.nix"}, PRIME),
    "own-kernel": ("advice", {"customModule": "custom.nix", "kernel": "zen"}, KERNEL),
    "realtime": ("advice", {"boot": {"entries": [{"name": "RT", "kernel": "realtime"}]}}),
    "zfs": ("advice", {"kernel": "zen", "storage": {"filesystems": ["ntfs", "zfs"]}}),
    "block-snd-usb-audio": ("advice", {"kernelSettings": {"blockModules": ["snd-usb-audio"]}}),
    "block-nvidia_drm": ("advice", {**NVIDIA, "kernelSettings": {"blockModules": ["nvidia_drm"]}}),
    "jack2": ("advice", {"audio": {"server": "jack2", "modules": ["network"]}, "soundCard": {"neverSleep": True}}),
    "windows-off": ("advice", {"windows": {"enable": False, "parts": ["dxvk"]}}),
    "wine": ("advice", {"windows": {"wine": "ableton"}}),
    "glass": ("advice", {"theme": {"glassEffect": "strong"}}),
    "smooth-jack2": ("advice", {"smooth": True, "audio": {"server": "jack2"}}),
    "smooth-nvidia": ("advice", {"smooth": True, "unfree": True, "boot": {"entries": [{"name": "GTX 700", "graphics": "nvidia-470"}]}}),
    "unpacked": ("advice", {"iso": {"compression": "none"}}),
}


def dutch(text):
    """As inDutch() in the page, patterns included."""
    whole = lambda t: t in WORDS["texts"] or t in WORDS["same"] or f"{t}." in WORDS["texts"] or any(
        re.fullmatch(re.sub(r"\\\{\d\\\}", "(.+?)", re.escape(pattern)), t) for pattern in WORDS["patterns"])
    parts = re.split(r"(?<=[.:?!;])\s", text)
    return whole(text) or any(whole(" ".join(parts[:end])) and dutch(" ".join(parts[end:])) for end in range(1, len(parts)))


class Compat(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        (self.root / "payload").mkdir()

    def look(self, settings, text=None):
        file = self.root / "payload" / "custom.nix"
        file.unlink(missing_ok=True)
        if text:
            file.write_text(text)
        profile = rules.merge(rules.START, settings)
        self.assertEqual(rules.validate(profile), {}, "the builder refuses these already")
        with unittest.mock.patch.object(compat, "memory", return_value=32):
            return profile, compat.quick(self.root, profile)

    def test_the_settings_of_a_new_builder_are_fine(self):
        self.assertEqual(self.look({})[1], [])
        for desktop in ("plasma", "xfce"):
            self.assertEqual(self.look({"desktop": desktop})[1], [])

    def test_each_conflict_is_found_and_each_repair_solves_it(self):
        for name, (level, settings, *text) in CASES.items():
            with self.subTest(name):
                profile, found = self.look(settings, *text)
                self.assertEqual([(one["id"], one["level"]) for one in found], [(name, level)])
                self.assertTrue(found[0]["fixes"])
                for fix in found[0]["fixes"]:
                    after = compat.apply(profile, fix["changes"])
                    self.assertEqual(rules.validate(after), {}, fix["label"])
                    self.assertNotIn(name, [one["id"] for one in compat.quick(self.root, after)], fix["label"])

    def test_what_is_on_the_iso_is_no_conflict(self):
        for settings in ({"defaultApps": {"audio": "org.audacityteam.Audacity"}, "audio": {"daws": ["audacity"]}}, {"defaultApps": {"video": "org.gnome.Showtime", "web": "firefox"}},
                         {"locale": {"language": "nl_NL", "keyboard": "us:intl"}}, {"kernel": "zen"}, NVIDIA, {"theme": {"glassEffect": "strong"}, "desktop": "plasma"}):
            self.assertEqual(self.look(settings)[1], [], settings)
        self.assertEqual(self.look({"customModule": "custom.nix"}, "# programs.steam.enable = true;\n{ }")[1], [])
        self.assertEqual(self.look({"customModule": "custom.nix", "unfree": True}, STEAM)[1], [])

    def test_a_repair_keeps_what_was_changed_since(self):
        after = compat.apply({"packages": ["a", "b", "new"]}, [["remove", "packages", "a"], ["remove", "packages", "gone"], ["add", "packages", "b"]])
        self.assertEqual(after["packages"], ["b", "new"])

    def test_what_nixos_says_becomes_advice(self):
        profile = rules.merge(rules.START, {"packages": ["one", "two"], "audio": {"daws": ["one"]}, "windows": {"manager": "lutris"}, "hardware": {"extraDrivers": ["r8125"]}})
        answers = {"packages": {"one": {"state": "broken"}, "lutris": {"state": "unfree"}, "two": {"state": "ok", "path": "/x"}}, "drivers": {"default": {"r8125": "ok"}, "zen": {"r8125": "broken"}}}
        found = {one["id"]: one for one in compat.from_answers(profile, answers, {"/x": False})}
        self.assertEqual({name: one["level"] for name, one in found.items()}, {"package-one": "stop", "package-lutris": "stop", "package-two": "advice", "driver-r8125": "stop"})
        after = compat.apply(profile, [change for one in found.values() for change in one["fixes"][0]["changes"]])
        self.assertEqual((after["packages"], after["audio"]["daws"], after["windows"]["manager"], after["hardware"]["extraDrivers"]), ([], [], "", []))
        self.assertEqual([one["id"] for one in compat.from_answers(profile, {"packages": {"two": {"state": "ok", "path": "/x"}}, "drivers": {}}, {})], [], "no internet is no advice")

    def test_little_memory_is_named_only_with_a_large_build(self):
        for room, wine, wanted in ((6, "cubase", True), (6, "stable", False), (16, "cubase", False), (None, "cubase", False)):
            with unittest.mock.patch.object(compat, "memory", return_value=room):
                found = compat.quick(self.root, rules.merge(rules.START, {"windows": {"wine": wine}}))
            self.assertEqual("memory" in [one["id"] for one in found], wanted, (room, wine))

    def test_every_text_is_there_in_dutch(self):
        found = [one for _, settings, *text in CASES.values() for one in self.look(settings, *text)[1]]
        found += [compat.finding("x", "stop", title.format(name="abc"), text, "linux") for title, text in compat.WORDS.values()]
        found += compat.from_answers(rules.START, {"packages": {}, "drivers": {"zen": {"r8125": "broken"}}}, {})
        found += [one for wrong in ({"locale": {"keyboard": "zz"}}, NVIDIA) for one in self.look(wrong)[1]]
        with unittest.mock.patch.object(compat, "memory", return_value=6):
            found += compat.quick(self.root, rules.merge(rules.START, {"kernel": "realtime"}))
        texts = {text for one in found for text in (one["title"], one["text"], *(fix["label"] for fix in one["fixes"]))}
        self.assertEqual([text for text in sorted(texts) if not dutch(text)], [])

    def test_every_page_exists(self):
        page = (HERE / "static" / "index.html").read_text(encoding="utf-8")
        for name in set(re.findall(r'"(desktop|windows|export|look|expert|kernel|devices|audio|linux|maintain)"', Path(compat.__file__).read_text())):
            self.assertIn(f'id="p-{name}"', page)

    def test_every_program_the_page_suggests_is_known(self):
        page = (HERE / "static" / "index.html").read_text(encoding="utf-8")
        listed = {name for box in re.findall(r'<datalist id="apps-[a-z]+">(.*?)</datalist>', page) for name in re.findall(r'value="([^"]+)"', box)}
        self.assertEqual(listed - set(compat.PROGRAMS), {"firefox"})


if __name__ == "__main__":
    unittest.main()
