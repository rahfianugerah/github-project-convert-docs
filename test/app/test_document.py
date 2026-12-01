"""The document's HTML: cover, At a glance, sections, escaping, and the CSP (F-005)."""

import base64
import hashlib
import re
from datetime import date

import pytest
from fakes import FakeGitHub, doc_file, repository

from app.content import Images
from app.document import build_html, page_templates
from app.models import Package, Release

pytestmark = pytest.mark.usefixtures("env", "no_network")

TODAY = date(2026, 11, 28)
EVIL = "<img src=x onerror=alert(1)><style>body{display:none}</style>"
EVIL_ESCAPED = (
    "&lt;img src=x onerror=alert(1)&gt;&lt;style&gt;body{display:none}&lt;/style&gt;"
)


def html_of(repo=None, **overrides):
    repo = repo or repository(**overrides)
    return build_html(repo, Images(FakeGitHub().client()), TODAY)


def text(html):
    return re.sub(r"<[^>]+>", " ", html)


def sections(html):
    return re.findall(r'<section class="doc-section"><h1>([^<]+)</h1>', html)


# NFR-SEC-07: our own template escapes every API value


def test_nfr_sec_07_api_strings_appear_as_literal_text():
    release = Release(
        tag=EVIL,
        name=EVIL,
        published_at=repository().pushed_at,
        is_prerelease=False,
        notes_html="",
        assets=[(EVIL, 10)],
    )
    package = Package(
        name=EVIL, package_type=EVIL, html_url="javascript:alert(1)", version_count=1
    )
    html = html_of(
        description=EVIL,
        topics=[EVIL],
        license_name=EVIL,
        license_spdx_id=EVIL,
        homepage="javascript:alert(1)",
        releases=[release],
        release_count=1,
        packages=[package],
        language=EVIL,
    )
    assert EVIL not in html
    assert "onerror=alert(1)>" not in html
    assert html.count(EVIL_ESCAPED) >= 9
    assert 'href="javascript:' not in html
    assert "javascript:alert(1)" in html  # shown as text, not as a link


def test_nfr_sec_07_header_and_footer_templates_escape_the_name():
    header, footer = page_templates('a"/<b>', TODAY)
    assert "<b>" not in header + footer and "&lt;b&gt;" in header and "&quot;" in footer


def test_nfr_sec_08_csp_is_the_first_head_element_keyed_to_the_one_style():
    html = html_of()
    head = re.search(r"<head>(.*)</head>", html, re.DOTALL)[1]
    assert head.startswith('<meta http-equiv="Content-Security-Policy" content="')
    csp = re.search(r'content="([^"]+)"', head)[1]
    styles = re.findall(r"<style>(.*?)</style>", html, re.DOTALL)
    assert len(styles) == 1
    digest = base64.b64encode(hashlib.sha256(styles[0].encode()).digest()).decode()
    assert csp == (
        f"default-src 'none'; img-src data:; style-src 'sha256-{digest}'; "
        "base-uri 'none'; form-action 'none'"
    )
    assert "unsafe-inline" not in html
    assert not re.search(r"\sstyle=", html)
    assert "<title>octo/demo</title>" in head


# FR-ID-01 to FR-ID-04: the cover


def cover(html):
    return re.search(r'<section class="doc-cover">(.*?)</section>', html)[1]


def test_fr_id_01_and_02_cover_shows_name_description_topics_facts_link_and_date():
    page = cover(html_of())
    assert "<h1>octo/demo</h1>" in page
    assert "A demo repository" in page
    assert (
        '<span class="doc-topic">pdf</span><span class="doc-topic">cli</span>' in page
    )
    assert (
        "Python | MIT License | Latest release v8, 2026-08-15 | Updated 2026-11-01 "
        "| 1,234 stars | 56 forks"
    ) in page
    assert (
        '<a href="https://github.com/octo/demo">https://github.com/octo/demo</a>'
        in page
    )
    assert "Generated 2026-11-28" in page


def test_fr_id_01_empty_description_and_fr_id_02_missing_facts_are_left_out():
    page = cover(
        html_of(
            description=None, topics=[], language=None, license_name=None, releases=[]
        )
    )
    assert "No description provided." in page
    assert "doc-topic" not in page
    assert '<p class="doc-meta">Updated 2026-11-01 | 1,234 stars | 56 forks</p>' in page


def test_fr_id_02_one_star_and_one_fork_are_singular():
    assert "1 star | 1 fork" in cover(html_of(stars=1, forks=1))


def test_fr_id_03_archived_and_fork_labels():
    page = cover(html_of(archived=True, fork_parent="up/stream"))
    assert "<p><strong>Archived | Fork of up/stream</strong></p>" in page
    assert "Archived" not in cover(html_of())


@pytest.mark.parametrize(
    ("homepage", "linked"),
    [
        ("https://demo.example", True),
        ("http://demo.example", True),
        ("javascript:alert(1)", False),
        ("ftp://x", False),
        ("demo.example", False),
    ],
)
def test_fr_id_04_homepage_is_a_link_only_for_http_or_https(homepage, linked):
    page = cover(html_of(homepage=homepage))
    assert homepage in page
    assert (f'<a href="{homepage}">' in page) is linked


# FR-GLANCE-01, FR-GLANCE-02


def glance(html):
    body = re.search(r'<section class="doc-glance">(.*?)</section>', html)[1]
    return dict(re.findall(r"<tr><th>([^<]+)</th><td>([^<]*)</td></tr>", body)), body


def test_fr_glance_01_full_repository_is_included_everywhere():
    rows, body = glance(html_of())
    assert rows == {
        "README": "Included",
        "Releases": "Included",
        "Packages": "Included",
        "Contributing": "Included",
        "Code of Conduct": "Included",
        "Security policy": "Included",
        "License": "Included",
        "Permissions": "Commercial use, Modifications",
        "Conditions": "Include copyright",
        "Limitations": "Liability, Warranty",
    }
    assert "<h2>License summary, from GitHub</h2>" in body


def test_fr_glance_01_empty_repository_and_no_token():
    rows, body = glance(
        html_of(
            files={},
            releases=[],
            release_count=0,
            packages=None,
            license_terms=None,
            license_name=None,
            license_spdx_id=None,
        )
    )
    assert rows == {
        "README": "Not provided",
        "Releases": "None published",
        "Packages": "Not checked",
        "Contributing": "Not provided",
        "Code of Conduct": "Not provided",
        "Security policy": "Not provided",
        "License": "Not provided",
    }
    assert "License summary" not in body


def test_fr_pkg_02_checked_and_none_is_none_published():
    rows, _ = glance(html_of(packages=[]))
    assert rows["Packages"] == "None published"


def test_fr_comm_02_inherited_file_is_labelled_in_glance_and_its_section():
    inherited = doc_file(
        "contributing", "CONTRIBUTING.md", "<p>org</p>", source="octo/.github"
    )
    files = {**repository().files, "contributing": inherited}
    html = html_of(files=files, inherited={"contributing"})
    rows, _ = glance(html)
    assert rows["Contributing"] == "Inherited from octo/.github"
    section = re.search(r"<h1>Contributing</h1>(.*?)</section>", html)[1]
    assert section.startswith('<p class="doc-meta">Inherited from octo/.github</p>')


# FR-COMM-01, FR-README-03, FR-LIC-01 to FR-LIC-04


def test_fr_comm_01_sections_come_in_order_each_on_a_new_page():
    html = html_of()
    assert sections(html) == [
        "About",
        "Releases",
        "Packages",
        "Contributing",
        "Code of Conduct",
        "Security Policy",
        "License",
    ]
    assert ".doc-glance, .doc-section { break-before: page; }" in html


def test_fr_comm_01_absent_sections_are_left_out_with_no_blank_page():
    html = html_of(files={}, releases=[], release_count=0, packages=[])
    assert sections(html) == []
    assert html.count("<section") == 2


def test_fr_lic_01_and_04_license_name_spdx_link_and_full_text_last():
    html = html_of()
    license_ = html.rsplit('<section class="doc-section"><h1>License</h1>', 1)[1]
    assert license_.startswith(
        "<p><strong>MIT License (MIT)</strong></p>"
        '<p><a href="https://github.com/octo/demo/blob/main/LICENSE">'
        "https://github.com/octo/demo/blob/main/LICENSE</a></p>"
    )
    assert "<pre>MIT License text</pre>" in license_
    assert license_.endswith("</section></body></html>")


def test_fr_lic_02_unidentified_license():
    html = html_of(license_name=None, license_spdx_id=None, license_terms=None)
    assert "<p><strong>License not identified by GitHub</strong></p>" in html
    assert "https://github.com/octo/demo/blob/main/LICENSE</a>" in html


def test_fr_readme_01_content_headings_nest_under_the_section_heading():
    html = html_of()
    about = re.search(r"<h1>About</h1>(.*?)</section>", html)[1]
    assert about.startswith("<h2>Demo</h2>")


def section_body(kind, path, file_html, title):
    files = {**repository().files, kind: doc_file(kind, path, file_html)}
    return re.search(rf"<h1>{title}</h1>(.*?)</section>", html_of(files=files))[1]


# The shape GitHub renders a Markdown heading in, after clean_html.
GITHUB_TITLE = (
    '<div class=""><div class="" dir="auto"><h1 dir="auto">Code of Conduct</h1>'
    '<a href="#code-of-conduct"></a></div><h2>Our Commitment</h2><p>Be kind.</p>'
)


def test_a_leading_heading_that_repeats_the_section_title_is_not_printed_twice():
    body = section_body(
        "code_of_conduct", "CODE_OF_CONDUCT.md", GITHUB_TITLE, "Code of Conduct"
    )
    assert "Code of Conduct" not in text(body)
    assert "<h3>Our Commitment</h3>" in body
    assert "Be kind." in body


def test_the_repeated_title_matches_across_case_and_punctuation():
    body = section_body(
        "security",
        "SECURITY.md",
        "<h1>SECURITY POLICY:</h1><p>x</p>",
        "Security Policy",
    )
    assert re.sub(r"\s+", "", text(body)) == "x"


@pytest.mark.parametrize(
    "file_html",
    [
        "<h1>Contributing to demo</h1><p>x</p>",
        "<h1>Contributing 贡献指南</h1><p>x</p>",
        "<p>Read this first.</p><h1>Contributing</h1>",
    ],
)
def test_a_heading_that_says_more_or_follows_text_is_kept(file_html):
    body = section_body("contributing", "CONTRIBUTING.md", file_html, "Contributing")
    assert re.search(r"<h2>Contributing( to demo| 贡献指南)?</h2>", body)


# FR-REL-01 to FR-REL-05


def test_fr_rel_section_lists_names_tags_dates_labels_notes_assets_and_more():
    html = html_of()
    releases = re.search(r"<h1>Releases</h1>(.*?)</section>", html)[1]
    assert re.findall(r"<h2>([^<]+)</h2>", releases) == [
        f"Release {n}" for n in (8, 7, 6, 5, 4)
    ]
    assert '<p class="doc-meta">v7 | 2026-07-15 | Pre-release</p>' in releases
    assert '<p class="doc-meta">v8 | 2026-08-15</p>' in releases
    assert releases.count("<p>No release notes.</p>") == 1
    assert releases.count("<li>app.zip 2.4 MB</li>") == 5
    url = "https://github.com/octo/demo/releases"
    assert releases.endswith(f'<p>3 more releases: <a href="{url}">{url}</a></p>')


def test_fr_rel_03_no_more_line_when_the_count_was_out_of_reach():
    html = html_of(release_count=5)
    assert "more release" not in html


def test_fr_rel_02_release_note_headings_go_down_two_levels():
    first = repository().releases[0]
    notes = Release(**{**first.__dict__, "notes_html": "<h1>Changes</h1><p>x</p>"})
    html = html_of(releases=[notes], release_count=1)
    assert "<h3>Changes</h3>" in html


# FR-PKG-01


def test_fr_pkg_01_package_row_has_name_type_versions_and_link():
    html = html_of()
    url = "https://github.com/orgs/octo/packages/container/package/demo"
    assert (
        f'<tr><td>demo</td><td>container</td><td>3 versions</td><td><a href="{url}">{url}</a></td></tr>'
    ) in html


# FR-OUT-06, NFR-READ-01


def test_fr_out_06_header_and_footer_templates():
    header, footer = page_templates("octo/demo", TODAY)
    assert ">octo/demo</div>" in header
    assert (
        'Page <span class="pageNumber"></span> of <span class="totalPages"></span>'
        in footer
    )
    assert "Source: github.com/octo/demo, 2026-11-28" in footer


def test_nfr_read_01_body_text_is_11_pt():
    assert "font-size: 11pt" in html_of()


@pytest.mark.parametrize(
    ("size", "shown"),
    [
        (999, "999 B"),
        (1536, "1.5 KB"),
        (2516582, "2.4 MB"),
        (3 * 1024**3, "3.0 GB"),
        (1048575, "1.0 MB"),  # code review item 8: not 1024.0 KB
    ],
)
def test_fr_rel_05_asset_size_is_readable(size, shown):
    first = repository().releases[0]
    release = Release(**{**first.__dict__, "assets": [("a.bin", size)]})
    assert f"<li>a.bin {shown}</li>" in html_of(releases=[release], release_count=1)
