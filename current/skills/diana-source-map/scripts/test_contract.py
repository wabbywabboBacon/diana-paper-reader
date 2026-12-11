#!/usr/bin/env python3
from __future__ import annotations

import importlib.util
import json
from pathlib import Path


HERE = Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location("diana_source_map", HERE / "diana_source_map.py")
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def block(text, bid="S01.P001"):
    return {
        "id": bid, "section_id": "S01", "kind": "paragraph", "order": 1,
        "pages": [1], "source_chunks": ["P01"], "text": text, "citations": [],
        "figure_refs": [], "table_refs": [], "supplement_refs": [], "uncertainty": None,
    }


def main():
    fixture_data = json.loads((HERE.parent / "references" / "citation-fixtures.json").read_text(encoding="utf-8"))
    refs = fixture_data["reference_index"]
    for index, case in enumerate(fixture_data["cases"], 1):
        if case["style"] == "figure":
            assert MODULE.explicit_figure_refs(case["text"]) == case["expected"]
        elif case["style"] in {"bracketed_numeric", "parenthetical_numeric", "author_year", "negative"}:
            candidates = MODULE.textual_candidates([block(case["text"], f"S01.P{index:03d}")], refs, 0)
            mapped = MODULE.unique(reference for candidate in candidates if candidate["status"] == "mapped"
                                   for reference in candidate["references"])
            assert mapped == case["expected"], (case["text"], mapped, case["expected"])
    assert MODULE.explicit_table_refs("Table 2a and Supplementary Table 4") == ["T02"]
    assert MODULE.parse_number_expression("1,3-5;8") == [1, 3, 4, 5, 8]

    assert MODULE.equation_fragment_paragraphs([
        block("(1)", "S01.P090"), block("0; otherwise", "S01.P091")
    ]) == ["S01.P090", "S01.P091"]
    equation = block("f(x) = x, if x > 0; 0, otherwise (1)", "S01.EQ001")
    equation["kind"] = "equation"
    assert MODULE.equation_fragment_paragraphs([equation]) == []
    assert MODULE.source_order_issues([
        block("Earlier", "S01.P100"), {**block("Backward", "S01.P101"), "pages": [1]}
    ]) == []
    ordered = [block("Later", "S01.P100"), {**block("Backward", "S01.P101"), "pages": [1]}]
    ordered[0]["pages"] = [3]
    assert MODULE.source_order_issues(ordered) == [{"block_id": "S01.P101", "page": 1, "previous_page": 3}]

    class Rect:
        width = 600
    class Page:
        rect = Rect()
    lines = {
        1: [{"x0": 40, "x1": 280, "spans": [{"font": "Body"}]}] * 3
           + [{"x0": 320, "x1": 560, "spans": [{"font": "Body"}]}] * 3,
        2: [],
    }
    preflight = MODULE.preflight_pdf(
        [Page(), Page()], {1: "x" * 500, 2: ""}, lines, {1: [{"figure": 1}]},
        [{"page": 1}], [{"page": 1}], [{"page": 1}], [2])
    assert preflight["primary_extractor"] == "pymupdf_native_spans"
    assert preflight["page_diagnostics"][0]["columns"] == 2
    assert preflight["selective_fallbacks"]["table_extraction"] == [1]
    assert preflight["selective_fallbacks"]["rendered_page_inspection"] == [1]
    assert preflight["selective_fallbacks"]["glyph_font_citation_probe"] == [1]
    assert preflight["selective_fallbacks"]["ocr"] == [2]

    fixture = json.loads((HERE.parent / "references" / "minimal-clean.source.json").read_text(encoding="utf-8"))
    fake_candidates = [{"status": "mapped", "block_id": "S01.P001", "references": ["REF001"]}]
    MODULE.validate_output(fixture, fake_candidates)
    print("DIANA_SOURCE_MAP_CONTRACT_PASS")


if __name__ == "__main__":
    main()
