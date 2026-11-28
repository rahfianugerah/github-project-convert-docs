"""Releases and packages, plus the GitHub data checks that github.py imports from here."""

from datetime import UTC, datetime
from html import escape
from operator import attrgetter
from typing import Any
from urllib.parse import quote

from app.client import GitHubClient, Refused, TooLarge, Unreachable
from app.models import Package, Release
from app.settings import MAX_FILE_BYTES, RELEASES_SHOWN

INVALID = "invalid response"  # the fixed FR-FAIL-03 reason for data that fails a check

# GitHub renders each release's notes into body_html within the same request.
_HTML_JSON = "application/vnd.github.html+json"
_GITHUB = "https://github.com"
_PAGE = 100  # GitHub's largest page
# The design's verified page: room for drafts, which a token with push access also lists.
_SMALL_PAGE = 2 * RELEASES_SHOWN
# GitHub Packages has no per-repository endpoint, so each type is listed per owner.
_PACKAGE_TYPES = ("npm", "maven", "rubygems", "docker", "nuget", "container")
_TOO_LARGE = "This file is too large to include. Read it on GitHub:"  # FR-MD-07


def fetch_releases(
    client: GitHubClient, owner: str, repo: str
) -> tuple[list[Release], int]:
    """Return the RELEASES_SHOWN newest published releases and the count of all published."""
    path = url("", "repos", owner, repo, "releases")
    try:
        page = _items(client.get_json(path, {"per_page": str(_PAGE)}, _HTML_JSON))
        complete = len(page) < _PAGE
    except TooLarge:
        # A hundred releases' notes can pass the 5 MB API limit; a small page still shows five.
        page = _items(client.get_json(path, {"per_page": str(_SMALL_PAGE)}, _HTML_JSON))
        complete = len(page) < _SMALL_PAGE
    # NFR-SEC-11: a draft is dropped on its flag alone, before any other field is read.
    published = [item for item in page if not field(item, "draft", bool)]
    shown = sorted(
        (_release(item, owner, repo) for item in published),
        key=attrgetter("published_at"),
        reverse=True,
    )[:RELEASES_SHOWN]
    # One page counts at most 99; past it the count is len(shown), which leaves
    # FR-REL-03's line out. Paging further costs requests from the shared budget of 30.
    return shown, len(published) if complete else len(shown)


def fetch_packages(
    client: GitHubClient, owner: str, repo: str, owner_is_org: bool
) -> list[Package] | None:
    """Return this repository's public packages, or None when they were not checked, per FR-PKG-03."""
    # GitHub lists packages only for a classic token, so no request is spent without one.
    if not client.has_token:
        return None
    path = url("", "orgs" if owner_is_org else "users", owner, "packages")
    full_name = f"{owner}/{repo}".lower()
    packages: list[Package] = []
    for package_type in _PACKAGE_TYPES:
        params = {
            "package_type": package_type,
            "visibility": "public",
            "per_page": str(_PAGE),
        }
        try:
            page = _items(client.get_json(path, params))
        except Refused:
            # A 403: this token cannot list packages, so they are Not checked, per D4.
            return None
        # One page per type; a full one may hide this repository's packages, so it is
        # Not checked rather than `None published` (FR-PKG-04). Page further if big owners matter.
        if len(page) == _PAGE:
            return None
        packages += [_package(item) for item in page if _is_listed(item, full_name)]
    return packages


def field(data: dict[str, Any], key: str, *types: type) -> Any:
    """Return data[key] when its type is one of types, else stop the run, per NFR-SEC-10."""
    value = data.get(key)
    # Exact types, so a JSON true never passes as a count.
    if type(value) not in types:
        raise Unreachable(INVALID)
    return value


def utc(value: Any) -> datetime:
    """Parse a time GitHub returned into an aware datetime in UTC, else stop the run."""
    try:
        parsed = datetime.fromisoformat(value)
        if parsed.tzinfo is not None:
            return parsed.astimezone(UTC)
    except (TypeError, ValueError, OverflowError):
        pass
    raise Unreachable(INVALID)


def url(base: str, *segments: str) -> str:
    """Join percent-encoded path segments onto a literal base, per NFR-SEC-10."""
    # quote() leaves . and .. as they are, so neither may become a path segment.
    if any(segment in ("", ".", "..") for segment in segments):
        raise Unreachable(INVALID)
    return base + "".join("/" + quote(segment, safe="") for segment in segments)


def too_large(link: str) -> str:
    """Return FR-MD-07's line for a file or release note over its limit, linking to GitHub."""
    link = escape(link)
    return f'<p>{_TOO_LARGE} <a href="{link}">{link}</a></p>'


def _release(item: dict[str, Any], owner: str, repo: str) -> Release:
    """Build one published release, its notes replaced by FR-MD-07's line over MAX_FILE_BYTES."""
    tag = field(item, "tag_name", str)
    # Built for every release, so a tag of "", . or .. stops the run even when its notes fit.
    link = url(_GITHUB, owner, repo, "releases", "tag", tag)
    notes = field(item, "body_html", str, type(None)) or ""
    # surrogatepass: a lone surrogate from a JSON escape is counted, never raised.
    if len(notes.encode(errors="surrogatepass")) > MAX_FILE_BYTES:
        notes = too_large(link)
    return Release(
        tag=tag,
        name=field(item, "name", str, type(None)) or tag,
        published_at=utc(field(item, "published_at", str)),
        is_prerelease=field(item, "prerelease", bool),
        notes_html=notes,
        assets=[
            (field(asset, "name", str), field(asset, "size", int))
            for asset in _items(item.get("assets"))
        ],
    )


def _is_listed(item: dict[str, Any], full_name: str) -> bool:
    """True only for a public package of this repository, per NFR-SEC-11."""
    if field(item, "visibility", str) != "public":
        return False
    repository = field(item, "repository", dict, type(None))
    if repository is None:
        return False
    name = field(repository, "full_name", str)
    # isascii first: lower() maps a few letters, such as the Kelvin sign, onto ASCII ones.
    return name.isascii() and name.lower() == full_name


def _package(item: dict[str, Any]) -> Package:
    """Build one listed package from GitHub's package object."""
    return Package(
        name=field(item, "name", str),
        package_type=field(item, "package_type", str),
        html_url=field(item, "html_url", str),
        version_count=field(item, "version_count", int),
    )


def _items(value: Any) -> list[dict[str, Any]]:
    """Return a JSON array of objects, or stop the run on anything else, per NFR-SEC-10."""
    if not isinstance(value, list) or not all(isinstance(item, dict) for item in value):
        raise Unreachable(INVALID)
    return value
