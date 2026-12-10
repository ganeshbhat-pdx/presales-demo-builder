"""Headless Chrome or Edge for screenshots and PDF printing.

Called from Python with native paths, never through Git Bash, so the MSYS
file:/// path trap cannot happen. Every run gets a throwaway profile so
Chrome never attaches to the person's open browser.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

_CANDIDATES = {
    "win32": [
        r"%ProgramFiles%\Google\Chrome\Application\chrome.exe",
        r"%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe",
        r"%LocalAppData%\Google\Chrome\Application\chrome.exe",
        r"%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe",
        r"%ProgramFiles%\Microsoft\Edge\Application\msedge.exe",
    ],
    "darwin": [
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
        "/Applications/Chromium.app/Contents/MacOS/Chromium",
    ],
    "linux": ["google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "microsoft-edge"],
}


def find_browser() -> str | None:
    """DC_BROWSER env var first, then Chrome, then Edge (always present on Windows)."""
    env = os.environ.get("DC_BROWSER")
    if env and Path(env).is_file():
        return env
    plat = "win32" if sys.platform.startswith("win") else ("darwin" if sys.platform == "darwin" else "linux")
    for c in _CANDIDATES[plat]:
        p = os.path.expandvars(c)
        if os.path.isabs(p):
            if Path(p).is_file():
                return p
        else:
            found = shutil.which(p)
            if found:
                return found
    return None


def file_url(path: Path | str, fragment: str = "") -> str:
    """file:///C:/... URL. `fragment` may start with '#' or not."""
    url = Path(path).resolve().as_uri()
    if fragment:
        url += fragment if fragment.startswith("#") else "#" + fragment
    return url


def _run(args: list[str], timeout: int) -> subprocess.CompletedProcess:
    exe = find_browser()
    if not exe:
        raise RuntimeError("No Chrome or Edge found. Install Google Chrome or set DC_BROWSER to its path.")
    with tempfile.TemporaryDirectory(prefix="dc-browser-") as profile:
        base = [
            exe,
            "--headless=new",
            "--disable-gpu",
            "--no-first-run",
            "--no-default-browser-check",
            "--hide-scrollbars",
            "--allow-file-access-from-files",
            "--force-prefers-reduced-motion",
            f"--user-data-dir={profile}",
        ]
        return subprocess.run(base + args, capture_output=True, text=True, encoding="utf-8",
                              errors="replace", timeout=timeout)


# Headless Chrome lays a page out smaller than --window-size asks for (768x1024 measures
# 746x926) and never narrower than about 500 px. So an exact viewport is an iframe of exactly
# W x H CSS px at the top left of a larger window, and the capture is cropped back to it.
_FRAME = ("<!doctype html><html><head><meta charset=\"utf-8\"><style>html,body{margin:0;padding:0;"
          "overflow:hidden;background:#fff}iframe{display:block;border:0;width:%dpx;height:%dpx}</style>"
          "</head><body><iframe src=\"%s\"></iframe></body></html>")


def _framed(url: str, width: int, height: int, folder: Path) -> str:
    import html as _html
    page = folder / "frame.html"
    page.write_text(_FRAME % (width, height, _html.escape(url, quote=True)), encoding="utf-8")
    return file_url(page)


def screenshot(url: str, out: Path | str, width: int = 1440, height: int = 900,
               scale: float = 1.5, budget_ms: int = 12000, timeout: int = 90,
               exact: bool = True) -> Path:
    """PNG of `url` with a viewport of exactly width x height CSS px (at `scale` device pixels).

    exact=False is the raw --window-size capture (faster, viewport a little smaller than asked).
    Raises if the file is missing or empty.
    """
    out = Path(out).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    if out.exists():
        out.unlink()
    if not exact:
        _run([f"--window-size={width},{height}", f"--force-device-scale-factor={scale}",
              f"--virtual-time-budget={budget_ms}", f"--screenshot={out}", url], timeout)
    else:
        from PIL import Image
        with tempfile.TemporaryDirectory(prefix="dc-shot-") as d:
            raw = Path(d) / "raw.png"
            _run([f"--window-size={max(width, 520) + 40},{height + 160}",
                  f"--force-device-scale-factor={scale}", f"--virtual-time-budget={budget_ms}",
                  f"--screenshot={raw}", _framed(url, width, height, Path(d))], timeout)
            if raw.is_file() and raw.stat().st_size:
                with Image.open(raw) as im:
                    im.crop((0, 0, round(width * scale), round(height * scale))).save(out)
    if not out.is_file() or out.stat().st_size == 0:
        raise RuntimeError(f"Screenshot failed for {url}")
    return out


def dump_dom(url: str, width: int = 1440, height: int = 900, budget_ms: int = 10000,
             timeout: int = 120) -> str:
    """The page's DOM after its scripts ran (for example to read JSON a page writes into a <pre>)."""
    res = _run([f"--window-size={width},{height}", f"--virtual-time-budget={budget_ms}",
                "--dump-dom", url], timeout)
    return res.stdout or ""


def print_pdf(html: Path | str, out: Path | str, budget_ms: int = 15000, timeout: int = 180) -> Path:
    """Print an HTML file to PDF with no browser header or footer (the CSS @page boxes draw ours)."""
    out = Path(out).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    if out.exists():
        out.unlink()
    _run([
        "--no-pdf-header-footer",
        f"--virtual-time-budget={budget_ms}",
        f"--print-to-pdf={out}",
        file_url(html),
    ], timeout)
    if not out.is_file() or out.stat().st_size == 0:
        raise RuntimeError(f"PDF print failed for {html}")
    return out


if __name__ == "__main__":
    print(find_browser() or "none")
