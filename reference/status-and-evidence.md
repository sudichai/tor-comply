# Verdict vocabulary and evidence rules

## Verdict column — exactly three values

| House table (bilingual header) | Client annex (Thai header `เปรียบเทียบข้อกำหนด`) | Meaning |
|---|---|---|
| `Comply` | `ตรงตามข้อกำหนด` | The offered model meets or exceeds every number and every listed feature. |
| `ไม่ Comply` | `ไม่ตรงตามข้อกำหนด` | The offered model provably fails at least one requirement. Used only when the datasheet proves the failure — not when proof is missing. |
| `ต้องตรวจสอบ` | `ต้องตรวจสอบ` | Proof not yet available, wording ambiguous, or the item is contractual (letter, BOM, service). |

Rules:

1. `ไม่ Comply` requires the same evidence standard as `Comply`: the datasheet must show the shortfall (e.g. 12.5 Gbps < 13 Gbps). No datasheet, no negative verdict — that is `ต้องตรวจสอบ`.
2. A row that passes with a condition (add-on licence, extra module, non-default configuration) keeps verdict `Comply` and states the condition in หมายเหตุ. Never invent a fourth verdict.
3. `ดีกว่า` and `Comply บางส่วน` are retired. Exceeding the spec is recorded in หมายเหตุ as `เกินเกณฑ์: <value> vs <requirement>`.
4. Parent/heading rows (e.g. `4.2.3.1`) may keep an empty verdict; their children carry the verdicts. A finished deliverable has no blank verdicts on requirement rows.
5. Non-verdict tokens are rejected by `comply_build.py`: `หนังสือรับรอง`, `ขอหนังสือรับรอง`, `รอเอกสาร`, `BOM`, `-`, `N/A`. Move them to หมายเหตุ, set the verdict to `ต้องตรวจสอบ`.

## Evidence tiers

| Tier | What it is | Citation form | Notes |
|---|---|---|---|
| T1 | Vendor datasheet / manual / certificate already in `Knowledge Base/<Vendor>/<ProductLine>/` | `Datasheet NSF-7100A-I (น.1)` | Preferred. Page number mandatory; the quoted spec goes to `คำอธิบายเชิงเทคนิค`. |
| T2 | Official PDF retrieved online (vendor site, authorised distributor, CyberRatings, test lab) | `Datasheet XGS-3300 (น.4)` + provenance row in `Knowledge Base/<Vendor>/_SOURCES.csv` | Save into KB first; never cite a URL as if it were a document page. |
| T2b | Screen capture from the real product (lab / demo / customer POC) | `Capture STA V3.0.79C (น.1)` + หมายเหตุ `screen capture` | Must show the product name and version in the image. Valid proof of UI features that datasheets never print (log types, policy toggles, playbooks). |
| T3 | Web capture, only when no PDF exists | footer `URL · captured YYYY-MM-DD` + หมายเหตุ `web capture` | Flagged so the bid team can decide. |
| T0 | Contractual: letter of authorisation, appointment letter, BOM line, MDR service commitment | หมายเหตุ only | Verdict `ต้องตรวจสอบ` until the document arrives. |

Order of preference when the same claim has several proofs: T1 vendor PDF → T2b lab capture → T2 online PDF → T3 web capture. A lab capture beats a marketing brochure because it shows the shipped UI, but it must show the version and the exact screen that answers the clause.

## Citation format

`<evidence PDF name> (น.<merged page>)`

The cell stops at the closing parenthesis. No fragment, no `ที่มา ... น.N`, no second page number:

```
evidence-NSF-7100A-4.2.3-2026-12-02.pdf (น.7)
```

Every `(น.N)` in the workbook resolves to the **merged evidence PDF** shipped in the package,
not to the datasheet or brochure it was cut from. `review_comply.py` resolves the text before the
first `(` as the file name and checks each page against that file, so a datasheet page written
into the cell becomes a citation to a page the merged file does not have.

Everything that used to sit after the colon moves to `คำอธิบายเชิงเทคนิค`:

```
evidence: evidence-NSF-7100A-4.2.3-2026-12-02.pdf (น.7)
tech:     ตาม datasheet น.1 ระบุ Firewall Throughput 70 Gbps - สูงกว่าเกณฑ์ 60 Gbps
```

The original source page is still stamped in the annotation footer and recorded in
`_manifest.csv`, so the datasheet page is never lost — it is just not a second citation.

- Multiple pages from the same file: `(น.1, น.4)`.
- Two files in one cell: not allowed. Split the clause or merge the sources into one evidence PDF.
- Images/screenshots: filename + page; the clause number is on the frame.
- Short Thai label: `น.` in house tables, `หน้าที่` when the client template already uses `หน้าที่`.
- Never cite a document you have not opened in this session. Never cite a page you did not verify contains the claim.

## Numbers and units

- Copy the source string verbatim (`500Mb`, `3,520`, `15 Gbps`), then add the comparison in หมายเหตุ (`TOR กำหนด 3 Gbps → ผ่าน`).
- Unit-normalise in the comparison, not in the quote. `500Mb` ≠ `500 MB/s`; `Gbps` ≠ `GB`.
- A range in the datasheet (`Up to 10Gb`) can satisfy a `ไม่น้อยกว่า` requirement only for the model row actually offered.
- If the TOR number uses Thai numerals (`๑๓`), state the Arabic value once in หมายเหตุ to avoid transcription disputes.

## Language

Deliverable language follows the TOR. Column headers, verdicts, notes and the gap sheet all switch together; the `_manifest.csv` stays in the TOR language with English field names. Mixed Chinese/Thai/English residue from a supplier deck never enters the deliverable.

## "และ" vs "หรือ" — the connector decides the verdict

Read the connectors before touching the evidence. They are not synonyms and they change what "pass" means.

| Connector | Logic | What the evidence must show |
|---|---|---|
| `และ` / `and` / `,` between numbers | **AND** — every part must be met | One citation per part, or one citation that contains all parts. A clause with three numbers joined by `และ` fails if any single number misses. |
| `หรือ` / `or` | **OR** — any one alternative is enough | Cite the alternative actually offered, and name it in หมายเหตุ (`ผ่านด้วย Hot-Swap`) so the committee sees which branch was chosen. |
| `และ/หรือ` | ambiguous by design | Ask the user / contracting party which reading applies; do not guess. |
| `อย่างน้อย` + list | AND over the list | The list is a minimum set: `Syn Flood, UDP Flood, ...` requires all listed items, not one of them. |
| `เช่น` / `ได้แก่` + list | AND over the list, examples still binding | Treat as a minimum set unless the sentence says `เป็นต้น`. |

Worked examples:

- `Firewall Throughput ไม่น้อยกว่า 170 Gbps และ Threat Protection ไม่น้อยกว่า 50 Gbps และ New Connections ไม่น้อยกว่า 1,500,000` → three AND conditions; citing only the firewall number fails the clause.
- `รายงานรูปแบบ HTML หรือ PDF หรือ XLS หรือดีกว่า` → one format is enough; PDF passes, and หมายเหตุ should say `ผ่านด้วย PDF`.
- `Power Supply แบบ Redundant หรือ Hot Swap หรือ Dual จำนวน 2 หน่วย` → one of the three types, but the `2 หน่วย` count still applies to whichever type is offered.
- `CE ,FCC และ ROHS` → all three certificates, not one.

A multi-part clause takes the **worst** part as its verdict: if two AND parts pass and one is unproven, the row is `ต้องตรวจสอบ`, not `Comply`. Split such rows in หมายเหตุ (`ส่วนที่ 1 ผ่าน / ส่วนที่ 2 รอเอกสาร`) so the reviewer sees which part is short.

Run the checker before saving:

```bash
python scripts/comply_build.py analyze --rows rows.json
```

It lists every clause with its AND/OR count, the numeric thresholds it found, and which of those numbers never appear in the proposed text or evidence — the cheap way to catch a half-answered AND clause.

## Conflicting figures inside one document

Vendor PDFs often disagree with themselves: the performance table says one storage size and the ordering guide another. Resolve by source hierarchy, never by picking the friendlier number:

1. **Performance / Hardware Specifications table** — authoritative for every number (throughput, ports, storage, VDOM, PSU).
2. **Feature list** — authoritative for capability statements (protocols, modes, integrations).
3. **Ordering guide / bundle description** — authoritative only for SKU, licence, bundle contents and service terms. It is frequently stale and must never override the specification table.

When 1 and 3 disagree on a spec, cite 1 in the workbook, keep the client-facing note clean, and record the discrepancy in the internal `_manifest.csv` / README (`conflict: p.5 ordering guide says 128GB+960GB`). Do not turn an internal inconsistency into a `ต้องตรวจสอบ` verdict — the offered hardware is defined by the specification table.

## Refusal rules

Stop and ask the user when:

- The offered model is not stated anywhere (BOM missing) — a verdict without a model is fiction.
- Two *revisions* of the same datasheet disagree on the same figure (different documents, not the same PDF).
- The TOR requirement admits two readings that change the verdict (e.g. `Throughput` measured with or without IPS).
- The only evidence is a partner's slide deck with no page numbers.
