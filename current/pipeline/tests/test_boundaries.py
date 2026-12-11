from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from current.pipeline.common import load, relative_output
from current.pipeline.links import validate_graph


class BoundaryTests(unittest.TestCase):
    def test_selected_skill_root_supplies_the_validator(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            script = root / "diana-paper-links/scripts/validate_links.py"
            script.parent.mkdir(parents=True)
            script.write_text('def validate(graph, semantic, packets, root):\n'
                              '    return {"status": "PASS", "selected": graph["marker"]}\n', encoding="utf-8")
            result = validate_graph({"marker": "chosen rules"}, {}, root, root, skills=root)
            self.assertEqual(result, {"status": "PASS", "selected": "chosen rules"})

    def test_ambiguous_and_nonfinite_json_are_rejected(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "input.json"
            for content, error in [('{"id": "F1", "id": "F2"}', "duplicate JSON key"),
                                   ('{"value": NaN}', "non-finite JSON value")]:
                path.write_text(content, encoding="utf-8")
                with self.assertRaisesRegex(ValueError, error):
                    load(path)

    def test_output_path_cannot_escape_revision(self):
        with TemporaryDirectory() as folder:
            with self.assertRaisesRegex(ValueError, "inside its revision"):
                relative_output(folder, "../escape.json")
            self.assertEqual(relative_output(folder, "packets/P1.json"), Path(folder).resolve() / "packets/P1.json")


if __name__ == "__main__":
    unittest.main()
