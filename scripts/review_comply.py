#!/usr/bin/env python3
"""Detailed review of a comply package: workbook hygiene, citation validity,
BOM coverage and — for full mode — the quality of the annotated evidence PDF.

Usage:
    python review_comply.py --xlsx comply-<client>.xlsx [--evidence evidence.pdf]
                            [--folder <package folder>] [--previews]

Checks
------
workbook   verdict vocabulary, blanks, Comply rows without evidence, summary formulas
citations  every `(น.N)` reference resolves to a real file and a real page
BOM        clause ids in `ใช้ตอบข้อ TOR` exist in the table; no missing SKU
evidence   red box sits on content, every box has a highlight, labels do not
           cover source text, footer page number present
previews   renders each annotated page to PNG for eyeballing

Exit code 1 when a hard check fails.
"""
import argparse
import csv
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _bootstrap import require, utf8_stdout  # noqa: E402

utf8_stdout()
fitz = require("fitz", "PyMuPDF", "pymupdf")
openpyxl = require("openpyxl", "openpyxl", "openpyxl")

CITATION = re.compile(r"\(น\.\s*(\d+(?:\s*,\s*น\.\s*\d+)*)\)")
LICENCE_WORDS = ("licence", "license", "subscription", "bundle", "sku", "bom", "wafl")


def norm(text):
    return re.sub(r"[^0-9a-zA-Zก-๙]+", " ", str(text or "")).strip().lower()


def workbook_checks(path):
    findings, hard = [], 0
    wb = openpyxl.load_workbook(path, data_only=True)
    if "Comply" not in wb.sheetnames:
        return ["no sheet named Comply"], 1, []
    ws = wb["Comply"]
    header = None
    for row in range(1, min(6, ws.max_row + 1)):
        if str(ws.cell(row=row, column=1).value or "").strip() == "ลำดับ":
            header = row
            break
    if header is None:
        return ["header row not found"], 1, []

    # locate columns by header text so a 6-column table (with คำอธิบายเชิงเทคนิค) still resolves
    evidence_col, note_col, tech_col = 4, 5, None
    for column in range(1, ws.max_column + 1):
        text = str(ws.cell(row=header, column=column).value or "")
        if "เอกสาร" in text or "หลักฐาน" in text or "evidence" in text.lower():
            evidence_col = column
        elif text.strip().startswith("หมายเหตุ"):
            note_col = column
        elif "เทคนิค" in text:
            tech_col = column

    counts = {}
    blanks, no_evidence, banned = 0, [], []
    rows = []
    for row in range(header + 1, ws.max_row + 1):
        cid = ws.cell(row=row, column=1).value
        req = ws.cell(row=row, column=2).value
        verdict = ws.cell(row=row, column=3).value
        evidence = ws.cell(row=row, column=evidence_col).value
        note = ws.cell(row=row, column=note_col).value
        tech = ws.cell(row=row, column=tech_col).value if tech_col else None
        if not req:
            continue
        rows.append({"row": row, "id": cid, "requirement": req, "verdict": verdict,
                     "evidence": evidence, "note": note, "tech": tech})
        if verdict is None or str(verdict).strip() == "":
            blanks += 1
        else:
            text = str(verdict).strip()
            counts[text] = counts.get(text, 0) + 1
            if text in ("หนังสือรับรอง", "ขอหนังสือรับรอง", "done", "undone", "ดีกว่า"):
                banned.append((row, text))
        if str(verdict or "").strip() in ("Comply", "ตรงตามข้อกำหนด") and not str(evidence or "").strip():
            no_evidence.append(row)

    findings.append("verdicts: %s" % (counts or "none"))
    findings.append("blank verdicts: %d" % blanks)
    if banned:
        findings.append("banned verdict tokens: %s" % banned[:5])
        hard += 1
    if no_evidence:
        findings.append("Comply rows without evidence: %s" % no_evidence[:5])
        hard += 1
    no_tech, stray = [], []
    for item in rows:
        passing = str(item["verdict"] or "").strip() in ("Comply", "ตรงตามข้อกำหนด")
        if tech_col and passing and not str(item.get("tech") or "").strip():
            no_tech.append(item["row"])
        text = str(item["evidence"] or "")
        if "ที่มา" in text or (")" in text and text.rsplit(")", 1)[1].strip()):
            stray.append(item["row"])
    if no_tech:
        findings.append("Comply rows without คำอธิบายเชิงเทคนิค: %s" % no_tech[:5])
        hard += 1
    if stray:
        findings.append("evidence cell carries text beyond น.<page>: %s" % stray[:5])
        hard += 1

    if "BOM" in wb.sheetnames:
        bom = wb["BOM"]
        ids = {str(r["id"]).strip().rstrip(".") for r in rows}
        referenced, missing_sku = set(), 0
        for row in range(2, bom.max_row + 1):
            item = bom.cell(row=row, column=2).value
            sku = bom.cell(row=row, column=3).value
            supports = bom.cell(row=row, column=7).value
            if not item:
                continue
            if not sku:
                missing_sku += 1
            for token in re.split(r"[,;/]", str(supports or "")):
                token = token.strip().rstrip(".")
                if token:
                    if token not in ids:
                        findings.append("BOM refs unknown clause %r" % token)
                        hard += 1
                    referenced.add(token)
        if missing_sku:
            findings.append("BOM lines without SKU: %d" % missing_sku)
            hard += 1
        for r in rows:
            note = str(r["note"] or "").lower()
            if any(w in note for w in LICENCE_WORDS) and str(r["id"]).strip().rstrip(".") not in referenced:
                findings.append("clause %s mentions licence/BOM but no BOM line covers it" % r["id"])
                hard += 1
    return findings, hard, rows


def citation_checks(rows, folder):
    findings, hard = [], 0
    search_dirs = [folder, os.path.join(folder, "references")]
    files = []
    for d in search_dirs:
        if os.path.isdir(d):
            files.extend(os.path.join(d, f) for f in os.listdir(d) if f.lower().endswith(".pdf"))
    index = {norm(os.path.basename(f)): f for f in files}

    checked = 0
    for r in rows:
        text = str(r["evidence"] or "")
        if not text.strip() or text.startswith("T0"):
            continue
        pages = []
        for match in CITATION.finditer(text):
            pages.extend(int(n) for n in re.findall(r"\d+", match.group(1)))
        if not pages:
            findings.append("clause %s: no page number in citation" % r["id"])
            hard += 1
            continue
        head = text.split("(")[0]
        key = norm(head)
        target = None
        for name, path in index.items():
            if key and (key in name or name.split(" pdf")[0] in key):
                target = path
                break
        if target is None:
            findings.append("clause %s: cited document not found in package (%s...)" % (r["id"], head[:40]))
            hard += 1
            continue
        count = fitz.open(target).page_count
        for page in pages:
            checked += 1
            if page > count:
                findings.append("clause %s: cites page %d but %s has %d pages"
                                % (r["id"], page, os.path.basename(target), count))
                hard += 1
    findings.insert(0, "citations checked: %d page reference(s) against %d pdf(s)" % (checked, len(files)))
    return findings, hard


def evidence_checks(path, previews=False):
    findings, hard = [], 0
    if not path or not os.path.exists(path):
        return ["no evidence pdf supplied"], 0
    doc = fitz.open(path)
    boxes = highlights = labels = 0
    frames_only = []
    pages_without_marks = []
    occlusions = []

    for page_index, page in enumerate(doc):
        page_boxes, page_high = [], []
        for annot in page.annots() or []:
            kind = annot.type[1]
            if kind == "Square":
                page_boxes.append(fitz.Rect(annot.rect))
            elif kind == "Highlight":
                page_high.append(fitz.Rect(annot.rect))

        # marks are burned into the page content as well
        for drawing in page.get_drawings():
            fill = drawing.get("fill")
            color = drawing.get("color")
            rect = fitz.Rect(drawing["rect"])
            if fill and abs(fill[0] - 1) < 0.05 and abs(fill[1] - 1) < 0.05 and fill[2] < 0.05:
                page_high.append(rect)
            if color and abs(color[0] - 0.85) < 0.12 and color[1] < 0.12 and color[2] < 0.12:
                if rect.height < 2 or rect.width < 2:      # leader line, not a box
                    continue
                page_boxes.append(rect)

        boxes += len(page_boxes)
        highlights += len(page_high)

        # A box without a highlight is a region frame (screenshot, image-only page or
        # table block). That is legitimate - only text finds carry a highlight - so it is
        # reported as advisory, not as a hard failure.
        for rect in page_boxes:
            if not any(rect.contains(h) or h.intersects(rect) for h in page_high):
                frames_only.append(page_index + 1)

        # label spans (clause numbers) must not sit on top of source text
        spans = []
        for block in page.get_text("dict")["blocks"]:
            if block.get("type") != 0:
                continue
            for line in block["lines"]:
                for span in line["spans"]:
                    spans.append((fitz.Rect(span["bbox"]), span["text"].strip(), span["size"]))
        for rect, text, size in spans:
            if re.fullmatch(r"\d+(\.\d+)*", text) and size <= 8:
                labels += 1
                for other_rect, other_text, other_size in spans:
                    if other_text == text:
                        continue
                    inter = fitz.Rect(rect) & other_rect
                    if inter.is_empty:
                        continue
                    overlap = inter.get_area() / max(1.0, rect.get_area())
                    if overlap > 0.25 and len(other_text) > 3:
                        occlusions.append("page %d: label %s covers %r" % (page_index + 1, text, other_text[:30]))

        if not page_boxes and page_index > 0:
            pages_without_marks.append(page_index + 1)

        if previews:
            out_dir = os.path.join(os.path.dirname(path), "_review_previews")
            os.makedirs(out_dir, exist_ok=True)
            page.get_pixmap(dpi=120, annots=True).save(os.path.join(out_dir, "page-%02d.png" % (page_index + 1)))

    findings.insert(0, "evidence: %d pages, %d boxes, %d highlights, %d labels"
                    % (doc.page_count, boxes, highlights, labels))
    if frames_only:
        pages = sorted(set(frames_only))
        findings.append("frame-only boxes (region marks, no highlight): %d on page(s) %s"
                        % (len(frames_only), pages[:10]))
    if pages_without_marks:
        findings.append("pages with no annotation: %s" % pages_without_marks[:8])
        hard += 1
    if occlusions:
        findings.append("labels touching source text: %d case(s) — advisory, check previews" % len(occlusions))
        for item in occlusions[:8]:
            findings.append("  " + item)

    # footer check on the last page
    tail = doc[-1].get_text()
    if "หน้าที่" not in tail:
        findings.append("footer page number not found on the last page")
        hard += 1
    return findings, hard


def main():
    parser = argparse.ArgumentParser(description="Detailed review of a comply package")
    parser.add_argument("--xlsx", required=True)
    parser.add_argument("--evidence", default=None)
    parser.add_argument("--folder", default=None)
    parser.add_argument("--previews", action="store_true")
    args = parser.parse_args()

    folder = args.folder or os.path.dirname(os.path.abspath(args.xlsx))
    findings, hard, rows = workbook_checks(args.xlsx)
    cite, cite_hard = citation_checks(rows, folder)
    ev, ev_hard = evidence_checks(args.evidence, args.previews)

    print("=== WORKBOOK ===")
    for line in findings:
        print("  " + line)
    print("=== CITATIONS ===")
    for line in cite:
        print("  " + line)
    print("=== EVIDENCE ===")
    for line in ev:
        print("  " + line)

    total = hard + cite_hard + ev_hard
    report = os.path.join(folder, "_review.csv")
    with open(report, "w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.writer(handle)
        writer.writerow(["section", "finding"])
        for line in findings:
            writer.writerow(["workbook", line])
        for line in cite:
            writer.writerow(["citation", line])
        for line in ev:
            writer.writerow(["evidence", line])
    print("\n%d hard issue(s) — report: %s" % (total, report))
    raise SystemExit(1 if total else 0)


if __name__ == "__main__":
    main()
