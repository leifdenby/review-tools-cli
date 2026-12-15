"""Tests for PR reference parsing."""

import pytest

from review_tools.github import GitHubError, parse_pr_reference


@pytest.mark.parametrize(
    ("reference", "expected"),
    [
        (
            "https://github.com/example-org/example-repo/pull/58",
            ("example-org/example-repo", 58),
        ),
        (
            "https://github.com/example-org/example-repo/pull/58/files",
            ("example-org/example-repo", 58),
        ),
        (
            "https://github.com/example-org/example-repo/pull/7#discussion_r1",
            ("example-org/example-repo", 7),
        ),
        ("example-org/example-repo#12", ("example-org/example-repo", 12)),
        ("  example-org/example-repo#12 ", ("example-org/example-repo", 12)),
    ],
)
def test_parse_pr_reference_full(reference: str, expected: tuple[str, int]) -> None:
    """URLs and owner/name#number parse without a default repository."""
    assert parse_pr_reference(reference) == expected


@pytest.mark.parametrize("reference", ["58", "#58"])
def test_parse_pr_reference_bare_number_uses_default(reference: str) -> None:
    """A bare number is resolved against the default repository."""
    assert parse_pr_reference(reference, "example-org/example-repo") == (
        "example-org/example-repo",
        58,
    )


def test_parse_pr_reference_bare_number_without_default() -> None:
    """A bare number without a default repository is an error."""
    with pytest.raises(GitHubError, match="which repository"):
        parse_pr_reference("58")


@pytest.mark.parametrize(
    "reference", ["", "not-a-pr", "https://github.com/a/b/issues/3"]
)
def test_parse_pr_reference_rejects_garbage(reference: str) -> None:
    """Anything else is rejected."""
    with pytest.raises(GitHubError):
        parse_pr_reference(reference, "example-org/example-repo")
