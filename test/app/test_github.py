"""Identity, README, community files, and license from GitHub, mocked at the transport (F-003)."""

from datetime import UTC, datetime

import httpx
import pytest
from fakes import (
    API,
    FAKE_TOKEN,
    RAW,
    FakeGitHub,
    entry,
    full_routes,
    meta,
    package,
    packages_route,
    release,
)

from app.client import NotFound, Unreachable
from app.github import EmptyRepository, fetch_repository
from app.settings import MAX_FILE_BYTES

pytestmark = pytest.mark.usefixtures("env", "no_network")

BASE = f"{API}/repos/octo/demo"
TOO_LARGE = "This file is too large to include. Read it on GitHub:"


def fetch(routes, token=None, owner="octo", repo="demo"):
    github = FakeGitHub(routes)
    return fetch_repository(github.client(token), owner, repo), github


def minimal(**meta_overrides):
    """octo/demo with only a README, and no release."""
    return {
        BASE: meta(**meta_overrides),
        f"{BASE}/contents/": [entry("README.md")],
        f"{BASE}/contents/README.md": "<p>Hi</p>",
        f"{API}/licenses/mit": {"permissions": [], "conditions": [], "limitations": []},
        f"{BASE}/releases": [],
    }


def test_full_fixture_reads_every_kind_from_where_github_finds_it():
    repository, github = fetch(full_routes())
    assert {k: f.path for k, f in repository.files.items()} == {
        "readme": "README.md",
        "contributing": ".github/CONTRIBUTING.md",
        "security": ".github/SECURITY.md",
        "code_of_conduct": "docs/CODE_OF_CONDUCT.md",
        "license": "LICENSE",
    }
    assert repository.inherited == set()
    assert repository.full_name == "octo/demo"
    assert repository.html_url == "https://github.com/octo/demo"
    assert (repository.stars, repository.forks, repository.language) == (
        1234,
        56,
        "Python",
    )
    assert repository.pushed_at == datetime(2026, 11, 1, 10, tzinfo=UTC)
    assert repository.packages is None  # no token, per FR-PKG-03
    # NFR-SEC-12: no credential anywhere without a token.
    assert all("authorization" not in r.headers for r in github.sent)


# NFR-SEC-11 and FR-FAIL-01: public only


@pytest.mark.parametrize(
    "overrides",
    [
        {"private": True, "visibility": "private"},
        {"visibility": "internal"},
        {"visibility": None},
        {"private": None},
        {"disabled": True},
    ],
    ids=["private", "internal", "no-visibility", "no-private-flag", "disabled"],
)
def test_nfr_sec_11_repository_that_is_not_public_reads_as_not_found(overrides):
    routes = minimal(**overrides)
    if overrides.get("visibility") is None and "visibility" in overrides:
        del routes[BASE]["visibility"]
    with pytest.raises(NotFound):
        fetch(routes, token=FAKE_TOKEN)


def test_fr_fail_01_missing_repository_is_not_found():
    github = FakeGitHub({})
    with pytest.raises(NotFound):
        fetch_repository(github.client(), "octo", "demo")
    assert len(github.sent) == 1


# FR-URL-04: a rename or transfer


def test_fr_url_04_redirected_repository_uses_its_current_name_for_every_request():
    routes = full_routes()
    current = routes.pop(BASE)
    routes = {
        k.replace("/repos/octo/demo", "/repos/new/name"): v for k, v in routes.items()
    }
    routes[f"{API}/repos/octo/old"] = lambda r: httpx.Response(
        301, headers={"location": f"{API}/repositories/1"}
    )
    routes[f"{API}/repositories/1"] = {**current, "full_name": "new/name"}
    routes = {
        k.replace(f"{RAW}/octo/demo/", f"{RAW}/new/name/"): v for k, v in routes.items()
    }
    repository, github = fetch(routes, repo="old")
    assert repository.full_name == "new/name"
    later = github.paths()[2:]
    assert later and not any("/octo/" in p for p in later)
    assert any(p.startswith("/repos/new/name/releases?") for p in later)
    assert (
        repository.files["readme"].blob_base == "https://github.com/new/name/blob/main/"
    )


# NFR-SEC-10: data from GitHub is checked before use


@pytest.mark.parametrize("full_name", ["evil/../../x", "octo/demo\x1b[2J", "octo", 7])
def test_nfr_sec_10_bad_full_name_stops_the_run_with_no_further_request(full_name):
    with pytest.raises(Unreachable) as exc:
        fetch(minimal(full_name=full_name))
    assert exc.value.reason == "invalid response"


def test_nfr_sec_10_bad_full_name_sends_one_request_only():
    github = FakeGitHub(minimal(full_name="evil/../../x"))
    with pytest.raises(Unreachable):
        fetch_repository(github.client(), "octo", "demo")
    assert len(github.sent) == 1


@pytest.mark.parametrize("parent", ["a/..", "a/b\x1b[2J", "../x"])
def test_nfr_sec_10_bad_fork_parent_stops_the_run(parent):
    with pytest.raises(Unreachable) as exc:
        fetch(minimal(parent={"full_name": parent}))
    assert exc.value.reason == "invalid response"


def test_fr_id_03_valid_fork_parent_is_kept():
    repository, _ = fetch(minimal(parent={"full_name": "up/stream"}, archived=True))
    assert (repository.fork_parent, repository.archived) == ("up/stream", True)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("stargazers_count", True),
        ("stargazers_count", "5"),
        ("forks_count", None),
        ("archived", "false"),
        ("description", 5),
        ("topics", "pdf"),
        ("topics", ["ok", 3]),
        ("pushed_at", "2026-11-01T10:00:00"),
        ("pushed_at", None),
        # Code review item 2: astimezone(UTC) overflows before year 1.
        ("pushed_at", "0001-01-01T00:00:00+01:00"),
        ("default_branch", 1),
        ("owner", "octo"),
    ],
)
def test_nfr_sec_10_field_of_the_wrong_type_stops_the_run(field, value):
    with pytest.raises(Unreachable) as exc:
        fetch(minimal(**{field: value}))
    assert exc.value.reason == "invalid response"


@pytest.mark.parametrize(
    "names",
    [
        ["README.md?ref=x"],
        ["README.md#x"],
        ["README.toolongext"],
        ["README.md.txt"],
        ["README-old.md"],
        ["ſECURITY.md", "READMEK"],  # long s and the Kelvin sign
    ],
)
def test_nfr_sec_10_name_outside_the_allowlist_is_never_used(names):
    routes = minimal()
    routes[f"{BASE}/contents/"] = [entry(n) for n in names]
    repository, github = fetch(routes)
    assert repository.files == {}
    assert not any("contents/README" in p or "SECURITY" in p for p in github.paths())


def test_nfr_sec_10_only_entries_of_type_file_count():
    routes = minimal()
    routes[f"{BASE}/contents/"] = [
        entry("README.md", "dir"),
        entry("LICENSE", "symlink"),
    ]
    repository, _ = fetch(routes)
    assert repository.files == {}


@pytest.mark.parametrize(
    ("branch", "encoded"), [("main#x", "main%23x"), ("release/v1", "release%2Fv1")]
)
def test_nfr_sec_10_default_branch_is_one_quoted_segment(branch, encoded):
    routes = minimal(default_branch=branch)
    routes[f"{BASE}/contents/"] = [entry("LICENSE")]
    routes[f"{RAW}/octo/demo/{encoded}/LICENSE"] = b"MIT"
    repository, github = fetch(routes)
    assert f"/octo/demo/{encoded}/LICENSE" in github.paths()
    assert repository.files["license"].raw_base.endswith(f"/{encoded}/")
    assert repository.files["license"].html == "<pre>MIT</pre>"


@pytest.mark.parametrize("branch", ["", ".", ".."])
def test_nfr_sec_10_dot_or_empty_branch_stops_the_run(branch):
    with pytest.raises(Unreachable):
        fetch(minimal(default_branch=branch))


# FR-FAIL-10: an empty repository


def test_fr_fail_10_root_listing_404_is_an_empty_repository():
    routes = minimal()
    del routes[f"{BASE}/contents/"]
    with pytest.raises(EmptyRepository):
        fetch(routes)


# FR-COMM-02, FR-COMM-03: where each file is found, and inheritance


def test_fr_comm_02_github_folder_beats_the_root_and_docs_is_not_listed():
    routes = minimal()
    routes[f"{BASE}/contents/"] = [
        entry("README.md"),
        entry("LICENSE"),
        entry("CONTRIBUTING.md"),
        entry("CODE-OF-CONDUCT.md"),
        entry("security"),
        entry(".github", "dir", 0),
        entry("docs", "dir", 0),
    ]
    routes[f"{BASE}/contents/.github"] = [entry("CONTRIBUTING.md")]
    routes[f"{BASE}/contents/.github/CONTRIBUTING.md"] = "<p>from .github</p>"
    routes[f"{BASE}/contents/CODE-OF-CONDUCT.md"] = "<p>conduct</p>"
    routes[f"{RAW}/octo/demo/main/security"] = b"plain"
    routes[f"{RAW}/octo/demo/main/LICENSE"] = b"MIT"
    repository, github = fetch(routes)
    assert repository.files["contributing"].path == ".github/CONTRIBUTING.md"
    assert repository.files["code_of_conduct"].path == "CODE-OF-CONDUCT.md"
    assert repository.files["security"].html == "<pre>plain</pre>"
    assert not any(p.endswith("/contents/docs") for p in github.paths())
    assert not any("/repos/octo/.github" in p for p in github.paths())


def test_fr_comm_02_root_beats_docs_and_a_license_in_docs_is_never_used():
    routes = minimal()
    routes[f"{BASE}/contents/"] = [entry("contributing.rst"), entry("docs", "dir", 0)]
    routes[f"{BASE}/contents/docs"] = [entry("CONTRIBUTING.md"), entry("LICENSE")]
    routes[f"{BASE}/contents/contributing.rst"] = "<p>root</p>"
    repository, _ = fetch(routes)
    assert repository.files["contributing"].path == "contributing.rst"
    assert "license" not in repository.files


def test_fr_comm_02_missing_file_is_inherited_from_a_public_owner_github():
    routes = minimal()
    routes[f"{API}/repos/octo/.github"] = meta(full_name="octo/.github")
    routes[f"{API}/repos/octo/.github/contents/"] = [
        entry("CONTRIBUTING.md"),
        entry("LICENSE"),
    ]
    routes[f"{API}/repos/octo/.github/contents/CONTRIBUTING.md"] = "<p>org-wide</p>"
    repository, _ = fetch(routes)
    contributing = repository.files["contributing"]
    assert contributing.source_repo == "octo/.github"
    assert contributing.blob_base == "https://github.com/octo/.github/blob/main/"
    assert contributing.raw_base == f"{RAW}/octo/.github/main/"
    assert repository.inherited == {"contributing"}
    assert "license" not in repository.files and "license" not in repository.inherited


@pytest.mark.parametrize(
    "overrides",
    [
        {"private": True, "visibility": "private"},
        {"visibility": "internal"},
        {"full_name": "someone/.github"},
        {"full_name": "octo/github-old"},
    ],
    ids=["private", "internal", "moved-away", "renamed"],
)
def test_nfr_sec_11_github_repo_that_is_not_public_or_moved_is_not_inherited(overrides):
    routes = minimal()
    routes[f"{API}/repos/octo/.github"] = meta(
        **{"full_name": "octo/.github", **overrides}
    )
    routes[f"{API}/repos/octo/.github/contents/"] = [entry("CONTRIBUTING.md")]
    routes[f"{API}/repos/octo/.github/contents/CONTRIBUTING.md"] = "<p>org-wide</p>"
    repository, _ = fetch(routes)
    assert "contributing" not in repository.files
    assert repository.inherited == set()


def test_fr_comm_03_no_file_anywhere_is_absent():
    repository, _ = fetch(minimal())
    assert set(repository.files) == {"readme"}


def test_fr_comm_02_the_github_repository_itself_inherits_nothing():
    routes = {
        f"{API}/repos/octo/.github": meta(full_name="octo/.github"),
        f"{API}/repos/octo/.github/contents/": [entry("README.md")],
        f"{API}/repos/octo/.github/contents/README.md": "<p>Hi</p>",
        f"{API}/licenses/mit": {"permissions": [], "conditions": [], "limitations": []},
        f"{API}/repos/octo/.github/releases": [],
    }
    repository, github = fetch(routes, repo=".github")
    assert repository.inherited == set()
    assert github.paths().count("/repos/octo/.github") == 1


# FR-README-01 to FR-README-03, FR-MD-07


def test_fr_readme_02_markup_is_asked_for_as_github_html():
    _, github = fetch(minimal())
    request = next(r for r in github.sent if r.url.path.endswith("/README.md"))
    assert request.headers["accept"] == "application/vnd.github.html"


def test_fr_readme_02_plain_text_is_escaped_inside_pre():
    routes = minimal()
    routes[f"{BASE}/contents/"] = [entry("README.txt")]
    routes[f"{RAW}/octo/demo/main/README.txt"] = b"<b>not bold</b> & \xff"
    repository, _ = fetch(routes)
    assert (
        repository.files["readme"].html
        == "<pre>&lt;b&gt;not bold&lt;/b&gt; &amp; �</pre>"
    )


def test_fr_readme_03_no_readme_is_absent():
    routes = minimal()
    routes[f"{BASE}/contents/"] = [entry("main.py")]
    repository, _ = fetch(routes)
    assert "readme" not in repository.files


def test_fr_md_07_file_over_the_limit_is_never_requested_and_links_to_github():
    routes = minimal()
    routes[f"{BASE}/contents/"] = [entry("README.md", size=MAX_FILE_BYTES + 1)]
    repository, github = fetch(routes)
    assert not any(p.endswith("/README.md") for p in github.paths())
    link = "https://github.com/octo/demo/blob/main/README.md"
    assert (
        repository.files["readme"].html
        == f'<p>{TOO_LARGE} <a href="{link}">{link}</a></p>'
    )


# FR-FAIL-06: absent only when GitHub confirms it


def test_fr_fail_06_timeout_on_a_community_file_stops_the_run():
    routes = full_routes()

    def timeout(request):
        raise httpx.ReadTimeout("slow", request=request)

    routes[f"{BASE}/contents/.github/CONTRIBUTING.md"] = timeout
    with pytest.raises(Unreachable) as exc:
        fetch(routes)
    assert exc.value.reason == "timeout"


def test_fr_fail_06_server_error_on_a_file_stops_the_run():
    routes = full_routes()
    routes[f"{BASE}/contents/README.md"] = 502
    with pytest.raises(Unreachable) as exc:
        fetch(routes)
    assert exc.value.reason == "server error 502"


def test_fr_fail_06_markup_file_gone_after_listing_is_absent():
    routes = full_routes()
    del routes[f"{BASE}/contents/docs/CODE_OF_CONDUCT.md"]
    repository, _ = fetch(routes)
    assert "code_of_conduct" not in repository.files


# FR-LIC-01, FR-LIC-02, FR-GLANCE-02 (the data)


def test_fr_lic_01_name_spdx_and_terms_from_github():
    repository, _ = fetch(full_routes())
    assert (repository.license_name, repository.license_spdx_id) == (
        "MIT License",
        "MIT",
    )
    assert repository.license_terms == {
        "permissions": ["commercial-use", "modifications"],
        "conditions": ["include-copyright"],
        "limitations": ["liability", "warranty"],
    }


@pytest.mark.parametrize(
    "license_",
    [
        {"key": "other", "name": "Other", "spdx_id": "NOASSERTION"},
        {"key": "x", "name": "X", "spdx_id": "NOASSERTION"},
        {"key": "x", "name": "X", "spdx_id": None},
    ],
)
def test_fr_lic_02_unidentified_license_has_no_name_and_no_terms_request(license_):
    routes = minimal(license=license_)
    routes[f"{BASE}/contents/"] = [entry("LICENSE")]
    routes[f"{RAW}/octo/demo/main/LICENSE"] = b"custom"
    repository, github = fetch(routes)
    assert (repository.license_name, repository.license_spdx_id) == (None, None)
    assert repository.license_terms is None
    assert "license" in repository.files
    assert not any("/licenses/" in p for p in github.paths())


def test_fr_lic_01_terms_404_leaves_the_terms_out():
    routes = minimal()
    del routes[f"{API}/licenses/mit"]
    repository, _ = fetch(routes)
    assert repository.license_name == "MIT License"
    assert repository.license_terms is None


def test_fr_id_01_empty_description_and_homepage_are_none():
    repository, _ = fetch(minimal(description="", homepage=""))
    assert (repository.description, repository.homepage) == (None, None)


# NFR-PERF-02: the request count of a run


def worst_case_routes():
    """A renamed repository, every file a markup file, community files all inherited,
    a .github and a docs folder to list on both sides, and releases too large for one page."""
    routes = {
        f"{API}/repos/octo/old": lambda r: httpx.Response(
            301, headers={"location": f"{API}/repositories/1"}
        ),
        f"{API}/repositories/1": meta(),
        f"{BASE}/contents/": [
            entry("README.md"),
            entry("LICENSE.md"),
            entry(".github", "dir", 0),
            entry("docs", "dir", 0),
        ],
        f"{BASE}/contents/.github": [entry("FUNDING.yml")],
        f"{BASE}/contents/docs": [entry("guide.md")],
        f"{BASE}/contents/README.md": "<p>r</p>",
        f"{BASE}/contents/LICENSE.md": "<p>l</p>",
        f"{API}/licenses/mit": {
            "permissions": ["a"],
            "conditions": [],
            "limitations": [],
        },
        f"{API}/repos/octo/.github": meta(full_name="octo/.github"),
        f"{API}/repos/octo/.github/contents/": [
            entry("CODE_OF_CONDUCT.md"),
            entry(".github", "dir", 0),
            entry("docs", "dir", 0),
        ],
        f"{API}/repos/octo/.github/contents/.github": [entry("CONTRIBUTING.md")],
        f"{API}/repos/octo/.github/contents/docs": [entry("SECURITY.md")],
        f"{API}/repos/octo/.github/contents/CODE_OF_CONDUCT.md": "<p>c</p>",
        f"{API}/repos/octo/.github/contents/.github/CONTRIBUTING.md": "<p>c</p>",
        f"{API}/repos/octo/.github/contents/docs/SECURITY.md": "<p>s</p>",
        f"{API}/orgs/octo/packages": packages_route({"npm": [package("demo")]}),
    }

    def releases(request):
        if request.url.params["per_page"] == "100":
            return httpx.Response(200, content=b" " * (5 * 1024 * 1024 + 1))
        return httpx.Response(200, json=[release(n) for n in range(1, 11)])

    routes[f"{BASE}/releases"] = releases
    return routes


@pytest.mark.parametrize(("token", "limit"), [(None, 20), (FAKE_TOKEN, 30)])
def test_nfr_perf_02_full_fixture_stays_within_the_request_limit(token, limit):
    _, github = fetch(full_routes(), token=token)
    assert len(github.api()) <= limit


@pytest.mark.parametrize(("token", "limit"), [(None, 20), (FAKE_TOKEN, 30)])
def test_nfr_perf_02_worst_case_stays_within_the_request_limit(token, limit):
    repository, github = fetch(worst_case_routes(), token=token, repo="old")
    assert repository.inherited == {"contributing", "code_of_conduct", "security"}
    assert len(github.api()) <= limit
    assert len(github.api()) == (17 if token is None else 23)
