#!/usr/bin/env python3
"""Check that this machine can run every tor-comply script.

    python scripts/doctor.py

Exit code 0 when nothing is broken, 1 when a required piece is missing.
"""
import os
import platform
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _bootstrap import find_thai_font, utf8_stdout  # noqa: E402

utf8_stdout()

OK, WARN, FAIL = "PASS", "WARN", "FAIL"
rows = []


def add(item, status, detail):
    rows.append((item, status, detail))


def check_python():
    version = sys.version_info
    detail = "%d.%d.%d (%s)" % (version.major, version.minor, version.micro, platform.system())
    add("python", OK if version >= (3, 9) else FAIL, detail)


def check_module(label, module, pip_name, required=True):
    try:
        __import__(module)
    except ImportError:
        if required:
            add(label, FAIL, "missing - python -m pip install %s" % pip_name)
        else:
            add(label, WARN, "missing - only needed for .docx TOR (-m pip install %s)" % pip_name)
        return
    version = ""
    try:
        version = __import__(module).__version__
    except Exception:
        pass
    add(label, OK, version or "installed")


def check_font():
    path = find_thai_font(warn=False)
    if path:
        add("Thai font", OK, path)
    else:
        add("Thai font", WARN,
            "not found - labels fall back to Helvetica (no Thai). Set TOR_COMPLY_FONT_FILE")


def check_cwd():
    probe = os.path.join(os.getcwd(), ".tor-comply-write-test")
    try:
        with open(probe, "w", encoding="utf-8") as handle:
            handle.write("ok")
        os.remove(probe)
        add("write access", OK, os.getcwd())
    except Exception as error:
        add("write access", FAIL, "%s (%s)" % (os.getcwd(), error))


def check_console():
    encoding = (getattr(sys.stdout, "encoding", "") or "").lower()
    ok = "utf" in encoding
    add("console", OK if ok else WARN,
        encoding if ok else "%s - Thai output may be garbled; scripts force UTF-8 when they run"
        % (encoding or "unknown"))


def main():
    check_python()
    check_module("openpyxl", "openpyxl", "openpyxl")
    check_module("PyMuPDF", "fitz", "pymupdf")
    check_module("python-docx", "docx", "python-docx", required=False)
    check_font()
    check_console()
    check_cwd()

    width = max(len(row[0]) for row in rows)
    print("tor-comply environment check - %s %s" % (platform.system(), platform.release()))
    print("")
    for item, status, detail in rows:
        print("  %-10s %-4s  %s" % (item, status, detail))
    failures = [row for row in rows if row[1] == FAIL]
    warnings = [row for row in rows if row[1] == WARN]
    print("")
    if failures:
        print("%d required item(s) missing." % len(failures))
        return 1
    if warnings:
        print("Runnable, with %d warning(s)." % len(warnings))
        return 0
    print("All good.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
