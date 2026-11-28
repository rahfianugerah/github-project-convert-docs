"""Settings: the project root, the GitHub host lists, every limit, and the optional token."""

import re
import tomllib
from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[1]
OUTPUT_DIR = ROOT / "output"
ENV_FILE = ROOT / ".env"

# Name and version come from the manifest, the only place they are written, per NFR-REL-01.
_MANIFEST = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
_PROJECT = tomllib.loads(_MANIFEST)["project"]
USER_AGENT = f"{_PROJECT['name']}/{_PROJECT['version']}"

# NFR-SEC-02: exact names, compared by equality, never as a suffix.
API_HOSTS = frozenset({"api.github.com"})
CONTENT_HOSTS = frozenset(
    {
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
)

MB = 1024 * 1024
CONNECT_TIMEOUT_S = 5  # NFR-SEC-04
READ_TIMEOUT_S = 15
REQUEST_DEADLINE_S = 20
MAX_REDIRECTS = 3  # NFR-SEC-03
MAX_API_BYTES = 5 * MB  # NFR-SEC-05
MAX_FILE_BYTES = 1 * MB  # a markup file, a plain-text file, or one release's body_html
MAX_IMAGE_BYTES = 5 * MB
MAX_IMAGES = 50
MAX_IMAGE_TOTAL_BYTES = 50 * MB
MAX_API_REQUESTS = 30
IMAGE_BUDGET_S = 60  # NFR-SEC-04
RENDER_TIMEOUT_S = 120
MAX_PIXELS_PER_IMAGE = 25_000_000  # NFR-SEC-09
MAX_PIXELS_PER_DOCUMENT = 100_000_000
MAX_PAGES = 300  # NFR-SEC-15
MAX_SRC_LENGTH = 300  # NFR-SEC-01
RELEASES_SHOWN = 5  # D9
JPG_DPI = 150  # D1
JPG_QUALITY = 90  # D1
PDF_WARN_BYTES = 100 * MB  # NFR-SHARE-01

# NFR-SEC-12: anything else, such as CR or LF, could break the Authorization header.
_TOKEN = re.compile(r"[A-Za-z0-9_]{1,255}")


class InvalidToken(Exception):
    """GITHUB_TOKEN is outside NFR-SEC-12's format; the error never holds the value."""


class Settings(BaseSettings):
    """The optional GITHUB_TOKEN, from the environment or the project root's .env only."""

    # extra="ignore": another key in .env never raises an error that quotes its value.
    model_config = SettingsConfigDict(
        env_file=ENV_FILE, env_file_encoding="utf-8", extra="ignore"
    )

    github_token: str | None = Field(default=None, repr=False)

    @field_validator("github_token", mode="before")
    @classmethod
    def _empty_is_none(cls, value: object) -> object:
        return value or None


def load_settings() -> Settings:
    """Read the settings once; raise InvalidToken when the token is outside NFR-SEC-12's format."""
    settings = Settings()
    token = settings.github_token
    # Checked here, not in a validator, because pydantic's error would quote the value.
    if token is not None and not _TOKEN.fullmatch(token):
        raise InvalidToken
    return settings
