"""Entry point for the ``review`` command and its subcommands."""

from __future__ import annotations

import argparse
import sys

from . import __version__, notebook
from .config import read_config
from .github import GitHubError


def build_parser() -> argparse.ArgumentParser:
    """Build the argument parser with one subparser per tool.

    Returns
    -------
    argparse.ArgumentParser
        The configured parser.
    """
    parser = argparse.ArgumentParser(prog="review", description=__doc__)
    parser.add_argument(
        "--version", action="version", version=f"%(prog)s {__version__}"
    )
    subparsers = parser.add_subparsers(dest="tool", required=True, metavar="TOOL")

    notebook_parser = subparsers.add_parser(
        "notebook",
        help="run a PR's changed notebooks and open them in JupyterLab",
        description="Run the notebooks a PR changes, at its head commit, and open them.",
    )
    notebook.add_arguments(notebook_parser)
    notebook_parser.set_defaults(handler=notebook.run)
    return parser


def main(argv: list[str] | None = None) -> int:
    """Run the ``review`` command.

    Parameters
    ----------
    argv : list[str], optional
        Command-line arguments, by default ``sys.argv[1:]``.

    Returns
    -------
    int
        Process exit status.
    """
    args = build_parser().parse_args(argv)
    try:
        return args.handler(args, read_config())
    except GitHubError as err:
        print(f"review: {err}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    sys.exit(main())
