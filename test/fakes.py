"""Offline GitHub for the wave 2 tests: a routed MockTransport, fixture data, and image bytes."""

import io
import struct
import zlib
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
from PIL import Image

from app.client import GitHubClient
from app.models import DocFile, Package, Release, Repository
from app.settings import Settings

API = "https://api.github.com"
RAW = "https://raw.githubusercontent.com"
FAKE_TOKEN = "ghp_fakeToken123"
Route = (
    Any  # dict or list: JSON; str: HTML text; bytes: raw; int: a bare status; callable
)


class FakeGitHub:
    """A MockTransport handler. Routes are keyed by scheme, host, and the raw path, without the query.

    An unrouted URL answers 404, which GitHub gives for a file or folder that does not exist.
    """

    def __init__(self, routes: dict[str, Route] | None = None) -> None:
        self.routes: dict[str, Route] = dict(routes or {})
        self.sent: list[httpx.Request] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.sent.append(request)
        path = request.url.raw_path.decode("ascii").partition("?")[0]
        route = self.routes.get(f"{request.url.scheme}://{request.url.host}{path}")
        if route is None:
            return httpx.Response(404, json={"message": "Not Found"})
        if callable(route):
            return route(request)
        if isinstance(route, int):
            return httpx.Response(route)
        if isinstance(route, bytes):
            return httpx.Response(200, content=route)
        if isinstance(route, str):
            return httpx.Response(200, text=route)
        return httpx.Response(200, json=route)

    def client(self, token: str | None = None) -> GitHubClient:
        return GitHubClient(
            Settings(github_token=token), transport=httpx.MockTransport(self)
        )

    def api(self) -> list[httpx.Request]:
        return [r for r in self.sent if r.url.host == "api.github.com"]

    def paths(self) -> list[str]:
        return [r.url.raw_path.decode("ascii") for r in self.sent]


def meta(**overrides: Any) -> dict[str, Any]:
    data: dict[str, Any] = {
        "full_name": "octo/demo",
        "private": False,
        "visibility": "public",
        "disabled": False,
        "description": "A demo repository",
        "homepage": "https://demo.example",
        "topics": ["pdf", "cli"],
        "language": "Python",
        "stargazers_count": 1234,
        "forks_count": 56,
        "archived": False,
        "default_branch": "main",
        "owner": {"login": "octo", "type": "Organization"},
        "pushed_at": "2026-11-01T10:00:00Z",
        "license": {"key": "mit", "name": "MIT License", "spdx_id": "MIT"},
    }
    data.update(overrides)
    return data


def entry(name: str, kind: str = "file", size: int = 100) -> dict[str, Any]:
    return {"name": name, "type": kind, "size": size}


def release(
    n: int,
    draft: bool = False,
    prerelease: bool = False,
    body: str | None = "<p>Notes</p>",
    **overrides: Any,
) -> dict[str, Any]:
    data: dict[str, Any] = {
        "tag_name": f"v{n}",
        "name": f"Release {n}",
        "draft": draft,
        "prerelease": prerelease,
        "published_at": None
        if draft
        else (datetime(2026, 1, 1, tzinfo=UTC) + timedelta(days=n)).isoformat(),
        "body_html": body,
        "assets": [{"name": "app.zip", "size": 2516582}],
    }
    data.update(overrides)
    return data


def package(
    name: str, full_name: str = "octo/demo", **overrides: Any
) -> dict[str, Any]:
    data: dict[str, Any] = {
        "name": name,
        "package_type": "container",
        "html_url": f"https://github.com/orgs/octo/packages/container/package/{name}",
        "version_count": 3,
        "visibility": "public",
        "repository": {"full_name": full_name},
    }
    data.update(overrides)
    return data


def packages_route(by_type: dict[str, list[Any]]) -> Callable[[httpx.Request], Any]:
    """Answer each package_type with its list, and every other type with []."""

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200, json=by_type.get(request.url.params["package_type"], [])
        )

    return handler


def png(width: int = 2, height: int = 2) -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (width, height), (200, 30, 30)).save(buffer, "PNG")
    return buffer.getvalue()


def png_header(width: int, height: int, text: bytes = b"", pad: int = 0) -> bytes:
    """A PNG whose header claims width by height, with almost no pixel data, for header-only checks.

    text goes into a tEXt chunk right after the header; pad adds an ancillary chunk of that many bytes.
    """

    def chunk(kind: bytes, data: bytes) -> bytes:
        body = kind + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body))

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 0, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", ihdr)
        + (chunk(b"tEXt", b"Comment\x00" + text) if text else b"")
        + (chunk(b"zzPd", b"\x00" * pad) if pad else b"")
        + chunk(b"IDAT", zlib.compress(b"\x00"))
        + chunk(b"IEND", b"")
    )


README_HTML = (
    '<h1>Demo</h1><p>Read <a href="docs/guide.md">the guide</a>.</p>'
    '<p><a href="img/logo.png"><img src="img/logo.png" alt="logo"></a></p>'
)


def full_routes() -> dict[str, Route]:
    """octo/demo with every file, 8 published releases and 1 draft, and one package."""
    base = f"{API}/repos/octo/demo"
    return {
        base: meta(),
        f"{base}/contents/": [
            entry("README.md"),
            entry("LICENSE"),
            entry(".github", "dir", 0),
            entry("docs", "dir", 0),
            entry("main.py"),
        ],
        f"{base}/contents/.github": [entry("CONTRIBUTING.md"), entry("SECURITY.md")],
        f"{base}/contents/docs": [entry("CODE_OF_CONDUCT.md")],
        f"{base}/contents/README.md": README_HTML,
        f"{base}/contents/.github/CONTRIBUTING.md": "<h2>How to help</h2><p>Open a pull request.</p>",
        f"{base}/contents/.github/SECURITY.md": "<h2>Reporting</h2><p>Report privately.</p>",
        f"{base}/contents/docs/CODE_OF_CONDUCT.md": "<h2>Pledge</h2><p>Be kind.</p>",
        f"{RAW}/octo/demo/main/LICENSE": b"MIT License\n\nCopyright (c) 2026 Octo\n",
        f"{RAW}/octo/demo/main/img/logo.png": png(),
        f"{API}/licenses/mit": {
            "permissions": ["commercial-use", "modifications"],
            "conditions": ["include-copyright"],
            "limitations": ["liability", "warranty"],
        },
        f"{base}/releases": [release(n) for n in (3, 1, 8, 2, 7, 4, 6, 5)]
        + [release(9, draft=True)],
        f"{API}/orgs/octo/packages": packages_route(
            {"container": [package("demo"), package("other", "octo/other")]}
        ),
    }


def empty_routes() -> dict[str, Route]:
    """octo/bare: public, one source file, no README, community file, license, release, or package."""
    base = f"{API}/repos/octo/bare"
    return {
        base: meta(
            full_name="octo/bare",
            description="",
            homepage=None,
            topics=[],
            language=None,
            license=None,
        ),
        f"{base}/contents/": [entry("main.py")],
        f"{base}/releases": [],
        f"{API}/orgs/octo/packages": packages_route({}),
    }


def doc_file(kind: str, path: str, html: str, source: str = "octo/demo") -> DocFile:
    folder = path.rpartition("/")[0]
    tail = f"{folder}/" if folder else ""
    return DocFile(
        kind=kind,
        path=path,
        source_repo=source,
        html=html,
        raw_base=f"{RAW}/{source}/main/{tail}",
        blob_base=f"https://github.com/{source}/blob/main/{tail}",
    )


def repository(**overrides: Any) -> Repository:
    """A full Repository for the document tests, built without any request."""
    data: dict[str, Any] = {
        "full_name": "octo/demo",
        "description": "A demo repository",
        "html_url": "https://github.com/octo/demo",
        "homepage": "https://demo.example",
        "topics": ["pdf", "cli"],
        "language": "Python",
        "stars": 1234,
        "forks": 56,
        "license_name": "MIT License",
        "license_spdx_id": "MIT",
        "archived": False,
        "fork_parent": None,
        "pushed_at": datetime(2026, 11, 1, 10, tzinfo=UTC),
        "default_branch": "main",
        "files": {
            "readme": doc_file("readme", "README.md", "<h1>Demo</h1><p>Hello.</p>"),
            "contributing": doc_file(
                "contributing", ".github/CONTRIBUTING.md", "<p>Open a pull request.</p>"
            ),
            "code_of_conduct": doc_file(
                "code_of_conduct", "docs/CODE_OF_CONDUCT.md", "<p>Be kind.</p>"
            ),
            "security": doc_file(
                "security", ".github/SECURITY.md", "<p>Report it.</p>"
            ),
            "license": doc_file("license", "LICENSE", "<pre>MIT License text</pre>"),
        },
        "inherited": set(),
        "releases": [
            Release(
                tag=f"v{n}",
                name=f"Release {n}",
                published_at=datetime(2026, n, 15, 8, tzinfo=UTC),
                is_prerelease=n == 7,
                notes_html="<p>Notes</p>" if n != 6 else "",
                assets=[("app.zip", 2516582)],
            )
            for n in (8, 7, 6, 5, 4)
        ],
        "release_count": 8,
        "license_terms": {
            "permissions": ["commercial-use", "modifications"],
            "conditions": ["include-copyright"],
            "limitations": ["liability", "warranty"],
        },
        "packages": [
            Package(
                name="demo",
                package_type="container",
                html_url="https://github.com/orgs/octo/packages/container/package/demo",
                version_count=3,
            )
        ],
    }
    data.update(overrides)
    return Repository(**data)
