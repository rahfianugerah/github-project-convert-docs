"""Settings: the anchored paths, the host lists, the limits, the token, and the manifest (F-001)."""

import re
import sys
import tomllib

import pytest
from packaging.requirements import Requirement

from app import settings
from app.settings import ROOT, InvalidToken, Settings, load_settings

MANIFEST = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))


def test_paths_are_anchored_to_the_project_root():
    assert (ROOT / "pyproject.toml").is_file() and (ROOT / "main.py").is_file()
    assert settings.OUTPUT_DIR == ROOT / "output"
    assert settings.ENV_FILE == ROOT / ".env"
    assert Settings.model_config["env_file"] == ROOT / ".env"


def test_nfr_sec_02_host_lists_are_exact():
    assert settings.API_HOSTS == {"api.github.com"}
    assert settings.CONTENT_HOSTS == {
        "raw.githubusercontent.com",
        "camo.githubusercontent.com",
        "user-images.githubusercontent.com",
        "private-user-images.githubusercontent.com",
        "avatars.githubusercontent.com",
        "objects.githubusercontent.com",
        "release-assets.githubusercontent.com",
        "media.githubusercontent.com",
        "github.githubassets.com",
        "github.com",
    }


def test_d7_limits_match_the_security_design():
    mb = 1024 * 1024
    expected = {
        "CONNECT_TIMEOUT_S": 5,
        "READ_TIMEOUT_S": 15,
        "REQUEST_DEADLINE_S": 20,
        "MAX_REDIRECTS": 3,
        "MAX_API_BYTES": 5 * mb,
        "MAX_FILE_BYTES": 1 * mb,
        "MAX_IMAGE_BYTES": 5 * mb,
        "MAX_IMAGES": 50,
        "MAX_IMAGE_TOTAL_BYTES": 50 * mb,
        "MAX_API_REQUESTS": 30,
        "IMAGE_BUDGET_S": 60,
        "RENDER_TIMEOUT_S": 120,
        "MAX_PIXELS_PER_IMAGE": 25_000_000,
        "MAX_PIXELS_PER_DOCUMENT": 100_000_000,
        "MAX_PAGES": 300,
        "MAX_SRC_LENGTH": 300,
        "RELEASES_SHOWN": 5,
        "JPG_DPI": 150,
        "JPG_QUALITY": 90,
        "PDF_WARN_BYTES": 100 * mb,
    }
    assert {name: getattr(settings, name) for name in expected} == expected


def test_nfr_rel_01_version_only_in_the_manifest():
    version = MANIFEST["project"]["version"]
    assert settings.USER_AGENT == f"github-project-convert-docs/{version}"
    sources = [ROOT / "main.py", *sorted((ROOT / "app").glob("*.py"))]
    holding = [p.name for p in sources if version in p.read_text(encoding="utf-8")]
    assert holding == []


def test_nfr_sec_16_direct_dependencies_are_bounded_and_locked():
    project = MANIFEST["project"]
    specs = project["dependencies"] + project["optional-dependencies"]["dev"]
    lock_text = (ROOT / "requirements.lock").read_text(encoding="utf-8")
    lock = dict(line.split("==") for line in lock_text.splitlines() if "==" in line)
    lock = {name.lower().replace("_", "-"): ver for name, ver in lock.items()}
    for spec in specs:
        req = Requirement(spec)
        operators = {s.operator for s in req.specifier}
        assert {">=", "<"} <= operators, spec
        assert req.specifier.contains(lock[req.name.lower()]), spec
    # One pin per line, and no local path or editable install.
    for line in lock_text.splitlines():
        assert re.fullmatch(r"[A-Za-z0-9_.-]+==[A-Za-z0-9.+-]+", line), line


def test_nfr_port_01_runs_on_python_3_13():
    assert sys.version_info[:2] == (3, 13)


def test_nfr_sec_12_token_from_the_environment(env, monkeypatch):
    monkeypatch.setenv("GITHUB_TOKEN", "ghp_fake123")
    assert load_settings().github_token == "ghp_fake123"


def test_nfr_sec_12_no_token_and_empty_token_mean_none(env, monkeypatch):
    assert load_settings().github_token is None
    monkeypatch.setenv("GITHUB_TOKEN", "")
    assert load_settings().github_token is None


def test_nfr_sec_12_token_from_the_root_env_file(env):
    env.write_text("GITHUB_TOKEN=ghp_fromfile\nOTHER=x y\n", encoding="utf-8")
    assert load_settings().github_token == "ghp_fromfile"


def test_nfr_sec_12_environment_overrides_the_env_file(env, monkeypatch):
    env.write_text("GITHUB_TOKEN=ghp_fromfile\n", encoding="utf-8")
    monkeypatch.setenv("GITHUB_TOKEN", "ghp_fromenv")
    assert load_settings().github_token == "ghp_fromenv"
    monkeypatch.setenv("GITHUB_TOKEN", "")
    assert load_settings().github_token is None


def test_nfr_sec_12_env_file_in_the_working_directory_is_never_read(
    env, monkeypatch, tmp_path
):
    cwd = tmp_path / "cwd"
    cwd.mkdir()
    (cwd / ".env").write_text("GITHUB_TOKEN=ghp_cwd\n", encoding="utf-8")
    monkeypatch.chdir(cwd)
    assert load_settings().github_token is None


@pytest.mark.parametrize("token", ["a", "A_z_0_9", "g" * 255])
def test_nfr_sec_12_token_format_boundaries_accepted(token, env, monkeypatch):
    monkeypatch.setenv("GITHUB_TOKEN", token)
    assert load_settings().github_token == token


@pytest.mark.parametrize(
    "token",
    [
        "ghp_x\r\nX-Evil: 1",
        "ghp_x\n",
        "g" * 256,
        "ghp-x",
        "ghp x",
        "ghp_\u0456",
    ],
)
def test_nfr_sec_12_token_outside_format_raises_without_the_value(
    token, env, monkeypatch
):
    monkeypatch.setenv("GITHUB_TOKEN", token)
    with pytest.raises(InvalidToken) as exc:
        load_settings()
    assert str(exc.value) == "" and exc.value.args == ()


def test_nfr_sec_12_token_hidden_from_repr(env, monkeypatch):
    monkeypatch.setenv("GITHUB_TOKEN", "ghp_fake123")
    loaded = load_settings()
    assert "ghp_fake123" not in repr(loaded) and "ghp_fake123" not in str(loaded)
