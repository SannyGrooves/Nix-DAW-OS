"""Importing icons and the theme settings."""
import io
import sys
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import icons  # noqa: E402
import rules  # noqa: E402

SVG = b'<svg xmlns="http://www.w3.org/2000/svg"/>'
PNG = icons.PNG + b"\0\0\0\rIHDR" + (64).to_bytes(4, "big") * 2 + b"\0" * 20
THEME = b"[Icon Theme]\nName=Pack\nInherits=Papirus,hicolor\nDirectories=48/apps\n\n[48/apps]\nSize=48\n"


def packed(files, links=()):
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as archive:
        for name, data in files.items():
            archive.writestr(name, data)
        for name, target in dict(links).items():
            entry = zipfile.ZipInfo(name)
            entry.create_system, entry.external_attr = 3, 0o120777 << 16
            archive.writestr(entry, target)
    out.seek(0)
    return out


class Icons(unittest.TestCase):
    def tidy(self, files, links=(), *rest):
        data, names, facts = icons.tidy(packed(files, links), *rest)
        archive = zipfile.ZipFile(io.BytesIO(data))
        found = {}
        for member in archive.infolist():
            link = (member.external_attr >> 16) & 0o170000 == 0o120000
            found[member.filename] = ("-> " + archive.read(member).decode()) if link else archive.read(member)
        return found, names, facts

    def test_an_icon_pack_keeps_its_folders_and_good_links(self):
        found, names, facts = self.tidy(
            {"My Pack/Pack dark/index.theme": THEME, "My Pack/Pack dark/48/apps/a.svg": SVG, "My Pack/Pack dark/48/apps/b.png": PNG,
             "My Pack/Pack dark/48/apps/virus.exe": b"MZ", "My Pack/README.md": b"x", "My Pack/Pack dark/48/apps/fake.svg": b"no picture" * 50},
            {"My Pack/Pack dark/48/apps/c.svg": "a.svg", "My Pack/Pack dark/48/apps/out.svg": "../../../../../etc/passwd", "My Pack/Pack dark/48@2x": "48"})
        self.assertEqual(names, ["Pack-dark"])
        self.assertEqual(set(found), {"Pack-dark/index.theme", "Pack-dark/48/apps/a.svg", "Pack-dark/48/apps/b.png", "Pack-dark/48/apps/c.svg", "Pack-dark/48@2x"})
        self.assertEqual((found["Pack-dark/48/apps/c.svg"], found["Pack-dark/48@2x"]), ("-> a.svg", "-> 48"))
        self.assertIn(b"Inherits=Papirus,daw-os-glass-dark,Fluent-dark,breeze-dark,breeze,hicolor", found["Pack-dark/index.theme"])
        self.assertEqual(facts, {"pictures": 4, "skipped": 2})

    def test_just_pictures_become_a_theme(self):
        found, names, _ = self.tidy({"folder.svg": SVG, "in here/My App.png": PNG, "x/.DS_Store": b"x"}, (), "Neon set!", False)
        self.assertEqual(names, ["Neon-set"])
        self.assertEqual(set(found), {"Neon-set/index.theme", "Neon-set/scalable/folder.svg", "Neon-set/64/My-App.png"})
        self.assertIn(b"Directories=scalable,64", found["Neon-set/index.theme"])
        self.assertIn(b"Inherits=daw-os-glass,Fluent", found["Neon-set/index.theme"])
        self.assertEqual(self.tidy({"folder.svg": SVG}, (), "daw-os")[1], ["My-Icons"])

    def test_nothing_gets_outside_its_folder(self):
        found, _, _ = self.tidy({"../../evil.svg": SVG, "/abs.svg": SVG, "..\\..\\win.svg": SVG, "good.svg": SVG})
        self.assertEqual(set(found), {"My-Icons/index.theme", "My-Icons/scalable/good.svg"})

    def test_the_same_picture_is_kept_once(self):
        found, _, _ = self.tidy({"a.svg": SVG, "b.svg": SVG})
        self.assertEqual(found["My-Icons/scalable/b.svg"], "-> a.svg")

    def test_wrong_files_are_refused(self):
        for source in (io.BytesIO(b"no zip"), packed({"a.txt": b"x"}), packed({"t/index.theme": THEME})):
            with self.assertRaises(rules.Refused):
                icons.tidy(source)

    def test_the_same_icons_give_the_same_checksum(self):
        files = {"a.svg": SVG, "b.png": PNG}
        self.assertEqual(icons.tidy(packed(files))[0], icons.tidy(packed(dict(reversed(files.items()))))[0])

    def test_the_built_in_sets_are_complete(self):
        folder = Path(icons.__file__).parents[2] / "pkgs/icons"
        for name in ("daw-os", "daw-os-glass"):
            for theme in (name, name + "-dark"):
                self.assertEqual(list(icons.samples(folder / f"{name}.zip", theme)), icons.SHOWN)


class Theme(unittest.TestCase):
    def problems(self, **theme):
        return rules.validate(rules.complete({"theme": theme}))

    def test_values(self):
        self.assertEqual(self.problems(colors=["1e1e2e"] * 16, font="Lato", cursor="Adwaita", panelSize="large", terminalOpacity=80), {})
        for strength in ("off", "subtle", "standard", "strong"):
            self.assertEqual(self.problems(glassEffect=strength), {})
        self.assertEqual(self.problems(glassEffect="strong", glassOptics=0, glassBlur=15), {})
        self.assertEqual(self.problems(glassEffect="strong", glassOptics=None, glassBlur=None), {})
        for name, value in [("colors", ["1e1e2e"] * 15), ("colors", ["#1e1e2e"] * 16), ("colors", ["1E1E2E"] * 16), ("font", "Comic"), ("mono", "Inter"),
                            ("cursor", "x"), ("fontSize", 99), ("terminalOpacity", 10), ("panelOpacity", 1), ("glassEffect", "on"), ("glassEffect", True), ("glassOptics", 301), ("glassOptics", "100"), ("glassBlur", 0), ("glassBlur", 16), ("panelFloating", "yes")]:
            self.assertEqual(list(self.problems(**{name: value})), ["theme." + name], (name, value))

    def test_every_scheme_is_whole_and_readable(self):
        for scheme in rules.LOOKS["schemes"]:
            self.assertIsNone(rules.colors(scheme["colors"]), scheme["name"])
            self.assertEqual(len(scheme["colors"]), 16)
            self.assertIn(scheme["mode"], ("dark", "light"))

    def test_imported_icons_need_a_file(self):
        self.assertEqual(list(rules.validate(rules.complete({"icons": {"set": "import"}}))), ["icons.set"])


if __name__ == "__main__":
    unittest.main()
