"""End to end: main.main from a link to the PDF and page images, GitHub mocked, real Chromium (F-005)."""

import json
import os
import subprocess
import sys
import time
from pathlib import Path

import httpx
import pypdfium2 as pdfium
import pytest
from fakes import API, FAKE_TOKEN, FakeGitHub, empty_routes, full_routes

import app.render
import main
from app.client import GitHubClient

pytestmark = pytest.mark.usefixtures("env")

NOTE = (
    "note: packages were not checked, "
    "GitHub lists them only for a classic token with read:packages\n"
)


@pytest.fixture
def cli(monkeypatch, tmp_path):
    """Run main.main on a FakeGitHub, writing into tmp_path/output."""
    monkeypatch.setattr(main, "ROOT", tmp_path)
    monkeypatch.setattr(main, "OUTPUT_DIR", tmp_path / "output")
    monkeypatch.setattr(app.render, "OUTPUT_DIR", tmp_path / "output")

    def start(routes, link="https://github.com/octo/demo"):
        fake = FakeGitHub(routes)
        monkeypatch.setattr(
            main,
            "GitHubClient",
            lambda settings: GitHubClient(
                settings, transport=httpx.MockTransport(fake)
            ),
        )
        return main.main([f"--src={link}"]), fake

    return start


def texts(pdf):
    pages = []
    for page in pdfium.PdfDocument(pdf):
        textpage = page.get_textpage()
        pages.append(textpage.get_text_range())
        textpage.close()
    return pages


def test_fr_cli_01_full_fixture_writes_the_document_and_prints_its_path(
    cli, tmp_path, capsys
):
    code, _ = cli(full_routes(), "github.com/octo/demo.git")
    out, err = capsys.readouterr()
    folder = tmp_path / "output" / "octo-demo"
    pdf = folder / "octo-demo.pdf"
    pages = len(pdfium.PdfDocument(pdf))
    assert code == 0
    assert out == (
        "Reading octo/demo from GitHub\n"
        f"Document written to output/octo-demo/octo-demo.pdf, with {pages} page images\n"
    )
    assert err == NOTE
    assert sorted(p.name for p in folder.iterdir()) == [
        "octo-demo.pdf",
        *(f"page-{n:02d}.jpg" for n in range(1, pages + 1)),
    ]
    # FR-COMM-01: each section on its own page, in order, after the cover and At a glance.
    toc = {
        item.get_title(): item.get_dest().get_index()
        for item in pdfium.PdfDocument(pdf).get_toc()
    }
    order = [
        "At a glance",
        "About",
        "Releases",
        "Contributing",
        "Code of Conduct",
        "Security Policy",
        "License",
    ]
    starts = [toc[title] for title in order]
    assert starts[0] == 1 and starts == sorted(set(starts))
    assert "Packages" not in toc  # no token: Not checked, the section is left out
    text = texts(pdf)
    joined = "\n".join(text)
    assert "Not checked" in joined and "3 more releases" in joined
    assert "MIT License (MIT)" in joined and "Copyright (c) 2026 Octo" in joined


def test_fr_glance_01_empty_repository_is_two_pages_with_nothing_blank(
    cli, tmp_path, capsys
):
    code, _ = cli(empty_routes(), "https://github.com/octo/bare")
    assert code == 0
    pdf = tmp_path / "output" / "octo-bare" / "octo-bare.pdf"
    text = texts(pdf)
    assert len(text) == 2
    assert "No description provided." in text[0]
    for row in (
        "README",
        "Contributing",
        "Code of Conduct",
        "Security policy",
        "License",
    ):
        assert row in text[1]
    assert (
        "Not provided" in text[1]
        and "None published" in text[1]
        and "Not checked" in text[1]
    )


def test_nfr_sec_12_fake_token_never_reaches_the_pdf_or_the_terminal(
    cli, tmp_path, monkeypatch, capsys
):
    monkeypatch.setenv("GITHUB_TOKEN", FAKE_TOKEN)
    code, fake = cli(full_routes())
    out, err = capsys.readouterr()
    assert code == 0 and err == "Using GITHUB_TOKEN from the environment.\n"
    pdf = tmp_path / "output" / "octo-demo" / "octo-demo.pdf"
    assert FAKE_TOKEN not in out + err + "\n".join(texts(pdf))
    assert FAKE_TOKEN.encode() not in pdf.read_bytes()
    assert {r.url.host for r in fake.sent if "authorization" in r.headers} == {
        "api.github.com"
    }
    assert len(fake.api()) <= 30


def test_fr_fail_07_failed_run_leaves_the_earlier_document_byte_identical(
    cli, tmp_path, capsys
):
    assert cli(full_routes())[0] == 0
    folder = tmp_path / "output" / "octo-demo"
    before = {p.name: p.read_bytes() for p in folder.iterdir()}
    routes = full_routes()

    def timeout(request):
        raise httpx.ReadTimeout("slow", request=request)

    routes[f"{API}/repos/octo/demo/contents/.github/CONTRIBUTING.md"] = timeout
    capsys.readouterr()
    assert cli(routes)[0] == 1
    assert (
        capsys.readouterr()[1]
        == "error: could not reach GitHub (timeout), try again later\n"
    )
    assert {p.name: p.read_bytes() for p in folder.iterdir()} == before
    assert not list((tmp_path / "output").glob(".tmp-*"))


@pytest.mark.skipif(sys.platform != "win32", reason="reads the Windows process table")
def test_nfr_sec_14_render_timeout_exits_1_and_leaves_no_chromium_or_profile(tmp_path):
    # Security review section 7, item 2: the abandoned worker, in a process of its own.
    temp = tmp_path / "temp"
    temp.mkdir()
    script = f"""
import sys
from pathlib import Path
import app.render, main
from fakes import repository
app.render.RENDER_TIMEOUT_S = 0.5
main.fetch_repository = lambda client, owner, repo: repository(releases=[], release_count=0)
main.ROOT = Path({str(tmp_path)!r})
main.OUTPUT_DIR = app.render.OUTPUT_DIR = main.ROOT / "output"
sys.exit(main.main(["--src=https://github.com/octo/demo"]))
"""
    environ = {k: v for k, v in os.environ.items() if k.upper() != "GITHUB_TOKEN"}
    environ |= {
        "TEMP": str(temp),
        "TMP": str(temp),
        "PYTHONPATH": str(Path(__file__).parent),
    }
    start = time.monotonic()
    proc = subprocess.Popen(
        [sys.executable, "-c", script],
        cwd=tmp_path,
        env=environ,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    out, err = proc.communicate(timeout=120)
    elapsed = time.monotonic() - start
    assert proc.returncode == 1
    assert (out, err) == (
        "Reading octo/demo from GitHub\n",
        "error: rendering the document took over 120 s\n",
    )
    assert elapsed < 30
    deadline = time.monotonic() + 15
    while (left := descendants(proc.pid)) and time.monotonic() < deadline:
        time.sleep(0.5)
    assert left == []
    assert not list(temp.glob("playwright*"))
    assert not (tmp_path / "output" / "octo-demo").exists()


def descendants(root):
    """Every live process whose parent chain leads to root."""
    table = subprocess.run(
        [
            "powershell",
            "-NoProfile",
            "-Command",
            (
                "Get-CimInstance Win32_Process | Select-Object ProcessId, ParentProcessId, Name"
                " | ConvertTo-Json -Compress"
            ),
        ],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    rows = json.loads(table)
    found, frontier = [], {root}
    while frontier:
        children = [
            r
            for r in rows
            if r["ParentProcessId"] in frontier and r["ProcessId"] != root
        ]
        found += [r["Name"] for r in children]
        frontier = {r["ProcessId"] for r in children} - frontier
    return found
