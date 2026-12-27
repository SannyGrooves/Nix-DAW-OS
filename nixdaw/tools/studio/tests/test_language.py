"""The Dutch texts of the page, static/nl.json."""
import html.parser
import json
import pathlib
import re
import sys
import unittest

HERE = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
import rules  # noqa: E402

WORDS = json.loads((HERE / "static" / "nl.json").read_text(encoding="utf-8"))
KNOWN = {*WORDS["same"], *WORDS["texts"]}


class Texts(html.parser.HTMLParser):
    """Every text a person can read in the page before its script runs."""
    SKIP = ("style", "script", "title", "code", "pre", "textarea")

    def __init__(self):
        super().__init__()
        self.found, self.inside = [], []

    def add(self, text):
        text = " ".join((text or "").split())
        if re.search("[A-Za-z]{2}", text) and not set(self.inside) & set(self.SKIP):
            self.found.append(text)

    def handle_starttag(self, tag, attributes):
        for name, value in attributes:
            if name in ("placeholder", "aria-label", "title", "alt"):
                self.add(value)
        if tag in self.SKIP:
            self.inside.append(tag)

    def handle_endtag(self, tag):
        if tag in self.inside:
            self.inside.remove(tag)

    def handle_data(self, data):
        self.add(data)


def translated(text):
    """As inDutch() in the page: the whole text, or sentence by sentence, as many at once as the list has."""
    if text in KNOWN or f"{text}." in KNOWN:
        return True
    parts = re.split(r"(?<=[.:?!;])\s", text)
    return any(" ".join(parts[:end]) in KNOWN and translated(" ".join(parts[end:])) for end in range(1, len(parts)))


class Dutch(unittest.TestCase):
    def missing(self, texts):
        self.assertEqual([text for text in texts if not translated(text)], [], "add these to static/nl.json, or to its list \"same\"")

    def test_every_text_of_the_page_is_there(self):
        page = Texts()
        page.feed((HERE / "static" / "index.html").read_text(encoding="utf-8"))
        self.assertGreater(len(page.found), 500)
        self.missing(page.found)

    def test_recipes_are_there(self):
        self.missing([recipe[part] for recipe in rules.RECIPES for part in ("group", "title", "text", "care") if recipe.get(part)
                      and not (part == "title" and recipe["title"] in ("Hyprland", "niri", "Sway", "labwc", "AppArmor"))])

    def test_fixed_messages_of_the_rules_are_there(self):
        errors = rules.validate({**rules.DEFAULTS, "desktop": "plasma", "theme": {**rules.DEFAULTS["theme"], "macStyle": "tahoe"}})
        self.missing(errors.values())

    def test_a_pattern_keeps_its_names_and_numbers(self):
        for english, dutch in WORDS["patterns"].items():
            self.assertEqual(sorted(re.findall(r"\{\d\}", english)), sorted(re.findall(r"\{\d\}", dutch)), english)
            self.assertIn("{1}", english)

    def test_nothing_is_listed_twice(self):
        self.assertEqual(set(WORDS["same"]) & set(WORDS["texts"]), set())


if __name__ == "__main__":
    unittest.main()
