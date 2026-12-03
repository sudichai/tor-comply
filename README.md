# tor-comply

Build and audit Thai government TOR compliance packages ("ตาราง Comply" / ผนวก ก.) on
Windows, macOS or Linux.

The rules are the point; the packaging below is what makes them run on someone else's laptop.

## What is different from the original

| Problem on another machine | What this build does |
|---|---|
| `ImportError: No module named fitz` mid-run | `scripts/doctor.py` checks everything first; scripts exit with `pip install ...` instead of a traceback |
| Thai text crashes or turns to `?` on a cp874/cp1252 console | every script forces UTF-8 on stdout/stderr |
| Thai labels render as tofu in the PDF | font lookup covers Windows, macOS and Linux (`fc-match`, `/Library/Fonts`, `%LOCALAPPDATA%\...\Fonts`), overridable with `TOR_COMPLY_FONT_FILE` |
| The house font `TH Sarabun New` is not installed | workbook font is `TOR_COMPLY_FONT_NAME`, default unchanged |
| Windows-only paths | no absolute paths anywhere; everything is relative to the skill folder |
| `references\` in the docs | plain `references/` |

## Install

```bash
git clone https://github.com/sudichai/tor-comply.git ~/.claude/skills/tor-comply
python3 -m pip install -r ~/.claude/skills/tor-comply/requirements.txt
python3 ~/.claude/skills/tor-comply/scripts/doctor.py
```

On Windows: clone into `C:\Users\<you>\.agents\skills\tor-comply` and run
`python scripts\doctor.py`.

`doctor.py` output on a healthy machine:

```
tor-comply environment check - Windows 11

  python      PASS  3.13.0 (Windows)
  openpyxl    PASS  3.1.5
  PyMuPDF     PASS  1.24.10
  python-docx PASS  1.1.2
  Thai font   PASS  C:\Windows\Fonts\THSarabunNew.ttf
  console     PASS  utf-8
  write access PASS C:\work\tor-2026

All good.
```

Missing a Thai font is a `WARN`, not a failure - the workbook still builds, only the
annotated PDF labels degrade.

## Use

The skill asks one question before touching a file: **map only** (pair each clause with its
evidence and page, verdicts left blank for review) or **full** (verdicts, annotated evidence
bundle, gap sheet). Then:

```bash
python scripts/tor_extract.py "TOR.docx" -o tor.json
python scripts/comply_build.py analyze --rows rows.json
python scripts/comply_build.py house --rows rows.json --out comply-client.xlsx --mode full
python scripts/review_comply.py --xlsx comply-client.xlsx --folder . --previews
```

`rows.json`:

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

The evidence cell holds the merged evidence PDF and the page, nothing else. The quoted
specification and the reasoning go in `tech` (`คำอธิบายเชิงเทคนิค`).

## Layout

```
SKILL.md                     rules, workflow, QA gate
reference/                   verdict rules, workbook template, annotation geometry
scripts/
  _bootstrap.py              UTF-8 console, dependency guard, cross-platform font lookup
  doctor.py                  environment self-check
  tor_extract.py             TOR docx/pdf -> clauses
  comply_build.py            build / mirror / audit / analyze / inventory / bundle
  term_match.py              literal English-term matching against the cited page
  annotate_evidence.py       box, label, highlight, merge
  coverage_check.py          keyword coverage against highlighted regions
  review_comply.py           four-pass review of the finished package
```

## Licence / origin

Built for Sudichai's bid work; published because the rules are worth reusing.
The rules generalise; the Thai verdict vocabulary and the `น.` page label do not.
