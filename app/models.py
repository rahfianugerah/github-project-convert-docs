"""Shared data: the repository and its files, releases, and packages, read by every wave 2 module."""

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class DocFile:
    """One README, community file, or license file, as GitHub rendered it."""

    kind: str  # readme, contributing, code_of_conduct, security, license
    path: str  # path inside source_repo, such as .github/CONTRIBUTING.md
    source_repo: str  # owner/repo, or owner/.github when inherited
    html: str  # GitHub-rendered HTML, or escaped plain text inside <pre>
    raw_base: str  # raw URL of the file's folder, for relative images
    blob_base: str  # github.com blob URL of the file's folder, for relative links


@dataclass(frozen=True)
class Release:
    """One published release with its notes and assets."""

    tag: str
    name: str
    published_at: datetime
    is_prerelease: bool
    notes_html: str
    assets: list[tuple[str, int]]  # file name, size in bytes


@dataclass(frozen=True)
class Package:
    """One public package GitHub Packages lists for the repository."""

    name: str
    package_type: str
    html_url: str
    version_count: int


@dataclass(frozen=True)
class Repository:
    """Everything the document shows about one repository."""

    full_name: str
    description: str | None
    html_url: str
    homepage: str | None
    topics: list[str]
    language: str | None
    stars: int
    forks: int
    license_name: str | None
    license_spdx_id: str | None  # added for FR-LIC-01 and FR-LIC-02
    archived: bool
    fork_parent: str | None
    pushed_at: datetime
    default_branch: str
    files: dict[str, DocFile]  # a missing kind is absent
    inherited: set[str]  # kinds taken from owner/.github
    releases: list[Release]
    # added for FR-REL-03: every published release, drafts never counted
    release_count: int
    license_terms: dict[str, list[str]] | None  # permissions, conditions, limitations
    packages: list[Package] | None  # None means not checked
