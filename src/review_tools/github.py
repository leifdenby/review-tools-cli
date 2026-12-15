"""Look up pull requests and their files through the ``gh`` CLI."""

from __future__ import annotations

import json
import re
import subprocess
from dataclasses import dataclass
from urllib.parse import quote

PR_URL_PATTERN = re.compile(
    r"^https?://github\.com/([^/]+)/([^/]+)/pull/(\d+)(?:[/?#].*)?$"
)
PR_SHORT_PATTERN = re.compile(r"^([^/\s]+)/([^/#\s]+)#(\d+)$")


class GitHubError(RuntimeError):
    """Raised when a ``gh`` call fails or a PR reference cannot be parsed."""


@dataclass(frozen=True)
class PullRequest:
    """The parts of a pull request needed to fetch its head commit.

    Attributes
    ----------
    repo : str
        Base repository as ``owner/name``.
    number : int
        Pull request number.
    head_repo : str
        Repository the PR branch lives in (may be a fork), as ``owner/name``.
    head_sha : str
        Commit SHA at the head of the PR.
    title : str
        Pull request title.
    """

    repo: str
    number: int
    head_repo: str
    head_sha: str
    title: str


def run_gh(args: list[str]) -> bytes:
    """Run a ``gh`` command and return its standard output.

    Parameters
    ----------
    args : list[str]
        Arguments passed to ``gh``.

    Returns
    -------
    bytes
        The command's standard output.

    Raises
    ------
    GitHubError
        If ``gh`` is missing or exits with an error.
    """
    try:
        result = subprocess.run(["gh", *args], capture_output=True, check=False)
    except FileNotFoundError as err:
        raise GitHubError(
            "the GitHub CLI `gh` is not installed or not on PATH"
        ) from err
    if result.returncode != 0:
        message = result.stderr.decode(errors="replace").strip()
        raise GitHubError(f"`gh {' '.join(args)}` failed: {message}")
    return result.stdout


def parse_pr_reference(
    reference: str, default_repo: str | None = None
) -> tuple[str, int]:
    """Split a PR reference into repository and number.

    Parameters
    ----------
    reference : str
        A PR URL (``https://github.com/owner/name/pull/12``), a short
        reference (``owner/name#12``) or a bare number (``12``).
    default_repo : str, optional
        Repository (``owner/name``) to use for a bare number.

    Returns
    -------
    tuple[str, int]
        The repository as ``owner/name`` and the PR number.

    Raises
    ------
    GitHubError
        If the reference cannot be parsed, or is a bare number without a
        ``default_repo``.
    """
    reference = reference.strip()
    for pattern in (PR_URL_PATTERN, PR_SHORT_PATTERN):
        match = pattern.match(reference)
        if match:
            owner, name, number = match.groups()
            return f"{owner}/{name}", int(number)
    if reference.lstrip("#").isdigit():
        if default_repo is None:
            raise GitHubError(
                f"cannot tell which repository PR {reference} belongs to; "
                "run inside a clone or use owner/name#number"
            )
        return default_repo, int(reference.lstrip("#"))
    raise GitHubError(f"not a PR reference: {reference!r}")


def read_current_repo() -> str | None:
    """Return the GitHub repository of the current directory, if any.

    Returns
    -------
    str or None
        ``owner/name`` of the repository ``gh`` sees in the working
        directory, or ``None`` if there is none.
    """
    try:
        output = run_gh(
            ["repo", "view", "--json", "nameWithOwner", "--jq", ".nameWithOwner"]
        )
    except GitHubError:
        return None
    return output.decode().strip() or None


def fetch_pull_request(repo: str, number: int) -> PullRequest:
    """Fetch the head commit details of a pull request.

    Parameters
    ----------
    repo : str
        Base repository as ``owner/name``.
    number : int
        Pull request number.

    Returns
    -------
    PullRequest
        The pull request's head repository and commit.

    Raises
    ------
    GitHubError
        If the PR cannot be fetched or its head repository was deleted.
    """
    data = json.loads(run_gh(["api", f"repos/{repo}/pulls/{number}"]))
    head = data["head"]
    if head.get("repo") is None:
        raise GitHubError(f"the head repository of {repo}#{number} no longer exists")
    return PullRequest(
        repo=repo,
        number=number,
        head_repo=head["repo"]["full_name"],
        head_sha=head["sha"],
        title=data.get("title", ""),
    )


def list_changed_files(pr: PullRequest) -> list[str]:
    """List the files a pull request adds or modifies (not removed ones).

    Parameters
    ----------
    pr : PullRequest
        The pull request.

    Returns
    -------
    list[str]
        Repository-relative paths.
    """
    output = run_gh(
        [
            "api",
            "--paginate",
            f"repos/{pr.repo}/pulls/{pr.number}/files",
            "--jq",
            '.[] | select(.status != "removed") | .filename',
        ]
    )
    return [line for line in output.decode().splitlines() if line]


def download_file(pr: PullRequest, path: str) -> bytes:
    """Download a file as it is at the PR's head commit.

    Parameters
    ----------
    pr : PullRequest
        The pull request.
    path : str
        Repository-relative path of the file.

    Returns
    -------
    bytes
        The file's contents.
    """
    return run_gh(
        [
            "api",
            f"repos/{pr.head_repo}/contents/{quote(path)}?ref={pr.head_sha}",
            "-H",
            "Accept: application/vnd.github.raw",
        ]
    )
