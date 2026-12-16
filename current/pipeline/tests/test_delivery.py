"""Stage 05's shared reader, separate review evidence and optional export."""
import io
import json
import re
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from current.pipeline import diana, reading, runtime
from current.pipeline.common import digest, file_hash, load, write
from current.pipeline.tests.test_grammar import prepared
from current.pipeline.tests.test_polish_integration import review
from current.pipeline.tests.test_reading import fixture


SKILLS = Path(__file__).resolve().parents[2] / "skills"


class ReaderDeliveryTests(unittest.TestCase):
    def test_compile_delivers_only_json_to_read_and_still_audits_all_scopes(self):
        draft, inputs = prepared()
        inputs["structure"]["source_graph_sha256"] = digest(inputs["links"])
        inputs["structure"]["rank_review"] = review(inputs["links"]["nodes"], inputs["links"]["links"])
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            state = runtime.init(root)
            paths = {}
            for name, value in inputs.items():
                stage, filename = runtime.ARTIFACTS[name]
                paths[name] = root / filename
                write(paths[name], value)
                state["stages"][stage] = {"accepted": "synthetic"}
            write(root / "run.json", state)
            write(root / "draft.json", draft)
            # Only the synthetic upstream approvals are stubbed. Run the
            # actual compiler, validator, rank checks, audit and ledger.
            with patch.object(runtime, "require_inputs"):
                record = runtime.compile_run(root, "05", paths, root / "draft.json", SKILLS)
            directory = root / record["directory"]
            self.assertFalse((directory / "reader.html").exists())
            for name in ("paper.reading.json", "reading-evidence.json", "validation.json",
                         "structure-audit.json", "ranked-audit/scope-audit.json"):
                self.assertEqual(record["artifacts"][name], file_hash(directory / name))
            self.assertEqual(load(directory / "structure-audit.json")["input_sha256"],
                             record["artifacts"]["paper.reading.json"])
            views = [row["view"] for row in load(directory / "ranked-audit/scope-audit.json")["results"]]
            self.assertEqual({v["mode"] for v in views}, {"overview", "section", "focus"})
            self.assertEqual({v["focusId"] for v in views if v["mode"] == "focus"}, {"M1", "R1"})
            self.assertEqual(sum(v["mode"] == "section" for v in views), 4)

    def test_optional_export_preserves_legacy_map_and_evidence(self):
        with TemporaryDirectory() as tmp:
            directory = Path(tmp) / "historical"
            source = directory / "paper.reading.json"
            for name, data in reading.compile_stage(*fixture()).items():
                write(directory / name, data)
            (directory / "reader.html").write_text("prior standalone copy", encoding="utf-8")
            before = runtime._inventory(directory)
            output = directory.parent / "standalone" / "paper.html"
            capture = io.StringIO()
            with redirect_stdout(capture):
                self.assertEqual(diana.main(["export-html", "--data", str(source), "--output", str(output)]), 0)
            result = json.loads(capture.getvalue())
            self.assertEqual(result["reading_sha256"], before[source.name])
            self.assertEqual(result["reader_sha256"], file_hash(SKILLS / runtime.STAGES["05"] / "assets/reader.html"))
            self.assertEqual(result["sha256"], file_hash(output))
            payload = re.search(r'<script id="diana-preloaded-reading" type="application/json">(.*?)</script>',
                                output.read_text(encoding="utf-8"), re.DOTALL)[1]
            self.assertEqual(json.loads(payload), load(source))
            with self.assertRaisesRegex(ValueError, "new .html"):
                runtime.export_html(source, directory / "reader.html", SKILLS)
            self.assertEqual(runtime._inventory(directory), before)

    def test_invalid_map_cannot_create_an_export(self):
        with TemporaryDirectory() as tmp:
            source, output = Path(tmp) / "bad.json", Path(tmp) / "paper.html"
            write(source, {"format": "diana.reading-evidence"})
            with self.assertRaisesRegex(ValueError, "validate-reading"):
                runtime.export_html(source, output, SKILLS)
            self.assertFalse(output.exists())
