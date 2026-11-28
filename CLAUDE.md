# GitHub Project Convert Docs

GitHub Project Convert Docs turns the link of a public GitHub repository into one PDF, with one JPG per page, that a reader opens without GitHub.

## Read First

- [README.md](README.md) for setup, usage, and configuration.
- [CONTRIBUTING.md](CONTRIBUTING.md) for branches, commits, and pull requests.
- [docs/PRD.md](docs/PRD.md) for what is and is not built.
- [docs/SRS.md](docs/SRS.md) for the numbered requirements a change cites.
- [docs/PLAN.md](docs/PLAN.md) for the features and the decisions.
- [SECURITY.md](SECURITY.md) for the controls a change must keep.

## Commands

Setup is in [README.md](README.md). Run every check and every test with the `.venv` active:

```bash
bash scripts/test-all.sh
```

On Windows, run it in Git Bash.

The script runs `ruff format --check .`, `ruff check .`, `mypy main.py app/`, and `pytest`, in that order, and stops at the first failure.

Run the tool on a public repository:

```bash
python main.py --src="https://github.com/<owner>/<repo>"
```

## Layout

The modules of `main.py` and `app/` are listed in the [Project Structure section of README.md](README.md#project-structure).

- `test/`: the pytest tests. `test/app/` mirrors `app/`.
- `test/fakes.py`: an offline GitHub on an httpx MockTransport.
- `test/app/test_render.py` and `test/test_main_run.py`: drive the real Chromium.

## Rules a Change Must Keep

- Every HTTP request goes through `GitHubClient` in `app/client.py`.
- `API_HOSTS` and `CONTENT_HOSTS` name the hosts a request may reach, and the run's size, time, and count limits are named constants in `app/settings.py` that change only there. The link check's own hosts and name lengths (FR-URL-01, FR-URL-03) live in `app/source.py`.
- All HTML from GitHub passes `clean_html` in `app/content.py`.
- Every other value from GitHub placed in the document is escaped in `app/document.py`.
- Chromium stays sandboxed, offline, with JavaScript off, and loads HTML only with `set_content` in `app/render.py`.
- Files are written only inside `OUTPUT_DIR`, the `output/` folder set in `app/settings.py`, and `_check_inside` in `app/render.py` checks it.
- The terminal prints only fixed text, counts, validated names, and local paths, never text from GitHub, an exception message, or the token.
- The version lives only in `pyproject.toml`.

## Secrets

- Never open, print, or copy `.env`, or the value of `GITHUB_TOKEN`.
- `.env.example` holds variable names only. A new variable gets an empty placeholder there in the same change.

## Changing Code

- Name the codes in [docs/SRS.md](docs/SRS.md) that a change serves.
- A bug fix ships with the test that failed before it.
- `bash scripts/test-all.sh` stays green.
- `AGENTS.md` and `CLAUDE.md` stay byte-identical.
