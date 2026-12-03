# tor-comply

A skill for building and auditing **Thai government TOR compliance packages** — the
"ตาราง Comply" / ผนวก ก. table that a bid has to submit against a specification (TOR).

The output is two artefacts that have to agree with each other:

- a **compliance workbook** where every verdict traces to a file and a page,
- an **annotated evidence PDF** where every red box traces back to a clause number.

Everything else in the skill exists to stop those two from drifting apart.

## What it does

| Step | Script | Result |
|---|---|---|
| Extract the TOR | `scripts/tor_extract.py` | `tor.json` — clauses with their real numbering (read from Word `numbering.xml`, so auto-numbered clauses keep `6.1`, `4.2.3.1`, ...) |
| Read the connectors | `scripts/comply_build.py analyze` | Flags `และ` (all parts) vs `หรือ` (any one) clauses whose evidence is incomplete |
| Inventory the evidence | `scripts/comply_build.py inventory` | What vendor PDFs exist for the offered model, and what each can actually prove |
| Check literal terms | `scripts/term_match.py` | Every Latin-script term the clause asserts (`Service Port`, `Hot Swap`, `REST API`) must appear on the cited page |
| Annotate + merge | `scripts/annotate_evidence.py` | Red boxes, clause labels, highlights and page stamps as real PDF annotations, merged per section |
| Build the workbook | `scripts/comply_build.py house` | 6-column compliance table, formula summary, gap sheet, optional BOM sheet |
| Review | `scripts/review_comply.py`, `scripts/coverage_check.py` | Verdict vocabulary, citation resolution, BOM coverage, box-on-content checks |

## The rules that make the package defensible

1. **No evidence, no Comply.** `Comply` needs a document and a page; otherwise the verdict is
   `ต้องตรวจสอบ` and the gap sheet says what to request.
2. **Three verdicts only.** `Comply` / `ไม่ Comply` / `ต้องตรวจสอบ`. No `ดีกว่า`, no
   `Comply บางส่วน`, no blank verdicts on a finished row.
3. **`และ` means all, `หรือ` means any.** A clause joined by `และ` fails on one missing part.
4. **One evidence file, one citation.** The evidence cell holds exactly
   `evidence-<product>-<section>-<date>.pdf (น.7)` — no quoted fragment, no second page
   number. Numbers and prose go to the `คำอธิบายเชิงเทคนิค` column.
5. **Never invent a number.** Figures are copied verbatim from the source, then re-read
   against it.

## The workbook

Six columns, plain by default:

| Col | Header | Content |
|---|---|---|
| A | ลำดับ | clause id |
| B | รายละเอียดคุณลักษณะเฉพาะ | the requirement |
| C | ผลการพิจารณา | verdict (three values) |
| D | เอกสารอ้างอิง / หลักฐาน | `evidence-*.pdf (น.N)` |
| E | หมายเหตุ | condition, licence, shortfall, OR-alternative |
| F | คำอธิบายเชิงเทคนิค | how the model meets the clause, plus the quoted spec |

`--no-tech` drops column F; `--vocab th` switches the verdicts to the Thai annex wording;
`mirror` mode fills a client-supplied annex instead of building a new table.

## Install

Requires Python 3.9+ with `openpyxl` and `pymupdf` (`pip install openpyxl pymupdf`).

Clone into your agent's skills directory, keeping the folder name `tor-comply`:

```bash
git clone https://github.com/sudichai/tor-comply.git ~/.claude/skills/tor-comply   # Claude Code
git clone https://github.com/sudichai/tor-comply.git ~/.agents/skills/tor-comply   # DeepSeek Harness
```

On Windows the same path is `C:\Users\<you>\.agents\skills\tor-comply`. The skill is picked up
by its `SKILL.md` frontmatter; nothing else needs registering.

## Use

```
ทำ comply ให้หน่อย TOR อยู่ที่ TOR/xxx.docx หลักฐานใน Knowledge Base/Sangfor/NGFW ยื่นรุ่น NSF-2100A
```

The skill asks one question before it touches a file — **map only** (pair each clause with its
evidence and page, leave the verdicts for you) or **full** (verdicts, annotated bundle, gap
sheet). That choice changes what gets produced, so it is never assumed.

Then, from the engagement folder:

```bash
python scripts/tor_extract.py "TOR.docx" -o tor.json
python scripts/comply_build.py analyze --rows rows.json
python scripts/comply_build.py house --rows rows.json --out comply-client.xlsx --mode full
python scripts/review_comply.py --xlsx comply-client.xlsx --folder . --previews
```

`rows.json` is the only content the model authors:

```json
[
  {
    "id": "4.2.3.1",
    "requirement": "Firewall Throughput ไม่น้อยกว่า 60 Gbps",
    "status": "Comply",
    "evidence": "evidence-NSF-2100A-4.2.3-2026-12-02.pdf (น.7)",
    "note": "เกินเกณฑ์: 70 vs 60 Gbps",
    "tech": "ตาม datasheet น.1 ระบุ Firewall Throughput 70 Gbps"
  }
]
```

## Repository layout

```
SKILL.md                     the skill itself - rules, workflow, QA gate
reference/
  status-and-evidence.md     verdict vocabulary, evidence tiers, citation format
  templates.md               workbook layout, colours, formulas, gap sheet, BOM
  annotation.md              annotation geometry, labels, footers, job.json schema
scripts/
  tor_extract.py             TOR docx/pdf -> clauses
  comply_build.py            build / mirror / audit / analyze / inventory / bundle
  term_match.py              literal English-term matching against the cited page
  annotate_evidence.py       box, label, highlight, merge
  coverage_check.py          keyword coverage against highlighted regions
  review_comply.py           four-pass review of the finished package
```

## Scope

Built for Thai government procurement TORs, where the annex wording, the verdict vocabulary
and the grade of evidence are all set by the customer. The rules generalise; the Thai strings
and the `น.` page label do not. Product names and datasheet figures in the examples are
illustrative only — every real package cites the offered model's own datasheet.
