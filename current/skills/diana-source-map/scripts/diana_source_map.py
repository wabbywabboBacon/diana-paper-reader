#!/usr/bin/env python3
"""Diana Stage 01 evidence capture and review CLI; legacy extraction utilities are opt-in."""

from __future__ import annotations

import argparse
import copy
import html
import json
import os
import re
import statistics
import sys
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

try:
    import fitz
except ImportError as exc:  # pragma: no cover - environment diagnostic
    fitz = None  # Optional native-layout fallback; capture uses pdf-inspector.


SCHEMA = Path(__file__).resolve().parents[1] / "references" / "source-map.schema.json"
SECTION_ALIASES = {
    "abstract": "Abstract", "introduction": "Introduction", "background": "Background",
    "results": "Results", "discussion": "Discussion", "conclusion": "Conclusion",
    "conclusions": "Conclusions", "methods": "Methods", "materials and methods": "Materials and Methods",
    "materials & methods": "Materials & Methods",
    "data availability": "Data availability", "code availability": "Code availability",
    "data and code statement": "Data and code statement",
    "references": "References", "bibliography": "References", "acknowledgements": "Acknowledgements",
    "acknowledgments": "Acknowledgements", "author contributions": "Author contributions",
    "credit authorship contribution statement": "CRediT authorship contribution statement",
    "declaration of competing interest": "Declaration of competing interest",
    "appendix a. supplementary data": "Supplementary data",
    "competing interests": "Competing interests", "additional information": "Additional information",
}
BACK_MATTER = {"Acknowledgements", "Author contributions", "Competing interests", "Additional information"}
FIGURE_MENTION_RE = re.compile(
    r"(?<!\w)(?P<supplementary>(?:Supplementary|Extended\s+Data)\s+)?"
    r"(?P<label>Figs?\.|Figures?)\s*"
    r"(?P<series>\d+[A-Za-z]?(?:\s*(?:[-\u2013\u2014]|,\s*(?:and\s+)?|\s+(?:and|&)\s+)\s*\d+[A-Za-z]?)*)",
    re.IGNORECASE,
)
TABLE_MENTION_RE = re.compile(
    r"(?<!\w)(?P<supplementary>(?:Supplementary|Extended\s+Data)\s+)?Table\s*(?P<number>\d+)(?P<panel>[A-Za-z])?\b",
    re.IGNORECASE,
)
NUMERIC_CONTENT = r"\d{1,4}(?:\s*[-\u2013\u2014]\s*\d{1,4})?(?:\s*[,;]\s*\d{1,4}(?:\s*[-\u2013\u2014]\s*\d{1,4})?)*"
BRACKET_RE = re.compile(rf"\[(?P<value>{NUMERIC_CONTENT})\]")
PAREN_NUMERIC_RE = re.compile(rf"\((?P<value>{NUMERIC_CONTENT})\)")
EXPLICIT_REF_RE = re.compile(r"\brefs?\.\s*(?P<value>\d{1,4}(?:\s*[-\u2013\u2014,;]\s*\d{1,4})*)", re.I)
AUTHOR_PAREN_RE = re.compile(
    r"(?P<authors>(?:"
    r"(?:(?:van|von|der|de|di|da|del|della|la|le)\s+)*"
    r"[A-Z\u00c0-\u00d6\u00d8-\u00de][\w'~\-]*"
    r"(?:\s+(?:(?:van|von|der|de|di|da|del|della|la|le)|[A-Z\u00c0-\u00d6\u00d8-\u00de][\w'~\-]*)){0,5}"
    r"\s+et\s+al\.|"
    r"(?:(?:van|von|der|de|di|da|del|della|la|le)\s+)*"
    r"[A-Z\u00c0-\u00d6\u00d8-\u00de][\w'~\-]*))\s*"
    r"\((?P<year>(?:18|19|20)\d{2}[a-z]?)\)",
)
AUTHOR_GROUP_RE = re.compile(
    r"\((?P<group>[A-Z][A-Za-z'\-]+(?:\s+et\s+al\.)?(?:\s*(?:,|&|and)\s*[A-Z][A-Za-z'\-]+)?"
    r"\s*,?\s*(?:18|19|20)\d{2}[a-z]?(?:\s*;\s*[A-Z][A-Za-z'\-]+(?:\s+et\s+al\.)?"
    r"(?:\s*(?:,|&|and)\s*[A-Z][A-Za-z'\-]+)?\s*,?\s*(?:18|19|20)\d{2}[a-z]?)*?)\)"
)
PAREN_AUTHOR_GROUP_RE = re.compile(r"\((?P<group>[^()]{3,500})\)")
AUTHOR_YEAR_SEGMENT_RE = re.compile(
    r"^(?P<authors>[^,;()]{1,120}?)\s*,?\s*"
    r"(?P<years>(?:18|19|20)\d{2}[a-z]?(?:\s*,\s*(?:(?:18|19|20)\d{2})?[a-z]?)*?)$",
    re.I,
)


def norm(text: str) -> str:
    text = unicodedata.normalize("NFKC", html.unescape(text))
    # PDF text layers sometimes contain C0 controls in place of accented glyphs.
    # They are transport noise, not source characters, and break some JSON readers.
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", text)
    return re.sub(r"\s+", " ", text).strip()


def canonical_section_title(text: str):
    value = re.sub(r"^\s*(?:\d+(?:\.\d+)*|[A-Z])\.?\s+", "", norm(text)).casefold()
    return SECTION_ALIASES.get(value)


def unique(values):
    return list(dict.fromkeys(values))


def normalize_author_name(value: str) -> str:
    """Normalize one complete author name without partial or fuzzy matching."""
    value = unicodedata.normalize("NFKD", html.unescape(value))
    value = "".join(char for char in value if not unicodedata.combining(char))
    value = value.replace("\u2019", "'").replace("\u2018", "'")
    value = re.sub(r"[\u2010-\u2015]", "-", value)
    value = re.sub(r"\s*-\s*", "-", value)
    value = re.sub(r"\s+", " ", value).strip(" .,")
    return value.casefold()


def citation_primary_author(authors: str):
    """Return the complete first cited author phrase, including particles."""
    authors = norm(authors)
    authors = re.sub(r"^(?:e\.g\.|i\.e\.|see|cf\.)\s*", "", authors, flags=re.I)
    authors = re.sub(r"\s+et\s+al\.?$", "", authors, flags=re.I)
    authors = re.split(r"\s+(?:and|&)\s+", authors, maxsplit=1, flags=re.I)[0]
    authors = authors.strip(" .,")
    if not authors or re.search(r"\d", authors):
        return None
    return authors


def slugify(value: str) -> str:
    value = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "_", value).strip("_") or "paper"


def explicit_figure_refs(text: str) -> list[str]:
    refs = []
    for match in FIGURE_MENTION_RE.finditer(text):
        if match.group("supplementary"):
            continue
        series = match.group("series")
        first = re.match(r"\d+", series)
        if not first:
            continue
        previous = int(first.group(0))
        refs.append(f"F{previous:02d}")
        tail = series[first.end():]
        for item in re.finditer(
                r"(?P<separator>[-\u2013\u2014]|,\s*(?:and\s+)?|\s+(?:and|&)\s+)\s*"
                r"(?P<number>\d+)(?P<panel>[A-Za-z])?",
                tail, re.IGNORECASE):
            number = int(item.group("number"))
            if re.fullmatch(r"[-\u2013\u2014]", item.group("separator").strip()) and 0 < number - previous <= 100:
                refs.extend(f"F{value:02d}" for value in range(previous + 1, number + 1))
            else:
                refs.append(f"F{number:02d}")
            previous = number
    return unique(refs)


def explicit_table_refs(text: str) -> list[str]:
    return unique(
        f"T{int(m.group('number')):02d}" for m in TABLE_MENTION_RE.finditer(text)
        if not m.group("supplementary")
    )


def atomic_write_json(path: Path, value):
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(temporary, path)


def relationship_families(style: str) -> set[str]:
    families = {"explicit_prose"}
    if style in {"author_year", "mixed"}:
        families.add("author_year")
    if style in {"bracketed_numeric", "mixed"}:
        families.add("bracketed_numeric")
    if style in {"parenthetical_numeric", "mixed"}:
        families.add("parenthetical_numeric")
    return families


def parse_number_expression(text: str) -> list[int]:
    result = []
    for part in re.split(r"\s*[,;]\s*", text):
        nums = [int(x) for x in re.findall(r"\d{1,4}", part)]
        if len(nums) == 2 and re.search(r"[-\u2013\u2014]", part) and 0 < nums[1] - nums[0] <= 250:
            result.extend(range(nums[0], nums[1] + 1))
        elif nums:
            result.append(nums[0])
    return unique(result)


def page_native_text(page) -> str:
    return norm(page.get_text("text"))


def read_ocr_sidecar(path: Path | None, total_pages: int) -> dict[int, str]:
    if path is None:
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    pages = data.get("pages") if isinstance(data, dict) else None
    if not isinstance(pages, list):
        raise ValueError("OCR sidecar must contain a pages array")
    result = {}
    for item in pages:
        if not isinstance(item, dict) or not isinstance(item.get("page"), int) or not isinstance(item.get("text"), str):
            raise ValueError("Each OCR page must contain integer page and string text")
        if not 1 <= item["page"] <= total_pages or not item["text"].strip():
            raise ValueError(f"Invalid OCR page record: {item.get('page')}")
        # Preserve paragraph boundaries for OCR reconstruction while
        # normalizing whitespace inside each extracted line.
        paragraphs = []
        for paragraph in re.split(r"\n\s*\n+", item["text"]):
            cleaned = norm(paragraph)
            if cleaned:
                paragraphs.append(cleaned)
        result[item["page"]] = "\n\n".join(paragraphs)
    return result


def apply_review_repairs(raw, path: Path | None):
    if path is None:
        return raw, [], []
    data = json.loads(path.read_text(encoding="utf-8"))
    replacements = data.get("replacements") if isinstance(data, dict) else None
    if not isinstance(replacements, list):
        raise ValueError("Repair manifest must contain a replacements array")
    applied = []
    warnings = []
    for item in replacements:
        if (not isinstance(item, dict) or not isinstance(item.get("old"), str)
                or not isinstance(item.get("new"), str) or not item["old"] or item["old"] == item["new"]):
            raise ValueError("Each repair requires distinct non-empty old and new strings")
        count = sum(block["text"].count(item["old"]) for block in raw)
        if not count:
            warnings.append(f"Review repair did not match extracted text: {item['old']!r}")
            continue
        for block in raw:
            block["text"] = block["text"].replace(item["old"], item["new"])
        applied.append({"old": item["old"], "new": item["new"], "reason": item.get("reason"), "count": count})
    return raw, applied, warnings


def detect_extraction(doc, ocr_pages: dict[int, str]):
    native = {i: page_native_text(p) for i, p in enumerate(doc, 1)}
    usable = {p for p, text in native.items() if len(text) >= 80}
    if ocr_pages and usable:
        mode = "hybrid"
    elif ocr_pages:
        mode = "ocr"
    else:
        mode = "native_text"
    missing = [p for p in range(1, len(doc) + 1) if p not in usable and p not in ocr_pages]
    return mode, native, missing


def preflight_pdf(doc, native_text, pages, captions, tables, equations, superscripts, missing_pages):
    """Summarize deterministic extraction risks and selective fallbacks.

    PyMuPDF remains the source of truth. This function records where a second
    extractor or rendered-page inspection may add evidence; it does not run a
    redundant full-document extraction.
    """
    diagnostics = []
    fallback_pages = defaultdict(set)
    for pn, page in enumerate(doc, 1):
        lines = pages.get(pn, [])
        page_width = page.rect.width
        left = sum(line["x0"] < page_width / 2 for line in lines)
        right = sum(line["x0"] >= page_width / 2 for line in lines)
        columns = 2 if left >= 3 and right >= 3 else 1
        font_names = sorted({span.get("font") for line in lines for span in line["spans"] if span.get("font")})
        page_tables = [item for item in tables if item["page"] == pn]
        page_equations = [item for item in equations if item["page"] == pn]
        page_superscripts = [item for item in superscripts if item["page"] == pn]
        reasons = []
        if pn in missing_pages:
            reasons.append("missing_usable_text")
            fallback_pages["ocr"].add(pn)
        if columns == 2:
            reasons.append("multi_column_layout")
        if page_tables:
            reasons.append("table_region")
            fallback_pages["table_extraction"].add(pn)
        if page_equations:
            reasons.append("equation_region")
            fallback_pages["rendered_page_inspection"].add(pn)
        if page_superscripts:
            reasons.append("raised_glyph_candidates")
            fallback_pages["glyph_font_citation_probe"].add(pn)
        # Very sparse native text on a non-empty-looking page and unusually
        # wide lines are concrete reasons to compare a layout extractor.
        if 0 < len(native_text.get(pn, "")) < 250:
            reasons.append("sparse_native_text")
            fallback_pages["layout_text_comparison"].add(pn)
        if any(line["x1"] - line["x0"] > page_width * .88 for line in lines) and columns == 2:
            reasons.append("wide_cross_column_line")
            fallback_pages["layout_text_comparison"].add(pn)
        diagnostics.append({
            "page": pn, "native_characters": len(native_text.get(pn, "")),
            "line_count": len(lines), "columns": columns, "fonts": font_names,
            "figure_regions": len(captions.get(pn, [])), "table_regions": len(page_tables),
            "equation_regions": len(page_equations), "raised_glyph_candidates": len(page_superscripts),
            "review_reasons": unique(reasons),
        })
    return {
        "primary_extractor": "pymupdf_native_spans",
        "page_diagnostics": diagnostics,
        "selective_fallbacks": {name: sorted(values) for name, values in fallback_pages.items()},
        "fallback_policy": "Run secondary extraction or rendering only for listed pages and concrete review risks.",
    }


def extract_native_lines(doc):
    pages = {}
    size_counts = Counter()
    for pn, page in enumerate(doc, 1):
        items = []
        for bi, block in enumerate(page.get_text("dict").get("blocks", [])):
            for li, line in enumerate(block.get("lines", [])):
                # Preserve whitespace-only spans: some PDFs encode every word
                # separator as its own span. Dropping them fuses source words.
                spans = [dict(span) for span in line.get("spans", [])]
                if not spans or not "".join(span.get("text", "") for span in spans).strip():
                    continue
                text = "".join(span["text"] for span in spans)
                x0, y0, x1, y1 = line["bbox"]
                for span in spans:
                    if re.search(r"[A-Za-z]", span["text"]) and 5 <= span["size"] <= 14:
                        size_counts[round(span["size"], 2)] += len(span["text"])
                items.append({"page": pn, "block": bi, "line": li, "x0": x0, "y0": y0,
                              "x1": x1, "y1": y1, "text": text, "spans": spans})
        pages[pn] = merge_baselines(items, page.rect.width)
    body_size = size_counts.most_common(1)[0][0] if size_counts else 10.0
    return pages, body_size


def merge_baselines(items, page_width):
    merged = []
    split = page_width / 2
    for right in (False, True):
        column = sorted([x for x in items if (x["x0"] >= split) == right], key=lambda x: (x["y0"], x["x0"]))
        groups = []
        for item in column:
            if groups and abs(groups[-1][0]["y0"] - item["y0"]) <= 1.3:
                groups[-1].append(item)
            else:
                groups.append([item])
        for group in groups:
            group.sort(key=lambda x: x["x0"])
            spans = [s for item in group for s in item["spans"]]
            merged.append({
                "page": group[0]["page"], "block": group[0]["block"], "line": group[0]["line"],
                "x0": min(x["x0"] for x in group), "y0": min(x["y0"] for x in group),
                "x1": max(x["x1"] for x in group), "y1": max(x["y1"] for x in group),
                "text": " ".join(x["text"] for x in group), "spans": spans,
                "source_blocks": sorted({x["block"] for x in group}),
            })
    return merged


def detect_caption_regions(doc):
    regions = {}
    for pn, page in enumerate(doc, 1):
        blocks = []
        for bi, block in enumerate(page.get_text("dict").get("blocks", [])):
            lines = block.get("lines", [])
            if not lines:
                continue
            text = norm(" ".join("".join(s["text"] for s in line.get("spans", [])) for line in lines))
            blocks.append({"block": bi, "bbox": block["bbox"], "text": text})
        for start in [b for b in blocks if re.match(r"^Fig\.\s*\d+(?:\s*[|.]|\s+[A-Z])", b["text"], re.I)]:
            number = int(re.match(r"^Fig\.\s*(\d+)", start["text"], re.I).group(1))
            x0, y0, x1, y1 = start["bbox"]
            # Captions may be split across adjacent blocks, but unrelated
            # columns/plots at the same vertical level are not caption prose.
            members = [b for b in blocks if b["block"] == start["block"] or
                       (b["bbox"][1] <= y1 + 16 and b["bbox"][3] >= y0 - 2
                        and max(b["bbox"][0], x0) < min(b["bbox"][2], x1))]
            regions.setdefault(pn, []).append({"figure": number, "y0": min(b["bbox"][1] for b in members),
                                               "y1": max(b["bbox"][3] for b in members),
                                               "blocks": sorted({b["block"] for b in members})})
    return regions


def detect_table_regions(doc):
    regions = []
    for pn, page in enumerate(doc, 1):
        page_blocks = []
        for bi, block in enumerate(page.get_text("dict").get("blocks", [])):
            lines = block.get("lines", [])
            if not lines:
                continue
            text = norm(" ".join("".join(s["text"] for s in line.get("spans", [])) for line in lines))
            page_blocks.append({"block": bi, "bbox": block["bbox"], "text": text})
        starts = []
        for entry in page_blocks:
            bi = entry["block"]; text = entry["text"]
            match = re.search(r"(?<!Supplementary\s)\bTable\s*(\d+)\b", text, re.I)
            if not match:
                continue
            # A real table caption names/describes the table; prose such as
            # "see Table 2" must not become an object.
            prefix = text[:match.start()].strip()
            suffix = text[match.end():].strip(" .:|")
            if prefix and not re.fullmatch(r"(?:see|in|from)", prefix, re.I):
                continue
            if len(suffix) < 12:
                continue
            starts.append({"table": int(match.group(1)), "page": pn, "block": bi,
                           "text": text, "bbox": entry["bbox"]})
        starts.sort(key=lambda item: item["bbox"][1])
        for index, start in enumerate(starts):
            x0, y0, x1, _ = start["bbox"]
            next_y = starts[index + 1]["bbox"][1] if index + 1 < len(starts) else page.rect.height - 45
            narrative_y = min((entry["bbox"][1] for entry in page_blocks
                               if entry["bbox"][1] > y0 and entry["bbox"][1] < next_y
                               and entry["block"] != start["block"] and len(entry["text"]) > 300
                               and entry["bbox"][0] <= x0 + 1), default=next_y)
            end_y = min(next_y, narrative_y)
            members = [entry for entry in page_blocks
                       if entry["bbox"][1] >= y0 - 2 and entry["bbox"][3] <= end_y + 2
                       and max(entry["bbox"][0], x0) < min(entry["bbox"][2], x1)]
            data = [entry["text"] for entry in members if entry["block"] != start["block"]]
            regions.append({**start, "blocks": [entry["block"] for entry in members],
                            "data_text": join_lines(data) if data else None,
                            "bbox": (x0, y0, x1, max(entry["bbox"][3] for entry in members))})
    return regions


def detect_equation_regions(doc):
    """Collect display equations from the native PDF block geometry.

    A numbered equation may span several adjacent text blocks. All overlapping
    mathematical fragments are retained together without interpreting symbols.
    """
    regions = []
    for pn, page in enumerate(doc, 1):
        page_blocks = []
        for bi, block in enumerate(page.get_text("dict").get("blocks", [])):
            lines = block.get("lines", [])
            if not lines:
                continue
            text = norm(" ".join("".join(span.get("text", "") for span in line.get("spans", []))
                                 for line in lines))
            page_blocks.append({"block": bi, "bbox": block["bbox"], "text": text})
        for anchor in page_blocks:
            numbers = re.findall(r"\((\d{1,3})\)\s*$", anchor["text"])
            if not numbers or len(anchor["text"]) > 220:
                continue
            x0, y0, x1, y1 = anchor["bbox"]
            column_left = 0 if x0 < page.rect.width / 2 else page.rect.width / 2
            column_right = page.rect.width / 2 if x0 < page.rect.width / 2 else page.rect.width
            anchor_center = (y0 + y1) / 2
            members = [entry for entry in page_blocks
                       if entry["bbox"][0] < column_right and entry["bbox"][2] > column_left
                       and abs(((entry["bbox"][1] + entry["bbox"][3]) / 2) - anchor_center) <= 14
                       and len(entry["text"]) <= 220]
            members.sort(key=lambda entry: (entry["bbox"][1], entry["bbox"][0]))
            text = join_lines(entry["text"] for entry in members)
            regions.append({"equation": int(numbers[-1]), "page": pn,
                            "blocks": [entry["block"] for entry in members], "text": text,
                            "bbox": (min(entry["bbox"][0] for entry in members),
                                     min(entry["bbox"][1] for entry in members),
                                     max(entry["bbox"][2] for entry in members),
                                     max(entry["bbox"][3] for entry in members)),
                            "uncertainty": "Native PDF text layer uses non-Unicode mathematical glyph encodings; fragments are grouped without inferred symbol replacement."})
        # Unnumbered displayed piecewise equations have the same compact,
        # equation-like block geometry but no trailing equation number.
        for anchor in page_blocks:
            text = anchor["text"]
            if (len(text) <= 220 and re.search(r"\botherwise\b", text, re.I)
                    and re.search(r"(?:¼|=|if\b)", text, re.I)):
                if any(region["page"] == pn and anchor["block"] in region["blocks"] for region in regions):
                    continue
                x0, y0, x1, y1 = anchor["bbox"]
                regions.append({"equation": None, "page": pn, "blocks": [anchor["block"]],
                                "text": text, "bbox": (x0, y0, x1, y1),
                                "uncertainty": "Unnumbered piecewise equation; native PDF text layer uses non-Unicode mathematical glyph encodings."})
    dedup = {}
    for region in regions:
        dedup[(region["page"], region["equation"], tuple(region["blocks"]))] = region
    return list(dedup.values())


def line_region(pn, line, captions, page_height):
    if line["y0"] < 35 or line["y1"] > page_height - 35:
        return "page_furniture"
    for cap in captions.get(pn, []):
        if cap["y0"] - 2 <= line["y0"] <= cap["y1"] + 2:
            return "caption"
    if pn == 1 and line["y0"] > page_height * 0.85:
        return "affiliation"
    if pn == 1 and line["y0"] < page_height * 0.32:
        return "front_matter"
    return "main_text"


def probe_superscripts(doc, pages, captions):
    candidates = []
    for pn, lines in pages.items():
        for line in lines:
            spans = line["spans"]
            alpha_sizes = [s["size"] for s in spans if re.search(r"[A-Za-z]", s["text"])]
            if not alpha_sizes:
                continue
            local_size = max(alpha_sizes)
            bottoms = [s["bbox"][3] for s in spans if s["size"] >= local_size * 0.92]
            if not bottoms:
                continue
            baseline = statistics.median(bottoms)
            raised = [i for i, s in enumerate(spans) if s["size"] < local_size * 0.80
                      and baseline - s["bbox"][3] > local_size * 0.27
                      and re.fullmatch(r"\d{1,4}", s["text"].strip())]
            used = set()
            for i in raised:
                if i in used:
                    continue
                lo = hi = i
                while hi + 2 < len(spans) and hi + 2 in raised and re.fullmatch(r"\s*[,;\u2013\u2014-]\s*", spans[hi + 1]["text"]):
                    hi += 2
                used.update(range(lo, hi + 1))
                text = "".join(s["text"] for s in spans[lo:hi + 1]).strip()
                candidates.append(candidate_record(
                    len(candidates) + 1, pn, text, "superscript_numeric",
                    "".join(s["text"] for s in spans[:lo])[-80:],
                    "".join(s["text"] for s in spans[hi + 1:])[:80],
                    line_region(pn, line, captions, doc[pn - 1].rect.height),
                    font_size=round(spans[i]["size"], 2),
                    baseline_shift=round(baseline - spans[i]["bbox"][3], 2),
                    font=spans[i].get("font"), x=round(spans[lo]["bbox"][0], 2), y=round(spans[lo]["bbox"][1], 2),
                ))
    return candidates


def candidate_record(cid, page, text, family, before, after, region="main_text", **physical):
    return {
        "id": f"CITCAND_{cid:04d}", "page": page, "text": text, "family": family,
        "font_size": physical.get("font_size"), "baseline_shift": physical.get("baseline_shift"),
        "font": physical.get("font"), "x": physical.get("x"), "y": physical.get("y"),
        "context_before": before, "context_after": after, "region": region,
        "classification": "citation_candidate", "status": "pending", "block_id": None,
        "references": [], "reason": None,
    }


def is_heading(line, body_size):
    text = norm(line["text"])
    if canonical_section_title(text):
        return True
    if len(text) < 110 and re.match(r"^[1-9](?:\.\d+)*\.?\s+[A-Z]", text):
        return True
    max_size = max((s["size"] for s in line["spans"]), default=body_size)
    fonts = [s.get("font", "") for s in line["spans"] if s.get("text", "").strip()]
    dominant_font = Counter(fonts).most_common(1)[0][0] if fonts else ""
    font_signal = (max_size >= body_size * 1.04 and len(set(fonts)) <= 2
                   and dominant_font and not re.search(r"dd63dae3|Times|Roman|Regular", dominant_font, re.I))
    return (len(text) < 90 and not re.search(r"[.!?]$", text)
            and (max_size >= body_size * 1.25 or font_signal))


def join_lines(lines):
    out = ""
    for value in map(norm, lines):
        if not value:
            continue
        if out.endswith("-") and value[:1].islower():
            out = out[:-1] + value
        else:
            out += (" " if out else "") + value
    return norm(out)


def native_reading_groups(doc, pages, captions, tables=None, equations=None):
    """Yield column-local groups in page order, with captions isolated.

    Paragraph indentation is meaningful only relative to its own column. Page 1
    display matter is excluded while the abstract body is retained separately.
    """
    for pn, page in enumerate(doc, 1):
        lines = [l for l in pages[pn] if 35 <= l["y0"] and l["y1"] <= page.rect.height - 35]
        lines = [l for l in lines if not re.search(r"\bdoi\.org/", l["text"], re.I)]
        lines = [l for l in lines if not (l["y0"] < 45 and max((s["size"] for s in l["spans"]), default=99) <= 7
                                          and (re.search(r"\bet\s+al\.?$", l["text"], re.I)
                                               or re.search(r"\b\d{4}\b", l["text"]))) ]
        split = page.rect.width / 2
        if pn == 1:
            abstract_blocks = set()
            page_dict_blocks = page.get_text("dict").get("blocks", [])
            for bi, block in enumerate(page_dict_blocks):
                block_text = norm(" ".join("".join(s["text"] for s in line.get("spans", []))
                                             for line in block.get("lines", [])))
                if re.match(r"^Abstract\b", block_text, re.I):
                    abstract_blocks.add(bi)
            abstract = []
            for bi in abstract_blocks:
                for li, raw_line in enumerate(page_dict_blocks[bi].get("lines", [])):
                    text = "".join(span.get("text", "") for span in raw_line.get("spans", []))
                    if text.strip():
                        x0, y0, x1, y1 = raw_line["bbox"]
                        abstract.append({"block": bi, "line": li, "x0": x0, "y0": y0,
                                         "x1": x1, "y1": y1, "text": text,
                                         "spans": raw_line.get("spans", [])})
            if abstract:
                yield {"kind": "abstract", "page": pn, "lines": sorted(abstract, key=lambda x: x["y0"]),
                       "source_column": -1, "source_y": min(line["y0"] for line in abstract)}
            abstract_bottom = max((line["y1"] for line in abstract), default=page.rect.height * .35)
            excluded_front = set(abstract_blocks)
            for bi, block in enumerate(page_dict_blocks):
                block_text = norm(" ".join("".join(s.get("text", "") for s in line.get("spans", []))
                                             for line in block.get("lines", [])))
                if re.match(r"^(?:Electronic supplementary material|\*\s*\S+@|\d+\s+Department\b)", block_text, re.I):
                    excluded_front.add(bi)
            lines = [line for line in lines if line["y0"] > abstract_bottom + 12
                     and line["block"] not in excluded_front]
        page_tables = [table for table in (tables or []) if table["page"] == pn]
        page_equations = [equation for equation in (equations or []) if equation["page"] == pn]
        caption_blocks = {b for cap in captions.get(pn, []) for b in cap["blocks"]}
        isolated_blocks = caption_blocks | {b for table in page_tables for b in table.get("blocks", [])} | {
            b for equation in page_equations for b in equation.get("blocks", [])}
        page_caps = sorted(captions.get(pn, []), key=lambda cap: cap["y0"])
        emitted_caps = set()
        for right in (False, True):
            column = [l for l in lines if (l["x0"] >= split) == right and l["block"] not in isolated_blocks]
            if not page_caps:
                if column:
                    yield {"kind": "body", "page": pn, "lines": sorted(column, key=lambda x: x["y0"]),
                           "source_column": int(right), "source_y": min(line["y0"] for line in column)}
            else:
                cursor = float("-inf")
                relevant_caps = [cap for cap in page_caps
                                 if any((line["x0"] >= split) == right
                                        for line in lines if line["block"] in cap["blocks"])]
                for cap in relevant_caps:
                    segment = [l for l in column if cursor < l["y0"] < cap["y0"]]
                    if segment:
                        yield {"kind": "body", "page": pn, "lines": sorted(segment, key=lambda x: x["y0"]),
                               "source_column": int(right), "source_y": min(line["y0"] for line in segment)}
                    cap_key = (cap["figure"], tuple(cap["blocks"]))
                    if cap_key not in emitted_caps:
                        cap_lines = [l for l in lines if l["block"] in cap["blocks"]]
                        if cap_lines:
                            left = sorted([l for l in cap_lines if l["x0"] < split], key=lambda x: x["y0"])
                            right_lines = sorted([l for l in cap_lines if l["x0"] >= split], key=lambda x: x["y0"])
                            yield {"kind": "caption", "page": pn, "figure": cap["figure"], "lines": left + right_lines,
                                   "source_column": int(min(line["x0"] for line in cap_lines) >= split),
                                   "source_y": cap["y0"]}
                            emitted_caps.add(cap_key)
                    cursor = max(cursor, cap["y1"])
                after = [l for l in column if l["y0"] > cursor]
                if after:
                    yield {"kind": "body", "page": pn, "lines": sorted(after, key=lambda x: x["y0"]),
                           "source_column": int(right), "source_y": min(line["y0"] for line in after)}
        objects = []
        for table in page_tables:
            column = int(table["bbox"][0] >= split)
            objects.append((column, table["bbox"][1], {"kind": "table_caption", "page": pn, "table": table["table"],
                                                        "text": table["text"], "source_column": column,
                                                        "source_y": table["bbox"][1]}))
            if table.get("data_text"):
                objects.append((column, table["bbox"][1] + .01, {"kind": "table_note", "page": pn,
                                                                  "table": table["table"], "text": table["data_text"],
                                                                  "source_column": column, "source_y": table["bbox"][1] + .01}))
        for equation in page_equations:
            column = int(equation["bbox"][0] >= split)
            objects.append((column, equation["bbox"][1], {"kind": "equation", "page": pn,
                                                           "equation": equation["equation"], "text": equation["text"],
                                                           "uncertainty": equation["uncertainty"],
                                                           "source_column": column, "source_y": equation["bbox"][1]}))
        for _, _, obj in sorted(objects, key=lambda pair: (pair[0], pair[1])):
            yield obj


def reconstruct_native(doc, pages, captions, table_regions, equation_regions, body_size):
    raw = []
    current = None

    def flush():
        nonlocal current
        if current and current["lines"]:
            raw.append({"kind": "paragraph", "pages": sorted(current["pages"]), "text": join_lines(current["lines"]),
                        "source_column": current.get("source_column", 0), "source_y": current.get("source_y", 0)})
        current = None

    def emit_object(group):
        raw.append({"kind": group["kind"], "pages": [group["page"]], "text": norm(group["text"]),
                    "object_number": group.get("table"), "equation_number": group.get("equation"),
                    "uncertainty": group.get("uncertainty"), "source_column": group.get("source_column", 0),
                    "source_y": group.get("source_y", 0)})

    for group in native_reading_groups(doc, pages, captions, table_regions, equation_regions):
        pn = group["page"]
        if group["kind"] in {"table_caption", "table_note", "equation"}:
            flush(); emit_object(group)
            continue
        if group["kind"] == "abstract":
            flush()
            text = join_lines(line["text"] for line in group["lines"])
            if text:
                raw.append({"kind": "paragraph", "pages": [pn], "text": text,
                            "source_column": group.get("source_column", 0), "source_y": group.get("source_y", 0)})
            continue
        if group["kind"] == "caption":
            flush()
            text = join_lines(line["text"] for line in group["lines"])
            if text:
                raw.append({"kind": "caption", "pages": [pn], "text": text,
                            "object_number": group["figure"], "source_column": group.get("source_column", 0),
                            "source_y": group.get("source_y", 0)})
            continue
        group_base = min((line["x0"] for line in group["lines"]), default=0)
        for line in group["lines"]:
            text = norm(line["text"])
            if not text:
                continue
            barriers = [region["bbox"][1] for region in equation_regions
                        if region["page"] == pn and int(region["bbox"][0] >= doc[pn - 1].rect.width / 2) == group.get("source_column", 0)]
            barriers.extend(region["bbox"][1] for region in table_regions
                            if region["page"] == pn and int(region["bbox"][0] >= doc[pn - 1].rect.width / 2) == group.get("source_column", 0))
            if current and any(current.get("last_y", line["y0"]) < barrier < line["y0"] for barrier in barriers):
                flush()
            if is_heading(line, body_size):
                flush(); raw.append({"kind": "heading", "pages": [pn], "text": text,
                                     "source_column": group.get("source_column", 0), "source_y": line["y0"]}); continue
            # Elsevier two-column articles commonly indent a paragraph's
            # first line by about 12 points; tolerate coordinate rounding.
            if line["x0"] >= group_base + 8:
                flush()
            if current is None:
                current = {"pages": set(), "lines": [], "source_column": group.get("source_column", 0),
                           "source_y": line["y0"]}
            current["pages"].add(pn); current["lines"].append(text); current["last_y"] = line["y0"]
    flush()
    # Equations/tables must split the surrounding prose at their exact PDF
    # coordinate. Rebuild each page/column from geometry-aware raw items.
    # Native groups are already in page/column reading order. Keep that stable;
    # forcing captions to each page's end can move a figure across a References
    # heading and corrupt the bibliography boundary.
    raw.sort(key=lambda item: (min(item["pages"]), item.get("source_column", 0), item.get("source_y", 0)))
    return split_long_paragraphs(reconnect_fragments(raw))


def reconnect_fragments(raw):
    """Repair source-order interruptions without rewriting wording."""
    # Captions interrupt body paragraphs in printed layout. Join only an
    # incomplete preceding paragraph to a grammatically continuing paragraph
    # after one or more captions.
    i = 0
    while i < len(raw):
        if raw[i]["kind"] != "caption":
            i += 1; continue
        prev = i - 1; nxt = i + 1
        while nxt < len(raw) and raw[nxt]["kind"] == "caption":
            nxt += 1
        if prev >= 0 and nxt < len(raw) and raw[prev]["kind"] == raw[nxt]["kind"] == "paragraph":
            before = raw[prev]["text"]; after = raw[nxt]["text"]
            if (not re.search(r"[.!?][\])]?\s*$", before)
                    and len(before) + len(after) <= 3000
                    and min(raw[nxt]["pages"]) - max(raw[prev]["pages"]) <= 1):
                raw[prev]["text"] = join_lines([before, after])
                raw[prev]["pages"] = sorted(set(raw[prev]["pages"] + raw[nxt]["pages"]))
                raw.pop(nxt); continue
        i += 1
    # Page boundaries may split a logical paragraph. Use conservative grammar:
    # an incomplete sentence followed by lowercase continuation.
    i = 0
    while i + 1 < len(raw):
        a, b = raw[i], raw[i + 1]
        if (a["kind"] == b["kind"] == "paragraph" and a["pages"] == b["pages"]
                and re.search(r"[A-Za-z0-9Þ)]m$", a["text"])
                and re.match(r"k\b", b["text"])):
            a["text"] = join_lines([a["text"], b["text"]]); raw.pop(i + 1); continue
        continuation = (b["text"][:1].islower() or
                        (len(a["text"]) < 220 and b["text"].startswith(("et al.", "and ", "or "))))
        if (a["kind"] == b["kind"] == "paragraph" and max(a["pages"]) < min(b["pages"])
                and not re.search(r"[.!?][\])]?\s*$", a["text"]) and continuation):
            a["text"] = join_lines([a["text"], b["text"]])
            a["pages"] = sorted(set(a["pages"] + b["pages"])); raw.pop(i + 1); continue
        i += 1
    # Full-page figures can separate the last line of one page from its
    # continuation on the next visible-text page. Reconnect only a short,
    # unfinished prefix and a source-faithful continuation token.
    i = 0
    while i < len(raw):
        if raw[i]["kind"] != "paragraph" or len(raw[i]["text"]) >= 220 or re.search(r"[.!?]$", raw[i]["text"]):
            i += 1; continue
        nxt = i + 1
        while nxt < len(raw) and raw[nxt]["kind"] in {"caption", "table_caption", "table_note"}:
            nxt += 1
        if (nxt < len(raw) and raw[nxt]["kind"] == "paragraph"
                and min(raw[nxt]["pages"]) - max(raw[i]["pages"]) <= 3
                and raw[nxt]["text"].startswith(("et al.", "and ", "or "))):
            raw[i]["text"] = join_lines([raw[i]["text"], raw[nxt]["text"]])
            raw[i]["pages"] = sorted(set(raw[i]["pages"] + raw[nxt]["pages"]))
            raw.pop(nxt); continue
        i += 1
    return raw


def source_order_issues(blocks):
    issues = []
    previous_page = 0
    for block in blocks:
        page = min(block["pages"])
        if page < previous_page:
            issues.append({"block_id": block["id"], "page": page, "previous_page": previous_page})
        previous_page = page
    return issues


def equation_fragment_paragraphs(blocks):
    return [block["id"] for block in blocks if block["kind"] == "paragraph" and len(block["text"]) < 80 and
            (re.fullmatch(r"\(?\d{1,3}\)?", block["text"]) or
             block["text"].casefold() in {"k", "m", "otherwise", "0; otherwise"})]


def split_long_paragraphs(raw, limit=2400):
    """Split oversized prose only at explicit sentence boundaries."""
    result = []
    for item in raw:
        if item["kind"] != "paragraph" or len(item["text"]) <= limit:
            result.append(item); continue
        sentences = re.split(r"(?<=[.!?])\s+(?=[A-Z])", item["text"])
        chunks = []
        current = ""
        for sentence in sentences:
            if current and len(current) + 1 + len(sentence) > limit:
                chunks.append(current); current = sentence
            else:
                current = join_lines([current, sentence]) if current else sentence
        if current:
            chunks.append(current)
        if len(chunks) == 1:
            result.append(item)
        else:
            result.extend({**item, "text": chunk} for chunk in chunks)
    return result


def reconstruct_ocr(ocr_pages):
    raw = []
    for page, text in sorted(ocr_pages.items()):
        for value in re.split(r"\n\s*\n+", text):
            value = norm(value)
            if not value:
                continue
            kind = "heading" if canonical_section_title(value) else "paragraph"
            raw.append({"kind": kind, "pages": [page], "text": value})
    return raw


def sections_and_blocks(raw):
    sections = []
    section_by_title = {}
    current = None
    counters = Counter()
    blocks = []

    def ensure(title):
        nonlocal current
        title = title or "Paper"
        if title not in section_by_title:
            sid = f"S{len(sections) + 1:02d}"
            section_by_title[title] = sid
            sections.append({"id": sid, "title": title, "order": len(sections) + 1})
        current = section_by_title[title]

    ensure("Paper")
    reference_items = []
    in_references = False
    for item in raw:
        canonical = canonical_section_title(item["text"]) if item["kind"] == "heading" else None
        if canonical:
            ensure(canonical)
            in_references = canonical == "References"
        kind = item["kind"]
        if kind == "caption" and item.get("object_number"):
            bid = f"F{item['object_number']:02d}.CAP"
        elif kind == "table_caption" and item.get("object_number"):
            bid = f"T{item['object_number']:02d}.CAP"
        else:
            token = {"heading": "H", "paragraph": "P", "caption": "C", "table_caption": "TC",
                     "table_note": "TN", "equation": "EQ"}.get(kind, "O")
            counters[(current, token)] += 1
            bid = f"{current}.{token}{counters[(current, token)]:03d}"
        blocks.append({
            "id": bid, "section_id": current, "kind": kind, "order": len(blocks) + 1,
            "pages": item["pages"], "source_chunks": [f"P{x:02d}" for x in item["pages"]],
            "text": item["text"], "citations": [], "figure_refs": [], "table_refs": [],
            "supplement_refs": [], "uncertainty": item.get("uncertainty"),
        })
        if in_references and item["kind"] == "paragraph":
            reference_items.append(blocks[-1])
    return sections, blocks


def find_reference_start(blocks):
    for i, block in enumerate(blocks):
        if block["kind"] == "heading" and block["text"].casefold() in {"references", "bibliography"}:
            return i
    return None


def parse_unnumbered_references(doc, pages, blocks):
    heading = next((b for b in blocks if b["kind"] == "heading" and canonical_section_title(b["text"]) == "References"), None)
    if not heading:
        return []
    start_page = heading["pages"][0]
    heading_line = next((line for line in pages[start_page]
                         if canonical_section_title(line["text"]) == "References"), None)
    heading_right = None if heading_line is None else heading_line["x0"] >= doc[start_page - 1].rect.width / 2
    heading_y = None if heading_line is None else heading_line["y0"]
    entries = []
    current = None
    left_starts = [line["x0"] for pn in range(start_page, len(doc) + 1) for line in pages[pn]
                   if line["x0"] < doc[pn - 1].rect.width / 2 and re.match(r"^[A-Z\u00c0-\u00de][\w'\-]+,", norm(line["text"]))]
    right_starts = [line["x0"] for pn in range(start_page, len(doc) + 1) for line in pages[pn]
                    if line["x0"] >= doc[pn - 1].rect.width / 2 and re.match(r"^[A-Z\u00c0-\u00de][\w'\-]+,", norm(line["text"]))]
    column_bases = {False: min(left_starts, default=37), True: min(right_starts, default=306)}
    for pn in range(start_page, len(doc) + 1):
        page = doc[pn - 1]
        split = page.rect.width / 2
        for right in (False, True):
            if pn == start_page and heading_right is True and not right:
                continue
            column = sorted([line for line in pages[pn] if (line["x0"] >= split) == right
                             and 45 <= line["y0"] <= page.rect.height - 45
                             and not (pn == start_page and heading_y is not None and right == heading_right
                                      and line["y0"] <= heading_y)],
                            key=lambda line: line["y0"])
            for line in column:
                text = norm(line["text"])
                if not text or canonical_section_title(text) == "References":
                    continue
                if re.match(r"^Publisher['’]s Note\b", text, re.I):
                    if current:
                        entries.append(current)
                    current = None
                    return _reference_records(entries)
                if re.search(r"\bNeuroImage\b.*\b\d{4}\b", text) or re.search(r"\bet\s+al\.?$", text, re.I):
                    continue
                column_base = column_bases[right]
                is_start = line["x0"] <= column_base + 5
                if is_start:
                    if current:
                        entries.append(current)
                    current = {"pages": {pn}, "lines": [text]}
                elif current:
                    current["pages"].add(pn); current["lines"].append(text)
    if current:
        entries.append(current)
    return _reference_records(entries)


def _reference_records(entries):
    refs = []
    for i, entry in enumerate(entries, 1):
        raw = join_lines(entry["lines"])
        doi = re.search(r"\b10\.\d{4,9}/[-._;()/:A-Za-z0-9]+", raw)
        refs.append({"id": f"REF{i:03d}", "number": None, "raw": raw,
                     "doi": doi.group(0).rstrip(".,") if doi else None, "pages": sorted(entry["pages"])})
    return refs


def parse_references(blocks, doc=None, pages=None):
    start = find_reference_start(blocks)
    if start is None:
        return []
    ref_blocks = []
    for block in blocks[start + 1:]:
        if block["kind"] == "heading" and (block["text"] in BACK_MATTER or block["text"].casefold() in SECTION_ALIASES):
            break
        if block["kind"] == "paragraph":
            ref_blocks.append(block)
    stream_parts = []
    page_ranges = []
    offset = 0
    for block in ref_blocks:
        text = norm(block["text"])
        if stream_parts:
            stream_parts.append(" "); offset += 1
        start = offset; stream_parts.append(text); offset += len(text)
        page_ranges.append((start, offset, block["pages"]))
    stream = "".join(stream_parts)
    # Reference layout often places multiple numbered entries inside one
    # reconstructed paragraph. Accept only a monotonic sequence of N. markers;
    # this avoids treating journal volumes, years, or decimal values as starts.
    starts = []
    expected = 1
    for match in re.finditer(r"(?<!\d)(\d{1,4})\.\s*", stream):
        number = int(match.group(1))
        if number == expected:
            starts.append((number, match.start()))
            expected += 1
    if len(starts) < 3:
        return parse_unnumbered_references(doc, pages, blocks) if doc is not None and pages is not None else []
    entries = []
    for i, (number, start_pos) in enumerate(starts):
        end_pos = starts[i + 1][1] if i + 1 < len(starts) else len(stream)
        entries.append({"number": number, "parts": [stream[start_pos:end_pos].strip()],
                        "start": start_pos, "end": end_pos})
    refs = []
    for entry in entries:
        raw = norm(" ".join(entry["parts"]))
        number = entry["number"]
        start_pos = entry["start"]; end_pos = entry["end"]
        pages = unique(page for lo, hi, block_pages in page_ranges if lo < end_pos and hi > start_pos for page in block_pages)
        doi = re.search(r"\b10\.\d{4,9}/[-._;()/:A-Za-z0-9]+", raw)
        refs.append({"id": f"REF{number:03d}", "number": number, "raw": raw,
                     "doi": doi.group(0).rstrip(".,") if doi else None, "pages": pages})
    return refs


def normalize_reference_blocks(sections, blocks, refs):
    """Replace transport-fragment reference prose with one source block per entry."""
    ref_section = next((s["id"] for s in sections if s["title"] == "References"), None)
    if not ref_section or not refs:
        return blocks
    heading_pos = next((i for i, b in enumerate(blocks)
                        if b["section_id"] == ref_section and b["kind"] == "heading"), None)
    if heading_pos is None:
        return blocks
    replacement = []
    for ref in refs:
        pages = ref["pages"]
        replacement.append({
            "id": f"{ref_section}.P{len(replacement) + 1:03d}", "section_id": ref_section,
            "kind": "paragraph", "order": 0, "pages": pages, "source_chunks": [f"P{x:02d}" for x in pages],
            "text": ref["raw"], "citations": [], "figure_refs": [], "table_refs": [],
            "supplement_refs": [], "uncertainty": None,
        })
    # The geometry parser is the source of truth for bibliography entries.
    # Discard every provisional block after the References heading so body or
    # caption fragments cannot survive inside the normalized reference list.
    kept = blocks[:heading_pos + 1]
    # A page may place figures/tables before the bibliography in another
    # column. Preserve indexed object captions even if provisional reading
    # order placed them after the References heading.
    kept.extend(b for b in blocks[heading_pos + 1:] if b["kind"] in {"caption", "table_caption"})
    updated = kept + replacement
    for order, block in enumerate(updated, 1):
        block["order"] = order
    return updated


def reference_author_year_index(refs):
    index = defaultdict(list)
    base = defaultdict(list)
    for ref in refs:
        years = re.findall(r"\b((?:18|19|20)\d{2})[a-z]?\b", ref["raw"], re.I)
        lead = re.sub(r"^\d+[.)]\s*", "", ref["raw"])
        # In an author-year bibliography the complete first-author surname is
        # the field before the first comma. It may contain particles, spaces,
        # hyphens, apostrophes, and diacritics; keep the whole field as the key.
        primary = lead.split(",", 1)[0].strip()
        if primary and re.search(r"[^\W\d_]", primary, re.UNICODE):
            for year in years[:1]:
                aliases = [primary]
                # Exact two-author citation aliases are bibliography-derived:
                # ``Neff, K., & Germer, C. K.`` -> ``Neff and Germer``.
                second_match = re.search(
                    r"&\s*((?:(?:van|von|den|der|de|di|da|del|della|la|le)\s+)*"
                    r"[A-Z\u00c0-\u00de][\w'\-]*(?:\s+[A-Z\u00c0-\u00de][\w'\-]*)*),\s*[A-Z](?:\.|\b)", lead)
                second_name = second_match.group(1) if second_match else None
                if not second_name:
                    fields = [field.strip() for field in lead.split(",")]
                    if len(fields) >= 3 and re.fullmatch(r"[A-Z](?:\.[A-Z])*\.?", fields[1]):
                        candidate = fields[2]
                        if re.fullmatch(r"[A-Z\u00c0-\u00de][\w'\-]+", candidate):
                            second_name = candidate
                if second_name:
                    aliases.append(f"{primary} and {second_name}")
                # Some PDF text layers fuse the first surname with a later
                # author token (for example ``BenjaminiYosef``). Build only
                # exact, bibliography-derived aliases; resolution still never
                # falls back to a substring or approximate surname match.
                for field in lead.split(",")[1:]:
                    token = field.strip()
                    if re.fullmatch(r"[^\W\d_][^\W\d_'-]{1,40}", token, re.UNICODE):
                        aliases.append(primary + token)
                for alias in unique(aliases):
                    base[(normalize_author_name(alias), year.casefold())].append(ref["id"])
    for key, ids in base.items():
        ids = unique(ids)
        index[key].extend(ids)
        # Author-year styles disambiguate same-author/same-year works with
        # suffixes assigned in bibliography order.
        if len(ids) > 1:
            for offset, ref_id in enumerate(ids):
                index[(key[0], key[1] + chr(ord("a") + offset))].append(ref_id)
    return index


def block_region(block):
    if block["kind"] == "caption":
        return "caption"
    if block["section_id"] and block["text"].casefold() in {"references", "bibliography"}:
        return "reference_list"
    return "main_text"


def textual_candidates(blocks, refs, start_id, allowed_families=None):
    candidates = []
    seen = set()
    allowed = set(allowed_families or {"bracketed_numeric", "parenthetical_numeric", "author_year", "explicit_prose"})
    numeric_ids = {r["number"]: r["id"] for r in refs if r["number"] is not None}
    author_index = reference_author_year_index(refs)

    def resolve_author_years(raw_surname, years):
        cited = norm(raw_surname)
        is_et_al = bool(re.search(r"\s+et\s+al\.?$", cited, re.I))
        two_author = re.fullmatch(r"(.+?)\s+(?:and|&)\s+(.+)", cited, re.I)
        primary = citation_primary_author(raw_surname)
        if not primary:
            return []
        key_name = f"{two_author.group(1)} and {two_author.group(2)}" if two_author else primary
        key = normalize_author_name(key_name)
        resolved = []
        for year in years:
            matches = unique(author_index.get((key, year.casefold()), []))
            if not matches and not is_et_al and not two_author:
                # Narrative ``Dahm (2015)`` names a non-first author. Resolve
                # only an exact surname/year occurrence in exactly one entry.
                surname = normalize_author_name(primary)
                matches = unique(ref["id"] for ref in refs
                                 if year[:4] in ref["raw"] and re.search(
                                     rf"(?:^|[,&]\s*){re.escape(primary)}\s*,", ref["raw"], re.I)
                                 and normalize_author_name(primary) == surname)
            if len(matches) != 1:
                return []
            resolved.extend(matches)
        return unique(resolved)

    def add(block, match, family, values):
        key = (block["id"], family, match.start(), match.end(), match.group(0))
        if key in seen:
            return
        seen.add(key)
        refs_found = unique(values)
        record = candidate_record(start_id + len(candidates) + 1, block["pages"][0], match.group(0), family,
                                  block["text"][max(0, match.start() - 80):match.start()],
                                  block["text"][match.end():match.end() + 80], block_region(block))
        if record["region"] == "reference_list":
            record.update(status="rejected", reason="reference-list region")
        elif not refs_found:
            record.update(status="ambiguous", reason="no unique reference-index match")
        else:
            record.update(status="mapped", block_id=block["id"], references=refs_found, reason=f"{family} grammar resolved against reference index")
        candidates.append(record)

    reference_sections = {block["section_id"] for block in blocks
                          if block["kind"] == "heading" and canonical_section_title(block["text"]) == "References"}
    for block in blocks:
        if block["section_id"] in reference_sections:
            continue
        if block["text"].casefold() in {"references", "bibliography"}:
            continue
        text = block["text"]
        for regex, family in ((BRACKET_RE, "bracketed_numeric"), (EXPLICIT_REF_RE, "explicit_prose")):
            if family not in allowed:
                continue
            for match in regex.finditer(text):
                nums = parse_number_expression(match.group("value"))
                add(block, match, family, [numeric_ids[n] for n in nums if n in numeric_ids])
        for match in PAREN_NUMERIC_RE.finditer(text) if "parenthetical_numeric" in allowed else []:
            nums = parse_number_expression(match.group("value"))
            before = text[max(0, match.start() - 12):match.start()].casefold()
            plausible = nums and all(n in numeric_ids for n in nums) and not any(n >= 1800 for n in nums)
            excluded = re.search(r"(?:fig\.|table|n\s*=|t|f|r|p|df|ci|bf)\s*$", before, re.I)
            if plausible and not excluded:
                add(block, match, "parenthetical_numeric", [numeric_ids[n] for n in nums])
        for match in AUTHOR_PAREN_RE.finditer(text) if "author_year" in allowed else []:
            values = resolve_author_years(match.group("authors"), [match.group("year")])
            add(block, match, "author_year", values)
        for group_match in PAREN_AUTHOR_GROUP_RE.finditer(text) if "author_year" in allowed else []:
            for piece in re.split(r"\s*;\s*", group_match.group("group")):
                segment = AUTHOR_YEAR_SEGMENT_RE.match(piece.strip())
                if not segment:
                    continue
                year_tokens = [token.strip() for token in segment.group("years").split(",")]
                years = []
                base_year = None
                for token in year_tokens:
                    if re.fullmatch(r"(?:18|19|20)\d{2}[a-z]?", token, re.I):
                        base_year = token[:4]
                        years.append(token)
                    elif base_year and re.fullmatch(r"[a-z]", token, re.I):
                        years.append(base_year + token)
                values = resolve_author_years(segment.group("authors"), years)
                piece_start = group_match.start("group") + group_match.group("group").find(piece)

                class OffsetMatch:
                    def group(self, *args): return piece
                    def start(self): return piece_start
                    def end(self): return piece_start + len(piece)
                add(block, OffsetMatch(), "author_year", values)
    return candidates


def map_superscripts(candidates, blocks, refs):
    numeric = {r["number"]: r["id"] for r in refs if r["number"] is not None}
    for candidate in candidates:
        if candidate["region"] not in {"main_text", "caption"}:
            candidate.update(status="rejected", reason=f"excluded region: {candidate['region']}"); continue
        nums = parse_number_expression(candidate["text"])
        resolved = [numeric[n] for n in nums if n in numeric]
        if not nums or len(resolved) != len(nums):
            candidate.update(status="rejected", reason="outside numeric reference-index bounds"); continue
        options = [b for b in blocks if candidate["page"] in b["pages"] and (b["kind"] == "caption") == (candidate["region"] == "caption")]
        before = norm(candidate["context_before"])[-35:]
        after = norm(candidate["context_after"])[:35]
        scored = []
        for block in options:
            score = (2 if before and before in block["text"] else 0) + (2 if after and after in block["text"] else 0)
            if candidate["text"] in block["text"]:
                score += 1
            if score:
                scored.append((score, block))
        scored.sort(key=lambda x: x[0], reverse=True)
        if not scored or (len(scored) > 1 and scored[0][0] == scored[1][0]):
            candidate.update(status="ambiguous", reason="physical context did not resolve uniquely"); continue
        candidate.update(status="mapped", block_id=scored[0][1]["id"], references=resolved,
                         reason="raised numeric typography resolved against reference index")
    # Repeated boilerplate may yield identical physical contexts more than once
    # on a page. Resolve equal-sized candidate and block sets one-to-one using
    # PDF column reading order and reconstructed source order.
    groups = defaultdict(list)
    for candidate in candidates:
        if candidate["status"] == "ambiguous":
            key = (candidate["page"], candidate["text"], norm(candidate["context_before"]), norm(candidate["context_after"]))
            groups[key].append(candidate)
    block_order = {block["id"]: block["order"] for block in blocks}
    for (page, text, before, after), group in groups.items():
        needle = re.sub(r"\s+", "", before[-40:] + text + after[:40]).casefold()
        matches = []
        for block in blocks:
            compact = re.sub(r"\s+", "", block["text"]).casefold()
            if page in block["pages"] and needle and needle in compact:
                matches.append(block)
        if len(matches) != len(group):
            continue
        refs_found = [numeric[n] for n in parse_number_expression(text) if n in numeric]
        if not refs_found:
            continue
        group.sort(key=lambda c: (c["x"] is not None and c["x"] >= 300, c["y"] or 0, c["x"] or 0))
        matches.sort(key=lambda b: block_order[b["id"]])
        for candidate, block in zip(group, matches):
            candidate.update(status="mapped", block_id=block["id"], references=refs_found,
                             reason="repeated physical context resolved by page reading order")


def reject_unrouted_superscripts(candidates):
    for candidate in candidates:
        if candidate["status"] in {"pending", "ambiguous"}:
            candidate.update(status="rejected", block_id=None, references=[],
                             reason="superscript family not selected by paper-level citation-style detection")


def detect_style(candidates):
    families = unique(c["family"] for c in candidates if c["family"] != "explicit_prose"
                      and c["region"] in {"main_text", "caption"} and c["status"] in {"mapped", "ambiguous"})
    if not families:
        return "unknown"
    if len(families) > 1:
        return "mixed"
    return families[0]


def select_text_families(blocks, superscript):
    """Detect citation families before extracting all candidates.

    Strong repeated superscript evidence selects that family plus explicit prose.
    Otherwise compare bounded marker counts in non-reference prose. Multiple
    independently repeated families are routed as mixed.
    """
    prose = "\n".join(b["text"] for b in blocks if b["text"].casefold() not in {"references", "bibliography"})
    scores = {
        "bracketed_numeric": len(BRACKET_RE.findall(prose)),
        "parenthetical_numeric": len(PAREN_NUMERIC_RE.findall(prose)),
        "author_year": len(AUTHOR_PAREN_RE.findall(prose)) + len(AUTHOR_GROUP_RE.findall(prose)),
    }
    main_superscripts = [c for c in superscript if c["region"] in {"main_text", "caption"}]
    if scores["author_year"] >= 3:
        selected = {"author_year"}
    elif len(main_superscripts) >= 3:
        return {"explicit_prose"}
    elif scores["bracketed_numeric"] >= 1:
        selected = {"bracketed_numeric"}
    else:
        selected = {family for family, score in scores.items() if score >= 1}
    selected.add("explicit_prose")
    return selected


def object_indices(blocks):
    figures = []
    tables = []
    for block in blocks:
        fm = re.match(r"^Fig\.\s*(\d+)", block["text"], re.I) if block["kind"] == "caption" else None
        tm = re.search(r"(?<!Supplementary\s)\bTable\s*(\d+)\b", block["text"], re.I) if block["kind"] in {"table_caption", "caption"} else None
        if fm:
            fid = f"F{int(fm.group(1)):02d}"
            if not any(x["id"] == fid for x in figures):
                figures.append({"id": fid, "label": f"Fig. {int(fm.group(1))}", "caption_block_id": block["id"], "pages": block["pages"]})
        if tm:
            tid = f"T{int(tm.group(1)):02d}"
            if not any(x["id"] == tid for x in tables):
                tables.append({"id": tid, "label": f"Table {int(tm.group(1))}", "caption_block_id": block["id"], "pages": block["pages"]})
    return figures, tables


def apply_relationships(blocks, candidates):
    by_block = defaultdict(list)
    for candidate in candidates:
        if candidate["status"] == "mapped":
            by_block[candidate["block_id"]].extend(candidate["references"])
    supplementary = []
    for block in blocks:
        block["citations"] = unique(by_block[block["id"]])
        block["figure_refs"] = explicit_figure_refs(block["text"])
        block["table_refs"] = explicit_table_refs(block["text"])
        refs = []
        for kind, number in re.findall(r"Supplementary\s+(Fig\.|Table|Data|Note)\s*(\d+)", block["text"], re.I):
            prefix = {"fig.": "SUPFIG", "table": "SUPTAB", "data": "SUPDATA", "note": "SUPNOTE"}[kind.casefold()]
            refs.append(f"{prefix}{int(number):02d}")
        block["supplement_refs"] = unique(refs); supplementary.extend(refs)
    return [{"id": sid} for sid in unique(supplementary)]


def validate_output(output, candidates, relationship_rules=None):
    import jsonschema
    def check(condition, message):
        if not condition:
            raise ValueError(message)
    jsonschema.validate(output, json.loads(SCHEMA.read_text(encoding="utf-8")))
    blocks = output["blocks"]; refs = {r["id"] for r in output["references"]}
    figures = {f["id"] for f in output["figures"]}; tables = {t["id"] for t in output["tables"]}
    check(len({b["id"] for b in blocks}) == len(blocks), 'Duplicate block IDs')
    check([b["order"] for b in blocks] == list(range(1, len(blocks) + 1)), 'Non-sequential block order')
    check({x for b in blocks for x in b["citations"]} <= refs, 'Unresolved citation ID')
    missing_figure_refs = {x for b in blocks for x in b["figure_refs"]} - figures
    missing_table_refs = {x for b in blocks for x in b["table_refs"]} - tables
    if output["status"] == "clean":
        check(not missing_figure_refs, 'Unresolved figure ID')
        check(not missing_table_refs, 'Unresolved table ID')
    if relationship_rules is None:
        # Compatibility for existing runs without a paper-specific profile.
        check(all(b["figure_refs"] == explicit_figure_refs(b["text"]) for b in blocks), 'Figure mention links disagree with text')
        check(all(b["table_refs"] == explicit_table_refs(b["text"]) for b in blocks), 'Table mention links disagree with text')
    else:
        from relationship_rules import compile_rules, match_relationships
        compiled = compile_rules(relationship_rules)
        for block in blocks:
            expected = match_relationships(block["text"], compiled)
            for field, identifiers in expected.items():
                check(block[field] == identifiers,
                      f"{block['id']} {field}: recorded {block[field]}, rules matched {identifiers}")
    check(all(c["status"] in {"mapped", "rejected", "ambiguous"} for c in candidates), 'Unsupported candidate disposition')
    expected = defaultdict(list)
    for candidate in candidates:
        if candidate["status"] == "mapped":
            expected[candidate["block_id"]].extend(candidate["references"])
    check(all(b["citations"] == unique(expected[b["id"]]) for b in blocks), 'Candidate-to-block citation mismatch')
    if output["status"] == "clean":
        check(not output["warnings"], 'Unresolved warnings')
        check(output["source"]["extraction"]["quality"] == "verified", 'Extraction quality is not verified')
        check(not any(c["status"] == "ambiguous" for c in candidates), 'Ambiguous citation candidate')
        # Layout/order signals are advisory; the reader records their disposition.
        check(not any(r["raw"].startswith(("Fig.", "Table ")) for r in output["references"]), 'Reference looks like an ordinary caption')



def main(argv=None):
    from source_review import main as review_main
    return review_main(argv)


if __name__ == "__main__":
    sys.exit(main())
