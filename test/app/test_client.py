"""Guarded GitHub access: hosts, redirects, credentials, limits, and failure classes (F-002)."""

import gzip
import socket
import threading
import time
import tracemalloc
import zlib
from datetime import UTC, datetime, timedelta

import httpx
import pytest

from app.client import (
    GitHubClient,
    GitHubError,
    NotFound,
    RateLimited,
    Refused,
    TokenRejected,
    TooLarge,
    Unreachable,
)
from app.settings import CONTENT_HOSTS, MAX_IMAGE_BYTES, MB, USER_AGENT, Settings

pytestmark = pytest.mark.usefixtures("env")

TOKEN = "ghp_fake"
RAW = "https://raw.githubusercontent.com/octo/demo/main/LICENSE"
FIXED_REASONS = {
    "timeout",
    "connection failed",
    "invalid response",
    "too many redirects",
}


def make(handler, token=TOKEN):
    """A client on a MockTransport, and the list of every request the transport received."""
    sent = []

    def record(request):
        sent.append(request)
        return handler(request)

    settings = Settings(github_token=token)
    return GitHubClient(settings, transport=httpx.MockTransport(record)), sent


def ok(request):
    return httpx.Response(200, json={})


def redirect(location, status=302):
    return httpx.Response(status, headers={"location": location})


# NFR-SEC-02: two host lists, HTTPS only


@pytest.mark.parametrize(
    "url",
    [
        "http://169.254.169.254/latest/meta-data/",
        "http://127.0.0.1/",
        "http://[::1]/",
        "https://example.com/x.png",
        "//evil.example/x.png",
        "https://raw.githubusercontent.com.evil.example/x.png",
        "https://evilgithubusercontent.com/x.png",
        "https://api.github.com/user",
        "http://raw.githubusercontent.com/x.png",
        "https://raw.githubusercontent.com:8443/x.png",
        "https://raw.githubusercontent.com./x.png",
        "https://user:pw@raw.githubusercontent.com/x.png",
        "https://raw.githubusercontent.com@evil.example/x.png",
        "https://evil.example\\@raw.githubusercontent.com/x.png",
        "file:///C:/Windows/win.ini",
        "javascript:alert(1)",
        "data:image/png;base64,AAAA",
        "",
        "https://[::1",
    ],
)
def test_nfr_sec_02_hostile_content_url_is_refused_and_never_sent(url):
    client, sent = make(ok)
    with pytest.raises(Refused):
        client.get_content(url, MB)
    assert sent == []


@pytest.mark.parametrize("host", sorted(CONTENT_HOSTS))
def test_nfr_sec_02_each_content_host_is_allowed(host):
    client, sent = make(lambda r: httpx.Response(200, content=b"img"))
    assert client.get_content(f"https://{host}/a.png", MB) == b"img"
    assert len(sent) == 1


@pytest.mark.parametrize(
    "url",
    [
        "https://RAW.GitHubUserContent.com/a.png",
        "https://raw.githubusercontent.com:443/a.png",
    ],
)
def test_nfr_sec_02_upper_case_host_and_default_port_are_allowed(url):
    client, _ = make(lambda r: httpx.Response(200, content=b"img"))
    assert client.get_content(url, MB) == b"img"


# NFR-SEC-03: redirects followed by hand and checked again


@pytest.mark.parametrize(
    ("start", "location"),
    [
        (RAW, "http://127.0.0.1/"),
        (RAW, "https://example.com/"),
        (RAW, "https://api.github.com/user"),
        ("/repos/octo/demo", "https://raw.githubusercontent.com/x"),
        ("/repos/octo/demo", "http://api.github.com/repos/octo/demo"),
    ],
)
def test_nfr_sec_03_redirect_off_the_list_is_refused_and_never_sent(start, location):
    client, sent = make(lambda r: redirect(location))
    with pytest.raises(Refused):
        if start.startswith("/"):
            client.get_json(start)
        else:
            client.get_content(start, MB)
    assert len(sent) == 1


@pytest.mark.parametrize(
    "location",
    ["javascript:alert(1)", "data:text/plain,x", "https:evil.example", "https://[::1"],
)
@pytest.mark.parametrize("start", [RAW, "/repos/octo/demo"])
def test_nfr_sec_03_malformed_location_ends_the_request_with_a_client_error(
    start, location
):
    # httpx builds the next request itself, even with follow_redirects=False, and
    # raises on these Locations: a bad port as RemoteProtocolError, the others as
    # httpx.InvalidURL, which app/client.py does not catch.
    client, sent = make(lambda r: redirect(location))
    with pytest.raises((Refused, Unreachable)):
        if start.startswith("/"):
            client.get_json(start)
        else:
            client.get_content(start, MB)
    assert len(sent) == 1


def test_nfr_sec_03_fourth_redirect_inside_the_list_is_unreachable():
    client, sent = make(lambda r: redirect(f"/hop{len(sent)}"))
    with pytest.raises(Unreachable) as exc:
        client.get_json("/repos/octo/demo")
    assert exc.value.reason == "too many redirects"
    assert len(sent) == 4


def test_nfr_sec_03_three_redirects_then_success():
    def handler(request):
        return redirect(f"/hop{len(sent)}", 301) if len(sent) <= 3 else ok(request)

    client, sent = make(handler)
    assert client.get_json("/repos/octo/demo") == {}
    assert [r.url.path for r in sent] == ["/repos/octo/demo", "/hop1", "/hop2", "/hop3"]


# NFR-SEC-12: the token on api.github.com only, decided per hop; no ambient credential


def test_nfr_sec_12_token_on_every_api_hop_and_no_content_hop():
    def handler(request):
        routes = {
            "/repos/old/demo": redirect("https://api.github.com/repos/octo/demo", 301),
            "/repos/octo/demo": httpx.Response(200, json={"ok": True}),
            "/octo/demo/main/LICENSE": redirect(
                "https://objects.githubusercontent.com/l"
            ),
            "/l": httpx.Response(200, content=b"MIT"),
        }
        return routes[request.url.path]

    client, sent = make(handler)
    assert client.get_json("/repos/old/demo") == {"ok": True}
    assert client.get_content(RAW, MB) == b"MIT"
    api, content = sent[:2], sent[2:]
    assert [r.headers.get("authorization") for r in api] == [f"Bearer {TOKEN}"] * 2
    assert [r.headers.get("authorization") for r in content] == [None, None]
    for request in api:
        assert request.headers["user-agent"] == USER_AGENT
        assert request.headers["x-github-api-version"] == "2022-11-28"
        assert request.headers["accept"] == "application/vnd.github+json"
    for request in content:
        assert request.headers["user-agent"] == USER_AGENT
        assert "x-github-api-version" not in request.headers


def test_nfr_sec_12_no_token_sends_no_authorization():
    client, sent = make(ok, token=None)
    client.get_json("/repos/octo/demo")
    client.get_content(RAW, MB)
    assert all("authorization" not in r.headers for r in sent)


def test_nfr_sec_12_cookies_set_by_any_host_are_never_sent():
    def handler(request):
        cookie = {"set-cookie": "s=1; Domain=github.com; Path=/"}
        if request.url.path == "/repos/old/demo":
            return httpx.Response(
                301, headers={"location": "/repos/octo/demo", **cookie}
            )
        return httpx.Response(200, json={}, headers=cookie)

    client, sent = make(handler)
    client.get_json("/repos/old/demo")
    client.get_content("https://github.com/octo/demo/raw/main/a.png", MB)
    client.get_content(RAW, MB)
    assert len(sent) == 4
    assert all("cookie" not in r.headers for r in sent)


def test_nfr_sec_12_no_netrc_or_proxy_from_the_environment(monkeypatch, tmp_path):
    netrc = tmp_path / "netrc"
    netrc.write_text(
        "machine raw.githubusercontent.com login u password p\n"
        "machine api.github.com login u password p\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("NETRC", str(netrc))
    # With trust_env, these would mount a proxy transport and bypass the mock.
    for name in ("HTTPS_PROXY", "ALL_PROXY", "https_proxy"):
        monkeypatch.setenv(name, "http://u:p@127.0.0.1:9")
    client, sent = make(ok, token=None)
    client.get_json("/repos/octo/demo")
    client.get_content(RAW, MB)
    assert len(sent) == 2
    assert all("authorization" not in r.headers for r in sent)


# FR-FAIL-01 to FR-FAIL-03, FR-FAIL-08, NFR-SEC-13: failure classes with fixed text


def test_fr_fail_08_401_with_token_is_rejected_after_one_request():
    client, sent = make(lambda r: httpx.Response(401, json={"message": "Bad"}))
    with pytest.raises(TokenRejected):
        client.get_json("/repos/octo/demo")
    assert len(sent) == 1


def test_401_without_token_is_refused():
    client, sent = make(lambda r: httpx.Response(401), token=None)
    with pytest.raises(Refused):
        client.get_json("/repos/octo/demo")
    assert len(sent) == 1


def test_403_that_is_not_a_rate_limit_is_refused():
    client, _ = make(
        lambda r: httpx.Response(403, headers={"x-ratelimit-remaining": "12"})
    )
    with pytest.raises(Refused):
        client.get_json("/repos/octo/demo")


def test_fr_fail_02_403_with_remaining_0_uses_the_reset_epoch():
    headers = {"x-ratelimit-remaining": "0", "x-ratelimit-reset": "1800000000"}
    client, _ = make(lambda r: httpx.Response(403, headers=headers))
    with pytest.raises(RateLimited) as exc:
        client.get_json("/repos/octo/demo")
    assert exc.value.reset_at == datetime(2027, 1, 15, 8, 0, tzinfo=UTC)


@pytest.mark.parametrize("status", [403, 429])
def test_fr_fail_02_retry_after_gives_now_plus_seconds(status):
    client, _ = make(lambda r: httpx.Response(status, headers={"retry-after": "30"}))
    before = datetime.now(UTC)
    with pytest.raises(RateLimited) as exc:
        client.get_json("/repos/octo/demo")
    after = datetime.now(UTC)
    assert (
        before + timedelta(seconds=30)
        <= exc.value.reset_at
        <= after + timedelta(seconds=30)
    )


@pytest.mark.parametrize(
    ("status", "headers"),
    [
        (429, {}),
        (403, {"x-ratelimit-remaining": "0", "x-ratelimit-reset": "soon"}),
        (403, {"x-ratelimit-remaining": "0", "x-ratelimit-reset": "99999999999"}),
        (429, {"retry-after": "Wed, 21 Oct 2026 07:28:00 GMT"}),
    ],
)
def test_fr_fail_02_unusable_headers_fall_back_to_one_minute(status, headers):
    client, _ = make(lambda r: httpx.Response(status, headers=headers))
    before = datetime.now(UTC)
    with pytest.raises(RateLimited) as exc:
        client.get_json("/repos/octo/demo")
    delta = exc.value.reset_at - before
    assert timedelta(seconds=59) <= delta <= timedelta(seconds=61)
    assert exc.value.reset_at.tzinfo is not None


def test_fr_fail_01_nfr_sec_13_404_is_not_found_and_never_quotes_github():
    body = {"message": "\x1b[2J\x1b]0;x\x07"}
    client, _ = make(lambda r: httpx.Response(404, json=body))
    with pytest.raises(NotFound) as exc:
        client.get_json("/repos/octo/demo")
    assert "\x1b" not in str(exc.value) and "\x07" not in str(exc.value)


@pytest.mark.parametrize(
    ("status", "is_api", "reason"),
    [
        (500, True, "server error 500"),
        (502, True, "server error 502"),
        (503, False, "server error 503"),
        (404, False, "unexpected status 404"),
        (418, True, "unexpected status 418"),
        (300, True, "unexpected status 300"),
    ],
)
def test_fr_fail_03_other_statuses_are_unreachable_with_a_fixed_reason(
    status, is_api, reason
):
    client, _ = make(lambda r: httpx.Response(status, text="\x1b[2J secret page"))
    with pytest.raises(Unreachable) as exc:
        client.get_json("/x") if is_api else client.get_content(RAW, MB)
    assert exc.value.reason == reason and str(exc.value) == reason


@pytest.mark.parametrize(
    ("error", "reason"),
    [
        (httpx.ConnectError("dns of ghp_fake failed"), "connection failed"),
        (httpx.ReadTimeout("read ghp_fake"), "timeout"),
        (httpx.ConnectTimeout("connect"), "timeout"),
        (httpx.RemoteProtocolError("bad ghp_fake"), "connection failed"),
    ],
)
def test_fr_fail_03_transport_errors_become_fixed_reasons_without_httpx_text(
    error, reason
):
    def handler(request):
        raise error

    client, _ = make(handler)
    with pytest.raises(Unreachable) as exc:
        client.get_json("/repos/octo/demo")
    assert exc.value.reason == reason and exc.value.reason in FIXED_REASONS
    assert exc.value.__cause__ is None and exc.value.__suppress_context__


def test_fr_fail_03_invalid_json_is_an_invalid_response():
    client, _ = make(lambda r: httpx.Response(200, content=b"<html>"))
    with pytest.raises(Unreachable) as exc:
        client.get_json("/repos/octo/demo")
    assert exc.value.reason == "invalid response"


def test_get_json_params_media_type_and_get_text():
    bodies = {"/repos/o/r/releases": b"[]", "/repos/o/r/readme": b"<p>\xff</p>"}
    client, sent = make(lambda r: httpx.Response(200, content=bodies[r.url.path]))
    html_json = "application/vnd.github.html+json"
    assert client.get_json("/repos/o/r/releases", {"per_page": "10"}, html_json) == []
    html = client.get_text("/repos/o/r/readme", "application/vnd.github.html")
    assert html == "<p>\ufffd</p>"
    assert sent[0].url.params["per_page"] == "10"
    assert sent[0].headers["accept"] == "application/vnd.github.html+json"
    assert sent[1].headers["accept"] == "application/vnd.github.html"


# NFR-SEC-05: decoded body caps and the API request counter. An encoded body is
# served as a stream: httpx.Response(content=...) would decode it in the fixture.


@pytest.mark.parametrize("call", ["json", "text", "content"])
def test_nfr_sec_05_gzip_bomb_is_counted_decoded(call):
    bomb = gzip.compress(b"\0" * (6 * MB))
    assert len(bomb) < 50 * 1024
    client, _ = make(
        lambda r: httpx.Response(
            200, stream=httpx.ByteStream(bomb), headers={"content-encoding": "gzip"}
        )
    )
    with pytest.raises(TooLarge):
        if call == "json":
            client.get_json("/repos/octo/demo")
        elif call == "text":
            client.get_text("/repos/octo/demo/readme", "application/vnd.github.html")
        else:
            client.get_content(RAW, 5 * MB)


@pytest.mark.parametrize(
    "headers",
    [
        [("content-encoding", "gzip, gzip")],
        [("content-encoding", "gzip"), ("content-encoding", "gzip")],
    ],
    ids=["one-line", "two-lines"],
)
def test_nfr_sec_05_stacked_gzip_is_refused_before_it_inflates(headers):
    # Security wave 1 finding 1. A bounded stand-in for the real bomb: gzip inside
    # gzip that inflates to 200 MB, not tens of GB, so a failing run stays safe.
    inner = zlib.compressobj(9, zlib.DEFLATED, 31)  # 31: gzip framing
    zeros = b"\0" * MB
    layer = b"".join(inner.compress(zeros) for _ in range(200)) + inner.flush()
    body = gzip.compress(layer)
    assert len(body) < 50 * 1024
    client, _ = make(
        lambda r: httpx.Response(200, stream=httpx.ByteStream(body), headers=headers)
    )
    tracemalloc.start()
    try:
        with pytest.raises(GitHubError) as exc:
            client.get_content(RAW, MAX_IMAGE_BYTES)
        peak = tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()
    assert isinstance(exc.value, Unreachable) and exc.value.reason == "invalid response"
    assert peak < 100 * MB, f"peak {peak // MB} MB"


def test_nfr_sec_05_single_gzip_json_still_decodes():
    body = gzip.compress(b'{"full_name": "octo/demo"}')
    headers = {"content-encoding": "gzip"}
    client, _ = make(
        lambda r: httpx.Response(200, stream=httpx.ByteStream(body), headers=headers)
    )
    assert client.get_json("/repos/octo/demo") == {"full_name": "octo/demo"}


@pytest.mark.parametrize("call", ["json", "content"])
def test_nfr_sec_05_endless_body_without_content_length_stops(call):
    def endless():
        while True:
            yield b"x" * 65536

    client, _ = make(lambda r: httpx.Response(200, content=endless()))
    with pytest.raises(TooLarge):
        client.get_json("/x") if call == "json" else client.get_content(RAW, MB)


def test_nfr_sec_05_body_cap_boundary_ignores_content_length():
    def handler(request):
        size = int(request.url.path.strip("/"))
        # Content-Length claims 1 byte whatever the body holds.
        body = httpx.Response(200, content=b"x" * size)
        body.headers["content-length"] = "1"
        return body

    client, _ = make(handler)
    assert len(client.get_content("https://raw.githubusercontent.com/100", 100)) == 100
    with pytest.raises(TooLarge):
        client.get_content("https://raw.githubusercontent.com/101", 100)


def test_nfr_sec_05_31st_api_request_is_refused_unsent():
    client, sent = make(ok)
    for _ in range(30):
        client.get_json("/repos/octo/demo")
    with pytest.raises(TooLarge):
        client.get_json("/repos/octo/demo")
    assert len(sent) == 30


def test_nfr_sec_05_redirect_hops_count_and_content_does_not():
    client, sent = make(lambda r: redirect("/moved") if r.url.path == "/old" else ok(r))
    for _ in range(40):
        client.get_content(RAW, MB)
    for _ in range(29):
        client.get_json("/repos/octo/demo")
    with pytest.raises(TooLarge):
        client.get_json("/old")  # its redirect hop would be the 31st
    assert sum(r.url.host == "api.github.com" for r in sent) == 30


# NFR-SEC-04: per-request time limits


def test_nfr_sec_04_each_hop_carries_connect_5_and_read_15():
    seen = []
    client, _ = make(lambda r: seen.append(r.extensions["timeout"]) or ok(r))
    client.get_json("/repos/octo/demo")
    assert seen[0]["connect"] == 5 and seen[0]["read"] == 15


class Forward(httpx.BaseTransport):
    """Send every request to a local socket server, keeping the client's timeouts."""

    def __init__(self, port):
        self.port = port
        self.inner = httpx.HTTPTransport()

    def handle_request(self, request):
        local = httpx.Request(
            "GET",
            f"http://127.0.0.1:{self.port}/",
            headers={"host": "local"},
            extensions=request.extensions,
        )
        return self.inner.handle_request(local)


def serve(behaviour):
    """Start a one-connection socket server running behaviour(conn); return its port and stop event."""
    server = socket.create_server(("127.0.0.1", 0))
    stop = threading.Event()

    def run():
        conn, _ = server.accept()
        conn.recv(65536)
        try:
            behaviour(conn, stop)
        except OSError:
            pass
        finally:
            conn.close()
            server.close()

    threading.Thread(target=run, daemon=True).start()
    return server.getsockname()[1], stop


def silent(conn, stop):
    stop.wait(60)


def drip(conn, stop):
    conn.sendall(b"HTTP/1.1 200 OK\r\nConnection: close\r\n\r\n")
    while not stop.wait(10):
        conn.sendall(b"x")


@pytest.mark.parametrize(
    ("behaviour", "low", "high"),
    [(silent, 14.5, 17.0), (drip, 19.5, 22.5)],
    ids=["never-answers-15s", "byte-every-10s-20s"],
)
def test_nfr_sec_04_slow_servers_time_out(behaviour, low, high):
    port, stop = serve(behaviour)
    client = GitHubClient(Settings(github_token=None), transport=Forward(port))
    start = time.monotonic()
    try:
        with pytest.raises(Unreachable) as exc:
            client.get_content(RAW, MB) if behaviour is drip else client.get_json("/x")
    finally:
        stop.set()
        client.close()
    elapsed = time.monotonic() - start
    assert exc.value.reason == "timeout"
    assert low <= elapsed <= high, elapsed
