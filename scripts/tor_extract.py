#!/usr/bin/env python3
"""Extract TOR clauses from .docx (Word auto-numbering aware) or .pdf.

Usage:
    python tor_extract.py "<tor.docx>" -o tor.json
    python tor_extract.py "<tor.pdf>"  -o tor.json [--ocr]

Notes:
  * docx paragraphs often carry no literal number; the number lives in
    word/numbering.xml. This script rebuilds counter labels per abstractNum.
  * A scanned PDF needs --ocr and Tesseract with the `tha` traineddata.
    OCR output must be confirmed by a human for every number before use.
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _bootstrap import require, utf8_stdout  # noqa: E402

utf8_stdout()


# ---------------------------------------------------------------- docx

def _numbering_map(document):
    from docx.oxml.ns import qn

    try:
        part = document.part.numbering_part.element
    except Exception:
        return {"abs": {}, "num2abs": {}}

    abs_map = {}
    for absnum in part.findall(qn("w:abstractNum")):
        aid = absnum.get(qn("w:abstractNumId"))
        levels = {}
        for lvl in absnum.findall(qn("w:lvl")):
            ilvl = int(lvl.get(qn("w:ilvl")))
            fmt = lvl.find(qn("w:numFmt"))
            txt = lvl.find(qn("w:lvlText"))
            start = lvl.find(qn("w:start"))
            levels[ilvl] = {
                "format": fmt.get(qn("w:val")) if fmt is not None else "decimal",
                "text": txt.get(qn("w:val")) if txt is not None else "",
                "start": int(start.get(qn("w:val"))) if start is not None else 1,
            }
        abs_map[aid] = levels

    num2abs = {}
    for num in part.findall(qn("w:num")):
        nid = num.get(qn("w:numId"))
        ref = num.find(qn("w:abstractNumId"))
        if ref is not None:
            num2abs[nid] = ref.get(qn("w:val"))
    return {"abs": abs_map, "num2abs": num2abs}


def _render(template, counters, levels):
    out = template
    for level in range(9):
        token = "%%%d" % (level + 1)
        if token not in out:
            continue
        fmt = levels.get(level, {}).get("format", "decimal")
        value = counters[level]
        if fmt == "bullet":
            out = out.replace(token, "•")
        elif fmt in ("lowerLetter", "upperLetter"):
            letter = chr(ord("a") + (value - 1) % 26)
            out = out.replace(token, letter if fmt == "lowerLetter" else letter.upper())
        elif fmt in ("lowerRoman", "upperRoman"):
            out = out.replace(token, _roman(value, fmt == "upperRoman"))
        elif fmt in ("thaiNumbers", "ideographDigital"):
            out = out.replace(token, str(value))
        else:
            out = out.replace(token, str(value))
    return out.strip()


def _roman(value, upper=False):
    table = [(1000, "M"), (900, "CM"), (500, "D"), (400, "CD"), (100, "C"),
             (90, "XC"), (50, "L"), (40, "XL"), (10, "X"), (9, "IX"),
             (5, "V"), (4, "IV"), (1, "I")]
    result = ""
    for num, sym in table:
        while value >= num:
            result += sym
            value -= num
    return result.upper() if upper else result.lower()


def extract_docx(path):
    docx = require("docx", "python-docx", "python-docx")
    from docx.oxml.ns import qn

    document = docx.Document(path)
    numbering = _numbering_map(document)
    counters = {}
    items = []

    for idx, para in enumerate(document.paragraphs):
        text = (para.text or "").replace("\u00a0", " ").strip()
        if not text:
            continue
        number = ""
        level = 0
        ppr = para._p.pPr
        if ppr is not None:
            numpr = ppr.numPr
            if numpr is not None and numpr.numId is not None:
                num_id = str(numpr.numId.val)
                level = int(numpr.ilvl.val) if numpr.ilvl is not None else 0
                abs_id = numbering["num2abs"].get(num_id)
                levels = numbering["abs"].get(abs_id, {})
                if abs_id is not None:
                    state = counters.setdefault(abs_id, [0] * 9)
                    for lvl in range(9):
                        if lvl not in levels:
                            state[lvl] = 0
                    for lvl in range(level + 1, 9):
                        state[lvl] = 0
                    state[level] = (state[level] if state[level] else levels.get(level, {}).get("start", 1) - 1) + 1
                    number = _render(levels.get(level, {}).get("text", ""), state, levels)
        items.append({
            "idx": idx,
            "number": number,
            "level": level,
            "style": para.style.name if para.style is not None else "",
            "text": text,
        })
    return {"source": os.path.abspath(path), "type": "docx", "items": items}


# ---------------------------------------------------------------- pdf

def extract_pdf(path, ocr=False):
    fitz = require("fitz", "PyMuPDF", "pymupdf")

    doc = fitz.open(path)
    items = []
    empty_pages = 0
    for page_index, page in enumerate(doc):
        text = page.get_text().strip()
        if len(text) < 20:
            empty_pages += 1
        items.append({
            "idx": len(items),
            "page": page_index + 1,
            "number": "",
            "level": 0,
            "style": "pdf",
            "text": text,
        })

    needs_ocr = empty_pages >= max(1, len(doc) // 2)
    if needs_ocr and ocr:
        try:
            import pytesseract
            from PIL import Image
        except ImportError as exc:
            raise SystemExit(
                "OCR requested but pytesseract/Pillow is missing.\n"
                "Install: pip install pytesseract pillow  (plus Tesseract + tha traineddata)\n"
                "Then re-run with --ocr, and confirm every number by hand."
            ) from exc
        zoom = 300 / 72
        for entry in items:
            page = doc[entry["page"] - 1]
            if len(entry["text"]) >= 20:
                continue
            pix = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom))
            image = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
            entry["text"] = pytesseract.image_to_string(image, lang="tha+eng").strip()
            entry["ocr"] = True
    elif needs_ocr:
        print("WARNING: %d/%d pages have no text layer. Re-run with --ocr." % (empty_pages, len(doc)))

    return {"source": os.path.abspath(path), "type": "pdf", "items": items}


def main():
    parser = argparse.ArgumentParser(description="Extract TOR clauses to JSON")
    parser.add_argument("input")
    parser.add_argument("-o", "--out", default=None)
    parser.add_argument("--ocr", action="store_true")
    args = parser.parse_args()

    ext = os.path.splitext(args.input)[1].lower()
    if ext == ".docx":
        data = extract_docx(args.input)
    elif ext == ".pdf":
        data = extract_pdf(args.input, ocr=args.ocr)
    else:
        raise SystemExit("Unsupported input: %s" % ext)

    out = args.out or os.path.splitext(args.input)[0] + ".tor.json"
    with open(out, "w", encoding="utf-8") as handle:
        json.dump(data, handle, ensure_ascii=False, indent=2)

    numbered = sum(1 for item in data["items"] if item["number"])
    print("%d items (%d numbered) -> %s" % (len(data["items"]), numbered, out))


if __name__ == "__main__":
    main()
