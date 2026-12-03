#!/usr/bin/env python3
"""Build, fill and audit TOR compliance workbooks.

Subcommands
-----------
house      Create the canonical 6-column comply table from rows.json.
mirror     Copy a client annex and fill one section (e.g. 4.2.3) in place.
audit      Report verdict hygiene problems in an existing workbook.
inventory  List evidence PDFs available for a product inside the Knowledge Base.

rows.json = [{"id","requirement","proposed","status","evidence","note","tech"}]

evidence = "<evidence pdf> (น.<merged page>)" and nothing else.
tech     = the technical explanation, column คำอธิบายเชิงเทคนิค.

Usage
-----
python comply_build.py house --rows rows.json --out comply-client.xlsx \
       --title "ตารางแสดงรายละเอียดคุณลักษณะเฉพาะ (Compliance Table)" \
       --subtitle "ข้อ 6.1 - 6.24"

python comply_build.py mirror --template "annex.xlsx" --sheet "ผนวก ก." \
       --section 4.2.3 --rows rows.json --out comply-client.xlsx

python comply_build.py audit --xlsx comply-client.xlsx
python comply_build.py inventory --kb "Knowledge Base/Sangfor/NDR" --product NDR
"""
import argparse
import csv
import difflib
import json
import os
import re
import sys
from collections import Counter

import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.worksheet.properties import PageSetupProperties

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _bootstrap import require, utf8_stdout  # noqa: E402

utf8_stdout()
openpyxl = require("openpyxl", "openpyxl", "openpyxl")

NAVY = "FF1F3864"
LIGHT = "FFD9E2F3"
ZEBRA = "FFEEF2F9"
GREEN = "FF1E7B34"
RED = "FFC00000"
AMBER = "FFB45F06"
GREY = "FF808080"
NOTE_RED = "FF7F0000"

VERDICTS_EN = ["Comply", "ไม่ Comply", "ต้องตรวจสอบ"]
VERDICTS_TH = ["ตรงตามข้อกำหนด", "ไม่ตรงตามข้อกำหนด", "ต้องตรวจสอบ"]
TO_EN = {"ตรงตามข้อกำหนด": "Comply", "ไม่ตรงตามข้อกำหนด": "ไม่ Comply"}
TO_TH = {"Comply": "ตรงตามข้อกำหนด", "ไม่ Comply": "ไม่ตรงตามข้อกำหนด"}
BANNED = {"หนังสือรับรอง", "ขอหนังสือรับรอง", "รอเอกสาร", "รอหนังสือรับรอง", "BOM",
          "n/a", "N/A", "-", "N / A", "Comply บางส่วน", "ดีกว่า", "done", "undone"}

# TH Sarabun New is the house face; a machine without it can set TOR_COMPLY_FONT_NAME.
DEFAULT_FONT = os.environ.get("TOR_COMPLY_FONT_NAME", "TH Sarabun New")


def normalise(status, vocab):
    status = (status or "").strip()
    if vocab == "th":
        return TO_TH.get(status, status)
    return TO_EN.get(status, status)


def check_rows(rows, vocab, mode="full"):
    problems = []
    for row in rows:
        raw = (row.get("status") or "").strip()
        status = normalise(raw, vocab)
        if status in BANNED:
            problems.append("%s: banned token in verdict (%s) -> move to note, verdict ต้องตรวจสอบ"
                            % (row.get("id"), status))
            continue
        if mode == "map":
            if not (row.get("evidence") or "").strip():
                problems.append("%s: no evidence citation (map mode needs a citation per clause)"
                                % row.get("id"))
            continue
        if status == "":
            problems.append("%s: blank verdict in full mode" % row.get("id"))
        elif status not in (VERDICTS_EN if vocab == "en" else VERDICTS_TH):
            problems.append("%s: unknown verdict %r" % (row.get("id"), status))
        if status in ("Comply", "ตรงตามข้อกำหนด"):
            if not (row.get("evidence") or "").strip():
                problems.append("%s: Comply without evidence" % row.get("id"))
            if not (row.get("tech") or "").strip():
                problems.append("%s: Comply without tech explanation (คำอธิบายเชิงเทคนิค)" % row.get("id"))
    return problems


# ---------------------------------------------------------------- house

BOM_HEADERS = ["ลำดับ", "รายการ", "รุ่น / SKU", "จำนวน", "หน่วย", "ระยะเวลา",
               "ใช้ตอบข้อ TOR", "หมายเหตุ"]


def _bom_key(label):
    text = str(label or "").strip().lower().replace(" ", "").replace("/", "").replace("\n", "")
    if text in ("ลำดับ", "no", "#", "no.", "itemno"):
        return "no"
    if text in ("รายการ", "item", "description", "รายละเอียด"):
        return "item"
    if text.startswith("รุ่น") or "sku" in text:
        return "sku"
    if text in ("จำนวน", "qty", "quantity"):
        return "qty"
    if text in ("หน่วย", "unit"):
        return "unit"
    if text.startswith("ระยะเวลา") or text == "term":
        return "term"
    if "tor" in text or text.startswith("ใช้ตอบ"):
        return "supports"
    if text.startswith("หมายเหตุ") or text == "note":
        return "note"
    return None


def load_bom(path):
    """Read the BOM from an Excel, CSV or JSON file — Excel/CSV for humans, JSON for scripts."""
    ext = os.path.splitext(path)[1].lower()
    if ext == ".json":
        with open(path, encoding="utf-8-sig") as handle:
            return json.load(handle)

    if ext == ".csv":
        with open(path, encoding="utf-8-sig", newline="") as handle:
            rows = list(csv.DictReader(handle))
        return [{_bom_key(key) or key: value for key, value in row.items()} for row in rows]

    if ext in (".xlsx", ".xlsm"):
        wb = openpyxl.load_workbook(path, data_only=True)
        ws = wb[wb.sheetnames[0]]
        header_row, mapping = None, {}
        for row in range(1, min(15, ws.max_row) + 1):
            candidate = {}
            for col in range(1, ws.max_column + 1):
                key = _bom_key(ws.cell(row=row, column=col).value)
                if key:
                    candidate[key] = col
            if len(candidate) >= 4:
                header_row, mapping = row, candidate
                break
        if header_row is None:
            raise SystemExit("BOM: header row not found in %s (expected ลำดับ / รายการ / รุ่น / SKU ...)"
                             % os.path.basename(path))
        items = []
        for row in range(header_row + 1, ws.max_row + 1):
            item = {key: ws.cell(row=row, column=col).value for key, col in mapping.items()}
            if item.get("item") or item.get("sku"):
                items.append(item)
        return items

    raise SystemExit("Unsupported BOM file %r - use .xlsx, .csv or .json" % ext)


def bom_template(out_path, blank_rows=30):
    """Write a BOM template whose empty rows are already inside the table."""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "BOM"
    ws.sheet_view.showGridLines = False
    widths = [7, 40, 28, 8, 11, 12, 30, 34]
    for index, width in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(index)].width = width

    black = "FF000000"
    thin = Side(style="thin", color=black)
    border = Border(left=thin, right=thin, top=thin, bottom=thin)
    centre = Alignment(horizontal="center", vertical="center", wrap_text=True)
    wrap = Alignment(vertical="top", wrap_text=True)
    font_name = DEFAULT_FONT

    for index, text in enumerate(BOM_HEADERS, start=1):
        cell = ws.cell(row=1, column=index, value=text)
        cell.font = Font(name=font_name, size=13, bold=True)
        cell.alignment = centre
        cell.border = border
    ws.row_dimensions[1].height = 32

    for row in range(2, 2 + blank_rows):
        for col in range(1, len(BOM_HEADERS) + 1):
            cell = ws.cell(row=row, column=col)
            cell.font = Font(name=font_name, size=12)
            cell.border = border
            cell.alignment = centre if col in (1, 4, 5, 6) else wrap
        ws.row_dimensions[row].height = 28

    ws.freeze_panes = "A2"
    ws.page_setup.orientation = "landscape"
    ws.sheet_properties.pageSetUpPr = PageSetupProperties(fitToPage=True)
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    ws.print_title_rows = "1:1"

    guide = wb.create_sheet("คำอธิบาย")
    guide.sheet_view.showGridLines = False
    guide.column_dimensions["A"].width = 26
    guide.column_dimensions["B"].width = 80
    lines = [
        ("คอลัมน์", "ความหมาย"),
        ("ลำดับ", "เลขRunning 1, 2, 3 ..."),
        ("รายการ", "ชื่อสินค้า/บริการที่เสนอ (อุปกรณ์, licence, subscription, บริการ)"),
        ("รุ่น / SKU", "รหัสสินค้าจริง เช่น NSF7500A, WAFL-7500A-1Y — ห้ามเว้นว่าง"),
        ("จำนวน", "ตัวเลขเท่านั้น"),
        ("หน่วย", "เครื่อง / ชุด / Subscription / บริการ"),
        ("ระยะเวลา", "1 ปี / 3 ปี / ตามสัญญา"),
        ("ใช้ตอบข้อ TOR", "เลขข้อคั่นด้วย comma เช่น 3,7 — ต้องมีอยู่จริงในตาราง Comply"),
        ("หมายเหตุ", "เหตุผลว่าทำไมต้องมีรายการนี้ (เช่น WAFL จำเป็นสำหรับข้อ 3 และ 7)"),
        ("", ""),
        ("กฎ", "หนึ่งบรรทัด = หนึ่งรายการ; ห้ามใส่ราคาในชีตนี้ (ราคาอยู่ในใบเสนอราคา)"),
        ("กฎ", "ทุกข้อที่หมายเหตุในตาราง Comply พูดถึง licence/BOM ต้องมีบรรทัดรองรับ"),
    ]
    for row, (left, right) in enumerate(lines, start=1):
        a = guide.cell(row=row, column=1, value=left)
        b = guide.cell(row=row, column=2, value=right)
        bold = row == 1
        a.font = Font(name=font_name, size=12, bold=bold)
        b.font = Font(name=font_name, size=12, bold=bold)
        a.alignment = Alignment(vertical="top", wrap_text=True)
        b.alignment = Alignment(vertical="top", wrap_text=True)

    wb.save(out_path)
    print("BOM template -> %s (%d blank rows already inside the table)" % (out_path, blank_rows))
    return 0


def build_bom_sheet(wb, bom_rows, font_name, plain=True):
    """Append the BOM summary sheet (plain table, no fills, header on row 1)."""
    title = "BOM"
    if title in wb.sheetnames:
        del wb[title]
    ws = wb.create_sheet(title)
    ws.sheet_view.showGridLines = False

    black = "FF000000"
    thin = Side(style="thin", color=black)
    border = Border(left=thin, right=thin, top=thin, bottom=thin)
    centre = Alignment(horizontal="center", vertical="center", wrap_text=True)
    wrap = Alignment(vertical="top", wrap_text=True)

    headers = ["ลำดับ", "รายการ", "รุ่น / SKU", "จำนวน", "หน่วย", "ระยะเวลา",
               "ใช้ตอบข้อ TOR", "หมายเหตุ"]
    widths = [7, 40, 28, 8, 11, 12, 30, 34]
    for index, width in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(index)].width = width

    for index, text in enumerate(headers, start=1):
        c = ws.cell(row=1, column=index, value=text)
        c.font = Font(name=font_name, size=13, bold=True, color=black)
        c.alignment = centre
        c.border = border
    ws.row_dimensions[1].height = 34

    first = 2
    for offset, item in enumerate(bom_rows):
        row = first + offset
        values = [item.get("no", offset + 1), item.get("item", ""), item.get("sku", ""),
                  item.get("qty", ""), item.get("unit", ""), item.get("term", ""),
                  item.get("supports", ""), item.get("note", "")]
        for index, value in enumerate(values, start=1):
            c = ws.cell(row=row, column=index, value=value)
            c.font = Font(name=font_name, size=12 if index != 2 else 13)
            c.border = border
            c.alignment = centre if index in (1, 4, 5, 6) else wrap
        lines = max(1, -(-len(str(values[1])) // 38), -(-len(str(values[7])) // 38))
        ws.row_dimensions[row].height = max(26, lines * 16 + 8)

    last = first + len(bom_rows) - 1
    ws.freeze_panes = "A2"

    summary_row = last + 2
    pairs = [
        ("จำนวนรายการทั้งหมด", "=COUNTA(B%d:B%d)" % (first, last)),
        ("จำนวนเครื่อง (หน่วย = เครื่อง)",
         '=SUMIF(E%d:E%d,"เครื่อง",D%d:D%d)' % (first, last, first, last)),
        ("รายการที่ไม่มี SKU", '=COUNTBLANK(C%d:C%d)' % (first, last)),
    ]
    for offset, (label, formula) in enumerate(pairs):
        row = summary_row + offset
        ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=3)
        ws.merge_cells(start_row=row, start_column=4, end_row=row, end_column=5)
        lc = ws.cell(row=row, column=1, value=label)
        lc.font = Font(name=font_name, size=12)
        lc.alignment = Alignment(horizontal="right")
        vc = ws.cell(row=row, column=4, value=formula)
        vc.font = Font(name=font_name, size=12, bold=True)
        vc.alignment = centre

    ws.page_setup.orientation = "landscape"
    ws.page_setup.paperSize = 9
    ws.sheet_properties.pageSetUpPr = PageSetupProperties(fitToPage=True)
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    ws.print_title_rows = "1:1"
    return ws


def check_bom(bom_rows, rows):
    """Warn when a licence-dependent clause has no BOM line, or a BOM line cites an unknown clause."""
    warnings = 0

    def norm(value):
        return str(value).strip().rstrip(".").strip()

    clause_ids = {norm(r.get("id", "")) for r in rows}
    referenced = set()
    for item in bom_rows:
        supports = str(item.get("supports", "")).replace(" ", "")
        for token in re.split(r"[,;/]", supports):
            if not token:
                continue
            key = norm(token)
            if key not in clause_ids:
                print("  BOM item %r references unknown clause %r"
                      % (item.get("item", "")[:40], token))
                warnings += 1
            referenced.add(key)
        if not str(item.get("sku", "")).strip():
            print("  BOM item %r has no SKU" % item.get("item", "")[:50])
            warnings += 1

    licence_words = ("licence", "license", "subscription", "bundle", "sku", "bom", "wafl")
    for row in rows:
        note = (row.get("note", "") or "").lower()
        if any(word in note for word in licence_words):
            if norm(row.get("id", "")) not in referenced:
                print("  clause %s mentions a licence/BOM dependency but no BOM line covers it"
                      % row.get("id"))
                warnings += 1
    return warnings


def build_house(rows, out_path, title, subtitle, vocab, font_name, style="plain", bom_rows=None,
                title_block=False, tech=False):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Comply"
    ws.sheet_view.showGridLines = False

    plain = style == "plain"
    widths = {"A": 7, "B": 62, "C": 21, "D": 34, "E": 26}
    if tech:
        widths["D"] = 30
        widths["F"] = 52
    for col, width in widths.items():
        ws.column_dimensions[col].width = width

    thin = Side(style="thin", color="FF000000" if plain else "FF7F7F7F")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)
    wrap_center = Alignment(wrap_text=True, vertical="center")
    center = Alignment(horizontal="center", vertical="center", wrap_text=True)
    black = "FF000000"

    if title_block:
        ws.merge_cells("A1:F1" if tech else "A1:E1")
        ws["A1"] = title
        ws["A1"].font = Font(name=font_name, size=20 if plain else 24, bold=True,
                             color=black if plain else "FFFFFFFF")
        if not plain:
            ws["A1"].fill = PatternFill("solid", fgColor=NAVY)
        ws["A1"].alignment = center
        ws.row_dimensions[1].height = 34

        ws.merge_cells("A2:F2" if tech else "A2:E2")
        ws["A2"] = subtitle
        ws["A2"].font = Font(name=font_name, size=16 if plain else 18, bold=True,
                             color=black if plain else NAVY)
        if not plain:
            ws["A2"].fill = PatternFill("solid", fgColor=LIGHT)
        ws["A2"].alignment = Alignment(horizontal="center", vertical="center")

        ws.merge_cells("A3:F3" if tech else "A3:E3")
        ws["A3"] = ("ชื่อผู้ยื่นข้อเสนอ : " + "." * 60
                    + "          วันที่ : ......../......../........")
        ws["A3"].font = Font(name=font_name, size=16)
        ws["A3"].alignment = Alignment(horizontal="left", vertical="center")

    header_row = 4 if title_block else 1

    headers = ["ลำดับ", "รายละเอียดคุณลักษณะเฉพาะ",
               "ผลการพิจารณา\n(%s / %s)" % (VERDICTS_EN[0], VERDICTS_EN[1]) if vocab == "en"
               else "ผลการพิจารณา\n(ตรงตามข้อกำหนด / ไม่ตรงตามข้อกำหนด)",
               "เอกสารอ้างอิง / หลักฐาน", "หมายเหตุ"]
    if tech:
        headers.append("คำอธิบายเชิงเทคนิค")
    for index, text in enumerate(headers, start=1):
        cell = ws.cell(row=header_row, column=index, value=text)
        cell.font = Font(name=font_name, size=16, bold=True,
                         color=black if plain else "FFFFFFFF")
        if not plain:
            cell.fill = PatternFill("solid", fgColor=NAVY)
        cell.alignment = center
        cell.border = border
    ws.row_dimensions[header_row].height = 60

    first = header_row + 1
    for offset, row in enumerate(rows):
        excel_row = first + offset
        ws.cell(row=excel_row, column=1, value=row.get("id", "")).font = Font(name=font_name, size=14, bold=True)
        ws.cell(row=excel_row, column=1).alignment = center
        ws.cell(row=excel_row, column=2, value=row.get("requirement", "")).font = Font(name=font_name, size=14)
        ws.cell(row=excel_row, column=3, value=normalise(row.get("status", ""), vocab))
        ws.cell(row=excel_row, column=4, value=row.get("evidence", "")).font = Font(name=font_name, size=14)
        ws.cell(row=excel_row, column=5, value=row.get("note", "")).font = Font(name=font_name, size=13)
        if tech:
            ws.cell(row=excel_row, column=6, value=row.get("tech", "")).font = Font(
                name=font_name, size=12)

        status = normalise(row.get("status", ""), vocab)
        colour = {VERDICTS_EN[0]: GREEN, VERDICTS_TH[0]: GREEN,
                  VERDICTS_EN[1]: RED, VERDICTS_TH[1]: RED}.get(status, AMBER)
        ws.cell(row=excel_row, column=3).font = Font(
            name=font_name, size=14, bold=True, color=black if plain else colour)
        ws.cell(row=excel_row, column=3).alignment = center

        for column in range(1, 7 if tech else 6):
            cell = ws.cell(row=excel_row, column=column)
            cell.border = border
            if column != 1:
                cell.alignment = wrap_center
            if not plain and offset % 2 == 1:
                cell.fill = PatternFill("solid", fgColor=ZEBRA)

        # estimate row height so wrapped Thai text is not clipped on open
        lines = 1
        for column, width in (((2, 68), (4, 46), (5, 26), (6, 54)) if tech
                              else ((2, 68), (4, 46), (5, 26))):
            text = str(ws.cell(row=excel_row, column=column).value or "")
            lines = max(lines, -(-len(text) // max(8, int(width * 1.15))))
        ws.row_dimensions[excel_row].height = min(220, max(40, lines * 18 + 10))

    last = first + len(rows) - 1
    ws.freeze_panes = "A%d" % first

    validation = DataValidation(type="list",
                                formula1='"%s"' % ",".join(VERDICTS_EN if vocab == "en" else VERDICTS_TH),
                                allow_blank=True, showErrorMessage=True,
                                errorTitle="Verdict", error="Use exactly three values.")
    ws.add_data_validation(validation)
    validation.add("C%d:C%d" % (first, max(last, first)))

    summary_row = last + 2
    ws.merge_cells(start_row=summary_row, start_column=1, end_row=summary_row, end_column=2)
    ws.merge_cells(start_row=summary_row, start_column=3, end_row=summary_row,
                   end_column=6 if tech else 5)
    ws.cell(row=summary_row, column=1, value="สรุปผลการพิจารณา").font = Font(
        name=font_name, size=18, bold=True, color=black if plain else "FFFFFFFF")
    if not plain:
        for column in range(1, 7 if tech else 6):
            ws.cell(row=summary_row, column=column).fill = PatternFill("solid", fgColor=NAVY)
    ws.cell(row=summary_row, column=1).alignment = center

    body = "C%d:C%d" % (first, last)
    summary = [
        ("จำนวนข้อทั้งหมด", "=COUNTA(A%d:A%d)" % (first, last), NAVY),
        (VERDICTS_EN[0] if vocab == "en" else VERDICTS_TH[0],
         '=COUNTIF(%s,"%s")' % (body, VERDICTS_EN[0] if vocab == "en" else VERDICTS_TH[0]), GREEN),
        (VERDICTS_EN[1] if vocab == "en" else VERDICTS_TH[1],
         '=COUNTIF(%s,"%s")' % (body, VERDICTS_EN[1] if vocab == "en" else VERDICTS_TH[1]), RED),
        (VERDICTS_EN[2], '=COUNTIF(%s,"%s")' % (body, VERDICTS_EN[2]), AMBER),
        ("ยังไม่ได้พิจารณา", "=COUNTBLANK(%s)" % body, GREY),
    ]
    for index, (label, formula, colour) in enumerate(summary):
        excel_row = summary_row + 1 + index
        ws.merge_cells(start_row=excel_row, start_column=1, end_row=excel_row, end_column=2)
        ws.merge_cells(start_row=excel_row, start_column=3, end_row=excel_row,
                       end_column=6 if tech else 5)
        ws.cell(row=excel_row, column=1, value=label).font = Font(name=font_name, size=16)
        ws.cell(row=excel_row, column=1).alignment = Alignment(horizontal="right")
        value = ws.cell(row=excel_row, column=3, value=formula)
        value.font = Font(name=font_name, size=16, bold=True,
                          color=black if plain else colour)
        value.alignment = Alignment(horizontal="center")

    signature_row = summary_row + len(summary) + 2
    ws.merge_cells(start_row=signature_row, start_column=1, end_row=signature_row,
                   end_column=6 if tech else 5)
    cell = ws.cell(row=signature_row, column=1,
                   value="ลงชื่อ " + "." * 54 + " ผู้ยื่นข้อเสนอ          ลงชื่อ " + "." * 54 + " กรรมการตรวจรับ")
    cell.font = Font(name=font_name, size=16)
    cell.alignment = center
    ws.row_dimensions[signature_row].height = 34

    ws.page_setup.orientation = "landscape"
    ws.page_setup.paperSize = 9
    ws.sheet_properties.pageSetUpPr = PageSetupProperties(fitToPage=True)
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    ws.print_title_rows = "1:%d" % header_row

    if bom_rows:
        build_bom_sheet(wb, bom_rows, font_name, plain)

    wb.save(out_path)
    return out_path


# ---------------------------------------------------------------- mirror

def find_section(ws, section):
    start = None
    for row in range(1, ws.max_row + 1):
        value = ws.cell(row=row, column=1).value
        if value is None:
            continue
        if str(value).strip() == section:
            start = row
            break
    if start is None:
        raise SystemExit("section %s not found in column A" % section)

    end = ws.max_row
    pattern = re.compile(r"^\d+(\.\d+)+$")
    for row in range(start + 1, ws.max_row + 1):
        value = ws.cell(row=row, column=1).value
        if value and pattern.match(str(value).strip()) and not str(value).strip().startswith(section + "."):
            end = row - 1
            break
    return start, end


def fill_mirror(template, sheet, section, rows, out_path, vocab, note_column, mode="full", bom_rows=None):
    wb = openpyxl.load_workbook(template)
    ws = wb[sheet]
    start, end = find_section(ws, section)

    candidates = []
    for row in range(start, end + 1):
        identifier = ws.cell(row=row, column=1).value
        requirement = ws.cell(row=row, column=2).value
        if requirement:
            candidates.append({"row": row, "id": str(identifier or "").strip(),
                               "requirement": str(requirement).strip()})

    used = set()
    filled = 0
    gap_rows = []
    cleared = []
    for row in rows:
        best = None
        best_score = 0.0
        for candidate in candidates:
            if candidate["row"] in used:
                continue
            id_match = row.get("id", "").strip() == candidate["id"]
            score = difflib.SequenceMatcher(
                None, row.get("requirement", ""), candidate["requirement"]).ratio()
            if id_match:
                score += 0.35
            if score > best_score:
                best, best_score = candidate, score
        if best is None or best_score < 0.55:
            raise SystemExit("cannot place clause %s (%s...)" % (row.get("id"), row.get("requirement", "")[:50]))
        used.add(best["row"])
        status = normalise(row.get("status", ""), vocab)
        note = row.get("note", "")
        ws.cell(row=best["row"], column=3, value=row.get("proposed", ""))
        existing = ws.cell(row=best["row"], column=4).value
        if status:
            ws.cell(row=best["row"], column=4, value=status)
        elif existing not in (None, "") and str(existing).strip() not in (
                VERDICTS_EN + VERDICTS_TH):
            token = str(existing).strip()
            if token.lower() in ("done", "undone"):
                cleared.append(token)
            else:
                note = ("ค่าเดิมใน template: %s (ล้างแล้ว รอตรวจ)" % token
                        + (" — " + note if note else ""))
            ws.cell(row=best["row"], column=4).value = None
        ws.cell(row=best["row"], column=5, value=row.get("evidence", ""))
        if note_column:
            ws.cell(row=best["row"], column=note_column, value=note)
        filled += 1
        if vocab == "en":
            pass_verdict = VERDICTS_EN[0]
        else:
            pass_verdict = VERDICTS_TH[0]
        if status and status != pass_verdict:
            gap_rows.append((row.get("id"), best["requirement"], status,
                             note, row.get("evidence", "")))

    header_row = None
    for row in range(1, start):
        if str(ws.cell(row=row, column=1).value or "").strip() == "อ้างถึงข้อ":
            header_row = row
    if note_column and header_row:
        ws.cell(row=header_row, column=note_column, value="หมายเหตุ")

    if mode == "full":
        add_gap_sheet(wb, gap_rows, vocab)

    if bom_rows:
        build_bom_sheet(wb, bom_rows, DEFAULT_FONT, True)

    wb.save(out_path)
    return filled, gap_rows, cleared


def add_gap_sheet(wb, gap_rows, vocab):
    title = "สรุป"
    if title in wb.sheetnames:
        del wb[title]
    ws = wb.create_sheet(title)
    ws.sheet_view.showGridLines = False
    headers = ["ข้อ", "ข้อกำหนด (ย่อ)", "ผลการพิจารณา", "เหตุผล / สิ่งที่ขาด", "การดำเนินการ", "ผลกระทบ"]
    widths = [12, 55, 18, 45, 45, 14]
    for index, text in enumerate(headers, start=1):
        cell = ws.cell(row=1, column=index, value=text)
        cell.font = Font(name=DEFAULT_FONT, size=14, bold=True, color="FFFFFFFF")
        cell.fill = PatternFill("solid", fgColor=NAVY)
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        ws.column_dimensions[get_column_letter(index)].width = widths[index - 1]

    for offset, (clause, requirement, status, note, evidence) in enumerate(gap_rows, start=2):
        values = [clause, requirement[:200], status, note or evidence,
                  "ขอเอกสารยืนยัน / ตรวจสอบเพิ่มเติม" if status == "ต้องตรวจสอบ" else "แก้ไขข้อเสนอ",
                  "ราคา" if "license" in (note or "").lower() else "ไม่มี"]
        for index, value in enumerate(values, start=1):
            ws.cell(row=offset, column=index, value=value).alignment = Alignment(
                vertical="top", wrap_text=True)
    ws.freeze_panes = "A2"


# ---------------------------------------------------------------- audit

def audit(path):
    wb = openpyxl.load_workbook(path, data_only=False)
    findings = []
    for ws in wb:
        if ws.title in ("BOM", "สรุป"):
            continue
        header_row = None
        verdict_col = None
        for row in range(1, min(15, ws.max_row + 1)):
            for column in range(1, ws.max_column + 1):
                text = str(ws.cell(row=row, column=column).value or "")
                if any(key in text for key in ("ผลการพิจารณา", "เปรียบเทียบข้อกำหนด", "ตรงตามข้อกำหนด")):
                    header_row, verdict_col = row, column
                    break
            if verdict_col:
                break
        if not verdict_col:
            findings.append("%s: no verdict column detected" % ws.title)
            continue
        counts = Counter()
        banned = []
        blank_requirements = 0
        for row in range(header_row + 1, ws.max_row + 1):
            requirement = ws.cell(row=row, column=2).value
            value = ws.cell(row=row, column=verdict_col).value
            if not requirement:
                continue
            if value is None or str(value).strip() == "":
                blank_requirements += 1
                continue
            text = str(value).strip()
            counts[text] += 1
            if text in BANNED:
                banned.append("row %d: %r" % (row, text))
        findings.append("%s: header row %d, verdict col %s, %s" % (
            ws.title, header_row, get_column_letter(verdict_col),
            dict(counts)))
        if banned:
            findings.append("  banned verdict tokens: %s" % "; ".join(banned[:10]))
        if blank_requirements:
            findings.append("  %d requirement row(s) without verdict" % blank_requirements)
        if ws.freeze_panes and ws.freeze_panes not in ("A2", "A3", "A4", "A5", "B5", "C5"):
            findings.append("  freeze pane at %s - move it under the header" % ws.freeze_panes)
    print("\n".join(findings))
    return 1 if any("banned" in line for line in findings) else 0


# ---------------------------------------------------------------- inventory

def analyze(rows):
    """Check AND/OR logic and numeric coverage per clause."""
    warnings = 0
    print("%-8s %-4s %-4s %-16s %s" % ("clause", "AND", "OR", "numbers", "finding"))
    for row in rows:
        requirement = row.get("requirement", "") or ""
        # "หรือดีกว่า" is a TOR idiom (or better), not an alternative list
        requirement = requirement.replace("หรือดีกว่า", " ")
        blob = " ".join([row.get("evidence", "") or "", row.get("proposed", "") or "",
                         row.get("note", "") or "", row.get("tech", "") or ""]).replace(",", "")
        ands = len(re.findall(r"และ", requirement))
        ors = len(re.findall(r"หรือ", requirement))
        ambiguous = "และ/หรือ" in requirement
        numbers = list(dict.fromkeys(re.findall(r"\d[\d,]*(?:\.\d+)?", requirement)))
        missing = [n for n in numbers if n.replace(",", "") not in blob]

        findings = []
        if ambiguous:
            findings.append("AMBIGUOUS และ/หรือ - ask which reading applies")
        if ands and missing:
            findings.append("AND clause: no evidence for %s" % ", ".join(missing))
        if ors and not (row.get("note") or "").strip():
            findings.append("OR clause: หมายเหตุ must name the alternative offered")
        if (str(row.get("status", "")).strip() in ("Comply", "ตรงตามข้อกำหนด")
                and not (row.get("tech") or "").strip()):
            findings.append("no คำอธิบายเชิงเทคนิค - explain how the model meets the clause")
        if missing and ands:
            warnings += 1
        if ambiguous or (ors and not (row.get("note") or "").strip()):
            warnings += 1
        if (str(row.get("status", "")).strip() in ("Comply", "ตรงตามข้อกำหนด")
                and not (row.get("tech") or "").strip()):
            warnings += 1

        print("%-8s %-4d %-4d %-16s %s" % (
            row.get("id", ""), ands, ors,
            "%d/%d" % (len(numbers) - len(missing), len(numbers)),
            "; ".join(findings) if findings else "ok"))

    print("\n%d clause(s) need attention." % warnings)
    return 1 if warnings else 0


def bundle(files, dest):
    """Copy every cited source into the deliverable folder and log provenance."""
    import glob as globmod
    import hashlib
    import shutil

    os.makedirs(dest, exist_ok=True)
    expanded = []
    for pattern in files:
        hits = globmod.glob(pattern)
        expanded.extend(hits or [pattern])

    rows = []
    for path in expanded:
        if not os.path.isfile(path):
            print("skip (not found): %s" % path)
            continue
        name = re.sub(r"\s+", " ", os.path.basename(path)).strip()
        target = os.path.join(dest, name)
        if os.path.abspath(path) != os.path.abspath(target):
            shutil.copy2(path, target)
        with open(path, "rb") as handle:
            digest = hashlib.sha256(handle.read()).hexdigest()
        pages = ""
        if name.lower().endswith(".pdf"):
            try:
                import fitz
                pages = fitz.open(path).page_count
            except Exception:
                pages = "?"
        rows.append({
            "file": name,
            "pages": pages,
            "bytes": os.path.getsize(path),
            "sha256": digest,
            "original_path": os.path.abspath(path),
        })

    csv_path = os.path.join(dest, "_SOURCES.csv")
    with open(csv_path, "w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=["file", "pages", "bytes", "sha256", "original_path"])
        writer.writeheader()
        for row in rows:
            writer.writerow(row)
    print("%d source file(s) copied to %s" % (len(rows), dest))
    print("provenance -> %s" % csv_path)
    return 0


def inventory(kb_dir, product):
    fitz = require("fitz", "PyMuPDF", "pymupdf")

    if not os.path.isdir(kb_dir):
        raise SystemExit("KB directory not found: %s" % kb_dir)
    hits = []
    for root, _, files in os.walk(kb_dir):
        for name in files:
            if name.lower().endswith(".pdf") and product.lower() in (name + root).lower():
                path = os.path.join(root, name)
                try:
                    pages = fitz.open(path).page_count
                except Exception:
                    pages = "?"
                hits.append((name, pages, path))
    if not hits:
        print("no PDF matched %r in %s" % (product, kb_dir))
        return 0
    for name, pages, path in hits:
        print("%-70s %3s pages  %s" % (name[:70], pages, path))
    print("\n%d file(s). Cite as: <file> (น.<page>) - the spec itself goes to คำอธิบายเชิงเทคนิค" % len(hits))
    return 0


# ---------------------------------------------------------------- main

def load_rows(path):
    with open(path, encoding="utf-8-sig") as handle:
        rows = json.load(handle)
    return rows


def main():
    parser = argparse.ArgumentParser(description="Build and audit comply workbooks")
    sub = parser.add_subparsers(dest="command", required=True)

    house = sub.add_parser("house")
    house.add_argument("--rows", required=True)
    house.add_argument("--out", required=True)
    house.add_argument("--title", default="ตารางแสดงรายละเอียดคุณลักษณะเฉพาะ (Compliance Table)")
    house.add_argument("--subtitle", default="")
    house.add_argument("--vocab", choices=["en", "th"], default="en")
    house.add_argument("--font", default=DEFAULT_FONT)   # TOR_COMPLY_FONT_NAME overrides
    house.add_argument("--style", choices=["plain", "house"], default="plain",
                       help="plain = black and white table (default); house = coloured header/zebra")
    house.add_argument("--mode", choices=["map", "full"], default="full")
    house.add_argument("--bom", default=None,
                       help="bom.xlsx / bom.csv / bom.json -> adds the BOM summary sheet")
    house.add_argument("--tech", dest="tech", action="store_true", default=True,
                       help="sixth column คำอธิบายเชิงเทคนิค from rows[].tech (default on)")
    house.add_argument("--no-tech", dest="tech", action="store_false",
                       help="drop the technical-explanation column")
    house.add_argument("--title-block", action="store_true",
                       help="add the title/subtitle/sign-date rows above the table (off by default)")

    mirror = sub.add_parser("mirror")
    mirror.add_argument("--template", required=True)
    mirror.add_argument("--sheet", default=None)
    mirror.add_argument("--section", required=True)
    mirror.add_argument("--rows", required=True)
    mirror.add_argument("--out", required=True)
    mirror.add_argument("--vocab", choices=["en", "th"], default="th")
    mirror.add_argument("--note-col", type=int, default=6)
    mirror.add_argument("--mode", choices=["map", "full"], default="full")
    mirror.add_argument("--bom", default=None,
                        help="bom.xlsx / bom.csv / bom.json -> adds the BOM summary sheet")

    audit_cmd = sub.add_parser("audit")
    audit_cmd.add_argument("--xlsx", required=True)

    inv = sub.add_parser("inventory")
    inv.add_argument("--kb", required=True)
    inv.add_argument("--product", required=True)

    bun = sub.add_parser("bundle")
    bun.add_argument("--dest", required=True)
    bun.add_argument("--files", nargs="+", required=True)

    ana = sub.add_parser("analyze")
    ana.add_argument("--rows", required=True)

    tmpl = sub.add_parser("bom-template")
    tmpl.add_argument("--out", required=True)

    args = parser.parse_args()

    if args.command == "bom-template":
        raise SystemExit(bom_template(args.out))
    if args.command == "analyze":
        raise SystemExit(analyze(load_rows(args.rows)))
    if args.command == "bundle":
        raise SystemExit(bundle(args.files, args.dest))
    if args.command == "inventory":
        raise SystemExit(inventory(args.kb, args.product))
    if args.command == "audit":
        raise SystemExit(audit(args.xlsx))

    rows = load_rows(args.rows)
    mode = getattr(args, "mode", "full")
    bom_rows = load_bom(args.bom) if getattr(args, "bom", None) else None
    if bom_rows:
        print("BOM check:")
        bom_issues = check_bom(bom_rows, rows)
        print("  %d issue(s)" % bom_issues)
    problems = check_rows(rows, args.vocab, mode)
    if problems:
        print("BLOCKED - fix these rows first:")
        for problem in problems:
            print("  " + problem)
        raise SystemExit(2)

    if args.command == "house":
        build_house(rows, args.out, args.title, args.subtitle, args.vocab, args.font,
                    getattr(args, "style", "plain"), bom_rows,
                    getattr(args, "title_block", False), getattr(args, "tech", False))
        print("%d rows -> %s (%s mode)" % (len(rows), args.out, mode))
    else:
        sheet = args.sheet or openpyxl.load_workbook(args.template).sheetnames[0]
        filled, gaps, cleared = fill_mirror(args.template, sheet, args.section, rows, args.out,
                                            args.vocab, args.note_col, mode, bom_rows)
        print("%d rows filled in %s, %d gap row(s) -> %s (%s mode)"
              % (filled, args.section, len(gaps), args.out, mode))
        if cleared:
            print("cleared non-vocabulary template markers: %d (%s)"
                  % (len(cleared), ", ".join(sorted(set(cleared)))))

    sidecar = os.path.splitext(args.out)[0] + "_rows.csv"
    with open(sidecar, "w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=["id", "requirement", "proposed", "status", "evidence", "note", "tech"])
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row.get(key, "") for key in writer.fieldnames})
    print("row snapshot -> %s" % sidecar)


if __name__ == "__main__":
    main()
