#!/usr/bin/env python3
"""Annotate vendor evidence PDFs and merge them per TOR section.

Marks: red square around the proving sentence, yellow highlight on the same
words, clause number outside the box, optional Thai note, footer with merged
page number + original source page. First page is a generated index.

Usage:
    python annotate_evidence.py job.json

Exit code 1 when any clause cannot be located on its page (nothing is written).
See reference/annotation.md for the job schema.
"""
import csv
import json
import os
import sys

import fitz

sys.stdout.reconfigure(encoding="utf-8")

RED = (0.85, 0.0, 0.0)
YELLOW = (1.0, 1.0, 0.0)
FOOTER_GREY = (0.25, 0.25, 0.25)
NAVY = (0.12, 0.22, 0.39)

# TH Sarabun New is a 16 pt body face - at 6.5 pt the clause labels were unreadable.
# Every size the tool prints can be overridden per job with {"sizes": {...}}.
DEFAULT_SIZES = {"label": 12, "note": 12, "footer": 16, "caption": 10}

# A per-user install of TH Sarabun New lives under LOCALAPPDATA, not C:\Windows\Fonts,
# so both locations are probed before falling back to a generic Thai-capable face.
THAI_FONTS = [
    os.path.expandvars(r"%LOCALAPPDATA%\Microsoft\Windows\Fonts\THSarabunNew.ttf"),
    r"C:\Windows\Fonts\THSarabunNew.ttf",
    r"C:\Windows\Fonts\THSarabun.ttf",
    os.path.expandvars(r"%LOCALAPPDATA%\Microsoft\Windows\Fonts\THSarabun.ttf"),
    r"C:\Windows\Fonts\LeelawUI.ttf",
    r"C:\Windows\Fonts\tahoma.ttf",
    r"C:\Windows\Fonts\arial.ttf",
]


def thai_font():
    for path in THAI_FONTS:
        if os.path.exists(path):
            return path
    return None


def locate(page, terms, x_min=None, x_max=None):
    """Return (rect, term, quads) for the first acceptable hit, else (None, None, None)."""
    for term in terms:
        quads = page.search_for(term, quads=True)
        for quad in quads:
            rect = quad.rect
            if x_min is not None and rect.x0 < x_min:
                continue
            if x_max is not None and rect.x1 > x_max:
                continue
            return rect, term, quads
    return None, None, None


def measure(text, fontfile, size):
    try:
        if fontfile:
            return fitz.Font(fontfile=fontfile).text_length(text, fontsize=size)
    except Exception:
        pass
    return fitz.get_text_length(text, fontname="helv", fontsize=size)


def ensure_font(page, fontfile):
    if not fontfile:
        return "helv"
    try:
        page.insert_font(fontname="THAI", fontfile=fontfile)
        return "THAI"
    except Exception:
        return "helv"


def mark(page, rect, quads, labels, notes, fontfile, rect_mode=False, placed=None, sizes=None):
    """Draw the evidence marks as real PDF annotations (editable in Foxit/Acrobat).

    Box      -> Square annotation
    Label    -> FreeText annotation, one line per clause, stacked in one box
    Note     -> FreeText annotation
    Evidence -> Highlight annotation on the found quads

    Nothing is burned into the page content, so every mark can be selected, moved and
    re-worded in a PDF editor. Returns the notes that could not be placed.
    """
    sizes = sizes or DEFAULT_SIZES
    label_size = float(sizes.get("label", 12))
    note_size = float(sizes.get("note", 12))
    thai = ensure_font(page, fontfile)
    labels = [str(l) for l in (labels or []) if str(l).strip()]
    notes = notes or []

    box = fitz.Rect(rect.x0 - 3, rect.y0 - 3, rect.x1 + 3, rect.y1 + 3)

    square = page.add_rect_annot(box)
    # A region box (rect mode) marks an area with no quotable text - a screenshot, an
    # image-only page or a table block - so it draws a frame only. Painting it yellow would
    # hide the very pixels the committee has to read. Text finds keep box + highlight.
    square.set_colors(stroke=RED)
    square.set_border(width=1.2)
    square.update()

    if not rect_mode:
        for quad in quads:
            if fitz.Rect(quad.rect).intersects(rect):
                highlight = page.add_highlight_annot(quad)
                highlight.set_colors(stroke=YELLOW)
                highlight.set_opacity(0.6)
                highlight.update()

    if not labels:
        # a second evidence box for a clause already labelled: box + highlight only
        return []

    line_h = label_size * 1.45
    badge_w = max(measure(label, fontfile, label_size) for label in labels) + label_size * 0.6
    badge_w = max(14.0, badge_w)
    badge_h = max(12.0, line_h * len(labels) + label_size * 0.6)
    y0 = rect.y0 + max(0, (rect.height - badge_h) / 2)

    words = [fitz.Rect(w[:4]) for w in page.get_text("words")]
    taken = list(placed or [])

    clearance = 3.0

    def free(x, y):
        band = fitz.Rect(x, y, x + badge_w, y + badge_h)
        if band.x0 < 2 or band.y0 < 2 or band.y1 > page.rect.height - 32:
            return None
        probe = fitz.Rect(band.x0 - clearance, band.y0 - clearance,
                          band.x1 + clearance, band.y1 + clearance)
        for word in words:
            if probe.intersects(word):
                return None
        for other in taken:
            # labels are FreeText: their rendered text can run past the tight rect, so
            # keep twice the clearance against another label than against source text
            if fitz.Rect(probe.x0 - clearance, probe.y0 - clearance,
                         probe.x1 + clearance, probe.y1 + clearance).intersects(other):
                return None
        return band

    # Tight ring around the box: 2 pt outwards in 2 pt steps, left/right first so the
    # label sits beside the value it proves, then above/below when the row is full.
    band = None
    for gap in range(2, 26, 2):
        for x, y in ((rect.x0 - badge_w - gap, y0),
                     (rect.x1 + gap, y0),
                     (rect.x0, rect.y0 - badge_h - gap),
                     (rect.x0, rect.y1 + gap),
                     (rect.x1 - badge_w / 2, rect.y0 - badge_h - gap)):
            band = free(x, y)
            if band is not None:
                break
        if band is not None:
            break
    if band is None:
        # Nothing free in the ring: try the page margins, but still respect 	aken so two
        # clauses proved by neighbouring sentences never end up printed on top of each other.
        for margin_x in (6, page.rect.width - badge_w - 6):
            probe_y = y0
            while probe_y + badge_h < page.rect.height - 40:
                candidate = free(margin_x, probe_y)
                if candidate is not None:
                    band = candidate
                    break
                probe_y += badge_h
            if band is not None:
                break
    if band is None:                       # last resort: keep it on the page
        band = fitz.Rect(6, y0, 6 + badge_w, y0 + badge_h)

    label_text = chr(10).join(labels)
    # update() regenerates the appearance stream from /Contents, so the info text has to
    # be exactly what should be displayed or the label gets clipped/reflowed.
    label_annot = page.add_freetext_annot(
        fitz.Rect(band.x0 - 1, band.y0 - 1, band.x1 + 4, band.y1 + 3),
        label_text, fontsize=label_size, fontname=thai, text_color=RED, border_width=0,
        align=0)
    label_annot.set_info(title="TOR comply", content=label_text)
    label_annot.update()
    if placed is not None:
        placed.append(fitz.Rect(band))

    undrawn = []
    for clause, note in notes:
        if not note:
            continue
        if thai == "helv":
            undrawn.append((clause, note))
            continue
        note_w = measure(note, fontfile, note_size) * 1.15
        drawn = False
        for note_x, note_y in ((band.x1 + 4, band.y1 - note_size * 0.9),
                               (band.x1 + 4, band.y0 + note_size * 0.9),
                               (rect.x1 + 4, rect.y1 - note_size * 0.9)):
            footprint = fitz.Rect(note_x, note_y - note_size, note_x + note_w, note_y + 3)
            if footprint.x1 > page.rect.width - 4 or footprint.y1 > page.rect.height - 40:
                continue
            if any(footprint.intersects(word) for word in words):
                continue
            if any(footprint.intersects(other) for other in taken):
                continue
            note_annot = page.add_freetext_annot(footprint, note, fontsize=note_size,
                                                 fontname=thai, text_color=RED,
                                                 border_width=0, align=0)
            note_annot.set_info(title="TOR comply", content=note)
            note_annot.update()
            taken.append(footprint)
            drawn = True
            break
        if not drawn:
            undrawn.append((clause, note))
    return undrawn


def add_footer(page, label, number, total, source_caption, fontfile=None, sizes=None,
                notes=None, show_caption=False):
    sizes = sizes or DEFAULT_SIZES
    fsize = float(sizes.get("footer", 16))
    csize = float(sizes.get("caption", 10))
    note_size = float(sizes.get("note", 16))
    notes = notes or []
    width, height = page.rect.width, page.rect.height
    thai = ensure_font(page, fontfile)
    # +6 pt clearance: the source page often draws its own footer rule just above the
    # band, and it would otherwise peek out along the top edge.
    caption_h = csize * 1.6 if show_caption else 0
    # 44 pt floor keeps the white band over the source page's own footer rule, which
    # would otherwise show as a stray line above the page number.
    band_h = max(44.0, fsize * 1.7 + caption_h + len(notes) * note_size * 1.35 + 6)
    page.draw_rect(fitz.Rect(0, height - band_h, width, height), color=None, fill=(1, 1, 1),
                   overlay=True)
    for offset, note_line in enumerate(notes):
        page.insert_text((10, height - band_h + fsize * 1.15 + offset * note_size * 1.35),
                         note_line, fontsize=note_size, fontname=thai, color=RED)
    text = "%s %d / %d" % (label, number, total)
    text_width = measure(text, fontfile, fsize)
    page.insert_text(((width - text_width) / 2,
                      height - band_h + fsize * 1.15 + len(notes) * note_size * 1.35), text,
                     fontsize=fsize, fontname=thai, color=FOOTER_GREY)
    if show_caption:
        caption_width = measure(source_caption, fontfile, csize)
        page.insert_text(((width - caption_width) / 2, height - 4), source_caption,
                         fontsize=csize, fontname=thai, color=FOOTER_GREY)


def _wrap(text, font, size, width):
    words = str(text).split()
    lines, current = [], ""
    for word in words:
        candidate = (current + " " + word).strip()
        if font.text_length(candidate, fontsize=size) <= width:
            current = candidate
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines or [""]


def draw_index(page, section_title, rows, fontfile, reasons=None):
    thai = ensure_font(page, fontfile)
    font = fitz.Font(fontfile=fontfile) if fontfile else fitz.Font("helv")
    margin = 40
    width = 595 - margin * 2
    page.insert_textbox(fitz.Rect(margin, margin, 595 - margin, margin + 40),
                        section_title, fontsize=13, fontname=thai, fontfile=fontfile,
                        color=NAVY, align=0)
    page.insert_textbox(fitz.Rect(margin, margin + 34, 595 - margin, margin + 52),
                        "ดัชนีหลักฐานและเหตุผลที่ผ่าน (Evidence index — why it complies)",
                        fontsize=9, fontname=thai, fontfile=fontfile,
                        color=FOOTER_GREY, align=0)

    y = margin + 66
    page.insert_text((margin, y + 9), "ข้อ", fontsize=8, fontname=thai, color=FOOTER_GREY)
    page.insert_text((margin + 45, y + 9), "หน้า", fontsize=8, fontname=thai, color=FOOTER_GREY)
    page.insert_text((margin + 90, y + 9), "หลักฐาน (เอกสาร / หน้าเดิม) และเหตุผลที่ผ่าน",
                     fontsize=8, fontname=thai, color=FOOTER_GREY)
    y += 14
    page.draw_line(fitz.Point(margin, y), fitz.Point(595 - margin, y), color=FOOTER_GREY, width=0.5)
    y += 4

    if reasons:
        groups = {}
        for row in rows:
            groups.setdefault(row["clause"], []).append(row)
        for clause, items in groups.items():
            pages = ", ".join(str(p) for p in sorted({item["merged_page"] for item in items}))
            source = items[0]
            caption = "%s น.%s" % (source["source_doc"], source["source_page"])
            reason = reasons.get(clause, "")
            lines = _wrap(reason, font, 7.5, width - 95)
            row_height = 14 + 9 * len(lines)
            if y + row_height > 800:
                break
            page.insert_text((margin, y + 8), clause, fontsize=8, fontname=thai,
                             color=(0, 0, 0))
            page.insert_text((margin + 45, y + 8), pages, fontsize=7.5, fontname=thai,
                             color=(0, 0, 0))
            page.draw_line(fitz.Point(margin + 86, y + 2), fitz.Point(margin + 86, y + row_height - 4),
                           color=(0.8, 0.8, 0.8), width=0.3)
            page.insert_text((margin + 92, y + 8), caption, fontsize=7, fontname=thai,
                             color=FOOTER_GREY)
            text_y = y + 18
            for line in lines:
                page.insert_text((margin + 92, text_y), line, fontsize=7.5, fontname=thai,
                                 color=(0, 0, 0))
                text_y += 9
            y += row_height
    else:
        for row in rows:
            if y > 780:
                break
            page.insert_text((margin, y + 9), row["clause"], fontsize=8, fontname=thai,
                             color=(0, 0, 0))
            page.insert_text((margin + 45, y + 9), str(row["merged_page"]), fontsize=8,
                             fontname=thai, color=(0, 0, 0))
            caption = "%s น.%s" % (row["source_doc"], row["source_page"])
            page.insert_text((margin + 90, y + 9), caption, fontsize=8, fontname=thai,
                             color=(0, 0, 0))
            y += 13


def scan(job_path):
    """Report which source pages have no text layer (screen captures need explicit rects)."""
    with open(job_path, encoding="utf-8") as handle:
        job = json.load(handle)
    for src in job["sources"]:
        doc = fitz.open(src["file"])
        print("%s  %s  (%d pages)" % (src["id"], os.path.basename(src["file"]), doc.page_count))
        for index, page in enumerate(doc):
            chars = len(page.get_text().strip())
            images = len(page.get_images(full=True))
            flag = "  <-- IMAGE-ONLY: give each clause a rect" if chars < 40 and images else ""
            print("   p%-3d chars=%-6d images=%-3d%s" % (index + 1, chars, images, flag))


def main():
    if len(sys.argv) == 3 and sys.argv[1] == "--scan":
        scan(sys.argv[2])
        return
    if len(sys.argv) != 2:
        raise SystemExit("usage: python annotate_evidence.py job.json [--scan job.json]")
    with open(sys.argv[1], encoding="utf-8") as handle:
        job = json.load(handle)

    out_pdf = job["out_pdf"]
    out_dir = os.path.dirname(os.path.abspath(out_pdf))
    os.makedirs(out_dir, exist_ok=True)
    fontfile = thai_font()
    sizes = dict(DEFAULT_SIZES)
    sizes.update(job.get("sizes") or {})
    show_caption = bool(job.get("footer_caption", False))

    sources = {src["id"]: {"file": src["file"], "doc": fitz.open(src["file"])}
               for src in job["sources"]}

    hits = []
    unmatched = []
    for item in job["items"]:
        source = sources[item["source"]]
        if item.get("rect"):
            page_index = (item.get("page") or 1) - 1
            page = source["doc"][page_index]
            rect = fitz.Rect(*item["rect"])
            quad = fitz.Quad(fitz.Point(rect.x0, rect.y0), fitz.Point(rect.x1, rect.y0),
                             fitz.Point(rect.x0, rect.y1), fitz.Point(rect.x1, rect.y1))
            hits.append({"item": item, "page_index": page_index, "rect": rect,
                         "quads": [quad], "term": "rect"})
            continue
        candidates = [item["page"] - 1] if item.get("page") else range(source["doc"].page_count)
        found = None
        for page_index in candidates:
            page = source["doc"][page_index]
            rect, term, quads = locate(page, item["search"], item.get("x_min"), item.get("x_max"))
            if rect is not None:
                found = (page_index, rect, term, quads)
                break
        if found is None:
            unmatched.append(item)
            continue
        page_index, rect, term, quads = found
        hits.append({"item": item, "page_index": page_index, "rect": rect, "quads": quads,
                     "term": term})

    if unmatched:
        path = os.path.join(out_dir, "_unmatched.csv")
        with open(path, "w", newline="", encoding="utf-8-sig") as handle:
            writer = csv.DictWriter(handle, fieldnames=["clause", "source", "page", "search"])
            writer.writeheader()
            for item in unmatched:
                writer.writerow({"clause": item["clause"], "source": item["source"],
                                 "page": item.get("page"), "search": " | ".join(item["search"])})
        print("UNMATCHED %d clause(s) -> %s" % (len(unmatched), path))
        for item in unmatched:
            print("  %s  %s" % (item["clause"], " | ".join(item["search"])))
        raise SystemExit(1)

    # Clauses proved by the same sentence share one box and one stacked label, so 4.1.17
    # and 4.2.17 never end up in two different corners of the page.
    groups = {}
    order = []
    for hit in hits:
        rect = hit["rect"]
        key = (hit["item"]["source"], hit["page_index"], round(rect.x0, 1),
               round(rect.y0, 1), round(rect.x1, 1), round(rect.y1, 1))
        if key not in groups:
            groups[key] = []
            order.append(key)
        groups[key].append(hit)

    plan = []
    for key in order:
        page_key = (key[0], key[1])
        if page_key not in plan:
            plan.append(page_key)
    page_of = {key: index + 1 for index, key in enumerate(plan)}

    index_needed = job.get("index_page", False)
    offset = 1 if index_needed else 0
    total_pages = len(plan) + offset

    out = fitz.open()
    for source_id, page_index in plan:
        out.insert_pdf(sources[source_id]["doc"], from_page=page_index, to_page=page_index)

    placed = {}
    pending_notes = {}
    matched = []
    for key in order:
        group = groups[key]
        source_id, page_index = key[0], key[1]
        out_page = out[page_of[(source_id, page_index)] - 1]
        labels = [hit["item"]["clause"] for hit in group
                  if not hit["item"].get("no_label")]
        notes = [(hit["item"]["clause"], hit["item"].get("note", "")) for hit in group
                 if hit["item"].get("note")]
        undrawn = mark(out_page, group[0]["rect"], group[0]["quads"], labels, notes, fontfile,
                       rect_mode=bool(group[0]["item"].get("rect")),
                       placed=placed.setdefault((source_id, page_index), []), sizes=sizes)
        if undrawn:
            pending_notes.setdefault((source_id, page_index), []).extend(
                "%s  %s" % (clause, note) for clause, note in undrawn)
        for hit in group:
            matched.append({"item": hit["item"], "page_index": page_index, "term": hit["term"],
                            "labels": len(labels)})

    label = job.get("footer_label", "หน้าที่")
    for plan_index, (source_id, page_index) in enumerate(plan):
        caption = "%s น.%d" % (os.path.basename(sources[source_id]["file"]), page_index + 1)
        page_notes = pending_notes.get((source_id, page_index), [])
        if page_notes:
            page_notes = ["หมายเหตุ:"] + ["  " + line for line in page_notes]
        add_footer(out[plan_index], label, plan_index + 1 + offset, total_pages, caption,
                   fontfile, sizes=sizes, notes=page_notes, show_caption=show_caption)

    manifest = []
    reasons = job.get("reasons", {})
    for row in matched:
        item = row["item"]
        key = (item["source"], row["page_index"])
        manifest.append({
            "clause": item["clause"],
            "requirement": item.get("requirement", ""),
            "source_doc": os.path.basename(sources[item["source"]]["file"]),
            "source_page": row["page_index"] + 1,
            "merged_page": page_of[key] + offset,
            "search_text": row["term"],
            "note": item.get("note", ""),
            "reason": reasons.get(item["clause"], ""),
            "tier": item.get("tier", "T1"),
        })

    if index_needed:
        out.insert_page(0, width=595, height=842)
        draw_index(out[0], job.get("section_title", "หลักฐานอ้างอิง"), manifest, fontfile,
                   job.get("reasons"))
        add_footer(out[0], label, 1, total_pages, "ดัชนีหลักฐาน (evidence index)", fontfile,
                   sizes=sizes, show_caption=show_caption)

    out.save(out_pdf, garbage=3, deflate=True)
    out.close()

    csv_path = os.path.splitext(out_pdf)[0] + "_manifest.csv"
    fields = ["clause", "requirement", "source_doc", "source_page", "merged_page",
              "search_text", "note", "reason", "tier"]
    with open(csv_path, "w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in manifest:
            writer.writerow({key: row[key] for key in fields})

    print("%d clauses annotated, %d unique box(es), %d pages -> %s"
          % (len(manifest), len(order), total_pages, out_pdf))
    print("manifest -> %s" % csv_path)


if __name__ == "__main__":
    main()
