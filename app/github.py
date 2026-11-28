"""GitHub data: the repository, its README, community files, and license."""

import re
from html import escape
from types import NoneType
from typing import Any, NamedTuple

from app.client import GitHubClient, GitHubError, NotFound, Unreachable
from app.models import DocFile, Repository
from app.releases import (
    INVALID,
    fetch_packages,
    fetch_releases,
    field,
    too_large,
    url,
    utc,
)
from app.settings import MAX_FILE_BYTES
from app.source import InvalidSource, parse_full_name

_GITHUB = "https://github.com"
_RAW = "https://raw.githubusercontent.com"
_HTML = "application/vnd.github.html"
# GitHub's search order for a README and the community files, per FR-COMM-02.
_FOLDERS: tuple[tuple[str, ...], ...] = ((".github",), (), ("docs",))
_COMMUNITY = ("contributing", "code_of_conduct", "security")
_KINDS = ("readme", *_COMMUNITY, "license")
_RULES = ("permissions", "conditions", "limitations")
# Each allowed base name and its kind; the earlier name wins when a folder holds two.
_BASES = {
    "readme": "readme",
    "contributing": "contributing",
    "code_of_conduct": "code_of_conduct",
    "code-of-conduct": "code_of_conduct",
    "security": "security",
    "license": "license",
    "licence": "license",
    "copying": "license",
}
_RANK = {base: rank for rank, base in enumerate(_BASES)}
# NFR-SEC-10: the whole name, ASCII only, so no lookalike letter case-folds in.
_FILE_NAME = re.compile(
    "(" + "|".join(map(re.escape, _BASES)) + r")(?:\.([A-Za-z]{1,8}))?",
    re.IGNORECASE | re.ASCII,
)
# The formats GitHub renders, per FR-README-02; any other file is shown as plain text.
_MARKUP = frozenset({"md", "markdown", "rst", "adoc", "asciidoc", "org"})


class EmptyRepository(GitHubError):
    """A public repository with no commits, per FR-FAIL-10."""


class _File(NamedTuple):
    kind: str
    parts: tuple[str, ...]  # folder segments, then the file name
    size: int
    markup: bool
    rank: int


def fetch_repository(client: GitHubClient, owner: str, repo: str) -> Repository:
    """Read everything the document shows about one public repository."""
    meta = _public_repo(client, owner, repo)
    if meta is None:
        # Private, internal, or disabled reads as missing, per FR-FAIL-01.
        raise NotFound("not found")
    # The current name after a rename or a transfer, per FR-URL-04 and NFR-SEC-10.
    owner, repo = _name(meta.get("full_name"))
    root = _list(client, owner, repo, ())
    if root is None:
        # GitHub answers 404 for the contents of a repository with no commits.
        raise EmptyRepository("repository is empty")
    branch = field(meta, "default_branch", str)
    found = _discover(client, owner, repo, root, _KINDS)
    files = _read_all(client, owner, repo, branch, found)
    missing = tuple(kind for kind in _COMMUNITY if kind not in files)
    inherited = _inherit(client, owner, repo, missing)
    license_name, license_spdx_id, license_terms = _license(client, meta)
    releases, release_count = fetch_releases(client, owner, repo)
    owner_is_org = field(field(meta, "owner", dict), "type", str) == "Organization"
    parent = field(meta, "parent", dict, NoneType)
    return Repository(
        full_name=f"{owner}/{repo}",
        description=field(meta, "description", str, NoneType) or None,
        html_url=url(_GITHUB, owner, repo),
        homepage=field(meta, "homepage", str, NoneType) or None,
        topics=_strings(meta.get("topics")),
        language=field(meta, "language", str, NoneType),
        stars=field(meta, "stargazers_count", int),
        forks=field(meta, "forks_count", int),
        license_name=license_name,
        license_spdx_id=license_spdx_id,
        archived=field(meta, "archived", bool),
        fork_parent="/".join(_name(parent.get("full_name"))) if parent else None,
        pushed_at=utc(meta.get("pushed_at")),
        default_branch=branch,
        files=files | inherited,
        inherited=set(inherited),
        releases=releases,
        release_count=release_count,
        license_terms=license_terms,
        packages=fetch_packages(client, owner, repo, owner_is_org),
    )


def _public_repo(client: GitHubClient, owner: str, repo: str) -> dict[str, Any] | None:
    """Return a repository's metadata, or None when it is missing or not public."""
    try:
        meta = client.get_json(url("", "repos", owner, repo))
    except NotFound:
        return None
    if type(meta) is not dict:
        raise Unreachable(INVALID)
    # NFR-SEC-11, on the final response after any redirect the client followed.
    public = meta.get("private") is False and meta.get("visibility") == "public"
    return meta if public and meta.get("disabled") is not True else None


def _inherit(
    client: GitHubClient, owner: str, repo: str, missing: tuple[str, ...]
) -> dict[str, DocFile]:
    """Take each missing community file from the owner's public .github repository."""
    if not missing or repo.lower() == ".github":
        return {}
    meta = _public_repo(client, owner, ".github")
    if meta is None:
        return {}
    source_owner, source_repo = _name(meta.get("full_name"))
    # A .github renamed or moved away is no longer the one GitHub inherits from.
    if (source_owner.lower(), source_repo.lower()) != (owner.lower(), ".github"):
        return {}
    root = _list(client, source_owner, source_repo, ())
    if root is None:
        return {}
    branch = field(meta, "default_branch", str)
    found = _discover(client, source_owner, source_repo, root, missing)
    return _read_all(client, source_owner, source_repo, branch, found)


def _list(
    client: GitHubClient, owner: str, repo: str, folder: tuple[str, ...]
) -> list[dict[str, Any]] | None:
    """Return a folder's entries, or None when GitHub confirms it does not exist."""
    path = url("", "repos", owner, repo, "contents", *folder)
    try:
        # The root is asked for as contents/, the form GitHub answers for an empty path.
        entries = client.get_json(path if folder else path + "/")
    except NotFound:
        return None
    if type(entries) is not list or not all(
        type(entry) is dict
        and type(entry.get("name")) is str
        and type(entry.get("type")) is str
        for entry in entries
    ):
        raise Unreachable(INVALID)
    return entries


def _discover(
    client: GitHubClient,
    owner: str,
    repo: str,
    root: list[dict[str, Any]],
    kinds: tuple[str, ...],
) -> dict[str, _File]:
    """Find each kind in .github, then the root, then docs, listing only as needed."""
    found: dict[str, _File] = {}
    dirs = {entry["name"] for entry in root if entry["type"] == "dir"}
    for folder in _FOLDERS:
        # GitHub detects a license in the repository root only.
        wanted = {k for k in kinds if k not in found and (k != "license" or not folder)}
        if not wanted or (folder and folder[0] not in dirs):
            continue
        entries = (_list(client, owner, repo, folder) or []) if folder else root
        for file in _known(entries, folder):
            if file.kind in wanted:
                found.setdefault(file.kind, file)
    return found


def _known(entries: list[dict[str, Any]], folder: tuple[str, ...]) -> list[_File]:
    """Return the files whose whole name is allowed, best first, per NFR-SEC-10."""
    files: list[_File] = []
    for entry in entries:
        match = _FILE_NAME.fullmatch(entry["name"])
        if entry["type"] != "file" or match is None:
            continue
        base, extension = match.group(1).lower(), (match.group(2) or "").lower()
        size = field(entry, "size", int)
        parts = (*folder, entry["name"])
        files.append(
            _File(_BASES[base], parts, size, extension in _MARKUP, _RANK[base])
        )
    return sorted(files, key=lambda file: (file.rank, not file.markup, file.parts))


def _read_all(
    client: GitHubClient, owner: str, repo: str, branch: str, found: dict[str, _File]
) -> dict[str, DocFile]:
    """Read every found file, leaving out one GitHub confirms is gone."""
    docs = {
        kind: _read(client, owner, repo, branch, file) for kind, file in found.items()
    }
    return {kind: doc for kind, doc in docs.items() if doc is not None}


def _read(
    client: GitHubClient, owner: str, repo: str, branch: str, file: _File
) -> DocFile | None:
    """Read one file as HTML, or None when GitHub confirms it is gone."""
    folder = file.parts[:-1]
    if file.size > MAX_FILE_BYTES:
        # NFR-SEC-05 and FR-MD-07: never requested, only linked.
        content = too_large(url(_GITHUB, owner, repo, "blob", branch, *file.parts))
    elif file.markup:
        path = url("", "repos", owner, repo, "contents", *file.parts)
        try:
            content = client.get_text(path, _HTML)
        except NotFound:
            return None
    else:
        raw = url(_RAW, owner, repo, branch, *file.parts)
        text = client.get_content(raw, MAX_FILE_BYTES).decode("utf-8", errors="replace")
        content = f"<pre>{escape(text)}</pre>"
    return DocFile(
        kind=file.kind,
        path="/".join(file.parts),
        source_repo=f"{owner}/{repo}",
        html=content,
        raw_base=url(_RAW, owner, repo, branch, *folder) + "/",
        blob_base=url(_GITHUB, owner, repo, "blob", branch, *folder) + "/",
    )


def _license(
    client: GitHubClient, meta: dict[str, Any]
) -> tuple[str | None, str | None, dict[str, list[str]] | None]:
    """Return GitHub's license name, SPDX id, and terms, each None if unidentified."""
    detected = field(meta, "license", dict, NoneType)
    if detected is None:
        return None, None, None
    key = field(detected, "key", str)
    spdx_id = field(detected, "spdx_id", str, NoneType)
    # GitHub's answer for a license file it cannot identify, per FR-LIC-02.
    if key == "other" or spdx_id in (None, "NOASSERTION"):
        return None, None, None
    name = field(detected, "name", str)
    try:
        terms = client.get_json(url("", "licenses", key))
    except NotFound:
        return name, spdx_id, None
    if type(terms) is not dict:
        raise Unreachable(INVALID)
    return name, spdx_id, {rule: _strings(terms.get(rule)) for rule in _RULES}


def _name(value: Any) -> tuple[str, str]:
    """Return the owner and repository of a full name from GitHub, or stop the run."""
    try:
        return parse_full_name(value)
    except InvalidSource:
        # A stopped run under FR-FAIL-03, never the usage message of FR-URL-03.
        raise Unreachable(INVALID) from None


def _strings(value: Any) -> list[str]:
    if type(value) is not list or any(type(item) is not str for item in value):
        raise Unreachable(INVALID)
    return value
