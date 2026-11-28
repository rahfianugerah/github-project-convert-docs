"""Command line: python main.py --src="https://github.com/<owner>/<repo>"."""

import argparse
import sys
from datetime import UTC, datetime
from typing import NoReturn

from app.client import (
    GitHubClient,
    NotFound,
    RateLimited,
    Refused,
    TokenRejected,
    TooLarge,
    Unreachable,
)
from app.content import Images
from app.document import build_html, page_templates
from app.github import EmptyRepository, fetch_repository
from app.render import (
    ChromiumFailed,
    ChromiumMissing,
    RenderResult,
    RenderTimeout,
    TooManyPages,
    UnsafeOutput,
    render,
)
from app.settings import (
    MAX_PAGES,
    OUTPUT_DIR,
    PDF_WARN_BYTES,
    RENDER_TIMEOUT_S,
    ROOT,
    InvalidToken,
    Settings,
    load_settings,
)
from app.source import InvalidSource, parse_full_name, parse_repo_url

EXIT_FAILURE = 1
EXIT_USAGE = 2


class _Parser(argparse.ArgumentParser):
    def error(self, message: str) -> NoReturn:
        # argparse would echo the arguments back; only the usage line is printed, per NFR-SEC-13.
        self.exit(EXIT_USAGE, self.format_usage())


def main(argv: list[str] | None = None) -> int:
    """Run the command and return its exit code."""
    # prog is fixed so the usage line reads the same however the script is started.
    parser = _Parser(
        prog="main.py",
        description="Turn a public GitHub repository into a PDF and one JPG per page.",
        allow_abbrev=False,
    )
    parser.add_argument(
        "--src", required=True, help="link of a public GitHub repository"
    )
    args = parser.parse_args(argv)

    try:
        owner, repo = parse_repo_url(args.src)
    except InvalidSource:
        parser.print_usage(sys.stderr)
        print(
            "error: --src must be a GitHub repository link, "
            "such as https://github.com/<owner>/<repo>",
            file=sys.stderr,
        )
        return EXIT_USAGE

    try:
        settings = load_settings()
    except InvalidToken:
        return _fail("error: GITHUB_TOKEN is not a valid token")
    if settings.github_token:
        print("Using GITHUB_TOKEN from the environment.", file=sys.stderr)

    print(f"Reading {owner}/{repo} from GitHub")
    # Every line below is fixed text, a count, or a validated name, per NFR-SEC-13.
    try:
        result = _write_document(settings, owner, repo)
    except NotFound:
        return _fail(f"error: repository {owner}/{repo} was not found or is not public")
    except EmptyRepository:
        return _fail(f"error: repository {owner}/{repo} is empty")
    except RateLimited as exc:
        until = exc.reset_at.astimezone().strftime("%H:%M")
        hint = (
            "" if settings.github_token else ", or set GITHUB_TOKEN to raise the limit"
        )
        return _fail(f"error: GitHub rate limit reached, try again after {until}{hint}")
    except TokenRejected:
        return _fail("error: GITHUB_TOKEN was rejected by GitHub, fix it or remove it")
    except Refused:
        return _fail("error: could not reach GitHub (request refused), try again later")
    except Unreachable as exc:
        return _fail(f"error: could not reach GitHub ({exc.reason}), try again later")
    except InvalidSource:
        # A guard: fetch_repository already validated every name, but if the re-parse of
        # Repository.full_name ever fails, the run stops here, never with the usage message.
        return _fail(
            "error: could not reach GitHub (invalid response), try again later"
        )
    except TooLarge:
        return _fail(
            "error: GitHub's answer is over a size or request limit of this tool"
        )
    except ChromiumMissing:
        return _fail(
            "error: Chromium is not installed, run: playwright install chromium"
        )
    except ChromiumFailed:
        return _fail("error: Chromium could not start with its sandbox")
    except RenderTimeout:
        return _fail(f"error: rendering the document took over {RENDER_TIMEOUT_S} s")
    except TooManyPages as exc:
        return _fail(
            f"error: the document has {exc.pages} pages, over the limit of {MAX_PAGES}"
        )
    except UnsafeOutput:
        return _fail("error: the output folder leads outside output/ through a link")

    if result.pdf.stat().st_size > PDF_WARN_BYTES:
        print(
            "warning: the PDF is over 100 MB, the most LinkedIn accepts in a document post",
            file=sys.stderr,
        )
    print(
        f"Document written to {result.pdf.relative_to(ROOT).as_posix()}, "
        f"with {len(result.jpgs)} page images"
    )
    return 0


def _write_document(settings: Settings, owner: str, repo: str) -> RenderResult:
    """Read the repository, build its document, and write the PDF and page images."""
    # One client per run, so its counter covers every API request, per NFR-SEC-05.
    client = GitHubClient(settings)
    try:
        repository = fetch_repository(client, owner, repo)
        if repository.packages is None:
            print(
                "note: packages were not checked, "
                "GitHub lists them only for a classic token with read:packages",
                file=sys.stderr,
            )
        today = datetime.now(UTC).date()
        # Every image goes through the same client, per NFR-SEC-02 to NFR-SEC-05.
        html = build_html(repository, Images(client), today)
    finally:
        client.close()
    # The current names after a rename, per FR-OUT-01.
    owner, repo = parse_full_name(repository.full_name)
    header, footer = page_templates(repository.full_name, today)
    name = f"{owner}-{repo}"
    return render(html, header, footer, OUTPUT_DIR / name, name)


def _fail(message: str) -> int:
    print(message, file=sys.stderr)
    return EXIT_FAILURE


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:  # noqa: BLE001 - FR-FAIL-05 catches everything else
        # Class name only, never str(exc) or a traceback, per NFR-SEC-12 and FR-FAIL-05.
        print(
            f"error: unexpected failure ({type(exc).__name__}), please report it",
            file=sys.stderr,
        )
        sys.exit(EXIT_FAILURE)
