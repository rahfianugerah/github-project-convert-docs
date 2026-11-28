"""Link check: the owner and repository from a GitHub link, or from a full name GitHub returns."""

import re

from app.settings import MAX_SRC_LENGTH

# Printable ASCII with no whitespace, so a lookalike, a bidi mark, or a newline never reaches parsing.
_PRINTABLE = re.compile(f"[!-~]{{1,{MAX_SRC_LENGTH}}}")
_SCHEME = re.compile(r"https?://", re.IGNORECASE | re.ASCII)
_HOSTS = frozenset({"github.com", "www.github.com"})
# Explicit ASCII classes, never \w or \d, and always fullmatch, never a $ anchor, per NFR-SEC-01.
_OWNER = re.compile(r"[A-Za-z0-9](?:-?[A-Za-z0-9])*")
_REPO = re.compile(r"[A-Za-z0-9._-]{1,100}")
_MAX_OWNER_LENGTH = 39


class InvalidSource(Exception):
    """The link or full name is not a valid GitHub owner and repository; its text is fixed."""


def parse_repo_url(text: str) -> tuple[str, str]:
    """Return the owner and repository a GitHub link names. The link itself is never requested."""
    if not _PRINTABLE.fullmatch(text):
        raise InvalidSource
    # The query and the fragment are ignored, per FR-URL-02.
    link = re.split(r"[?#]", text, maxsplit=1)[0]
    scheme = _SCHEME.match(link)
    if scheme:
        link = link[scheme.end() :]
    # A port or user information makes the host segment differ from both names.
    segments = link.split("/")
    if len(segments) < 3 or segments[0].lower() not in _HOSTS:
        raise InvalidSource
    return _checked(segments[1], segments[2].removesuffix(".git"))


def parse_full_name(full_name: str) -> tuple[str, str]:
    """Return the owner and repository of an "owner/repo" GitHub returned, per NFR-SEC-10."""
    if not isinstance(full_name, str):
        raise InvalidSource
    owner, _, repo = full_name.partition("/")
    return _checked(owner, repo)


def _checked(owner: str, repo: str) -> tuple[str, str]:
    if len(owner) > _MAX_OWNER_LENGTH or not _OWNER.fullmatch(owner):
        raise InvalidSource
    if repo in {".", ".."} or not _REPO.fullmatch(repo):
        raise InvalidSource
    return owner, repo
