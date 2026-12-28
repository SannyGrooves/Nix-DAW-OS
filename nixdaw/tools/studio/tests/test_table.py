"""docs/incompatability-settings-table.md against the helpers in compat.py and the settings in rules.py.

Fails when a setting, a value or a clash is new and was not added to the research. Read the first part
of that page before you add a row: it says how the settings were compared.
"""
import re
import unittest
from pathlib import Path

import test_studio  # noqa: F401  (puts the tool on the path)
import building
import compat
import rules
from test_compat import CASES

TOOL = Path(__file__).resolve().parents[1]
TEXT = (TOOL.parents[1] / "docs" / "incompatability-settings-table.md").read_text(encoding="utf-8")
LEVEL = {"Blocks the build": "stop", "Doesn't work": "broken", "Works with limits": "advice", "Not verified": "advice"}
ROWS = [[cell.strip() for cell in line.strip("|").split(" | ")] for line in TEXT.splitlines() if line.startswith("| ")]
CLASHES = {row[0]: row for row in ROWS if re.fullmatch(r"[A-Z]{3}-\d\d", row[0])}


def word(value):
    return "on" if value is True else "off" if value is False else "empty" if value in ("", [], None) else str(value)


def values(rule):
    choices = getattr(rule, "choices", "a list")
    return choices if isinstance(choices, str) else ", ".join(map(word, choices))


def levels():
    """Every ID in compat.py with its levels."""
    source = (TOOL / "compat.py").read_text(encoding="utf-8")
    found = {code: set() for code in re.findall(r'"([A-Z]{3}-\d\d)"', source)}
    for code, level in re.findall(r'"([A-Z]{3}-\d\d)", "(\w+)"', source):
        found[code].add(level)
    return found


class Table(unittest.TestCase):
    def test_every_setting_is_in_the_research_with_its_values_and_default(self):
        found = {row[0].strip("`"): row for row in ROWS if len(row) == 4 and re.fullmatch(r"`[\w.]+`", row[0])}
        start = dict(rules.flatten(rules.START))
        wanted = {path: (values(rule), start[path]) for path, rule in rules.RULES.items()}
        wanted |= {f"building.{key}": (values(rule), building.DEFAULTS[key]) for key, rule in building.RULES.items()}
        self.assertEqual(set(found), set(wanted), "a new setting has to be compared with the others first")
        for path, (choices, default) in wanted.items():
            default = ", ".join(map(str, default)) if isinstance(default, list) and default else word(default)
            self.assertEqual(found[path][1:3], [choices, default], f"{path}: compare a new value with the other settings first")
            self.assertTrue(found[path][3], path)

    def test_every_ready_made_piece_is_in_the_research(self):
        line = next(line for line in TEXT.splitlines() if line.startswith("**Ready-made pieces**"))
        self.assertEqual(re.findall(r"`([\w-]+)`", line)[1:], [recipe["id"] for recipe in rules.RECIPES])

    def test_the_numbers_are_those_of_the_table(self):
        for words, number in {"Settings in `profile.json`": len(rules.RULES), "Ready-made pieces of your own NixOS settings": len(rules.RECIPES)}.items():
            self.assertIn(f"| {words} | {number} |", TEXT)
        self.assertIn(f"| Rows in the table | {len(CLASHES)}: ", TEXT)

    def test_each_row_has_a_helper_and_each_helper_a_row(self):
        self.assertEqual(set(CLASHES), set(levels()))

    def test_a_row_and_its_helper_say_the_same(self):
        codes = levels()
        codes.update({code: {case[1]} for code, case in CASES.items()})
        codes.update({code: {"advice" if state == "compiled" else "stop"} for state, (code, *_) in compat.WORDS.items()})
        for code, row in CLASHES.items():
            self.assertEqual({LEVEL[row[2]]}, codes[code], code)

    def test_each_row_is_complete(self):
        ids = re.findall(r"^\| ([A-Z]{3}-\d\d) \|", TEXT, re.M)
        self.assertEqual(len(ids), len(set(ids)), "an ID is there twice")
        for code, row in CLASHES.items():
            self.assertEqual(len(row), 6, code)
            for cell in row:
                self.assertGreater(len(cell), 3, code)

    def test_each_row_names_settings_that_exist(self):
        known = set(rules.RULES) | {path.rpartition(".")[0] for path in rules.RULES}
        for code, row in CLASHES.items():
            for name in re.findall(r"`([a-z]\w+\.[a-zA-Z.]+)`", row[1]):
                self.assertTrue(name in known or name.startswith(("boot.initrd", "hardware.xpadneo", "users.users", "services.")), f"{code}: {name}")

    def test_every_helper_that_changes_something_is_tested(self):
        """test_compat.py finds each clash, repairs it, looks at what stays, and undoes it."""
        elsewhere = {code for code, *_ in compat.WORDS.values()} | {"KRN-05"}  # NixOS has to answer first
        self.assertEqual(set(CLASHES) - elsewhere, set(CASES))


if __name__ == "__main__":
    unittest.main()
