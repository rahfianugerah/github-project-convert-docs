"""Document: the cover, At a glance, every section in order, and the print CSS, as one HTML page."""

import base64
import hashlib
import re
from collections.abc import Iterable
from datetime import date
from html import escape, unescape
from urllib.parse import quote, urlsplit

from app.content import Images, clean_html
from app.models import DocFile, Repository
from app.releases import url
from app.source import parse_full_name

# A constant: no GitHub value ever reaches the CSS, per NFR-SEC-07. Our classes start
# with doc-, which the sanitizer never lets content carry, per NFR-SEC-06.
_CSS = """
html { font-family: "Segoe UI", "Noto Sans", "Liberation Sans", Arial, sans-serif;
  font-size: 11pt; line-height: 1.5; color: #1f2328; }
body { margin: 0; overflow-wrap: anywhere; }
h1, h2, h3, h4, h5, h6 { line-height: 1.25; margin: 0.8em 0 0.5em; padding-top: 0.4em;
  break-after: avoid; }
h1 { font-size: 20pt; } h2 { font-size: 16pt; } h3 { font-size: 13.5pt; }
h4, h5, h6 { font-size: 11.5pt; }
a { color: #0969da; text-decoration: none; }
p, ul, ol, dl, table, pre, blockquote, details { margin: 0 0 0.8em; }
img { max-width: 100%; max-height: 235mm; object-fit: contain; }
pre { white-space: pre-wrap; overflow-wrap: anywhere; background: #f6f8fa;
  border: 1px solid #d0d7de; border-radius: 4pt; padding: 6pt 8pt; font-size: 10pt; }
code, kbd, pre, samp, tt { font-family: Consolas, "DejaVu Sans Mono", "Liberation Mono",
  monospace; }
table { border-collapse: collapse; width: 100%; table-layout: fixed; }
th, td { border: 1px solid #d0d7de; padding: 3pt 6pt; vertical-align: top; text-align: left; }
blockquote { padding: 0 0 0 10pt; color: #59636e; border-left: 3pt solid #d0d7de; }
.markdown-alert { padding: 2pt 0 2pt 10pt; border-left: 3pt solid #d0d7de; margin: 0 0 0.8em; }
.markdown-alert-note { border-left-color: #0969da; }
.markdown-alert-tip { border-left-color: #1a7f37; }
.markdown-alert-important { border-left-color: #8250df; }
.markdown-alert-warning { border-left-color: #9a6700; }
.markdown-alert-caution { border-left-color: #cf222e; }
.markdown-alert-title { font-weight: 600; }
summary { display: block; font-weight: 600; }
.doc-glance, .doc-section { break-before: page; }
.doc-cover { padding-top: 40mm; }
.doc-cover h1 { font-size: 28pt; margin: 0 0 0.4em; padding-top: 0; }
.doc-description { font-size: 14pt; }
.doc-topic { display: inline-block; margin: 0 4pt 4pt 0; padding: 1pt 8pt;
  border-radius: 10pt; background: #ddf4ff; color: #0969da; }
.doc-meta { color: #59636e; }
.doc-glance th { width: 35%; }
"""
# Part of each heading's top space is padding: a page break drops a margin but keeps
# padding, and Chromium's tagged outline names a heading twice when its text touches the
# top of a page.
_STYLE_HASH = base64.b64encode(hashlib.sha256(_CSS.encode()).digest()).decode()
# NFR-SEC-08: the first element of <head>, keyed to the one style element.
_CSP = (
    f"default-src 'none'; img-src data:; style-src 'sha256-{_STYLE_HASH}'; "
    "base-uri 'none'; form-action 'none'"
)
# The header and footer are separate Chromium templates, styled inline as it requires.
_MARGIN = (
    "font-family: Segoe UI, Noto Sans, Arial, sans-serif; font-size: 8pt; color: #59636e; "
    "width: 100%; box-sizing: border-box; padding: 0 18mm;"
)
_RULES = (
    ("Permissions", "permissions"),
    ("Conditions", "conditions"),
    ("Limitations", "limitations"),
)
_HEADING = re.compile(r"<(/?)h([1-6])\b")
# A first heading with only tags before it: GitHub wraps each heading in divs.
_LEADING_HEADING = re.compile(
    r"(?:\s|<(?!h[1-6]\b)[^>]*>)*(<h([1-6])\b[^>]*>(.*?)</h\2>)", re.DOTALL
)


def build_html(repository: Repository, images: Images, today: date) -> str:
    """Return the whole document as one HTML page, every API value escaped, per NFR-SEC-07."""
    owner, repo = parse_full_name(repository.full_name)
    files = repository.files
    sections = [
        _cover(repository, today),
        _glance(repository),
        _file_section("About", files.get("readme"), repository, images),
        _releases(repository, owner, repo, images),
        _packages(repository),
        _file_section("Contributing", files.get("contributing"), repository, images),
        _file_section(
            "Code of Conduct", files.get("code_of_conduct"), repository, images
        ),
        _file_section("Security Policy", files.get("security"), repository, images),
        _license(repository, images),
    ]
    return (
        '<!DOCTYPE html><html lang="en"><head>'
        f'<meta http-equiv="Content-Security-Policy" content="{_CSP}">'
        f"<title>{escape(repository.full_name)}</title><style>{_CSS}</style></head>"
        f"<body>{''.join(sections)}</body></html>"
    )


def page_templates(full_name: str, today: date) -> tuple[str, str]:
    """Return the header and footer Chromium prints on every page, per FR-OUT-06."""
    name = escape(full_name)
    header = f'<div style="{_MARGIN}">{name}</div>'
    footer = (
        f'<div style="{_MARGIN} display: flex; justify-content: space-between;">'
        '<span>Page <span class="pageNumber"></span> of <span class="totalPages"></span></span>'
        f"<span>Source: github.com/{name}, {today.isoformat()}</span></div>"
    )
    return header, footer


def _cover(repository: Repository, today: date) -> str:
    """The first page, per FR-ID-01 to FR-ID-04."""
    latest = repository.releases[0] if repository.releases else None
    facts = [
        repository.language,
        repository.license_name,
        f"Latest release {latest.tag}, {latest.published_at:%Y-%m-%d}"
        if latest
        else None,
        f"Updated {repository.pushed_at:%Y-%m-%d}",
        _plural(repository.stars, "star"),
        _plural(repository.forks, "fork"),
    ]
    labels = ["Archived"] if repository.archived else []
    if repository.fork_parent:
        labels.append(f"Fork of {repository.fork_parent}")
    topics = "".join(
        f'<span class="doc-topic">{escape(topic)}</span>' for topic in repository.topics
    )
    description = escape(repository.description or "No description provided.")
    parts = [
        f"<h1>{escape(repository.full_name)}</h1>",
        f'<p class="doc-description">{description}</p>',
        f"<p>{topics}</p>" if topics else "",
        f'<p class="doc-meta">{_joined(facts)}</p>',
        f"<p><strong>{_joined(labels)}</strong></p>" if labels else "",
        f"<p>{_link(repository.html_url)}</p>",
        f"<p>{_link(repository.homepage)}</p>" if repository.homepage else "",
        f'<p class="doc-meta">Generated {today.isoformat()}</p>',
    ]
    return f'<section class="doc-cover">{"".join(parts)}</section>'


def _glance(repository: Repository) -> str:
    """The second page, per FR-GLANCE-01 and FR-GLANCE-02."""
    packages = repository.packages
    rows = [
        ("README", _file_status(repository, "readme")),
        ("Releases", "Included" if repository.releases else "None published"),
        (
            "Packages",
            "Not checked"
            if packages is None
            else ("Included" if packages else "None published"),
        ),
        ("Contributing", _file_status(repository, "contributing")),
        ("Code of Conduct", _file_status(repository, "code_of_conduct")),
        ("Security policy", _file_status(repository, "security")),
        ("License", "Included" if "license" in repository.files else "Not provided"),
    ]
    body = "<h1>At a glance</h1>" + _table(rows)
    terms = repository.license_terms
    if terms and any(terms.get(key) for _, key in _RULES):
        summary = [
            (label, ", ".join(map(_rule, terms.get(key, []))) or "None")
            for label, key in _RULES
        ]
        body += "<h2>License summary, from GitHub</h2>" + _table(summary)
    return f'<section class="doc-glance">{body}</section>'


def _file_status(repository: Repository, kind: str) -> str:
    file = repository.files.get(kind)
    if file is None:
        return "Not provided"
    if kind in repository.inherited:
        return f"Inherited from {file.source_repo}"
    return "Included"


def _file_section(
    title: str,
    file: DocFile | None,
    repository: Repository,
    images: Images,
    intro: str = "",
) -> str:
    """One section from a README, community, or license file, left out when absent."""
    if file is None:
        return ""
    if file.kind in repository.inherited:
        intro += f'<p class="doc-meta">Inherited from {escape(file.source_repo)}</p>'
    html = clean_html(
        file.html, file.raw_base, file.blob_base, images, file.path.count("/")
    )
    return _section(title, intro + _demote(_drop_repeated_title(html, title), 1))


def _releases(repository: Repository, owner: str, repo: str, images: Images) -> str:
    """The Releases section, per FR-REL-01 to FR-REL-05, left out when there are none."""
    if not repository.releases:
        return ""
    branch = repository.default_branch
    # Release notes resolve against the repository root, per the Wave 2 Contracts.
    raw_root = url("https://raw.githubusercontent.com", owner, repo, branch) + "/"
    blob_root = url("https://github.com", owner, repo, "blob", branch) + "/"
    parts = []
    for release in repository.releases:
        meta = [escape(release.tag), f"{release.published_at:%Y-%m-%d}"]
        if release.is_prerelease:
            meta.append("Pre-release")
        notes = _demote(clean_html(release.notes_html, raw_root, blob_root, images), 2)
        assets = "".join(
            f"<li>{escape(name)} {_size(size)}</li>" for name, size in release.assets
        )
        parts.append(
            f'<div class="doc-release"><h2>{escape(release.name)}</h2>'
            f'<p class="doc-meta">{" | ".join(meta)}</p>'
            f"{notes if notes.strip() else '<p>No release notes.</p>'}"
            f"{f'<p><strong>Assets</strong></p><ul>{assets}</ul>' if assets else ''}</div>"
        )
    # release_count equals len(releases) when the full count was out of reach.
    more = repository.release_count - len(repository.releases)
    if more > 0:
        link = url("https://github.com", owner, repo, "releases")
        parts.append(f"<p>{_plural(more, 'more release')}: {_link(link)}</p>")
    return _section("Releases", "".join(parts))


def _packages(repository: Repository) -> str:
    """The Packages section, per FR-PKG-01, left out when none were found or checked."""
    if not repository.packages:
        return ""
    rows = "".join(
        f"<tr><td>{escape(package.name)}</td><td>{escape(package.package_type)}</td>"
        f"<td>{_plural(package.version_count, 'version')}</td>"
        f"<td>{_link(package.html_url)}</td></tr>"
        for package in repository.packages
    )
    head = "<tr><th>Name</th><th>Type</th><th>Versions</th><th>Link</th></tr>"
    return _section(
        "Packages", f"<table><thead>{head}</thead><tbody>{rows}</tbody></table>"
    )


def _license(repository: Repository, images: Images) -> str:
    """The License section, the last, per FR-LIC-01, FR-LIC-02, and FR-LIC-04."""
    file = repository.files.get("license")
    if file is None:
        return ""
    if repository.license_name and repository.license_spdx_id:
        name = (
            f"{escape(repository.license_name)} ({escape(repository.license_spdx_id)})"
        )
    else:
        name = "License not identified by GitHub"
    url = file.blob_base + quote(file.path.rsplit("/", 1)[-1], safe="")
    intro = f"<p><strong>{name}</strong></p><p>{_link(url)}</p>"
    return _file_section("License", file, repository, images, intro)


def _section(title: str, body: str) -> str:
    return f'<section class="doc-section"><h1>{title}</h1>{body}</section>'


def _table(rows: list[tuple[str, str]]) -> str:
    cells = "".join(
        f"<tr><th>{label}</th><td>{escape(value)}</td></tr>" for label, value in rows
    )
    return f"<table>{cells}</table>"


def _link(url: str | None) -> str:
    """Show a URL as visible text, a link only when its scheme is http or https."""
    text = escape(url or "")
    try:
        scheme = urlsplit(url or "").scheme
    except ValueError:
        scheme = ""
    return f'<a href="{text}">{text}</a>' if scheme in ("http", "https") else text


def _demote(html: str, levels: int) -> str:
    """Move content headings below the section heading, so the outline nests, per FR-OUT-07."""
    return _HEADING.sub(lambda m: f"<{m[1]}h{min(int(m[2]) + levels, 6)}", html)


def _drop_repeated_title(html: str, title: str) -> str:
    """Drop a file's first heading when it only repeats the section title, so it prints once."""
    match = _LEADING_HEADING.match(html)
    if match and _words(match[3]) == _words(title):
        return html[: match.start(1)] + html[match.end(1) :]
    return html


def _words(html: str) -> list[str]:
    return re.findall(r"[^\W_]+", unescape(re.sub(r"<[^>]+>", "", html)).casefold())


def _rule(key: str) -> str:
    """Show GitHub's license rule key as words, such as commercial-use as Commercial use."""
    return key.replace("--", " ").replace("-", " ").capitalize()


def _joined(values: Iterable[str | None]) -> str:
    return " | ".join(escape(value) for value in values if value)


def _plural(count: int, word: str) -> str:
    return f"{count:,} {word}{'' if count == 1 else 's'}"


def _size(size: int) -> str:
    """Return a size such as 2.4 MB, per FR-REL-05."""
    if size < 1024:
        return f"{size} B"
    value = size / 1024
    for unit in ("KB", "MB", "GB"):
        # 1023.95 and up would print as 1024.0, so it moves to the next unit.
        if value < 1023.95:
            return f"{value:.1f} {unit}"
        value /= 1024
    return f"{value:.1f} TB"
