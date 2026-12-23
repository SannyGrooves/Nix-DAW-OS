import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import software_list as s  # noqa: E402

MIT, GPL = {"spdxId": "MIT"}, {"spdxId": "GPL-2.0-only"}


class SoftwareList(unittest.TestCase):
    def test_every_way_nixos_writes_a_licence(self):
        both = {"licenses": [MIT, GPL], "operator": "OR"}
        for given, text in ((None, ""), ("mit", "mit"), (MIT, "MIT"), ([MIT, GPL], "GPL-2.0-only AND MIT"), (both, "GPL-2.0-only OR MIT"),
                            ([both, {"shortName": "x"}], "(GPL-2.0-only OR MIT) AND x"),
                            ({"license": GPL, "exception": {"spdxId": "E"}}, "GPL-2.0-only WITH E")):
            self.assertEqual(s.licence_text(given), text)

    def test_names_in_the_store_are_matched_with_the_list(self):
        exact, loose = s.index(json.dumps({"packages": {
            "zlib": {"name": "zlib-1.3", "pname": "zlib", "meta": {"license": MIT, "homepage": "https://z"}},
            "rPackages.fc": {"name": "r-fc-1", "pname": "r-fc", "meta": {"license": GPL}}}}))

        def find(name):
            return s.look_up(name, exact, loose)

        self.assertEqual(find("zlib-1.3-lib"), ("zlib", "1.3", "MIT", "https://z"))
        self.assertEqual(find("zlib-1.4"), ("zlib", "1.4", "MIT", "https://z"))
        self.assertEqual(find("fc-1.0")[2], "NOT FOUND")
        self.assertIsNone(find("fc-00-nixos-cache.conf"))
        self.assertIsNone(find("unit-dbus.service"))
        self.assertEqual(find("selawik-1.01")[2], "OFL-1.1")


    def test_the_file_manager_that_is_not_in_nixpkgs_has_its_licence(self):
        self.assertEqual(s.look_up("rustyfiles-1.3.3", {}, {})[2], "MIT")

if __name__ == "__main__":
    unittest.main()
