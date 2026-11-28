"""CLI: one flag, the usage line, the exit codes, and the token check (F-001)."""

import os
import runpy
import subprocess
import sys

import pytest

import app.settings
import main
from app.settings import ROOT

USAGE = "usage: main.py [-h] --src SRC\n"
URL_ERROR = (
    "error: --src must be a GitHub repository link, "
    "such as https://github.com/<owner>/<repo>\n"
)
VALID = "https://github.com/octocat/Hello-World?tab=readme-ov-file"
FAKE_TOKEN = "ghp_fake123"

pytestmark = pytest.mark.usefixtures("env", "no_network")


def run(argv):
    """Return the exit code, whether main returns it or argparse raises SystemExit."""
    try:
        return main.main(argv)
    except SystemExit as exc:
        return exc.code


def test_fr_cli_01_wave1_valid_link_no_token_prints_nothing_and_exits_0(capsys):
    assert run([f"--src={VALID}"]) == 0
    assert capsys.readouterr() == ("", "")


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
    ["ghp_x\r\nX-Evil: 1", "ghp-dash", "ghp_\u0456", "a" * 256, " ghp_x"],
)
def test_nfr_sec_12_token_outside_format_exits_1_without_echo(
    token, monkeypatch, capsys
):
    monkeypatch.setenv("GITHUB_TOKEN", token)
    assert run([f"--src={VALID}"]) == 1
    out, err = capsys.readouterr()
    assert (out, err) == ("", "error: GITHUB_TOKEN is not a valid token\n")


def test_nfr_sec_12_fake_token_prints_one_line_and_never_the_value(monkeypatch, capsys):
    monkeypatch.setenv("GITHUB_TOKEN", FAKE_TOKEN)
    assert run([f"--src={VALID}"]) == 0
    out, err = capsys.readouterr()
    assert (out, err) == ("", "Using GITHUB_TOKEN from the environment.\n")


def test_nfr_sec_12_empty_token_means_no_token(monkeypatch, capsys):
    monkeypatch.setenv("GITHUB_TOKEN", "")
    assert run([f"--src={VALID}"]) == 0
    assert capsys.readouterr() == ("", "")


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
def test_subprocess_run_from_another_folder_ignores_its_env_file(tmp_path):
    # A .env in the working directory holding an invalid token would fail the run if read.
    (tmp_path / ".env").write_text("GITHUB_TOKEN=bad token!\n", encoding="utf-8")
    environ = {k: v for k, v in os.environ.items() if k.upper() != "GITHUB_TOKEN"}
    result = subprocess.run(
        [sys.executable, str(ROOT / "main.py"), f"--src={VALID}"],
        check=False,
        cwd=tmp_path,
        env=environ,
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert (result.returncode, result.stdout, result.stderr) == (0, "", "")
