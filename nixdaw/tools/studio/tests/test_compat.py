"""Settings that do not go together, and their repairs. No Nix and no network."""
import itertools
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

SSH = "{ ... }: { users.users.studio.openssh.authorizedKeys.keys = [ ]; }"
LUKS = "{ ... }: { boot.initrd.luks.devices.daw-os.crypttabExtraOpts = [ ]; }"
CUSTOM = {"customModule": "custom.nix"}
PLUGIN = {"plugins": [{**FILE, "sha256": "0" * 64}]}
ENTRY = lambda **more: {"boot": {"entries": [{"name": "Other", **more}]}}
GONE = {"storage": {"filesystems": ["ntfs"]}}  # the start settings have ZFS, which has clashes of its own
TOP = lambda **more: rules.merge(more, GONE)
OLD = {"unfree": True, "hardware": {"graphics": "nvidia-470"}, "desktop": "xfce"}
KEYS = lambda *names, **more: {"locale": {"keyboardOptions": list(names), **more}}

# ID in the table: (id of the finding, level, settings, text of custom.nix, what is built).
CASES = {
    "LNG-01": ("language", "stop", {"locale": {"language": "nl_XX"}}),
    "LNG-02": ("formats", "stop", {"locale": {"formats": "xx_XX"}}),
    "LNG-03": ("more-xx_XX", "stop", {"locale": {"more": ["de_DE", "xx_XX"]}}),
    "KEY-01": ("keyboard", "stop", {"locale": {"keyboard": "zz"}}),
    "KEY-02": ("keyboard", "stop", {"locale": {"keyboard": "us:nope"}}),
    "KEY-03": ("caps-caps:escape-caps:none", "broken", KEYS("caps:none", "caps:escape")),
    "KEY-04": ("right-alt", "broken", KEYS("compose:ralt", "lv3:ralt_switch")),
    "KEY-05": ("swap-lv3:ralt_switch", "advice", KEYS("altwin:swap_alt_win", "lv3:ralt_switch", keyboard="de")),
    "KEY-06": ("altgr-compose:ralt", "advice", KEYS("compose:ralt", keyboard="us:intl")),
    "DSK-01": ("mac-desktop", "stop", {"desktop": "xfce", "theme": {"macStyle": "tahoe"}}),
    "DSK-02": ("mac-icons", "broken", {"theme": {"macStyle": "tahoe"}, "icons": {"set": "fluent"}}),
    "DSK-03": ("mac-pointer", "broken", {"theme": {"macStyle": "tahoe", "cursor": rules.RULES["theme.cursor"].choices[-1]}}),
    "DSK-04": ("mac-colours", "broken", {"theme": {"macStyle": "whitesur", "colors": ["1e1e2e"] * 16}}),
    "DSK-05": ("mac-taskbar", "broken", {"theme": {"macStyle": "whitesur", "panelPosition": "top"}}),
    "DSK-06": ("glass", "broken", {"theme": {"glassEffect": "strong"}}),
    "DSK-07": ("scale", "broken", {"desktop": "plasma", "desktopSettings": {"screenScale": 200}}),
    "DSK-08": ("opens-video", "stop", {"defaultApps": {"video": "org.gnome.Showtime"}, "desktopRemove": ["showtime"]}),
    "DSK-09": ("opens-audio", "stop", {"defaultApps": {"audio": "org.audacityteam.Audacity"}}),
    "DSK-10": ("opens-midi", "advice", {"defaultApps": {"midi": "something"}}),
    "DSK-11": ("pin-mpv", "broken", {"taskbar": {"pinned": ["com.rustyfiles.linux", "mpv"]}}),
    "DSK-12": ("file-manager", "broken", {"desktop": "plasma", "fileManager": "nautilus"}),
    "DSK-13": ("smooth-typing", "advice", {"smooth": True, "locale": {"inputMethod": ["japanese"]}}),
    "FIL-01": ("other-linux-nvidia-driver-620_amd64.deb", "broken", {**NVIDIA, "iso": {"files": ["nvidia-driver-620_amd64.deb"]}}),
    "FIL-02": ("foreign-synth.deb", "advice", {"iso": {"files": ["synth.deb"]}}),
    "FIL-03": ("file-iso.files-a.pdf", "stop", {"iso": {"files": ["a.pdf"]}}),
    "FIL-04": ("picture-logo", "stop", {"branding": {"logo": "logo.png"}}),
    "FIL-05": ("icons", "stop", {"icons": {"set": "import", "theme": "x", "sha256": "0" * 64}}),
    "PKG-01": ("kernel-package-linuxPackages.nvidia_x11", "broken", {"packages": ["linuxPackages.nvidia_x11"]}),
    "OWN-01": ("own-missing", "stop", CUSTOM),
    "OWN-02": ("own-unfree", "stop", CUSTOM, STEAM),
    "OWN-03": ("own-bluetooth", "stop", {**CUSTOM, "hardware": {"bluetooth": False}}, "{ ... }: { hardware.xpadneo.enable = true; }"),
    "OWN-04": ("own-user", "stop", CUSTOM, SSH),
    "OWN-05": ("own-encrypted", "stop", CUSTOM, LUKS, "image"),
    "OWN-06": ("own-encrypted", "broken", {**CUSTOM, "install": {"encrypt": "no"}}, LUKS),
    "OWN-07": ("own-encrypted", "advice", CUSTOM, LUKS),
    "OWN-08": ("own-prime", "advice", CUSTOM, PRIME),
    "OWN-09": ("own-kernel", "advice", TOP(**CUSTOM, kernel="zen"), KERNEL.replace("6_12", "6_18")),
    "OWN-10": ("own-ntsync", "advice", CUSTOM, KERNEL),
    "OWN-11": ("own-hugepages", "advice", TOP(**CUSTOM, kernel="realtime"), "{ ... }: { boot.kernelParams = [ \"transparent_hugepage=madvise\" ]; }"),
    "OWN-12": ("own-pipewire", "advice", {**CUSTOM, "audio": {"server": "jack2"}}, "{ ... }: { services.pipewire.raopOpenFirewall = true; }"),
    "OWN-13": ("own-priorities", "advice", CUSTOM, "{ ... }: { services.system76-scheduler.enable = true; }"),
    "ONE-01": ("realtime", "advice", TOP(kernel="realtime")),
    "ONE-02": ("block-snd-usb-audio", "advice", {"kernelSettings": {"blockModules": ["snd-usb-audio"]}}),
    "ONE-03": ("wine", "advice", {"windows": {"wine": "ableton"}}),
    "ONE-04": ("memory", "advice", {"windows": {"wine": "cubase"}}),
    "ONE-05": ("unpacked", "advice", {"iso": {"compression": "none"}}),
    "KRN-01": ("zfs", "broken", {"kernel": "zen"}),
    "KRN-02": ("zfs", "advice", ENTRY(kernel="latest")),
    "KRN-03": ("block-88x2bu", "broken", {"hardware": {"extraDrivers": ["rtl88x2bu"]}, "kernelSettings": {"blockModules": ["88x2bu"]}}),
    "KRN-04": ("block-btusb", "broken", {"kernelSettings": {"blockModules": ["btusb"]}}),
    "GPU-01": ("nvidia-unfree", "stop", {"hardware": {"graphics": "nvidia"}}),
    "GPU-02": ("nvidia-desktop", "advice", {**OLD, "desktop": "gnome"}),
    "GPU-03": ("smooth-nvidia", "advice", {**OLD, "smooth": True}),
    "GPU-04": ("nvidia-dxvk", "broken", {**OLD, "windows": {"parts": ["dxvk"]}}),
    "GPU-05": ("nvidia-dxvk", "advice", {"desktop": "xfce", "unfree": True, "windows": {"parts": ["dxvk"]}, **ENTRY(graphics="nvidia-470")}),
    "GPU-06": ("block-nvidia_drm", "advice", {**NVIDIA, "kernelSettings": {"blockModules": ["nvidia_drm"]}}),
    "GPU-07": ("nvidia-realtime", "advice", TOP(**NVIDIA, kernel="realtime")),
    "GPU-08": ("nomodeset-Other", "advice", {"unfree": True, **ENTRY(graphics="nvidia", parameters=["nomodeset"])}),
    "TUN-01": ("laptop-power", "stop", {"tuning": {"laptop": True}}),
    "TUN-02": ("laptop-polling", "stop", {"tuning": {"laptop": True, "power": "automatic", "idlePolling": True}}),
    "SND-01": ("buffer", "stop", {"audio": {"quantum": 1024, "maxQuantum": 512}}),
    "SND-02": ("rate", "stop", {"audio": {"rate": 96000, "allowedRates": [44100, 48000]}}),
    "SND-03": ("card-name", "stop", {"soundCard": {"name": "Studio"}}),
    "SND-04": ("jack2-modules", "broken", {"audio": {"server": "jack2", "modules": ["network"]}}),
    "SND-05": ("jack2-pw-jack", "broken", {"audio": {"server": "jack2", "jackByDefault": True}}),
    "SND-06": ("jack2-card", "broken", {"audio": {"server": "jack2"}, "soundCard": {"neverSleep": True}}),
    "SND-07": ("jack2-twindesk", "advice", {"audio": {"server": "jack2"}, "twinDesk": True}),
    "SND-08": ("power-of-two", "advice", {"audio": {"quantum": 100}}),
    "SND-09": ("power-of-two", "advice", {"audio": {"server": "jack2", "quantum": 100}}),
    "SND-10": ("smooth-jack2", "advice", {"smooth": True, "audio": {"server": "jack2"}}),
    "WIN-01": ("windows-off", "advice", {"windows": {"enable": False, "parts": ["corefonts"]}}),
    "WIN-02": ("no-bridge", "advice", {**PLUGIN, "windows": {"vstBridge": False}}),
    "INS-01": ("snapshots", "stop", {"install": {"snapshots": True, "layout": "ext4"}}),
    "INS-02": ("secure-boot", "stop", {"install": {"secureBoot": True}}),
    "INS-03": ("image-install", "advice", {"install": {"swap": 8}}, None, "image"),
    "INS-04": ("keep-copytoram", "advice", {"live": {"persistence": True}, **ENTRY(parameters=["copytoram"])}),
    "INS-05": ("menu-picture", "advice", {"boot": {"textMenu": True}, "branding": {"bootImage": "bootImage.png"}}),
    "INS-06": ("update-compiles", "advice", {"windows": {"wine": "cubase"}, "install": {"autoUpdate": "weekly"}}),
}
# Advice that goes with these by itself, because one choice can have two sides to it.
WITH = {"ONE-01": [], "OWN-11": ["ONE-01"], "GPU-07": ["ONE-01"], "INS-06": ["ONE-03"], "ONE-04": ["ONE-03"], "KEY-05": []}

# What gets switched off when the second choice comes after the first: (ID, settings of before, the choice, what
# changes besides it). What is not in the last part has to stay as it was.
CHOICES = [
    ("GPU-04", {"unfree": True, "desktop": "xfce", "hardware": {"graphics": "nvidia-470"}}, {"windows": {"parts": ["corefonts", "dxvk"]}}, {"windows.parts": ["corefonts"]}),
    ("GPU-04", {"unfree": True, "desktop": "xfce", "windows": {"parts": ["dxvk"]}}, {"hardware": {"graphics": "nvidia-470"}}, {"windows.parts": []}),
    ("FIL-01", {**NVIDIA, "hardware": {"graphics": "nvidia", "mesa": ["opencl"]}}, {"iso": {"files": ["nvidia-driver-620_amd64.deb", "song.pdf"]}}, {"iso.files": ["song.pdf"]}),
    ("PKG-01", {}, {"packages": ["mpv", "linuxPackages.nvidia_x11"]}, {"packages": ["mpv"]}),
    ("KEY-03", KEYS("caps:none"), KEYS("caps:none", "ctrl:swapcaps"), {"locale.keyboardOptions": ["ctrl:swapcaps"]}),
    ("KEY-04", KEYS("lv3:ralt_switch"), KEYS("lv3:ralt_switch", "compose:ralt"), {"locale.keyboardOptions": ["compose:ralt"]}),
    ("DSK-01", {"theme": {"macStyle": "tahoe"}}, {"desktop": "plasma"}, {"theme.macStyle": "off"}),
    ("DSK-02", {"icons": {"set": "fluent"}}, {"theme": {"macStyle": "tahoe"}}, {"icons.set": "daw-os-glass"}),
    ("DSK-03", {"theme": {"cursor": rules.RULES["theme.cursor"].choices[-1]}}, {"theme": {"macStyle": "tahoe"}}, {"theme.cursor": "breeze_cursors"}),
    ("DSK-04", {"theme": {"colors": ["1e1e2e"] * 16}}, {"theme": {"macStyle": "tahoe"}}, {"theme.colors": []}),
    ("DSK-05", {"theme": {"panelPosition": "top"}}, {"theme": {"macStyle": "tahoe"}}, {"theme.panelPosition": "bottom"}),
    ("DSK-06", {"desktop": "plasma", "theme": {"glassEffect": "strong"}}, {"desktop": "gnome"}, {"theme.glassEffect": "off"}),
    ("DSK-07", {"desktopSettings": {"screenScale": 200}}, {"desktop": "plasma"}, {"desktopSettings.screenScale": 0}),
    ("DSK-08", {"defaultApps": {"video": "org.gnome.Showtime"}}, {"desktopRemove": ["showtime"]}, {"defaultApps.video": ""}),
    ("DSK-08", {"desktopRemove": ["loupe", "showtime"]}, {"defaultApps": {"video": "org.gnome.Showtime"}}, {"desktopRemove": ["loupe"]}),
    ("DSK-09", {"packages": ["vlc"], "defaultApps": {"video": "vlc"}}, {"packages": []}, {"defaultApps.video": ""}),
    ("DSK-11", {"packages": ["vlc"], "taskbar": {"pinned": ["firefox", "vlc"]}}, {"packages": []}, {"taskbar.pinned": ["firefox"]}),
    ("DSK-12", {"fileManager": "nautilus"}, {"desktop": "xfce"}, {"fileManager": "thunar"}),
    ("KRN-01", {}, {"kernel": "zen"}, {"storage.filesystems": ["cifs", "f2fs", "ntfs", "xfs"]}),
    ("KRN-03", {"kernelSettings": {"blockModules": ["pcspkr", "r8125"]}}, {"hardware": {"extraDrivers": ["r8125"]}}, {"kernelSettings.blockModules": ["pcspkr"]}),
    ("KRN-03", {"hardware": {"extraDrivers": ["r8125"]}}, {"kernelSettings": {"blockModules": ["r8125"]}}, {"hardware.extraDrivers": []}),
    ("KRN-04", {}, {"kernelSettings": {"blockModules": ["btusb"]}}, {"hardware.bluetooth": False}),
    ("KRN-04", {"hardware": {"bluetooth": False}, "kernelSettings": {"blockModules": ["btusb", "pcspkr"]}}, {"hardware": {"bluetooth": True}}, {"kernelSettings.blockModules": ["pcspkr"]}),
    ("TUN-01", {}, {"tuning": {"laptop": True}}, {"tuning.power": "automatic"}),
    ("TUN-01", {"tuning": {"laptop": True, "power": "automatic"}}, {"tuning": {"power": "maximum"}}, {"tuning.laptop": False}),
    ("TUN-02", {"tuning": {"idlePolling": True, "power": "automatic"}}, {"tuning": {"laptop": True}}, {"tuning.idlePolling": False}),
    ("SND-01", {"audio": {"maxQuantum": 512}}, {"audio": {"quantum": 1024}}, {"audio.maxQuantum": 1024}),
    ("SND-01", {"audio": {"quantum": 1024}}, {"audio": {"maxQuantum": 512}}, {"audio.quantum": 512}),
    ("SND-02", {"audio": {"allowedRates": [44100, 48000]}}, {"audio": {"rate": 96000}}, {"audio.allowedRates": [44100, 48000, 96000]}),
    ("SND-02", {}, {"audio": {"allowedRates": [44100, 96000]}}, {"audio.rate": 44100}),
    ("SND-03", {"soundCard": {"match": "usb", "name": "Studio"}}, {"soundCard": {"match": ""}}, {"soundCard.name": ""}),
    ("SND-04", {"audio": {"modules": ["equalizer"]}}, {"audio": {"server": "jack2"}}, {"audio.modules": []}),
    ("SND-04", {"audio": {"server": "jack2"}}, {"audio": {"modules": ["equalizer"]}}, {"audio.server": "pipewire"}),
    ("SND-05", {"audio": {"jackByDefault": True}}, {"audio": {"server": "jack2"}}, {"audio.jackByDefault": False}),
    ("SND-06", {"soundCard": {"neverSleep": True, "headroom": 64, "implicitFeedback": True}}, {"audio": {"server": "jack2"}}, {"soundCard.neverSleep": False, "soundCard.headroom": 0}),
    ("INS-01", {"install": {"snapshots": True}}, {"install": {"layout": "ext4"}}, {"install.snapshots": False}),
    ("INS-01", {"install": {"layout": "ext4"}}, {"install": {"snapshots": True}}, {"install.layout": "btrfs"}),
    ("INS-02", {"install": {"bootLoader": "limine", "secureBoot": True}}, {"install": {"bootLoader": "auto"}}, {"install.secureBoot": False}),
]
# These always ask, because switching off could cost the person something the builder does not know of.
ASKS = {"LNG-01", "LNG-02", "LNG-03", "KEY-01", "KEY-02", "FIL-03", "FIL-04", "FIL-05", "OWN-01", "OWN-02", "OWN-03", "OWN-04", "OWN-05", "OWN-06", "GPU-01"}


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

    def look(self, settings, text=None, target="iso", here=()):
        """The settings, and what the builder finds. Files in the settings are there, but for the cases about missing ones."""
        file = self.root / "payload" / "custom.nix"
        file.unlink(missing_ok=True)
        if text:
            file.write_text(text)
        profile = rules.merge(rules.START, settings)
        self.assertEqual(rules.values(profile), {}, "the builder refuses these already")
        for name in here:
            (self.root / name).parent.mkdir(parents=True, exist_ok=True)
            (self.root / name).write_bytes(b"")
        with unittest.mock.patch.object(compat, "memory", return_value=32):
            return profile, compat.quick(self.root, profile, target)

    def case(self, code):
        id, level, settings, text, target = (*CASES[code], None, "iso")[:5] if len(CASES[code]) < 5 else CASES[code]
        here = [] if code in ("FIL-03", "FIL-04", "FIL-05") else [f"payload/files/{name}" for name in settings.get("iso", {}).get("files", [])] + ["payload/plugins/a.exe", "branding/bootImage.png"]
        with unittest.mock.patch.object(compat, "memory", return_value=6 if code == "ONE-04" else 32):
            profile, found = self.look(settings, text, target, here)
            if code == "ONE-04":
                found = compat.quick(self.root, profile, target)
        return id, level, profile, found, target

    def test_the_settings_of_a_new_builder_are_fine(self):
        for desktop in ("gnome", "plasma", "xfce"):
            for target in ("iso", "image"):
                self.assertEqual(self.look({"desktop": desktop}, target=target)[1], [], desktop)

    def test_every_ready_made_choice_is_fine_by_itself(self):
        """The bundles, colours, start-menu entries and recipes of the builder give no false warnings."""
        for name, bundle in rules.BUNDLES.items():
            chosen = {"audio": {"daws": bundle["daws"], "plugins": bundle["plugins"]}, "packages": bundle["packages"]}
            self.assertEqual(self.look(chosen)[1], [], name)
        for look in rules.LOOKS["schemes"]:
            for desktop in ("gnome", "plasma", "xfce"):
                self.assertEqual(self.look({"desktop": desktop, "theme": {"colors": look["colors"]}})[1], [], look["name"])
        self.assertEqual(self.look(ENTRY(parameters=["nomodeset", "vga=792"]))[1], [])
        self.assertEqual(self.look(NVIDIA)[1], [], "NVIDIA next to Mesa, which is always there")
        expected = {"kernel-6-12": ["OWN-10"], "prime": ["OWN-08"], "system76": ["OWN-13"], "tpm-fido": ["OWN-07"], "controllers": ["OWN-02"], "all-firmware": ["OWN-02"], "steam": ["OWN-02"]}
        for recipe in rules.RECIPES:
            found = self.look(CUSTOM, "{ config, lib, pkgs, ... }: {\n" + "\n".join(recipe["lines"]) + "\n}")[1]
            self.assertEqual([one["code"] for one in found], expected.get(recipe["id"], []), recipe["id"])

    def test_each_clash_is_found_and_each_repair_solves_it(self):
        for code in CASES:
            with self.subTest(code):
                id, level, profile, found, target = self.case(code)
                self.assertEqual([(one["code"], one["id"], one["level"]) for one in found if one["code"] not in WITH.get(code, [])], [(code, id, level)])
                one = next(one for one in found if one["code"] == code)
                self.assertTrue(one["fixes"] or code in ("INS-03", "ONE-04"))
                for able in one["fixes"]:
                    after = compat.apply(profile, able["changes"])
                    self.assertEqual(rules.values(after), {}, able["label"])
                    self.assertNotIn(id, [other["id"] for other in compat.quick(self.root, after, target)], able["label"])

    def test_vst_folders_are_in_the_check_too(self):
        entry = {"name": "Mine", "file": "Mine", "sha256": "0" * 64, "linux": 0, "windows": 2}
        find = lambda here=(), settings=(), **more: [one["code"] for one in self.look({"pluginFolders": [{**entry, **more}], "windows": dict(settings)}, here=[f"payload/plugins/{name}/x" for name in here])[1]]
        self.assertEqual(find(), ["FIL-03"])
        self.assertEqual(find(["Mine"]), [])
        self.assertEqual(find(["Mine"], {"vstBridge": False}), ["WIN-02"])
        self.assertEqual(find(["Mine"], {"enable": False}), ["WIN-01"])
        for off in ({"vstBridge": False}, {"enable": False}):
            self.assertEqual(find(["Mine"], off, linux=2, windows=0), [], "Linux plug-ins need neither")

    def test_advice_never_changes_a_setting(self):
        for code in CASES:
            _, level, profile, _, _ = self.case(code)
            if level == "advice":
                after, notices = compat.settle(self.root, profile)
                self.assertEqual((after, notices), (profile, []), code)

    def test_the_latest_choice_stays_and_the_rest_too(self):
        for code, before, choice, wanted in CHOICES:
            with self.subTest(code, choice=choice):
                old = rules.merge(rules.START, before)
                new = rules.merge(old, choice)
                for name in new["iso"]["files"]:
                    (self.root / "payload/files").mkdir(exist_ok=True)
                    (self.root / "payload/files" / name).write_bytes(b"")
                if "DSK-01" not in code:
                    self.assertNotIn(code, [one["code"] for one in compat.quick(self.root, old)])
                after, notices = compat.settle(self.root, new, compat.latest(old, new))
                self.assertEqual([one["code"] for one in notices], [code])
                a, b = dict(rules.flatten(new)), dict(rules.flatten(after))
                self.assertEqual({path: b[path] for path in b if a[path] != b[path]}, wanted)
                for one in notices:  # and Undo
                    self.assertTrue(one["title"] and one["text"] and one["done"])
                    self.assertEqual(compat.apply(after, one["undo"]), new)
                    _, again = compat.settle(self.root, new, (), [one["id"]])
                    self.assertEqual(again, [], "what was put back is not switched off again")
                    self.assertIn(code, [other["code"] for other in compat.quick(self.root, new)], "but the builder still asks")

    def test_every_clash_that_stops_or_does_not_work_has_a_helper(self):
        switched = {code for code, _, _, _ in CHOICES}
        needed = {code for code, (_, level, *_) in CASES.items() if level != "advice"}
        self.assertEqual(needed, switched | ASKS)
        self.assertEqual(switched & ASKS, set())

    def test_when_it_is_not_clear_the_builder_asks(self):
        for code in ASKS:
            _, _, profile, _, _ = self.case(code)
            self.assertEqual(compat.settle(self.root, profile), (profile, []), code)
            self.assertEqual(compat.settle(self.root, profile, compat.latest(rules.START, profile))[1], [], code)
        for settings in ({"theme": {"glassEffect": "strong"}}, {"desktop": "plasma", "theme": {"macStyle": "tahoe"}}, KEYS("caps:none", "caps:escape"), {"install": {"secureBoot": True}}):
            profile = rules.merge(rules.START, settings)
            self.assertEqual(compat.settle(self.root, profile, compat.latest(rules.START, profile))[1], [], settings)

    def test_a_saved_profile_gets_the_same_check(self):
        for code in ("DSK-01", "DSK-06", "KRN-01", "SND-04", "GPU-04", "INS-02"):
            _, _, profile, _, _ = self.case(code)
            self.assertEqual([one["code"] for one in compat.settle(self.root, profile)[1]], [code])

    def test_groups_of_three_and_more_end_without_a_clash(self):
        """Many choices at once that touch the same part. Whatever is switched off, nothing may be left that cannot work."""
        groups = [
            {"kernel": ["zen", "realtime"], "hardware.graphics": ["nvidia", "nvidia-470"], "desktop": ["gnome", "plasma", "xfce"], "windows.parts": [["dxvk"]], "smooth": [True], "unfree": [True],
             "kernelSettings.blockModules": [["r8125", "btusb"]], "hardware.extraDrivers": [["r8125"]]},
            {"audio.server": ["jack2", "pipewire"], "audio.quantum": [112, 2048], "audio.maxQuantum": [512], "audio.rate": [96000], "audio.allowedRates": [[48000], [96000]], "audio.modules": [["equalizer"]],
             "audio.jackByDefault": [True], "soundCard.neverSleep": [True], "twinDesk": [True]},
            {"desktop": ["gnome", "plasma", "xfce"], "theme.macStyle": ["tahoe"], "theme.glassEffect": ["strong"], "theme.panelPosition": ["top"], "icons.set": ["fluent"], "fileManager": ["thunar"],
             "desktopSettings.screenScale": [200], "taskbar.pinned": [["vlc", "org.kde.elisa"]]},
            {"install.layout": ["btrfs", "ext4"], "install.snapshots": [True], "install.bootLoader": ["auto", "limine"], "install.secureBoot": [True, False], "tuning.laptop": [True, False], "tuning.idlePolling": [True, False]},
        ]
        tried = 0
        for group in groups:
            for values in itertools.product(*group.values()):
                profile = json.loads(json.dumps(rules.START))
                for path, value in zip(group, values):
                    profile = compat.apply(profile, [["set", path, value]])
                after, notices = compat.settle(self.root, profile)
                left = [one for one in compat.quick(self.root, after) if one["level"] != "advice"]
                for _ in range(20):  # the person answers what is left, with the first answer each time
                    if not left:
                        break
                    after = compat.settle(self.root, compat.apply(after, left[0]["fixes"][0]["changes"]))[0]
                    left = [one for one in compat.quick(self.root, after) if one["level"] != "advice"]
                self.assertEqual(left, [], values)
                self.assertEqual(rules.validate(after), {}, values)
                tried += 1
        self.assertGreater(tried, 40)

    def test_what_is_on_the_iso_is_no_conflict(self):
        for settings in ({"defaultApps": {"audio": "org.audacityteam.Audacity"}, "audio": {"daws": ["audacity"]}}, {"defaultApps": {"video": "org.gnome.Showtime", "web": "firefox"}},
                         {"locale": {"language": "nl_NL", "keyboard": "us:intl"}}, TOP(kernel="zen"), NVIDIA, {"theme": {"glassEffect": "strong"}, "desktop": "plasma"}):
            self.assertEqual(self.look(settings)[1], [], settings)
        self.assertEqual(self.look(CUSTOM, "# programs.steam.enable = true;\n{ }")[1], [])
        self.assertEqual(self.look({**CUSTOM, "unfree": True}, STEAM)[1], [])
        self.assertEqual(self.look(CUSTOM, SSH, "image")[1], [])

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
        found = [one for code in CASES for one in self.case(code)[3]]
        found += [compat.finding("x", code, "stop", title.format(name="abc"), text, "linux") for code, title, text in compat.WORDS.values()]
        found += compat.from_answers({**rules.START, "kernel": "zen"}, {"packages": {}, "drivers": {"zen": {"r8125": "broken"}}}, {})
        for more in ({"audio": {"quantum": 500, "maxQuantum": 256, "minQuantum": 1024}}, {"packages": ["linuxPackages.r8125"]}, {**OLD, "desktop": "plasma"}, {"windows": {"wine": "cubase"}, "kernel": "realtime", "install": {"autoUpdate": "weekly"}},
                     {**CUSTOM, "kernel": "realtime"}, {"locale": {"keyboardOptions": list(compat.KEY_NAMES), "keyboard": "de"}}, {"defaultApps": {"web": "x", "midi": "lmms"}}):
            found += self.look(more)[1]
        texts = {text for one in found for text in (one["title"], one["text"], *(able["label"] for able in one["fixes"]))}
        self.assertEqual([text for text in sorted(texts) if not dutch(text)], [])

    def test_every_page_exists(self):
        page = (HERE / "static" / "index.html").read_text(encoding="utf-8")
        for name in set(re.findall(r'"(desktop|windows|export|look|expert|kernel|devices|audio|linux|maintain|install|files)"', Path(compat.__file__).read_text())):
            self.assertIn(f'id="p-{name}"', page)

    def test_every_program_the_page_suggests_is_known(self):
        page = (HERE / "static" / "index.html").read_text(encoding="utf-8")
        listed = {name for box in re.findall(r'<datalist id="apps-[a-z]+">(.*?)</datalist>', page) for name in re.findall(r'value="([^"]+)"', box)}
        self.assertEqual(listed - set(compat.PROGRAMS), {"firefox"})


if __name__ == "__main__":
    unittest.main()
