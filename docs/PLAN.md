# Plan: GitHub Project Convert Docs

![Status](https://img.shields.io/badge/Status-WIP-D29922)

The timeline and the feature list for the first release of GitHub Project Convert Docs: what is built, by whom, in which wave, and by when. It names the requirement codes in [SRS.md](SRS.md) instead of repeating them, and **nothing outside it is built without the CTO's approval**.

Derived from `docs/PRD.md` and `docs/SRS.md`. Updated 2026-11-28. Status: <code style="color: green">Approved</code> by the CTO on 2026-11-28.

## Table of Contents

1. [Timeline](#timeline)
2. [Features](#features)
3. [Security Requirements by Feature](#security-requirements-by-feature)
4. [File Owners](#file-owners)
5. [Wave 1 Contracts](#wave-1-contracts)
6. [Wave 2 Contracts](#wave-2-contracts)
7. [Wave 3 Inputs](#wave-3-inputs)
8. [Open Decisions](#open-decisions)
9. [Standing Decisions](#standing-decisions)
10. [CTO Actions](#cto-actions)
11. [Done Log](#done-log)

## Timeline

The CTO confirmed every target date on 2026-11-28. Each wave closes with QA's test pass, the code review, and the security review of its diff, run together once every feature in it is built.

| No | Milestone | Features | Target date | Status |
| :-: | :- | :- | :- | :- |
| 0 | Intake closes: the CTO approves the PRD, the SRS, and this plan and decides D1 to D16; the security-engineer's design check; its requirements written into `docs/SRS.md` | None | 2026-11-30 | <code style="color: green">Done</code> on 2026-11-28 |
| 1 | Wave 1: the one-flag command and the project scaffold, the guarded GitHub access, and the project files that need no code | F-001, F-002, F-008, F-009 | 2026-12-03 | <code style="color: green">Done</code> on 2026-11-28: QA passed the wave in round 2, and the code review and the security review passed with no critical or high finding |
| 2 | Wave 2: the identity, README, community files, and license; the releases and packages; and the document itself, the first run from a link to a PDF and its page images | F-003, F-004, F-005 | 2026-12-08 | <code style="color: yellow">In Progress</code> |
| 3 | Wave 3 and the `0.1.0` release: the README, the contributing guide, and the security policy; then QA's full regression, the security-engineer's audit, the code-reviewer's review, and the local commit. The tag `v0.1.0` and every push wait for the CTO | F-006, F-007 | 2026-12-11 | <code style="color: yellow">Planned</code> |

The code-reviewer initializes the git repository at the wave 1 close, with the commit that carries wave 1.

## Features

The `qa-engineer` tests every feature once all of its wave is built, owns `test/`, and runs the full regression at the release. It has no feature row, because it builds no capability. Every code below is in `docs/SRS.md`, with its check in 3.4. A code followed by a note in brackets is shared, and the note names this feature's part of it, per [Security Requirements by Feature](#security-requirements-by-feature).

| ID | Feature | Owner | Depends on | Wave | Target date | Status | Acceptance |
| :- | :- | :- | :- | :-: | :- | :- | :- |
| F-001 | One flag and the project scaffold: `python main.py --src`, the link check, the usage line, and the exit codes; `app/settings.py`, `app/source.py`, and `app/models.py` per the contracts below; `pyproject.toml` at `0.1.0` with Python 3.13 and the full dependency list, each to a bounded major range: `httpx`, `pydantic-settings`, `nh3`, `playwright`, `pypdfium2`, and `pillow`, and for development `pytest`, `ruff`, and `mypy`; `requirements.lock` from `pip freeze`; `.env.example` holding `GITHUB_TOKEN=` with an empty value; `.gitignore` covering `.venv/`, `__pycache__/`, `output/`, `.env`, and build artifacts; the `.venv` created, with the project installed and Chromium installed by `playwright install chromium` | `backend-engineer` | None | 1 | 2026-12-03 | <code style="color: green">Done</code> on 2026-11-28, per `report-qa-engineer-to-user-github-repo-to-document-20261128-18_00_34.md` | `FR-CLI-02`, `FR-CLI-03`, `FR-URL-01` to `FR-URL-03`, `NFR-SEC-01`, `NFR-SEC-12` (loading the settings and checking the format), `NFR-SEC-13`, `NFR-SEC-16`, `NFR-PORT-01`, `NFR-PORT-02`, `NFR-MAINT-01`, `NFR-REL-01` |
| F-002 | Guarded GitHub access, `app/client.py`: the one path every request takes; HTTPS to the API list and the content list only; every redirect followed by hand and checked again; the per-request time limits, the body limits counted in decoded bytes, and the API request counter; GitHub's answers turned into the failure classes of Wave 1 Contracts; the optional token sent to `api.github.com` only, decided again on every hop | `backend-engineer` | None, built against Wave 1 Contracts | 1 | 2026-12-03 | <code style="color: green">Done</code> on 2026-11-28, per `report-qa-engineer-to-user-github-repo-to-document-20261128-18_00_34.md` | `FR-FAIL-01` to `FR-FAIL-03`, `FR-FAIL-08`, `FR-AUTH-01`, `FR-AUTH-02`, `NFR-SEC-02`, `NFR-SEC-03`, `NFR-SEC-04` (per-request limits), `NFR-SEC-05` (body limits and the request counter), `NFR-SEC-12` (the header for each hop, no ambient credential), `NFR-SEC-13` (the fixed reasons), `NFR-MAINT-01` |
| F-003 | Identity, README, community files, and license, `app/github.py`: `fetch_repository` builds the `Repository` of Wave 2 Contracts; the public-only check on the repository and on `<owner>/.github`; each file found where GitHub finds it, inherited from `<owner>/.github` when absent, and left out only when GitHub confirms it is absent; GitHub's license summary; the releases and packages taken from F-004's functions | `backend-engineer` | F-001, F-002 | 2 | 2026-12-08 | <code style="color: yellow">In Progress</code> | `FR-ID-01` to `FR-ID-04` (the data), `FR-GLANCE-02` (the data), `FR-URL-04`, `FR-README-01` to `FR-README-03`, `FR-COMM-02`, `FR-COMM-03`, `FR-LIC-01` to `FR-LIC-04`, `FR-FAIL-01`, `FR-FAIL-06`, `FR-FAIL-10`, `FR-MD-07` (a file over the limit), `NFR-SEC-10`, `NFR-SEC-11` (the repository and `<owner>/.github`), `NFR-PERF-02`, `NFR-MAINT-01` |
| F-004 | Releases and packages, `app/releases.py`: the 5 most recent published releases with their notes and assets, the count of the other published releases with drafts never read or counted, and the public packages of this repository, or `None` when they were not checked | `backend-engineer` | F-001, F-002 | 2 | 2026-12-08 | <code style="color: yellow">In Progress</code> | `FR-REL-01` to `FR-REL-05`, `FR-PKG-01` to `FR-PKG-04` (the data), `FR-MD-07` (a release note over the limit), `NFR-SEC-10`, `NFR-SEC-11` (drafts and packages), `NFR-PERF-02`, `NFR-MAINT-01` |
| F-005 | The document, `app/content.py`, `app/document.py`, `app/render.py`, and `main.py`: one sanitizer for all GitHub HTML; images fetched through F-002 within the run's budget and inlined; our own template escaped; the cover, At a glance, and every section in order; the PDF from a locked-down Chromium and one JPG per page; the files written safely; and `main.py` wired from the link to the files | `backend-engineer` | F-001, F-002, and Wave 2 Contracts with F-003 and F-004 | 2 | 2026-12-08 | <code style="color: yellow">In Progress</code> | `FR-CLI-01`, `FR-CLI-04`, `FR-FAIL-04`, `FR-FAIL-05`, `FR-FAIL-07`, `FR-FAIL-09`, `FR-ID-01` to `FR-ID-04`, `FR-GLANCE-01`, `FR-GLANCE-02`, `FR-README-02`, `FR-COMM-01`, `FR-MD-01` to `FR-MD-08`, `FR-OUT-01` to `FR-OUT-07`, `NFR-SEC-04` (the image budget and the render timeout), `NFR-SEC-05` (image count and total), `NFR-SEC-06` to `NFR-SEC-09`, `NFR-SEC-13` (the final line), `NFR-SEC-14`, `NFR-SEC-15`, `NFR-PERF-01`, `NFR-PORT-01` to `NFR-PORT-03`, `NFR-SHARE-01`, `NFR-READ-01`, `NFR-MAINT-01`, and the section text of every F-003 and F-004 code |
| F-006 | `README.md` from its template, and `CONTRIBUTING.md` completed from the version written at the wave 1 close so the first commit carries it: setup in a `.venv` with `playwright install chromium`, the Linux font packages and Chromium's sandbox, the one command, the optional token, what the document holds, the output folder, the trunk branch shape, no container, and Known Limitations, per Wave 3 Inputs | `project-manager` | F-005 | 3 | 2026-12-11 | <code style="color: yellow">To Do</code> | `NFR-DOC-01`, `NFR-DOC-02`, `NFR-SEC-17` |
| F-007 | `SECURITY.md`: the supported version, the private reporting channel, each control built for `NFR-SEC` with where it is enforced, the residual risks, and the local release audit, per Wave 3 Inputs | `security-engineer` | F-005, and the CTO's answer to CTO Action 9 | 3 | 2026-12-11 | <code style="color: yellow">To Do</code> | `NFR-DOC-02`, `NFR-DOC-03`, `NFR-SEC-16`, `NFR-SEC-17` |
| F-008 | `CODE_OF_CONDUCT.md` from its template, its contact the maintainer through the GitHub profile, per D14; `CLAUDE.md` and `AGENTS.md` from the agent entry point template, byte-identical | `project-manager` | None | 1 | 2026-12-03 | <code style="color: green">Done</code> on 2026-11-28, per `report-qa-engineer-to-user-github-repo-to-document-20261128-18_00_34.md` | `NFR-DOC-02`, `NFR-DOC-04` |
| F-009 | `LICENSE`: the full MIT text, `Copyright (c) 2026 Rahfi`, per D13 | `project-manager` | None | 1 | 2026-12-03 | <code style="color: green">Done</code> on 2026-11-28, per `report-qa-engineer-to-user-github-repo-to-document-20261128-18_00_34.md` | `NFR-DOC-02` |

A status is one of: To Do, In Progress, In QA (yellow), Done (green), or Blocked (red). An ID is never reused; a dropped feature keeps its row with the red status Removed. A bug fix gets a row too, its title starting with `Fix:`. Depends on tells the orchestrator which features can be built in parallel.

## Security Requirements by Feature

From section 6 of the security-engineer's design check, `report-security-engineer-to-project-manager-github-repo-to-document-20261128-17_02_44.md`. Wave 1 builds the F-001 and F-002 rows, and wave 2 the F-003 to F-005 rows.

| Feature | Requirements |
| :- | :- |
| F-001 | NFR-SEC-01, NFR-SEC-12 (loading the settings and checking the format), NFR-SEC-13, NFR-SEC-16 |
| F-002 | NFR-SEC-02, NFR-SEC-03, NFR-SEC-04 (per-request limits), NFR-SEC-05 (body limits and the request counter), NFR-SEC-12 (the header for each hop, no ambient credential), NFR-SEC-13 (the fixed reasons) |
| F-003 | NFR-SEC-10, NFR-SEC-11 (the repository and `<owner>/.github`) |
| F-004 | NFR-SEC-10, NFR-SEC-11 (drafts and packages) |
| F-005 | NFR-SEC-04 (the image budget and the render timeout), NFR-SEC-05 (image count and total), NFR-SEC-06, NFR-SEC-07, NFR-SEC-08, NFR-SEC-09, NFR-SEC-13 (the final line), NFR-SEC-14, NFR-SEC-15 |
| F-006 | NFR-SEC-17 |
| F-007 | NFR-SEC-16, NFR-SEC-17, and the controls above, each with where it is enforced |

## File Owners

No two parallel instances own one file. An instance changes only the files listed for it in its wave; a change a feature needs in another row's file is reported to the `project-manager`, never made. In every wave the `qa-engineer` owns `test/`, the `[tool.pytest.ini_options]` table in `pyproject.toml`, and `scripts/test-all.sh`, the one local entry point for the tests with no schedule, which the orchestrator approved on 2026-11-28; the `project-manager` owns `README.md`, `CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`, `LICENSE`, `CLAUDE.md`, `AGENTS.md`, and `docs/`, and the `security-engineer` owns the content of `SECURITY.md`.

| Wave | Instance | Feature | Files owned |
| :-: | :-: | :- | :- |
| 1 | 1 | F-001 | `main.py`, `app/__init__.py`, `app/settings.py`, `app/source.py`, `app/models.py`, `pyproject.toml`, `requirements.lock`, `.env.example`, `.gitignore`, and the `.venv` |
| 1 | 2 | F-002 | `app/client.py` |
| 1 | `project-manager` | F-008, F-009, and the first `CONTRIBUTING.md` | `CODE_OF_CONDUCT.md`, `CLAUDE.md`, `AGENTS.md`, `LICENSE`, `CONTRIBUTING.md` |
| 2 | 1 | F-003 | `app/github.py` |
| 2 | 2 | F-004 | `app/releases.py` |
| 2 | 3 | F-005 | `main.py`, `app/content.py`, `app/document.py`, `app/render.py` |
| 3 | `project-manager` | F-006 | `README.md`, `CONTRIBUTING.md` |
| 3 | `security-engineer` | F-007 | `SECURITY.md` |

The modules follow section 10 of the system-analyst's design, `report-system-analyst-to-user-github-repo-to-document-20261128-16_35_35.md`, cut along this plan's three waves. Where a wave splits one of its modules, the cut adds one file: `app/client.py` holds F-002's guarded access, which the design spread across its GitHub client and its image download; `app/releases.py` holds F-004's half of the design's `app/github.py`; and `app/models.py` holds the shared dataclasses, so three wave 2 instances import one file that none of them edits.

The manifest is F-001's, apart from QA's `[tool.pytest.ini_options]` table. F-001 writes the full dependency list in wave 1, so no later instance touches the dependencies in `pyproject.toml` or `requirements.lock`. Wave 2 reads `app/settings.py`, `app/source.py`, `app/models.py`, and `app/client.py`, and changes none of them.

## Wave 1 Contracts

F-001 and F-002 build in parallel, so F-002 imports these names from F-001's files exactly as written here, and wave 2 imports the same names. A name may gain a docstring or a narrower type, never a different spelling.

```python
# app/settings.py, F-001
ROOT: Path                      # the project root, declared once
OUTPUT_DIR: Path                # ROOT / "output"
ENV_FILE: Path                  # ROOT / ".env", the only .env ever read
USER_AGENT: str                 # "github-project-convert-docs/<version>", the version read from pyproject.toml, per NFR-REL-01
API_HOSTS: frozenset[str]       # {"api.github.com"}, per NFR-SEC-02
CONTENT_HOSTS: frozenset[str]   # the ten exact names of NFR-SEC-02

MB = 1024 * 1024
CONNECT_TIMEOUT_S = 5           # NFR-SEC-04
READ_TIMEOUT_S = 15
REQUEST_DEADLINE_S = 20
MAX_REDIRECTS = 3               # NFR-SEC-03
MAX_API_BYTES = 5 * MB          # NFR-SEC-05
MAX_FILE_BYTES = 1 * MB         # a markup file, a plain-text file, or one release's body_html
MAX_IMAGE_BYTES = 5 * MB
MAX_IMAGES = 50
MAX_IMAGE_TOTAL_BYTES = 50 * MB
MAX_API_REQUESTS = 30
IMAGE_BUDGET_S = 60             # NFR-SEC-04
RENDER_TIMEOUT_S = 120
MAX_PIXELS_PER_IMAGE = 25_000_000       # NFR-SEC-09
MAX_PIXELS_PER_DOCUMENT = 100_000_000
MAX_PAGES = 300                 # NFR-SEC-15
MAX_SRC_LENGTH = 300            # NFR-SEC-01
RELEASES_SHOWN = 5              # D9
JPG_DPI = 150                   # D1
JPG_QUALITY = 90                # D1
PDF_WARN_BYTES = 100 * MB       # NFR-SHARE-01


class InvalidToken(Exception): ...


class Settings(BaseSettings):   # pydantic-settings, env_file=ENV_FILE
    github_token: str | None = None   # GITHUB_TOKEN; an empty value is None


def load_settings() -> Settings: ...  # raises InvalidToken on a value outside NFR-SEC-12's format
```

```python
# app/source.py, F-001
class InvalidSource(Exception): ...


def parse_repo_url(text: str) -> tuple[str, str]: ...        # FR-URL-01 to FR-URL-03, NFR-SEC-01
def parse_full_name(full_name: str) -> tuple[str, str]: ...  # the same patterns on an "owner/repo" GitHub returns, NFR-SEC-10
```

```python
# app/client.py, F-002
class GitHubError(Exception): ...       # the base; its text is fixed, never GitHub's
class NotFound(GitHubError): ...        # a 404 from api.github.com: absent, per FR-FAIL-01 and FR-FAIL-06
class RateLimited(GitHubError):         # FR-FAIL-02
    reset_at: datetime
class TokenRejected(GitHubError): ...   # a 401, per FR-FAIL-08, never retried without the token
class Refused(GitHubError): ...         # a 403 that is not a rate limit, or a host or redirect the lists refuse
class Unreachable(GitHubError):         # FR-FAIL-03
    reason: str                         # one of the fixed reasons
class TooLarge(GitHubError): ...        # a body or the request count over its NFR-SEC-05 limit


class GitHubClient:
    def __init__(self, settings: Settings, transport: httpx.BaseTransport | None = None) -> None: ...
    def get_json(self, path: str, params: dict[str, str] | None = None, media_type: str = "application/vnd.github+json") -> Any: ...
    def get_text(self, path: str, media_type: str) -> str: ...
    def get_content(self, url: str, max_bytes: int) -> bytes: ...
    def close(self) -> None: ...
```

- `path` starts with `/` and is built by the caller from validated names, every segment quoted per NFR-SEC-10. The client puts `https://api.github.com` in front of it, sends the token, `USER_AGENT`, and `X-GitHub-Api-Version: 2022-11-28`, and counts the request against `MAX_API_REQUESTS`.
- `get_text` returns a body such as a file's rendered HTML, asked for with `application/vnd.github.html`, within `MAX_API_BYTES`.
- `get_content` takes a full URL, a raw file or an image, accepts only the content list, sends no credential of any kind, and stops at `max_bytes` decoded.
- `transport` lets QA pass an `httpx.MockTransport`. The script passes none.
- F-002 turns GitHub's answers into these classes. `main.py` prints each class's FR-FAIL line, wired by F-005 in wave 2.
- In wave 1, `main.py` ends after the link check and the settings load. F-005 wires the rest in wave 2.

## Wave 2 Contracts

From section 9 of the system-analyst's design, `report-system-analyst-to-user-github-repo-to-document-20261128-16_35_35.md`. F-003, F-004, and F-005 build in parallel against this, so a field changes only through the `project-manager`. Everything is synchronous: `httpx` sync and Playwright's sync API, with no `asyncio`.

```text
main.py            F-005: argparse with --src only, runs the steps, prints the result
app/settings.py    F-001, wave 1: ROOT, the optional GITHUB_TOKEN, every limit as a named constant
app/source.py      F-001, wave 1: parse_repo_url, parse_full_name
app/models.py      F-001, wave 1: the dataclasses below, word for word
app/client.py      F-002, wave 1: GitHubClient, the one path every request takes
app/github.py      F-003: fetch_repository
app/releases.py    F-004: fetch_releases, fetch_packages
app/content.py     F-005: clean_html, images inlined
app/document.py    F-005: build_html, the cover, At a glance, the sections, the print CSS
app/render.py      F-005: render, the PDF and one JPG per page
```

The seams between instances:

```python
# app/github.py, F-003
def fetch_repository(client: GitHubClient, owner: str, repo: str) -> Repository: ...

# app/releases.py, F-004, called by fetch_repository
def fetch_releases(client: GitHubClient, owner: str, repo: str) -> tuple[list[Release], int]: ...  # the RELEASES_SHOWN newest published, and the count of all published
def fetch_packages(client: GitHubClient, owner: str, repo: str, owner_is_org: bool) -> list[Package] | None: ...  # None means not checked
```

Inside F-005, as the design names them. All three modules are F-005's own, so it may change these:

```python
def clean_html(html: str, raw_base: str, blob_base: str) -> str: ...
def build_html(repository: Repository) -> str: ...
def render(html: str, out_dir: Path, name: str) -> RenderResult: ...


@dataclass(frozen=True)
class RenderResult:
    pdf: Path
    pages: int
    jpgs: list[Path]
```

The data contract in `app/models.py`, the design's word for word, with two fields added and marked:

```python
from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class DocFile:
    kind: str           # readme, contributing, code_of_conduct, security, license
    path: str           # path inside source_repo, such as .github/CONTRIBUTING.md
    source_repo: str    # owner/repo, or owner/.github when inherited
    html: str           # GitHub-rendered HTML, or escaped plain text inside <pre>
    raw_base: str       # raw URL of the file's folder, for relative images
    blob_base: str      # github.com blob URL of the file's folder, for relative links


@dataclass(frozen=True)
class Release:
    tag: str
    name: str
    published_at: datetime
    is_prerelease: bool
    notes_html: str
    assets: list[tuple[str, int]]   # file name, size in bytes


@dataclass(frozen=True)
class Package:
    name: str
    package_type: str
    html_url: str
    version_count: int


@dataclass(frozen=True)
class Repository:
    full_name: str
    description: str | None
    html_url: str
    homepage: str | None
    topics: list[str]
    language: str | None
    stars: int
    forks: int
    license_name: str | None
    license_spdx_id: str | None                   # added for FR-LIC-01 and FR-LIC-02
    archived: bool
    fork_parent: str | None
    pushed_at: datetime
    default_branch: str
    files: dict[str, DocFile]                     # a missing kind is absent
    inherited: set[str]                           # kinds taken from owner/.github
    releases: list[Release]
    release_count: int                            # added for FR-REL-03: every published release, drafts never counted
    license_terms: dict[str, list[str]] | None    # permissions, conditions, limitations
    packages: list[Package] | None                # None means not checked
```

- `owner` and `repo` come from `parse_repo_url`. After a rename, `fetch_repository` uses GitHub's `full_name` only once it passes `parse_full_name`, and `Repository.full_name`, `fork_parent`, and every `source_repo` hold names that passed it, per NFR-SEC-10.
- Every `datetime` is timezone-aware, in UTC.
- `files` is keyed by `kind`. `inherited` never holds `license`, per FR-COMM-02.
- `packages` is `None` when not checked, no token or a `Refused` packages request, per FR-PKG-03, and `[]` when checked and none exist.
- A file or a release note over its NFR-SEC-05 limit is not rendered: its `html` or `notes_html` holds FR-MD-07's line and link as one `<p>`, built from validated names.
- `license_terms` holds GitHub's rule keys as its license data returns them, such as `commercial-use`, and F-005 shows them as words.
- How F-004 counts `release_count` is its own, within NFR-SEC-05's 30 API requests and NFR-SEC-11. FR-REL-03 is a `Should`, so a count it cannot reach within those limits leaves the line out rather than breaking a limit.
- Release notes go through `clean_html` with the repository root as their base, so all GitHub HTML takes one sanitizer, per NFR-SEC-06.

How `main.py` and each caller treat F-002's failure classes, settled from section 5 of `report-system-analyst-to-qa-engineer-github-repo-to-document-20261128-17_52_26.md`:

- `Refused` makes `main.py` print `error: could not reach GitHub (request refused), try again later` and exit with code 1, under FR-FAIL-03, NFR-SEC-03, and FR-FAIL-06. One fixed reason covers every `Refused`, so `main.py` never prints the exception's text.
- `Unreachable("invalid response")`, raised for a response with more than one `content-encoding` value, follows FR-FAIL-03 the same way: `error: could not reach GitHub (invalid response), try again later`, exit code 1.
- An image shows its alt text for every `GitHubError`, `Refused` and `Unreachable` included, per FR-MD-03.
- A `Refused` packages request makes the packages `Not checked`, per D4 and FR-PKG-03.

## Wave 3 Inputs

Facts from wave 1 that the wave 3 documents carry.

**For F-006, Known Limitations in `README.md`:**

- No proxy is taken from the environment (`trust_env=False`), so a machine that reaches GitHub only through a proxy cannot run the tool.

**For F-007, the security-engineer's `SECURITY.md` and the release audit:**

- A response with a single `content-encoding` can hold about 150 MB in memory while it is decoded, once per request.
- `brotli`, `brotlicffi`, and `zstandard` stay out of `requirements.lock`, because any one of them turns on a decoder with a far higher ratio. The release audit greps the lock for them.
- The header-phase hang and the body overrun of at most 15 s are one low risk, recommended for acceptance with no watchdog. It waits for the CTO's answer, per CTO Action 9, before F-007 is built.

## Open Decisions

Each row is a question in the PRD's Open Questions, under the same number. The CTO decided all sixteen on 2026-11-28, and every design choice follows the system-analyst's recommendation.

| No | Decision | Blocks | Needed before | Status |
| :-: | :- | :- | :- | :- |
| D1 | A PDF plus one JPG per page, at 150 dpi and quality 90, in `output/<owner>-<repo>/` anchored to the project root | `FR-OUT-01`, `FR-OUT-03`, F-005 | Wave 1 | <code style="color: green">Decided</code> on 2026-11-28 |
| D2 | Playwright's Chromium, downloaded once with `playwright install chromium`. `NFR-PORT-02` changed to allow it | `NFR-PORT-02`, F-001, F-005 | Wave 1 | <code style="color: green">Decided</code> on 2026-11-28 |
| D3 | An optional `GITHUB_TOKEN` environment variable, never a flag, read through `pydantic-settings` from the environment or the project root's gitignored `.env`, with `.env.example` holding the name and an empty value | `FR-AUTH-02`, `NFR-SEC-12`, F-001, F-002 | Wave 1 | <code style="color: green">Decided</code> on 2026-11-28 |
| D4 | Packages unreadable: At a glance says `Not checked`, the section is left out, and standard error gets one line. Checked and none exist: `None published` | `FR-PKG-02`, `FR-PKG-03`, `FR-GLANCE-01`, F-004, F-005 | Wave 2 | <code style="color: green">Decided</code> on 2026-11-28 |
| D5 | A4 portrait | `FR-OUT-04`, `NFR-READ-01`, F-005 | Wave 2 | <code style="color: green">Decided</code> on 2026-11-28 |
| D6 | The image hosts are the content list of `NFR-SEC-02`, per `report-security-engineer-to-project-manager-github-repo-to-document-20261128-17_02_44.md` | `NFR-SEC-02`, `FR-MD-03`, F-002, F-005 | Wave 1 | <code style="color: green">Decided</code> on 2026-11-28 |
| D7 | The limits as settled in section 2 of `report-security-engineer-to-project-manager-github-repo-to-document-20261128-17_02_44.md`, written into `NFR-SEC-01` to `NFR-SEC-15` and Wave 1 Contracts. The run time and body text follow the system-analyst: 30 s in `NFR-PERF-01` and 11 pt in `NFR-READ-01` | `NFR-SEC-01` to `NFR-SEC-15`, `NFR-PERF-01`, `NFR-PERF-02`, `NFR-READ-01`, `NFR-SHARE-01` | Wave 1 | <code style="color: green">Decided</code> on 2026-11-28 |
| D8 | The license of the converted repository: GitHub's summary of its permissions, conditions, and limitations on At a glance, and its full text in the last section | `FR-GLANCE-02`, `FR-LIC-04`, F-003, F-005 | Wave 2 | <code style="color: green">Decided</code> on 2026-11-28 |
| D9 | The 5 most recent releases | `FR-REL-01`, F-004 | Wave 2 | <code style="color: green">Decided</code> on 2026-11-28 |
| D10 | A community file the repository lacks is taken from a public `<owner>/.github`, labelled `Inherited from <owner>/.github`. A license is never inherited | `FR-COMM-02`, `FR-COMM-03`, F-003 | Wave 2 | <code style="color: green">Decided</code> on 2026-11-28 |
| D11 | Packages means GitHub Packages | `FR-PKG-01` to `FR-PKG-04`, F-004 | Wave 2 | <code style="color: green">Decided</code> on 2026-11-28 |
| D12 | No sample PDF exists. The layout is section 8 of the system-analyst's design, written as `FR-ID`, `FR-GLANCE`, `FR-COMM-01`, `FR-OUT-06`, and `FR-OUT-07` | F-005 | Wave 2 | <code style="color: green">Decided</code> on 2026-11-28 |
| D13 | This project's license is MIT, the orchestrator's default, matching the owner's public project `plugmybrain`. The CTO can change it before any push | F-009, and the README's license badge in F-006 | Wave 1 | <code style="color: green">Decided</code> on 2026-11-28 |
| D14 | The Code of Conduct contact follows the owner's existing repositories: the maintainer, through the contact on the maintainer's GitHub profile, with no email address | F-008 | Wave 1 | <code style="color: green">Decided</code> on 2026-11-28 |
| D15 | The remote is assumed to be `https://github.com/rahfianugerah/github-project-convert-docs`. It is created and pushed only on the CTO's word | F-006, F-007 | Wave 3 | <code style="color: green">Decided</code> on 2026-11-28 |
| D16 | System fonts, nothing bundled. The README names the Linux font packages | `NFR-PORT-03`, F-005, F-006 | Wave 2 | <code style="color: green">Decided</code> on 2026-11-28 |

## Standing Decisions

| No | Decision | Why |
| :-: | :- | :- |
| 1 | **Trunk branch shape**: `main` is the only permanent branch, and a working branch is named `<type>/<description>` and merged back as soon as its work runs | The script runs on the owner's machine and is never deployed, so a `staging` branch would have no deployment to protect. The README states the shape, in F-006 |
| 2 | **Version `0.1.0`**, held only in `pyproject.toml`. The tag `v0.1.0` is read from it and cut on `main`, and `1.0.0` comes only on the CTO's word | A new app starts in development, and nobody outside the project depends on it yet |
| 3 | **No GitHub Actions, no CI workflow, and no paid service** | The CTO's standing rule for every project |
| 4 | **Lean testing**: each feature is tested for its goal against its codes, the full regression runs once at each wave close, and a fix round retests only what it fixed. Offline tests mock GitHub at the transport, and live runs read only public repositories | The CTO's standing rule, so a wave is checked once, not repeatedly |
| 5 | **Nothing beyond what was asked**: every feature traces to the PRD's What Is Built, and anything else is a scope change for the CTO | The CTO's standing rule |
| 6 | **The rendering route**: GitHub's own rendered HTML, cleaned with `nh3`, images inlined, printed by Playwright's Chromium offline with JavaScript off, and the JPGs drawn from the same PDF with `pypdfium2`. A `.venv`, not conda | Option A of the system-analyst's design, approved on 2026-11-28: it reuses GitHub's renderer instead of writing a Markdown parser, and runs the same on Windows and Linux |

## CTO Actions

No agent opens an environment file, pushes, or tags a remote, so these are the CTO's own.

| No | Action | Why | Status |
| :-: | :- | :- | :- |
| 1 | Approve, change, or reject the PRD, the SRS, and this plan | A new project waits for the CTO's approval before anything is built | <code style="color: green">Done</code> on 2026-11-28 |
| 2 | Decide D1 to D16 | Each blocks the requirements and features named in Open Decisions | <code style="color: green">Done</code> on 2026-11-28 |
| 3 | Confirm or move the target dates in the Timeline | This plan never sets a date the CTO has not given | <code style="color: green">Done</code> on 2026-11-28 |
| 4 | Change this project's license from MIT before the first push, if another is wanted, per D13 | F-009 wrote the MIT text by default | <code style="color: yellow">Optional</code> |
| 5 | Name the Code of Conduct enforcement contact | Settled by D14 | <code style="color: green">Done</code> on 2026-11-28 |
| 6 | Upload one PDF from wave 2 to LinkedIn and say whether it displays inside the post | `NFR-SHARE-01`. Only the CTO holds the LinkedIn account | <code style="color: yellow">To Do</code> |
| 7 | If a live check of `FR-PKG-01` is wanted, set `GITHUB_TOKEN` to a classic token with only `read:packages` in the shell QA runs in, before wave 2's QA run | No agent reads an environment file, and GitHub lists packages only for such a token | <code style="color: yellow">Optional</code> |
| 8 | Create the remote of D15, then push `main` and the tag `v0.1.0` once satisfied with the release | No agent creates a remote, pushes, or tags | <code style="color: yellow">To Do</code> |
| 9 | Accept the header-phase hang and the body overrun of at most 15 s as one low risk with no watchdog, as recommended, or ask for a watchdog | Only the CTO accepts a risk. F-007 records the answer, and nothing in waves 1 and 2 waits on it | <code style="color: yellow">To Do</code> before F-007 |

## Done Log

A row is added when QA passes a feature, and the code-reviewer's commit cites its ID.

| Date | What was finished | Evidence |
| :- | :- | :- |
| 2026-11-28 | Wave 1: F-001, the one-flag command and the project scaffold; F-002, the guarded GitHub access; F-008, the Code of Conduct and the agent entry points; F-009, the MIT license. QA passed it in round 2, 210 of 210 tests, with `scripts/test-all.sh` exiting 0. It took 1 fix round: the BLE001 lint finding, the malformed `Location` header, the stacked `content-encoding`, and the document items in `docs/SRS.md` and `docs/PLAN.md` | `report-qa-engineer-to-user-github-repo-to-document-20261128-18_00_34.md`, `report-code-reviewer-to-qa-engineer-github-repo-to-document-20261128-17_59_33.md`, `report-security-engineer-to-qa-engineer-github-repo-to-document-20261128-17_47_02.md`, and the commit that cites F-001, F-002, F-008, and F-009, found with `git log --grep F-001` |
