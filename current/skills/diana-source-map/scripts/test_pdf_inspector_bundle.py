#!/usr/bin/env python3
"""Focused tests for the native pdf-inspector evidence bundle."""

from __future__ import annotations

import base64
import hashlib
import json
import sys
import tempfile
from pathlib import Path

import fitz

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import pdf_inspector_bundle as bundle  # noqa: E402
from pdf_inspector_bundle import capture  # noqa: E402


PNG_1X1 = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk"
    "YAAAAAYAAjCB0C8AAAAASUVORK5CYII="
)
EXPECTED_RAW = {
    "paper.pages.md",
    "paper.positioned.json",
    "paper.plain.txt",
    "paper.diagnostics.json",
}


def _hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _generated_pdf(path: Path) -> None:
    doc = fitz.open()
    first = doc.new_page()
    first.insert_text((72, 72), "Native page one")
    second = doc.new_page()
    second.insert_image(fitz.Rect(72, 72, 144, 144), stream=PNG_1X1)
    doc.save(path)
    doc.close()


def _assert_bundle(pdf: Path, output: Path, expected_pages: int) -> None:
    manifest = capture(pdf, output)
    assert manifest["input_pdf"] == str(pdf.resolve())
    assert manifest["total_pdf_pages"] == expected_pages
    assert manifest["partial"] is False
    assert set(manifest["files"]) == EXPECTED_RAW
    assert set(path.name for path in output.iterdir()) == EXPECTED_RAW | {"bundle.json"}
    assert all(_hash(output / name) == digest for name, digest in manifest["files"].items())

    markdown = (output / "paper.pages.md").read_text(encoding="utf-8")
    for page in range(1, expected_pages + 1):
        assert f"<!-- Page {page} -->" in markdown
    positioned = json.loads((output / "paper.positioned.json").read_text(encoding="utf-8"))
    assert positioned["page_index_base"] == 1
    assert "baseline-shift" in positioned["note"]
    diagnostics = json.loads(
        (output / "paper.diagnostics.json").read_text(encoding="utf-8")
    )
    assert diagnostics["ocr_performed"] is False
    assert diagnostics["native_only"] is True
    assert diagnostics["captured_at"].endswith("+00:00")
    assert diagnostics["pdf_inspector_version"]
    assert diagnostics["input_sha256"] == manifest["input_sha256"]
    assert diagnostics["elapsed_seconds"] >= 0
    assert diagnostics["advisory"]["ocr"]["performed"] is False
    process = diagnostics["advisory"]["process_pdf"]
    assert process["page_index_base"] == 1
    assert process["page_count"] == expected_pages
    assert "pdf_type" in process
    assert "pages_with_tables" in process
    assert "pages_with_columns" in process
    assert "pages_needing_ocr" in process
    assert "markdown" not in process

    before = {name: _hash(output / name) for name in EXPECTED_RAW | {"bundle.json"}}
    try:
        capture(pdf, output)
    except FileExistsError:
        pass
    else:  # pragma: no cover - assertion gives a clearer failure
        raise AssertionError("capture unexpectedly overwrote protected files")
    assert before == {name: _hash(output / name) for name in before}


def _assert_partial_and_page_count_guards(pdf: Path, root: Path) -> None:
    original_extract_text = bundle.pi.extract_text
    bundle.pi.extract_text = lambda _path: (_ for _ in ()).throw(
        RuntimeError("synthetic plain failure")
    )
    try:
        manifest = capture(pdf, root / "partial-bundle")
    finally:
        bundle.pi.extract_text = original_extract_text
    assert manifest["partial"] is True
    diagnostics = json.loads(
        (root / "partial-bundle" / "paper.diagnostics.json").read_text(
            encoding="utf-8"
        )
    )
    assert diagnostics["partial"] is True
    assert diagnostics["extraction_errors"][0]["stage"] == "extract_text"

    names = (
        "detect_pdf",
        "extract_pages_markdown",
        "extract_text_with_positions",
        "extract_text",
        "process_pdf",
    )
    originals = {name: getattr(bundle.pi, name) for name in names}
    for name in names:
        setattr(bundle.pi, name, lambda _path: None)
    empty_output = root / "no-page-count"
    try:
        try:
            capture(pdf, empty_output)
        except bundle.CaptureError as exc:
            assert "positive page count" in str(exc)
        else:  # pragma: no cover - assertion gives a clearer failure
            raise AssertionError("capture accepted a bundle with no page count")
    finally:
        for name, function in originals.items():
            setattr(bundle.pi, name, function)
    assert not any(empty_output.iterdir())


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="pdf-inspector-bundle-test-") as temp:
        root = Path(temp)
        generated = root / "generated.pdf"
        _generated_pdf(generated)
        _assert_bundle(generated, root / "generated-bundle", 2)
        _assert_partial_and_page_count_guards(generated, root)

        fixture = HERE.parents[3] / "formal-skill-build" / "image-only-fixture.pdf"
        if fixture.is_file():
            _assert_bundle(fixture, root / "fixture-bundle", 1)

    print("PDF_INSPECTOR_BUNDLE_PASS")


if __name__ == "__main__":
    main()
