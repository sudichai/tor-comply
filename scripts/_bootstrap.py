"""Portability helpers shared by every tor-comply script.

UTF-8 on the console, a dependency check that prints an install command instead of a
traceback, and a Thai font lookup that works on Windows, macOS and Linux.
"""
import glob
import os
import platform
import shutil
import subprocess
import sys

_WARNED = set()


def utf8_stdout():
    """Make Thai text printable on a cp874 / cp1252 / C locale console."""
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is None:
            continue
        try:
            reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


def require(module, package=None, pip_name=None):
    """Import a third-party module, or exit with the command that installs it."""
    try:
        return __import__(module)
    except ImportError:
        package = package or module
        pip_name = pip_name or package
        sys.stderr.write(
            "\nThis script needs %s (Python module %r).\n"
            "Install it with:\n"
            "    python -m pip install %s\n"
            "Then re-run. `python scripts/doctor.py` checks the whole environment.\n\n"
            % (package, module, pip_name)
        )
        raise SystemExit(3)


def _font_candidates():
    override = os.environ.get("TOR_COMPLY_FONT_FILE", "").strip()
    if override:
        yield override

    home = os.path.expanduser("~")
    names = [
        "THSarabunNew.ttf", "TH Sarabun New.ttf", "THSarabunNew Bold.ttf",
        "THSarabun.ttf", "Sarabun-Regular.ttf", "Sarabun.ttf",
        "NotoSansThai-Regular.ttf", "NotoSansThai.ttf",
        "Garuda.ttf", "Loma.ttf", "Norasi.ttf",
    ]

    system = platform.system().lower()
    if system == "windows":
        roots = [
            os.path.join(os.environ.get("LOCALAPPDATA", ""), "Microsoft", "Windows", "Fonts"),
            os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts"),
        ]
        for root in roots:
            for name in names + ["LeelawUI.ttf", "tahoma.ttf", "arial.ttf"]:
                yield os.path.join(root, name)
        return

    if system == "darwin":
        roots = ["/Library/Fonts", os.path.join(home, "Library", "Fonts"),
                 "/System/Library/Fonts/Supplemental", "/System/Library/Fonts"]
        for root in roots:
            for name in names:
                yield os.path.join(root, name)
        for root in roots:
            yield os.path.join(root, "Thonburi.ttc")
            yield os.path.join(root, "ThonburiUI.ttc")
        return

    # linux / bsd: fontconfig first, then the usual trees
    for pattern in ("Sarabun", "TH Sarabun New", "Noto Sans Thai", "Loma"):
        yield from _fc_match(pattern)
    roots = ["/usr/share/fonts", "/usr/local/share/fonts",
             os.path.join(home, ".fonts"), os.path.join(home, ".local", "share", "fonts")]
    for root in roots:
        for pattern in ("**/Sarabun*.ttf", "**/THSarabun*.ttf", "**/NotoSansThai*.ttf",
                        "**/tlwg/**/*.ttf", "**/loma*.ttf", "**/garuda*.ttf"):
            for path in sorted(glob.glob(os.path.join(root, pattern), recursive=True)):
                yield path
    for root in roots:
        for path in sorted(glob.glob(os.path.join(root, "**", "*.ttf"), recursive=True)):
            lowered = os.path.basename(path).lower()
            if "thai" in lowered or "sarabun" in lowered:
                yield path


def _fc_match(family):
    binary = shutil.which("fc-match")
    if not binary:
        return
    try:
        result = subprocess.run([binary, "-f", "%{file}", family],
                                capture_output=True, text=True, timeout=10)
    except Exception:
        return
    path = (result.stdout or "").strip()
    if path and os.path.isfile(path):
        yield path


_FONT = []


def find_thai_font(warn=True):
    """First Thai-capable font on this machine, or None."""
    if _FONT:
        return _FONT[0]
    for candidate in _font_candidates():
        if candidate and os.path.isfile(candidate):
            _FONT.append(candidate)
            return candidate
    _FONT.append(None)
    if warn and "font" not in _WARNED:
        _WARNED.add("font")
        sys.stderr.write(
            "\nNo Thai font found. Clause labels and notes in the evidence PDF would fall\n"
            "back to Helvetica, which cannot draw Thai. Install TH Sarabun New or Noto Sans\n"
            "Thai, or point TOR_COMPLY_FONT_FILE at a .ttf/.otf file:\n"
            "  Windows  copy THSarabunNew.ttf into %LOCALAPPDATA%\\Microsoft\\Windows\\Fonts\n"
            "  macOS    cp THSarabunNew.ttf ~/Library/Fonts/\n"
            "  Debian   sudo apt install fonts-thai-tlwg   (or fonts-noto-core)\n\n"
        )
    return None


def require_font():
    return find_thai_font()


def describe():
    return {
        "python": sys.version.split()[0],
        "platform": "%s %s" % (platform.system(), platform.release()),
        "thai_font": find_thai_font(warn=False),
    }
