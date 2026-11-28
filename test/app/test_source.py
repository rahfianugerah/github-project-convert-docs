"""Link check: parse_repo_url and parse_full_name (F-001)."""

import pytest

from app.source import InvalidSource, parse_full_name, parse_repo_url

OWNER_39 = "a" * 39
REPO_100 = "r" * 100


@pytest.mark.parametrize(
    "link",
    [
        "https://github.com/octocat/Hello-World",
        "http://github.com/octocat/Hello-World",
        "github.com/octocat/Hello-World",
        "https://www.github.com/octocat/Hello-World",
        "HTTPS://GITHUB.COM/octocat/Hello-World",
        "https://WWW.GitHub.com/octocat/Hello-World",
        "https://github.com/octocat/Hello-World/",
        "https://github.com/octocat/Hello-World.git",
        "https://github.com/octocat/Hello-World/tree/main",
        "https://github.com/octocat/Hello-World?tab=readme-ov-file",
        "https://github.com/octocat/Hello-World#readme",
        "https://github.com/octocat/Hello-World/blob/main/README.md?plain=1#L3",
    ],
)
def test_fr_url_01_02_accepted_forms_resolve_to_the_same_names(link):
    assert parse_repo_url(link) == ("octocat", "Hello-World")


@pytest.mark.parametrize(
    ("link", "names"),
    [
        (f"https://github.com/{OWNER_39}/r", (OWNER_39, "r")),
        (f"https://github.com/o/{REPO_100}", ("o", REPO_100)),
        ("https://github.com/a-b-c/x.y_z-1", ("a-b-c", "x.y_z-1")),
        ("https://github.com/o/...", ("o", "...")),
        ("https://github.com/o/r.git.git", ("o", "r.git")),
        # FR-URL-02 drops the query; the embedded URL is never requested.
        ("https://github.com/o/r?x=http://127.0.0.1/", ("o", "r")),
        ("https://github.com/o/r/" + "x" * (300 - 23), ("o", "r")),  # 300 characters
    ],
)
def test_fr_url_01_boundaries_are_accepted(link, names):
    assert parse_repo_url(link) == names


@pytest.mark.parametrize(
    "link",
    [
        # FR-URL-03: host, port, user information, scheme, missing segments
        "",
        "https://gitlab.com/a/b",
        "https://gist.github.com/a/b",
        "https://raw.githubusercontent.com/a/b",
        "https://github.com.example.com/a/b",
        "https://github.com.evil.example/a/b",
        "https://github.com:443/a/b",
        "https://user@github.com/a/b",
        "https://user:pw@github.com/a/b",
        "ftp://github.com/a/b",
        "ssh://github.com/a/b",
        "git@github.com:a/b.git",
        "//github.com/a/b",
        "https:/github.com/a/b",
        "https:\\\\github.com\\a\\b",
        "https://github.com",
        "https://github.com/",
        "https://github.com/a",
        "https://github.com/a/",
        "https://github.com/a/.git",
        "https://github.com?u=http://127.0.0.1/",
        # FR-URL-03: owner and repository names
        "https://github.com/-a/b",
        "https://github.com/a-/b",
        "https://github.com/a--b/c",
        "https://github.com/a_b/c",
        "https://github.com/a.b/c",
        f"https://github.com/{'a' * 40}/b",
        "https://github.com/a/.",
        "https://github.com/a/..",
        f"https://github.com/a/{'r' * 101}",
        "https://github.com/a/b$",
        "https://github.com/a/b%2F..",
        # NFR-SEC-01's table
        "https://github.com/a/b\n",
        "https://github.com/a%0a/b",
        "https://github.com/own%65r/repo",
        "https://g\u0456thub.com/a/b",
        "https://\uff47\uff49\uff54\uff48\uff55\uff42.com/a/b",
        "https://github.com/a\u202e/b",
        "https://github.com/a\u200bb/c",
        "https://github.com/a/b c",
        " https://github.com/a/b",
        "https://github.com/a/b\t",
        "https://github.com/o/r/" + "x" * (301 - 23),  # 301 characters
    ],
)
def test_fr_url_03_nfr_sec_01_rejected_forms_raise(link):
    with pytest.raises(InvalidSource):
        parse_repo_url(link)


def test_nfr_sec_10_parse_full_name_accepts_a_valid_name():
    assert parse_full_name("octocat/Hello-World") == ("octocat", "Hello-World")


@pytest.mark.parametrize(
    "full_name",
    [
        "evil/../../x",
        "a/b\x1b[2J",
        "a/b\n",
        "a/b/c",
        "a/",
        "/b",
        "a",
        "",
        "-a/b",
        "a/..",
        "own%65r/b",
        5,
        None,
        b"a/b",
    ],
)
def test_nfr_sec_10_parse_full_name_rejects(full_name):
    with pytest.raises(InvalidSource):
        parse_full_name(full_name)
