# Contributing to GitHub Project Convert Docs

Anyone who wants to improve GitHub Project Convert Docs, by fixing a bug, improving the document it writes, or reporting a problem, is welcome. Every contribution follows the conventions below, so the history stays readable and every change can be traced to the requirement it serves in [docs/SRS.md](docs/SRS.md).

## Table of Contents

1. [Before You Start](#before-you-start)
2. [Setting Up](#setting-up)
3. [Branches](#branches)
4. [Commits](#commits)
5. [Pull Requests](#pull-requests)
6. [Code Style and Tests](#code-style-and-tests)
7. [Reporting a Bug or Requesting a Feature](#reporting-a-bug-or-requesting-a-feature)
8. [Reporting a Security Issue](#reporting-a-security-issue)

## Before You Start

- Read the [README](README.md) for what the project is and how it runs.
- Read the [Code of Conduct](CODE_OF_CONDUCT.md). It applies to every contribution.
- Check the open issues and pull requests, so two people do not build the same thing.

## Setting Up

1. Clone the repository:

   ```bash
   git clone https://github.com/rahfianugerah/github-project-convert-docs.git
   cd github-project-convert-docs
   ```

2. Create the environment with Python 3.13, activate it, install the locked dependencies, and download Chromium once. Pick the route that matches your Python 3.13, as the [README](README.md#setup) describes:

   Route A, the python.org installer on Windows, where `py -0` lists `-V:3.13`:

   ```bash
   py -3.13 -m venv .venv
   ```

   Route B, any other Python 3.13 on the PATH, such as one installed by uv or a Linux package:

   ```bash
   python3.13 -m venv .venv
   ```

   On Linux, install Python 3.13 and its venv module before this step, as the [README](README.md#setup) describes.

   Activate the environment with the line for your shell:

   Linux:

   ```bash
   source .venv/bin/activate
   ```

   Git Bash on Windows:

   ```bash
   source .venv/Scripts/activate
   ```

   PowerShell:

   ```powershell
   .venv\Scripts\Activate.ps1
   ```

   Check the interpreter with `python --version`. It must print Python 3.13 or newer.

   ```bash
   pip install -r requirements.lock
   pip install -e . --no-deps
   playwright install chromium
   ```

   On Linux, also install the font packages and make Chromium's sandbox start, as the [README](README.md#setup) describes.

3. The token is optional. To include packages, copy `.env.example` to `.env` and set `GITHUB_TOKEN` to a classic token with only `read:packages` and an expiry date. **Never commit `.env`.**
4. Run the checks and tests to confirm the setup:

   ```bash
   bash scripts/test-all.sh
   ```

## Branches

- Trunk: branch from `main` and merge back into `main` by pull request.
- Name a branch `<type>/<description>` in lowercase kebab-case, such as `feat/csv-export` or `fix/session-timeout`. No emoji and no personal names.

## Commits

Every commit follows Conventional Commits, in English:

```text
<type>(<scope>): <description>

- One list item per change, saying what it does and why
```

- The type is one of `feat`, `fix`, `docs`, `style`, `refactor`, `perf`, `test`, `build`, `ci`, `chore`, or `revert`.
- The description is imperative, lowercase, without a trailing period, and about 72 characters.
- One concern per commit.
- No emoji, and no tool or AI attribution of any kind.
- Never commit a secret, a key, an `.env` file, or real data.

## Pull Requests

- One concern per pull request.
- The description carries a **Summary**, a **Changes** list, and a **Test Plan** whose items are ticked with `- [x]` only for steps actually run.
- `bash scripts/test-all.sh` passes, and the branch is up to date with its base, before review.
- The maintainer reviews and merges every pull request.

## Code Style and Tests

`scripts/test-all.sh` runs these in order and stops at the first failure:

```bash
ruff format --check .
ruff check .
mypy main.py app/
pytest
```

- Run `ruff format .` to fix what the format check reports.
- A public function carries type hints.
- A comment is a short label, one line by default.
- A bug fix ships with the test that would have caught it.

## Reporting a Bug or Requesting a Feature

Open an issue with what you did, what you expected, and what happened, quoting any error verbatim, and the version or commit you used.

## Reporting a Security Issue

Never in a public issue. Follow [SECURITY.md](SECURITY.md).
