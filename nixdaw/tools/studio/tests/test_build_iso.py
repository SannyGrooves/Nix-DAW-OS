"""scripts/build-iso.sh with a fake nix: what lands in the export folder."""
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[3] / "scripts" / "build-iso.sh"


class BuildScript(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        (root / "scripts").mkdir()
        shutil.copy(SCRIPT, root / "scripts")
        shutil.copytree(SCRIPT.parents[1] / "tools/studio", root / "tools/studio", ignore=shutil.ignore_patterns("tests", "__pycache__"))
        shutil.copytree(SCRIPT.parents[1] / "pkgs/plugin-installer", root / "pkgs/plugin-installer", ignore=shutil.ignore_patterns("__pycache__"))
        (root / "lib").mkdir(exist_ok=True)
        for name in ("looks.json", "bundles.json", "desktop-programs.json", "drivers.json", "recipes.json", "regions.json"):
            shutil.copy(SCRIPT.parents[1] / "lib" / name, root / "lib")
        (root / "profile.json").write_text('{"schema": 1}')
        self.bin, self.out, self.root = root / "bin", root / "out", root
        self.bin.mkdir()
        self.fake("nix", "mkdir -p result-iso/iso && printf 'an image' > result-iso/iso/demo-1.0.iso")

    def tearDown(self):
        self.tmp.cleanup()

    def fake(self, name, body):
        path = self.bin / name
        path.write_text(f"#!/usr/bin/env bash\n{body}\n")
        path.chmod(0o755)

    def build(self):
        env = {**os.environ, "PATH": f"{self.bin}:{os.environ['PATH']}", "GIT_CEILING_DIRECTORIES": str(self.root.parent)}
        return subprocess.run(["bash", str(self.root / "scripts/build-iso.sh"), str(self.out)], env=env, capture_output=True, text=True)

    def test_leaves_the_image_and_its_checksum(self):
        result = self.build()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(sorted(p.name for p in self.out.iterdir()), ["demo-1.0.iso", "demo-1.0.iso.sha256"])
        self.assertEqual(subprocess.run(["sha256sum", "-c", "demo-1.0.iso.sha256"], cwd=self.out, capture_output=True).returncode, 0)

    def test_a_copy_that_stops_half_way_leaves_nothing_behind(self):
        # Writes part of the file to its destination, then fails, as a full disk would.
        self.fake("cp", 'printf half > "${@: -1}"; exit 1')
        result = self.build()
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual([p.name for p in self.out.iterdir()], [])


if __name__ == "__main__":
    unittest.main()
