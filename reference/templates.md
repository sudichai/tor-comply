# House template — canonical 6-column comply table

Derived from `Documentation + Work/Sangfor/NGFW-PTime/comply.xlsx` (the most complete of the existing files).

## Layout

By default there is **no title block**: the sheet starts at the header row (row 1), data from row 2, summary and signature line at the bottom. The three decorative rows from the legacy files (title, subtitle, `ชื่อผู้ยื่นข้อเสนอ / วันที่`) are omitted — flags on a printed page add nothing and shift the table down. Add them back with `--title-block` only when a client template demands them.

```
row 1  header
row 2+ data
blank
summary block (5 rows)
signature row
```

With `--title-block`:

```
row 1  A1:F1 merged  title       ตารางแสดงรายละเอียดคุณลักษณะเฉพาะ (Compliance Table)
row 2  A2:F2 merged  subtitle    <section label> (ข้อ 6.1 – 6.24)
row 3  A3:F3 merged  sign line   ชื่อผู้ยื่นข้อเสนอ : ..........   วันที่ : ..../..../....
row 4  header
row 5+ data
```

Header strings (keep the embedded line break in C):

| Col | Width | Text |
|---|---|---|
| A | 7 | `ลำดับ` |
| B | 62 | `รายละเอียดคุณลักษณะเฉพาะ` |
| C | 21 | `ผลการพิจารณา\n(ตรงตามข้อกำหนด / ไม่ตรงตามข้อกำหนด)` (Thai) or `(Comply / ไม่ Comply)` (English) |
| D | 30 | `เอกสารอ้างอิง / หลักฐาน` — `<evidence pdf> (น.<page>)` and nothing else |
| E | 26 | `หมายเหตุ` |
| F | 52 | `คำอธิบายเชิงเทคนิค` — how the model meets the clause, plus the quoted spec. Present by default; `--no-tech` drops it |

## Style

**Default is plain** — white background, black text, thin black borders, bold header row, no fills, no coloured verdicts. The deliverable is a table, not a slide: `--style plain` (default).

The sixth column follows one rule: **the evidence cell proves, the technical column explains.**
`เอกสารอ้างอิง` holds `evidence-<product>-<section>-<date>.pdf (น.N)` and stops there — no note quoting, no `ที่มา`, no datasheet page. The quoted specification, the source page and the mechanism (module, licence, mode) go to `คำอธิบายเชิงเทคนิค`, which the builder refuses to leave empty on a `Comply` row.

The coloured variant from the legacy files is opt-in with `--style house`:

| Element | Value |
|---|---|
| Font | `TH SarabunIT๙` (fallback `TH Sarabun New`) |
| Title | 24 bold, white on `FF1F3864`, height 40 |
| Subtitle | 18 bold, `FF1F3864` on `FFD9E2F3` |
| Header | 16 bold, white on `FF1F3864`, wrap, thin borders |
| Body | 14 (13 note, 12 technical column), wrap B–F, vertical centre, thin borders |
| Zebra | even data rows `FFEEF2F9` |
| Verdict font | `Comply` `FF1E7B34` bold; `ไม่ Comply` `FFC00000` bold; `ต้องตรวจสอบ` `FFB45F06` bold |
| Note font | 13, `FF7F0000` when it flags a shortfall |
| Gridlines | off |
| Page | A4 landscape, `print_title_rows = 1:4` |
| Freeze | `A5` — under the header, never at the last edited row |

## Data validation

`C5:C<last>` list: `Comply,ไม่ Comply,ต้องตรวจสอบ` — exactly three, `allow_blank=True`. No `ดีกว่า`, no pseudo-statuses.

## Summary block

| Label | Formula |
|---|---|
| `จำนวนข้อทั้งหมด` | `=COUNTA(A5:A<last>)` |
| `Comply` | `=COUNTIF(C5:C<last>,"Comply")` |
| `ไม่ Comply` | `=COUNTIF(C5:C<last>,"ไม่ Comply")` |
| `ต้องตรวจสอบ` | `=COUNTIF(C5:C<last>,"ต้องตรวจสอบ")` |
| `ยังไม่ได้พิจารณา` | `=COUNTBLANK(C5:C<last>)` |

The five numbers must sum to the total. If they do not, a non-verdict token leaked into column C.

## Gap sheet (`สรุป`)

| Col | Content |
|---|---|
| A | clause id |
| B | requirement (short) |
| C | verdict |
| D | why it fails / what is missing |
| E | action — document to request, config to change, or spec to revise |
| F | impact — `ราคา` / `ขอบเขต` / `ไม่มี` |

## BOM sheet

Added to the same workbook as a second sheet named `BOM` (plain table, same font). The header row is row 1 — no title banner. The source is a file the user edits in Excel — `bom.xlsx` or `bom.csv`; JSON is accepted only for scripted runs.

`bom-template --out bom.xlsx` writes a template whose **empty rows are already inside the table** (30 bordered rows by default) plus a `คำอธิบาย` sheet explaining each column, so a filled file never has values floating outside the grid.

| Col | Content |
|---|---|
| A | ลำดับ |
| B | รายการ |
| C | รุ่น / SKU |
| D | จำนวน |
| E | หน่วย (`เครื่อง`, `ชุด`, `Subscription`, `บริการ`) |
| F | ระยะเวลา (`1 ปี`, `3 ปี`, `ตามสัญญา`) |
| G | ใช้ตอบข้อ TOR — comma-separated clause ids, validated against the table |
| H | หมายเหตุ (why this line is needed, e.g. `WAFL จำเป็นสำหรับข้อ 3 และ 7`) |

Counters below the table: จำนวนรายการทั้งหมด, จำนวนเครื่อง (unit = เครื่อง), รายการที่ไม่มี SKU.

Rules:

- One line per appliance, licence, subscription and service — including the ones the datasheet implies but never prints (`WAFL` for WAF, `TSS/SUS` for warranty).
- `supports` must reference real clause ids; the builder refuses unknown ids so a BOM cannot drift away from the table.
- A clause whose หมายเหตุ mentions licence/BOM must appear in at least one line's `supports`.
- No prices here — this is the scope summary for the technical annex; pricing stays in the quotation.

## Mirror mode (client annex)

When the client supplies the table (e.g. `ผนวก ก.` with columns `อ้างถึงข้อ | ขอบเขตของงานที่หน่วยงานกำหนด | ขอบเขตของงานที่บริษัทฯ เสนอ | เปรียบเทียบข้อกำหนด | เอกสารอ้างอิง`):

- Copy the file; never rebuild it. The client's headers, merged cells and numbering are contractual.
- Fill only the target section (e.g. `4.2.3`); leave other sections' current content intact.
- Map the verdict vocabulary to the client's column language (`ตรงตามข้อกำหนด` / `ไม่ตรงตามข้อกำหนด` / `ต้องตรวจสอบ`).
- Append the `สรุป` sheet at the end; do not renumber the client's rows.
- Keep the client's `อ้างถึงข้อ` numbering (`4.2.3.1`, then `1)`, `2)` …) exactly — renumbering it is a rejection risk.
