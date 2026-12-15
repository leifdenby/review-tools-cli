"""``review notebook``: run a PR's notebooks and open the result in JupyterLab."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import webbrowser
from pathlib import Path
from typing import Any

from . import github
from ._nb_runner import PROGRESS_PREFIX
from .config import resolve_cache_dir
from .status import Spinner

BASE_PACKAGES = ["jupyterlab", "nbclient", "nbformat", "ipykernel", "matplotlib"]
RUNNER_PATH = Path(__file__).with_name("_nb_runner.py")


def add_arguments(parser: argparse.ArgumentParser) -> None:
    """Register the ``notebook`` subcommand's options.

    Parameters
    ----------
    parser : argparse.ArgumentParser
        The subcommand parser.

    Returns
    -------
    None
    """
    parser.add_argument(
        "pr", help="PR URL, owner/name#number, or a number when run inside a clone"
    )
    parser.add_argument(
        "--path",
        help="run only notebooks whose path contains this text (default: all changed)",
    )
    parser.add_argument(
        "--with",
        dest="extra_packages",
        action="append",
        default=[],
        metavar="PACKAGE",
        help="extra package for the environment (repeatable)",
    )
    parser.add_argument(
        "--no-package",
        action="store_true",
        help="don't install the PR's repository itself as a package",
    )
    parser.add_argument(
        "--python", help="Python version for the environment, e.g. 3.12"
    )
    parser.add_argument(
        "--html",
        action="store_true",
        help="write static HTML and open it instead of starting JupyterLab",
    )
    parser.add_argument(
        "--no-execute",
        action="store_true",
        help="don't run the notebook; show only the outputs stored in it",
    )
    parser.add_argument(
        "--cell-timeout",
        type=int,
        default=600,
        metavar="SECONDS",
        help="per-cell timeout (default: 600)",
    )
    parser.add_argument(
        "-y", "--yes", action="store_true", help="run the code without asking first"
    )


def select_notebooks(paths: list[str], path_filter: str | None) -> list[str]:
    """Pick the notebooks out of a list of changed files.

    Parameters
    ----------
    paths : list[str]
        Repository-relative paths of changed files.
    path_filter : str, optional
        Keep only paths containing this text.

    Returns
    -------
    list[str]
        The matching ``.ipynb`` paths, in the given order.
    """
    notebooks = [path for path in paths if path.endswith(".ipynb")]
    if path_filter:
        notebooks = [path for path in notebooks if path_filter in path]
    return notebooks


def build_package_list(
    pr: github.PullRequest,
    extra_packages: list[str],
    install_repo: bool,
    html: bool,
) -> list[str]:
    """List the packages for the throwaway environment.

    Parameters
    ----------
    pr : github.PullRequest
        The pull request whose head commit is installed.
    extra_packages : list[str]
        Additional packages requested by the user.
    install_repo : bool
        Whether to install the PR's repository at its head commit.
    html : bool
        Whether ``nbconvert`` is needed for HTML output.

    Returns
    -------
    list[str]
        Package specifications for ``uv run --with``.
    """
    packages = list(BASE_PACKAGES)
    if html:
        packages.append("nbconvert")
    if install_repo:
        packages.append(f"git+https://github.com/{pr.head_repo}@{pr.head_sha}")
    packages.extend(extra_packages)
    return packages


def build_uv_command(
    packages: list[str], command: list[str], python: str | None
) -> list[str]:
    """Build a ``uv run`` command that runs ``command`` in a throwaway environment.

    Parameters
    ----------
    packages : list[str]
        Package specifications to install.
    command : list[str]
        The command to run inside the environment.
    python : str, optional
        Python version to request from uv.

    Returns
    -------
    list[str]
        The full argument list.
    """
    uv_command = ["uv", "run", "--no-project"]
    if python:
        uv_command += ["--python", python]
    for package in packages:
        uv_command += ["--with", package]
    return [*uv_command, *command]


def build_output_dir(cache_dir: Path, pr: github.PullRequest) -> Path:
    """Return the folder for one PR's notebooks.

    Parameters
    ----------
    cache_dir : Path
        The tool's cache folder.
    pr : github.PullRequest
        The pull request.

    Returns
    -------
    Path
        ``<cache_dir>/<owner>-<name>-<number>/<short sha>``.
    """
    return cache_dir / f"{pr.repo.replace('/', '-')}-{pr.number}" / pr.head_sha[:10]


def format_code_cells(notebook_json: bytes) -> str:
    """Render a notebook's code cells as plain text for review.

    Parameters
    ----------
    notebook_json : bytes
        The notebook file's contents.

    Returns
    -------
    str
        Each code cell's source, preceded by a numbered header.
    """
    notebook = json.loads(notebook_json)
    blocks = []
    code_cells = [
        cell for cell in notebook.get("cells", []) if cell.get("cell_type") == "code"
    ]
    for number, cell in enumerate(code_cells, start=1):
        source = cell.get("source", "")
        if isinstance(source, list):
            source = "".join(source)
        blocks.append(f"── cell {number}/{len(code_cells)} ──\n{source.rstrip()}")
    return "\n\n".join(blocks)


def confirm_execution(notebooks: dict[str, bytes]) -> bool:
    """Show the code that will run and ask the user to confirm.

    Parameters
    ----------
    notebooks : dict[str, bytes]
        Notebook contents keyed by path.

    Returns
    -------
    bool
        Whether the user agreed.
    """
    for path, content in notebooks.items():
        print(f"\n=== {path} ===\n{format_code_cells(content)}\n")
    print(
        "This runs the PR author's code on your machine (in a throwaway env, not a sandbox)."
    )
    try:
        answer = input("Run it? [y/N] ")
    except EOFError:
        return False
    return answer.strip().lower() in {"y", "yes"}


def parse_progress_line(line: str) -> dict[str, Any] | None:
    """Decode a progress message from the runner script.

    Parameters
    ----------
    line : str
        One line of the runner's standard output.

    Returns
    -------
    dict[str, Any] or None
        The message, or ``None`` if the line is ordinary output.
    """
    if not line.startswith(PROGRESS_PREFIX):
        return None
    return json.loads(line[len(PROGRESS_PREFIX) :])


def execute_notebook(
    input_path: Path,
    output_path: Path,
    packages: list[str],
    python: str | None,
    timeout: int,
) -> bool:
    """Run a notebook in the throwaway environment with a live status line.

    Parameters
    ----------
    input_path : Path
        The downloaded notebook.
    output_path : Path
        Where the executed notebook is written.
    packages : list[str]
        Packages for the environment.
    python : str, optional
        Python version for the environment.
    timeout : int
        Per-cell timeout in seconds.

    Returns
    -------
    bool
        ``True`` if every cell ran without error.
    """
    command = build_uv_command(
        packages,
        ["python", str(RUNNER_PATH), str(input_path), str(output_path), str(timeout)],
        python,
    )
    log_path = output_path.with_suffix(".log")
    error_message = None
    with log_path.open("w") as log, Spinner("Preparing environment…") as spinner:
        process = subprocess.Popen(
            command,
            cwd=input_path.parent,
            stdout=subprocess.PIPE,
            stderr=log,
            text=True,
        )
        assert process.stdout is not None
        for line in process.stdout:
            message = parse_progress_line(line)
            if message is None:
                log.write(line)
                continue
            if message["event"] == "start":
                spinner.update("Starting kernel…")
            elif message["event"] == "cell":
                spinner.update(f"Executing cell {message['index']}/{message['total']}…")
            elif message["event"] == "error":
                error_message = f"cell {message['index']}/{message['total']} failed"
                log.write(message["message"] + "\n")
        returncode = process.wait()
        if returncode == 0:
            spinner.finish(f"Executed {input_path.name}")
            return True
        spinner.finish(
            f"{input_path.name}: {error_message or 'environment or kernel failed'}",
            ok=False,
        )
    print(log_path.read_text()[-3000:], file=sys.stderr)
    print(f"Full log: {log_path}", file=sys.stderr)
    return False


def write_html(
    notebooks: list[Path], packages: list[str], python: str | None
) -> list[Path]:
    """Convert notebooks to HTML with ``nbconvert``.

    Parameters
    ----------
    notebooks : list[Path]
        Notebooks to convert.
    packages : list[str]
        Packages for the environment (must include ``nbconvert``).
    python : str, optional
        Python version for the environment.

    Returns
    -------
    list[Path]
        The HTML files written.
    """
    with Spinner("Rendering HTML…") as spinner:
        command = build_uv_command(
            packages,
            ["jupyter", "nbconvert", "--to", "html", *map(str, notebooks)],
            python,
        )
        subprocess.run(command, check=True, capture_output=True)
        spinner.finish("Rendered HTML")
    return [path.with_suffix(".html") for path in notebooks]


def start_jupyterlab(
    notebooks: list[Path], packages: list[str], python: str | None
) -> int:
    """Start JupyterLab in the same environment with the notebooks open.

    Runs in the foreground until the user presses Ctrl-C.

    Parameters
    ----------
    notebooks : list[Path]
        Notebooks to open (all in the same folder).
    packages : list[str]
        Packages for the environment.
    python : str, optional
        Python version for the environment.

    Returns
    -------
    int
        JupyterLab's exit status.
    """
    folder = notebooks[0].parent
    command = build_uv_command(
        packages,
        [
            "jupyter",
            "lab",
            f"--ServerApp.root_dir={folder}",
            *[path.name for path in notebooks],
        ],
        python,
    )
    print("Starting JupyterLab (Ctrl-C to stop)…", file=sys.stderr)
    try:
        return subprocess.run(command, cwd=folder).returncode
    except KeyboardInterrupt:
        return 0


def run(args: argparse.Namespace, config: dict[str, Any]) -> int:
    """Run the ``notebook`` subcommand.

    Parameters
    ----------
    args : argparse.Namespace
        Parsed command-line arguments.
    config : dict[str, Any]
        User settings.

    Returns
    -------
    int
        Process exit status.
    """
    with Spinner("Resolving PR…") as spinner:
        default_repo = None if "/" in args.pr else github.read_current_repo()
        repo, number = github.parse_pr_reference(args.pr, default_repo)
        spinner.update(f"Resolving {repo}#{number}…")
        pr = github.fetch_pull_request(repo, number)
        changed = github.list_changed_files(pr)
        selected = select_notebooks(changed, args.path)
        if not selected:
            spinner.finish(f"{repo}#{number} changes no matching notebooks", ok=False)
            return 1
        contents = {}
        for path in selected:
            spinner.update(f"Downloading {Path(path).name}…")
            contents[path] = github.download_file(pr, path)
        spinner.finish(f"{repo}#{number} “{pr.title}”: {len(selected)} notebook(s)")

    output_dir = build_output_dir(resolve_cache_dir(config), pr)
    output_dir.mkdir(parents=True, exist_ok=True)
    extra = list(config.get("notebook", {}).get("with", [])) + args.extra_packages
    packages = build_package_list(pr, extra, not args.no_package, args.html)

    if not args.no_execute and not args.yes and not confirm_execution(contents):
        print("Not run.", file=sys.stderr)
        return 1

    ready = []
    source_dir = output_dir / "source"
    source_dir.mkdir(exist_ok=True)
    for path, content in contents.items():
        name = Path(path).name
        source = source_dir / name
        source.write_bytes(content)
        target = output_dir / name
        if args.no_execute:
            target.write_bytes(content)
            ready.append(target)
        elif execute_notebook(source, target, packages, args.python, args.cell_timeout):
            ready.append(target)
        elif target.exists():
            ready.append(target)  # partially executed, still worth looking at

    if not ready:
        return 1
    print(f"Notebooks in {output_dir}", file=sys.stderr)
    if args.html:
        for html_path in write_html(ready, packages, args.python):
            webbrowser.open(html_path.as_uri())
        return 0
    return start_jupyterlab(ready, packages, args.python)
