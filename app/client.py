"""Guarded GitHub access: the one path every request in the app takes."""

import json
import time
from datetime import UTC, datetime, timedelta
from http.cookiejar import CookieJar, DefaultCookiePolicy
from typing import Any

import httpx

from app.settings import (
    API_HOSTS,
    CONNECT_TIMEOUT_S,
    CONTENT_HOSTS,
    MAX_API_BYTES,
    MAX_API_REQUESTS,
    MAX_REDIRECTS,
    READ_TIMEOUT_S,
    REQUEST_DEADLINE_S,
    USER_AGENT,
    Settings,
)


class GitHubError(Exception):
    """Base of every failure the client raises; its text is fixed, never GitHub's."""


class NotFound(GitHubError):
    """A 404 or 451 from api.github.com: absent, per FR-FAIL-01 and FR-FAIL-06."""


class RateLimited(GitHubError):
    """GitHub's rate limit is reached until reset_at, in UTC, per FR-FAIL-02."""

    def __init__(self, reset_at: datetime) -> None:
        super().__init__("rate limit reached")
        self.reset_at = reset_at


class TokenRejected(GitHubError):
    """A 401 to a request that carried the token, per FR-FAIL-08; never retried without it."""


class Refused(GitHubError):
    """A 403 that is not a rate limit, a 401 with no token, or a host or redirect refused."""


class Unreachable(GitHubError):
    """A network failure, a timeout, or a server error, per FR-FAIL-03."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        # One of the fixed phrases raised in this file, never GitHub's text or an exception's.
        self.reason = reason


class TooLarge(GitHubError):
    """A body, or the run's API request count, over its NFR-SEC-05 limit."""


class GitHubClient:
    """The guarded path every GitHub request takes, per NFR-SEC-02 to NFR-SEC-05 and NFR-SEC-12."""

    def __init__(
        self, settings: Settings, transport: httpx.BaseTransport | None = None
    ) -> None:
        self._token = settings.github_token
        self._api_requests = 0
        self._http = httpx.Client(
            headers={"User-Agent": USER_AGENT},
            follow_redirects=False,
            # No ambient credential or setting: no netrc, no proxy or CA bundle from the environment.
            trust_env=False,
            # A jar that refuses every cookie, so no cookie a host sets reaches any request.
            cookies=CookieJar(policy=DefaultCookiePolicy(allowed_domains=[])),
            transport=transport,
        )

    @property
    def has_token(self) -> bool:
        """Whether a GITHUB_TOKEN is set, without exposing its value."""
        return self._token is not None

    def get_json(
        self,
        path: str,
        params: dict[str, str] | None = None,
        media_type: str = "application/vnd.github+json",
    ) -> Any:
        """GET an api.github.com path and return its parsed JSON."""
        body = self._api_get(path, params, media_type)
        try:
            return json.loads(body)
        except ValueError:
            raise Unreachable("invalid response") from None

    def get_text(self, path: str, media_type: str) -> str:
        """GET an api.github.com path, such as a file's rendered HTML, as text."""
        # GitHub serves UTF-8; a stray byte becomes U+FFFD rather than failing the run.
        return self._api_get(path, None, media_type).decode("utf-8", errors="replace")

    def get_content(self, url: str, max_bytes: int) -> bytes:
        """GET a raw file or an image from the content list, with no credential of any kind."""
        try:
            parsed = httpx.URL(url)
        except (httpx.InvalidURL, TypeError, ValueError):
            raise Refused("host not allowed") from None
        return self._get(parsed, CONTENT_HOSTS, {}, max_bytes)

    def close(self) -> None:
        """Close the client's connections."""
        self._http.close()

    def _api_get(
        self, path: str, params: dict[str, str] | None, media_type: str
    ) -> bytes:
        # The host is a literal; the caller quotes every path segment, per NFR-SEC-10.
        url = httpx.URL("https://api.github.com" + path)
        if params:
            url = url.copy_merge_params(params)
        headers = {"Accept": media_type, "X-GitHub-Api-Version": "2022-11-28"}
        return self._get(url, API_HOSTS, headers, MAX_API_BYTES)

    def _get(
        self,
        url: httpx.URL,
        hosts: frozenset[str],
        headers: dict[str, str],
        max_bytes: int,
    ) -> bytes:
        """Follow one GET to its body; httpx's failures become fixed reasons, never its text."""
        try:
            return self._follow(url, hosts, headers, max_bytes)
        except httpx.TimeoutException:
            raise Unreachable("timeout") from None
        except httpx.TransportError:
            raise Unreachable("connection failed") from None
        except httpx.DecodingError:
            raise Unreachable("invalid response") from None
        except httpx.InvalidURL:
            # httpx builds next_request inside send(), so a malformed Location raises there.
            raise Refused("redirect refused") from None

    def _follow(
        self,
        url: httpx.URL,
        hosts: frozenset[str],
        headers: dict[str, str],
        max_bytes: int,
    ) -> bytes:
        # One deadline spans every hop of the request, per NFR-SEC-04.
        deadline = time.monotonic() + REQUEST_DEADLINE_S
        for _ in range(MAX_REDIRECTS + 1):
            response = self._send(url, hosts, headers, deadline)
            try:
                if not response.has_redirect_location:
                    _raise_for_status(response)
                    return _read_capped(response, max_bytes, deadline)
                location = response.headers["location"]
            finally:
                response.close()
            url = _join(url, location)
        raise Unreachable("too many redirects")

    def _send(
        self,
        url: httpx.URL,
        hosts: frozenset[str],
        headers: dict[str, str],
        deadline: float,
    ) -> httpx.Response:
        """Check one hop against the list its request started on, then send it."""
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise Unreachable("timeout")
        timeout = httpx.Timeout(
            min(READ_TIMEOUT_S, remaining), connect=min(CONNECT_TIMEOUT_S, remaining)
        )
        request = self._http.build_request("GET", url, headers=headers, timeout=timeout)
        _check_url(request.url, hosts)
        if request.url.host in API_HOSTS:
            if self._api_requests >= MAX_API_REQUESTS:
                raise TooLarge("API request limit reached")
            self._api_requests += 1
            # Decided again on every hop; a content request never carries a credential.
            if self._token and hosts == API_HOSTS:
                request.headers["Authorization"] = f"Bearer {self._token}"
        return self._http.send(request, stream=True)


def _check_url(url: httpx.URL, hosts: frozenset[str]) -> None:
    """Refuse anything but https to a listed host, on the default port, with no user info."""
    # httpx lower-cases the host, so membership in the exact-name list is equality.
    if (
        url.scheme != "https"
        or url.host not in hosts
        or url.port is not None
        or url.userinfo
    ):
        raise Refused("host not allowed")


def _join(url: httpx.URL, location: str) -> httpx.URL:
    try:
        return url.join(location)
    except (httpx.InvalidURL, ValueError):
        raise Refused("redirect refused") from None


def _raise_for_status(response: httpx.Response) -> None:
    """Turn a status that is not a success into its failure class, reading no body."""
    status = response.status_code
    if response.is_success:
        return
    reset_at = _rate_limit_reset(response)
    if reset_at is not None:
        raise RateLimited(reset_at)
    if status == 401 and "authorization" in response.request.headers:
        raise TokenRejected("token rejected")
    if status in (401, 403):
        raise Refused("request refused")
    if status in (404, 451) and response.request.url.host in API_HOSTS:
        raise NotFound("not found")
    if status >= 500:
        raise Unreachable(f"server error {status}")
    raise Unreachable(f"unexpected status {status}")


def _rate_limit_reset(response: httpx.Response) -> datetime | None:
    """Return when GitHub's rate limit lifts, or None when the response is not one."""
    if response.status_code not in (403, 429):
        return None
    headers = response.headers
    retry_after = _header_seconds(headers.get("retry-after"))
    reset = _header_seconds(headers.get("x-ratelimit-reset"))
    exhausted = headers.get("x-ratelimit-remaining") == "0"
    # The order GitHub documents: retry-after, then x-ratelimit-reset, then one minute.
    if retry_after is not None:
        return datetime.now(UTC) + timedelta(seconds=retry_after)
    if exhausted and reset is not None:
        return datetime.fromtimestamp(reset, UTC)
    if exhausted or response.status_code == 429:
        return datetime.now(UTC) + timedelta(minutes=1)
    return None


def _header_seconds(value: str | None) -> int | None:
    # At most 10 ASCII digits, so the datetime arithmetic above can never overflow.
    if value and value.isascii() and value.isdigit() and len(value) <= 10:
        return int(value)
    return None


def _read_capped(response: httpx.Response, max_bytes: int, deadline: float) -> bytes:
    """Stream the body, counted in decoded bytes, stopping at max_bytes or the deadline."""
    # httpx inflates every listed coding with no bound, so a stacked one is never decoded.
    if len(response.headers.get_list("content-encoding", split_commas=True)) > 1:
        raise Unreachable("invalid response")
    body = bytearray()
    # iter_bytes yields bytes after Content-Encoding, so a gzip bomb is counted inflated.
    for chunk in response.iter_bytes():
        body += chunk
        if len(body) > max_bytes:
            raise TooLarge("body over its limit")
        # Checked between chunks, so a stalled read can overrun by READ_TIMEOUT_S.
        if time.monotonic() > deadline:
            raise Unreachable("timeout")
    return bytes(body)
