"""Releases and packages from GitHub, mocked at the transport (F-004)."""

import httpx
import pytest
from fakes import API, FAKE_TOKEN, FakeGitHub, package, packages_route, release

from app.client import TokenRejected, Unreachable
from app.releases import fetch_packages, fetch_releases
from app.settings import MAX_FILE_BYTES

pytestmark = pytest.mark.usefixtures("env", "no_network")

RELEASES = f"{API}/repos/octo/demo/releases"
TOO_LARGE = "This file is too large to include. Read it on GitHub:"


def releases(items, token=None):
    github = FakeGitHub({RELEASES: items})
    return fetch_releases(github.client(token), "octo", "demo"), github


def packages(route, token=FAKE_TOKEN, owner_is_org=True, repo="demo"):
    github = FakeGitHub(
        {f"{API}/orgs/octo/packages": route, f"{API}/users/octo/packages": route}
    )
    return fetch_packages(github.client(token), "octo", repo, owner_is_org), github


# FR-REL-01 to FR-REL-05, NFR-SEC-11 (drafts)


def test_fr_rel_01_newest_five_published_and_the_count_of_all_published():
    items = [release(n) for n in (3, 1, 8, 2, 7, 4, 6, 5)] + [release(9, draft=True)]
    (shown, count), github = releases(items)
    assert [r.tag for r in shown] == ["v8", "v7", "v6", "v5", "v4"]
    assert count == 8
    assert len(github.sent) == 1
    assert github.sent[0].headers["accept"] == "application/vnd.github.html+json"
    assert github.sent[0].url.params["per_page"] == "100"
    assert all(r.published_at.utcoffset().total_seconds() == 0 for r in shown)


def test_nfr_sec_11_draft_is_dropped_on_its_flag_before_any_other_field_is_read():
    hostile_draft = release(
        9, draft=True, tag_name="..", published_at=None, assets="x", name=5
    )
    (shown, count), _ = releases([release(1), hostile_draft])
    assert [r.tag for r in shown] == ["v1"] and count == 1


def test_fr_rel_03_full_page_leaves_the_more_line_out():
    (shown, count), _ = releases([release(n) for n in range(1, 101)])
    assert len(shown) == 5 and count == len(shown)


def test_fr_rel_01_page_over_5_mb_falls_back_to_a_page_of_ten():
    def handler(request):
        if request.url.params["per_page"] == "100":
            return httpx.Response(200, content=b" " * (5 * 1024 * 1024 + 1))
        return httpx.Response(200, json=[release(n) for n in range(1, 8)])

    (shown, count), github = releases(handler)
    assert [r.url.params["per_page"] for r in github.sent] == ["100", "10"]
    assert len(shown) == 5 and count == 7


def test_fr_md_07_notes_over_the_limit_link_to_the_release():
    big = "<p>" + "x" * MAX_FILE_BYTES + "</p>"
    (shown, _), _ = releases([release(1, body=big, tag_name="v1#x")])
    link = "https://github.com/octo/demo/releases/tag/v1%23x"
    assert shown[0].notes_html == f'<p>{TOO_LARGE} <a href="{link}">{link}</a></p>'


def test_fr_md_07_notes_at_the_limit_are_kept():
    body = "x" * MAX_FILE_BYTES
    (shown, _), _ = releases([release(1, body=body)])
    assert shown[0].notes_html == body


@pytest.mark.parametrize("name", [None, ""])
def test_fr_rel_01_release_without_a_name_is_named_by_its_tag(name):
    (shown, _), _ = releases([release(1, name=name)])
    assert shown[0].name == "v1"


def test_fr_rel_02_empty_notes_and_fr_rel_05_assets_and_prerelease():
    (shown, _), _ = releases([release(1, body=None, prerelease=True)])
    assert shown[0].notes_html == ""
    assert shown[0].assets == [("app.zip", 2516582)]
    assert shown[0].is_prerelease is True


def test_fr_rel_04_no_release_is_an_empty_list():
    assert releases([])[0] == ([], 0)


@pytest.mark.parametrize(
    "item",
    [
        {k: v for k, v in release(1).items() if k != "draft"},
        release(1, draft="false"),
        release(1, assets=[{"name": "a", "size": "1"}]),
        release(1, assets=[{"name": "a", "size": True}]),
        release(1, assets=None),
        release(1, published_at="2026-01-02T08:00:00"),
        release(1, published_at="yesterday"),
        release(1, tag_name=".."),
        release(1, tag_name=""),
        release(1, prerelease=None),
        release(1, body=5),
    ],
    ids=[
        "no-draft",
        "draft-str",
        "size-str",
        "size-bool",
        "no-assets",
        "no-offset",
        "bad-time",
        "dotdot-tag",
        "empty-tag",
        "prerelease-none",
        "body-int",
    ],
)
def test_nfr_sec_10_release_field_of_the_wrong_type_stops_the_run(item):
    with pytest.raises(Unreachable) as exc:
        releases([item])
    assert exc.value.reason == "invalid response"


@pytest.mark.parametrize("body", [{"message": "x"}, [1, 2], "<html>"])
def test_nfr_sec_10_releases_answer_that_is_not_a_list_of_objects_stops_the_run(body):
    route = (
        body
        if not isinstance(body, str)
        else (lambda r: httpx.Response(200, text=body))
    )
    with pytest.raises(Unreachable):
        releases(route)


# FR-PKG-01 to FR-PKG-04, NFR-SEC-11 (packages)


def test_fr_pkg_03_no_token_is_not_checked_and_sends_nothing():
    result, github = packages(packages_route({}), token=None)
    assert result is None and github.sent == []


def test_fr_pkg_03_refused_packages_request_is_not_checked_after_one_request():
    result, github = packages(403)
    assert result is None and len(github.sent) == 1


def test_nfr_sec_11_only_public_packages_of_this_repository_are_listed():
    listing = [
        package("private", visibility="private"),
        package("theirs", "octo/other"),
        package("orphan", repository=None),
        package("lookalike", "octo/Kdem"),  # the Kelvin sign lower-cases to k
        package("ours", "Octo/DEMO"),
    ]
    result, github = packages(packages_route({"container": listing}))
    assert [p.name for p in result] == ["ours"]
    assert result[0].version_count == 3 and result[0].package_type == "container"
    assert all(r.url.params["visibility"] == "public" for r in github.sent)
    assert all(
        r.headers["authorization"] == f"Bearer {FAKE_TOKEN}" for r in github.sent
    )


def test_nfr_sec_11_lookalike_repository_name_is_not_listed():
    listing = [package("lookalike", "octo/Kit")]
    result, _ = packages(packages_route({"npm": listing}), repo="kit")
    assert result == []


def test_fr_pkg_02_checked_and_none_is_an_empty_list_after_six_requests():
    result, github = packages(packages_route({}))
    assert result == []
    assert sorted(r.url.params["package_type"] for r in github.sent) == sorted(
        ["npm", "maven", "rubygems", "docker", "nuget", "container"]
    )


def test_fr_pkg_04_a_full_page_of_one_type_is_not_checked():
    full = [package(f"p{n}", "octo/other") for n in range(100)]
    result, _ = packages(packages_route({"npm": full}))
    assert result is None


def test_fr_fail_08_token_rejected_on_packages_propagates():
    with pytest.raises(TokenRejected):
        packages(401)


def test_fr_pkg_01_user_owner_uses_the_users_path():
    _, github = packages(packages_route({}), owner_is_org=False)
    assert all(r.url.path == "/users/octo/packages" for r in github.sent)


@pytest.mark.parametrize(
    "item",
    [
        package("p", version_count=True),
        package("p", version_count="3"),
        package("p", visibility=None),
        package("p", repository={"full_name": 7}),
        package("p", html_url=None),
    ],
)
def test_nfr_sec_10_package_field_of_the_wrong_type_stops_the_run(item):
    with pytest.raises(Unreachable):
        packages(packages_route({"npm": [item]}))
