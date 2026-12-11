"""Capture native pdf-inspector evidence into an immutable bundle.

This module is deliberately limited to capture.  It does not assemble prose,
build a source map, run OCR, or write layout notes.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import tempfile
from datetime import datetime, timezone
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from time import perf_counter
from typing import Any, Callable

try:
    import pdf_inspector as pi
except ImportError as exc:  # pragma: no cover - exercised by environment setup
    raise SystemExit(
        "Missing dependency: pdf-inspector. Install it or expose it on PYTHONPATH."
    ) from exc


ARTIFACT_NAMES = (
    "paper.pages.md",
    "paper.positioned.json",
    "paper.plain.txt",
    "paper.diagnostics.json",
    "bundle.json",
)
RAW_ARTIFACT_NAMES = ARTIFACT_NAMES[:-1]


class CaptureError(RuntimeError):
    """Raised when the requested bundle cannot be safely committed."""


def _jsonable(value: Any) -> Any:
    """Convert pdf-inspector result objects to JSON without losing fields."""
    if value is None or isinstance(value, (str, bool, int, float)):
        return value
    if isinstance(value, (list, tuple)):
        return [_jsonable(item) for item in value]
    if isinstance(value, dict):
        return {str(key): _jsonable(item) for key, item in value.items()}
    fields = {}
    for name in dir(value):
        if name.startswith("_"):
            continue
        try:
            item = getattr(value, name)
        except Exception:  # pragma: no cover - defensive for extension objects
            continue
        if callable(item):
            continue
        fields[name] = _jsonable(item)
    return fields


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _package_version() -> str | None:
    try:
        return version("pdf-inspector")
    except PackageNotFoundError:
        return None


def _error(stage: str, exc: BaseException) -> dict[str, str]:
    return {
        "stage": stage,
        "type": type(exc).__name__,
        "message": str(exc) or repr(exc),
    }


def _page_count(*results: Any) -> int:
    candidates: list[int] = []
    for result in results:
        if result is None:
            continue
        for name in ("page_count", "pages"):
            try:
                value = getattr(result, name)
            except Exception:
                continue
            if isinstance(value, int) and value >= 0:
                candidates.append(value)
            elif name == "pages" and isinstance(value, (list, tuple)):
                candidates.append(len(value))
    return max(candidates, default=0)


def _markdown_pages(result: Any) -> dict[int, dict[str, Any]]:
    if result is None:
        return {}
    pages = getattr(result, "pages", [])
    normalized: dict[int, dict[str, Any]] = {}
    for page_result in pages:
        # PageMarkdown.page is documented as 0-indexed.  Bundle markers use
        # the 1-indexed page convention shared by positioned text items.
        page_zero = int(getattr(page_result, "page"))
        page_one = page_zero + 1
        normalized[page_one] = {
            "markdown": str(getattr(page_result, "markdown", "") or ""),
            "needs_ocr": bool(getattr(page_result, "needs_ocr", False)),
            "ocr_reason": getattr(page_result, "ocr_reason", None),
        }
    return normalized


def _diagnostic_result(result: Any, page_index_base: int) -> dict[str, Any] | None:
    """Retain result metadata while excluding process_pdf's full Markdown."""
    if result is None:
        return None
    data = _jsonable(result)
    if not isinstance(data, dict):
        return {"page_index_base": page_index_base, "value": data}
    # process_pdf.markdown is a second whole-document reconstruction.  The
    # per-page Markdown artifact is the canonical capture stream; diagnostics
    # retain every process_pdf metadata field and explicitly omit only that
    # duplicate text payload.
    data.pop("markdown", None)
    data["page_index_base"] = page_index_base
    return data


def _pages_markdown(result: Any, total_pages: int) -> str:
    pages = _markdown_pages(result)
    if pages:
        total_pages = max(total_pages, max(pages))
    chunks = []
    for page_number in range(1, total_pages + 1):
        page = pages.get(page_number, {})
        chunks.append(
            f"<!-- Page {page_number} -->\n\n{page.get('markdown', '')}"
        )
    return "\n\n".join(chunks) + ("\n" if chunks else "")


def _write_json(path: Path, value: Any) -> None:
    path.write_text(
        json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def _commit_bundle(output_dir: Path, contents: dict[str, bytes]) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    protected = [output_dir / name for name in ARTIFACT_NAMES]
    existing = [path.name for path in protected if os.path.lexists(path)]
    if existing:
        raise FileExistsError(
            "Refusing to overwrite existing protected bundle files: "
            + ", ".join(existing)
        )

    staging = Path(tempfile.mkdtemp(prefix=".pdf-inspector-bundle-", dir=output_dir))
    try:
        for name, data in contents.items():
            (staging / name).write_bytes(data)
        # os.rename is non-replacing on Windows.  The preflight check above
        # gives a clear error before extraction, while this protects against a
        # destination appearing during the commit.
        for name in contents:
            os.rename(staging / name, output_dir / name)
    finally:
        shutil.rmtree(staging, ignore_errors=True)


def capture(pdf: Path, output_dir: Path) -> dict[str, Any]:
    """Capture native pdf-inspector outputs and return the saved manifest.

    All four extraction calls are native-only.  If one call fails, successful
    outputs are retained and the failure is recorded in diagnostics; no OCR or
    alternate extractor is invoked implicitly.
    """
    pdf = Path(pdf).expanduser().resolve()
    output_dir = Path(output_dir).expanduser().resolve()
    if not pdf.is_file() or pdf.stat().st_size == 0:
        raise CaptureError(f"Input is not a readable non-empty PDF: {pdf}")

    # Refuse before touching the input or invoking the extractor.  A rerun can
    # therefore never silently replace evidence from an earlier capture.
    output_dir.mkdir(parents=True, exist_ok=True)
    existing = [name for name in ARTIFACT_NAMES if os.path.lexists(output_dir / name)]
    if existing:
        raise FileExistsError(
            "Refusing to overwrite existing protected bundle files: "
            + ", ".join(existing)
        )

    started = perf_counter()
    input_sha256 = _sha256(pdf)
    errors: list[dict[str, str]] = []

    def run(stage: str, function: Callable[[str], Any]) -> Any:
        try:
            return function(str(pdf))
        except Exception as exc:  # retain all successful partial evidence
            errors.append(_error(stage, exc))
            return None

    detection = run("detect_pdf", pi.detect_pdf)
    pages_result = run("extract_pages_markdown", pi.extract_pages_markdown)
    positioned = run("extract_text_with_positions", pi.extract_text_with_positions)
    plain_text = run("extract_text", pi.extract_text)
    processed = run("process_pdf", pi.process_pdf)

    total_pages = _page_count(detection, processed, pages_result)
    page_map = _markdown_pages(pages_result)
    if page_map:
        total_pages = max(total_pages, max(page_map))
    if total_pages <= 0:
        raise CaptureError(
            "pdf-inspector returned no reliable positive page count; "
            "refusing to commit a bundle"
        )

    if plain_text is None:
        plain_text = ""
    if positioned is None:
        positioned = []

    # TextItem.page is documented as 1-indexed; preserve it and record that
    # convention explicitly beside the serialized raw items.
    positioned_payload = {
        "page_index_base": 1,
        "items": _jsonable(positioned),
        "note": (
            "Raw pdf-inspector positioned items. TextItem.page is 1-indexed; "
            "the API exposes no explicit baseline-shift flags."
        ),
    }
    markdown = _pages_markdown(pages_result, total_pages)
    elapsed = perf_counter() - started
    page_advisory = _jsonable(pages_result)
    if isinstance(page_advisory, dict):
        page_advisory["per_page_markdown_page_index_base"] = 0
        page_advisory["summary_page_index_base"] = 1
    detection_advisory = _diagnostic_result(detection, 1)
    process_advisory = _diagnostic_result(processed, 1)
    diagnostics = {
        "input_pdf": str(pdf),
        "input_sha256": input_sha256,
        "total_pdf_pages": total_pages,
        "pdf_inspector_version": _package_version(),
        "captured_at": datetime.now(timezone.utc).isoformat(),
        "elapsed_seconds": elapsed,
        "native_only": True,
        "ocr_performed": False,
        "extraction_errors": errors,
        "partial": bool(errors),
        "advisory": {
            "pdf": detection_advisory,
            "process_pdf": process_advisory,
            "layout": page_advisory,
            "ocr": {
                "performed": False,
                "pages_needing_ocr": [
                    page for page, item in sorted(page_map.items()) if item["needs_ocr"]
                ],
                "available_api": hasattr(pi, "process_pdf_with_ocr"),
            },
            "positioned_items": (
                "TextItem.page is 1-indexed; positioned items have no explicit "
                "baseline-shift flags."
            ),
        },
    }

    raw_contents = {
        "paper.pages.md": markdown.encode("utf-8"),
        "paper.positioned.json": (
            json.dumps(positioned_payload, ensure_ascii=False, indent=2) + "\n"
        ).encode("utf-8"),
        "paper.plain.txt": str(plain_text).encode("utf-8"),
        "paper.diagnostics.json": (
            json.dumps(diagnostics, ensure_ascii=False, indent=2) + "\n"
        ).encode("utf-8"),
    }
    file_hashes = {
        name: hashlib.sha256(data).hexdigest() for name, data in raw_contents.items()
    }
    manifest = {
        "input_pdf": str(pdf),
        "input_sha256": input_sha256,
        "total_pdf_pages": total_pages,
        "partial": bool(errors),
        "files": file_hashes,
    }
    contents = {
        **raw_contents,
        "bundle.json": (
            json.dumps(manifest, ensure_ascii=False, indent=2) + "\n"
        ).encode("utf-8"),
    }
    _commit_bundle(output_dir, contents)
    return manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args(argv)
    manifest = capture(args.pdf, args.output_dir)
    print(json.dumps(manifest, ensure_ascii=False))
    diagnostics = json.loads(
        (Path(args.output_dir).resolve() / "paper.diagnostics.json").read_text(
            encoding="utf-8"
        )
    )
    return 2 if diagnostics.get("partial") else 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
