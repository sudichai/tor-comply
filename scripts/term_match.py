#!/usr/bin/env python3
"""Enforce literal English-term matching between a TOR clause and its evidence.

A Thai clause that says "กำหนด IP Address และ Service Port แบบ NAT และ PAT" is not proved
by a datasheet line that only says "NAT policies with IP masquerading": the named
attributes are missing. This tool checks every required English term of every clause
against the text of the page(s) the row cites.

Usage:
    python term_match.py --rows rows.json --terms terms.json --sources <dir> [--strict]
                         [--csv report.csv]

terms.json = {"4.1.8": ["NAT", "PAT", "IP Address", "Service Port"], ...}
    A clause absent from terms.json is skipped (clauses with no English attribute, or
    clauses whose evidence is a commercial document rather than a datasheet).

Exit code 1 with --strict when any required term is missing from the cited pages.
"""
import argparse
import csv
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _bootstrap import require, utf8_stdout  # noqa: E402

utf8_stdout()
fitz = require("fitz", "PyMuPDF", "pymupdf")




def has_term(text, term):
    """Whole-term match: NAT must not be found inside "signatures"."""
    pattern = r'(?<![A-Za-z0-9])' + re.escape(term) + r'(?![A-Za-z0-9])'
    return re.search(pattern, text, re.IGNORECASE) is not None
def page_texts(sources_dir):
    docs = {}
    for name in sorted(os.listdir(sources_dir)):
        if name.lower().endswith('.pdf'):
            doc = fitz.open(os.path.join(sources_dir, name))
            docs[name] = [page.get_text() for page in doc]
            doc.close()
    return docs


def cited_pages(evidence, docs):
    """Return [(doc, page_no, text)] for the pages a citation names."""
    out = []
    for doc_name, pages in docs.items():
        if doc_name not in evidence:
            continue
        for number in re.findall(r'น\.(\d+)', evidence):
            index = int(number) - 1
            if 0 <= index < len(pages):
                out.append((doc_name, index + 1, pages[index]))
    return out


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--rows', required=True)
    parser.add_argument('--terms', required=True)
    parser.add_argument('--sources', required=True,
                        help='folder holding the evidence PDFs (references/)')
    parser.add_argument('--evidence', default=None,
                        help='the merged annotated PDF that the rows now cite')
    parser.add_argument('--strict', action='store_true')
    parser.add_argument('--csv', default=None)
    args = parser.parse_args()

    rows = json.load(open(args.rows, encoding='utf-8-sig'))
    terms = json.load(open(args.terms, encoding='utf-8-sig'))
    docs = page_texts(args.sources)
    if args.evidence and os.path.exists(args.evidence):
        merged = fitz.open(args.evidence)
        docs[os.path.basename(args.evidence)] = [page.get_text() for page in merged]
        merged.close()

    PASS = ('Comply', 'ตรงตามข้อกำหนด')

    findings = []
    for row in rows:
        required = terms.get(row['id'])
        if not required:
            continue
        if row.get('status') not in PASS:
            # already downgraded: its missing terms are the reason, not a defect
            findings.append((row['id'], row['status'], '(not enforced)', 'skipped', ''))
            continue
        evidence = row.get('evidence', '')
        pages = cited_pages(evidence, docs)
        if not pages:
            findings.append((row['id'], row['status'], '<no resolvable page>', 'MISSING', ''))
            continue
        blob = ' '.join(text for _name, _no, text in pages).lower()
        for entry in required:
            alts = [entry] if isinstance(entry, str) else list(entry)
            label = alts[0]
            hit = any(has_term(blob, ' '.join(a.split())) for a in alts)
            where = ''
            if hit:
                for name, number, text in pages:
                    if any(has_term(text, ' '.join(a.split())) for a in alts):
                        where = '%s p.%d' % (name, number)
                        break
            findings.append((row['id'], row['status'], label,
                             'ok' if hit else 'MISSING', where))

    missing = [f for f in findings if f[3] == 'MISSING']
    skipped = [f for f in findings if f[3] == 'skipped']
    by_clause = {}
    for clause, status, term, verdict, where in missing:
        by_clause.setdefault(clause, []).append(term)

    for clause in sorted(by_clause):
        status = next(f[1] for f in findings if f[0] == clause)
        print('%-8s %-16s missing: %s' % (clause, status[:16], ', '.join(by_clause[clause])))

    print('%d clause(s) checked, %d term(s) checked, %d term(s) missing, '
          '%d clause(s) skipped (already ต้องตรวจสอบ)'
          % (len({f[0] for f in findings}) - len(skipped),
             len(findings) - len(skipped), len(missing), len(skipped)))

    if args.csv:
        with open(args.csv, 'w', newline='', encoding='utf-8-sig') as fh:
            writer = csv.writer(fh)
            writer.writerow(['clause', 'status', 'term', 'result', 'found_on'])
            writer.writerows(findings)
        print('report -> %s' % args.csv)

    if args.strict and missing:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
