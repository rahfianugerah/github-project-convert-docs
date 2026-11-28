"""Command line: python main.py --src="https://github.com/<owner>/<repo>"."""

import argparse
import sys
from typing import NoReturn

from app.settings import InvalidToken, load_settings
from app.source import InvalidSource, parse_repo_url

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
        parse_repo_url(args.src)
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
        print("error: GITHUB_TOKEN is not a valid token", file=sys.stderr)
        return EXIT_FAILURE
    if settings.github_token:
        print("Using GITHUB_TOKEN from the environment.", file=sys.stderr)
    return 0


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
