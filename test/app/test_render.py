"""The PDF and page images from a locked-down Chromium, written safely into output/ (F-005).

These tests start Playwright's real Chromium, offline, with no request leaving the machine.
"""

import base64
import ctypes
import http.server
import io
import os
import re
import sys
import tempfile
import threading
from datetime import date
from pathlib import Path

import pypdfium2 as pdfium
import pytest
from fakes import FakeGitHub, doc_file, png, repository
from PIL import Image
from playwright.sync_api._generated import Browser, BrowserType, Page

import app.render
from app.content import Images
from app.document import build_html, page_templates
from app.render import (
    ChromiumMissing,
    RenderTimeout,
    TooManyPages,
    UnsafeOutput,
    render,
)
from app.settings import USER_AGENT

pytestmark = pytest.mark.usefixtures("env")

TODAY = date(2026, 11, 28)
A4_POINTS = (595.28, 841.89)
HEADER, FOOTER = page_templates("octo/demo", TODAY)
PAGE_BREAK = '<div style="break-before: page">page</div>'


@pytest.fixture
def out(monkeypatch, tmp_path):
    output = tmp_path / "output"
    monkeypatch.setattr(app.render, "OUTPUT_DIR", output)
    return output


@pytest.fixture
def server():
    """A local web server that counts every request Chromium might send."""
    hits = []

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            hits.append(self.path)
            self.send_response(200)
            self.end_headers()
            self.wfile.write(png())

        def log_message(self, *args):
            pass

    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_port}", hits
    httpd.shutdown()


def profiles():
    return {p.name for p in Path(tempfile.gettempdir()).glob("playwright*profile*")}


def raw_doc(body, title="octo/demo"):
    return f"<!DOCTYPE html><html><head><title>{title}</title></head><body>{body}</body></html>"


def page_text(page):
    textpage = page.get_textpage()
    try:
        return textpage.get_text_range()
    finally:
        textpage.close()


def snapshot(folder):
    return {p.name: p.read_bytes() for p in sorted(folder.iterdir())}


# One reference document, the full fixture, rendered once for the FR-OUT checks.


@pytest.fixture(scope="module")
def reference(tmp_path_factory):
    with pytest.MonkeyPatch.context() as patch:
        output = tmp_path_factory.mktemp("ref") / "output"
        patch.setattr(app.render, "OUTPUT_DIR", output)
        files = {
            **repository().files,
            "readme": doc_file(
                "readme",
                "README.md",
                '<h1>Demo</h1><p>Body text. <a href="https://example.com/">a link</a></p>',
            ),
        }
        html = build_html(repository(files=files), Images(FakeGitHub().client()), TODAY)
        before = profiles()
        result = render(html, HEADER, FOOTER, output / "octo-demo", "octo-demo")
        yield result, output, before


def test_fr_out_01_one_pdf_and_one_jpg_per_page_with_two_digit_names(reference):
    result, output, _ = reference
    folder = output / "octo-demo"
    assert result.pdf == folder / "octo-demo.pdf"
    names = sorted(p.name for p in folder.iterdir())
    assert names == [
        "octo-demo.pdf",
        *(f"page-{n:02d}.jpg" for n in range(1, result.pages + 1)),
    ]
    assert len(pdfium.PdfDocument(result.pdf)) == result.pages == len(result.jpgs)


def test_fr_out_03_each_jpg_is_1240_by_1754_at_quality_90(reference):
    result, _, _ = reference
    reference_q90 = io.BytesIO()
    Image.new("RGB", (8, 8)).save(reference_q90, "JPEG", quality=90)
    expected_tables = Image.open(reference_q90).quantization
    for jpg in result.jpgs:
        with Image.open(jpg) as image:
            assert image.format == "JPEG"
            assert image.quantization == expected_tables
            assert image.size == (1240, 1754), jpg.name


def test_fr_out_04_every_page_is_a4_portrait(reference):
    result, _, _ = reference
    for page in pdfium.PdfDocument(result.pdf):
        width, height = page.get_size()
        # ISO 216 allows 2 mm (5.7 pt); Chromium rounds the page to whole CSS pixels.
        assert abs(width - A4_POINTS[0]) < 2 and abs(height - A4_POINTS[1]) < 2


def test_fr_out_05_every_font_is_embedded(reference):
    data = reference[0].pdf.read_bytes()
    descriptors = data.count(b"/Type /FontDescriptor")
    assert descriptors > 0
    assert data.count(b"/FontFile") >= descriptors


def test_fr_out_06_every_page_has_the_header_and_footer(reference):
    result, _, _ = reference
    for number, page in enumerate(pdfium.PdfDocument(result.pdf), start=1):
        text = page_text(page)
        assert "octo/demo" in text
        assert f"Page {number} of {result.pages}" in text
        assert "Source: github.com/octo/demo, 2026-11-28" in text


def test_fr_out_07_outline_lists_each_section_and_the_pdf_is_tagged(reference):
    result, _, _ = reference
    document = pdfium.PdfDocument(result.pdf)
    toc = [
        (item.get_title(), item.get_dest().get_index()) for item in document.get_toc()
    ]
    titles = [title for title, _ in toc]
    for section in (
        "octo/demo",
        "At a glance",
        "About",
        "Releases",
        "Packages",
        "Contributing",
        "Code of Conduct",
        "Security Policy",
        "License",
    ):
        assert section in titles
    # FR-COMM-01: each section heading starts a new page.
    top = [
        index
        for title, index in toc
        if title
        in (
            "At a glance",
            "About",
            "Releases",
            "Packages",
            "Contributing",
            "Code of Conduct",
            "Security Policy",
            "License",
        )
    ]
    assert top == sorted(set(top))
    data = result.pdf.read_bytes()
    assert b"/StructTreeRoot" in data and b"/MarkInfo" in data


def test_fr_md_06_a_link_in_the_pdf_has_its_target(reference):
    assert b"(https://example.com/)" in reference[0].pdf.read_bytes()


def test_nfr_sec_15_metadata_holds_no_os_user_or_path_and_jpgs_have_no_exif(reference):
    result, _, _ = reference
    metadata = pdfium.PdfDocument(result.pdf).get_metadata_dict()
    assert metadata["Title"] == "octo/demo"
    data = result.pdf.read_bytes()
    user = os.environ.get("USERNAME") or os.environ.get("USER") or "nobody-at-all"
    for leak in (
        "Windows NT",
        "Windows",
        "Linux",
        "X11",
        "Macintosh",
        user,
        "C:\\",
        "/home/",
        "Users",
    ):
        assert leak not in " ".join(metadata.values()), leak
        assert leak.encode() not in data, leak
    for jpg in result.jpgs:
        with Image.open(jpg) as image:
            assert not image.getexif() and "exif" not in image.info
        assert b"Exif\x00\x00" not in jpg.read_bytes()


def test_nfr_read_01_body_text_is_at_least_11_pt(reference):
    document = pdfium.PdfDocument(reference[0].pdf)
    for page in document:
        textpage = page.get_textpage()
        searcher = textpage.search("Body text.")
        found = searcher.get_next()
        if found:
            index, count = found
            sizes = set()
            for i in range(index, index + count):
                if textpage.get_text_range(i, 1).isspace():
                    continue  # pdfium's generated spaces carry no font
                matrix = pdfium.raw.FS_MATRIX()
                pdfium.raw.FPDFText_GetMatrix(textpage.raw, i, ctypes.byref(matrix))
                size = pdfium.raw.FPDFText_GetFontSize(textpage.raw, i) * matrix.d
                sizes.add(round(size, 2))
            assert min(sizes) >= 10.95, sizes  # 14.66 px at 0.75 pt per px
            return
    pytest.fail("body text not found")


def test_nfr_sec_14_no_temporary_folder_or_chromium_profile_is_left(reference):
    _, output, before = reference
    assert not list(output.glob(".tmp-*"))
    assert profiles() <= before


# FR-OUT-02, FR-FAIL-07, NFR-SEC-14, NFR-SEC-15: replacing and refusing


def test_fr_out_02_second_run_with_fewer_pages_keeps_only_its_own_images(out):
    folder = out / "octo-demo"
    first = render(raw_doc("one" + PAGE_BREAK * 2), HEADER, FOOTER, folder, "octo-demo")
    assert first.pages == 3
    (folder / "notes.txt").write_text("mine", encoding="utf-8")
    (folder / "page-1.jpg").write_bytes(b"not ours")  # one digit: not a page image name
    second = render(raw_doc("only"), HEADER, FOOTER, folder, "octo-demo")
    assert second.pages == 1
    assert sorted(p.name for p in folder.iterdir()) == [
        "notes.txt",
        "octo-demo.pdf",
        "page-01.jpg",
        "page-1.jpg",
    ]
    assert len(pdfium.PdfDocument(folder / "octo-demo.pdf")) == 1


def test_nfr_sec_15_over_the_page_limit_writes_nothing_and_keeps_the_earlier_document(
    out, monkeypatch
):
    folder = out / "octo-demo"
    render(raw_doc("one"), HEADER, FOOTER, folder, "octo-demo")
    before = snapshot(folder)
    monkeypatch.setattr(app.render, "MAX_PAGES", 1)
    with pytest.raises(TooManyPages) as exc:
        render(raw_doc("one" + PAGE_BREAK), HEADER, FOOTER, folder, "octo-demo")
    assert exc.value.pages == 2
    assert snapshot(folder) == before
    assert not list(out.glob(".tmp-*"))


def make_link(link, target):
    if sys.platform == "win32":
        import _winapi

        _winapi.CreateJunction(str(target), str(link))
    else:
        link.symlink_to(target, target_is_directory=True)


def test_nfr_sec_14_document_folder_linked_outside_stops_the_run(out, tmp_path):
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "page-01.jpg").write_bytes(b"keep")
    out.mkdir()
    make_link(out / "octo-demo", outside)
    with pytest.raises(UnsafeOutput):
        render(raw_doc("x"), HEADER, FOOTER, out / "octo-demo", "octo-demo")
    assert snapshot(outside) == {"page-01.jpg": b"keep"}


def test_nfr_sec_14_output_folder_that_is_itself_a_link_stops_the_run(out, tmp_path):
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    make_link(out, elsewhere)
    with pytest.raises(UnsafeOutput):
        render(raw_doc("x"), HEADER, FOOTER, out / "octo-demo", "octo-demo")
    assert list(elsewhere.iterdir()) == []


# NFR-SEC-08: Chromium lockdown, NFR-SEC-06 and NFR-SEC-09 in the PDF


@pytest.fixture
def spy(monkeypatch):
    calls = []

    def wrap(cls, name):
        original = getattr(cls, name)

        def recorder(self, *args, **kwargs):
            calls.append((name, args, kwargs))
            return original(self, *args, **kwargs)

        monkeypatch.setattr(cls, name, recorder)

    wrap(BrowserType, "launch")
    wrap(Browser, "new_context")
    wrap(Page, "route")
    wrap(Page, "set_content")
    wrap(Page, "goto")
    return calls


def image_objects(pdf):
    found = []
    for page in pdfium.PdfDocument(pdf):
        width, height = page.get_size()
        for obj in page.get_objects(
            filter=[pdfium.raw.FPDF_PAGEOBJ_IMAGE], max_depth=5
        ):
            found.append((obj.get_bounds(), (width, height)))
    return found


def image_sizes(pdf):
    return [
        (obj.get_px_size(), obj.get_bounds())
        for page in pdfium.PdfDocument(pdf)
        for obj in page.get_objects(filter=[pdfium.raw.FPDF_PAGEOBJ_IMAGE], max_depth=5)
    ]


def test_nfr_sec_08_chromium_is_locked_down_and_nothing_leaves_the_page(
    out, server, spy, tmp_path
):
    base, hits = server
    local_png = tmp_path / "local.png"
    local_png.write_bytes(png(40, 40))
    body = (
        f'<img src="{local_png.as_uri()}"><img src="{base}/a.png">'
        f'<link rel="stylesheet" href="{base}/s.css"><iframe src="{base}/f"></iframe>'
        f'<script src="{base}/x.js"></script><object data="{base}/o"></object>'
        f'<video src="{base}/v.mp4"></video><p style="background:url({base}/bg.png)">x</p>'
    )
    result = render(raw_doc(body), HEADER, FOOTER, out / "octo-demo", "octo-demo")
    assert hits == []
    # Neither image was loaded: each <img> shows only Chromium's own 14 by 16 broken-image icon.
    assert [size for size, _ in image_sizes(result.pdf)] == [(14, 16), (14, 16)]
    names = [name for name, _, _ in spy]
    assert "goto" not in names
    assert names.index("route") < names.index("set_content")
    launch = next(kwargs for name, _, kwargs in spy if name == "launch")
    assert launch == {"chromium_sandbox": True}
    context = next(kwargs for name, _, kwargs in spy if name == "new_context")
    assert context == {
        "java_script_enabled": False,
        "offline": True,
        "user_agent": USER_AGENT,
    }
    data = result.pdf.read_bytes()
    for active in (b"/JavaScript", b"/JS ", b"/JS(", b"/Launch", b"/EmbeddedFile"):
        assert active not in data


def test_nfr_sec_09_hostile_svg_and_a_tall_image_render_safely(out, server):
    base, hits = server
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
        'width="200" height="50"><script>document.title="pwned"</script>'
        '<image href="file:///C:/Windows/win.ini" width="10" height="10"/>'
        f'<image href="{base}/svg.png" width="10" height="10"/>'
        '<text x="0" y="20">svg-ok</text></svg>'
    ).encode()
    raw = "https://raw.githubusercontent.com/octo/demo/main/"
    github = FakeGitHub({f"{raw}hostile.svg": svg, f"{raw}tall.png": png(1, 100_000)})
    readme = doc_file(
        "readme",
        "README.md",
        '<p><img src="hostile.svg" alt="s"></p><p><img src="tall.png" alt="t"></p>',
    )
    repo = repository(
        files={"readme": readme}, releases=[], release_count=0, packages=None
    )
    html = build_html(repo, Images(github.client()), TODAY)
    assert html.count("data:image/") == 2
    result = render(html, HEADER, FOOTER, out / "octo-demo", "octo-demo")
    assert hits == []
    text = " ".join(page_text(p) for p in pdfium.PdfDocument(result.pdf))
    assert "pwned" not in text and "fonts]" not in text.lower() and "16-bit" not in text
    tall = [pos for pos, _ in image_objects(result.pdf)]
    assert tall, "the images were drawn"
    for (left, bottom, right, top), (width, height) in image_objects(result.pdf):
        assert 0 <= left and right <= width and 0 <= bottom and top <= height


def test_fr_md_05_long_code_line_and_wide_table_fit_the_page_width(out):
    line = "x" * 300
    cells = "".join(f"<td>{'w' * 40}{n}</td>" for n in range(12))
    readme = doc_file(
        "readme",
        "README.md",
        f"<pre><code>{line}</code></pre><table><tr>{cells}</tr></table><p>{'y' * 400}</p>",
    )
    repo = repository(
        files={"readme": readme}, releases=[], release_count=0, packages=None
    )
    html = build_html(repo, Images(FakeGitHub().client()), TODAY)
    result = render(html, HEADER, FOOTER, out / "octo-demo", "octo-demo")
    right_margin = 18 / 25.4 * 72
    for page in pdfium.PdfDocument(result.pdf):
        width, _ = page.get_size()
        textpage = page.get_textpage()
        for i in range(textpage.count_chars()):
            left, _, right, _ = textpage.get_charbox(i)
            assert left >= 0 and right <= width - right_margin + 1


def test_fr_out_07_a_heading_that_starts_a_page_is_named_once_in_the_outline(out):
    # Paragraphs of uneven length push some headings to the top of a page.
    body = "".join(
        f"<h2>Part {k}</h2><p>{'word ' * ((k * 7 % 23 + 1) * 15)}</p>"
        for k in range(1, 31)
    )
    repo = repository(
        files={"readme": doc_file("readme", "README.md", body)},
        releases=[],
        release_count=0,
        packages=None,
    )
    html = build_html(repo, Images(FakeGitHub().client()), TODAY)
    result = render(html, HEADER, FOOTER, out / "octo-demo", "octo-demo")
    document = pdfium.PdfDocument(result.pdf)
    assert any(page_text(page).startswith("Part ") for page in document)
    parts = [
        t for item in document.get_toc() if (t := item.get_title()).startswith("Part")
    ]
    assert parts == [f"Part {k}" for k in range(1, 31)]


# FR-FAIL-09, NFR-SEC-04: Chromium missing, and the render timeout


def test_fr_fail_09_missing_chromium_raises_and_writes_nothing(
    out, monkeypatch, tmp_path
):
    empty = tmp_path / "browsers"
    empty.mkdir()
    monkeypatch.setenv("PLAYWRIGHT_BROWSERS_PATH", str(empty))
    with pytest.raises(ChromiumMissing):
        render(raw_doc("x"), HEADER, FOOTER, out / "octo-demo", "octo-demo")
    assert not (out / "octo-demo").exists()


def test_nfr_sec_04_render_over_the_time_limit_raises_and_writes_nothing(
    out, monkeypatch
):
    monkeypatch.setattr(app.render, "RENDER_TIMEOUT_S", 0.01)
    with pytest.raises(RenderTimeout):
        render(raw_doc("x"), HEADER, FOOTER, out / "octo-demo", "octo-demo")
    assert not (out / "octo-demo").exists()
    # The abandoned worker closes its browser once pdf() returns.
    for thread in threading.enumerate():
        if (
            thread is not threading.current_thread()
            and thread.daemon
            and thread.name.startswith("Thread")
        ):
            thread.join(60)


def test_nfr_sec_08_code_holds_no_weakening_argument():
    source = Path(app.render.__file__).read_text(encoding="utf-8")
    assert "chromium_sandbox=True" in source
    assert re.findall(r"\.launch\([^)]*\)", source) == [
        ".launch(chromium_sandbox=True)"
    ]
    for banned in (
        "goto(",
        "--no-sandbox",
        "--disable-web-security",
        "--allow-file-access",
        "executable_path=",
        "channel=",
        "ignore_default_args",
        "file://",
    ):
        assert banned not in source, banned
    # NFR-SEC-04: one RENDER_TIMEOUT_S limit covers launch, set_content and pdf together.
    assert "worker.join(RENDER_TIMEOUT_S)" in source


# Security review, section 7: Needs Verification


def test_nfr_sec_08_the_meta_csp_is_applied_with_javascript_off(out):
    # Item 4: a second, unhashed <style> must be blocked, or the body would print blank.
    html = html_of_fixture().replace(
        "</head>", "<style>body{display:none}</style></head>"
    )
    result = render(html, HEADER, FOOTER, out / "octo-demo", "octo-demo")
    first = page_text(pdfium.PdfDocument(result.pdf)[0])
    assert "A demo repository" in first and "Generated 2026-11-28" in first


def test_nfr_sec_09_png_bytes_labelled_svg_are_not_decoded(out):
    # Item 5, finding 3's impact: Chromium gives image/svg+xml bytes to the XML parser only.
    red = base64.b64encode(png(120, 120)).decode()
    body = f'<img src="data:image/svg+xml;base64,{red}" alt="x">'
    result = render(raw_doc(body), HEADER, FOOTER, out / "octo-demo", "octo-demo")
    assert all(size != (120, 120) for size, _ in image_sizes(result.pdf))
    with Image.open(result.jpgs[0]) as page:
        reds = [
            p
            for p in page.convert("RGB").get_flattened_data()
            if p[0] > 150 and p[1] < 90 and p[2] < 90
        ]
    assert reds == []


def html_of_fixture():
    return build_html(repository(), Images(FakeGitHub().client()), TODAY)
