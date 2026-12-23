---
name: tor-comply
description: Build and audit Thai government TOR compliance packages ("ตาราง Comply" / ผนวก ก.) on Windows, macOS or Linux - same rules and workflow, plus scripts/doctor.py to check the machine, guarded imports with install hints, UTF-8 console handling and a per-platform Thai font lookup. Use when asked to "ทำ comply", "เทียบ TOR", "ตาราง Comply", "compliance matrix", or to audit an existing comply.xlsx on a machine that is not the author's.
---

# TOR Compliance (Comply) Skill

Produce a defensible TOR compliance package: a workbook where every verdict traces to a page of evidence, and an evidence PDF where every box traces back to a clause number.

## Portability

Same rules and workflow, built to run on any machine - Windows, macOS or Linux.

- Start with `python scripts/doctor.py` (macOS/Linux: `python3`). It checks the
  interpreter, the three Python packages, a Thai-capable font and a writable folder, and
  prints what is missing plus the command that fixes it.
- `python -m pip install -r requirements.txt` installs openpyxl, PyMuPDF and python-docx.
- Every script forces UTF-8 on the console and exits with an install hint instead of an
  ImportError traceback.
- Thai fonts are looked up per platform: Windows font folders, macOS `/Library/Fonts` and
  `~/Library/Fonts`, Linux `fc-match` and `/usr/share/fonts`. Override the PDF font with
  `TOR_COMPLY_FONT_FILE=/path/to/Thai.ttf`, the workbook font with
  `TOR_COMPLY_FONT_NAME=Sarabun`.
- Paths in this file are relative to the skill folder; the working directory only has to
  be where the TOR and the evidence live.

## Non-negotiables

1. **No evidence, no Comply.** A `Comply` row must cite a document + page (T1) or a captured source with URL + access date (T3). If the proof cannot be located, the verdict is `ต้องตรวจสอบ` and the gap sheet says what to request.
2. **Never invent a number.** Throughput, port count, capacity and licence terms are copied verbatim from the source, then re-read once against the source before the workbook is saved.
3. **The verdict column holds a verdict only.** `หนังสือรับรอง`, `ขอหนังสือรับรอง`, `รอเอกสาร`, `BOM` are actions, not verdicts. They go to หมายเหตุ and the verdict becomes `ต้องตรวจสอบ`.
4. **Three values only.** `Comply` / `ไม่ Comply` / `ต้องตรวจสอบ` (Thai client annex: `ตรงตามข้อกำหนด` / `ไม่ตรงตามข้อกำหนด` / `ต้องตรวจสอบ`). No `ดีกว่า`, no `Comply บางส่วน`, no blank verdicts on a finished row.
5. **`และ` means all, `หรือ` means any.** A clause joined by `และ` fails on one missing part; a clause joined by `หรือ` passes on one satisfied alternative, and หมายเหตุ must name which alternative was offered. Never read the two connectors as synonyms.
6. **Evidence is model-specific.** Cite the datasheet of the offered model, not a family page or a higher model.
7. **Language follows the TOR.** Thai TOR → Thai deliverable. English TOR → English deliverable.
8. **Existing deliverable is never overwritten.** Write to a new dated file; confirm the save location with the user first.

9. **Region boxes are frames, not highlights.** A box over a screenshot, an image-only
   page or a table block carries **no highlight**: the fill would hide the pixels the
   committee has to read. Only text finds (a sentence the tool can locate with
   `search_for`) get box + highlight. A frame-only box is a finished mark, not a defect.
   A screenshot the bid team adds is **never cropped** - it goes on the page whole, shifted
   right into a ~110 pt gutter, and the clause number is printed in that gutter as a
   FreeText annotation with a thin leader line to the frame. `search_for` sees no text on
   an image, so the tool would otherwise drop the label on top of the UI.

10. **One evidence file, one citation source, one page number.** Merge every proof - datasheet,
    brochure, screenshots exported from Word - into a single
    `evidence-<product>-<section>-<date>.pdf`. The `เอกสารอ้างอิง` cell holds the file name and
    the merged page, **nothing else**:

    ```
    evidence-NSF-7100A-4.2.3-2026-12-02.pdf (น.7)
    ```

    No quoted fragment, no `ที่มา ... น.N`. Several pages of the same file stay inside one
    group - `(น.1, น.4)` - never a second parenthesised page. The reviewer resolves every
    `(น.N)` against the evidence file, so a datasheet page tucked into that cell becomes a
    second citation and fails the build. The quote, the provenance and the reasoning go to
    `คำอธิบายเชิงเทคนิค` (rule 12). The original source page is still stamped in the PDF footer
    and recorded in `_manifest.csv`, so nothing is lost.

11. **English terms must appear verbatim.** Every Latin-script term a clause asserts about
    the product — `IP Address`, `Service Port`, `NAT`, `PAT`, `OSPF`, `BGP`, `Hot Swap`,
    `Syslog`, `REST API` — must appear in the evidence text of the cited page. A datasheet
    line that merely implies the attribute ("NAT policies with IP masquerading" for a clause
    demanding `IP Address` **and** `Service Port`) is `ต้องตรวจสอบ`, never `Comply`. Tokens that
    describe the customer's site or the clause's own scaffolding (`Cisco Nexus9000 Series`,
    `OSI Layer 3/4`, `Network Interface`, `Multimode`) are not product claims: exclude them in
    `terms.json` and say so in the row's หมายเหตุ. Enforce with `term_match.py --strict`.

12. **`คำอธิบายเชิงเทคนิค` carries the argument, not new facts.** This column says *how* the
    offered model meets the clause — the mechanism, the module, the licence, the mode — and may
    quote the source line verbatim. It may not introduce a number that is absent from the
    cited page: a figure that exists only in the explanation is an invented number, and the
    committee will ask for the page it came from. Every clause needs one; a `Comply` row with
    an empty explanation is a claim with no reasoning.

## Workflow

### Step 0 — Ask the mode first (mandatory, before touching any file)

Ask this question every time the skill is invoked, even when the task looks obvious:

> **โหมดการทำงาน: (ก) Map อย่างเดียว — จับคู่ข้อกำหนดกับหลักฐานพร้อมเลขหน้าอ้างอิง ให้คุณตรวจเอง หรือ (ข) ทำให้ทั้งหมด — ใส่ผลการพิจารณา, annotate หลักฐาน, รวม PDF, ทำสรุปช่องว่าง**

- **map-only** — extract clauses, align each clause to the evidence that answers it, write the citation and proposed text, leave the verdict blank for Gunny to review. No annotation, no merge, no gap sheet. Use when the user says "map ก่อน", "ขอดูก่อน", "เดี๋ยวผมดูเอง".
- **full** — everything: verdicts, annotated evidence bundle, index, gap sheet, QA gate.

Never assume "full" because the evidence happens to be at hand, and never assume "map-only" because the TOR is long. Wait for the answer, then state the chosen mode and the files it will write.

### Step 0.5 — Frame the job
Ask (or infer from the engagement folder): TOR file, template mode (`house` or `mirror`), language, offered product + model list. Template mode:
- `house` — no client annex; use the canonical 6-column table in `reference/templates.md`.
- `mirror` — client supplied an annex (e.g. `GEN - compliance ... ผนวก ก.xlsx`); copy it and fill only the target section, keeping the client's layout untouched.

### Step 1 — Extract the TOR
```bash
python scripts/tor_extract.py "<TOR.docx or .pdf>" -o tor.json
```
- Word auto-numbering is read from `numbering.xml`, so clause numbers survive even though `paragraph.text` has none.
- Scanned PDF: if there is no text layer the script stops and prints the OCR command. Thai OCR output must be human-confirmed for every number before it reaches the workbook.
- Review `tor.json` with the user when the TOR has no visible numbering: the delivered numbering comes from the client TOR section (e.g. `6.1`–`6.24`, `4.2.3.1`), not from the generated document.

### Step 2 — Read the connectors before answering
Split every clause into its parts: `และ` = all parts required, `หรือ` = any one alternative, `อย่างน้อย` + list = the whole list. Run `comply_build.py analyze` and fix the flagged rows before mapping evidence; a half-answered AND clause is the most common self-inflicted rejection.

### Step 3 — Inventory the evidence before answering anything
```bash
python scripts/comply_build.py inventory --kb "Knowledge Base/Sangfor/NDR" --product "Athena NDR"
```
List what exists (datasheet, brochure, certification, comparison PDF) and note which claims each can actually prove. A brochure with no numbers cannot prove throughput.

Evidence tiers (details in `reference/status-and-evidence.md`):
| Tier | Source | Allowed for `Comply` |
|---|---|---|
| T1 | Vendor datasheet / manual / certificate in Knowledge Base | Yes, cite `Datasheet X (น.N)` |
| T2 | Official PDF found online and stored in Knowledge Base | Yes, cite file + page, log URL in `_SOURCES.csv` |
| T2b | Screen capture of the real product (lab/demo/POC) | Yes, mark `screen capture` and cite `Capture <product> <version> (น.N)` |
| T3 | Web capture (no PDF exists) | Yes but flagged `web capture` with URL + date in the annotation footer |
| T0 | Contractual item (letter of authorisation, BOM line, MDR service) | No — verdict `ต้องตรวจสอบ`, action in หมายเหตุ |

### Step 3b — Literal English terms

```bash
python scripts/term_match.py --rows rows.json --terms terms.json \
       --sources "<package>/references" --strict --csv _terms.csv
```

`terms.json` lists, per clause, the English terms the clause asserts. Every one must appear
on a page the row cites, otherwise the build is wrong: either the citation points at a page
that does not prove the attribute, or the verdict must drop to `ต้องตรวจสอบ`. Run this
before the workbook and again after any re-annotation.

### Step 4 — Annotate the evidence
```bash
python scripts/annotate_evidence.py job.json
```
`job.json` (see `reference/annotation.md`): one item per clause **part** — a clause joined by `และ` needs a box per part, not one box for the whole sentence — plus an optional `reasons` map saying why each clause passes. Output: annotated source pages, a merged PDF per TOR section, and `_manifest.csv` mapping clause → file → page → source page. There is **no generated index page** in `full` mode — the workbook is the index. Set `"index_page": true` in `job.json` to add one (map mode).
Every mark is a real PDF annotation — Square for the red box, FreeText for the clause labels and notes, Highlight on the proving words — never burned into the page content, so each one can be moved or re-worded in Foxit/Acrobat. Printing therefore has to use "document and markups"; a plain "document only" print drops the marks. The clause number hugs its box, in a 2–24 pt ring (left edge first, then right, then above/below) in TH Sarabun New at **12 pt** by default; when several clauses are proved by the same sentence they share one box and one stacked label (`"sizes": {"label": 12, "note": 12, "footer": 16, "caption": 10}` overrides it per job). Nearby fragments for the same clause set on one page are also merged by default into one Square and one multi-quad Highlight annotation (edge gap ≤130 pt horizontally and ≤34 pt vertically; override with `"merge_gap"` or set `"merge_nearby": false`). Check the preview to ensure the union box does not swallow an unrelated row. There is no leader line. An item `note` (e.g. `เสนอเป็นจำนวน 4 หน่วย`) prints beside its label, then under it, then right of the box; when none of those spots is free it goes to that page's footer under `หมายเหตุ:` — never dropped silently. The footer carries the merged page number as `หน้าที่ X` (no `/ total`) and the original source page.

### Step 4b — Rewrite the citations onto the merged evidence file

After `annotate_evidence.py` writes `_manifest.csv` (clause -> merged page), rewrite every
row's `evidence` to the file and the page alone:

```
evidence-<product>-<section>-<date>.pdf (น.<merged page>)
```

Nothing after the closing parenthesis. Move the quoted fragment and the original source
reference into the row's `tech` (`คำอธิบายเชิงเทคนิค`), where they read as prose instead of
as a second citation:

```
tech: ตาม datasheet น.1 ระบุ Firewall Throughput 70 Gbps - สูงกว่าเกณฑ์ 60 Gbps
```

The workbook then cites exactly one file, every `(น.N)` resolves inside the package, and the
reviewer's page arithmetic is limited to the merged PDF.

### Step 5 — Build the workbook
```bash
python scripts/comply_build.py house  --rows rows.json --out comply-<client>.xlsx --title "..." --subtitle "..." --mode full
python scripts/comply_build.py mirror --template "<client annex>.xlsx" --sheet "ผนวก ก." --section "4.2.3" --rows rows.json --out comply-<client>.xlsx --mode map
```
`rows.json` is the only content the model authors. Each field has exactly one destination:

| Field | Column |
|---|---|
| `id` | `ลำดับ` |
| `requirement` | `รายละเอียดคุณลักษณะเฉพาะ` |
| `status` | `ผลการพิจารณา` — three values, nothing else |
| `evidence` | `เอกสารอ้างอิง / หลักฐาน` — `<file> (น.<page>)` and nothing else |
| `note` | `หมายเหตุ` — conditions, licence, shortfall, OR-alternative |
| `tech` | `คำอธิบายเชิงเทคนิค` — how the model meets the clause, plus the quoted spec |
| `proposed` | mirror mode only; the house table has no proposal column |

The script owns layout, validation, formulas, gap sheet and manifest so a re-run is always byte-comparable.

House tables carry `คำอธิบายเชิงเทคนิค` by default (`--tech`); drop it with `--no-tech`. A
client annex cannot take a new column — the client's layout is contractual — so in `mirror`
mode the explanation is written into `proposed`, which fills the annex's proposal column.

House tables are **plain by default** (`--style plain`): black text on white, thin borders, no fills. Only use `--style house` when the user explicitly asks for the coloured version.

### Step 5b — BOM summary

```bash
python scripts/comply_build.py bom-template --out bom.xlsx     # blank template to fill in Excel
python scripts/comply_build.py house --rows rows.json --bom bom.xlsx --out comply-<client>.xlsx
```

The BOM source is a **readable file the user can edit in Excel** — `.xlsx` or `.csv` (`.json` still works for scripts). `bom-template` writes the header row plus 30 blank rows that are already bordered and a `คำอธิบาย` sheet describing each column; values filled into that file always stay inside the table. Columns are read by their Thai or English labels, so the order can change.

Items: `{no, item, sku, qty, unit, term, supports, note}`. The build adds a `BOM` sheet listing every appliance, licence, subscription and service, with a `ใช้ตอบข้อ TOR` column and three counters (items, units, missing SKU). `check_bom` runs first and flags:

- a BOM line pointing at a clause that does not exist,
- a BOM line with no SKU,
- a clause whose note mentions a licence/BOM dependency that no BOM line covers.

That last check is the one that catches the classic miss: the workbook says `Comply` for WAF throughput while the WAFL licence never made it into the proposal.

### Step 6 — Copy the sources into the deliverable folder
```bash
python scripts/comply_build.py bundle --dest "<output folder>/references" --files "<datasheet>.pdf" "<brochure>.pdf" "<capture>.pdf"
```
The deliverable folder must be self-contained: every document cited in the workbook or the manifest is copied in, with `references/_SOURCES.csv` recording name, page count, size, sha256 and the original path. A citation that points to a file nobody can open in that folder is not evidence.

### Step 7 — Gap sheet and handover
Every non-`Comply` row appears on the `สรุป` sheet with: clause, why it fails, what to request, and whether it affects price or scope.

### Step 8 — Review (mandatory, both modes)

```bash
python scripts/coverage_check.py --rows rows.json --keywords keywords.json --evidence evidence.pdf
python scripts/review_comply.py --xlsx comply-<client>.xlsx \
       --evidence evidence-<product>.pdf --folder "<package folder>" --previews
```

`coverage_check` compares every key term of every clause against the highlighted regions: a term that appears in the PDF but outside a box is still a gap. This is the check that catches "we boxed the throughput but not the port count" in a clause joined by `และ`.

`review_comply` runs four passes and writes `_review.csv`; exit code 1 means a hard failure:

| Pass | What it checks |
|---|---|
| Workbook | verdict vocabulary only, no blanks, no `Comply` without evidence, no `Comply` without `คำอธิบายเชิงเทคนิค`, no fragment in the evidence cell, banned tokens |
| Citations | every `(น.N)` resolves to a file **inside the package** and the page exists |
| BOM | `ใช้ตอบข้อ TOR` ids exist in the table; no line without SKU; licence-dependent clauses covered |
| Evidence (full) | box sits on content, every box has a highlight, no label covers source text, footer present |

`--previews` renders every annotated page to `_review_previews/page-NN.png` for a visual pass: read them before delivering and look for a box on the wrong cell, a highlight on the wrong phrase, or a clause number hiding a line of the datasheet.

Fix findings, re-run until `0 hard issue(s)`. In full mode the evidence PDF is the part most likely to embarrass you in front of a committee — a box around the wrong throughput figure is worse than no box at all.

## Output layout

```
<engagement folder>\
├── comply-<client>-YYYY-MM-DD.xlsx
├── comply-<client>-YYYY-MM-DD_rows.csv
├── bom.xlsx                      (optional, editable BOM source)
└── references/
    ├── _SOURCES.csv
    ├── <datasheet>.pdf
    └── <capture>.pdf
```

## QA gate (all must pass before handing over)

- [ ] The chosen mode was confirmed with the user and matches what was produced (map-only files carry no verdicts and no annotated bundle).
- [ ] Every cited source file is present in `references/` and listed in `_SOURCES.csv`.
- [ ] Every `และ`-joined part has its own evidence, and every `หรือ` clause names the alternative offered in หมายเหตุ (`analyze` clean).
- [ ] Numbers in the technical text match the datasheet's specification table, not its ordering guide.
- [ ] Every `Comply` row cites file + page; the page exists in the cited file.
- [ ] Every `เอกสารอ้างอิง` cell is `<file> (น.<page>)` only — no fragment, no `ที่มา`, no second page number.
- [ ] Every `Comply` row has `คำอธิบายเชิงเทคนิค`, and every number in it appears on the cited page.
- [ ] No non-verdict token in the verdict column; no blank verdicts.
- [ ] Summary formulas count exactly the data range (no totals that disagree with the table).
- [ ] Freeze pane sits under the header row, not at the last edited row.
- [ ] Annotation footer page numbers match the merged PDF, and the original source page is still readable.
- [ ] `_manifest.csv` row count equals annotated clause count.
- [ ] Thai text renders (no tofu boxes) in the workbook and the PDF.

## Commands cheat-sheet

| Task | Command |
|---|---|
| Extract TOR | `python scripts/tor_extract.py tor.docx -o tor.json` |
| Check evidence in KB | `python scripts/comply_build.py inventory --kb <dir> --product <name>` |
| Check AND/OR logic | `python scripts/comply_build.py analyze --rows rows.json` |
| Literal English terms | `python scripts/term_match.py --rows rows.json --terms terms.json --sources references --strict` |
| Annotate + merge | `python scripts/annotate_evidence.py job.json` |
| Build house table | `python scripts/comply_build.py house --rows rows.json --out out.xlsx --mode full` |
| Build without the technical column | `python scripts/comply_build.py house --rows rows.json --out out.xlsx --no-tech` |
| BOM template | `python scripts/comply_build.py bom-template --out bom.xlsx` |
| Build with BOM sheet | `python scripts/comply_build.py house --rows rows.json --bom bom.xlsx --out out.xlsx` |
| Fill client annex (map only) | `python scripts/comply_build.py mirror --template t.xlsx --section 4.2.3 --rows rows.json --out out.xlsx --mode map` |
| Audit existing file | `python scripts/comply_build.py audit --xlsx comply.xlsx` |
| Full review | `python scripts/review_comply.py --xlsx out.xlsx --evidence evidence.pdf --previews` |
| Keyword coverage | `python scripts/coverage_check.py --rows rows.json --keywords keywords.json --evidence evidence.pdf` |

## Known failure modes

- **Pseudo-verdicts break the summary.** `หนังสือรับรอง` in the verdict column silently drops rows from `COUNTIF`. The build script rejects them; the audit command reports them.
- **Family datasheet.** A datasheet that lists a range ("up to 10 Gb") cannot prove a specific model's figure; cite the model row.
- **Number drift between TOR and datasheet units.** `500 Mbps` vs `500Mb`, `3 Gbps` vs `3Gb` — quote the source, then state the comparison in หมายเหตุ.
- **Merged PDF page numbers diverge from the datasheet.** The citation carries the merged page only; the datasheet page survives in the footer and `_manifest.csv`, and it is the page auditors ask for.
- **The technical column turns into a sales pitch.** A number that reads well but is not on the cited page is an invented number — drop the number, keep the argument.
- **Scanned TOR with Thai numerals.** OCR confuses `๑๓` with `๑๘`; human confirmation is mandatory.

## Reference files

- `reference/status-and-evidence.md` — verdict vocabulary, tiers, citation formats, refusal rules.
- `reference/templates.md` — house table layout (colours, fonts, formulas, gap sheet).
- `reference/annotation.md` — annotation geometry, labels, footers, merge/index rules, job.json schema.
