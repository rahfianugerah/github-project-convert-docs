"""Render: the PDF from a locked-down Chromium, one JPG per page, written safely into output/."""

import os
import re
import shutil
import tempfile
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pypdfium2 as pdfium  # type: ignore[import-untyped]
from playwright.sync_api import Browser, PdfMargins, Playwright, sync_playwright
from playwright.sync_api import Error as PlaywrightError

from app.settings import (
    JPG_DPI,
    JPG_QUALITY,
    MAX_PAGES,
    OUTPUT_DIR,
    RENDER_TIMEOUT_S,
    USER_AGENT,
)

# A4 portrait, per FR-OUT-04. Chromium rounds it to whole CSS pixels, 595.92 by 841.92 pt.
_PAGE_WIDTH = "210mm"
_PAGE_HEIGHT = "297mm"
_MARGIN: PdfMargins = {"top": "20mm", "bottom": "20mm", "left": "18mm", "right": "18mm"}
_POINTS_PER_INCH = 72
_MM_PER_INCH = 25.4
# True A4 at JPG_DPI: 1240 by 1754 px, whatever whole-pixel size Chromium rounds the page to.
_JPG_SIZE = (round(210 / _MM_PER_INCH * JPG_DPI), round(297 / _MM_PER_INCH * JPG_DPI))
# The only files cleanup may delete besides the PDF, per NFR-SEC-14.
_PAGE_IMAGE = re.compile(r"page-[0-9]{2,3}\.jpg")


@dataclass(frozen=True)
class RenderResult:
    """The files one run wrote."""

    pdf: Path
    pages: int
    jpgs: list[Path]


class ChromiumMissing(Exception):
    """Playwright's Chromium is not installed, per FR-FAIL-09."""


class ChromiumFailed(Exception):
    """Chromium did not start with its sandbox, per NFR-SEC-08; never retried without it."""


class RenderTimeout(Exception):
    """set_content and pdf together passed RENDER_TIMEOUT_S, per NFR-SEC-04."""


class TooManyPages(Exception):
    """The PDF is over MAX_PAGES, per NFR-SEC-15."""

    def __init__(self, pages: int) -> None:
        super().__init__("too many pages")
        self.pages = pages


class UnsafeOutput(Exception):
    """The output folder or a file in it leads outside output/, per NFR-SEC-14."""


def render(
    html: str, header: str, footer: str, out_dir: Path, name: str
) -> RenderResult:
    """Print html to out_dir/<name>.pdf and one JPG per page, replacing the old ones on success."""
    _check_inside(out_dir)
    pdf_bytes = _print_pdf(html, header, footer)
    document = pdfium.PdfDocument(pdf_bytes)
    try:
        pages = len(document)
        # Before any JPG and before anything is written, per NFR-SEC-15 and FR-FAIL-07.
        if pages > MAX_PAGES:
            raise TooManyPages(pages)
        width = 3 if pages > 99 else 2
        names = [
            f"{name}.pdf",
            *(f"page-{n:0{width}d}.jpg" for n in range(1, pages + 1)),
        ]
        OUTPUT_DIR.mkdir(exist_ok=True)
        # The run's own folder inside output/, the only one rmtree ever removes.
        temp = Path(tempfile.mkdtemp(prefix=".tmp-", dir=OUTPUT_DIR))
        try:
            (temp / names[0]).write_bytes(pdf_bytes)
            for index, jpg in enumerate(names[1:]):
                _write_jpg(document[index], temp / jpg)
            _publish(temp, out_dir, names)
        finally:
            shutil.rmtree(temp, ignore_errors=True)
    finally:
        document.close()
    return RenderResult(
        pdf=out_dir / names[0], pages=pages, jpgs=[out_dir / jpg for jpg in names[1:]]
    )


def _print_pdf(html: str, header: str, footer: str) -> bytes:
    """Run Chromium in a worker thread, so set_content and pdf together stop at the timeout."""
    # Playwright's pdf() takes no timeout, so the wait on the worker is its timeout.
    result: dict[str, Any] = {}
    worker = threading.Thread(
        target=_chromium, args=(html, header, footer, result), daemon=True
    )
    worker.start()
    worker.join(RENDER_TIMEOUT_S)
    if worker.is_alive():
        # The worker closes the browser when pdf() returns; at exit the driver takes it down.
        raise RenderTimeout
    if "error" in result:
        raise result["error"]
    return result["pdf"]


def _chromium(html: str, header: str, footer: str, result: dict[str, Any]) -> None:
    """Print one page in Chromium locked down per NFR-SEC-08, storing the PDF or the error."""
    try:
        with sync_playwright() as playwright:
            browser = _launch(playwright)
            try:
                context = browser.new_context(
                    java_script_enabled=False, offline=True, user_agent=USER_AGENT
                )
                page = context.new_page()
                # Installed before any content, so no request ever leaves the page.
                page.route("**/*", lambda route: route.abort())
                # 0 turns off Playwright's own 30 s default: the join in _print_pdf is the
                # one RENDER_TIMEOUT_S limit for set_content and pdf together.
                page.set_content(html, timeout=0)
                result["pdf"] = page.pdf(
                    width=_PAGE_WIDTH,
                    height=_PAGE_HEIGHT,
                    margin=_MARGIN,
                    print_background=True,
                    display_header_footer=True,
                    header_template=header,
                    footer_template=footer,
                    outline=True,
                    tagged=True,
                )
            finally:
                browser.close()
    except Exception as exc:  # noqa: BLE001 - handed to the caller's thread to raise
        result["error"] = exc


def _launch(playwright: Playwright) -> Browser:
    """Start Playwright's own Chromium with its sandbox, or raise the failure's class."""
    try:
        # No channel, no executable_path, and no argument, per NFR-SEC-08.
        return playwright.chromium.launch(chromium_sandbox=True)
    except PlaywrightError as exc:
        if "Executable doesn't exist" in exc.message:
            raise ChromiumMissing from None
        raise ChromiumFailed from None


def _write_jpg(page: pdfium.PdfPage, path: Path) -> None:
    """Draw one PDF page as a JPG at JPG_DPI and JPG_QUALITY, with no EXIF, per FR-OUT-03."""
    # pdfium's bitmap is 1242 px wide; the crop removes only blank right margin.
    image = (
        page.render(scale=JPG_DPI / _POINTS_PER_INCH).to_pil().crop((0, 0, *_JPG_SIZE))
    )
    image.save(path, "JPEG", quality=JPG_QUALITY)


def _publish(temp: Path, out_dir: Path, names: list[str]) -> None:
    """Move the new files into out_dir, then delete page images the new document lacks."""
    out_dir.mkdir(exist_ok=True)
    _check_inside(out_dir)
    stale = [
        path
        for path in out_dir.iterdir()
        if _PAGE_IMAGE.fullmatch(path.name) and path.name not in names
    ]
    targets = [out_dir / file for file in names]
    # Every path is checked before the first change, so a bad one changes nothing.
    for path in targets + stale:
        _check_inside(path)
    for file, target in zip(names, targets, strict=True):
        os.replace(temp / file, target)
    for path in stale:
        path.unlink()


def _check_inside(path: Path) -> None:
    """Stop the run when path, followed through any link or junction, leaves output/."""
    base = OUTPUT_DIR.resolve()
    # ROOT is resolved, so output/ resolving elsewhere means it is a link itself.
    if base != OUTPUT_DIR or not path.resolve().is_relative_to(base):
        raise UnsafeOutput
