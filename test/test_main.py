"""CLI: one flag, the usage line, the exit codes, the token line, and the error mapping (F-001, F-005).

GitHub is mocked at the transport and rendering is stubbed here; test_main_run.py runs real Chromium.
"""

import os
import runpy
import subprocess
import sys
from datetime import UTC, datetime

import httpx
import pytest
from fakes import API, FAKE_TOKEN, FakeGitHub, full_routes, meta

import app.github
import app.settings
import main
from app.client import (
    GitHubClient,
    NotFound,
    RateLimited,
    Refused,
    TokenRejected,
    TooLarge,
    Unreachable,
)
from app.github import EmptyRepository
from app.render import (
    ChromiumFailed,
    ChromiumMissing,
    RenderResult,
    RenderTimeout,
    TooManyPages,
    UnsafeOutput,
)
from app.settings import ROOT
from app.source import InvalidSource

USAGE = "usage: main.py [-h] --src SRC\n"
URL_ERROR = (
    "error: --src must be a GitHub repository link, "
    "such as https://github.com/<owner>/<repo>\n"
)
VALID = "https://github.com/octo/demo?tab=readme-ov-file"
NOTE = (
    "note: packages were not checked, "
    "GitHub lists them only for a classic token with read:packages\n"
)
READING = "Reading octo/demo from GitHub\n"
WRITTEN = "Document written to output/octo-demo/octo-demo.pdf, with 1 page images\n"

pytestmark = pytest.mark.usefixtures("env", "no_network")


def run(argv):
    """Return the exit code, whether main returns it or argparse raises SystemExit."""
    try:
        return main.main(argv)
    except SystemExit as exc:
        return exc.code


@pytest.fixture
def github(monkeypatch):
    """main's one client per run, on a FakeGitHub transport holding the full fixture."""
    fake = FakeGitHub(full_routes())
    monkeypatch.setattr(
        main,
        "GitHubClient",
        lambda settings: GitHubClient(settings, transport=httpx.MockTransport(fake)),
    )
    return fake


@pytest.fixture
def rendered(monkeypatch, tmp_path):
    """Stub render: one tiny PDF and one page image under tmp_path/output."""
    calls = []

    def fake_render(html, header, footer, out_dir, name):
        out_dir.mkdir(parents=True, exist_ok=True)
        pdf, jpg = out_dir / f"{name}.pdf", out_dir / "page-01.jpg"
        pdf.write_bytes(b"%PDF-1.4")
        jpg.write_bytes(b"jpg")
        calls.append(
            {
                "html": html,
                "header": header,
                "footer": footer,
                "out_dir": out_dir,
                "name": name,
            }
        )
        return RenderResult(pdf=pdf, pages=1, jpgs=[jpg])

    monkeypatch.setattr(main, "render", fake_render)
    monkeypatch.setattr(main, "ROOT", tmp_path)
    monkeypatch.setattr(main, "OUTPUT_DIR", tmp_path / "output")
    return calls


# FR-CLI-01, FR-CLI-04, FR-PKG-03, NFR-SEC-12, NFR-SEC-13


def test_fr_cli_01_and_04_valid_link_reads_writes_and_prints_two_lines(
    github, rendered, capsys
):
    assert run([f"--src={VALID}"]) == 0
    assert capsys.readouterr() == (READING + WRITTEN, NOTE)
    assert rendered[0]["name"] == "octo-demo"
    assert rendered[0]["out_dir"].name == "octo-demo"
    assert "Source: github.com/octo/demo" in rendered[0]["footer"]


def test_nfr_sec_12_fake_token_prints_one_line_and_is_sent_to_the_api_only(
    github, rendered, monkeypatch, capsys
):
    monkeypatch.setenv("GITHUB_TOKEN", FAKE_TOKEN)
    assert run([f"--src={VALID}"]) == 0
    out, err = capsys.readouterr()
    assert (out, err) == (
        READING + WRITTEN,
        "Using GITHUB_TOKEN from the environment.\n",
    )
    assert FAKE_TOKEN not in rendered[0]["html"]
    for request in github.sent:
        on_api = request.url.host == "api.github.com"
        assert (
            request.headers.get("authorization") == f"Bearer {FAKE_TOKEN}"
        ) is on_api
    # FR-PKG-01: with a token, the packages were checked and listed.
    assert "<td>demo</td><td>container</td>" in rendered[0]["html"]


def test_nfr_sec_12_empty_token_means_no_token(github, rendered, monkeypatch, capsys):
    monkeypatch.setenv("GITHUB_TOKEN", "")
    assert run([f"--src={VALID}"]) == 0
    assert capsys.readouterr() == (READING + WRITTEN, NOTE)
    assert all("authorization" not in r.headers for r in github.sent)


def test_fr_pkg_03_refused_packages_request_prints_the_note_and_exits_0(
    github, rendered, monkeypatch, capsys
):
    monkeypatch.setenv("GITHUB_TOKEN", FAKE_TOKEN)
    github.routes[f"{API}/orgs/octo/packages"] = 403
    assert run([f"--src={VALID}"]) == 0
    out, err = capsys.readouterr()
    assert out == READING + WRITTEN
    assert err == "Using GITHUB_TOKEN from the environment.\n" + NOTE
    assert "<th>Packages</th><td>Not checked</td>" in rendered[0]["html"]


def test_fr_url_04_output_uses_the_current_name_after_a_rename(
    github, rendered, capsys
):
    github.routes[f"{API}/repos/octo/old"] = lambda r: httpx.Response(
        301, headers={"location": f"{API}/repos/octo/demo"}
    )
    assert run(["--src=github.com/octo/old"]) == 0
    out, _ = capsys.readouterr()
    assert out == "Reading octo/old from GitHub\n" + WRITTEN


def test_nfr_sec_13_text_from_github_never_reaches_the_terminal(
    github, rendered, capsys
):
    github.routes[f"{API}/repos/octo/demo"] = meta(
        description="\x1b[2J\x1b]0;x\x07 desc"
    )
    assert run([f"--src={VALID}"]) == 0
    github.routes[f"{API}/repos/octo/demo"] = lambda r: httpx.Response(
        404, json={"message": "\x1b[2J\x1b]0;x\x07"}
    )
    assert run([f"--src={VALID}"]) == 1
    out, err = capsys.readouterr()
    assert "\x1b" not in out + err and "\x07" not in out + err
    assert err.endswith("error: repository octo/demo was not found or is not public\n")


def test_nfr_share_01_pdf_over_100_mb_warns_and_still_succeeds(
    github, rendered, monkeypatch, capsys
):
    monkeypatch.setattr(main, "PDF_WARN_BYTES", 1)
    assert run([f"--src={VALID}"]) == 0
    _, err = capsys.readouterr()
    assert err.endswith(
        "warning: the PDF is over 100 MB, the most LinkedIn accepts in a document post\n"
    )


def test_fr_fail_06_and_07_timeout_on_a_community_file_writes_nothing(
    github, rendered, capsys
):
    def timeout(request):
        raise httpx.ReadTimeout("slow", request=request)

    github.routes[f"{API}/repos/octo/demo/contents/.github/CONTRIBUTING.md"] = timeout
    assert run([f"--src={VALID}"]) == 1
    assert capsys.readouterr() == (
        READING,
        "error: could not reach GitHub (timeout), try again later\n",
    )
    assert rendered == []


# FR-FAIL-01 to FR-FAIL-05, FR-FAIL-08 to FR-FAIL-10, and the other fixed lines: one per exception

RESET = datetime(2026, 11, 28, 12, 34, tzinfo=UTC)
LOCAL = RESET.astimezone().strftime("%H:%M")


@pytest.mark.parametrize(
    ("error", "line"),
    [
        (NotFound("x"), "error: repository octo/demo was not found or is not public"),
        (EmptyRepository("x"), "error: repository octo/demo is empty"),
        (
            RateLimited(RESET),
            f"error: GitHub rate limit reached, try again after {LOCAL}, or set GITHUB_TOKEN to raise the limit",
        ),
        (
            TokenRejected("x"),
            "error: GITHUB_TOKEN was rejected by GitHub, fix it or remove it",
        ),
        (
            Refused("x"),
            "error: could not reach GitHub (request refused), try again later",
        ),
        (
            Unreachable("timeout"),
            "error: could not reach GitHub (timeout), try again later",
        ),
        (
            Unreachable("server error 502"),
            "error: could not reach GitHub (server error 502), try again later",
        ),
        (
            InvalidSource(),
            "error: could not reach GitHub (invalid response), try again later",
        ),
        (
            TooLarge("x"),
            "error: GitHub's answer is over a size or request limit of this tool",
        ),
        (
            ChromiumMissing(),
            "error: Chromium is not installed, run: playwright install chromium",
        ),
        (ChromiumFailed(), "error: Chromium could not start with its sandbox"),
        (RenderTimeout(), "error: rendering the document took over 120 s"),
        (TooManyPages(301), "error: the document has 301 pages, over the limit of 300"),
        (
            UnsafeOutput(),
            "error: the output folder leads outside output/ through a link",
        ),
    ],
    ids=lambda v: type(v).__name__ if isinstance(v, Exception) else "",
)
def test_fr_fail_04_each_failure_prints_one_line_and_exits_1(
    error, line, monkeypatch, capsys
):
    def fail(settings, owner, repo):
        raise error

    monkeypatch.setattr(main, "_write_document", fail)
    assert run([f"--src={VALID}"]) == 1
    assert capsys.readouterr() == (READING, line + "\n")


def test_fr_fail_02_rate_limit_with_a_token_has_no_hint(monkeypatch, capsys):
    def fail(settings, owner, repo):
        raise RateLimited(RESET)

    monkeypatch.setenv("GITHUB_TOKEN", FAKE_TOKEN)
    monkeypatch.setattr(main, "_write_document", fail)
    assert run([f"--src={VALID}"]) == 1
    _, err = capsys.readouterr()
    assert err.endswith(f"error: GitHub rate limit reached, try again after {LOCAL}\n")


def test_fr_fail_02_rate_limit_from_github_through_the_real_client(
    github, rendered, capsys
):
    reset = int(RESET.timestamp())
    github.routes[f"{API}/repos/octo/demo"] = lambda r: httpx.Response(
        403, headers={"x-ratelimit-remaining": "0", "x-ratelimit-reset": str(reset)}
    )
    assert run([f"--src={VALID}"]) == 1
    _, err = capsys.readouterr()
    assert err == (
        f"error: GitHub rate limit reached, try again after {LOCAL}, "
        "or set GITHUB_TOKEN to raise the limit\n"
    )


def test_fr_fail_08_rejected_token_through_the_real_client(
    github, rendered, monkeypatch, capsys
):
    monkeypatch.setenv("GITHUB_TOKEN", FAKE_TOKEN)
    github.routes[f"{API}/repos/octo/demo"] = 401
    assert run([f"--src={VALID}"]) == 1
    _, err = capsys.readouterr()
    assert err.endswith(
        "error: GITHUB_TOKEN was rejected by GitHub, fix it or remove it\n"
    )
    assert len(github.sent) == 1  # never retried without the token


def test_fr_fail_10_empty_repository_through_the_real_client(github, rendered, capsys):
    del github.routes[f"{API}/repos/octo/demo/contents/"]
    assert run([f"--src={VALID}"]) == 1
    assert capsys.readouterr()[1] == "error: repository octo/demo is empty\n"


def test_fr_fail_01_private_repository_with_a_token_through_the_real_client(
    github, rendered, monkeypatch, capsys
):
    monkeypatch.setenv("GITHUB_TOKEN", FAKE_TOKEN)
    github.routes[f"{API}/repos/octo/demo"] = meta(private=True, visibility="private")
    assert run([f"--src={VALID}"]) == 1
    assert capsys.readouterr()[1].endswith(
        "error: repository octo/demo was not found or is not public\n"
    )


def test_fr_fail_01_unavailable_for_legal_reasons_reads_as_not_found(
    github, rendered, capsys
):
    # System-analyst item 4, Done When 4: a DMCA block (451) is a disabled repository.
    github.routes[f"{API}/repos/octo/demo"] = 451
    assert run([f"--src={VALID}"]) == 1
    assert capsys.readouterr() == (
        READING,
        "error: repository octo/demo was not found or is not public\n",
    )
    assert rendered == []


def test_fr_fail_05_unexpected_error_inside_the_run_prints_class_name_only(
    monkeypatch, capsys
):
    def boom(client, owner, repo):
        raise KeyError(f"leak {FAKE_TOKEN}")

    monkeypatch.setattr(app.github, "fetch_repository", boom)
    monkeypatch.setattr(sys, "argv", ["main.py", f"--src={VALID}"])
    with pytest.raises(SystemExit) as exc:
        runpy.run_path(str(ROOT / "main.py"), run_name="__main__")
    assert exc.value.code == 1
    out, err = capsys.readouterr()
    assert (out, err) == (
        READING,
        "error: unexpected failure (KeyError), please report it\n",
    )


# Wave 1, F-001: still true


def test_fr_cli_02_help_prints_usage_and_exits_0(capsys):
    assert run(["--help"]) == 0
    assert capsys.readouterr().out.startswith(USAGE)


@pytest.mark.parametrize(
    "argv",
    [
        [f"--src={VALID}", "--out=x"],  # another option
        [f"--src={VALID}", "extra"],  # a positional argument
        ["--sr=x"],  # an abbreviation, refused by allow_abbrev=False
        ["--src", "x", "y"],  # the FR-CLI-03 case `--src=x y`
    ],
)
def test_fr_cli_02_other_option_or_positional_prints_only_usage_and_exits_2(
    argv, capsys
):
    assert run(argv) == 2
    assert capsys.readouterr() == ("", USAGE)


def test_fr_cli_03_missing_src_prints_only_usage_and_exits_2(capsys):
    assert run([]) == 2
    assert capsys.readouterr() == ("", USAGE)


def test_fr_cli_03_empty_src_prints_usage_and_url_error_and_exits_2(capsys):
    assert run(["--src="]) == 2
    assert capsys.readouterr() == ("", USAGE + URL_ERROR)


def test_fr_url_03_other_host_prints_usage_and_url_error_and_exits_2(capsys):
    assert run(["--src=https://gitlab.com/a/b"]) == 2
    assert capsys.readouterr() == ("", USAGE + URL_ERROR)


@pytest.mark.parametrize(
    "argv",
    [
        ["--src=https://github.com/a/b\x1b[2J\x07"],
        ["--src=https://github.com/a/b", "--x=\x1b]0;x\x07"],
        ["\x1b[2J"],
    ],
)
def test_nfr_sec_13_arguments_are_never_echoed(argv, capsys):
    assert run(argv) == 2
    out, err = capsys.readouterr()
    assert "\x1b" not in out + err and "\x07" not in out + err


@pytest.mark.parametrize(
    "token",
    ["ghp_x\r\nX-Evil: 1", "ghp-dash", "ghp_і", "a" * 256, " ghp_x"],
)
def test_nfr_sec_12_token_outside_format_exits_1_without_echo(
    token, monkeypatch, capsys
):
    monkeypatch.setenv("GITHUB_TOKEN", token)
    assert run([f"--src={VALID}"]) == 1
    out, err = capsys.readouterr()
    assert (out, err) == ("", "error: GITHUB_TOKEN is not a valid token\n")


def test_fr_fail_05_unexpected_error_prints_class_name_only(monkeypatch, capsys):
    def boom():
        raise RuntimeError(f"leak {FAKE_TOKEN}")

    # main.py re-imports load_settings from app.settings when run as a script.
    monkeypatch.setattr(app.settings, "load_settings", boom)
    monkeypatch.setattr(sys, "argv", ["main.py", f"--src={VALID}"])
    with pytest.raises(SystemExit) as exc:
        runpy.run_path(str(ROOT / "main.py"), run_name="__main__")
    assert exc.value.code == 1
    out, err = capsys.readouterr()
    assert (out, err) == (
        "",
        "error: unexpected failure (RuntimeError), please report it\n",
    )


@pytest.mark.skipif((ROOT / ".env").exists(), reason="a real .env would be read")
def test_fr_auth_02_settings_never_read_the_env_file_of_the_working_directory(tmp_path):
    # Wave 2 runs end to end, so this reads the settings alone instead of starting a run.
    (tmp_path / ".env").write_text("GITHUB_TOKEN=bad token!\n", encoding="utf-8")
    environ = {k: v for k, v in os.environ.items() if k.upper() != "GITHUB_TOKEN"}
    code = "from app.settings import load_settings; print(load_settings().github_token)"
    result = subprocess.run(
        [sys.executable, "-c", code],
        check=False,
        cwd=tmp_path,
        env=environ,
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert (result.returncode, result.stdout, result.stderr) == (0, "None\n", "")
