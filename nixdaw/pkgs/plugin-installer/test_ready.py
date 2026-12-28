"""Plug-ins without an installer: what a folder holds, and where each part goes. The files are small stand-ins."""
import json
import os
import struct
import tempfile
import unittest
from pathlib import Path

import ready

SO = b"\x7fELF\x02\x01\x01" + b"\0" * 9 + struct.pack("<HH", 3, 62) + b"\0" * 44
SO32 = b"\x7fELF\x01\x01\x01" + b"\0" * 9 + struct.pack("<HH", 3, 3) + b"\0" * 44
ARM = b"\x7fELF\x02\x01\x01" + b"\0" * 9 + struct.pack("<HH", 3, 183) + b"\0" * 44
VST2 = SO + b"\0VSTPluginMain\0"
MAC = b"\xcf\xfa\xed\xfe" + b"\0" * 60


def dll(*names, machine=0x8664):
    """A Windows library with these names in its export table."""
    wide = machine == 0x8664
    optional = 240 if wide else 224
    base, offset = 0x1000, 0x400
    table = bytearray(40)
    pointers, texts = b"", b""
    start = base + 40 + 4 * len(names)
    for name in names:
        pointers += struct.pack("<I", start + len(texts))
        texts += name.encode() + b"\0"
    struct.pack_into("<3I", table, 24, len(names), 0, base + 40)
    body = bytes(table) + pointers + texts
    head = b"PE\0\0" + struct.pack("<HHIIIHH", machine, 1, 0, 0, 0, optional, 0x2000)
    more = bytearray(optional)
    struct.pack_into("<H", more, 0, 0x20b if wide else 0x10b)
    struct.pack_into("<II", more, 112 if wide else 96, base if names else 0, len(body))
    section = b".edata\0\0" + struct.pack("<4I", len(body), base, len(body), offset) + b"\0" * 16
    data = b"MZ" + b"\0" * 58 + struct.pack("<I", 64) + head + bytes(more) + section
    return data.ljust(offset, b"\0") + body


class Ready(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "folder"
        self.out = Path(self.tmp.name) / "out"

    def tearDown(self):
        self.tmp.cleanup()

    def fill(self, files):
        for name, content in files.items():
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)

    def seen(self):
        found = ready.look(self.root)
        return {p["path"]: (p["format"], *p["systems"]) for p in found["plugins"]}, {p["path"]: p["why"] for p in found["skipped"]}, found["installers"]

    def test_the_content_says_what_it_is_and_not_the_name(self):
        self.fill({
            "a.vst3": dll("GetPluginFactory"), "b.vst3": SO, "c.vst3": MAC, "d.vst3": dll("GetPluginFactory", machine=0x14c), "e.vst3": b"text",
            "f.clap": SO, "g.clap": dll("clap_entry"), "h.dll": dll("VSTPluginMain"), "i.dll": dll("main"), "j.dll": dll("helper"), "k.dll": dll("VSTPluginMain", machine=0x14c),
            "l.so": VST2, "m.so": SO, "n.so": SO + b"\0ladspa_descriptor\0", "o.so": SO32, "p.vst": MAC, "q.clap": ARM, "r.aaxplugin": dll("x"), "empty.dll": b"", "short.dll": b"MZ",
        })
        plugins, skipped, _ = self.seen()
        self.assertEqual(plugins, {
            "a.vst3": ("vst3", "windows"), "b.vst3": ("vst3", "linux"), "f.clap": ("clap", "linux"), "g.clap": ("clap", "windows"),
            "h.dll": ("vst", "windows"), "i.dll": ("vst", "windows"), "l.so": ("vst", "linux"), "n.so": ("ladspa", "linux")})
        self.assertEqual(skipped, {"c.vst3": "mac", "d.vst3": "32", "e.vst3": "unknown", "k.dll": "32", "p.vst": "mac", "q.clap": "processor", "r.aaxplugin": "unknown"})

    def test_folders_that_are_one_plug_in(self):
        self.fill({
            "Both.vst3/Contents/x86_64-linux/Both.so": SO, "Both.vst3/Contents/x86_64-win/Both.vst3": dll("GetPluginFactory"), "Both.vst3/Contents/MacOS/Both": MAC,
            "Mac.vst3/Contents/MacOS/Mac": MAC, "Old.vst/Contents/MacOS/Old": MAC, "Au.component/Contents/MacOS/Au": MAC, "Pt.aaxplugin/Contents/x64/Pt.aaxplugin": dll("x"),
            "Small.vst3/Contents/x86-win/Small.vst3": dll("GetPluginFactory", machine=0x14c),
            "Eq.lv2/manifest.ttl": b"", "Eq.lv2/eq.so": SO, "Presets.lv2/manifest.ttl": b"", "Win.lv2/manifest.ttl": b"", "Win.lv2/w.dll": dll("lv2_descriptor"),
            "VST3.vst3/Inner.vst3/Contents/x86_64-linux/Inner.so": SO, "__MACOSX/x.vst3": MAC,
        })
        plugins, skipped, _ = self.seen()
        self.assertEqual(plugins, {
            "Both.vst3": ("vst3", "linux", "windows"), "Eq.lv2": ("lv2", "linux"), "Presets.lv2": ("lv2", "linux"), "VST3.vst3/Inner.vst3": ("vst3", "linux")})
        self.assertEqual(skipped, {"Mac.vst3": "mac", "Old.vst": "mac", "Au.component": "mac", "Pt.aaxplugin": "aax", "Small.vst3": "32", "Win.lv2": "lv2"})

    def test_installers_are_named_and_other_programs_stay(self):
        self.fill({"a.dll": dll("VSTPluginMain"), "setup.exe": b"MZ" + b"\0" * 99 + b"Inno Setup Setup Data", "helper.exe": b"MZ" + b"\0" * 99, "x.msi": b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"})
        self.assertEqual(self.seen()[2], ["setup.exe", "x.msi"])
        self.assertEqual(ready.unwanted(self.root), ["setup.exe", "x.msi"])

    def places(self, system):
        return {(form, path.as_posix()) for form, top, behind in ready.layout(self.root, system) for path in ready.files(self.root, top, behind)}

    def test_what_is_next_to_a_plug_in_goes_along(self):
        self.fill({
            "Maker/Synth.dll": dll("VSTPluginMain"), "Maker/Synth.vst3": dll("GetPluginFactory"), "Maker/helper.dll": dll("x"), "Maker/Presets/één.fxp": b"1", "Maker/Mac.vst": MAC,
            "Other/readme.txt": b"", "Verb.vst3/Contents/x86_64-win/Verb.vst3": dll("GetPluginFactory"), "Verb.vst3/Contents/Resources/x.png": b""})
        near = {"Maker/helper.dll", "Maker/Presets/één.fxp"}
        self.assertEqual(self.places("windows"), {
            *(("vst", p) for p in {"Maker/Synth.dll", *near}), *(("vst3", p) for p in {"Maker/Synth.vst3", *near}),
            ("vst3", "Verb.vst3/Contents/x86_64-win/Verb.vst3"), ("vst3", "Verb.vst3/Contents/Resources/x.png")})
        self.assertEqual(self.places("linux"), set())

    def test_the_folders_of_a_linux_system(self):
        self.fill({
            "Diva/Diva.so": VST2, "Diva/Diva.data/a.txt": b"a", "Eq.vst3/Contents/x86_64-linux/Eq.so": SO, "Eq.vst3/Contents/moduleinfo.json": b"{}",
            "deep/One.lv2/manifest.ttl": b"", "deep/One.lv2/one.so": SO, "ladspa/amp.so": SO + b"\0ladspa_descriptor\0", "bare/File.vst3": SO, "win/W.dll": dll("VSTPluginMain")})
        ready.linux(self.root, self.out, "Mine")
        made = {p.relative_to(self.out / "lib").as_posix(): p for p in (self.out / "lib").rglob("*") if not p.is_dir()}
        self.assertEqual(set(made), {
            "vst/Mine/Diva/Diva.so", "vst/Mine/Diva/Diva.data/a.txt", "vst3/Mine/Eq.vst3/Contents/x86_64-linux/Eq.so", "vst3/Mine/Eq.vst3/Contents/moduleinfo.json",
            "lv2/One.lv2/manifest.ttl", "lv2/One.lv2/one.so", "ladspa/amp.so", "vst3/Mine/bare/File.vst3/Contents/x86_64-linux/File.so"})
        for name, path in made.items():
            self.assertEqual(path.is_symlink(), not name.endswith(".so"), name)
        self.assertTrue(os.access(made["ladspa/amp.so"], os.X_OK))
        self.assertEqual(made["vst/Mine/Diva/Diva.data/a.txt"].read_bytes(), b"a")

    def test_the_list_is_json(self):
        self.fill({"a.clap": SO})
        self.assertEqual(json.loads(json.dumps(ready.look(self.root)))["plugins"][0]["name"], "a")


if __name__ == "__main__":
    unittest.main()
