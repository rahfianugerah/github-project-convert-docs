"""One sanitizer for all GitHub HTML, and the image downloader, mocked at the transport (F-005)."""

import base64
import io
import os
import re
from types import SimpleNamespace

import httpx
import pytest
from fakes import RAW, FakeGitHub, png, png_header
from PIL import Image

import app.content
from app.content import Images, clean_html
from app.settings import MB

pytestmark = pytest.mark.usefixtures("env", "no_network")

ROOT_RAW = f"{RAW}/octo/demo/main/"
ROOT_BLOB = "https://github.com/octo/demo/blob/main/"
SUB_RAW = f"{RAW}/octo/demo/main/.github/"
SUB_BLOB = "https://github.com/octo/demo/blob/main/.github/"
PILLOW_DEFAULT_MAX = Image.MAX_IMAGE_PIXELS


def clean(html, routes=None, raw=ROOT_RAW, blob=ROOT_BLOB, depth=0):
    github = FakeGitHub(routes)
    images = Images(github.client())
    return clean_html(html, raw, blob, images, depth), github


def image_bytes(fmt, size=(3, 2)):
    buffer = io.BytesIO()
    Image.new("RGB", size, (10, 120, 200)).save(buffer, fmt)
    return buffer.getvalue()


def data_uris(html):
    return re.findall(r'src="data:([^;]+);base64,([^"]+)"', html)


# NFR-SEC-06: one sanitizer, and its hostile fixture

HOSTILE = (
    "<script>alert(1)</script><style>body{display:none}</style>"
    '<p onclick="alert(1)" style="color:red" id="x" name="y" data-x="1">para</p>'
    '<svg><a xlink:href="javascript:alert(1)"><text>svgtext</text></a></svg>'
    "<math><mi>x</mi></math>"
    '<a href="data:text/html,x">d</a>'
    '<a href="JaVaScRiPt:x">j</a>'
    '<a href="java&#x09;script:x">t</a>'
    '<a href=" javascript:x">s</a>'
    '<a href="vbscript:msgbox">v</a>'
    '<meta http-equiv="refresh" content="0;url=https://example.com">'
    '<base href="https://example.com/">'
    '<img srcset="https://example.com/a.png 2x" alt="two-x">'
    '<img src="data:image/png;base64,iVBORw0KGgo=" alt="inline">'
    '<div class="doc-cover">cover</div>'
    '<input type="text" value="x">'
    "<details><summary>more</summary>closed</details>"
    '<iframe src="https://example.com"></iframe><object data="x"></object>'
    '<embed src="x"><form action="https://example.com"><button>b</button></form>'
    "<!-- a comment -->"
    '<img src="x.png" onerror="alert(1)" alt="err">'
    '<a href="https://example.com/ok" onmouseover="x" target="_blank" rel="opener">ok</a>'
    '<div class="markdown-alert markdown-alert-warning evil">'
    '<p class="markdown-alert-title">Warning</p></div>'
    '<p dir="rtl" align="center">rtl</p>'
)


def test_nfr_sec_06_hostile_fixture_leaves_nothing_active():
    html, _ = clean(HOSTILE)
    lower = html.lower()
    for banned in (
        "<script",
        "javascript:",
        "vbscript:",
        "<iframe",
        "<object",
        "<embed",
        "<form",
        "<svg",
        "<math",
        "<meta",
        "<base",
        "style=",
        "doc-",
        "<!--",
        "srcset",
        ' id="',
        ' name="',
        "data-x",
        "alert(1)",
        "display:none",
        "target=",
        "rel=",
        "value=",
    ):
        assert banned not in lower, banned
    assert not re.search(r"\son[a-z]+=", lower)
    # data: only ever inside an img src, and here no image was fetched.
    assert "data:" not in lower
    assert "<details open" in lower
    assert '<input type="checkbox" disabled="disabled">' in lower
    assert 'class="markdown-alert markdown-alert-warning"' in html
    assert 'class="markdown-alert-title"' in html
    assert 'dir="rtl"' in html and 'align="center"' in html
    assert '<a href="https://example.com/ok">ok</a>' in html
    assert (
        "<em>inline</em>" in html
        and "<em>err</em>" in html
        and "<em>two-x</em>" in html
    )


def test_nfr_sec_06_the_filter_never_raises_and_prints_nothing(monkeypatch, capsys):
    def boom(self, url):
        raise RuntimeError("leak")

    monkeypatch.setattr(Images, "data_uri", boom)
    html, _ = clean('<p><img src="a.png" alt="a"></p>')
    assert html == "<p><em>a</em></p>"
    assert capsys.readouterr() == ("", "")


# FR-MD-02: relative links and images


def test_fr_md_02_relative_links_resolve_against_the_folder_and_the_root():
    html, _ = clean(
        '<a href="docs/guide.md">g</a><a href="#install">i</a>'
        '<a href="/LICENSE">l</a><a href="mailto:a@b.example">m</a>'
        '<a href="https://example.com/x">x</a><a href="//evil.example/p">p</a>'
    )
    assert re.findall(r'href="([^"]+)"', html) == [
        f"{ROOT_BLOB}docs/guide.md",
        "#install",
        f"{ROOT_BLOB}LICENSE",
        "mailto:a@b.example",
        "https://example.com/x",
        "https://evil.example/p",
    ]


def test_fr_md_02_in_a_subfolder_dot_dot_and_slash_paths_count_from_the_root():
    routes = {f"{ROOT_RAW}img/logo.png": png(), f"{SUB_RAW}local.png": png()}
    html, github = clean(
        '<a href="../README.md">r</a><a href="/docs/x.md">d</a>'
        '<img src="/img/logo.png" alt="a"><img src="local.png" alt="b">',
        routes,
        SUB_RAW,
        SUB_BLOB,
        depth=1,
    )
    assert re.findall(r'href="([^"]+)"', html) == [
        f"{ROOT_BLOB}README.md",
        f"{ROOT_BLOB}docs/x.md",
    ]
    assert github.paths() == [
        "/octo/demo/main/img/logo.png",
        "/octo/demo/main/.github/local.png",
    ]
    assert len(data_uris(html)) == 2


def test_fr_md_02_relative_image_is_fetched_from_raw_and_inlined():
    logo = png()
    html, github = clean(
        '<img src="img/logo.png" alt="logo">', {f"{ROOT_RAW}img/logo.png": logo}
    )
    assert [str(r.url) for r in github.sent] == [f"{ROOT_RAW}img/logo.png"]
    assert data_uris(html) == [("image/png", base64.b64encode(logo).decode())]
    assert "authorization" not in github.sent[0].headers


# FR-MD-03 and NFR-SEC-02: an image that is not shown


@pytest.mark.parametrize(
    "src",
    [
        "http://169.254.169.254/latest/meta-data/",
        "http://127.0.0.1/",
        "http://[::1]/",
        "https://example.com/x.png",
        "//evil.example/x.png",
        "https://raw.githubusercontent.com.evil.example/x.png",
        "https://evilgithubusercontent.com/x.png",
        "https://api.github.com/user",
        "file:///C:/Windows/win.ini",
        "javascript:alert(1)",
    ],
)
def test_nfr_sec_02_image_off_the_content_list_shows_alt_text_and_is_never_requested(
    src,
):
    html, github = clean(f'<a href="{ROOT_BLOB}x"><img src="{src}" alt="badge"></a>')
    assert html == f'<a href="{ROOT_BLOB}x"><em>badge</em></a>'
    assert github.sent == []


@pytest.mark.parametrize(
    "route",
    [
        404,
        403,
        451,
        502,
        lambda r: httpx.Response(200, content=b"x" * (5 * MB + 1)),
        b"%!PS-Adobe-3.0 EPSF-3.0\n%%BoundingBox: 0 0 10 10\n",
        b"<html><body>not an image</body></html>",
    ],
    ids=["404", "403", "451", "502", "over-5mb", "eps", "html"],
)
def test_fr_md_03_image_that_fails_or_is_not_supported_shows_alt_text(route):
    html, github = clean('<img src="x.png" alt="pic">', {f"{ROOT_RAW}x.png": route})
    assert html == "<em>pic</em>"
    assert len(github.sent) == 1


def test_fr_md_03_image_without_alt_shows_the_word_image():
    html, _ = clean('<img src="https://example.com/x.png">')
    assert html == "<em>image</em>"


def test_fr_md_03_alt_text_is_escaped():
    html, _ = clean(
        '<img src="https://example.com/x.png" alt="&lt;b&gt; &amp; &quot;">'
    )
    assert html == "<em>&lt;b&gt; &amp; &quot;</em>"


# FR-MD-01, FR-MD-04: GFM and the layout HTML GitHub keeps

GFM = (
    "<h1>T</h1><h2>T</h2><h3>T</h3><h4>T</h4><h5>T</h5><h6>T</h6>"
    "<p><em>e</em> <strong>s</strong> <del>d</del> <code>c</code></p>"
    '<ol start="3"><li>one</li></ol><ul><li><input type="checkbox" checked> task</li></ul>'
    '<table><thead><tr><th align="right">h</th></tr></thead><tbody><tr><td colspan="2">c</td></tr></tbody></table>'
    "<blockquote><p>q</p></blockquote><pre><code>code</code></pre><hr>"
    '<p align="center"><img src="a.png" width="100" height="50" align="right" alt="a"><br>x</p>'
    '<div align="center"><details><summary>s</summary><p>inside</p></details></div>'
    '<picture><source media="(prefers-color-scheme: dark)" srcset="dark.png">'
    '<img src="light.png" alt="light"></picture>'
)


def test_fr_md_01_and_fr_md_04_gfm_and_layout_html_survive():
    routes = {f"{ROOT_RAW}a.png": png(), f"{ROOT_RAW}light.png": png()}
    html, github = clean(GFM, routes)
    for kept in (
        "<h1>",
        "<h6>",
        "<em>e</em>",
        "<strong>s</strong>",
        "<del>d</del>",
        "<code>c</code>",
        'ol start="3"',
        'checked="',
        'th align="right"',
        'td colspan="2"',
        "<blockquote>",
        "<pre><code>code</code></pre>",
        "<hr>",
        'p align="center"',
        'width="100"',
        'height="50"',
        "<br>",
        'div align="center"',
        "<details open",
        "<summary>s</summary>",
    ):
        assert kept in html, kept
    assert "<picture" not in html and "<source" not in html and "dark.png" not in html
    assert "/octo/demo/main/light.png" in github.paths()
    assert len(data_uris(html)) == 2


# FR-MD-08: blocks GitHub draws with JavaScript


@pytest.mark.parametrize(
    ("lang", "label"),
    [
        ("mermaid", "Diagram (Mermaid source)"),
        ("geojson", "Map (GeoJSON source)"),
        ("topojson", "Map (TopoJSON source)"),
        ("stl", "3D model (STL source)"),
        ("math", "Math (source)"),
    ],
)
def test_fr_md_08_source_block_gets_its_label_and_keeps_its_source(lang, label):
    html, _ = clean(f'<pre lang="{lang}" aria-label="Raw"><code>A--&gt;B</code></pre>')
    assert html.startswith(f"<p><strong>{label}</strong></p><pre")
    assert "A--&gt;B" in html


def test_fr_md_08_display_math_becomes_a_labelled_pre():
    html, _ = clean(
        '<math-renderer class="js-display-math" data-x="1">$$x^2$$</math-renderer>'
    )
    assert html == "<p><strong>Math (source)</strong></p><pre>$$x^2$$</pre>"


# NFR-SEC-09: images, by their bytes


@pytest.mark.parametrize(
    ("fmt", "mime"),
    [
        ("PNG", "image/png"),
        ("JPEG", "image/jpeg"),
        ("GIF", "image/gif"),
        ("WEBP", "image/webp"),
    ],
)
def test_nfr_sec_09_type_comes_from_the_bytes(fmt, mime):
    # Named .svg and served as text/html: neither the name nor the header decides.
    data = image_bytes(fmt)

    def route(request):
        return httpx.Response(200, content=data, headers={"content-type": "text/html"})

    html, _ = clean('<img src="x.svg" alt="a">', {f"{ROOT_RAW}x.svg": route})
    assert [m for m, _ in data_uris(html)] == [mime]


SVG = (
    b'<?xml version="1.0"?><svg xmlns="http://www.w3.org/2000/svg" '
    b'xmlns:xlink="http://www.w3.org/1999/xlink" width="10" height="10">'
    b"<script>alert(1)</script>"
    b'<image href="file:///C:/Windows/win.ini"/><image href="https://example.com/x.png"/></svg>'
)


def test_nfr_sec_09_svg_is_inlined_unparsed_as_svg_xml():
    html, _ = clean('<img src="x.png" alt="a">', {f"{ROOT_RAW}x.png": SVG})
    assert data_uris(html) == [("image/svg+xml", base64.b64encode(SVG).decode())]


def test_nfr_sec_09_svg_start_tag_past_the_first_kilobyte_is_refused():
    late = b"<!--" + b"x" * 1100 + b"-->" + SVG
    html, _ = clean('<img src="x.png" alt="a">', {f"{ROOT_RAW}x.png": late})
    assert html == "<em>a</em>"


@pytest.mark.parametrize(
    "size",
    [(20000, 20000), (10000, 10000), (6000, 5000), (1, 25_000_001)],
    ids=["400mp-bomb", "100mp-warning", "30mp", "tall-over-25mp"],
)
def test_nfr_sec_09_image_over_25_mp_shows_alt_text_quietly(size, recwarn, capsys):
    html, _ = clean(
        '<img src="x.png" alt="big">', {f"{ROOT_RAW}x.png": png_header(*size)}
    )
    assert html == "<em>big</em>"
    assert not [
        w for w in recwarn if issubclass(w.category, Image.DecompressionBombWarning)
    ]
    assert capsys.readouterr() == ("", "")
    assert Image.MAX_IMAGE_PIXELS == PILLOW_DEFAULT_MAX


def test_nfr_sec_09_image_at_exactly_25_mp_and_a_1_by_100000_image_are_shown():
    routes = {
        f"{ROOT_RAW}a.png": png_header(5000, 5000),
        f"{ROOT_RAW}b.png": png(1, 100_000),
    }
    html, _ = clean('<img src="a.png" alt="a"><img src="b.png" alt="b">', routes)
    assert len(data_uris(html)) == 2


def test_nfr_sec_09_document_stops_at_100_mp():
    routes = {f"{ROOT_RAW}{n}.png": png_header(6000, 4000) for n in range(5)}
    html, _ = clean(
        "".join(f'<img src="{n}.png" alt="i{n}">' for n in range(5)), routes
    )
    assert len(data_uris(html)) == 4 and html.endswith("<em>i4</em>")


def test_nfr_sec_09_reused_image_counts_once_per_use_but_is_fetched_once():
    html, github = clean(
        '<img src="a.png" alt="a">' * 5, {f"{ROOT_RAW}a.png": png_header(6000, 4000)}
    )
    assert len(github.sent) == 1
    assert len(data_uris(html)) == 4 and html.endswith("<em>a</em>")


def test_nfr_sec_06_content_data_uri_never_reaches_the_document():
    html, github = clean(
        f'<img src="data:image/png;base64,{base64.b64encode(png()).decode()}" alt="d">'
    )
    assert html == "<em>d</em>" and github.sent == []


# NFR-SEC-05: image count and total


def test_nfr_sec_05_sixty_images_fetch_fifty_and_show_ten_as_alt_text():
    routes = {f"{ROOT_RAW}{n}.png": png() for n in range(60)}
    html, github = clean(
        "".join(f'<img src="{n}.png" alt="i{n}">' for n in range(60)), routes
    )
    assert len(github.sent) == 50
    assert len(data_uris(html)) == 50
    assert html.count("<em>") == 10


def test_nfr_sec_05_images_stop_at_50_mb_in_total():
    noise = Image.frombytes("RGB", (1290, 1290), os.urandom(1290 * 1290 * 3))
    buffer = io.BytesIO()
    noise.save(buffer, "PNG", compress_level=0)
    big = buffer.getvalue()
    assert 4.7 * MB < len(big) < 5 * MB
    routes = {f"{ROOT_RAW}{n}.png": big for n in range(12)}
    html, _ = clean(
        "".join(f'<img src="{n}.png" alt="i{n}">' for n in range(12)), routes
    )
    shown = len(data_uris(html))
    assert shown * len(big) <= 50 * MB and shown == 10


CHUNK = 64 * 1024


def serving(routes_body):
    """A handler streaming each body in 64 KB chunks, recording the bytes the client pulled."""
    served = []

    def handler(request):
        body = routes_body[request.url.path]
        served.append(0)
        index = len(served) - 1

        def chunks():
            for start in range(0, len(body), CHUNK):
                served[index] += len(body[start : start + CHUNK])
                yield body[start : start + CHUNK]

        return httpx.Response(200, content=chunks())

    return handler, served


def test_nfr_sec_05_bytes_fetched_for_rejected_images_count_toward_50_mb():
    # Security finding 2, Done When 2a: 4 images of 25 MP use up the pixels, then 46 of 5 MB.
    bodies = {f"/octo/demo/main/{n}.png": png_header(5000, 5000) for n in range(4)}
    bodies |= {
        f"/octo/demo/main/{n}.png": png_header(1, 1, pad=5 * MB - 200)
        for n in range(4, 50)
    }
    handler, served = serving(bodies)
    routes = {f"{RAW}{path}": handler for path in bodies}
    html, _ = clean(
        "".join(f'<img src="{n}.png" alt="i{n}">' for n in range(50)), routes
    )
    # A body refused at its cap may overrun by the one chunk that crossed it.
    assert sum(served) <= 50 * MB + CHUNK
    assert len(data_uris(html)) == 4


def test_nfr_sec_05_bodies_refused_as_too_large_count_toward_50_mb():
    # Security finding 2, Done When 2b: 50 bodies of 6 MB, each refused at its 5 MB cap.
    bodies = {f"/octo/demo/main/{n}.png": b"\x00" * (6 * MB) for n in range(50)}
    handler, served = serving(bodies)
    routes = {f"{RAW}{path}": handler for path in bodies}
    html, _ = clean(
        "".join(f'<img src="{n}.png" alt="i{n}">' for n in range(50)), routes
    )
    assert len(served) <= 10
    assert html.count("<em>") == 50


def test_nfr_sec_06_content_data_images_use_no_fetch_slot():
    # Security finding 1, Done When 1: nh3 drops a content data: src before the filter runs.
    content = "".join(
        f'<img src="data:image/png;base64,{base64.b64encode(png(n + 1, 1)).decode()}" alt="d{n}">'
        for n in range(50)
    )
    html, github = clean(
        content + '<img src="real.png" alt="real">', {f"{ROOT_RAW}real.png": png()}
    )
    assert [r.url.path for r in github.sent] == ["/octo/demo/main/real.png"]
    assert len(data_uris(html)) == 1 and 'href="data:' not in html


@pytest.mark.parametrize("size", [(20000, 20000), (10000, 10000)])
def test_nfr_sec_09_bomb_holding_an_svg_tag_is_never_inlined_as_svg(size):
    # Security finding 3, Done When 3: <svg> in a tEXt chunk inside the first kilobyte.
    bomb = png_header(*size, text=b"<svg>")
    assert b"<svg>" in bomb[:1024]
    html, _ = clean('<img src="x.png" alt="bomb">', {f"{ROOT_RAW}x.png": bomb})
    assert html == "<em>bomb</em>"


# NFR-SEC-04: the 60 s image budget


def test_nfr_sec_04_image_step_stops_within_80_s_when_every_image_times_out(
    monkeypatch,
):
    clock = SimpleNamespace(now=0.0)
    monkeypatch.setattr(
        app.content, "time", SimpleNamespace(monotonic=lambda: clock.now)
    )

    def slow(request):
        clock.now += 20  # each fetch fails at its 20 s deadline
        raise httpx.ReadTimeout("slow", request=request)

    routes = {f"{ROOT_RAW}{n}.png": slow for n in range(10)}
    html, github = clean(
        "".join(f'<img src="{n}.png" alt="i{n}">' for n in range(10)), routes
    )
    assert html.count("<em>") == 10
    assert len(github.sent) == 3
    assert clock.now <= 80
