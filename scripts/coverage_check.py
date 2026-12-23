#!/usr/bin/env python3
"""Check that every key term of every TOR clause is actually highlighted in the
annotated evidence PDF.

Usage:
    python coverage_check.py --rows rows.json --keywords keywords.json \
                             --evidence evidence.pdf [--csv coverage.csv]

keywords.json = {"1.": ["70", "13", "600,000"], "6.": ["semantic", "Vulnerability Scanner"], ...}

A term counts as covered only when a page text span containing it intersects a
highlighted region (yellow fill drawing or highlight annotation). Keywords that
are absent, or present but not highlighted, are reported as gaps.
"""
import argparse
import csv
import json
import os
import re
import sys
import unicodedata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _bootstrap import require, utf8_stdout  # noqa: E402

utf8_stdout()
fitz = require("fitz", "PyMuPDF", "pymupdf")

LIGATURES = {"\ufb01": "fi", "\ufb02": "fl", "\ufb00": "ff", "\ufb03": "ffi", "\ufb04": "ffl"}


def norm(text):
    for lig, plain in LIGATURES.items():
        text = text.replace(lig, plain)
    text = unicodedata.normalize("NFKC", text)
    return re.sub(r"\s+", " ", text).strip().lower()


def highlight_rects(page):
    rects = []
    for drawing in page.get_drawings():
        fill = drawing.get("fill")
        if fill and abs(fill[0] - 1) < 0.05 and abs(fill[1] - 1) < 0.05 and fill[2] < 0.05:
            rects.append(fitz.Rect(drawing["rect"]))
    for annot in page.annots() or []:
        if annot.type[1] == "Highlight":
            # A merged Highlight annotation can carry several quads. Use each quad's
            # own rectangle, not annot.rect: the latter encloses the blank space and
            # unrelated spans between fragments and would count them as covered.
            vertices = annot.vertices or []
            if vertices:
                for start in range(0, len(vertices), 4):
                    points = vertices[start:start + 4]
                    if not points:
                        continue
                    rects.append(fitz.Rect(
                        min(point[0] for point in points),
                        min(point[1] for point in points),
                        max(point[0] for point in points),
                        max(point[1] for point in points),
                    ))
            else:
                rects.append(fitz.Rect(annot.rect))
    return rects


def collect_spans(doc):
    spans = []
    for page_index, page in enumerate(doc):
        marks = highlight_rects(page)
        for block in page.get_text("dict")["blocks"]:
            if block.get("type") != 0:
                continue
            for line in block["lines"]:
                for span in line["spans"]:
                    text = norm(span["text"])
                    if not text:
                        continue
                    rect = fitz.Rect(span["bbox"])
                    covered = any(rect.intersects(mark) for mark in marks)
                    spans.append((page_index + 1, text, rect, covered))
    return spans


def main():
    parser = argparse.ArgumentParser(description="Verify keyword coverage in the evidence PDF")
    parser.add_argument("--rows", required=True)
    parser.add_argument("--keywords", required=True)
    parser.add_argument("--evidence", required=True)
    parser.add_argument("--csv", default=None)
    args = parser.parse_args()

    rows = json.load(open(args.rows, encoding="utf-8-sig"))
    keywords = json.load(open(args.keywords, encoding="utf-8-sig"))
    doc = fitz.open(args.evidence)
    spans = collect_spans(doc)

    results, gaps = [], 0
    for row in rows:
        cid = str(row.get("id", "")).strip()
        terms = keywords.get(cid, [])
        if not terms:
            continue
        missing = []
        for term in terms:
            needle = norm(term)
            hits = [s for s in spans if needle in s[1]]
            if not hits:
                missing.append(term + " (ไม่พบในเอกสาร)")
            elif not any(hit[3] for hit in hits):
                pages = ",".join(str(hit[0]) for hit in hits[:3])
                missing.append(term + " (พบหน้า %s แต่ไม่ได้ไฮไลท์)" % pages)
        results.append((cid, len(terms) - len(missing), len(terms), missing))
        gaps += len(missing)

    print("%-6s %-8s %s" % ("ข้อ", "ครอบคลุม", "รายการที่ยังขาด"))
    for cid, ok, total, missing in results:
        print("%-6s %-8s %s" % (cid, "%d/%d" % (ok, total),
                                "; ".join(missing) if missing else "ครบ"))
    print("\n%d keyword(s) missing" % gaps)

    out = args.csv or os.path.splitext(args.evidence)[0] + "_coverage.csv"
    with open(out, "w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.writer(handle)
        writer.writerow(["clause", "covered", "total", "missing"])
        for cid, ok, total, missing in results:
            writer.writerow([cid, ok, total, " | ".join(missing)])
    print("report ->", out)
    raise SystemExit(1 if gaps else 0)


if __name__ == "__main__":
    main()
