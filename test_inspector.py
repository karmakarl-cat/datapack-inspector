import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from datapack_inspector import inspect_pack


class InspectorTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.write("pack.mcmeta", {"pack": {"description": "Fixture", "min_format": [94, 1], "max_format": [94, 1]}})
        self.write("data/sample/function/init.mcfunction", "say Example\n")

    def write(self, name, content):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content if isinstance(content, str) else json.dumps(content), encoding="utf-8")

    def test_valid_local_and_optional_refs(self):
        self.write("data/minecraft/tags/function/load.json", {"values": [
            "sample:init", "dependency:init", {"id": "sample:optional", "required": False}
        ]})
        self.assertEqual(inspect_pack(self.root), [])
        result = subprocess.run([sys.executable, "-m", "datapack_inspector", str(self.root)], capture_output=True)
        self.assertEqual(result.returncode, 0)

    def test_missing_local_tag_and_function(self):
        self.write("data/minecraft/tags/function/load.json", {"values": ["sample:missing", "#sample:missing"]})
        report = "\n".join(inspect_pack(self.root))
        self.assertIn("missing local function sample:missing", report)
        self.assertIn("missing local tag sample:missing", report)

    def test_legacy_and_invalid_files(self):
        self.write("data/sample/recipes/item.json", {})
        self.write("data/sample/recipe/bad.json", '{"a": 1, "a": 2}')
        self.write("pack.mcmeta", {"pack": {"description": "Fixture", "min_format": 82, "max_format": 94}})
        report = "\n".join(inspect_pack(self.root))
        self.assertIn("singular directory name", report)
        self.assertIn("invalid JSON", report)
        self.assertIn("does not include 94.1", report)

    def test_tag_entries_are_validated(self):
        self.write("data/sample/tags/function/load.json", {"values": [
            {"id": "sample:init", "required": "false"}, "sample:../init",
        ]})
        report = "\n".join(inspect_pack(self.root))
        self.assertIn("malformed tag entry", report)
        self.assertIn("invalid resource identifier", report)
