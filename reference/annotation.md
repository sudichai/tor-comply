# Evidence annotation and merge

Goal: a committee member opens one PDF, sees the clause number next to a red box, and can confirm the claim in under ten seconds — and can still find the same sentence in the original datasheet.

## Marks

| Mark | Implementation | Purpose |
|---|---|---|
| Red box | **Square annotation**, stroke `(0.85, 0, 0)`, width 1.2, rect expanded 3 pt around the sentence, `/Contents` carries the clause id(s). On a **region** (rect mode: screenshot, image-only page, table block) the box is drawn **without fill or highlight** - the yellow would hide the pixels the committee must read | "this is the line (or the area) that proves the clause", and it can be moved or reworded in Foxit/Acrobat |
| Yellow highlight | real PDF **Highlight** annotation over the same quads, colour `(1, 1, 0)`, opacity 0.6 — never a filled rectangle, so the source text stays readable underneath. **Text finds only**: a region box has no quads to highlight, so it stays a bare frame | marks the phrase on screen; a viewer set to "document only" omits annotations, so print "document and markups" |
| Clause label | **FreeText annotation**, 12 pt TH Sarabun New, in a 2–24 pt ring around the box (left edge first, then right, then above/below, 2 pt per step, 3 pt clearance from any word). Clauses proved by the same sentence share one box and are **stacked in one label** (`4.1.1` over `4.2.1`) | keeps the number next to the value it proves, keeps siblings together, and stays editable as a text object |
| Thai note | **FreeText annotation**, TH Sarabun New 12 pt; tried beside the label, then under it, then right of the box, only where the padded footprint touches no text. When no clean spot exists it is listed in that page's footer under `หมายเหตุ:` | states the offered quantity, e.g. `เสนอเป็นจำนวน 4 หน่วย` |
| Footer | white band, centred: `หน้าที่ <n>` (no total-page suffix) then `<source doc> น.<orig page>`; when an index page is generated it gets `หน้าที่ 1`; notes that could not sit by their label are reprinted here at the left, one per line | merged-page navigation, provenance, and a home for every note |
| Optional header | section title (e.g. `4.2.3 ระบบตรวจจับ…NDR`) top-left | orientation in a 30-page bundle |

Every string this tool writes into a PDF — clause labels, notes, footer, index — uses TH Sarabun New at 12 pt for labels and notes, 16 pt for the footer (override per job with `"sizes"`), resolved from the per-user font folder first (`%LOCALAPPDATA%\Microsoft\Windows\Fonts`), then `C:\Windows\Fonts`, then Leelawadee UI / Tahoma / Arial.

All four marks are real PDF annotations, never burned into the page content, so they can be selected, moved and re-worded in Foxit or Acrobat. The trade-off: printing must use "document and markups" (a plain "document only" print drops every mark), and a viewer with annotation display switched off will show a clean datasheet.

Red and yellow always sit on the same sentence. Red never means "fail" and yellow never means "pass" — the verdict lives in the workbook.

## Merge rules

- **One merged PDF for the whole TOR package** (`evidence-<product>-<section>-<date>.pdf`), not one per section and never one per source document: the committee opens a single file and every workbook citation points into it. Split only when the package is too large for one file, and say so in the workbook.
- First page is a generated index: clause id → merged page → source document + page.
- Source pages are copied at full size, unmodified except the marks; never crop away the datasheet header (it identifies the model).
- Original page numbers are never renumbered away: the footer keeps both numbers.
- File name: `evidence-<Product>-<section>-<YYYY-MM-DD>.pdf`.
- `_manifest.csv` columns: `clause, requirement, source_doc, source_page, merged_page, search_text, note, tier`.

## job.json schema

```json
{
  "out_pdf": "…/comply/evidence-AthenaNDR-4.2.3-2026-11-24.pdf",
  "section_title": "4.2.3 ระบบตรวจจับเฝ้าระวังและตอบสนองต่อภัยคุกคามทางไซเบอร์บนเครือข่าย (NDR)",
  "footer_label": "หน้าที่",
  "index_page": false,
  "close_on": "section",
  "sources": [
    {"id": "DS", "file": "Knowledge Base/Sangfor/NDR/sangfor-athena-ndr-datasheet.pdf"}
  ],
  "reasons": {
    "4.2.3.1.1": "TOR กำหนด ≥500 Mbps — datasheet น.3 ระบุ Up to 500Mb (STA-50) จึงผ่าน"
  },
  "items": [
    {"clause": "4.2.3.1.1", "source": "DS", "page": 3, "search": ["Up to 500Mb"],
     "note": "เสนอจำนวน 11 ชุด", "requirement": "Throughput ≥ 500 Mbps"}
  ]
}
```

`reasons` is optional but expected in full mode: one short sentence per clause explaining **why** the highlighted line satisfies the requirement (`TOR กำหนด X — datasheet ระบุ Y จึงผ่าน`). It is printed in the index next to the clause, so a reviewer never has to infer the logic from a box.

Rules for `search`:

- One entry per box; the first hit on the page wins. Provide `x_min`/`x_max` when a datasheet prints several model columns and the text repeats.
- Use the shortest string that is unique on that page (`Up to 500Mb`, not `500`).
- If nothing is found, the script writes the item to `_unmatched.csv` and exits non-zero — a missing box is a mapping error, never something to skip silently.

## Screen captures — no text layer

A capture has nothing to search, so give the item explicit coordinates instead:

```json
{"clause": "4.2.3.1.5", "source": "CAP", "page": 1, "rect": [393, 118, 504, 367],
 "note": "Log Types: HTTPS, HTTP, DNS, Email, SMB", "tier": "T2b"}
```

- Run `python scripts/annotate_evidence.py --scan job.json` first: it lists every source page with its text length and image count, and marks `IMAGE-ONLY` pages that need rects.
- `rect` is `[x0, y0, x1, y1]` in PDF points (page width is usually 595 or 612). Read it off the page with any viewer, or from a rendered PNG using `pt = px * 72 / dpi`.
- One screen can prove several clauses: annotate the figure once and list the clauses in the note, then cite the same page from each row.
- Capture hygiene for the workbook citation: product name + version must be visible in the image (`Stealth Threat Analytics V3.0.79C`), note says `screen capture`, and the same claim is downgraded to `ต้องตรวจสอบ` if the capture shows a different version than the one offered.

## Review pass (run before delivering)

Two scripts, both required in full mode:

```bash
python scripts/coverage_check.py --rows rows.json --keywords keywords.json --evidence evidence.pdf
python scripts/review_comply.py --xlsx comply.xlsx --evidence evidence.pdf --folder . --previews
```

`coverage_check` answers "did we highlight **everything** the TOR asked for?" — `keywords.json` maps each clause to its key terms (numbers, protocol names, feature names). A term counts only when a span containing it sits inside a highlighted region, so a box on one line of a multi-line requirement is reported as a gap. Run it until `0 keyword(s) missing`; a clause with `และ` usually needs two or three boxes, not one.

`review_comply` checks the mechanics and renders previews:

| Check | Failure it catches |
|---|---|
| Box has a highlight | a rectangle drawn on the wrong sentence |
| Box intersects page content | a box floating over blank space (wrong page) |
| Label does not cover source text | clause number hiding the words it points at |
| Footer present | missing `หน้าที่ N` (without `/ total`) after a bad merge |
| Citation resolves in-package | a page reference to a file the committee cannot open |

Marks are **burned into the page content** (translucent yellow fill + red border), not only added as PDF annotations, so they survive every viewer, print and screenshot. The highlight annotation is still written for tools that read annots.

Preview images land in `_review_previews/` next to the PDF; look at them with your own eyes before delivering — the script can prove a box exists, not that it points at the right number.

## Section merging across sources

`close_on: "section"` groups by the clause prefix before the last dot (`4.2.3`), so a bundle can mix datasheet, brochure and certificate pages as long as each item names its source. Set `"index_page": true` only for map mode: in full mode no index page is generated, because the workbook's citation column is already the evidence map.
